---
title: "데이터 파이프라인 도구의 SQL 엔진으로 Apache DataFusion 살펴보기"
pubDatetime: 2026-12-23T08:51:21+09:00
description: "가볍고 누구든 쓰기 편한 데이터 파이프라인 도구를 만들려고 별도 서버 없이 쓸 수 있는 SQL 엔진인 Apache DataFusion을 살펴봤다."
tags: [datafusion, duckdb, polars, spark, comet, arrow, rust]
topic: "배치·처리 엔진"
---

사내에서 쓸 데이터 파이프라인 도구를 만들려고 한다. 가볍고 누구든 쓰기 편한 도구를 만드는 게 목표다. 그래서 서버를 따로 띄우지 않고 도구 안에 넣어 쓸 수 있는 SQL 엔진을 찾아보다가 **Apache DataFusion**을 알게 됐다.

## 1. 앱 안에 SQL 엔진을 넣는다는 게 뭘까

[Apache DataFusion](https://datafusion.apache.org/)은 Rust로 만든 SQL 쿼리 엔진이다. 메모리에서 데이터를 다룰 때 Apache Arrow를 쓰고, [라이선스는 Apache 2.0](https://github.com/apache/datafusion)이다.

Python에서 PostgreSQL을 쓴다고 하면 같은 맥에서 실행하더라도 PostgreSQL 서버를 띄워 놓고 거기에 접속한다. SQL을 받아서 조인하고 집계하는 건 PostgreSQL 프로세스다.

파이프라인 실행 프로그램을 Python으로 만든다면 DataFusion은 그 프로그램 안에서 SQL을 실행한다. [datafusion-python](https://github.com/apache/datafusion-python)으로 아래 코드를 실행해 봤다.

```python
from datafusion import SessionContext

ctx = SessionContext()
ctx.from_pydict({"item": ["A", "B", "A"], "qty": [2, 1, 3]}, name="orders")
ctx.sql("SELECT item, SUM(qty) FROM orders GROUP BY item ORDER BY item").show()
```

A는 5, B는 1이 나온다. 여기서 `orders`는 방금 만든 Python 딕셔너리를 이 세션에서 SQL로 조회할 수 있게 붙여 준 이름이다.

## 2. 그럼 DuckDB랑 뭐가 다를까

[DuckDB](https://duckdb.org/)도 앱 안에서 실행할 수 있다.

Parquet 파일을 읽어서 SQL로 가공하는 정도면 DuckDB를 그대로 가져다 써도 된다. DataFusion은 [쿼리 엔진의 각 부분을 바꿔 쓸 수 있게 해 놓은 점](https://github.com/apache/datafusion#readme)이 눈에 들어왔다.

예를 들어 직접 만든 파일 형식을 SQL로 조회하고 싶다고 해 보자. 이 파일에서 어떤 컬럼을 읽을지, 필터 조건을 보고 어느 부분을 건너뛸지까지 직접 구현하고 싶다. DataFusion에서는 이 부분을 [TableProvider](https://docs.rs/datafusion/latest/datafusion/datasource/trait.TableProvider.html)로 구현해서 테이블로 등록할 수 있다. 그 뒤에 붙는 조인이나 집계는 기존 엔진에 맡기면 된다.

## 3. 같은 데이터로 돌려 봤다

파이프라인을 돌리고 나서 원본과 결과가 일치하는지, 키가 중복됐는지 검사하는 경우를 생각해 봤다. 내 맥에서 1천만 행짜리 Parquet 파일 두 개를 만들었다. 두 파일의 id는 같고 1,000행마다 값 하나만 다르게 했다. 비교하는 김에 Polars도 같이 돌려 봤다.

- **비교**는 id로 조인해서 값이 다른 행 수를 셌다. 1만 건이다.
- **중복**은 첫 번째 파일에서 두 번 이상 나온 id가 몇 개인지 셌다. 중복은 없다.
- **상위 10개**는 첫 번째 파일을 1,000개 그룹으로 나눠 그룹마다 가장 큰 값 10개를 뽑았다.

| 항목      | DataFusion | DuckDB | Polars |
| --------- | ---------: | -----: | -----: |
| 비교      |       63ms |   60ms |   67ms |
| 중복      |       32ms |   36ms |   35ms |
| 상위 10개 |      136ms |   14ms |   58ms |
| 최대 RSS  |     2.20GB | 0.87GB | 1.47GB |

Python 3.12에서 DataFusion 56.0.0, DuckDB 2.0.1, Polars 2.2.0을 각각 별도 프로세스로 실행했다. 항목마다 한 번 예열하고 결과를 Python으로 가져오기까지 5번 재서 중앙값을 적었다. 최대 RSS는 예열을 포함해 세 작업을 다 돌리는 동안 각 프로세스가 사용한 물리 메모리의 최댓값이다.

비교와 중복 검사는 몇 ms 차이였는데 그룹별 상위 10개에서 차이가 컸다. DataFusion과 DuckDB는 같은 SQL로 `ROW_NUMBER()`가 10 이하인 행을 골랐고 Polars는 `top_k(10)`을 썼다. 작은 테스트 데이터로 이렇게 작성했을 때의 결과라 참고만 하면 될 것 같다.

## 4. 데이터 크기별로 무엇을 쓸까

몇 GB부터 Spark로 옮기라는 공식 기준은 찾지 못했다. 공개 자료와 직접 돌려 본 결과를 보고, 파이프라인 한 번에 처리할 파일 크기별로 이렇게 정리했다.

| 데이터 크기 | 먼저 해 볼 것                                                                              |
| ----------- | ------------------------------------------------------------------------------------------ |
| 수십 GB까지 | DataFusion이나 DuckDB로 한 대에서 돌려 본다. 큰 조인이 있으면 메모리부터 확인한다.         |
| 100GB~1TB   | 실제 조인할 데이터로 메모리와 임시 디스크를 얼마나 쓰는지, 정해진 시간 안에 끝나는지 잰다. |
| 1TB 이상    | Spark로 나눠 처리하는 걸 검토한다. Spark를 쓴다면 Comet도 붙여서 비교한다.                 |

[Apache DataFusion Comet](https://datafusion.apache.org/comet/)은 Spark의 실행 계획에서 지원하는 연산을 DataFusion 등으로 가속하는 플러그인이다. 지원하지 않는 연산은 Spark가 처리한다.

### 직접 돌려 본 건 21GB까지

주문 번호, 주문일, 지역, 금액 등이 들어 있는 Parquet 테이블 두 개를 만들었다. 주문 번호로 조인해서 금액이 다른 건수를 셌다.

맥에서 Linux 컨테이너 하나를 CPU 4개, 메모리 8GiB로 제한했다. DataFusion 56의 메모리 풀은 5GiB로 설정했다. [Spark 4.1.3과 Comet 1.3.0](https://datafusion.apache.org/comet/user-guide/1.3/installation.html)을 썼고 Spark는 로컬 모드에서 Comet을 붙이기 전후 모두 힙과 힙 외 메모리를 각각 3GiB로 맞췄다. 두 경우 모두 적응형 쿼리 실행(AQE)과 자동 브로드캐스트 조인을 껐기 때문에 Spark 기본 설정으로 실행했을 때와는 시간이 다를 수 있다. 시작 시간을 빼고 3번씩 잰 중앙값이다.

| 합계    | DataFusion |   Spark | + Comet |
| ------- | ---------: | ------: | ------: |
| 0.95GB  |     0.13초 |  0.85초 |  0.58초 |
| 8.56GB  |     1.35초 |  6.58초 |  3.46초 |
| 21.24GB |    7.93초¹ | 17.85초 |  9.92초 |

¹ **마지막 행의 DataFusion 시간은 정렬 병합 조인으로 잰 값이다.** 기본 해시 조인은 [해시 테이블을 메모리에 다 올리지 못해](https://github.com/apache/datafusion/issues/24768) 세 번 모두 실패했고, 같은 프로세스에서 다시 시도하다가 컨테이너의 메모리 한도에 걸려 프로세스가 종료되기도 했다.

`datafusion.optimizer.prefer_hash_join=false`로 바꾸니 양쪽을 정렬하면서 중간 결과 약 4GiB를 디스크에 쓰고 끝났다. 반대로 8.56GB에서는 정렬 병합 조인이 2.67초로 해시 조인보다 두 배 가까이 걸렸다.

가장 큰 두 테이블은 각각 1억 3,400만 행으로 합쳐서 21.24GB다. 조인에 쓴 주문 번호와 금액 두 열의 압축 크기는 합쳐서 2.57GB였다. 세 엔진 모두 금액이 다른 주문은 13만 4천 건으로 나왔다. Comet을 붙인 경우 실행 계획에서 Parquet 읽기, 정렬, 조인, 집계에 모두 Comet이 적용됐다.

### 그보다 큰 경우는

여러 대나 TB 단위로는 직접 돌려 보지 못했다. [Alex Merced의 글](https://iceberglakehouse.com/posts/2026-05-23-single-node-data-engineering-duckdb-datafusion-polars-lakesail/)에서는 압축 데이터 100GB 미만은 한 대에서, 500GB~1TB쯤 되면 분산 처리를 검토하라고 한다. 어떤 장비와 쿼리로 잰 건지는 나와 있지 않다.

[Comet 공식 벤치마크](https://datafusion.apache.org/comet/contributor-guide/benchmark-results/tpc-ds.html)는 실행기 32개로 TPC-DS 기반 1TB 쿼리 103개를 돌렸다. Spark 4.2.0은 994초, Comet 1.2.0을 붙이면 488초였다. 실행기당 힙은 64GB로 같고 Comet에는 힙 외 메모리도 32GB씩 설정했다. 이미 Spark를 쓰는 환경에서 Comet을 붙인 효과를 비교한 결과다.

## 5. 파이프라인 도구에서 챙길 것들

### Iceberg에 쓰기

조인 결과를 Parquet 파일로 저장하는 것만으로는 Iceberg 테이블에 데이터가 추가되지 않는다. 테이블에 새 파일을 반영하는 커밋까지 해야 한다.

Python에서는 DataFusion 쿼리 결과를 Arrow 테이블로 받아 [PyIceberg의 append](https://py.iceberg.apache.org/api/#write-to-a-table)에 넘기는 방법이 있다. Rust라면 [iceberg-rust의 TableProvider](https://docs.rs/iceberg-datafusion/latest/iceberg_datafusion/table/)를 붙일 수 있다. 카탈로그에 연결한 테이블은 쓰기가 가능하고 특정 스냅샷을 고정해서 보는 테이블은 읽기 전용이다.

### 이중화와 분산 실행

실행 프로그램을 두 개 띄워도 한쪽에서 돌던 쿼리를 다른 쪽이 자동으로 이어받지는 않는다. [Ballista](https://github.com/apache/datafusion-ballista)는 DataFusion 쿼리를 여러 노드에 나눠서 실행하는 프로젝트다. 파이프라인의 실패한 단계를 어디서부터 다시 돌릴지는 별도 문제다.

가령 Iceberg에 커밋한 직후에 프로그램이 죽어서 작업 성공 여부를 기록하지 못했다면 어떻게 될까? 그대로 재시도하면 같은 데이터를 한 번 더 추가할 수 있다. 이 경우엔 도구 쪽에서 이전 쓰기가 반영됐는지 확인할 방법이 필요하다.

### 실시간 처리

[Arroyo](https://github.com/ArroyoSystems/arroyo)는 실시간으로 들어오는 데이터를 처리하는 분산 스트리밍 엔진이다. [의존성](https://github.com/ArroyoSystems/arroyo/blob/master/Cargo.toml)을 보면 DataFusion을 포크해서 쓴다.

실시간 파이프라인이라면 SQL을 실행하는 것 외에도 입력을 어디까지 읽었는지 저장하고 장애가 나면 거기서부터 복구해야 한다. 이걸 직접 구현할지 기존 스트리밍 엔진에 맡길지도 따로 봐야 한다.

## 정리

수십 GB 정도의 파일을 읽고 검증하는 일이라면 DuckDB로 먼저 돌려 보고, 데이터 소스를 읽는 방식까지 직접 구현해야 한다면 DataFusion을 써 볼 것 같다. 이번엔 같은 데이터도 조인 방식 하나로 성공 여부가 갈렸다. 100GB를 넘기면 가장 무거운 단계를 실제 동시 실행 건수에 맞춰 재 보고, TB 단위라면 Spark와 Comet도 비교 대상에 넣겠다.
