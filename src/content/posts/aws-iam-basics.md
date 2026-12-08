---
title: "데이터 엔지니어가 알아야 할 AWS IAM"
pubDatetime: 2026-06-26T15:01:47+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "AWS IAM의 핵심 구성요소와 정책 구조, 관리형 정책 한도에 걸렸을 때의 해결법, 파이프라인에서 자주 보는 권한 에러 읽는 법을 정리했다."
tags: [aws, iam, abac, data-engineering]
topic: "오케스트레이션·운영"
---

AWS 관련해서 간단한 프로젝트를 진행하다가 권한 에러들을 만나다 보니 정리하고 가야 한다는 생각이 들어 적어본다.

> IAM(Identity and Access Management)은 **"누가, 무엇을, 어디에"** 접근할 수 있는지 제어하는 AWS 권한 관리 서비스다.

## 1. 핵심 구성요소

```
User / Group / Role  →  Policy 부착  →  AWS 리소스 접근
```

| 구성요소   | 한 줄 설명         | 실무 예시              |
| ---------- | ------------------ | ---------------------- |
| **User**   | 개별 계정          | 개발자 개인 계정       |
| **Group**  | User 묶음          | data-engineer-group    |
| **Role**   | 서비스가 맡는 신원 | Airflow가 S3 접근할 때 |
| **Policy** | 권한 규칙 JSON     | S3 읽기 허용           |

DE 실무에서 중요한 건 **Role**이다.
사람이 직접 접근하는 게 아니라 Airflow, Spark, Glue 같은 서비스가 AWS 리소스를 쓸 때 Role을 통해 권한을 부여받는다.

## 2. Policy 기본 구조

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow | Deny",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::my-bucket/*",
      "Condition": { "IpAddress": { "aws:SourceIp": "10.0.0.0/16" } }
    }
  ]
}
```

> **Deny는 항상 Allow보다 우선한다.**
> 명시적 Deny가 하나라도 있으면 다른 Allow 정책이 아무리 많아도 접근이 막힌다.

![IAM 요청 평가 흐름 다이어그램: 요청이 오면 먼저 명시적 Deny가 있는지 보고 있으면 거부한다. 없으면 일치하는 Allow가 있는지 보고 있으면 허용, 없으면 기본 거부(암묵적 Deny)한다.](./images/aws-iam-basics/iam-evaluation.svg)

## 3. 관리형 정책 한도 문제와 실무 해결법

### 왜 문제가 생기나

```
Role 하나에 붙일 수 있는 관리형 정책 → 기본 10개 (쿼터 상향 요청 가능)
관리형 정책 하나의 크기               → 최대 6,144자 (공백 제외)
```

파이프라인이 많아질수록 접근해야 할 리소스도 늘어나고, 금방 한도에 도달하게 된다.

### 해결법 1 — Action 와일드카드로 정책 길이 줄이기

```jsonc
// ❌ Action을 하나씩 나열하면 정책이 길어짐
["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"]

// ✅ 한 줄로
"s3:*"
```

> 보안 민감도가 낮은 개발계·분석용 버킷에서 주로 사용

### 해결법 2 — ARN 패턴으로 버킷 통합

```jsonc
// ❌ 버킷마다 Resource 추가
"arn:aws:s3:::datalake-dev"
"arn:aws:s3:::datalake-stg"
"arn:aws:s3:::datalake-prod"

// ✅ 패턴 하나로 통합
"arn:aws:s3:::datalake-*"
```

### 해결법 3 — ABAC (태그 기반 접근제어)

팀/환경이 많아져도 **Statement 1개**로 해결하는 핵심 패턴이다.

```json
{
  "Effect": "Allow",
  "Action": "s3:*",
  "Resource": "*",
  "Condition": {
    "StringEquals": {
      "aws:ResourceTag/team": "${aws:PrincipalTag/team}"
    }
  }
}
```

```
유저 태그: team=data  →  data 태그 버킷만 접근 가능
유저 태그: team=mlops →  mlops 태그 버킷만 접근 가능
```

> 팀이 10개 → 100개로 늘어도 정책 수정 불필요
> 다만 `aws:ResourceTag` 조건을 지원하는 범위는 서비스·액션마다 달라서, 적용 전에 대상 서비스 문서를 확인해야 한다.

### 해결법 요약

```
정책 한도 걸림
      ↓
Action/ARN 와일드카드로 정책 압축      → 빠른 해결
      ↓ 그래도 복잡하면
ABAC 태그 전략으로 구조 자체를 단순화  → 근본 해결
```

## 4. DE가 꼭 알아야 할 것만

| 몰라도 됨                      | 알아야 함                       |
| ------------------------------ | ------------------------------- |
| 정책 JSON 직접 설계            | 에러 메시지로 권한 문제 식별    |
| SCP / Permission Boundary 설계 | Role vs User 개념 구분          |
| ABAC 전략 수립                 | 파이프라인 실행 주체가 무엇인지 |

### 실무에서 자주 보는 에러 패턴

```bash
# Airflow → Glue 권한 없을 때
AccessDeniedException: assumed-role/airflow-role
is not authorized to perform: glue:StartJobRun

# Spark on EKS → S3 못 읽을 때
s3a://datalake-prod/iceberg/ → 403 Forbidden
→ IRSA에 S3 권한 누락된 것
```

에러 메시지에는 항상 **어떤 Role이, 어떤 Action을 수행하려 했는지**가 담겨 있다.
이걸 읽고 "airflow-role에 glue:StartJobRun 권한이 필요하다"고 요청할 수 있으면 충분하다.

---

> 이 글은 velog에 올렸던 「AWS IAM」(2026-06-26)을 다듬은 글입니다.
