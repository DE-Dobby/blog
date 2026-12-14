---
title: "StarRocks 정리: 구조, 테이블 타입, External Catalog"
pubDatetime: 2026-11-27T08:36:51+09:00
modDatetime: 2026-12-14T00:00:00+09:00
description: "Doris에서 갈라져 나온 MPP OLAP 데이터베이스 StarRocks의 FE/BE/CN 구조, 테이블 타입, 적재 방법, Iceberg external catalog와 MV를 정리했다."
tags: [starrocks, olap, lakehouse, iceberg]
topic: "레이크하우스·테이블 포맷"
series: "Trino에서 StarRocks로"
seriesOrder: 2
---

> 2026년 11월, StarRocks 4.1 문서 기준으로 정리한 내용이다.

Iceberg, Paimon 쪽을 보다 보면 조회 엔진 목록에 StarRocks가 빠지지 않고 나온다.
이름은 계속 봤는데 어떤 구조인지, Doris랑은 무슨 관계인지 제대로 본 적이 없다.
그래서 StarRocks가 뭔지, 어떻게 돌아가는지 정리해본다.

> StarRocks는 MPP 구조의 OLAP 데이터베이스다.
> 자체 저장소에 데이터를 넣어서 쓸 수도 있고, Iceberg나 Hive 같은 외부 테이블을 catalog로 붙여서 쿼리 엔진처럼 쓸 수도 있다.
> MySQL 프로토콜과 호환되고, Apache 2.0 라이선스의 Linux Foundation 프로젝트다.

---

## 1. 어디서 왔나

StarRocks는 2020년에 Apache Doris를 fork해서 시작했다. 처음 이름은 DorisDB였고 나중에 StarRocks로 바꿨다.
개발을 주도한 회사는 CelerData(지금은 PhoenixAI로 이름이 바뀜)이고, 2023년 초에 프로젝트를 Linux Foundation에 기증했다.

Doris 코드를 얼마나 새로 썼는지는 출처마다 숫자가 달라서 여기엔 적지 않는다.

공식 문서가 내세우는 특징은 아래와 같다.

| 특징                             | 내용                                                        |
| -------------------------------- | ----------------------------------------------------------- |
| MPP                              | 쿼리 하나를 여러 실행 단위로 쪼개서 여러 노드에서 병렬 실행 |
| Vectorized 실행 엔진             | 데이터를 column 단위로 묶어서 처리. CPU를 더 효율적으로 씀  |
| CBO                              | cascades 계열 cost-based optimizer를 새로 만들었다고 함     |
| 업데이트 가능한 columnar storage | Primary Key 테이블로 실시간 update/delete 지원              |
| Materialized View                | 미리 계산해둔 결과로 쿼리를 자동 rewrite                    |
| Data lake 분석                   | Hive, Iceberg, Hudi, Delta Lake 데이터를 옮기지 않고 조회   |

---

## 2. 구조

컴포넌트는 frontend와 backend 두 종류뿐이다.

```
MySQL client / BI
      ↓
FE (Leader / Follower / Observer)   메타데이터, 쿼리 파싱, 실행 계획
      ↓
BE 또는 CN                          실제 쿼리 실행
      ↓
로컬 디스크(BE) 또는 object storage(CN)
```

| 컴포넌트    | 하는 일                                                                           |
| ----------- | --------------------------------------------------------------------------------- |
| FE Leader   | 메타데이터 읽기/쓰기. Follower 과반에 동기화돼야 쓰기 성공                        |
| FE Follower | 메타데이터 읽기만. Leader 선출에 참여                                             |
| FE Observer | 로그를 replay해서 메타데이터 갱신. 선출에는 참여 안 함. 쿼리 동시성을 늘리는 용도 |
| BE          | 저장과 연산을 같이 함. 데이터는 로컬 디스크                                       |
| CN          | 연산만 하는 stateless 노드. 데이터는 object storage                               |

BE를 쓰느냐 CN을 쓰느냐에 따라 배포 방식이 둘로 나뉜다.

### 2-1. Shared-nothing

![StarRocks shared-nothing 구조](./images/starrocks/shared-nothing.png)
_출처: StarRocks 공식 문서 Architecture_

BE가 데이터를 직접 들고 있다. replica를 여러 벌 둬서 장애에 대비한다.
로컬 디스크에서 바로 읽으니까 latency가 낮다.

### 2-2. Shared-data

![StarRocks shared-data 구조](./images/starrocks/shared-data.png)
_출처: StarRocks 공식 문서 Architecture_

3.0부터 들어온 구조다. 데이터는 object storage(S3, GCS, Azure Blob, MinIO)나 HDFS에 두고, CN은 연산만 한다.
CN이 데이터를 안 들고 있으니까 노드를 늘리고 줄이는 게 빠르다. 문서 표현으로는 "초 단위"다.
대신 매번 원격에서 읽으면 느리니까 CN 로컬 디스크를 cache로 쓴다.

| 구분        | Shared-nothing                  | Shared-data                 |
| ----------- | ------------------------------- | --------------------------- |
| 노드        | FE + BE                         | FE + CN                     |
| 데이터 위치 | BE 로컬 디스크                  | object storage / HDFS       |
| 장애 대비   | replica 여러 벌                 | storage 쪽 내구성에 맡김    |
| 확장        | 노드 추가 후 데이터 재분배 필요 | CN만 추가하면 됨            |
| 장점        | 낮은 latency                    | 저장 비용, 탄력적인 compute |

> **tradeoff**: shared-data는 cache에 있으면 shared-nothing과 비슷한 성능이 나오지만, cache miss가 나면 object storage까지 다녀와야 한다. 그리고 Row Store, Vector index, Partial Update의 column mode 같은 일부 기능은 아직 shared-data에서 지원하지 않는다. (4.1 문서 기준)

---

## 3. 테이블 타입

테이블을 만들 때 타입을 고르는데, 만든 다음에는 바꿀 수 없다.
같은 key를 가진 데이터가 들어왔을 때 어떻게 처리하느냐가 타입마다 다르다.

| 타입                   | 같은 key가 들어오면     | 맞는 용도                     |
| ---------------------- | ----------------------- | ----------------------------- |
| Duplicate Key (기본값) | 그냥 별도 row로 쌓음    | 로그처럼 append만 하는 데이터 |
| Aggregate              | 지정한 집계 함수로 합침 | 미리 집계해두는 통계          |
| Unique Key             | 새 데이터로 교체        | 업데이트가 있는 데이터        |
| Primary Key            | 새 데이터로 교체        | 실시간 update/delete, CDC     |

Unique Key와 Primary Key는 결과만 보면 같은데 내부 동작이 다르다.

| 구분 | Unique Key                       | Primary Key                                                          |
| ---- | -------------------------------- | -------------------------------------------------------------------- |
| 방식 | Merge-On-Read                    | Delete+Insert                                                        |
| 쓰기 | 그냥 쓰면 됨. 단순하고 빠름      | primary key index로 기존 row를 찾아서 삭제 표시(DelVector) 후 insert |
| 읽기 | 읽을 때 여러 버전을 merge해야 함 | 최신 row만 읽으면 됨. predicate, index pushdown 가능                 |

Primary Key 쪽이 쓸 때 일을 더 해두는 대신 읽을 때 빠르다.
문서에서는 Unique Key 대비 쿼리 성능이 3~10배 좋다고 적혀 있는데, 직접 재본 숫자는 아니다.

```sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    dt       DATE   NOT NULL,
    user_id  INT,
    amount   DECIMAL(10, 2)
)
PRIMARY KEY (order_id, dt)
PARTITION BY date_trunc('day', dt)
DISTRIBUTED BY HASH (order_id);
```

> **tradeoff**: primary key index가 메모리를 쓴다. 기본값으로는 디스크에 persist하지만(`enable_persistent_index = true`), key가 길수록 부담이 커져서 VARCHAR보다 INT, BIGINT를 권장한다. 그 외에 encoding된 key 길이는 기본 128 bytes까지, primary key는 테이블 생성 후 변경 불가, partition/bucket 컬럼이 primary key에 포함돼야 한다는 제약이 있다.

---

## 4. 데이터 넣는 방법

source가 어디냐에 따라 방법이 나뉜다.

| 방법               | source                                  | 메모                                              |
| ------------------ | --------------------------------------- | ------------------------------------------------- |
| INSERT INTO SELECT | 내부/외부 테이블, `FILES()`로 원격 파일 | SQL만으로 적재                                    |
| Stream Load        | 로컬 파일 (HTTP)                        | CSV, JSON. 10GB 이하                              |
| Broker Load        | HDFS, S3 등 cloud storage               | 수십~수백 GB 배치                                 |
| Pipe               | HDFS, S3                                | 3.2부터. 100GB~TB 단위, 계속 들어오는 파일도 처리 |
| Routine Load       | Kafka                                   | StarRocks가 직접 consume. CSV, JSON, Avro         |
| Kafka connector    | Kafka                                   | Kafka Connect 쪽에서 밀어넣는 방식                |
| Flink connector    | Flink                                   | 스트리밍 적재                                     |
| Spark connector    | Spark                                   | 배치 적재                                         |

Kafka에서 넣는 방법이 Routine Load와 Kafka connector 두 가지인데, 어떤 기준으로 고르는지는 아직 못 봤다.

---

## 5. External Catalog

StarRocks에 데이터를 넣지 않고 외부 테이블을 바로 조회하는 기능이다. 2.3부터 지원한다.

| 종류             | 설명                                                       |
| ---------------- | ---------------------------------------------------------- |
| Internal catalog | StarRocks 내부 데이터. 클러스터마다 `default_catalog` 하나 |
| External catalog | 외부 metastore에 대한 링크. 데이터는 원래 자리에 그대로    |

지원하는 external catalog는 Hive, Iceberg, Hudi, Delta Lake, Paimon(3.1+), JDBC, Elasticsearch(3.1+), 그리고 여러 포맷을 한 번에 묶는 Unified catalog(3.2+)다.

```sql
CREATE EXTERNAL CATALOG iceberg_rest
PROPERTIES (
    "type" = "iceberg",
    "iceberg.catalog.type" = "rest",
    "iceberg.catalog.uri" = "http://polaris:8181/api/catalog",
    "iceberg.catalog.warehouse" = "my_catalog"
);

SELECT count(*) FROM iceberg_rest.sales.orders;
```

`catalog.database.table` 형식으로 쓰면 되고, 내부 테이블과 외부 테이블을 한 쿼리에서 join할 수도 있다.

Iceberg 쪽은 조회만 되는 게 아니라 쓰기 기능도 버전마다 늘고 있다.

| 버전          | Iceberg 관련 추가                                                                                     |
| ------------- | ----------------------------------------------------------------------------------------------------- |
| 4.0 (2025.10) | hidden partition 테이블 생성/쓰기, `rewrite_data_files`로 compaction, vended credentials              |
| 4.1 (2026.04) | DELETE(position delete 파일 쓰기), TRUNCATE, v3 일부(default value, row lineage), `rewrite_manifests` |

---

## 6. Materialized View

asynchronous materialized view는 쿼리 결과를 미리 계산해서 물리 테이블로 저장해두는 기능이다. 2.4부터 지원한다.

| 항목          | 내용                                                                                               |
| ------------- | -------------------------------------------------------------------------------------------------- |
| base 테이블   | 내부 테이블, 다른 MV, view, external catalog 테이블(Hive, Iceberg, Hudi, Paimon, Delta Lake, JDBC) |
| refresh       | 수동, 주기적, base 테이블 변경 시 자동                                                             |
| query rewrite | 2.5부터. 원본 테이블로 쿼리를 날려도 MV로 바꿔서 실행                                              |
| 생성 위치     | `default_catalog`에만 가능                                                                         |

external catalog와 같이 쓰면, Iceberg 위에 MV를 걸어두고 쿼리는 원본 Iceberg 테이블로 날리는 구성이 된다.
무거운 집계는 StarRocks 내부 저장소에 있는 MV가 받아준다.
4.1부터는 append-only Iceberg 테이블에 대해 incremental refresh도 지원한다.

> **tradeoff**: 외부 테이블은 StarRocks가 데이터 변경을 직접 알 수 없어서, external catalog 기반 MV는 결과의 strong consistency를 보장하지 않는다. JDBC catalog 테이블 기반 MV는 query rewrite가 안 된다.

---

## 7. 언제 쓰면 좋을까

| 상황                                       | 선택                        |
| ------------------------------------------ | --------------------------- |
| 대시보드처럼 빠른 응답이 필요한 조회       | StarRocks 내부 테이블       |
| CDC로 들어오는 update/delete를 바로 조회   | Primary Key 테이블          |
| 로그처럼 append만 하는 데이터              | Duplicate Key 테이블        |
| Iceberg, Hive 데이터를 옮기지 않고 조회    | External catalog            |
| lake 위에서 같은 집계를 반복 조회          | External catalog + async MV |
| compute를 자주 늘렸다 줄여야 함            | Shared-data                 |
| latency가 가장 중요하고 로컬 디스크가 있음 | Shared-nothing              |
| 트랜잭션 처리(OLTP)                        | 대상 아님                   |

> 2026.11 기준 최신 버전은 4.1.8이다. 4.1로 올린 뒤에는 4.0.6 미만으로 downgrade할 수 없다.

---

## 참조

- [Architecture - StarRocks Docs](https://docs.starrocks.io/docs/introduction/Architecture/)
- [Database Features - StarRocks Docs](https://docs.starrocks.io/docs/introduction/Features/)
- [Table types - StarRocks Docs](https://docs.starrocks.io/docs/table_design/table_types/)
- [Primary Key table - StarRocks Docs](https://docs.starrocks.io/docs/table_design/table_types/primary_key_table/)
- [Catalog overview - StarRocks Docs](https://docs.starrocks.io/docs/data_source/catalog/catalog_overview/)
- [Loading options - StarRocks Docs](https://docs.starrocks.io/docs/loading/loading_introduction/)
- [Asynchronous materialized views - StarRocks Docs](https://docs.starrocks.io/docs/using_starrocks/async_mv/Materialized_view/)
- [StarRocks 4.1 Release Notes](https://docs.starrocks.io/releasenotes/release-4.1/)
- [StarRocks GitHub](https://github.com/StarRocks/starrocks)

---

> 이 글은 velog에 올렸던 「StarRocks」(2026-11-27)를 다듬은 글입니다.
