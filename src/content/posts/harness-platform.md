---
title: "Harness 정리: 배포 자동화·이상 감지·거버넌스 플랫폼"
pubDatetime: 2026-04-22T12:43:42+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "소프트웨어 딜리버리 플랫폼 Harness를 도입 이유와 사례, Delegate·파이프라인·배포 전략·Continuous Verification·OPA 정책 중심으로 정리했다."
tags: [ai, harness, cicd]
topic: "오케스트레이션·운영"
---

> 2026년 4월 기준으로 정리한 글입니다. 모듈 구성과 도입 사례 수치는 Harness 공식 자료 기준이며 이후 바뀌었을 수 있습니다.

AI 쪽에도 관심을 가지다 보니, 관련한 내용이 나오고 각광받고 있어서 정리해 보려 한다.

Jenkins나 GitHub Actions로 배포 파이프라인을 운영하다 보면 한계가 온다.
배포 전략마다 스크립트를 직접 짜야 하고, 배포 후 문제가 생겨도 사람이 직접 발견해야 한다.
Harness는 이런 부분을 자동화해주는 **소프트웨어 딜리버리 플랫폼**이다.

> Harness를 한 줄로 정리하면 이렇다.
> **"배포 자동화 + 이상 감지 + 거버넌스를 하나의 플랫폼에서 코드 없이 설정한다."**

---

## 1. 왜 Harness를 도입하는가

### 기존 도구들의 공통적인 문제

팀이 커지고 서비스가 늘어나면 Jenkins나 GitHub Actions로 버티는 데 한계가 온다.

```
문제 1. 배포 전략이 전부 스크립트
  → Canary, Blue-Green 구현을 팀마다 다르게 만들어서 유지보수 지옥

문제 2. 배포 후 이상 감지를 사람이 함
  → 에러 터지고 나서 10~30분 뒤에 알게 됨

문제 3. 파이프라인 수백 개의 거버넌스
  → "프로덕션에 승인 없이 배포됐어요" 같은 상황이 반복됨

문제 4. 파이프라인 복잡도 증가
  → Skillsoft 사례: 파이프라인 YAML이 수천 줄, 마이크로서비스 100개 관리 불가
```

Harness는 이 문제들을 **플랫폼 레벨에서** 해결한다.
스크립트를 짜는 게 아니라 설정을 하는 방식으로 바뀐다.

### 핵심 효율성 포인트

| 기존 방식                      | Harness 방식                      |
| ------------------------------ | --------------------------------- |
| Canary 배포 스크립트 직접 작성 | GUI / YAML 설정으로 완성          |
| 배포 후 모니터링 담당자가 확인 | ML이 자동 감지 → 자동 롤백        |
| 파이프라인 100개 각자 관리     | Template 하나로 일괄 관리         |
| 팀마다 다른 거버넌스 기준      | OPA 정책으로 플랫폼 레벨 강제     |
| 배포 결과 수동 확인            | DORA 메트릭 자동 수집 및 대시보드 |

---

## 2. 실제 도입 사례

### Entur (노르웨이 대중교통 플랫폼)

개발팀이 12개에서 20개로 두 배 가까이 늘어나면서 배포 방식이 팀마다 달라지는 문제가 생겼다.
CircleCI 파이프라인이 수천 줄의 YAML이 됐고, 유지보수가 한계에 달했다.

- 도입 전: 주 2회 배포, 롤백에 2시간
- 도입 후: **하루 14회 배포, 롤백 5분**

### Skillsoft (이러닝 플랫폼, 100+ 마이크로서비스)

마이크로서비스가 100개를 넘어가면서 배포 자체가 주말 작업이 됐다.

- 도입 전: 100개 배포에 3시간 이상, 주말 배포
- 도입 후: **45분 이내 완료, 평일 업무시간에 배포 가능**

> "이제 누구나 24/7 배포할 수 있고, 내가 밤새 깨어있을 필요가 없어졌다."
> — Skillsoft 엔지니어링 팀

### Vuclip (동영상 스트리밍)

자체 개발한 배포 툴을 유지보수하는 데 엔지니어링 리소스가 너무 많이 들었다.

- 도입 전: 배포 작업에 24시간 소요
- 도입 후: **4시간으로 단축, 연간 2,080시간(약 2억 원) 절약**

---

## 3. 왜 요즘 각광받는가

### 마이크로서비스 시대의 복잡도 급증

2010년대 중반까지는 모놀리식 앱 하나를 배포하면 됐다.
지금은 서비스 하나가 수십~수백 개의 마이크로서비스로 쪼개져 있다.

```
2015년: 앱 1개 → 파이프라인 1개
2025년: 마이크로서비스 100개 → 파이프라인 100개 → 관리 불가
```

Harness의 Template 시스템이 이 문제를 직접 해결한다.
표준 배포 패턴을 한 번 만들면 100개 서비스가 그걸 가져다 쓴다.

### Platform Engineering 트렌드

요즘 큰 조직에서는 **Platform Team**이 생긴다.
개발팀이 인프라/배포를 직접 신경 쓰지 않고, Platform Team이 표준 파이프라인을 제공하는 구조다.

```
Platform Team
  └── Harness Template 정의 (표준 Canary 배포 + CV + OPA 정책)

서비스 팀 A, B, C...
  └── Template 가져다가 서비스명만 바꿔서 사용
```

Harness의 IDP(Internal Developer Portal)가 이 셀프서비스 경험을 제공한다.

### DORA 메트릭과 가시성 요구

요즘 엔지니어링 조직은 배포 성과를 숫자로 증명해야 한다.
DORA 4대 지표(배포 빈도, 리드타임, MTTR, 변경 실패율)가 산업 표준이 됐고,
Harness SEI(Software Engineering Insights)가 이걸 자동으로 수집해서 대시보드로 보여준다.

---

## 4. 전체 구조

Harness는 공통 **Platform** 위에 여러 **Module**이 얹히는 구조다.
필요한 모듈만 골라서 쓸 수 있다.

```
┌──────────────────────────────────────────┐
│             Harness Platform             │
│   (권한관리 / 시크릿 / Delegate / OPA)    │
├────────┬────────┬────────┬───────────────┤
│   CI   │   CD   │  CCM   │   FF / STO    │
│  빌드   │  배포   │클라우드 │ 피처플래그/보안 │
│  테스트  │  전략   │비용관리  │               │
└────────┴────────┴────────┴───────────────┘
```

실무에서 가장 많이 쓰는 건 **CI + CD** 조합이다.

---

## 5. Delegate: 핵심 동작 원리

![일반 CI/CD 서버와 Harness Delegate 접속 방향 비교 다이어그램: 일반 CI/CD 서버는 외부에서 방화벽을 뚫고 K8s 클러스터로 인바운드 접속해야 하지만, Harness는 내 네트워크 안의 Delegate Pod가 Harness SaaS로 outbound polling을 해서 task를 가져와 kubectl, helm, terraform을 실행한다.](./images/harness-platform/delegate-vs-inbound.svg)

Harness를 이해할 때 가장 중요한 개념이다.

### 일반적인 CI/CD 도구의 방식

```
CI/CD 서버 → (직접 접속) → 내 K8s 클러스터
```

서버가 내 인프라에 직접 들어오려면 방화벽을 열어야 한다.

### Harness Delegate 방식

```
Harness SaaS (클라우드)
      ↑
      │  Delegate가 "할 일 없어요?" 하고 polling
      │  (outbound only — 인바운드 방화벽 불필요)
      │
  Delegate (내 K8s 안에 Pod로 배포됨)
      │
      └── kubectl, helm, terraform 등 실행
```

Delegate는 **내 네트워크 안에 있는 에이전트**다.
Harness SaaS로 내 인프라가 들어오는 게 아니라, Delegate가 바깥으로 나가서 task를 가져온다.
그래서 인바운드 포트를 열 필요가 없다.

### Delegate에 태그 붙이기

`prod` 태그 Delegate는 프로덕션 클러스터만,
`dev` 태그 Delegate는 개발 클러스터만 접근하도록 격리하는 게 Best Practice다.

---

## 6. Pipeline 구조

Harness Pipeline은 **Stage → Step** 단위로 구성된다.

### 실전 예시: PR 머지 → 자동 배포

```
PR 머지 (GitHub trigger)
    │
    ▼
[Build Stage]
  ├── 단위 테스트 실행
  └── Docker 이미지 빌드 & ECR 푸시
    │
    ▼
[Approval Stage]
  └── Slack으로 "프로덕션 배포 승인해주세요" 알림
    │
    ▼  (승인 완료)
[Deploy Stage]
  ├── Canary 10% 배포
  ├── 15분 ML 모니터링 (이상 없으면)
  └── 전체 배포 완료
```

---

## 7. 배포 전략

스크립트 없이 배포 전략을 설정할 수 있다.

### Rolling — 점진적 교체

```
[v1][v1][v1][v1] → [v2][v2][v2][v2]  (하나씩 교체)
```

추가 인프라 비용 없음. 잠깐 구버전/신버전 혼재.
**적합한 경우:** 빠른 배포, 버전 혼재 허용 가능할 때

### Blue-Green — 환경 스위칭

```
Blue (v1, 운영중) ← 트래픽 100%
Green (v2, 대기중)

배포 완료 → 트래픽 Green으로 전환
문제 발생 → Blue로 1초 만에 롤백
```

다운타임 없음, 즉각 롤백. 인프라 비용 2배.
**적합한 경우:** 프로덕션에서 즉시 롤백이 중요할 때

### Canary — 트래픽 점진적 이동

```
10% → ML 이상 감지 → OK → 25% → OK → 50% → 100%
                              ↓
                         이상 감지 시 자동 롤백
```

실제 트래픽으로 새 버전 검증, 영향 범위 최소화.
**적합한 경우:** 대규모 서비스, 안전하게 검증하면서 배포

---

## 8. Continuous Verification (CV)

배포 후 **"이 배포 괜찮은 건가?"** 를 ML이 자동으로 판단한다.

```
기존 방식:  배포 → 에러 발생 → 30분 뒤 담당자 발견 → 롤백
CV 방식:    배포 → 15분 자동 분석 → 이상 감지 → 즉시 자동 롤백
```

ML은 단순 임계값이 아니라 **과거 배포 이력과 비교**해서 판단한다.
로그에서는 세 가지를 구분한다.

| 분류                     | 의미                                       |
| ------------------------ | ------------------------------------------ |
| **Known**                | 이전 버전에서도 있던 에러 → 무시           |
| **Unknown**              | 이번 배포로 새로 생긴 에러 → 위험          |
| **Unexpected Frequency** | 원래 있던 에러인데 갑자기 빈도 급증 → 위험 |

---

## 9. Policy as Code (거버넌스)

OPA를 내장해서 정책을 코드로 강제한다.

```rego
# 프로덕션 배포 전 반드시 Approval step이 있어야 한다
deny[msg] {
  stage.spec.environment.type == "Production"
  not has_approval_step
  msg := "프로덕션 배포에는 Approval step이 필요합니다"
}
```

Account → Org → Project 단계로 범위를 설정해서,
Account 레벨 정책은 하위 모든 프로젝트에 자동으로 적용된다.

---

## 10. 배포 파이프라인이 아닌 곳에서도 쓸 수 있다

Harness의 개념(Pipeline + Delegate + OPA + CV)은 CI/CD 외에도 적용된다.

### IaCM (Infrastructure as Code Management)

Terraform / OpenTofu 실행도 Harness Pipeline으로 관리한다.

```
PR 머지
  │
  ▼
[Harness Pipeline]
  ├── terraform plan 실행
  ├── OPA 정책 검사 (비용 초과 방지, 금지 리전 체크)
  ├── Approval (인프라 변경이므로 반드시 승인)
  └── terraform apply 실행
```

**핵심 기능:**

- **Drift Detection**: 실제 인프라와 코드가 달라지면 자동 감지
- **State 관리**: Terraform state 파일을 Harness가 관리 (S3 버킷 직접 관리 불필요)
- **Cost Preview**: `apply` 전에 예상 비용 변화를 미리 보여줌

### Chaos Engineering (장애 주입 테스트)

배포 파이프라인 안에서 **의도적으로 장애를 만들어서** 시스템이 버티는지 확인한다.

```
[배포 완료]
  │
  ▼
[Chaos Stage]
  ├── Pod 랜덤 종료 (Kubernetes Pod Kill)
  ├── 네트워크 지연 주입 (Network Latency)
  └── CPU 사용량 급증 시뮬레이션
  │
  ▼
[CV로 서비스 안정성 확인]
  └── 이상 없으면 → 배포 승인
      이상 있으면 → 롤백
```

Netflix의 Chaos Monkey와 같은 개념이다.
배포 직후 카오스 테스트를 통과해야만 실제 프로덕션 트래픽을 받는 구조를 만들 수 있다.

### Feature Flags (기능 플래그)

코드 배포 없이 기능을 켜고 끌 수 있다.

```
일반 배포:  코드 변경 → PR → CI/CD → 배포 (수십 분 ~ 수 시간)

Feature Flag:
  코드에 플래그만 심어두고 → 배포는 한 번만
  이후에는 Harness UI에서 켜고 끄기 (수 초)
```

**실전 활용 예시:**

```
상황: 새 결제 로직을 베타 유저 5%에게만 먼저 노출하고 싶다

→ Feature Flag를 만들어서
  - 전체 유저의 5%에게만 new_payment_flow = true
  - 에러율이 올라가면 즉시 꺼버림 (코드 롤백 없이)
  - 안정적이면 점진적으로 비율 올리기
```

CV와 연동하면 플래그를 켰을 때 메트릭이 이상해지면 자동으로 다시 꺼진다.

### Cloud Cost Management (CCM)

클라우드 비용을 파이프라인 레벨에서 제어한다.

```
이상한 상황:
  개발 팀이 실수로 prod급 EC2 인스턴스를 dev 환경에 올림
  → 한 달 뒤 청구서 보고 나서야 발견

Harness CCM + OPA:
  인프라 변경 시 → 비용 예측 → 임계값 초과 시 배포 차단
  비정상 지출 패턴 → 알림 + 자동 종료
```

---

## 11. 다른 도구와 비교

|                   | Harness    | GitHub Actions     | Jenkins       | ArgoCD   |
| ----------------- | ---------- | ------------------ | ------------- | -------- |
| 배포 전략         | GUI로 설정 | 스크립트 직접 작성 | 플러그인 필요 | GitOps만 |
| 이상 감지 (CV)    | ✅ ML 내장 | ❌                 | ❌            | ❌       |
| 거버넌스 (OPA)    | ✅ 내장    | 별도 구성          | 별도 구성     | ❌       |
| IaC 관리          | ✅ IaCM    | ❌                 | ❌            | ❌       |
| Chaos Engineering | ✅ 내장    | ❌                 | ❌            | ❌       |
| Feature Flags     | ✅ 내장    | ❌                 | ❌            | ❌       |
| 설정 난이도       | 낮음       | 중간               | 높음          | 중간     |
| 적합한 규모       | 중대규모   | 스타트업 ~ 중간    | 어디서나      | K8s 전용 |

---

## 12. 언제 Harness를 써야 하나

| 상황                                          | 선택                       |
| --------------------------------------------- | -------------------------- |
| Canary / Blue-Green을 코드 없이 쓰고 싶음     | ✅ Harness CD              |
| 배포 후 자동 이상 감지 + 롤백이 필요함        | ✅ Harness CV              |
| 수십~수백 개 서비스 배포를 표준화하고 싶음    | ✅ Harness Template        |
| Terraform 실행에 승인/정책/비용제어 넣고 싶음 | ✅ Harness IaCM            |
| 기능 배포 없이 A/B 테스트 하고 싶음           | ✅ Harness FF              |
| 배포 후 장애 내성 자동 검증이 필요함          | ✅ Harness Chaos           |
| 단순한 CI 파이프라인만 필요함                 | GitHub Actions로 충분      |
| K8s GitOps에만 집중하면 됨                    | ArgoCD / Flux              |
| 소규모 팀, 비용 최소화                        | GitHub Actions / GitLab CI |

---

## 참조

- [Harness Developer Hub](https://developer.harness.io/)
- [Entur 사례: 배포 빈도 7x 향상](https://www.harness.io/case-studies/entur-improves-deployment-frequency-rollback-time)
- [Skillsoft 사례: 배포 시간 50% 단축](https://www.harness.io/case-studies/skillsoft-harness-cd-reduce-frustrations-workloads-increasing-velocity)
- [Deployment Strategies](https://developer.harness.io/docs/continuous-delivery/manage-deployments/deployment-concepts/)
- [Continuous Verification](https://developer.harness.io/docs/continuous-delivery/verify/cv-getstarted/verify-deployments-with-the-verify-step/)
- [Infrastructure as Code Management](https://www.harness.io/products/infrastructure-as-code-management)

---

> 이 글은 velog에 올렸던 「Harness 엔지니어링」(2026-04-22)를 다듬은 글입니다.
