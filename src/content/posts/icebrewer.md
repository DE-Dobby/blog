---
title: "오픈소스 개발기 1: Icebrewer를 만든 이유와 첫 버전"
series: "오픈소스 개발기"
seriesOrder: 1
pubDatetime: 2026-12-23T16:47:00+09:00
description: "파일과 데이터베이스 테이블을 가공해 Apache Iceberg에 적재하는 일을 컴퓨터 한 대에서 간단히 하려고 만드는 오픈소스 도구, Icebrewer를 소개한다."
tags: [icebrewer, iceberg, datafusion, pyiceberg, python, opensource]
topic: "레이크하우스·테이블 포맷"
ogImage: "./images/icebrewer/editor.png"
draft: false
---

> **데이터를 내려서, 맛보고, Apache Iceberg에 담으세요**

## 왜 만들었나

처음 계기는 회사에서 본 모습이었다. 여러 분석가가 각자 자기 컴퓨터에서 작업하다 보니 데이터가 여기저기 흩어져 있었다. 데이터 플랫폼을 구축하던 때였는데, 정해진 데이터 레이크에 먼저 적재하고 나서 분석하는 흐름이 분석가에게는 불편해 보였다.

예전에 배치 데이터 파이프라인 솔루션을 만들면서 아쉬웠던 점도 남아 있었다. 그래서 흩어진 파일을 [Apache Iceberg](https://iceberg.apache.org/) 테이블로 모을 수 있는, 간단하게 쓰는 오픈소스를 만들고 싶었다. 당장은 배치만 되지만, 직접 운영해 보면서 실시간 처리 등 여러 기능을 추가하며 넓혀 갈 계획이다.

## Icebrewer 소개

이름은 Iceberg와 brewer(커피를 내리는 사람이나 도구)를 합쳤다. 커피를 내리듯 원본 데이터를 붓고, 변환을 거쳐 내리고, 미리 보기로 맛본 다음 Iceberg에 담는다. 맨 위의 태그라인이 이 순서 그대로다. 로고는 빙산 모양 드리퍼에서 얼음이 떨어지는 모습이다.

<img src="/blog/images/icebrewer/logo.svg" alt="Icebrewer 로고: 빙산 모양 드리퍼에서 얼음이 떨어진다" width="72" height="72" style="display:block;margin:1.5rem auto;border:0" />

Icebrewer는 데이터를 **수집**하고, **변환**하고, Iceberg 테이블로 **제공**하는 일을 브라우저에서 그래프로 만드는 도구다. 그래프는 YAML 파일 하나로 저장되고, 같은 파일을 명령줄에서도 실행한다. 각자 손으로 하던 가공이 파일로 남으니 다시 돌리거나 Git으로 주고받을 수 있다.

<figure class="scene-video">
  <video autoplay loop muted playsinline preload="metadata" width="1394" height="1610" style="aspect-ratio:1394/1610;background:#fff" poster="/blog/images/icebrewer/pipeline-poster.jpg" aria-label="주문, 회원, 상품 파일을 읽어 거르고 조인하고 합계를 낸 뒤 Iceberg 테이블 세 개에 적재하는 실행 화면">
    <source src="/blog/images/icebrewer/pipeline.webm" type="video/webm" />
    <img src="/blog/images/icebrewer/pipeline-poster.jpg" alt="원본 파일 세 개에서 Iceberg 테이블 세 개까지 이어진 작업 그래프. 모든 단계가 끝나 있다" width="1394" height="1610" />
  </video>
  <figcaption>파일 세 개를 읽어 변환하고 Iceberg 테이블 세 개에 담는 실제 실행 화면</figcaption>
</figure>

- 로컬 파일, PostgreSQL, MySQL, S3(실험 단계), Iceberg 스냅샷을 읽는다.
- 열 정리, 필터, 중복 제거, 조인, 합치기, 집계를 화면에서 고르거나 SQL로 쓴다.
- 적재하기 전에 테이블이 어떻게 바뀌는지 미리 본다.

결과를 담는 곳은 Iceberg뿐이다. 팀에서 정한 데이터 레이크가 있으면 그 REST 카탈로그에 연결해 적재한다.

## 주문 파일 하나를 테이블로

앞의 실행 화면은 원본이 여러 개인 작업이다. 여기서는 파일 하나짜리 작은 작업을 처음부터 따라가 본다.

Dobby의 컴퓨터에 가게 주문 파일이 날짜별로 하나씩 쌓인다고 해 보자. `orders/` 폴더 안의 하루치 파일은 이렇게 생겼다.

```text
order_id,order_date,item,amount,status
122201,2026-12-22,아메리카노,4500,paid
122202,2026-12-22,라떼,5000,paid
122203,2026-12-22,베이글,3800,cancelled
...
```

여기서 결제된 주문만 골라 상품별로 건수와 금액을 더한 뒤 `dobby.daily_sales` 테이블에 넣는다. 작업 파일 `sales.yaml`은 이게 전부다.

```yaml
name: Dobby 매출
run_date: { days_ago: 1, timezone: Asia/Seoul }
collect:
  orders: orders/{run_date}.csv
transform:
  paid:
    title: 결제된 주문
    from: orders
    filter: status = 'paid'
  by_item:
    title: 상품별 합계
    from: paid
    group_by: { order_date: order_date, item: item }
    metrics: { orders: count(*), amount: sum(amount) }
serve:
  dobby.daily_sales:
    from: by_item
    mode: replace_date
    date_column: order_date
```

편집기에서 열면 단계가 위에서 아래로 이어진다. 필터는 SQL을 쓰지 않고 열, 비교 방법, 값을 골라 만들 수 있고, 몇 행이 남는지 바로 보인다.

![필터 단계를 선택한 편집기. 주문 파일, 결제된 주문, 상품별 합계, dobby.daily_sales가 이어지고 오른쪽에 조건과 남는 행 수가 보인다](./images/icebrewer/editor.png)

**미리 보기**를 누르면 원본을 읽어 변환까지 해 보지만 테이블에는 쓰지 않는다. 테이블에는 그제 치 3행을 미리 넣어 두었다. 어제 날짜는 0행에서 3행이 되고 다른 날짜는 그대로라고 알려 준다.

![적재 전 미리 보기. 기준일자의 행이 0행에서 3행이 되고 다른 날짜는 그대로이며, 들어올 세 행이 보인다](./images/icebrewer/preview.png)

**실행**을 누르면 원본을 다시 읽어 적재한다. 테이블 카드를 선택하면 스냅샷 기록과 지금 들어 있는 행을 볼 수 있다.

![실행 결과. dobby.daily_sales에 스냅샷 두 개와 이틀 치 6행이 보인다](./images/icebrewer/result.png)

명령줄에서는 미리 보기가 `verify`, 실행이 `run`이다.

```sh
icebrewer verify sales.yaml
icebrewer run sales.yaml
```

### 기준일자

`run_date`에 `days_ago: 1`을 적었으니 그냥 실행하면 **어제** 파일을 읽고 테이블에서 어제 행만 교체한다. 다른 날짜를 넣어야 하면 작업 파일은 두고 이번 실행에만 지정한다.

```sh
icebrewer run sales.yaml --date 2026-12-21
```

같은 날짜를 다시 실행해도 행이 두 번 들어가지 않는다. 그날 것만 새로 바뀐다. 편집기에서는 이미 적재한 날짜라고 먼저 알려 준다.

![실행 창. 기준일자를 고를 수 있고 이미 적재한 날짜라 그날 데이터만 교체된다는 안내가 있다](./images/icebrewer/run-date.png)

## 기술 선택

| 정한 것           | 비교한 것      | 고른 이유                             |
| ----------------- | -------------- | ------------------------------------- |
| 엔진: DataFusion  | DuckDB, Polars | 부품을 바꾸고 넓힐 수 있다            |
| 쓰기: PyIceberg   | Spark          | JVM 없이 브랜치까지 쓸 수 있다        |
| 언어: Python      | Rust           | 필요한 Iceberg 쓰기 기능을 쓸 수 있다 |
| 상태 저장: SQLite | DB 서버        | 서버 없이 바로 시작한다               |

[앞 글](/blog/posts/apache-datafusion/)에서는 수십 GB 파일이면 DuckDB를 먼저 돌려 보겠다고 적었다. 그런데도 DataFusion을 고른 건 속도 때문이 아니다. 그때 비교와 중복 검사는 비슷했고, 그룹별 상위 10개는 DuckDB가 더 빨랐고 메모리도 덜 썼다. DuckDB는 REST 카탈로그를 붙이면 SQL만으로 Iceberg에 쓸 수 있는 게 강점인데, Icebrewer에는 브랜치에 먼저 쓰고 검사한 뒤 반영하는 과정이 필요하다. 만들기 시작할 때 DuckDB의 브랜치 쓰기는 [아직 병합 전인 PR](https://github.com/duckdb/duckdb-iceberg/pull/1942)이었다. 어느 엔진이든 쓰기는 PyIceberg에 맡겨야 했고, 그렇다면 부품을 바꾸고 넓힐 수 있는 DataFusion이 낫다고 봤다.

PyIceberg는 추가, 전체 교체, 브랜치에 먼저 쓰기를 Python에서 할 수 있다. 전부 Rust로 만들면 실행 파일 하나가 되지만, 만들기 시작할 때 iceberg-rust에는 [전체 교체](https://github.com/apache/iceberg-rust/pull/3300)와 [브랜치 쓰기](https://github.com/apache/iceberg-rust/pull/3976)가 아직 없었다. 무거운 계산은 Rust로 만든 DataFusion이 하니 Python을 써도 속도에서 잃는 건 적을 것으로 봤다. 대신 Python 환경이 필요한데, `uv tool install`이면 어렵지 않게 갖출 수 있다.

로컬 카탈로그와 등록한 작업, 실행 기록은 프로젝트 폴더의 SQLite에 둔다. 한 사람이 컴퓨터 한 대에서 쓰는데 DB 서버부터 띄울 필요는 없다. REST 카탈로그를 연결해도 작업과 실행 기록은 각자의 SQLite에 남아서, 여러 사람의 기록이 한곳에 모이지는 않는다.

## 신경 쓴 부분

### 테이블마다 커밋 한 번

테이블마다 결과를 임시 브랜치에 먼저 써서 검사하고, 통과하면 `main`에 한 번에 반영한다. 검사에 실패하면 테이블은 이전 그대로다. 새 테이블은 첫 데이터와 함께 생긴다.

대신 **여러 테이블을 묶어서 한 번에 반영하지는 않는다.** 두 번째 테이블에서 실패하면 첫 번째 테이블은 이미 바뀐 상태다.

### 실패하면 이어서 실행

[DataFusion 글](/blog/posts/apache-datafusion/)에 적었던 고민이 있다. Iceberg에 커밋한 직후에 프로그램이 죽으면, 다시 실행할 때 같은 데이터를 또 넣을 수 있다.

Icebrewer는 스냅샷에 실행 ID를 함께 남긴다. `--resume`은 같은 실행 ID를 써서, 그 ID의 스냅샷이 있는 테이블은 건너뛰고 남은 것만 적재한다.

![첫 실행에서 첫째 테이블은 커밋되고 둘째는 검사에 실패한다. 이어서 실행하면 첫째는 건너뛰고 둘째만 커밋한다](./images/icebrewer/resume.svg)

처음부터 새로 실행하면 실행 ID가 달라지니, 추가(`append`) 방식 테이블에는 같은 행이 다시 들어갈 수 있다.

### 하루만 안전하게 교체

`replace_date`는 기준일자 행이 있는 데이터 파일을 찾아서, 그 안의 다른 날짜 행은 새 데이터와 함께 다시 쓴다. 이전 파일을 빼고 새 파일을 넣는 건 커밋 한 번이라, 중간에 지우기만 하고 끝나는 상태가 생기지 않는다.

![D-1을 교체할 때 D-1이 든 파일 B만 파일 C로 바꾸고 파일 A는 그대로 둔다](./images/icebrewer/replace-day.svg)

들어온 행이 하나도 없거나, 다른 날짜나 빈 날짜가 섞여 있으면 아무것도 쓰지 않는다. 빈 파일을 읽었다고 그날 데이터가 지워지지는 않는다.

## 아직 안 되는 것

> 덧붙임: 0.5.0에는 예약 실행과 로그인이 생겨 여러 사람이 함께 쓸 수 있다. 아래는 0.1.0을 기준으로 쓴 내용이다. 달라진 점은 [2편](/blog/posts/icebrewer-0-5/)에 있다.

지금은 **0.1.0 Alpha**다.

- **컴퓨터 한 대, 한 사람용이다.** 원본과 중간 결과가 함께 메모리에 들어가야 한다.
- **지금은 배치만 된다.** 스케줄러도 없어서 cron이나 Airflow에서 명령줄을 호출해야 한다.
- **Iceberg에만 적재한다.**
- **로그인이 없다.** 공유 서버에 띄우지 말고 내 컴퓨터에서 써야 한다.
- **Windows는 지원하지 않는다.**

## 써 보려면

macOS나 Linux에 Python 3.11~3.14와 [uv](https://docs.astral.sh/uv/)가 있으면 된다.

```sh
uv tool install icebrewer
```

PostgreSQL, MySQL, S3를 읽으려면 필요한 부품을 함께 적는다. 예를 들어 PostgreSQL과 S3라면 이렇게 설치한다. MySQL은 `mysql`이라고 적는다.

```sh
uv tool install "icebrewer[postgres,s3]"
```

`icebrewer init my-pipeline`으로 예제 프로젝트를 만들고, 그 폴더에서 `icebrewer ui --lang ko`를 실행하면 한국어 화면이 열린다. 코드와 문서는 [GitHub](https://github.com/DE-Dobby/Icebrewer)에 있다.
