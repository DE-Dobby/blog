---
title: "쿠버네티스 개념: 구성 요소와 Desired State로 움직이는 구조"
pubDatetime: 2022-10-23T16:11:51+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "쿠버네티스가 무엇인지, 클러스터를 이루는 컴포넌트와 Desired State를 맞춰 가는 동작 방식, 배포 흐름과 주요 오브젝트를 정리했다."
tags: [kubernetes, k8s]
topic: "오케스트레이션·운영"
series: "Kubernetes 다시 공부하기"
seriesOrder: 1
---

> 2022년에 처음 정리하고 2025년에 다시 보충한 글입니다. 2022년 부분의 "kubelet이 Docker에 컨테이너 실행을 지시한다"는 설명은 Docker를 런타임으로 쓰던 시절 기준이며, 지금은 containerd 같은 CRI 런타임을 씁니다(2편 참고).

2022년에 쿠버네티스를 처음 정리했는데, 또 잊어먹어 2025년에 리마인드차 꼼꼼히 다시 정리했다. 두 번에 걸쳐 따로 올렸던 개념 정리를 한 글로 모았다.

## 1. 쿠버네티스란?

쿠버네티스란 여러 개의 호스트(Node)를 하나로 묶어 관리하기 위한 오케스트레이션 툴이다.

> 공식 사이트의 정의로는 어플리케이션 컨테이너의 배포 자동화, 스케일링, 운영을 위해 설계된 오픈소스 플랫폼

- **컨테이너 오케스트레이션 플랫폼**
- 컨테이너 애플리케이션을 배포, 스케일링, 로드밸런싱, 복구까지 자동으로 관리
- **"원하는 상태(Desired State)"**를 선언하면, 쿠버네티스가 실제 상태를 계속 조정(Reconcile)

분산 환경에서 여러 대의 컴퓨팅 자원을 한 대의 컴퓨터처럼 운영할 수 있다.

하드웨어 벤더 및 플랫폼에 종속되지 않아 Public Cloud(AWS, Azure, GCP)에도 사용이 가능하며 Private Cloud, 베어메탈에도 배포가 가능하기 때문에 하이브리드 클라우드 솔루션으로 각광받고 있다.

### Docker와 차이

- **Docker**: 컨테이너를 **빌드/실행**하는 도구
- **Kubernetes**: 여러 노드에 흩어진 수많은 컨테이너를 **자동으로 배포·운영**하는 시스템
- 비유
  - Docker = "컨테이너 화물 박스"를 만드는 공장
  - Kubernetes = "수천 개 화물을 항구·트럭에 자동 분배하는 물류 시스템"

기존 VM 가상화와 컨테이너의 차이는 2편에서 Docker 동작 원리와 함께 정리했다.

## 2. 클러스터 구성 요소

![쿠버네티스 구성 및 설계](./images/k8s-1-concepts/architecture.png)

![Master와 Node로 이루어진 인프라](./images/k8s-1-concepts/infra-master-node.png)

쿠버네티스 클러스터는 크게 클러스터의 모든 상태를 저장/관리하는 Master(Control Plane)와 실제 Pod를 운영하는 Node(Worker Node)로 구성된다.

### Control Plane (중앙 두뇌)

#### API Server

![API Server를 경유하는 요청](./images/k8s-1-concepts/api-server.png)

모든 명령의 입구로, kubectl 요청을 처리한다. 쿠버네티스에서 가장 중요한 컴포넌트다.

- 쿠버네티스 내부의 모든 동작은 HTTP/HTTPS REST API를 통해 호출된다.
- 각각의 쿠버네티스 컴포넌트가 서로 직접 연결된 형태가 아니라 모든 컴포넌트는 API Server를 경유하여 통신
- 컴포넌트들은 API Server를 watch하고 있다가 자신과 관련된 부분의 변경사항이 있으면 변경사항을 업데이트
- 위 다이어그램을 보면 모든 요청이 API Server를 경유하여 각 컴포넌트로 전달되고 있음을 확인 가능

#### Controller Manager

원하는 상태와 실제 상태를 맞추는 조정기다.

k8s에서 ReplicaSet, Deployment 등의 Controller는 Pod의 복제/배포를 변경하는 명령을 수행하고 Pod의 상태를 관리한다. Controller Manager는 이 Controller들을 데몬 형태로 포함하고 있다.

쿠버네티스의 Pod는 Deployment, ReplicaSet에서 사용자가 설정한 Pod의 수를 유지하는데, 그것을 "Desired State"라 한다. Controller Manager에서 현재 상태를 감시하다가 설정한 Desired State와 다르면 설정한 Desired State를 유지하기 위한 작업을 실행하여 사용자가 지정한 Pod의 수를 유지한다.

#### Scheduler

어떤 Pod를 어떤 Node에서 실행할지 결정한다.

- 각 Node의 자원 사용 상황, 노드당 클러스터 분배 비율을 기반으로 컨테이너를 배치
- Node에 배치된 Pod는 각 Node의 Kubelet 컴포넌트에 의해 컨테이너로 생성

#### etcd

분산 Key/Value 저장소로, 클러스터 상태를 저장한다.

- 클러스터 설정 및 현재 상태(클러스터의 각 노드, 노드에서 동작 중인 Pod 등의 모든 상태)를 저장
- Service Discovery에서 사용하는 SkyDNS의 데이터 저장

### Worker Node (실행부)

#### Kubelet

- Node마다 한 개씩 떠 있는 Node Agent로, 노드 내 Pod 실행을 관리
- Service, Pod를 실행/중지하고 Desired State 유지
- 주기적으로 Node의 상태를 Check하여 API Server에 Report

#### cAdvisor

- 동작 중인 컨테이너의 리소스 사용량과 퍼포먼스를 모니터링
- 모니터링한 결과는 Kubelet에 의해 Master의 API Server로 전달된다.

#### Kube-Proxy

- 네트워크 프록시 + 로드밸런서의 역할로, Service 네트워크 트래픽을 처리
- 외부의 요청을 분산된 Pod로 전달
- 컨테이너 간의 통신을 위해서 iptables rules를 변경

#### Container Runtime

- 컨테이너 실행기 (containerd, CRI-O 등)

## 3. Kubernetes의 Input은 Action이 아닌 Desired State

Kubernetes 공식 홈페이지의 다큐멘테이션을 읽으면 유독 Desired State라는 단어가 많이 등장한다. 이는 Kubernetes를 이해하는 데에 있어서 핵심적인 부분이다.

Docker에서 컨테이너를 띄우는 명령어는

```bash
docker run <image>
```

이다. 이 커맨드는 docker engine에게 "이 이미지를 베이스로 컨테이너를 하나 띄워주세요"라는 한 가지 action을 지시하는 것이다.

반면, Kubernetes는 그렇지 않다. 우리는 Kubernetes에게 "어플리케이션 배포 상황을 다음과 같이 유지해주세요"라는 Desired State를 넘겨준다. 그러면 Kubernetes는 current state를 지속적으로 모니터링하고, current state와 desired state 사이에 다른 부분이 있을 경우 이를 일치하도록 만든다. 이 미묘한 차이를 이해하는 것이 Kubernetes를 쉽게 이해할 수 있는 핵심이다.

"개발자가 원하는 상태"를 기술하는 것이기 때문에, 개발자가 서버를 배포할 때 직접적인 명령어를 보내지 않고 상태를 기술하는 방식을 사용한다. 대표적으로는 yaml 파일로 기술된 앱 디스크립션 파일이 있다.

![Desired State 1](./images/k8s-1-concepts/desired-state-1.png)

![Desired State 2](./images/k8s-1-concepts/desired-state-2.png)

### 컴포넌트가 Desired State를 맞춰 가는 과정

이제 Kubernetes가 Desired State를 유지하기 위해 내부적으로 어떻게 동작하는지를 알아보고, 이를 Kubernetes의 각 컴포넌트와 workload와 연결해보려 한다.

설명에 앞서, Kubernetes는 꽤나 많은 컴포넌트로 이루어져 있다. 각 컴포넌트는 최소한의 책임을 가지고 각자 자기가 할 일만 수행하며, 컴포넌트들이 조합되었을 때 비로소 Kubernetes가 하나의 시스템으로 작동한다.

우리가 Kubernetes를 통해서 한 어플리케이션을 배포하는 상황을 가정해보자. 이 어플리케이션을 구운 이미지는 이미지 A이다. 그리고 우리는 이 어플리케이션을 총 4대 띄우고 싶다.

우선, 위에서 Kubernetes는 Desired State를 input으로 받는다고 했다. 일반적으로 유저가 정의하는 Desired State는 Deployment Object이다.

예를 들어, 유저는 kubectl을 통해 Kubernetes Master node에 노출된 api server 컴포넌트에 "이미지 A의 컨테이너가 하나 있는 Pod을 4개 띄운 상태로 유지해주세요"라는 Deployment Object를 만들라고 명령한다. 그러면 api server는 http 요청을 받고 etcd라는 저장소에 해당 Deployment object의 정보를 저장하기만 한다.

Deployment Object를 저장하면, Controller Manager라는 컴포넌트가 이를 감지하고 이에 대응하는 ReplicaSet object를 생성한다. 위 상황에서는 "이미지 A에 대해 4개의 컨테이너 복사본을 유지한다"는 ReplicaSet object를 하나 만들라고 api server에게 명령할 것이다. 그러면 api server는 이를 etcd에 저장(생성)한다.

ReplicaSet Object 역시 Controller의 일종이기 때문에, Controller Manager가 ReplicaSet Object의 생성을 감지한다. 그러면 Controller Manager는 ReplicaSet Object에 적힌 대로 이미지 A를 기반으로 Pod을 4개 생성한다. 여기서 중요한 것은 Controller Manager가 Pod을 실제 Node에 띄우지는 않고 단지 생성만 한다는 것이다.

이렇게 아무 데도 띄워져 있지 않은 Pod을 어떤 Node에 띄울지 결정하는 것은 Scheduler의 책임이다. Scheduler는 실제 물리적인 서버에 띄워져 있지 않은 Pod을 감지하여 적절한 서버에 연결시켜주는 역할'만' 한다. 심지어 띄워주지도 않고 어떤 Node에 띄워져야 하는지만 결정해서 etcd에 저장한다.

Scheduler가 Pod과 Node를 연결한 정보를 etcd에 적으면, 이 정보를 기반으로 실제 Pod을 Node에 띄우는 것은 각 Node에서 실행되고 있는 kubelet이라는 프로그램의 역할이다. kubelet은 자신의 Node에 Pod이 새로 할당되면 Container Runtime Interface(CRI)를 통해 docker 같은 컨테이너 런타임에 실제로 컨테이너를 띄우는 명령을 날린다.

![컴포넌트 간 동작 흐름](./images/k8s-1-concepts/component-flow.png)

모든 정보는 etcd에 저장되고 api server를 통해 각 컴포넌트에 노출된다. Kubernetes의 컴포넌트들은 전부 api server를 바라보며 변화를 감지하고 있다. 그러다가 자신의 책임인 변화가 감지되면 자신이 해야 할 일만 처리한다. 그리고 각 컴포넌트의 책임은 다음과 같다.

- **api server**: 유저나 다른 컴포넌트의 명령을 받아 object를 관리(CRUD)
- **Controller Manager**: 새로운 Controller를 감지하고 이를 처리
  - Deployment Controller → ReplicaSet Controller
  - ReplicaSet Controller → new unbound Pods
- **Scheduler**: unbound Pods를 감지하고 이를 처리
  - unbound Pods → bound Pods
- **kubelet**: bound Pods를 감지하고 실제로 Pod을 띄움

이러한 상태 감지와 이에 대응되는 action은 끊임없이 이루어진다. Kubernetes는 지속적으로 각종 current state를 측정하여 저장한다. 그리고 각 컴포넌트는 자신이 바라보는 Current state와 Desired state가 일치하도록 최선을 다한다.

## 4. 전체 파이프라인 흐름

위 동작을 YAML 작성부터 외부 노출까지 배포 순서로 다시 따라가 보면 다음과 같다.

![Kubernetes 전체 파이프라인](./images/k8s-1-concepts/pipeline.png)

### 1. YAML 작성

YAML 및 JSON 파일에 ConfigMap과 Secret을 정의.

### 2. 이미지 Push

쿠버네티스에서 애플리케이션을 실행하려면, 애플리케이션을 docker image로 만들어 도커 허브에 push 필요.

### 3. kubectl 명령

kubectl 명령어를 실행하면 kube-apiserver에 REST API로 YAML이나 JSON으로 작성된 파일이 전송된다. kubectl이 kube-apiserver에 yaml 파일 전송 시, JSON 형식으로 정보를 변환시켜 전송한다.

### 4. kubectl이 kube-apiserver 호출

kube-apiserver가 YAML 파일을 읽고 난 뒤, kube-apiserver는 kube-scheduler에게 각 컨테이너에 필요한 리소스를 계산하라고 명령을 내림.

### 5. 스케줄링

kube-scheduler는 사용 가능한 노드에 pod을 할당.

### 6. 노드에 명령

kube-apiserver가 노드의 kubelet에게 명령을 하고, 해당 노드의 kubelet은 pod이 스케줄링됐다는 것을 전달받는다.

### 7. kubelet은 도커에 이미지 실행 지시

kubelet이 Docker(container runtime)에게 이미지 실행을 명령.

위와 같이 kubelet이 직접 도커에 명령을 내려 이미지를 실행할 수도 있지만, 매우 번거롭고 불편하다. 특히나 롤링 업데이트와 같은 작업을 할 경우 일일이 다 배포해 줘야 하기 때문이다. 그래서 kubelet이 docker에게 명령을 내리는 것이 아닌 kube-controller-manager → controller → deployment → replicaset을 이용해 pod을 생성, 관리, 배포한다.

![Controller와 Deployment를 통한 Pod 관리](./images/k8s-1-concepts/controller-deployment.png)

### 8. 도커 허브에서 이미지 pull

도커 이미지가 해당 노드 상에 없다면, 도커 허브에서 이미지를 pull해오고, 이미지를 pull해온 후 도커는 컨테이너를 생성 및 실행.

### 9. expose

위의 과정을 통해 생성된 pod들은 service 오브젝트에 의해 외부로 노출된다.

또한 service와 함께 Ingress Controller를 같이 사용하여 효과적인 클러스터 관리를 가능케 함. (클라우드를 같이 사용하는 경우 loadbalancing을 같이 사용)

## 5. 쿠버네티스 오브젝트

### Pod

쿠버네티스의 가장 작은 배포 단위(Unit)로, 1개 이상의 컨테이너, 네트워크, 스토리지 등이 포함된다.

- 1개의 Pod 내부에는 1개 이상의 컨테이너가 존재한다.
- 1개의 Pod는 여러 개의 물리서버에 나눠지는 것이 아니고 1개의 물리서버(Node) 위에 올라간다.
- Pod 내부의 컨테이너들은 네트워크와 볼륨을 공유하기 때문에 localhost로 통신 가능.

### 오브젝트 비교

| 오브젝트          | 목적                            | 특징                                       | 비유              |
| ----------------- | ------------------------------- | ------------------------------------------ | ----------------- |
| **Pod**           | 가장 작은 실행 단위             | 1개 이상 컨테이너 + 공유 네트워크/스토리지 | 컨테이너 박스 1개 |
| **ReplicaSet**    | Pod 개수 보장                   | 항상 N개 유지 (죽으면 새로 생성)           | 예비 병력 유지    |
| **Deployment**    | ReplicaSet 관리 + 업데이트/롤백 | 롤링 업데이트/버전 관리 지원               | 부대 운영+교대    |
| **Service**       | Pod 집합 네트워크 접근점 제공   | ClusterIP/NodePort/LoadBalancer 지원       | 고정 전화번호     |
| **Ingress**       | 외부 트래픽 라우팅              | 도메인/경로 기반 L7 라우팅                 | 건물 입구 안내원  |
| **ConfigMap**     | 일반 설정 값 관리               | ENV/파일로 주입                            | 매뉴얼            |
| **Secret**        | 민감정보 관리                   | Base64 저장, 마운트/ENV                    | 금고              |
| **Volume/PV/PVC** | 데이터 영속성                   | Pod 재시작 후에도 데이터 유지              | 외장하드          |
| **Job**           | 일회성 작업                     | 완료되면 종료                              | 택배 1회 배송     |
| **CronJob**       | 주기적 작업                     | 스케줄 기반 반복 실행                      | 정기 구독 배송    |
| **Namespace**     | 리소스 논리적 격리              | 팀/환경별 분리                             | 아파트 단지 동    |

## 6. 예시: Nginx 웹 배포

예를 들어 nginx 웹서버를 배포한다고 하면 다음과 같다.

### 1. Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-pod
spec:
  containers:
    - name: nginx
      image: nginx:1.25
```

컨테이너 하나만 실행. 죽으면 수동으로 다시 만들어야 함.

### 2. Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-deploy
spec:
  replicas: 3
  selector:
    matchLabels: { app: nginx }
  template:
    metadata: { labels: { app: nginx } }
    spec:
      containers:
        - name: nginx
          image: nginx:1.25
```

항상 3개 유지, 자동 복구, 버전 업/롤백 가능.

### 3. Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-svc
spec:
  selector: { app: nginx }
  ports:
    - port: 80
      targetPort: 80
  type: NodePort
```

Pod들이 죽고 새로 떠도, nginx-svc라는 안정된 주소로 접근 가능.

### 4. Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: nginx-ing
spec:
  rules:
    - host: nginx.local
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: nginx-svc
                port:
                  number: 80
```

외부에서 http://nginx.local 로 들어오면 Service로 연결.

---

참고: https://suhwan.dev/

> 이 글은 velog에 따로 올렸던 「Kubernetes」·「Kubernetes 전체 파이프라인 흐름 설명」·「Kubernetes 추가 정리본」(2022-10-23), 「쿠버네티스 개요」(2025-09-20)를 합쳐 다듬은 글입니다.
