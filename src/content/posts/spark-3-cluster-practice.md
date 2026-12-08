---
title: "Spark 클러스터 구성과 실습: YARN 모드와 Standalone"
pubDatetime: 2022-09-18T16:06:16+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "단일 머신과 PySpark Local·YARN·Standalone 모드로 같은 집계 작업을 돌려 보고, Hadoop 의존성을 줄인 Spark Standalone 구성 경험까지 정리했다."
tags: [spark, pyspark, yarn, standalone, zeppelin]
topic: "배치·처리 엔진"
series: "Spark 내부 구조"
seriesOrder: 3
---

> 2022년(실습)과 2024년(Standalone 구성)에 정리한 글입니다. 글에 나오는 Spark 버전(3.1.1, 3.1.3)은 지금 기준으로 오래됐습니다.

앞의 두 글에서 본 구조가 실제 클러스터에서 어떻게 드러나는지, 실습 기록과 이후 회사에서 Spark Standalone을 구성했던 경험을 한 글로 묶었다.

## 실습 환경

Apache Spark를 개인적으로 실습했던 내용을 옮겨보고자 한다.

> 서버 스펙: 4대 서버(Master Node 1대 / Worker Node 3대)<br>
> 테스트 데이터: 테스트 데이터 6.5G<br>
> 작업 내용: 테스트 데이터 GroupBy/Aggregate 연산 진행

![실습 클러스터 구성 다이어그램: Master 노드 1대와 Worker 노드 3대에서 YARN 모드는 ResourceManager·NodeManager가 컨테이너로 Executor를 띄우고, Standalone 모드는 Spark Master·Worker가 Executor를 직접 띄우는 구조](./images/spark-3-cluster-practice/cluster-layout.svg)

> 아래 실행 예시는 당시 터미널·웹 UI 화면에서 필요한 부분만 옮겨 적은 것입니다. 경로는 `/home/user/...`, 호스트명은 `master`, `worker-1~3`으로 바꿨습니다.

## Apache Spark 사용 이유?

### Single Machine(Python) 테스트

실행 예시:

```python
import glob, time
import pandas as pd

start_time = time.time()
files = glob.glob("/home/user/data/airline_on_time/*.csv")
df = pd.DataFrame()
for f in files:
    df = df.append(pd.read_csv(f))

df = df.reset_index(drop=True)
df.groupby([df.Year, df.Month]).agg(
    {"FlightNum": "size", "ArrDelay": ["sum", "mean", "max", "min"]}
)
```

→ **OutOfMemory로 작업 Killed**

### Single Machine(PySpark Local Mode) 테스트

실행 예시:

```bash
bin/pyspark   # master = local[*]
```

```python
start_time = time.time()
df = spark.read.option("header", True).option("inferSchema", True) \
    .csv("file:///home/user/data/airline_on_time/*.csv")
df.createOrReplaceTempView("bigdata")
sql("""
  select Year, Month, count(FlightNum) as FlightNum_Cnt,
         sum(ArrDelay) as ArrDelay_Sum, avg(ArrDelay) as ArrDelay_Avg,
         max(cast(ArrDelay as double)) as ArrDelay_Max,
         min(cast(ArrDelay as double)) as ArrDelay_Min
  from bigdata
  group by Year, Month
  order by Year, Month
""").show(100)
elapsed_time = time.time() - start_time
```

```text
+----+-----+-------------+------------+------------------+------------+------------+
|Year|Month|FlightNum_Cnt|ArrDelay_Sum|      ArrDelay_Avg|ArrDelay_Max|ArrDelay_Min|
+----+-----+-------------+------------+------------------+------------+------------+
...
|2005|    3|       617540|   4622599.0| 7.621900809412867|      1502.0|      -692.0|
|2005|    4|       594492|   1521033.0|2.5948268361712037|      1462.0|      -939.0|
+----+-----+-------------+------------+------------------+------------+------------+
only showing top 100 rows

elapsed: 00:10:54
```

→ **대용량 데이터 처리하는 메커니즘이 달라 느리지만 작업은 오류 없이 완료**

## Apache Spark(PySpark Yarn Mode) 실행

### PySpark Yarn Mode 실행(Default)

실행 예시:

```bash
YARN_CONF_DIR=/home/user/spark3/conf2 bin/pyspark --master yarn
```

```text
Spark context Web UI available at http://master:4040
Spark context available as 'sc' (master = yarn, app id = application_..._0001).
```

해당 Application 상세정보 확인

YARN ResourceManager 화면 요약:

| 항목               | 값                             |
| ------------------ | ------------------------------ |
| Active Nodes       | 3                              |
| Apps Running       | 1 (PySparkShell, 상태 RUNNING) |
| Containers Running | 3                              |
| Used Resources     | memory 5120 MB, vCores 3       |

| 컨테이너 | 노드     | 리소스           |
| -------- | -------- | ---------------- |
| 1        | worker-1 | 1024 MB, 1 vCore |
| 2        | worker-2 | 2048 MB, 1 vCore |
| 3        | worker-3 | 2048 MB, 1 vCore |

3개의 Executor가 동일한 메모리를 가지지 않는 이유는?

Spark UI Executors 탭 요약:

| Executor | 노드     | Cores | Storage Memory |
| -------- | -------- | ----- | -------------- |
| driver   | master   | 0     | 366.3 MiB      |
| 1        | worker-2 | 1     | 366.3 MiB      |
| 2        | worker-3 | 1     | 366.3 MiB      |

→ **Spark Driver는 기본적으로 1G/1Core로 생성이 되고, Executor들은 메모리(오버헤드 1G)가 붙은 상태로 생성이 됨**

### PySpark Yarn Mode 실행(Memory 2G/Core 2/Executor 4)

실행 예시:

```bash
YARN_CONF_DIR=/home/user/spark3/conf2 bin/pyspark --master yarn \
  --executor-memory 2G --executor-cores 2 --num-executors 4
```

Executor 컨테이너는 각각 3072 MB, 2 vCores로 떴다. Spark UI Executors 탭 요약:

| Executor | 노드     | Cores | Storage Memory |
| -------- | -------- | ----- | -------------- |
| driver   | master   | 0     | 366.3 MiB      |
| 1        | worker-2 | 2     | 912.3 MiB      |
| 2        | worker-3 | 2     | 912.3 MiB      |
| 3        | worker-1 | 2     | 912.3 MiB      |
| 4        | worker-2 | 2     | 912.3 MiB      |

해당 Application 실행 상황을 보면 Executor 4개(Memory 3G(Overhead +1)/Core 2), Spark Driver(Memory 1G/Core 1)가 구동된 걸 확인할 수 있음.

### Apache Spark(PySpark Yarn Mode) 로컬 데이터 연산 실습

실행 예시:

```text
WARN TaskSetManager: Lost task 0.0 in stage 0.0 (TID 0) (worker-2 executor 4):
java.io.FileNotFoundException: File file:/home/user/data/airline_on_time/1997.csv does not exist
```

→ **FileNotFoundException 발생 이유: 데이터를 병렬 처리로 처리 도중 2번 Worker Node에서 1997.csv 파일을 찾지 못해 발생한 오류. 해당 파일을 모든 Worker Node에 카피 후 다시 실습 진행**

실행 예시:

```bash
YARN_CONF_DIR=/home/user/spark3/conf2 bin/pyspark --master yarn \
  --executor-memory 2G --executor-cores 2 --num-executors 4
```

```python
df = spark.read.option("header", True).option("inferSchema", True) \
    .csv("file:///home/user/data/airline_on_time/*.csv")
# 이후 집계 쿼리는 Local Mode와 동일
```

```text
[Stage 1:=====================================>  (51 + 2) / 53]
...
elapsed: 00:02:28
```

오류 없이 작업이 성공하였고, 앞선 실습(PySpark Local Mode)에서 싱글노드 환경에서 작업을 실행했을 때와 처리속도가 3배 이상 차이가 발생함.

**분산 처리 과정**

- Spark Driver가 분석 파일을 읽고 Hadoop Block Size(128MB)만큼 나눠서 Worker Node Executor에 배분
- 각 데이터 작업 완료 후 노드별로 데이터 집계를 진행(집계 진행 시 네트워크 통신을 통해 데이터 이동이 발생하기에 남발되면 속도가 저하됨)

Executor 로그 예시 (파일이 128MB = 134217728 byte 단위 range로 나뉘어 읽힌다):

```text
INFO FileScanRDD: Reading File path: file:///home/user/data/airline_on_time/1998.csv, range: 0-134217728
INFO FileScanRDD: Reading File path: file:///home/user/data/airline_on_time/1997.csv, range: 0-134217728
INFO FileScanRDD: Reading File path: file:///home/user/data/airline_on_time/2001.csv, range: 268435456-402653184
INFO FileScanRDD: Reading File path: file:///home/user/data/airline_on_time/2001.csv, range: 402653184-536870912
INFO FileScanRDD: Reading File path: file:///home/user/data/airline_on_time/2001.csv, range: 536870912-600411462
```

### Apache Spark(PySpark Yarn Mode) Hadoop 데이터 연산 실습

앞서 데이터 연산 실습한 데이터를 Local이 아닌 Hadoop에 올려 실습 진행

실행 예시:

```bash
YARN_CONF_DIR=/home/user/spark3/conf2 bin/pyspark --master yarn \
  --executor-memory 2G --executor-cores 4 --num-executors 3
```

```python
df = spark.read.option("header", True).option("inferSchema", True) \
    .csv("hdfs://master:9000/user/data/airline_on_time/*.csv")
# 이후 집계 쿼리는 동일
```

```text
[Stage 1:>                                  (0 + 12) / 53]
...
elapsed: 00:02:41
```

## Apache Spark(PySpark Standalone) 실행

### 기본값으로 실행(Default)

실행 예시:

```bash
bin/pyspark --master spark://master:7177
```

```text
Spark context available as 'sc' (master = spark://master:7177, app id = app-...-0000).
```

같은 명령으로 Application을 하나 더 띄웠을 때 Spark Master 화면 요약:

| Worker   | State | Cores      | Memory                    |
| -------- | ----- | ---------- | ------------------------- |
| worker-1 | ALIVE | 8 (8 Used) | 8.0 GiB (1024.0 MiB Used) |
| worker-2 | ALIVE | 8 (8 Used) | 8.0 GiB (1024.0 MiB Used) |
| worker-3 | ALIVE | 8 (8 Used) | 8.0 GiB (1024.0 MiB Used) |

| Application        | Cores | Memory per Executor | State   |
| ------------------ | ----- | ------------------- | ------- |
| 1번째 PySparkShell | 24    | 1024.0 MiB          | RUNNING |
| 2번째 PySparkShell | 0     | 1024.0 MiB          | WAITING |

Standalone 모드의 경우 Core 수를 주지 않으면 전부 할당됨. Executor Memory의 경우는 1G 할당.
2번째로 실행된 Application은 1번째로 실행된 Application이 Core 자원을 전부 할당받아 사용 중이기에 반환할 때까지 대기하게 됨.
1번째 Application 완료 후 회수받은 자원으로 2번째 Application이 실행되는 것을 확인할 수 있음.

| Application        | Cores | State    | Duration |
| ------------------ | ----- | -------- | -------- |
| 1번째 PySparkShell | 24    | FINISHED | 8.0 min  |
| 2번째 PySparkShell | 24    | RUNNING  | 6.0 min  |

### Core 2/Memory 2G/Executor 4로 실행

실행 예시:

```bash
bin/pyspark --master spark://master:7177 \
  --executor-cores 2 --executor-memory 2g --total-executor-cores 4
```

Spark Master 화면 요약 (Executor 2개 × 2 Core = 총 4 Core):

| Worker   | Cores      | Memory                 |
| -------- | ---------- | ---------------------- |
| worker-1 | 8 (0 Used) | 8.0 GiB (0.0 B Used)   |
| worker-2 | 8 (2 Used) | 8.0 GiB (2.0 GiB Used) |
| worker-3 | 8 (2 Used) | 8.0 GiB (2.0 GiB Used) |

| Application  | Cores | Memory per Executor | State   |
| ------------ | ----- | ------------------- | ------- |
| PySparkShell | 4     | 2.0 GiB             | RUNNING |

## Zeppelin 환경 실습

### Spark RDD와 Spark DataFrame 비교

같은 집계(연·월별 운항 수와 도착 지연 합계·평균·최소·최대)를 두 방식으로 작성했다. 요지만 줄여 옮기면 아래와 같다.

```scala
// RDD: 파싱·집계·정렬을 직접 작성
val rddResult = sc.textFile("hdfs://master:9000/user/data/airline_on_time/*.csv")
  .filter(row => !row.startsWith("Year"))   // 헤더 제외
  .map(_.split(","))
  .map { arr =>
    val delay = scala.util.Try(arr(14).toDouble).toOption
    ((arr(0).toInt, arr(1).toInt),
     (1, delay.size, delay.getOrElse(0.0),
      delay.getOrElse(Double.MaxValue), delay.getOrElse(Double.MinValue)))
  }
  .reduceByKey { (a, b) =>
    (a._1 + b._1, a._2 + b._2, a._3 + b._3, a._4 min b._4, a._5 max b._5)
  }
  .mapValues { case (cnt, dCnt, sum, min, max) => (cnt, sum, sum / dCnt, min, max) }
  .sortByKey()
```

```scala
// DataFrame + SQL: 같은 집계를 선언적으로 작성
spark.read.option("header", true)
  .csv("hdfs://master:9000/user/data/airline_on_time/*.csv")
  .createOrReplaceTempView("flights")

sql("""
  select Year, Month, count(FlightNum) as FlightNum_Count,
         sum(cast(ArrDelay as double)) as ArrDelay_Sum,
         avg(cast(ArrDelay as double)) as ArrDelay_Avg,
         min(cast(ArrDelay as double)) as ArrDelay_Min,
         max(cast(ArrDelay as double)) as ArrDelay_Max
  from flights
  group by Year, Month
  order by cast(Year as int), cast(Month as int)
""").show(200)
```

둘 다 작업 속도는 차이가 없음(SparkSQL도 결국은 내부적으로 RDD로 작업이 수행되기 때문). 같은 데이터 처리 작업을 하는 코드이지만 직관성 면에서 차이가 큼.

### Spark Join(Shuffle/Broadcast) Network 통신 방식 차이

**Shuffle Join**

- 셔플 조인은 전체 노드 간 통신이 발생
- 그리고 조인에 사용하는 특정 키나 키 집합을 어떤 노드가 가졌는지에 따라 해당 노드와 데이터를 공유
- 네트워크가 복잡해지고 많은 자원 사용
- 즉, 전체 조인 프로세스가 진행되는 동안 모든 워커 노드에서 통신이 발생

**Broadcast Join**

- 테이블이 단일 워커 노드의 메모리 크기에 적합할 정도로 충분히 작다면, 조인 연산 최적화 가능
- 브로드캐스트 조인으로, 작은 DataFrame을 클러스터의 전체 워커 노드에 복제
- 자원을 많이 사용하는 것처럼 보일 수 있지만, 조인 프로세스 내내 전체 노드가 통신하는 현상을 방지할 수 있음
- 조인 시작 시, 단 한 번만 복제가 수행되고, 그 이후로는 개별 워커가 다른 워커를 기다리거나 통신할 필요 없이 작업 수행
- 브로드캐스트 조인은 이전 조인과 마찬가지로 대규모 노드 간 통신 발생
- 하지만 그 이후로는 노드 사이의 추가적인 통신 발생하지 않음
- 따라서 모든 단일 노드에서 개별적으로 조인이 수행되므로, CPU가 큰 병목 구간이 됨

![Shuffle Join과 Broadcast Join 비교 다이어그램: Shuffle Join은 모든 Executor가 키 기준으로 서로 데이터를 주고받고, Broadcast Join은 Driver가 작은 테이블을 각 Executor에 한 번 복제한 뒤 각자 조인한다](./images/spark-3-cluster-practice/join-shuffle-vs-broadcast.svg)

### Spark Cache / persist

`cache()`와 `persist()`는 첫 Action 실행 후 RDD 정보를 메모리 또는 디스크에 저장해 다음 Action 수행할 때 불필요한 재생성 필요 없이 원하는 작업을 즉시 실행할 수 있게 해주는 메서드.

`cache()` 메서드와 `persist()` 메서드는 둘 다 로드된 데이터를 저장공간상에 올려두는 작업을 하며,
`RDD.cache()`는 `persist(StorageLevel.MEMORY_ONLY)`,
`DF.cache()`는 `df.persist(StorageLevel.MEMORY_AND_DISK)`와 같다고 볼 수 있다.

1. `cache()`: RDD 데이터를 메모리에 저장하고, 만약 저장 메모리 공간이 충분치 않다면 부족한 용량만큼 저장하지 않음.
2. `persist()`: StorageLevel Option을 통해 저장위치(메모리/디스크)와 저장방식(직렬화 여부) 등을 상세히 지정할 수 있는 기능 제공.

### RDD Cache vs DataFrame Cache

강의 때 무조건 데이터프레임 캐시가 좋다고 하셨는데, 같은 원본 파일을 RDD와 DataFrame으로 각각 캐시했을 때의 크기는 아래와 같았다.

원본 파일: `2007.csv`, 670.32 MB

| 캐시 대상                                   | StorageLevel           | 캐시 비율 | 크기       |
| ------------------------------------------- | ---------------------- | --------- | ---------- |
| `RDD[String]`                               | MEMORY_ONLY (역직렬화) | 100%      | 1660.0 MiB |
| `RDD[String]`                               | MEMORY_ONLY_SER        | 100%      | 691.6 MiB  |
| `RDD[Array[String]]`                        | MEMORY_ONLY (역직렬화) | 67%       | 6.5 GiB    |
| `RDD[Array[String]]` (`textFile(path, 30)`) | MEMORY_ONLY (역직렬화) | 100%      | 10.5 GiB   |
| `RDD[Array[String]]` (`repartition(30)`)    | MEMORY_ONLY (역직렬화) | 90%       | 9.3 GiB    |
| `RDD[Array[String]]`                        | MEMORY_ONLY_SER        | 100%      | 771.7 MiB  |
| `RDD[Array[Any]]`                           | MEMORY_ONLY (역직렬화) | 100%      | 3.5 GiB    |
| `RDD[Array[Any]]`                           | MEMORY_ONLY_SER        | 100%      | 608.7 MiB  |
| DataFrame (스키마 추론 X, 전부 STRING)      | MEMORY (역직렬화)      | 100%      | 322.4 MiB  |
| DataFrame (스키마 추론 X, 전부 STRING)      | MEMORY_ONLY_SER        | 100%      | 319.0 MiB  |
| DataFrame (스키마 추론 O)                   | MEMORY (역직렬화)      | 100%      | 272.8 MiB  |
| DataFrame (스키마 추론 O)                   | MEMORY_ONLY_SER        | 100%      | 270.5 MiB  |

## Spark Standalone 구성

회사 내부적으로 Spark를 사용하여 프로세스를 처리할 일이 생김.
기존에는 CDP, HDP, CDH 등 빅데이터 클러스터 환경에 구축되어 있는 Spark를 사용하여 작업을 했지만,
해당 Spark는 Hadoop 환경에 귀속이 되어 있기에 해당 종속성을 최대한 제거한 채로 환경 구성을 진행하였다.

Scala 2.12 버전을 사용하기로 하여 Spark Version은 3.1.3으로 진행하였다.

구축하면서 많은 이슈들이 존재했다.

Spark without Hadoop 구축을 시작하였고, Standalone으로 구축하여 Master/Worker를 구동하였으나,
라이브러리 이슈로 구동이 되지 않았다.
Spark를 구동함에 있어서 아직까지는 Hadoop 라이브러리에 의존성이 많이 존재하는 듯하였고, Hadoop을 사용하지 않더라도
해당 필수 라이브러리들이 존재하지 않으면 구동 및 기본적인 Spark Job 제출이 되지 않아, Spark without Hadoop → Spark Hadoop 라이브러리를 포함한 버전으로 진행하여 구축을 완료하였다.

---

> 이 글은 velog에 따로 올렸던 「Apache Spark 실습」(2022-09-18), 「Spark Standalone 구성」(2024-04-01)을 합쳐 다듬은 글입니다.
