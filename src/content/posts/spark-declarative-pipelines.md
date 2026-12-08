---
title: "Spark Declarative Pipelines 정리"
pubDatetime: 2026-04-19T17:01:57+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "선언만으로 배치·스트리밍 파이프라인을 구성하는 Spark Declarative Pipelines의 등장 배경, 핵심 개념, 구성 요소와 실행 모드를 정리했다."
tags: [spark, declarative-pipelines, data-pipeline]
topic: "배치·처리 엔진"
---

> 2026년 4월, Spark 4.1 기준으로 정리한 내용이다. 아래 예제 코드는 Databricks의 `dlt` 모듈 문법으로 작성했다. 오픈소스 Spark에서는 `from pyspark import pipelines as dp`를 쓰고 `@dp.materialized_view`, `@dp.table`, `@dp.temporary_view` 데코레이터로 정의한다. Expectations와 Continuous 모드는 Databricks(Lakeflow Declarative Pipelines) 쪽 기능이다.

예전 회사에 있을 때부터 테스트해 보고 정리해야지 말만 하고 미뤄 두었던 Spark Declarative Pipelines 내용을 정리해본다.

> Apache Spark 4.1(Spark Connect 기반)에 들어온 **Declarative Pipelines**는 데이터 엔지니어링 워크플로우를 코드 복잡도 없이 선언만으로 구성할 수 있도록 설계된 프레임워크다.

---

## 1. 등장 배경

### 기존 Spark 파이프라인의 한계

전통적인 Spark 파이프라인(DataFrame API + Structured Streaming)은 강력하지만, 프로덕션 환경에서는 다음과 같은 반복적인 보일러플레이트가 필요했다.

| 문제                          | 설명                                                                     |
| ----------------------------- | ------------------------------------------------------------------------ |
| **수동 의존성 관리**          | 테이블 A → 테이블 B → 테이블 C의 실행 순서를 직접 코드로 제어해야 함     |
| **체크포인트/복구 처리**      | Structured Streaming의 체크포인트 경로, 재시작 로직을 개발자가 직접 관리 |
| **배치·스트리밍 코드 이원화** | 동일 비즈니스 로직을 배치용, 스트리밍용으로 각각 구현                    |
| **품질 검증 부재**            | 데이터 품질 제약을 별도 로직으로 삽입해야 했고, 실패 처리 전략도 수동    |
| **카탈로그 연동 복잡성**      | Iceberg, Hive 등 카탈로그 DDL과 DML을 분리 관리                          |

---

## 2. 핵심 개념

### 선언형(Declarative) vs 명령형(Imperative)

```python
# 명령형 (기존 방식) - "어떻게" 처리할지를 명시
df_raw = spark.readStream.format("kafka").load(...)
df_clean = df_raw.filter(col("value").isNotNull())
df_clean.writeStream \
    .format("delta") \
    .option("checkpointLocation", "/chk/clean") \
    .table("clean_events")

# 선언형 (Declarative Pipelines) - "무엇을" 원하는지만 명시
@dlt.table
def clean_events():
    return (
        dlt.read_stream("raw_events")
           .filter(col("value").isNotNull())
    )
```

선언형 방식에서는 체크포인트 경로, 실행 순서, 재시도 로직이 프레임워크의 책임이다.

### 핵심 철학

```
What, not How
"어떤 데이터가 필요한가"만 정의하고,
"어떻게 가져올 것인가"는 런타임이 결정한다.
```

---

## 3. 주요 구성 요소

![Spark Declarative Pipelines DAG 다이어그램: raw_events 스트리밍 소스에서 filtered_events Temporary View(저장 안 됨)를 거쳐 user_daily_stats Materialized View와 clean_events Streaming Table로 이어진다. 각 노드에 Expectations를 걸 수 있고, 런타임이 의존 관계를 보고 실행 순서를 정한다.](./images/spark-declarative-pipelines/pipeline-dag.svg)

### 3-1. Temporary View (임시 뷰)

물리적으로 저장되지 않는 논리적 중간 변환 단계. 파이프라인 실행 중에만 존재하며 **재사용 가능한 서브쿼리**를 분리할 때 사용한다.

```python
@dlt.view(name="filtered_events")
def filtered_events():
    return (
        dlt.read("raw_events")
           .filter(col("event").isNotNull())
           .filter(col("ts") >= "2024-01-01")
    )
```

- 카탈로그에 테이블로 등록되지 않음 → 스토리지 비용 없음
- 여러 Materialized View에서 공통 로직을 참조할 때 중복 제거에 유용
- Expectations 적용 불가 (저장되는 테이블이 아니기 때문)

### 3-2. Materialized View (구체화된 뷰)

집계·조인 결과를 물리적으로 저장하는 타입. 소스 변경 시 런타임이 자동 재계산한다. **Silver/Gold 레이어 변환**에 주로 사용한다.

```python
@dlt.table(
    name="user_daily_stats",
    comment="사용자별 일별 이벤트 집계",
    table_properties={"quality": "silver"}
)
def user_daily_stats():
    return (
        dlt.read("raw_events")
           .groupBy("user_id", date_trunc("day", col("ts")).alias("date"))
           .agg(count("*").alias("event_count"))
    )
```

| 구분         | Temporary View                | Materialized View             |
| ------------ | ----------------------------- | ----------------------------- |
| 저장 여부    | 저장 안 함 (논리적)           | 물리적으로 저장               |
| 주요 용도    | 공통 중간 변환 분리           | 집계·조인·비즈니스 로직       |
| Expectations | 적용 불가                     | 적용 가능                     |
| 참조 방식    | `dlt.read()` 로 동일하게 참조 | `dlt.read()` 로 동일하게 참조 |

### 3-3. Expectations (데이터 품질 제약)

데이터 품질 조건을 선언하고, 위반 시 동작 전략을 지정한다. `@dlt.table` 데코레이터와 함께 사용한다.

```python
@dlt.table
@dlt.expect("valid_user_id", "user_id IS NOT NULL")                     # 경고만, 계속 진행
@dlt.expect_or_drop("valid_event", "event IN ('click', 'view', 'buy')") # 위반 행 제거
@dlt.expect_or_fail("no_null_ts", "ts IS NOT NULL")                     # 파이프라인 중단
def clean_events():
    return dlt.read_stream("raw_events")
```

| 타입                  | 위반 시 동작         | 사용 상황                        |
| --------------------- | -------------------- | -------------------------------- |
| `@dlt.expect`         | 메트릭 기록 후 계속  | 품질 모니터링만 필요할 때        |
| `@dlt.expect_or_drop` | 위반 행 제거 후 계속 | 오염 데이터 격리가 필요할 때     |
| `@dlt.expect_or_fail` | 파이프라인 전체 중단 | 핵심 컬럼 누락 시 처리 불가일 때 |

---

## 4. 실행 모드

| 모드           | 설명                                | 적합한 상황                          |
| -------------- | ----------------------------------- | ------------------------------------ |
| **Triggered**  | 파이프라인을 한 번 실행 후 종료     | 배치 스케줄링, 비용 절감             |
| **Continuous** | 상시 실행, 소스 변경 감지 즉시 처리 | 낮은 레이턴시 요구 실시간 파이프라인 |

---

## 참조

- [Apache Spark 공식 문서 - Declarative Pipelines Programming Guide](https://spark.apache.org/docs/latest/declarative-pipelines-programming-guide.html)
- [Apache Spark GitHub](https://github.com/apache/spark)
- [Databricks Delta Live Tables 문서](https://docs.databricks.com/en/delta-live-tables/index.html)
- [Spark 4.1.0 Release Notes](https://spark.apache.org/releases/spark-release-4-1-0.html)

---

> 이 글은 velog에 올렸던 「Spark Declarative Pipelines」(2026-04-19)를 다듬은 글입니다.
