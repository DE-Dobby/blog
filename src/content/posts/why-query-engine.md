---
title: "조회 엔진을 다시 고르게 된 이유"
pubDatetime: 2026-12-14T18:49:11+09:00
description: "Iceberg 레이크에서 Trino를 쓰다가 StarRocks를 다시 보게 된 이유와, ClickHouse를 후보에서 뺀 이유를 정리했다."
tags: [trino, starrocks, clickhouse, iceberg]
topic: "레이크하우스·테이블 포맷"
series: "Trino에서 StarRocks로"
seriesOrder: 1
---

레이크를 처음 만들 때 조회 엔진은 고민 없이 Trino로 붙였다.
Trino를 쓰면서 크게 불편한 건 없었다.
그런데 Iceberg 쪽을 보다 보니 조회 엔진 목록에 StarRocks가 계속 나왔고, 찾아볼수록 우리 환경에는 StarRocks가 더 맞아 보였다.
그래서 조회 엔진을 다시 골라본 과정을 시리즈로 정리해본다.

> Iceberg + Polaris 레이크에서 조회 엔진을 Trino에서 StarRocks로 바꾼 기록이다.
> 1편은 왜 다시 골랐는지, 다음 편부터는 StarRocks 정리 → 비교 실험 순서다.

---

## 1. 원래 구성

![원래 구성: Spark, PyIceberg 같은 배치가 Iceberg 테이블에 쓰고, Trino는 Polaris catalog를 거쳐 object storage의 Iceberg 테이블을 읽어 분석 쿼리와 대시보드에 쓴다.](./images/why-query-engine/before.svg)

쓰기는 배치가 맡고, Trino는 읽기만 했다.

---

## 2. StarRocks가 더 맞아 보인 이유

Trino에 문제가 있어서 바꾼 게 아니다.
우리 환경 조건에 두 엔진을 대보니 StarRocks 쪽이 더 잘 맞았다.

| 우리 환경 | 내용                                                            |
| --------- | --------------------------------------------------------------- |
| 노드      | 많지 않음                                                       |
| 쓰기      | 배치가 맡음. 조회 엔진은 읽기만 함                              |
| 조회      | 같은 집계를 반복해서 보는 대시보드, 바로 응답해야 하는 API 조회 |

| 항목              | Trino                                                             | StarRocks                                                         |
| ----------------- | ----------------------------------------------------------------- | ----------------------------------------------------------------- |
| 메타 서버 장애    | coordinator가 하나라 죽으면 조회가 멈춤                           | FE를 3대 두면 1대가 죽어도 버팀                                   |
| 노드 활용         | 규모가 커지면 coordinator는 연산에서 빼는 걸 권장                 | FE와 BE를 같이 올려 모든 노드를 연산에 씀                         |
| 원격 storage 읽기 | file system cache를 따로 켜야 함                                  | data cache가 기본으로 켜져 있음(3.3+)                             |
| 반복 조회         | Iceberg MV는 있지만 쿼리가 MV를 쓰게 하려면 MV를 직접 조회해야 함 | Iceberg 위 MV에 query rewrite를 켜면 원래 쿼리를 MV로 바꿔서 실행 |
| 더 빠른 응답      | 레이크만 읽음                                                     | 자주 보는 데이터만 내부 테이블로 옮겨 같은 엔진으로 조회          |

![노드 3개 예시: Trino는 coordinator 1대와 worker 2대로 나뉘어 coordinator가 죽으면 조회가 멈춘다. StarRocks는 모든 노드에 FE와 BE를 함께 올려 1대가 죽어도 버티고 모든 노드를 연산에 쓴다.](./images/why-query-engine/nodes.svg)

Trino가 잘하는 건 Iceberg 쓰기(UPDATE, MERGE)와 많은 connector다.
우리는 쓰기를 배치가 맡고 소스도 거의 Iceberg 하나라서, 이 장점이 덜 필요했다.

> **tradeoff**: StarRocks 4.1은 Iceberg UPDATE, MERGE를 못 한다. 엔진에서 Iceberg에 써야 하면 Trino가 맞다.
> 그리고 Iceberg 위 MV는 원본과 항상 같은 결과를 보장하지 않아서, 갱신 주기를 맞춰 써야 한다.

---

## 3. ClickHouse를 뺀 이유

ClickHouse는 자체 저장소(MergeTree)에 데이터를 넣었을 때 가장 빠르다.
이번 목표는 레이크를 그대로 읽는 것이라 조건이 맞지 않았다.

![데이터가 있는 곳: StarRocks는 Iceberg 테이블을 그대로 읽는다. ClickHouse를 자체 저장소로 쓰면 적재 파이프라인이 생기고 같은 데이터가 두 군데에 있게 된다.](./images/why-query-engine/lake-vs-copy.svg)

- 자체 저장소로 쓰면 같은 데이터가 두 군데 생기고, 적재와 동기화를 따로 관리해야 한다.
- 레이크를 바로 읽는 Polaris 연동은 최근(26.1)에 들어온 기능이다.

> **tradeoff**: 데이터를 자체 저장소로 옮겨 넓은 테이블 하나를 빠르게 집계하는 용도라면 ClickHouse도 좋은 선택이다.

---

## 4. 다음 편

남은 후보는 Trino와 StarRocks 두 개다.
속도만 보고 바꿨다가 Trino로 하던 걸 못 하면 엔진 두 개를 같이 돌려야 한다.
그래서 같은 Iceberg 테이블로 속도와 기능을 같이 재봤다.
결과는 [SeaweedFS + Polaris 위에서 Trino vs StarRocks 비교해보기](/blog/posts/trino-vs-starrocks-seaweedfs-polaris/)에 있고, StarRocks 자체는 [StarRocks 정리](/blog/posts/starrocks/)에 정리해뒀다.

---

## 참조

- [Trino - Iceberg connector](https://trino.io/docs/current/connector/iceberg.html)
- [Trino - File system cache](https://trino.io/docs/current/object-storage/file-system-cache.html)
- [StarRocks - Iceberg catalog](https://docs.starrocks.io/docs/data_source/catalog/iceberg/iceberg_catalog/)
- [StarRocks - Data Cache](https://docs.starrocks.io/docs/data_source/data_cache/)
- [StarRocks - 데이터 레이크 MV 가속](https://docs.starrocks.io/docs/using_starrocks/async_mv/use_cases/data_lake_query_acceleration_with_materialized_views/)
- [Trino - Node scheduler properties](https://trino.io/docs/current/admin/properties-node-scheduler.html)
- [ClickHouse - Polaris catalog](https://clickhouse.com/docs/use-cases/data-lake/polaris-catalog)
