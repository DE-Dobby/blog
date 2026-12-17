---
title: "Polaris 권한과 StarRocks 권한, 어디서 무엇을 막나"
pubDatetime: 2026-12-15T09:10:00+09:00
description: "Iceberg 테이블을 Polaris catalog로 관리하고 StarRocks로 조회할 때, 두 곳의 권한을 어떻게 나눠 쓰는지 정리했다."
tags: [polaris, starrocks, iceberg, rbac]
topic: "레이크하우스·테이블 포맷"
series: "데이터 플랫폼 통합 인증"
seriesOrder: 3
---

StarRocks로 Iceberg 테이블을 조회하면 권한 검사가 두 군데서 일어난다.
StarRocks가 한 번, Iceberg catalog인 Apache Polaris가 한 번.
둘 다 RBAC라 같은 권한을 두 번 관리하게 될 것 같았는데, 실제로는 역할을 나눴다.

**사람별 권한은 StarRocks, StarRocks 전체가 넘지 못하는 선은 Polaris.**

---

## 1. Polaris 권한 구조

Polaris는 권한을 3단으로 연결한다.

| 단계           | 의미                                            |
| -------------- | ----------------------------------------------- |
| principal      | 접속하는 주체. 서비스 계정에 가깝다             |
| principal role | principal에 붙는 역할                           |
| catalog role   | catalog 안의 권한 묶음. principal role에 붙는다 |

권한(privilege)은 catalog role에 catalog, namespace, table 단위로 준다.

![Polaris 권한 연결: principal starrocks_ro에 principal role starrocks_ro_role이 붙고, 거기에 catalog role starrocks_reader가 붙는다. starrocks_reader는 namespace별 읽기 권한을 가진다.](./images/polaris-starrocks/polaris-rbac.svg)

---

## 2. Polaris principal은 서비스 단위로

Polaris에는 사람별 principal을 만들지 않았다. 모두 서비스 단위다.

| principal    | 쓰는 곳                        | 권한                                   |
| ------------ | ------------------------------ | -------------------------------------- |
| starrocks_ro | StarRocks 조회                 | 조회 대상 namespace 읽기만             |
| 수집용       | 원천 데이터 적재(PyIceberg)    | bronze 읽기, 쓰기                      |
| 유지보수용   | 스냅샷 정리, compaction(Spark) | bronze 읽기, 쓰기. 생성, 삭제 없음     |
| 실버 적재용  | bronze → silver 적재(Spark)    | bronze 읽기, silver 쓰기와 테이블 생성 |

원칙은 **필요한 namespace에, 필요한 동작만**이다.
쓰는 쪽은 자기가 쓰는 계층에만 쓰기 권한이 있고, 테이블 생성 권한도 꼭 필요한 곳에만 줬다.

StarRocks용 `starrocks_reader`가 가진 권한은 이렇다.

| 범위                | 권한                                                                                                           |
| ------------------- | -------------------------------------------------------------------------------------------------------------- |
| catalog             | NAMESPACE_LIST                                                                                                 |
| 조회 대상 namespace | NAMESPACE_READ_PROPERTIES, TABLE_LIST, TABLE_READ_DATA, TABLE_READ_PROPERTIES, VIEW_LIST, VIEW_READ_PROPERTIES |

쓰기와 생성 권한은 없다.

---

## 3. 사람별 권한은 StarRocks에서

StarRocks는 Polaris에 `starrocks_ro` 하나로 붙는다.
그래서 Polaris는 지금 조회하는 사람이 누구인지 모른다. 사람을 구분하는 건 StarRocks 몫이다.

```sql
GRANT USAGE ON CATALOG lake TO ROLE r_silver_read;
GRANT SELECT ON ALL TABLES IN DATABASE silver TO ROLE r_silver_read;
```

- 권한은 사람에게 주지 않고 역할에 준다. 역할은 2편처럼 Keycloak 그룹에 붙는다.
- 외부 catalog도 namespace가 database로 보이니, namespace 단위로 GRANT한다.

![두 겹의 권한: 사용자 요청은 먼저 StarRocks 역할 검사를 받고, 통과하면 StarRocks가 starrocks_ro로 Polaris에 요청한다. Polaris는 starrocks_reader 권한 안에서만 허용하고, 파일은 읽기 전용 키로 object storage에서 읽는다.](./images/polaris-starrocks/two-layers.svg)

---

## 4. Polaris는 바깥 상한

Polaris 권한과 storage 키는 StarRocks 전체가 넘을 수 없는 선이다.

- Polaris: `starrocks_reader`는 조회 대상 namespace 읽기만
- object storage: StarRocks에 준 키는 같은 경로에 읽기, 목록만 있는 읽기 전용 키

실제로 StarRocks 관리자 그룹 사용자가 lake catalog에 테이블을 만들려고 했을 때, StarRocks 권한 검사는 통과했지만 Polaris가 거부했다(`CREATE_NAMESPACE`, `CREATE_TABLE_DIRECT`).
StarRocks 쪽 권한을 잘못 줘도 레이크에 쓰거나 지울 수는 없다는 뜻이다.

> credential vending은 껐다. storage인 SeaweedFS에 STS가 없어서, Polaris가 임시 키를 내려줄 수 없다.
> 대신 서비스마다 범위를 좁힌 정적 키를 따로 준다.

---

## 5. 빈틈: Iceberg 메타데이터 테이블

StarRocks 4.1.8 기준으로 Iceberg 메타데이터 테이블(`$snapshots` 등)은 테이블 권한 검사를 받지 않는다.
테이블 SELECT 권한이 없어도 스냅샷 요약 같은 정보는 보일 수 있다.

Polaris는 `starrocks_ro` 하나로만 보기 때문에 여기서 사람을 막을 수 없다.
그래서 민감한 데이터는 **catalog를 따로 나누고, 별도 읽기 전용 principal로 붙이는 방향**을 잡았다. catalog 단위로 나누면 StarRocks의 catalog USAGE 권한으로 아예 접근을 막을 수 있다.

다만 아직 적용하지는 않았다.
catalog를 어떤 기준으로 나눌지, Polaris와 StarRocks 중 어디서 어디까지 막을지를 2차로 한 번 더 자세히 검토해서 방향을 정한 뒤 적용할 예정이다.

---

## 6. 정리

| 질문                | 답                                                 |
| ------------------- | -------------------------------------------------- |
| 사람별 권한은       | StarRocks 역할(Keycloak 그룹에 연결)               |
| Polaris principal은 | 서비스 단위. StarRocks는 읽기 전용 하나            |
| Polaris가 하는 일   | StarRocks 전체의 상한. 쓰기, 생성 차단             |
| storage 키는        | vending 없이 서비스별 범위를 좁힌 정적 키          |
| 남은 빈틈           | 메타데이터 테이블. 민감 데이터는 catalog 분리 방향 |
| 다음                | 권한 구조 2차 상세 검토 후 적용                    |

---

## 참조

- [Apache Polaris - Access Control](https://polaris.apache.org/in-dev/unreleased/managing-security/access-control/)
- [StarRocks - Iceberg catalog](https://docs.starrocks.io/docs/data_source/catalog/iceberg/iceberg_catalog/)
- [StarRocks - Privilege items](https://docs.starrocks.io/docs/administration/user_privs/privilege_overview/)
