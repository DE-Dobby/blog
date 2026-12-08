---
title: "Hive·Impala 정리: 실행 엔진, 테이블, 조인, 정렬"
pubDatetime: 2022-05-29T13:00:41+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Hadoop 위에서 SQL을 쓰는 두 방법, Impala 구조와 Hive on Tez, 그리고 Hive 테이블 종류·버켓팅·조인·정렬을 한 번에 정리했다."
tags: [hive, impala, tez, hadoop]
topic: "배치·처리 엔진"
---

Hadoop에 쌓인 데이터를 SQL로 조회할 때 가장 많이 쓰는 두 가지가 Hive와 Impala다. 회사 솔루션을 주로 CDH 환경에서 Impala로 돌리다가, HDP·CDP 환경에서 Hive on Tez를 만나면서 따로 정리해 두었던 내용을 한 글로 모았다.

## 1. Apache Impala

> Hadoop 기반 데이터를 SQL를 이용해 실시간 질의할 수 있게 해주는 시스템

기존 Hive를 이용하여 동일한 기능을 사용할 수 있지만, Hive 경우 MapReduce 프레임워크를 이용하기에 속도적으로 큰 차이를 보인다.
Impala는 실시간 데이터 접근을 위해 임팔라 자체 고유 분산 처리엔진을 사용하여 처리한다.

### Impala 구조

![Impala 구조](./images/hive-impala/impala-architecture.png)

#### Impalad

Impalad는 impala daemon으로 실제 쿼리를 수행하는 역할을 담당합니다.
Impalad는 그림과 같이 Query Compiler, Query Coordinator, Query Executor로 이루어져 있습니다.

Compiler는 말그대로 client에서 요청받은 SQL 질의를 Compile 한 후 어떻게 처리할지 결정합니다.
Coordinator는 Compiler가 전달한 요청서를 받아 각각 다른 호스트에 있는 Impalad의 Executor에 요청합니다.

**이는 데이터의 locality를 보장하며 이로인해 분산 질의 처리가 가능해지며 성능이 향상됩니다.**

마지막으로 Executor는 실제로 자신이 담당하는 데이터에 대해서 SQL 질의를 수행하는 역할을 합니다. 질의 수행이 끝난 Executor는 Coordinator에게 결과를 반환합니다.

각 Impalad는 metadata를 가지고 있습니다. 이 metadata에는 필요한 데이터가 어느 호스트(노드)에 있는지에 대한 mapping 정보가 담겨 있고, 각 Impalad가 metadata를 가지고 있기 때문에 Client의 요청은 모든 Impalad가 수신할 수 있습니다.

#### StateStore

StateStore는 각 Impalad의 상태를 관리하며 데이터 일관성을 위해 Metadata의 변경 사항을 모든 Impalad에 브로드캐스팅하는 역할을 담당합니다.

StateStore가 없다고 Impala가 동작하지 않는 건 아닙니다. 다만, 클러스터 내에서 Impalad가 제외된 경우 쿼리 가능한 daemon 그룹에서 제외를 못하며, metadata 갱신이 안되는 경우가 발생할 수 있습니다. 사실상 운영시 StateStore도 띄워야 합니다.

#### Catalog Service

Catalog Service는 Impala 쿼리로 데이터의 CUD 혹은 DDL 작업 시, 이를 impalad의 metadata에 반영하기 위해 StateStore에 브로드캐스팅해달라고 요청하는 역할을 담당합니다.
브로드캐스팅은 StateStore를 통해서 수행되므로 Catalog Service와 StateStore는 같은 호스트에서 수행하는 것이 좀 더 효율적입니다.

## 2. Hive on Tez

Hive에 경우 실행엔진을 MR, TEZ, SPARK 중에 선택할 수 있고, 2.0 버전부터는 기본적으로 테즈엔진을 사용한다.

### TEZ vs MapReduce

![TEZ vs MapReduce](./images/hive-impala/tez-vs-mapreduce.png)

비교 사진만 보아도 효율성에서 크게 차이가 난다.

TEZ는 YARN기반의 데이터 처리를 위한 프레임워크이다.

방향성 비순환 그래프(DAG)를 사용해서 Dataflow Graph를 정의한다는 점이 특징이며, 이러한 특징 덕분에 SQL 실행 전에 작업량, 리소스에 대해 최적화된 실행 계획을 설계할 수 있다. 실행 중에 동적으로 그래프를 변경하며 실행 계획을 최적화하는 데 도움을 줄 수 있다.

TEZ는 MapReduce 동작 방식과 동일하게 Yarn을 통해 container를 할당받는데 이러한 container를 재사용한다. 재사용함으로써 container 리소스를 재할당 받는 메모리의 오버헤드를 줄이는 장점이 있다.

MapReduce는 Map 단계에서 데이터를 읽고 중간 산출물을 생성하고, Reduce 단계에서 중간 산출물을 다시 읽어들여 처리하고 최종 결과를 출력한다. MR 엔진 위에서는 앞의 절차를 HDFS에 쓰고 읽으며 진행된다. 작업 중간에 발생되는 임시 데이터도 모두 디스크 상에 읽고 쓰는 방식으로 처리하기 때문에 IO 작업이 빈번히 일어나고 이에 따른 오버헤드가 발생된다.

TEZ는 각 STAGE에서 나온 중간 산출물(Map 단계의 결과물)을 메모리에 저장 후 Reduce 단계로 넘겨 처리하기 때문에 IO가 줄고 속도가 빨라진다.
HDFS에 읽고 쓰는 불필요한 단계를 감소시킴으로써 기존 MapReduce의 단점을 해결한 것이 큰 포인트이다.

## 3. Managed Table vs External Table

메타스토어에 저장되는 테이블의 종류에는 2가지가 존재한다.

### 1) Managed Table (Internal table)

- 생성 시 location(hive.metastore.warehouse.dir) 위치의 directory에 저장되는 테이블
- 기본적으로 /user/hive/warehouse/databasename.db/tablename/ 위치에 저장
- location(hive.metastore.warehouse.dir) 변경 가능
- DROP Table/Partition 시, 메타스토어의 정보와 데이터가 함께 삭제
- 수명주기를 관리해야 하거나, 임시테이블을 생성할 때 사용

### 2) External Table

- 외부테이블은 외부 파일의 메타 데이터/스키마를 설명하는 테이블
- 테이블 생성 시 location을 지정해야 되는 테이블
- 파일이 이미 있거나, 원격 위치(S3, 원격 HDFS)에 있을 때 사용
- DROP Table/Partition 시, 메타스토어의 정보만 삭제되고, 데이터와 디렉토리는 유지(옵션을 통해 삭제 가능)

## 4. Bucketing

- 버켓팅은 지정된 칼럼의 값을 해쉬 처리하고 지정한 수의 파일로 나누어 저장
- 조인에 사용되는 키로 버켓 칼럼 생성 → 소트 머지 버켓(SMB) 조인으로 처리되어 수행속도가 빨라짐
- Bucketing을 하면 Join을 하거나 샘플링 작업을 할 경우 성능향상

**버켓팅과 파티션의 차이?**
간단하게 말하자면 파티션은 데이터를 디렉토리별로 나누어 저장하는 방식이고, 버켓팅의 경우 데이터를 파일별로 나누어 저장하는 방식이다.

## 5. Join Type

### 1) Shuffle Join (Merge Join)

- 셔플(Shuffle) 단계에서 조인을 처리
- 두 개의 테이블을 조인할 때 각 테이블을 맵(Map) 단계에서 읽고, 파티션 키를 조인 키로 설정하여 셔플 단계에서 조인 키를 기준으로 리듀서로 데이터가 이동되고 테이블을 조인

### 2) Map Join (Broadcast Join)

- 두 개의 테이블 조인 시 하나의 테이블이 메모리에 로드 되어 처리
- 하나의 테이블이 메모리에 올라갈 수 있을 정도로 작을 경우 사용
- hive.auto.convert.join이 true일 때 적용
- hive.auto.convert.join.noconditionaltask.size = 10MB(기본값)

### 3) SMB Join

- 조인 테이블이 버켓팅 되어 있을 때 사용
- 버켓팅된 키의 정보를 이용하여 빠르게 조인을 처리
- 어떤 크기의 테이블에서도 가장 빠른 속도로 조인을 처리

## 6. 정렬 (Order, Sort, Distribute, Cluster By)

크게 Order By, Sort By, Distribute By, Cluster By 4가지로 나뉜다.

### Order By

- 1개의 리듀서로 전체 데이터 정렬
- 데이터 용량이 클수록 오류 발생확률 높아짐

### Sort By

- 리듀서별로 데이터 정렬
- 리듀서 개수가 많을수록 속도는 빠름
- 최종데이터가 정렬이 되지 않아 단독으로는 정렬용도로 사용 불가

### Distribute By

- Group By랑 유사
- 데이터가 리듀서로 갈 때, 같은 컬럼 값인 데이터들을 모아서 리듀서로 보내짐

### Cluster By

- Distribute By와 Sort By를 같이 사용한 정렬
- Distribute By로 기준 컬럼을 두고 여러 리듀서로 보내어 Sort By 처리

---

> 이 글은 velog에 따로 올렸던 「Apache Impala」(2022-05-29), 「Apache Hive on Tez」(2022-09-18), 「Hive 추가 정리」·「Hive 정렬」(2023-01-08)을 합쳐 다듬은 글입니다.
