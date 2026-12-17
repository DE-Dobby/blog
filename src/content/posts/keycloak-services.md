---
title: "Keycloak을 서비스에 붙여 보기: Airflow, StarRocks"
pubDatetime: 2026-12-15T09:05:00+09:00
description: "Keycloak을 Airflow와 StarRocks에 붙이면서 서비스마다 그룹을 권한으로 바꾸는 방식이 어떻게 달랐고, 운영에서 무엇이 걸렸는지 정리했다."
tags: [keycloak, airflow, starrocks, sso]
topic: "오케스트레이션·운영"
series: "데이터 플랫폼 통합 인증"
seriesOrder: 2
---

1편에서 "누가 어느 그룹인지는 Keycloak, 그 그룹이 무엇을 할 수 있는지는 각 서비스"로 나눴다.
이번 편은 실제로 Airflow와 StarRocks에 붙인 기록이다.
같은 그룹을 받아도 서비스마다 그룹을 권한으로 바꾸는 방식이 달랐다.

> 그룹 이름은 예시다. realm은 `dobby-platform`, 그룹은 `dobby-admin`, `dobby-engineer`, `dobby-analyst` 세 개로 쓴다.

---

## 1. Microsoft 로그인은 Keycloak에서 한 번만

Microsoft 계정은 Keycloak의 외부 로그인(identity brokering)으로 붙였다.
서비스는 Keycloak만 알고, Microsoft는 모른다.

- Keycloak에 내장된 Microsoft 제공자 대신 **일반 OpenID Connect 제공자**로 붙였다. 내장 제공자는 ID 토큰의 발급자와 서명을 검증하지 않아서다.
- Microsoft에서는 로그인만 받는다. **그룹은 Entra ID에서 가져오지 않고 Keycloak에서 직접 관리한다.** 회사 조직도 그룹과 플랫폼 그룹은 기준이 달라서다.

---

## 2. Airflow: 로그인할 때 그룹을 역할로 바꾼다

Airflow 웹 로그인(FAB)을 Keycloak OAuth로 바꿨다. 인가 코드 방식에 PKCE(S256)를 붙였다.

Keycloak의 airflow client에 그룹 매퍼를 달아 그룹 목록을 userinfo로 넘기고, Airflow 설정(`webserver_config.py`)에서 역할로 바꾼다.

| Keycloak 그룹  | Airflow 역할 | 할 수 있는 것               |
| -------------- | ------------ | --------------------------- |
| dobby-admin    | Admin        | 전부                        |
| dobby-engineer | Op           | DAG 실행, 재실행, 연결 관리 |
| dobby-analyst  | Viewer       | DAG 실행 이력, 로그 조회    |
| 그 밖          | 로그인 거부  |                             |

![Airflow 로그인: 사용자가 Airflow에 접속하면 Keycloak을 거쳐 Microsoft로 로그인한다. Keycloak이 그룹 목록을 넘기면 Airflow가 그룹을 Admin, Op, Viewer 역할로 바꾼다.](./images/keycloak-services/airflow.svg)

- `AUTH_ROLES_SYNC_AT_LOGIN`을 켜서 로그인할 때마다 역할을 다시 맞춘다. 그룹에서 빼면 다음 로그인부터 권한이 바뀐다.
- 플랫폼 그룹에 없는 사람은 Microsoft 로그인에 성공해도 들어오지 못하게 했다. 기본 동작은 기본 역할로 들여보내는 거라, 이 부분은 SecurityManager를 조금 고쳤다.
- Keycloak이 멈췄을 때를 대비해 `AUTH_TYPE`만 바꾸면 기존 비밀번호 로그인으로 돌아갈 수 있게 남겨뒀다.

운영 Airflow에 적용할 때는 HTTPS 전환도 같이 했다. 중단은 44초였고 실패한 태스크는 없었다.

---

## 3. StarRocks: 그룹에 역할을 GRANT한다

StarRocks는 웹 로그인이 아니라 SQL 접속이라 방식이 다르다.
Keycloak이 발급한 JWT로 로그인하고, 그룹은 StarRocks의 group provider가 따로 읽는다.

**로그인**

- 인증 순서는 `native, JWT`다. 사람은 Keycloak JWT로, 프로그램은 StarRocks 자체(native) 계정으로 들어온다.
- JWT security integration에 `permitted_groups`로 플랫폼 그룹 세 개만 허용했다.

**그룹 가져오기**

- group provider는 파일 방식이다. 2분마다 도는 타이머가 Keycloak Admin API로 그룹 구성원을 읽어 파일을 만들고, StarRocks에 갱신을 건다.
- FE 재시작 없이 그룹 변경이 반영된다.

**역할은 2단**

그룹에는 직무 역할을 붙이고, 직무 역할이 데이터 접근 역할을 묶는다.

```sql
GRANT r_analyst  TO EXTERNAL GROUP 'dobby-analyst';
GRANT r_engineer TO EXTERNAL GROUP 'dobby-engineer';
GRANT r_admin    TO EXTERNAL GROUP 'dobby-admin';
```

| 직무 역할  | 묶은 권한                                           |
| ---------- | --------------------------------------------------- |
| r_analyst  | silver 계층 읽기 + 분석용 쓰기 DB                   |
| r_engineer | bronze, silver 등 전체 계층 읽기 + 분석용 쓰기 DB   |
| r_admin    | 관리 역할(db, user, cluster, security) + r_engineer |

![StarRocks 권한: Keycloak 그룹 dobby-analyst가 직무 역할 r_analyst에 연결되고, r_analyst가 silver 읽기와 분석용 쓰기 DB 역할을 묶는다.](./images/keycloak-services/starrocks.svg)

조회할 테이블이 늘면 데이터 접근 역할에만 GRANT하면 되고, 사람이 바뀌면 Keycloak 그룹만 바꾸면 된다.

**프로그램은 서비스 계정**

대시보드, 조회 API, 점검 DAG 같은 프로그램은 사람 계정을 쓰지 않는다.
`svc_` 접두어를 붙인 native 계정을 만들고, 접속 호스트를 고정하고, 필요한 테이블에만 GRANT했다.

---

## 4. 걸린 것: 회사 계정 사용자의 MV 갱신 실패

회사 계정으로 로그인한 사용자가 만든 materialized view(MV)를 갱신하면 이렇게 실패했다.

```text
Access denied; you need (at least one of) the SELECT privilege(s) on TABLE ...
Current role(s): NONE
```

**원인**

- StarRocks는 기본값(`mv_use_creator_based_authorization=true`)으로 MV 갱신을 **만든 사람 권한**으로 돌린다.
- 그런데 외부 사용자의 역할은 **로그인할 때** 그룹에서 붙는다.
- 백그라운드 갱신 작업에는 로그인 세션이 없어서, 만든 사람에게 붙은 역할이 하나도 없다.

**시도한 것**

설정을 `false`로 바꾸면 갱신이 root 권한으로 돌아 성공한다.
하지만 바로 되돌렸다. 그룹에서 빠진 사람이 만든 MV도 계속 root 권한으로 갱신되기 때문이다.

**지금 처리**

- 사용자에게는 MV 대신 일반 테이블(CTAS, INSERT)을 쓰도록 안내한다.
- MV가 꼭 필요하면 관리용 native 계정이 대신 만든다.

> **tradeoff**: 외부 그룹 기반 권한은 "로그인한 세션"에만 붙는다. 사람 대신 백그라운드에서 도는 기능(MV 갱신 등)은 사람 계정이 아니라 서비스 계정 기준으로 설계해야 한다.

---

## 5. 정리

|               | Airflow                     | StarRocks                         |
| ------------- | --------------------------- | --------------------------------- |
| 로그인        | OAuth(인가 코드 + PKCE)     | JWT                               |
| 그룹 전달     | 로그인 때 userinfo로        | 파일 group provider, 2분마다 갱신 |
| 그룹 → 권한   | 설정 파일 매핑(그룹 → 역할) | `GRANT 역할 TO EXTERNAL GROUP`    |
| 프로그램 접속 |                             | svc_ native 계정                  |
| 걸린 것       |                             | 외부 사용자 MV 갱신               |

StarRocks가 읽는 Iceberg 테이블은 Apache Polaris에도 권한이 따로 있다.
다음 편에서는 Polaris 권한과 StarRocks 권한을 어떻게 나눠 쓰는지 정리한다.

---

## 참조

- [Keycloak - Identity Brokering](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker)
- [Airflow - FAB auth manager, Security](https://airflow.apache.org/docs/apache-airflow-providers-fab/stable/auth-manager/webserver-authentication.html)
- [StarRocks - JWT authentication](https://docs.starrocks.io/docs/administration/user_privs/authentication/jwt_authentication/)
- [StarRocks - Group provider](https://docs.starrocks.io/docs/administration/user_privs/group_provider/)
- [StarRocks - Materialized view privileges](https://docs.starrocks.io/docs/using_starrocks/async_mv/Materialized_view/)
