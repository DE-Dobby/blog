---
title: "Quartz 대안 배치 스케줄러 살펴보기: ElasticJob과 DolphinScheduler"
pubDatetime: 2024-09-20T13:54:33+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Quartz를 대신할 배치 스케줄러를 찾으며 살펴본 분산 스케줄링 라이브러리 ElasticJob과 DAG 기반 워크플로우 플랫폼 DolphinScheduler를 정리했다."
tags: [elasticjob, dolphinscheduler, quartz, scheduler, ha]
topic: "오케스트레이션·운영"
---

> 2024~2025년에 살펴본 내용입니다. ElasticJob은 3.x, DolphinScheduler는 3.x 버전 기준입니다.

배치작업을 이중화해야 하는 요건이 생겨 기존 Quartz가 아닌 다른 오픈소스를 찾아보면서 먼저 ElasticJob을 정리했고, 1년쯤 뒤 데이터 엔지니어링 오픈소스를 이것저것 보다가 눈에 들어온 DolphinScheduler를 이어서 정리했다. 하나는 애플리케이션에 붙이는 분산 스케줄링 라이브러리, 하나는 DAG 기반 워크플로우 플랫폼이라 성격은 다르지만 같은 고민에서 출발한 메모라 한 글로 묶었다.

## 1. ElasticJob

주기적인 작업 외에 단발성 작업이 많이 발생하는데, 해당 작업이 여기에 잘 맞을지는 의문이지만 적용 가능한지 기술 검토를 했었다.

> Apache ShardingSphere의 서브 프로젝트로, 분산 작업 스케줄링을 제공하는 오픈소스 라이브러리. 주로 대규모 시스템에서 안정적인 배치 작업을 처리하기 위한 목적으로 개발되었다. Quartz와 비슷한 기능을 제공하며, 특히 분산 환경에서 고가용성, 확장성, 장애 복구 등을 지원하는 것이 큰 특징이다.

![ElasticJob 구조 다이어그램: 비즈니스 로직과 ElasticJob 라이브러리를 내장한 애플리케이션 두 개가 ZooKeeper 레지스트리에 등록되고, 등록, 스케줄 트리거, 리더 선출, 샤딩, 실행, 장애 시 Failover 순으로 동작한다. 콘솔은 REST API로 ZooKeeper를 보고, 실행 이벤트와 로그는 별도 저장소에 쌓인다.](./images/quartz-alternative-schedulers/elasticjob-architecture.svg)
_Apache ShardingSphere ElasticJob 공식 문서를 참고해 다시 그림_

### ElasticJob 특징

1. **분산 스케줄링**: 여러 노드에서 동시에 작업을 실행하고, 각 노드에 작업을 분배하여 실행
2. **샤딩(Sharding)**: 작업을 여러 부분으로 나누어 여러 노드에서 분할 실행할 수 있으며, 이를 통해 대규모 작업의 성능을 극대화
3. **장애 복구**: 작업 실행 중 문제가 발생한 노드가 있으면, 다른 노드가 자동으로 작업을 인계받아 처리
4. **유연한 확장성**: 작업의 스케줄을 쉽게 관리하고 새로운 노드를 추가하여 수평적으로 확장
5. **다양한 작업 유형 지원**: SimpleJob, DataflowJob, ScriptJob 등

### ElasticJob 구성요소

#### Registry Center

ElasticJob은 ZooKeeper를 사용하여 분산된 여러 노드의 작업 상태를 중앙에서 관리한다.

- 작업의 분할 상태(Sharding), 실행 상태 등을 관리하고, 작업의 조정(작업 할당, 장애 복구)을 담당
- ZooKeeper를 통해 분산된 환경에서 노드 간의 상태 동기화를 효율적으로 처리

#### Scheduler

ElasticJob의 핵심 스케줄링 엔진으로, 내부적으로 Quartz 기반으로 동작한다.

- 주기적인 작업 스케줄을 관리하며, 지정된 시간에 맞춰 분산 환경에서 각 노드에 작업을 할당
- 분산된 환경에서도 작업의 트리거, 재시도, 장애 복구 등을 관리

#### Job Executors

세 가지 작업 실행 방식을 지원한다.

1. **SimpleJob**: 단순한 배치 작업
2. **DataflowJob**: 대량의 데이터를 처리할 때 적합한 데이터 흐름 기반의 배치 작업
3. **ScriptJob**: 외부 스크립트를 호출하여 실행하는 작업

#### 샤딩

작업을 여러 개의 샤드(shard)로 나누어 각 노드에 분배하여 실행할 수 있다. 대규모 작업을 분산 처리하여 처리 성능을 높이는 데 사용한다.

## 2. DolphinScheduler

Quartz와 ElasticJob을 본 뒤에 눈에 들어와서 정리를 남겨본다.

> 데이터/업무 파이프라인을 DAG 기반으로 스케줄링·실행·모니터링하는 오픈소스 플랫폼

### DolphinScheduler Architecture

![DolphinScheduler 구성도 다이어그램: 사용자가 Web UI와 API Server로 워크플로를 정의하면 메타데이터 DB에 저장되고, Master 여러 대가 DAG 스케줄링과 의존성 체크를 해 Worker 여러 대에 태스크를 분배한다. Alert Server가 메일과 Slack으로 알리고, 모든 서버가 ZooKeeper Registry에 등록되어 장애 시 Failover된다.](./images/quartz-alternative-schedulers/dolphinscheduler-architecture.svg)

- **분산 구조**
  - **Multi-Master / Multi-Worker** 구조
  - Master: DAG 스케줄링, 의존성 체크, 작업 분배
  - Worker: 실제 태스크 실행
- **구성 요소**
  - **API Server**: REST API 제공
  - **Alert Server**: 알림 전송 (메일, Slack 등)
  - **Web UI**: DAG 정의, 모니터링
  - **Registry**: 클러스터 메타데이터, 세션 관리 (기본 ZooKeeper, 3.x부터 etcd·JDBC 레지스트리도 선택 가능)
- **태스크 플러그인**
  - Shell, Python, Spark, Flink, Hive, Sqoop, HTTP, DataX 등 다양한 태스크 지원
- **Sub-Process**
  - 한 노드를 독립된 DAG(자식 워크플로우)로 캡슐화 가능 → 모듈화 및 재사용
- **운영 시나리오**
  - Master/Worker 장애 시 자동 **Failover**
  - Kubernetes 기반 클라우드 네이티브 배포 지원

### 장점

1. **강력한 DAG 시각화**: UI에서 의존성, 재시도, 타임아웃, 알림 등을 직관적으로 설정 가능
2. **확장성 & 고가용성**: Master/Worker 수평 확장, 장애 시 Failover로 안정성 확보
3. **유연한 통합**: 다양한 Task Plugin + HTTP 태스크로 외부 시스템/데몬과 손쉽게 연동
4. **모듈화 & 재사용**: Sub-Process DAG 기능으로 대규모 파이프라인을 계층화 가능
5. **클라우드/온프레미스 운영 모두 지원**: Kubernetes 기반 스케일 인/아웃 운영 사례 풍부
6. **오픈소스 생태계**: Apache 프로젝트, 활발한 커뮤니티와 문서화

### 단점

1. **운영 복잡도**: Master/Worker/API/Alert/Registry/DB 등 다수 컴포넌트 관리 필요
2. **레지스트리(ZooKeeper) 의존성**: ZK 튜닝/장애 대응 역량이 품질에 직접 영향
3. **버전별 호환성**: 일부 플러그인/기능이 버전별로 차이가 있어 업그레이드 주의 필요
4. **커스터마이징 난이도**: Worker 내부 TaskPlugin 확장은 난이도가 높아 보통 HTTP 태스크 패턴으로 우회

---

> 이 글은 velog에 따로 올렸던 「Elastic Job」(2024-09-20), 「DolphinScheduler」(2025-08-29)를 합쳐 다듬은 글입니다.
