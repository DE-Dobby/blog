---
title: "SeaweedFS + Polaris 위에서 Trino vs StarRocks 비교해보기"
pubDatetime: 2026-11-27T10:12:18+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "SeaweedFS와 Polaris 위에 Iceberg 테이블을 올리고 TPC-H SF10으로 Trino와 StarRocks를 같은 조건에서 비교한 뒤 3대 운영 기준으로 조회 엔진을 골라봤다."
tags: [seaweedfs, polaris, iceberg, trino, starrocks, benchmark]
topic: "레이크하우스·테이블 포맷"
featured: true
---

SeaweedFS를 정리하다 보니 실제로 Iceberg storage로 쓸 수 있는지 궁금해졌다.
그래서 SeaweedFS 위에 Iceberg 테이블을 만들고, catalog는 Polaris로, 조회는 Trino와 StarRocks로 붙여봤다.
최종 목표는 운영에서 3대로 구성할 때 조회 엔진을 뭘로 할지 정하는 것이다.

결론부터 말하면 연동은 설정 몇 개만 맞추면 붙는다. 같은 테이블을 읽었을 때 warm 기준으로 StarRocks가 약 1.9배 빨랐다.
3대 운영까지 생각하면 조회 엔진은 StarRocks 쪽이 맞다고 본다. 다만 Iceberg에 쓰는 작업이 많거나 여러 소스를 엮어야 하면 Trino가 낫다.

> 이번 실험은 **같은 Iceberg 테이블**을 두 엔진이 번갈아 읽는 구조다.
> 데이터는 한 번만 적재하고, 엔진은 한 번에 하나만 띄워서 같은 CPU, 메모리 한도로 쟀다.
> 측정은 단일 노드에서 했고, 3대 운영 부분은 측정이 아니라 구조를 보고 한 예상이다.

---

## 1. 실험 설정

```
TPC-H SF10 생성 (Trino tpch connector)
  ↓  CTAS
Iceberg 테이블 (Parquet, ZSTD)
  ├── catalog : Apache Polaris 1.9.0 (REST, metastore는 Postgres)
  └── storage : SeaweedFS 4.55 (S3 gateway)
  ↓
같은 snapshot을 두 엔진이 조회
  ├── Trino 484 (Iceberg connector)
  └── StarRocks 4.1.8 (Iceberg external catalog)
```

| 항목        | 내용                                                                 |
| ----------- | -------------------------------------------------------------------- |
| 엔진 리소스 | Trino, StarRocks 각 8 CPU / 16GB. 한 번에 하나만 실행                |
| 나머지      | SeaweedFS, Polaris, Postgres는 남은 리소스(약 2 CPU / 8GB)를 나눠 씀 |
| 데이터      | TPC-H SF10, 8개 테이블, 8,658만 row, 파일 45개, 2.07GiB              |
| 쿼리        | TPC-H 22개                                                           |
| 측정        | 쿼리마다 cold 1회 + warm 3회 (warm은 중앙값)                         |
| cold 정의   | 엔진을 새로 띄우고 OS page cache를 비운 뒤 첫 실행                   |
| 엔진 설정   | 기본값 + 연동에 필요한 것만                                          |

TPC-H는 주문, 부품, 공급사 데이터를 가지고 "분기별 매출", "배송이 늦은 공급사" 같은 업무 질문 22개를 SQL로 던지는 분석용 벤치마크다.

| 테이블         | 내용                                 | SF10 row 수 |
| -------------- | ------------------------------------ | ----------: |
| lineitem       | 주문 상세 (주문 하나에 상품 여러 줄) |  약 6,000만 |
| orders         | 주문                                 |     1,500만 |
| partsupp       | 부품별 공급사, 공급가                |       800만 |
| part           | 부품                                 |       200만 |
| customer       | 고객                                 |       150만 |
| supplier       | 공급사                               |        10만 |
| nation, region | 국가, 대륙                           |       25, 5 |

쿼리는 lineitem 하나만 scan해서 집계하는 단순한 것부터, 테이블 6~8개를 join하고 subquery가 겹친 것까지 섞여 있다.

쿼리 텍스트는 두 엔진에 같은 걸 썼다.
StarRocks가 `substring(x from 1 for 2)` 문법을 파싱하지 못해서 Q22만 `substring(x, 1, 2)`로 바꿨다.

---

## 2. 연동하면서 막힌 곳

숫자보다 여기서 시간이 더 걸렸다.

| 증상                                                 | 원인                                                     | 해결                                          |
| ---------------------------------------------------- | -------------------------------------------------------- | --------------------------------------------- |
| Polaris bootstrap 실패 `no schema has been selected` | JDBC 연결에서 기본 schema가 안 잡힘. 근본 원인은 못 찾음 | JDBC URL에 `currentSchema=public` 지정        |
| vending을 켜면 테이블 생성이 `StsException 503`      | 기본 구성 SeaweedFS는 STS(AssumeRole)를 처리 안 함       | `stsUnavailable=true`로 끄고 엔진에 정적 key  |
| Polaris가 S3에 연결 못 함                            | client용 주소를 Polaris 자신도 쓰려고 함                 | `endpoint`와 `endpointInternal`을 분리        |
| Trino `DROP TABLE`이 Forbidden                       | Trino는 purge까지 요청하는데 Polaris가 기본으로 막음     | `polaris.config.drop-with-purge.enabled=true` |
| 표준 쿼리 컬럼명이 안 맞음                           | tpch connector 기본 컬럼명에 접두사 없음                 | `tpch.column-naming=STANDARD`                 |

### 2-1. Credential vending이 안 되는 이유

Polaris는 원래 엔진이 테이블을 열 때 AWS STS로 그 테이블 경로에만 권한이 있는 임시 자격증명을 만들어 준다.
SeaweedFS는 기본 구성에서 STS를 처리하지 않아서 이 흐름이 503으로 막힌다.

그래서 vending을 끄고 역할을 이렇게 나눴다.

| 누가              | 무엇을                               | 자격증명                    |
| ----------------- | ------------------------------------ | --------------------------- |
| Polaris           | `metadata.json` 쓰기                 | Polaris 환경변수에 넣은 key |
| Trino / StarRocks | data, manifest 읽기 (Trino는 쓰기도) | 각 catalog 설정의 정적 key  |

의외였던 건 catalog 서버인 Polaris도 S3에 직접 쓴다는 점이다. Polaris에 key를 안 주면 `CREATE TABLE`에서 실패한다.

> **tradeoff**: vending을 끄면 테이블 단위로 권한을 좁힐 수 없다. 엔진이 버킷 전체 key를 들고 있게 된다. SeaweedFS에 advanced IAM 설정을 하면 STS가 될 수도 있는데, 이번에는 확인하지 못했다.

### 2-2. StarRocks catalog 설정에서 헷갈린 것

| 항목                        | 주의할 점                                                           |
| --------------------------- | ------------------------------------------------------------------- |
| `iceberg.catalog.uri`       | `/api/catalog`까지만 쓴다. `/v1`은 client가 붙인다                  |
| `iceberg.catalog.warehouse` | S3 경로가 아니라 Polaris catalog 이름                               |
| `oauth2.scope`              | `PRINCIPAL_ROLE:ALL`을 명시 (Trino도 같음)                          |
| path-style                  | SeaweedFS는 path-style로만 붙어서 Polaris, Trino, StarRocks 모두 켬 |
| region                      | SeaweedFS에선 의미 없지만 AWS SDK가 요구해서 `us-east-1`            |

---

## 3. 결과

![Trino와 StarRocks TPC-H SF10 실행 시간 비교 다이어그램: TPC-H SF10 22개 쿼리 합계. cold 합계는 Trino 484 63.56초, StarRocks 4.1.8 41.90초. warm 합계(중앙값)는 Trino 18.71초, StarRocks 9.81초. 짧을수록 빠르다.](./images/trino-vs-starrocks-seaweedfs-polaris/tpch-totals.svg)

| 엔진            | cold 합계 | warm 합계 (중앙값) |
| --------------- | --------: | -----------------: |
| Trino 484       |    63.56s |             18.71s |
| StarRocks 4.1.8 |    41.90s |              9.81s |

88번 실행 모두 실패나 timeout 없이 끝났다. 22개 쿼리 결과는 두 엔진에서 row 수와 checksum이 모두 같았다.

---

## 4. 쿼리별로 보면

차이가 크거나 특이했던 쿼리만 골랐다.

| 쿼리 | 어떤 질문인지                                                                  | SQL 특징                                                                                | Trino warm | StarRocks warm | 비율 |
| ---- | ------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- | ---------: | -------------: | ---: |
| Q17  | 주문 수량이 그 부품 평균의 20%도 안 되는 소량 주문을 없애면 매출이 얼마나 줄까 | lineitem + part, 부품마다 평균을 다시 구하는 상관 subquery                              |      1.74s |          0.35s | 5.0x |
| Q04  | 약속한 날짜보다 늦게 도착한 상품이 있는 주문이 우선순위별로 몇 건인가          | orders에 lineitem `EXISTS` subquery                                                     |      0.72s |          0.24s | 3.0x |
| Q12  | 배송 방법별로 긴급 주문과 일반 주문이 몇 건인가                                | orders + lineitem join, `CASE`로 나눠서 집계                                            |      0.68s |          0.25s | 2.8x |
| Q21  | 여러 공급사가 같이 납품한 주문에서, 혼자만 늦게 보낸 공급사는 누구인가         | 테이블 4개 + lineitem을 `EXISTS`와 `NOT EXISTS`로 두 번 더 참조. 22개 중 가장 복잡한 편 |      1.83s |          0.73s | 2.5x |
| Q18  | 한 주문에 수량 300개 넘게 산 대량 구매 고객 상위 100명                         | customer + orders + lineitem, `GROUP BY ... HAVING` 결과를 `IN` subquery로 사용         |      1.08s |          1.01s | 1.1x |
| Q01  | 반품 여부, 배송 상태별 수량, 금액, 할인 합계                                   | lineitem 하나만 전체 scan해서 집계. join 없음                                           |      0.56s |          0.64s | 0.9x |

- StarRocks가 크게 앞선 쿼리(Q17, Q04, Q21)는 모두 subquery가 들어간 쿼리였다.
- Q21은 cold에서 차이가 더 컸다 (6.88s vs 2.30s).
- 반대로 join 없이 큰 테이블 하나를 scan해서 집계하는 Q01은 Trino가 조금 빨랐다.
- 대량 집계 결과를 다시 join하는 Q18은 거의 비슷했다.

subquery가 있는 쿼리에서 차이가 컸다는 건 보이는데, 왜 그런지는 query profile을 안 봐서 모른다.
subquery를 join으로 바꾸는 방식이나 join 순서를 정하는 optimizer 차이일 거라고 짐작만 하고 있다.

---

## 5. 한계

- SF10(2.07GiB)은 8 CPU 엔진에 작은 데이터다. warm은 대부분 1초 안에 끝나서, 차이 상당 부분이 쿼리당 고정 비용(실행 계획, Polaris 호출, manifest 읽기)일 수 있다.
- StarRocks는 data cache가 기본으로 켜져 있고, Trino는 따로 cache를 켜지 않았다. warm 결과에 이 차이가 들어 있다.
- cold에는 엔진이 막 뜬 직후의 비용(JIT, catalog 연결, 토큰 발급)이 섞여 있다.
- 노드가 하나라 network shuffle이 없다. SeaweedFS도 같은 노드에 있어서 storage 왕복 비용이 실제보다 훨씬 작다.
- 전체 측정을 한 세트만 돌려서 분산은 재지 않았다.
- StarRocks는 FE와 BE를 한 컨테이너에 띄워서 16GB를 둘이 나눠 썼다. 기본값 그대로 뒀다.

---

## 6. 3대로 운영하면 어떻게 될까 (예상)

여기부터는 측정이 아니라 구조를 보고 예상한 내용이다.

```
          node1            node2            node3
SeaweedFS master(Raft)     master(Raft)     master(Raft)
          volume           volume           volume
          filer + S3       filer + S3       filer + S3
Polaris   polaris          polaris          (metastore: Postgres)
Trino     coordinator      worker           worker
StarRocks FE(leader)+BE    FE(follower)+BE  FE(follower)+BE
```

### 6-1. 단일 노드 결과에서 바뀌는 것

| 항목             | 단일 노드                         | 3대 운영 (예상)                                                                   |
| ---------------- | --------------------------------- | --------------------------------------------------------------------------------- |
| storage 읽기     | 같은 노드라 왕복 비용이 거의 없음 | 데이터 일부가 다른 노드에 있어서 network를 탄다                                   |
| join, 집계       | shuffle 없음                      | 노드 사이 shuffle이 생김                                                          |
| 쿼리당 고정 비용 | 작음                              | 노드 간 scheduling이 붙어서 조금 늘어남                                           |
| 적재             | 한 벌만 씀                        | SeaweedFS replication을 켜면 모든 replica에 써야 성공(W=N)이라 쓰기 비용이 늘어남 |

### 6-2. 성능은 어떻게 될까

- SF10 정도 데이터면 3대로 늘려도 빨라지지 않을 가능성이 크다. 지금도 warm이 대부분 1초 안에 끝나는데, network와 scheduling 비용이 그 위에 붙는다.
- scale-out 효과는 데이터가 한 노드 메모리를 넘는 규모(SF100 이상)부터 보일 거라고 본다.
- 두 엔진 차이는 warm에서 더 벌어질 수 있다. storage가 원격이 되면 Trino는 매번 network로 읽고, StarRocks는 BE local data cache가 그 비용을 가려준다.
- Trino도 file system cache(`fs.cache.enabled`)를 켜면 worker local disk에 파일을 캐시한다. 운영 비교라면 이걸 켜고 비교해야 공정하다.

### 6-3. 장애가 나면

| 컴포넌트          | 1대가 죽으면 (예상)                                                                                        |
| ----------------- | ---------------------------------------------------------------------------------------------------------- |
| SeaweedFS master  | Raft 3대라 1대까지는 버팀                                                                                  |
| SeaweedFS volume  | replica가 있으면 읽기는 됨. 빠진 replica는 자동 복구가 안 되고 `volume.fix.replication`으로 직접 고쳐야 함 |
| Polaris           | 서버는 여러 대 두면 됨. 대신 metastore Postgres가 단일 장애 지점이 됨                                      |
| StarRocks FE      | 3대(leader 1 + follower 2)라 1대까지는 버팀                                                                |
| StarRocks BE      | Iceberg를 읽는 구조라 데이터 손실은 없음. 죽은 노드의 cache만 사라짐                                       |
| Trino coordinator | 클러스터에 coordinator는 하나. 문서에 failover 얘기가 없고, 죽으면 쿼리를 못 받음                          |
| Trino worker      | `retry-policy=TASK` + exchange manager를 켜면 다른 worker가 이어받음                                       |

---

## 7. 결론: Trino냐 StarRocks냐

3대 운영 기준으로 비교하면 이렇다.

| 항목                        | Trino                                                                                                           | StarRocks                                               |
| --------------------------- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| 이번 측정 (warm 합계)       | 18.71s                                                                                                          | 9.81s                                                   |
| 3대에서 compute로 쓰는 노드 | coordinator를 따로 두면 2대. coordinator에서도 돌릴 수는 있지만 규모가 커지면 성능에 안 좋다고 문서에 적혀 있음 | 3대 모두 (FE와 BE를 같이 올림)                          |
| 메타 서버 장애              | coordinator 하나라 단일 장애 지점                                                                               | FE 3대라 1대까지 버팀                                   |
| 원격 storage 비용 가리기    | `fs.cache.enabled`를 켜야 함                                                                                    | data cache 기본 켜짐                                    |
| 반복 쿼리 가속              | 결과 재사용 기능 없음                                                                                           | Iceberg 위 materialized view, query rewrite             |
| Iceberg 쓰기                | INSERT, UPDATE, DELETE, MERGE 지원                                                                              | INSERT(3.1+), DELETE(4.1+). UPDATE, MERGE는 문서에 없음 |
| 다른 소스 연결              | connector가 훨씬 많음                                                                                           | Hive, Iceberg, Hudi, Delta Lake, Paimon, JDBC, ES 정도  |
| 긴 배치 쿼리 안정성         | fault-tolerant execution                                                                                        | 해당 기능 없음                                          |

정리하면 이렇다.

- Iceberg 테이블을 조회하는 용도, 특히 대시보드나 반복 조회가 많은 경우라면 **StarRocks**를 고른다. 측정에서도 빨랐고, 3대에서 FE HA와 data cache가 기본으로 따라온다. 노드 3대를 전부 compute로 쓸 수 있다는 점도 크다.
- Iceberg에 쓰는 작업(UPDATE, MERGE)을 쿼리 엔진에서 해야 하거나, RDB나 Kafka 같은 여러 소스를 한 쿼리로 엮어야 하면 **Trino**가 맞다.
- 쓰기는 Spark나 Flink가 맡고 쿼리 엔진은 조회만 하는 구성이라면, StarRocks로 가는 게 자연스럽다.

> **tradeoff**: 이 결론은 Trino cache를 끈 단일 노드 측정 + 3대 구조 예상에 기대고 있다. 확정하기 전에 실제 3대에서 SF100 이상, Trino `fs.cache.enabled`를 켠 상태로 한 번 더 재봐야 한다.

---

## 참조

- [SeaweedFS GitHub](https://github.com/seaweedfs/seaweedfs)
- [SeaweedFS Wiki - Replication](https://github.com/seaweedfs/seaweedfs/wiki/Replication)
- [Apache Polaris](https://polaris.apache.org/)
- [Trino - Iceberg connector](https://trino.io/docs/current/connector/iceberg.html)
- [Trino - Deploying Trino](https://trino.io/docs/current/installation/deployment.html)
- [Trino - Fault-tolerant execution](https://trino.io/docs/current/admin/fault-tolerant-execution.html)
- [Trino - File system cache](https://trino.io/docs/current/object-storage/file-system-cache.html)
- [StarRocks - Iceberg catalog](https://docs.starrocks.io/docs/data_source/catalog/iceberg/)
- [StarRocks - Iceberg DML](https://docs.starrocks.io/docs/data_source/catalog/iceberg/DML/)
- [StarRocks - Architecture](https://docs.starrocks.io/docs/introduction/Architecture/)
- [TPC-H](https://www.tpc.org/tpch/)

---

> 이 글은 velog에 올렸던 「SeaweedFS + Polaris 위에서 Trino vs StarRocks 비교해보기」(2026-11-27)를 다듬은 글입니다.
