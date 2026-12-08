---
title: "Apache Flink 정리: 시간, 상태, 체크포인트"
pubDatetime: 2026-06-04T10:15:13+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Spark Streaming과 비교하며 Apache Flink의 아키텍처, 시간 개념과 Watermark, State Backend(ForSt 포함), 체크포인트, Flink SQL과 Iceberg 연동을 정리했다."
tags: [flink, streaming, spark-streaming, iceberg]
topic: "스트리밍·Kafka"
---

> 2026년 6월, Flink 1.x~2.0 기준으로 정리한 내용이다. 설정 키 이름은 2.0에서 일부 바뀌었다(예: `flink-conf.yaml` → `config.yaml`, `state.checkpoints.dir` → `execution.checkpointing.dir`).

배치 쪽만 공부하다 보니 Apache Spark 이외에는 관심을 두지 않았는데, 실시간 쪽에서는 Flink와 연계되는 부분이 가장 많은 것 같아서 정리해본다.

> Apache Flink는 **Stateful Computations over Data Streams**를 모토로 하는 분산 스트림 처리 프레임워크.
> 배치와 스트리밍을 단일 런타임으로 처리하며, 정확히 한 번(Exactly-Once) 시맨틱과 이벤트 시간 기반 처리에 강점을 가진다.

---

## 1. 등장 배경

### Spark Streaming과의 차이

Spark는 **Micro-batch** 모델로 스트리밍을 처리한다. 즉, 짧은 배치를 연속으로 실행하는 방식이기 때문에 진정한 의미의 실시간 처리가 아니다.  
Flink는 **Native Streaming** 모델로, 이벤트 하나하나를 즉시 처리한다.

| 구분            | Spark Streaming      | Apache Flink                 |
| --------------- | -------------------- | ---------------------------- |
| **처리 모델**   | Micro-batch (기본값) | Native Streaming             |
| **레이턴시**    | 수백ms ~ 수초        | 수ms 수준                    |
| **상태 관리**   | 제한적               | 강력한 Keyed State           |
| **이벤트 시간** | 지원                 | 매우 강력한 Watermark 지원   |
| **체크포인트**  | WAL 기반             | Chandy-Lamport 알고리즘 기반 |
| **SQL 지원**    | Spark SQL            | Flink SQL / Table API        |

---

## 2. 핵심 아키텍처

### 2-1. JobManager / TaskManager

![Flink 클러스터 구조 다이어그램: Client가 JobGraph를 JobManager에 제출하고, JobManager가 스케줄링과 체크포인트를 조율하며 TaskManager 3개의 Task Slot에 작업을 배치한다. 체크포인트는 S3나 HDFS 같은 저장소에 저장된다.](./images/apache-flink/flink-cluster.svg)

```
                Client
                  ↓
        JobManager (Master)
                  ↓
┌──────────────────┬──────────────────┬──────────────────┐
│ TaskManager (TM) │ TaskManager (TM) │ TaskManager (TM) │
│  [ Task Slot ]   │  [ Task Slot ]   │  [ Task Slot ]   │
└──────────────────┴──────────────────┴──────────────────┘
```

| 컴포넌트        | 역할                                           |
| --------------- | ---------------------------------------------- |
| **JobManager**  | 잡 스케줄링, 체크포인트 코디네이션, 장애 복구  |
| **TaskManager** | 실제 데이터 처리, 각 TM은 N개의 Task Slot 보유 |
| **Task Slot**   | 병렬 처리 단위. 1 Slot = 1 스레드 파이프라인   |

### 2-2. Dataflow Graph

Flink 잡은 **DAG(Directed Acyclic Graph)** 로 표현된다. Operator들이 체인으로 연결되어 네트워크 셔플 없이 처리된다(Operator Chaining).

```
Source → Map → Filter → KeyBy → Window → Aggregate → Sink
  │                        │
 (1개 파티션)           (key별 파티션 분산)
```

---

## 3. 시간 개념 (Time Semantics)

Flink의 핵심 강점 중 하나. 세 가지 시간 개념을 명확히 구분한다.

| 시간 타입           | 설명                                         | 사용 상황                            |
| ------------------- | -------------------------------------------- | ------------------------------------ |
| **Event Time**      | 이벤트가 실제로 발생한 시간 (데이터 내 필드) | 정확한 집계, 늦게 도착한 데이터 처리 |
| **Processing Time** | Flink 연산자가 처리하는 시스템 시간          | 최저 레이턴시, 정확도 불필요할 때    |
| **Ingestion Time**  | 소스에서 Flink로 유입된 시간                 | Event Time과 Processing Time의 중간  |

### Watermark

Event Time 기반 처리 시 **늦게 도착하는 데이터(Late Data)** 를 얼마나 기다릴지 정의하는 메커니즘.

```java
WatermarkStrategy
    .<Event>forBoundedOutOfOrderness(Duration.ofSeconds(5))  // 5초까지 늦게 도착 허용
    .withTimestampAssigner((event, ts) -> event.getTimestamp());
```

> Watermark = max(event_time seen) - out_of_orderness(허용 지연, 위 예시에서는 5초)
> Watermark보다 이전 시각의 이벤트가 뒤늦게 들어오면 late data로 보고, Side Output으로 분리하거나 버릴 수 있다.

---

## 4. 상태 관리 (State Management)

Flink가 Kafka + Spark 조합 대비 갖는 가장 큰 차별점. **스트림 처리 중 상태를 로컬에 유지**한다.

### 4-1. State 종류

```java
// Keyed State - KeyBy 이후에만 사용 가능
ValueState<Long> count = getRuntimeContext()
    .getState(new ValueStateDescriptor<>("count", Long.class));

// Operator State - 파티셔닝 무관하게 연산자 단위 상태
// (CheckpointedFunction.initializeState 안에서 OperatorStateStore로 얻는다)
ListState<String> buffered = context.getOperatorStateStore()
    .getListState(new ListStateDescriptor<>("buffer", String.class));
```

| State 종류        | 설명           | 예시                   |
| ----------------- | -------------- | ---------------------- |
| **ValueState**    | 단일 값 저장   | 사용자별 마지막 이벤트 |
| **ListState**     | 리스트 저장    | 사용자별 이벤트 누적   |
| **MapState**      | 키-값 맵 저장  | 세션별 속성 저장       |
| **ReducingState** | 자동 집계 상태 | 누적 합계, 카운트      |

### 4-2. State Backend

상태를 어디에 저장할지 결정한다.

| Backend                         | 도입 버전 | 저장 위치                        | 특징                                         |
| ------------------------------- | --------- | -------------------------------- | -------------------------------------------- |
| **HashMapStateBackend**         | 1.x~      | JVM Heap                         | 빠름, 대용량 상태 시 GC 부담                 |
| **EmbeddedRocksDBStateBackend** | 1.x~      | 로컬 디스크 (RocksDB)            | 대용량 상태에 적합, 직렬화 비용 존재         |
| **ForStStateBackend**           | 2.0~      | **원격 스토리지 (S3/HDFS) 직접** | Disaggregated State, 로컬 디스크 종속성 제거 |

### ForStStateBackend (Flink 2.0+)

Flink 2.0에서 도입된 새로운 백엔드. RocksDB를 기반으로 만든 **ForSt** 프로젝트 위에 올라가며, **Disaggregated State Management** 아키텍처를 구현한다.

기존 `EmbeddedRocksDBStateBackend`의 가장 큰 문제는 체크포인트 시 **로컬 디스크 → 원격 스토리지로 복사**하는 비용이었다. 상태가 커질수록 리소스 스파이크와 긴 체크포인트 시간이 발생했다.

```
# 1.x - EmbeddedRocksDB 체크포인트 흐름
TaskManager 로컬 디스크 (SST 파일)
    → 체크포인트 시 전체 복사·업로드 → S3

# 2.0 - ForSt 체크포인트 흐름
SST 파일이 처음부터 S3에 위치
    → 체크포인트 = 메타데이터만 기록 (복사 없음)
```

| 구분                    | EmbeddedRocksDBStateBackend (1.x) | ForStStateBackend (2.0+)  |
| ----------------------- | --------------------------------- | ------------------------- |
| **SST 파일 위치**       | TaskManager 로컬 디스크           | S3 / HDFS 직접 저장       |
| **체크포인트 방식**     | 로컬 → 원격 복사                  | 메타데이터만 기록         |
| **체크포인트 오버헤드** | 상태 크기에 비례한 스파이크       | 경량화                    |
| **로컬 디스크 의존**    | 필수                              | 불필요 (캐시만 활용)      |
| **RocksDB 관계**        | RocksDB 직접 사용                 | ForSt (RocksDB 기반 fork) |
| **성숙도**              | Production                        | Experimental (2.0 기준)   |

```yaml
# ForStStateBackend 설정 예시
state.backend.type: forst
state.forst.sst.home: s3://my-bucket/flink/forst-state
```

> **주의**: ForSt가 RocksDB 코드베이스 위에 구축된 것이라 "RocksDB 종속성을 완전히 제거"한 건 아니다.
> 정확히는 **RocksDB의 로컬 디스크 종속성에서 벗어난 것**. 내부적으로는 여전히 LSM-tree 구조를 사용한다.

---

## 5. 체크포인트 & 세이브포인트

### 5-1. Checkpoint

**자동 장애 복구**를 위한 주기적 상태 스냅샷. Chandy-Lamport 알고리즘 기반의 분산 스냅샷.

```yaml
# flink-conf.yaml (2.0부터는 config.yaml)
execution.checkpointing.interval: 30s
execution.checkpointing.mode: EXACTLY_ONCE
execution.checkpointing.timeout: 10min
state.checkpoints.dir: s3://my-bucket/flink/checkpoints
```

### 5-2. Savepoint

**수동 트리거** 스냅샷. 잡 버전 업그레이드, 코드 변경 후 재시작 시 상태를 이어받을 때 사용.

```bash
# Savepoint 생성
flink savepoint <job-id> s3://my-bucket/flink/savepoints

# Savepoint에서 잡 재시작
flink run -s s3://my-bucket/flink/savepoints/<sp-id> my-job.jar
```

| 구분         | Checkpoint     | Savepoint               |
| ------------ | -------------- | ----------------------- |
| **트리거**   | 자동 (주기적)  | 수동                    |
| **목적**     | 장애 복구      | 계획된 재시작, 버전 업  |
| **생명주기** | 자동 만료 가능 | 명시적 삭제 전까지 유지 |

---

## 6. Flink SQL / Table API

코드 없이 SQL로 스트리밍 파이프라인을 정의할 수 있다. Iceberg와의 연동이 잘 되어 있어 최근 활용도가 높아지고 있다.

```sql
-- Kafka Source 테이블 정의
CREATE TABLE raw_events (
    user_id STRING,
    event   STRING,
    ts      TIMESTAMP(3),
    WATERMARK FOR ts AS ts - INTERVAL '5' SECOND
) WITH (
    'connector' = 'kafka',
    'topic'     = 'events',
    'format'    = 'json'
);

-- Iceberg Sink 테이블 정의
CREATE TABLE user_hourly_stats (
    user_id      STRING,
    window_start TIMESTAMP(3),
    event_count  BIGINT
) WITH (
    'connector'            = 'iceberg',
    'catalog-name'         = 'my_catalog',
    'catalog-database'     = 'silver',
    'catalog-table'        = 'user_hourly_stats',
    'write.format.default' = 'parquet'
);

-- 윈도우 집계 + Iceberg에 적재
INSERT INTO user_hourly_stats
SELECT
    user_id,
    window_start,
    COUNT(*) AS event_count
FROM TABLE(
    TUMBLE(TABLE raw_events, DESCRIPTOR(ts), INTERVAL '1' HOUR)
)
GROUP BY user_id, window_start;
```

---

## 7. Flink + Iceberg 연동

Spark + Iceberg 조합처럼, **Flink + Iceberg**는 스트리밍 Upsert와 CDC 처리의 표준 스택이 되어가고 있다.

| 기능                | 설명                                                        |
| ------------------- | ----------------------------------------------------------- |
| **Streaming Write** | Flink → Iceberg에 실시간 데이터 적재                        |
| **Upsert**          | Primary Key 기반 Merge-on-Read / Copy-on-Write              |
| **CDC 연동**        | Debezium → Flink → Iceberg 패턴으로 DB 변경사항 실시간 반영 |
| **Time Travel**     | Iceberg 스냅샷 기반, Flink 배치 잡에서 과거 시점 조회 가능  |

```java
// Flink DataStream → Iceberg 테이블 Upsert
FlinkSink.forRowData(dataStream)
    .tableLoader(tableLoader)
    .upsert(true)
    .equalityFieldColumns(List.of("user_id", "date"))
    .append();
```

---

## 8. 언제 Flink를 선택할까

| 상황                         | 선택                       |
| ---------------------------- | -------------------------- |
| ms 단위 레이턴시가 필요      | ✅ Flink                   |
| 복잡한 이벤트 시간 기반 집계 | ✅ Flink                   |
| 대용량 배치 처리 위주        | Spark                      |
| 팀이 Python에 익숙           | Spark (PySpark 생태계)     |
| CDC → 실시간 Lakehouse 구축  | ✅ Flink + Iceberg         |
| 기존 Spark 파이프라인 연장선 | Spark Structured Streaming |

---

## 참조

- [Apache Flink 공식 문서](https://nightlies.apache.org/flink/flink-docs-stable/)
- [Flink + Iceberg 연동 가이드](https://iceberg.apache.org/docs/latest/flink/)
- [Flink Architecture Overview](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/)
- [State Backends](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/)
- [Flink SQL - Windowing TVFs](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/table/sql/queries/window-tvf/)

---

> 이 글은 velog에 올렸던 「Apache Flink」(2026-06-04)를 다듬은 글입니다.
