---
title: "데이터 플랫폼에 Keycloak을 도입한 이유"
pubDatetime: 2026-12-15T09:00:00+09:00
description: "여러 오픈소스로 구성한 데이터 플랫폼에서 계정과 권한을 한곳에서 관리하려고 Keycloak을 도입한 이유와, 무엇을 어디서 관리할지 나눈 기준을 정리했다."
tags: [keycloak, sso, iam]
topic: "오케스트레이션·운영"
series: "데이터 플랫폼 통합 인증"
seriesOrder: 1
---

회사 안에서 데이터를 관리하다 보니 계정과 권한을 한곳에서 관리할 필요가 생겼다.
데이터 플랫폼에는 Airflow, StarRocks, Grafana 같은 오픈소스가 여러 개 붙어 있는데, 서비스마다 계정을 따로 만들고 권한을 따로 줘야 했다.
회사는 이미 Microsoft 계정을 쓰고 있으니, 그 계정으로 로그인하고 그룹은 한곳에서 관리하는 방법을 찾다가 Keycloak을 도입했다.
그래서 왜 Keycloak을 골랐는지, 처음에 무엇을 어떻게 나눴는지 정리해본다.

> Keycloak은 오픈소스 IAM(Identity and Access Management) 솔루션이다.
> OpenID Connect, OAuth 2.0, SAML로 여러 서비스의 로그인을 한곳에 모으고(SSO), 사용자와 그룹을 관리한다.
> Red Hat이 시작했고 지금은 CNCF 프로젝트다.

---

## 1. 서비스마다 계정을 만들면 생기는 일

분석가 한 명이 "어제 데이터가 평소보다 적게 들어왔는데 왜 그런지" 직접 확인하려면 이 정도 권한이 필요하다.

| 서비스    | 필요한 권한                                   |
| --------- | --------------------------------------------- |
| Grafana   | 적재 현황 대시보드 조회                       |
| Airflow   | DAG 실행 이력과 로그 조회. 재실행은 필요 없음 |
| StarRocks | 건수를 비교할 테이블에 SELECT                 |

한 사람에게 권한을 주는데 세 군데를 돌아야 한다.
담당자가 바뀌면 더 번거롭다. 어떤 권한을 이 업무 때문에 줬는지 서비스마다 다시 찾아야 한다.

그래서 사람에게 권한을 하나씩 주지 않고, **업무별 그룹에 권한을 정해두고 사람은 그룹에만 넣고 빼기로** 했다.

---

## 2. 왜 Keycloak을 중간에 두나

각 서비스를 Microsoft Entra ID(구 Azure AD)에 바로 붙일 수도 있다.
그런데 Keycloak을 중간에 두기로 했다.

| 이유                                   | 내용                                                                              |
| -------------------------------------- | --------------------------------------------------------------------------------- |
| 그룹을 플랫폼 기준으로 관리            | 회사 조직도 그룹이 아니라 "분석가", "엔지니어" 같은 데이터 플랫폼용 그룹이 필요함 |
| 서비스가 늘어도 같은 방식              | 새 서비스는 Keycloak 하나에만 붙이면 됨                                           |
| 로그인 방식이 바뀌어도 서비스는 그대로 | Microsoft 말고 다른 계정을 붙여도 서비스 설정은 안 바뀜                           |

![Microsoft 계정으로 로그인하는 흐름: Airflow가 Keycloak에 로그인을 요청하고, Keycloak이 Microsoft Entra ID에 인증을 요청한다. 인증 결과를 받은 Keycloak이 Airflow에 로그인 결과를 돌려준다.](./images/keycloak-intro/login-flow.svg)

> **tradeoff**: 관리할 서버가 하나 늘어난다. Keycloak이 멈추면 붙어 있는 서비스 로그인이 모두 막히니, 운영에서는 DB와 이중화를 따로 챙겨야 한다.

---

## 3. 무엇을 어디서 관리하나

처음에 가장 고민한 건 "어디까지 Keycloak에서 관리할까"였다.
결론은 **누가 어느 그룹인지는 Keycloak, 그 그룹이 무엇을 할 수 있는지는 각 서비스**다.

| 관리 대상                         | 관리 위치          |
| --------------------------------- | ------------------ |
| 계정과 로그인                     | Microsoft Entra ID |
| 그룹                              | Keycloak           |
| 대시보드 권한                     | Grafana            |
| DAG 조회, 실행 권한               | Airflow            |
| 테이블 조회 권한                  | StarRocks          |
| Iceberg catalog, 테이블 접근 권한 | Apache Polaris     |

![그룹과 서비스별 권한: Keycloak에서 사용자 dobby를 dobby-analyst 그룹에 넣으면, 그룹 매핑으로 Grafana 대시보드 조회, Airflow DAG 실행 이력 조회, StarRocks 분석 테이블 SELECT 권한을 받는다.](./images/keycloak-intro/groups-to-services.svg)

그룹은 업무 기준으로 나눴다. 이름은 예시다.

| 그룹           | 용도            |
| -------------- | --------------- |
| dobby-admin    | 관리자          |
| dobby-engineer | 데이터 엔지니어 |
| dobby-analyst  | 데이터 분석가   |

즉, 분석가가 새로 오면 Keycloak에서 그룹에 넣기만 하면 되고, 조회할 테이블이 늘면 StarRocks에서 그 그룹의 role에 권한만 더하면 된다.

---

## 4. 정리

| 질문                      | 답                                                                        |
| ------------------------- | ------------------------------------------------------------------------- |
| 왜 도입했나               | 서비스마다 계정, 권한을 따로 관리하는 게 번거로워서                       |
| 왜 Keycloak을 중간에 뒀나 | 플랫폼용 그룹을 한곳에서 관리하고, 서비스가 늘어도 같은 방식으로 붙이려고 |
| 무엇을 어디서             | 그룹은 Keycloak, 그룹의 권한은 각 서비스                                  |

다음 편에서는 이 그룹을 Airflow와 StarRocks에 실제로 붙여본다.

---

## 참조

- [Keycloak](https://www.keycloak.org/)
- [Keycloak - Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/)
- [Microsoft Entra ID - OpenID Connect](https://learn.microsoft.com/ko-kr/entra/identity-platform/v2-protocols-oidc)
