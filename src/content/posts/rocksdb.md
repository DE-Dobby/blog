---
title: "RocksDB와 Spark Structured Streaming State Store"
pubDatetime: 2026-06-06T14:27:26+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "LSM-Tree 기반 embedded key-value store인 RocksDB의 구조와, Spark Structured Streaming에서 RocksDB State Store가 동작하는 방식과 튜닝 포인트를 정리했다."
tags: [rocksdb, spark-streaming, lsm-tree, flink]
topic: "스트리밍·Kafka"
---

> 2026년 6월, Spark 3.x~4.1 기준으로 정리한 내용이다.

Spark Structured Streaming에서 stateful 파이프라인을 다루다 보면 state 크기가 커질수록 OOM이나 GC pause 문제가 생긴다.
이게 HDFSBackedStateStore의 한계인데, 이걸 해결하는 게 RocksDB State Store다.
그래서 RocksDB가 뭔지, Spark에서 어떻게 동작하는지 정리해본다.

> RocksDB는 Facebook이 Google의 LevelDB를 fork해서 만든 **embedded key-value store**다.
> LSM-Tree 구조를 기반으로 하며, 별도 서버 프로세스 없이 라이브러리 형태로 애플리케이션에 내장된다.
> Kafka Streams, Flink, Spark, TiKV 등 다양한 분산 시스템에서 로컬 디스크 기반 고속 저장소로 사용한다.

---

## 1. LSM-Tree 구조

RocksDB의 모든 성능 특성은 **LSM-Tree (Log-Structured Merge Tree)** 에서 비롯된다.

![RocksDB LSM-Tree 쓰기·읽기 경로 다이어그램: Write는 WAL과 MemTable에 동시에 들어가고, MemTable이 가득 차면 Immutable MemTable이 되어 디스크의 L0 SSTable로 flush되며 compaction으로 L1부터 Ln까지 내려간다. Read는 MemTable부터 아래 레벨로 내려가며 각 SSTable의 Bloom Filter로 해당 키가 없는 파일을 건너뛴다.](./images/rocksdb/lsm-tree.svg)

### 쓰기 경로 (Write Path)

```
Write
  ↓
WAL (Write-Ahead Log) — crash 복구 보장
  ↓
MemTable (메모리, skip list 구조) — 실제 쓰기
  ↓
Immutable MemTable — flush 대기 상태
  ↓
L0 SSTable (디스크)
  ↓
Compaction → L1 → L2 → ... → Ln SSTable
```

모든 쓰기가 **sequential append** 방식이라 random write보다 훨씬 빠르다.  
WAL 덕분에 MemTable이 메모리에 있는 상태에서 crash가 나도 복구 가능하다.

### 읽기 경로 (Read Path)

```
Read
  ↓
MemTable → Immutable MemTable → L0 → L1 → ... → Ln
                ↑
         Bloom Filter로 각 레벨에서 key 없으면 스킵
```

최신 데이터일수록 상위 레이어에 있어 최신 key는 빠르게 찾는다.  
오래된 key는 하위 레벨까지 탐색이 필요해 **read amplification**이 생길 수 있다.

### Compaction 전략 비교

| 전략               | 특징                                 | 적합한 경우                      |
| ------------------ | ------------------------------------ | -------------------------------- |
| **Leveled** (기본) | read 성능 우선, 각 레벨 크기 제한    | 읽기 빈도 높은 workload          |
| **Universal**      | write 성능 우선, 전체 크기 균등 유지 | 쓰기 빈도 높은 workload          |
| **FIFO**           | 오래된 파일 자동 삭제                | TTL 기반 데이터, 최신 N개만 유지 |

---

## 2. 주요 내부 컴포넌트

### Column Family

하나의 RocksDB 인스턴스 안에서 **논리적으로 분리된 key-value 공간**이다.  
각 Column Family는 독립적인 MemTable, SSTable, Compaction 설정을 가진다.

```
RocksDB Instance
├── Column Family: default
├── Column Family: user_state
└── Column Family: session_state
```

Spark 4.0의 `transformWithState`에서 **multiple state variables**를 Column Family로 분리해서 관리하는 방식이 여기서 나온다.

### WAL (Write-Ahead Log)

- 쓰기 전 WAL에 먼저 기록 → crash 발생 시 MemTable 데이터 복구 보장
- MemTable flush가 완료되면 해당 WAL 구간 삭제
- 동기/비동기 flush 옵션으로 내구성 vs 성능 트레이드오프 조정 가능

### Bloom Filter

- 각 SSTable 파일에 붙어있는 확률적 자료구조
- 특정 key가 파일에 **없음을 빠르게 판단** (false negative 없음, false positive 소량 허용)
- 불필요한 SSTable 파일 읽기를 줄여 read latency 감소

### Block Cache

- 자주 읽히는 SSTable 블록을 메모리에 캐싱
- JVM heap **외부(off-heap)** 에 할당 가능 → GC 영향 없음
- Spark에서 RocksDB를 써도 GC pause가 줄어드는 이유가 여기에 있다

---

## 3. Spark Structured Streaming에서의 State Store

### State Store가 뭔지

Stateful streaming 연산(aggregation, deduplication, stream-stream join, `transformWithState`)을 하면 중간 상태를 어딘가에 저장해야 한다. Spark는 이걸 **State Store** 라는 추상 레이어로 관리하는데, 구현체가 두 가지다.

|              | HDFSBackedStateStore (기본)         | RocksDBStateStore                       |
| ------------ | ----------------------------------- | --------------------------------------- |
| 저장 위치    | 메모리 (JVM heap) + HDFS checkpoint | 로컬 디스크 (RocksDB) + HDFS checkpoint |
| 메모리 사용  | state 전체를 heap에 올림            | 필요한 블록만 Block Cache에 올림        |
| 대용량 state | OOM 위험                            | 안정적                                  |
| GC 영향      | 큼                                  | 거의 없음 (off-heap)                    |
| 적합한 경우  | state 크기 작고 단순한 경우         | state가 크거나 오래 유지되는 경우       |

### 동작 흐름

```
microbatch N 처리
│
├── RocksDB (로컬 디스크)
│   ├── state read  (key lookup + Bloom Filter)
│   └── state write (WAL → MemTable)
│
├── microbatch 완료 후
│   └── snapshot → checkpoint dir (HDFS / MinIO / S3)
│
└── executor 재시작 시
    └── checkpoint에서 snapshot restore → RocksDB 재구성
```

### 활성화 방법

```python
spark = SparkSession.builder \
    .config(
        "spark.sql.streaming.stateStore.providerClass",
        "org.apache.spark.sql.execution.streaming.state.RocksDBStateStoreProvider"
    ) \
    .getOrCreate()
```

---

## 4. Spark 버전별 RocksDB State Store 변화

| 버전    | 주요 변화                                                                                                                                             |
| ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| **3.2** | RocksDBStateStore 최초 도입                                                                                                                           |
| **4.0** | `transformWithState` 도입 — Column Family 기반 multiple state variables 지원                                                                          |
| **4.1** | lock 관리 revamp, Unified Memory Manager 통합, snapshot lag 감지, 파일 레벨 checksum 검증, automatic snapshot repair, state checkpoint format v2 지원 |

---

## 5. 주요 튜닝 파라미터

| 설정 키                                                                 | 설명                                      | 기본값                        |
| ----------------------------------------------------------------------- | ----------------------------------------- | ----------------------------- |
| `spark.sql.streaming.stateStore.rocksdb.blockCacheSizeMB`               | Block Cache 크기 (MB)                     | 8                             |
| `spark.sql.streaming.stateStore.rocksdb.writeBufferSizeMB`              | MemTable 크기 (MB)                        | -1 (RocksDB 기본값 64MB 사용) |
| `spark.sql.streaming.stateStore.rocksdb.maxWriteBufferNumber`           | MemTable 최대 수                          | -1 (RocksDB 기본값 2 사용)    |
| `spark.sql.streaming.stateStore.rocksdb.compactOnCommit`                | microbatch commit 시 compaction 수행 여부 | false                         |
| `spark.sql.streaming.stateStore.rocksdb.changelogCheckpointing.enabled` | changelog 기반 증분 checkpoint            | false                         |

### Changelog Checkpointing

기본 checkpoint 방식은 매 microbatch마다 **전체 state snapshot을 업로드**한다.  
state가 커질수록 checkpoint I/O가 병목이 되는 문제가 있다.

`changelogCheckpointing.enabled=true` 로 설정하면 **변경분(delta)만 업로드**한다.

```
기본 방식:  매 microbatch → 전체 snapshot 업로드 → I/O 스파이크
changelog:  매 microbatch → delta만 업로드 → 복구 시 changelog replay
```

> **트레이드오프**: checkpoint I/O는 줄어들지만, 장애 복구 시 changelog를 replay해야 해서 restore 시간이 길어질 수 있다.

---

## 6. 언제 RocksDB State Store를 써야 하나

| 상황                                   | 선택                   |
| -------------------------------------- | ---------------------- |
| state 크기가 수백 MB 이상              | ✅ RocksDB             |
| 긴 세션 윈도우, 오랜 기간 유지되는 key | ✅ RocksDB             |
| executor heap 제약이 있을 때           | ✅ RocksDB             |
| `transformWithState`로 다중 state 관리 | ✅ RocksDB             |
| state 크기 작고 TTL 짧음               | HDFS (기본값으로 충분) |
| stateless 파이프라인                   | State Store 불필요     |

---

## 참조

- [RocksDB 공식 문서](https://rocksdb.org/)
- [Spark State Store 공식 문서](https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html#state-store)
- [SPARK-34198 - RocksDB State Store](https://issues.apache.org/jira/browse/SPARK-34198)
- [Spark 4.1.0 Release Notes](https://spark.apache.org/releases/spark-release-4-1-0.html)

---

> 이 글은 velog에 올렸던 「RocksDB」(2026-06-06)를 다듬은 글입니다.
