---
title: "쿠버네티스 실습: Pod부터 Ingress까지"
pubDatetime: 2022-10-23T16:18:43+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "kubectl로 Pod를 만들고 조회·삭제하는 기본 실습부터 Minikube에서 직접 빌드한 이미지를 Pod로 띄우고, Service와 Ingress 개념을 정리하기까지의 실습 기록이다."
tags: [kubernetes, k8s, minikube, docker, ingress]
topic: "오케스트레이션·운영"
ogImage: "./images/k8s-3-practice/cover.png"
series: "Kubernetes 다시 공부하기"
seriesOrder: 3
---

> 1장은 2022년, 2~3장은 2025년에 Minikube 환경에서 실습하며 정리한 내용입니다.

개념을 정리한 뒤 실제로 손을 움직여 본 기록이다. kubectl로 Pod를 다루는 기본 실습부터, 직접 만든 이미지를 Pod로 띄우고 Ingress 개념을 정리하기까지 순서대로 모았다.

## 1. Pod 기본 실습

강의 실습 환경에서 Pod를 생성·조회·삭제하는 문제를 풀며 확인한 내용이다. 아래 실행 예시는 당시 결과를 바탕으로 필요한 부분만 다시 옮겨 적은 것이다.

### 1. 파드 생성

nginx 이미지로 새 Pod를 생성한다.

실행 예시:

```bash
kubectl run nginx-pod --image=nginx
kubectl get pods
```

```text
pod/nginx-pod created

NAME        READY   STATUS              RESTARTS   AGE
nginx-pod   0/1     ContainerCreating   0          6s
...
NAME        READY   STATUS    RESTARTS   AGE
nginx-pod   1/1     Running   0          31s
```

### 2. 파드 조회 (사용 이미지 확인)

Pod를 만드는 데 사용된 이미지를 조회한다.

실행 예시:

```bash
kubectl get pods
kubectl describe pod busybox-5rg9f
```

```text
NAME            READY   STATUS    RESTARTS   AGE
busybox-5rg9f   1/1     Running   0          25s
busybox-fw986   1/1     Running   0          25s
busybox-nmc2z   1/1     Running   0          25s
nginx-pod       1/1     Running   0          80s

Name:           busybox-5rg9f
Status:         Running
Controlled By:  ReplicaSet/busybox
Containers:
  busybox:
    Image:      busybox
    Command:    sleep 1000
    State:      Running
```

### 3. 파드가 생성된 노드 조회

실행 예시:

```bash
kubectl get pods -o wide
```

```text
NAME            READY   STATUS    IP           NODE
busybox-5rg9f   1/1     Running   10.244.0.6   controlplane
busybox-fw986   1/1     Running   10.244.0.5   controlplane
busybox-nmc2z   1/1     Running   10.244.0.7   controlplane
nginx-pod       1/1     Running   10.244.0.4   controlplane
```

### 4. 파드 컨테이너 실행 오류 추적

webapp Pod 안의 agentx 컨테이너가 왜 오류 상태인지 추적한다.

실행 예시:

```bash
kubectl describe pod webapp
```

```text
Events:
  Type     Reason   From      Message
  Normal   Started  kubelet   Started container nginx
  Warning  Failed   kubelet   Failed to pull image "agentx": ... repository does not exist or may require 'docker login'
  Normal   BackOff  kubelet   Back-off pulling image "agentx"
  Warning  Failed   kubelet   Error: ImagePullBackOff
  Warning  Failed   kubelet   Error: ErrImagePull
```

nginx 컨테이너는 정상 실행됐고, agentx 컨테이너는 존재하지 않는 이미지를 받으려다 `ImagePullBackOff` 상태에 머문다.

### 5. `kubectl get pods`의 READY 컬럼 의미

- Pod 안에서 실행 중인 컨테이너 수 / Pod의 전체 컨테이너 수

### 6. 파드 제거

실행 예시:

```bash
kubectl delete pod webapp
```

```text
pod "webapp" deleted
```

## 2. Minikube에서 Dockerfile 기반 Pod 실행

간단히 실습 하나하나씩 해보려고 한다. 일단 minikube에서 실습을 하고 있다. 앱 하나 만들어서 해당 이미지 빌드 후 쿠버네티스 파드로 띄우는 실습을 해보고자 한다.

1. `eval $(minikube docker-env)` → Minikube 안에서 직접 이미지 빌드
2. `imagePullPolicy: Never` → 레지스트리 pull 안 하고 로컬 이미지 사용
3. Pod 실행 후 `minikube service`로 접속 테스트

### 1. 애플리케이션 준비

`app.py` 작성 (예: Flask 서버, 4000 포트 실행)

```python
from flask import Flask
app = Flask(__name__)

@app.route("/")
def hello():
    return "Hello from Kubernetes Pod with Dockerfile!"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=4000)
```

### 2. Dockerfile 작성

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY app.py .

RUN pip install flask

CMD ["python", "app.py"]
```

### 3. Minikube 환경에 이미지 빌드

```bash
# Minikube 내부 Docker 데몬 바라보도록 전환
eval $(minikube docker-env)

# 이미지 빌드 (Minikube 안에 저장됨)
docker build -t dockerimg-pod:local .
```

### 4. Pod 매니페스트 작성 (pod.yaml)

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dockerimg-pod
  labels:
    app: dockerimg-pod
spec:
  containers:
    - name: dockerimg-pod
      image: dockerimg-pod:local
      imagePullPolicy: Never
      ports:
        - containerPort: 4000
```

### 5. Pod 배포 & 상태 확인

```bash
kubectl apply -f pod.yaml
kubectl get pod dockerimg-pod -o wide
```

![Pod 배포 후 상태 확인](./images/k8s-3-practice/pod-status.png)

### 6. 접속 환경 구성

```bash
kubectl expose pod dockerimg-pod --type=NodePort --port=4000
minikube service dockerimg-pod
```

![minikube service로 접속 확인](./images/k8s-3-practice/minikube-service.png)

## 3. 인그레스(Ingress)

로컬 PC에 Kubernetes 구축 후 오브젝트 샘플을 테스트하다 보니 서비스와 인그레스 실습 시 개념이 부족해 정리해본다. (Ingress YAML 예시는 1편의 Nginx 배포 예시에 있다.)

### 1. 인그레스란

- 일반적으로 외부에서 내부로 향하는 것을 지칭
- Ingress 트래픽: 외부에서 서버로 유입되는 트래픽
- Ingress 네트워크: Ingress 트래픽을 처리하기 위한 네트워크
- 인그레스 오브젝트가 담당할 수 있는 기본 기능
  - 외부 요청 라우팅
    - /apple, /apple/red 등과 같은 특정 경로로 들어온 요청을 어떤 서비스로 전달할지 정의
  - 가상 호스트 기반의 요청 처리
    - 같은 IP에 대해 다른 도메인 이름으로 요청 도착 시, 어떻게 처리할 것인가 정의
  - SSL/TLS 보안 연결 처리
    - 여러 개의 서비스로 요청을 라우팅 시, 보안 연결을 위한 인증서를 쉽게 적용

### 2. 인그레스를 사용하는 이유

1. Service가 다수 존재할 시, Service별 URL로 접근하는 것은 매우 번거로움
2. 따라서, Ingress를 하나 세팅하여, 정의한 규칙에 따라 처리된 뒤, 원하는 위치로 접근

### 3. Ingress Controller

Ingress는 단지 요청을 처리하는 규칙을 정의하는 선언적인 오브젝트일 뿐, 외부 요청을 받는 실제 서버가 아니다. Ingress는 **인그레스 컨트롤러(Ingress Controller)**라고 하는 특수한 서버에 적용해야만 그 규칙 사용이 가능하다. (즉, 실제로 요청을 받아들이는 것은 인그레스 컨트롤러이다.)

---

> 이 글은 velog에 따로 올렸던 「Kubernetes 실습(PODS)」(2022-10-23), 「Kubernetes 실습(1)」(2025-09-28), 「Kubernetes Ingress」(2025-10-02)를 합쳐 다듬은 글입니다.
