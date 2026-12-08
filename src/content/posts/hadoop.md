---
title: "Hadoop 구성요소와 1.0→2.0 변화"
pubDatetime: 2022-11-08T21:46:05+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "HDFS의 NameNode·DataNode·HA 구성요소를 정리하고, Hadoop 1.0의 JobTracker·TaskTracker가 2.0에서 YARN으로 바뀐 이유와 구조를 정리했다."
tags: [hadoop, hdfs, yarn, mapreduce]
topic: "배치·처리 엔진"
---

> 2022년에 Hadoop 2.x 기준으로 정리한 글입니다.

> 회사에 다니면서 많이 다뤄봤지만 기본적인 개념이 많이 부족한 것 같아 정리해본다.

먼저 HDFS의 구성요소를 정리하고, Hadoop 1.0의 MapReduce 구조가 2.0에서 YARN으로 어떻게 바뀌었는지 이어서 적는다. Hadoop 1은 써본 적은 없지만 어떻게 발전이 되었는지 정리해두면 좋을 것 같다.

## 1. HDFS (Hadoop Distributed File System)

![HDFS 구조 다이어그램: 클라이언트가 NameNode에서 블록 위치를 조회한 뒤 DataNode와 직접 읽고 쓰며, 블록마다 서로 다른 DataNode 3곳에 복제본이 있고 DataNode는 NameNode에 heartbeat와 블록 리포트를 보낸다](./images/hadoop/hdfs-architecture.svg)

하둡 클러스터는 하나의 마스터(NameNode)와 여러 개의 DataNode로 구성된다.

### NameNode (Master)

- 클라이언트의 파일 접근 요청에 응답하고, 파일·디렉터리 **메타데이터**를 관리한다.
- 변경 사항은 NameNode 로컬 파일 시스템에 남긴다.
  - **EditLog**: 파일 변경 사항(트랜잭션 로그)
  - **FsImage**: 전체 네임스페이스 이미지
- 재시작 시 FsImage를 먼저 읽고 EditLog를 차례로 병합해서 기동한다. EditLog가 많이 쌓일수록 기동이 느려진다.
- 단일 마스터라 NameNode가 죽으면 HDFS 전체를 쓸 수 없다. 디스크 장애면 FsImage·EditLog까지 잃을 수 있어서 HA 구성(Active/Standby)으로 대비한다.

### Secondary NameNode

- 주기적으로 FsImage와 EditLog를 가져와 EditLog를 FsImage에 병합하고(체크포인트), 결과를 NameNode에 돌려준다.
- CPU·IO를 많이 쓰는 작업이라 별도 노드에서 돌리는 게 좋다.
- Hadoop 2에서도 HA를 켜지 않으면 이 용도로 쓸 수 있다.

### Standby NameNode와 JournalNode (HA)

![NameNode HA 다이어그램: Active NameNode가 JournalNode 3대에 EditLog를 기록하고, Standby NameNode가 이를 읽어 동기화한 뒤 체크포인트로 새 FsImage를 Active에 전달하며, DataNode는 두 NameNode 모두에 블록 리포트를 보낸다](./images/hadoop/namenode-ha.svg)

- NameNode를 Active/Standby 두 대로 두고, Standby는 Active의 변경 사항(EditLog)을 계속 자기 네임스페이스에 반영한다.
- Active에 장애가 나면 Standby가 곧바로 Active 역할을 맡는다 → SPOF 해결.
- 체크포인트도 Standby가 맡는다. 네임스페이스를 새 FsImage로 저장하고 Active가 그걸 쓰게 하면 끝이라 Secondary NameNode보다 단순하다.
- 처음에는 NFS 같은 공유 저장소에 EditLog를 두었는데, 그 저장소가 다시 SPOF가 된다.
- 그래서 NameNode에 **QuorumJournalManager(QJM)**를 두고, JournalNode 여러 대(과반수)에 **EditLog**를 기록·동기화하는 방식으로 HA를 완성했다. FsImage는 각 NameNode 로컬에 있다.

### DataNode (Slave)

- 블록 크기는 64MB(Hadoop 1)~128MB(Hadoop 2)로, 4KB 수준인 일반 디스크 파일 시스템보다 훨씬 크다. 다루는 파일 자체가 수백 MB~TB 단위라서다.
- 블록보다 작은 파일이 블록 전체 크기를 차지하지는 않는다. 다만 NameNode가 메타데이터를 전부 메모리에 들고 있어서, 작은 파일이 많으면 NameNode에 부담이 된다 → HDFS에 맞지 않는다.
- 블록 유실을 전제로, 기본 **복제 계수 3**으로 서로 다른 DataNode에 복제본을 둔다. DataNode 하나가 통째로 날아가도 다른 복제본으로 읽을 수 있다.

### HDFS 읽기·쓰기

- 클라이언트는 NameNode에서 블록 위치만 받고, 실제 읽기·쓰기는 DataNode와 직접 한다. NameNode는 파일 IO에 관여하지 않는다.
- 읽기가 몰리는 파일은 복제 계수를 늘려 더 많은 노드에 분산시키면 부하를 나눌 수 있다.
- 클라이언트 쪽에서는 `DistributedFileSystem`이 NameNode와 RPC로 통신하고, `FSDataInputStream`이 데이터를 읽는다.
- 보통 클라이언트는 MapReduce 같은 애플리케이션으로, 워커 노드(DataNode)에서 돈다. Hadoop 2부터는 YARN이 블록이 있는 노드에서 애플리케이션이 실행되도록 자원을 할당한다.

## 2. Hadoop 1.0

### 구성요소

- HDFS: NameNode, DataNode
- MapReduce: JobTracker, TaskTracker

### JobTracker와 TaskTracker

- **JobTracker**: NameNode처럼 단일 마스터. Job의 Map/Reduce 태스크를 스케줄링·관제하고, 실패한 태스크는 다른 TaskTracker에 재할당한다. NameNode와는 다른 노드에 두는 게 좋다.
- **TaskTracker**: 태스크를 실행한다. 보통 DataNode와 같은 노드에서 돈다.
- JobTracker도 **SPOF**다. 죽으면 MapReduce Job이 모두 실패하고, 복구 전까지 다시 실행할 수 없다. 다만 HDFS 동작에는 영향이 없다.

## 3. YARN 도입 배경

![Hadoop 1.0과 2.0 비교 다이어그램: Hadoop 1.0은 JobTracker 하나가 리소스와 Job을 모두 관리하고 TaskTracker는 고정된 Map·Reduce 슬롯을 가지며, Hadoop 2.0 YARN은 ResourceManager(ApplicationsManager, Scheduler)와 NodeManager의 컨테이너, Job마다 생기는 ApplicationMaster로 역할을 나눈다](./images/hadoop/hadoop1-vs-yarn.svg)

1. **효율적인 자원 관리**: 1.0의 TaskTracker는 Map/Reduce 슬롯이 고정 크기로 나뉘어 있어서, 매퍼는 바쁜데 리듀서는 노는 일이 생겼다. 2.0은 슬롯 구분 없이 리소스 풀의 컨테이너에서 돌고, 클러스터 상황과 Job 요구에 따라 컨테이너 수가 정해진다.
2. **확장성**: JobTracker 하나가 리소스와 Job을 모두 관리해서 4천 대 이상 클러스터, 4만 개 이상 동시 태스크를 감당하지 못했다. YARN은 ResourceManager와 ApplicationMaster를 분리해 해결했다.
3. **다양한 처리 엔진**: MapReduce 외 엔진도 YARN API로 올릴 수 있게 됐다. Batch, Interactive, Realtime, Streaming을 모두 지원한다.

## 4. Hadoop 2.0과 YARN

Hadoop 2로 넘어오면서 JobTracker·TaskTracker 대신 YARN을 쓴다.

### YARN 구성요소

- ResourceManager
  - ApplicationsManager
  - Scheduler
- NodeManager
- ApplicationMaster
- Container

### 역할 분리

- YARN의 마스터는 **ResourceManager**이고, ApplicationsManager와 Scheduler 두 컴포넌트로 이루어진다. 클러스터 전체 리소스 안에서 여러 애플리케이션이 돌 수 있게 총괄한다.
- JobTracker 역할은 ResourceManager가, TaskTracker 역할은 워커 노드(DataNode와 같은 노드)의 **NodeManager**가 가져갔다.
- NodeManager는 DataNode가 NameNode에 heartbeat·블록 리포트를 보내듯, ResourceManager에 heartbeat와 노드 리소스 상태를 보낸다.
- 핵심은 리소스 관리와 애플리케이션 스케줄링·모니터링을 서로 다른 컴포넌트로 나눈 것이다.

### YARN Job 실행 방식

![YARN Job 실행 흐름 다이어그램: Client가 Job을 제출하면 ApplicationsManager가 ApplicationMaster용 컨테이너를 할당하고, ApplicationMaster가 Scheduler에 컨테이너를 요청해 각 NodeManager가 컨테이너를 실행하며, 완료되면 ApplicationsManager에 보고한다](./images/hadoop/yarn-job-flow.svg)

1. 클라이언트가 Job을 제출하면 ApplicationsManager가 받아 ApplicationMaster용 컨테이너 할당을 요청한다.
2. ApplicationMaster는 필요한 컨테이너를 Scheduler에 요청하고, Scheduler는 노드 자원 상태에 따라 컨테이너를 할당한다.
3. 컨테이너 생성은 각 NodeManager가 맡고, 컨테이너는 ApplicationMaster의 워커로 애플리케이션을 실행한다.
4. ApplicationMaster는 컨테이너 상태를 추적하다가 실행이 끝나면 ApplicationsManager에 알린다.
5. 끝나기 전에 ApplicationMaster가 비정상 종료되면, ApplicationsManager가 다른 워커 노드에 ApplicationMaster를 다시 할당해 재시작한다.

---

> 이 글은 velog에 따로 올렸던 「Hadoop 구성요소」(2022-11-08), 「Hadoop 1.0 vs 2.0 정리」(2022-11-13)를 합쳐 다듬은 글입니다.
