---
title: "3세대 데이터베이스, Lakebase"
pubDatetime: 2026-10-20T20:27:59+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Databricks가 Neon을 인수해 만든 managed Postgres인 Lakebase의 compute·storage 분리 구조와 Lakehouse 연결 방식을 정리했다."
tags: [lakebase, databricks, postgres, lakehouse]
topic: "레이크하우스·테이블 포맷"
---

> 2026년 10월 기준(Databricks AWS 문서)으로 정리했다. Lakebase CDF, Lakehouse//RT는 당시 Preview/Beta 기능이다.

Databricks 관련 내용을 찾아보다가 **Lakebase**라는 걸 알게 됐다.
Lakehouse는 익숙한데 Lakebase는 처음 들어봐서, 뭔지 이해해보고 간단하게 정리해본다.

> Lakebase는 Databricks가 Neon을 인수해서 만든 **managed Postgres(OLTP) DB**다.
> 핵심은 **compute와 storage를 분리하고, 데이터를 object storage에 두는 것**이다.
> 그래서 Lakehouse(분석)와 같은 storage 위에서 운영 DB 역할을 한다.

---

## 1. 왜 나왔나

보통 운영 DB와 분석 시스템은 따로 있고, 그 사이를 파이프라인으로 잇는다.

```text
[기존]
App ──▶ Postgres ──CDC──▶ Kafka ──▶ Lakehouse     (운영 데이터 → 분석)
App ◀── Postgres ◀──reverse ETL── Lakehouse       (분석 결과 → 앱)

[Lakebase]
App ──▶ Lakebase ◀──── 같은 storage ────▶ Lakehouse
```

이 양방향 파이프라인을 줄여보자는 게 Lakebase의 출발점이다.
Databricks는 DB 아키텍처를 3세대로 나누고 Lakebase를 3세대라고 부른다.

![DB 아키텍처 3세대 비교](./images/lakebase/db-generations.png)

| 세대  | 예시            | 한 줄 요약                                                  |
| ----- | --------------- | ----------------------------------------------------------- |
| Gen 1 | MySQL, Postgres | compute + storage가 한 머신                                 |
| Gen 2 | Aurora          | storage는 분리했지만 독자 포맷, 엔진 하나로만 접근          |
| Gen 3 | Lakebase        | storage 분리 + open format → 다른 엔진도 같은 데이터를 읽음 |

---

## 2. 구조: compute와 storage 분리

![Lakebase compute와 storage 분리 구조](./images/lakebase/architecture.png)

| 컴포넌트           | 하는 일                                       |
| ------------------ | --------------------------------------------- |
| **Compute**        | 그냥 Postgres. 데이터는 안 가지고 캐시만 가짐 |
| **Safekeeper**     | WAL을 여러 노드에 복제. 과반이 받으면 commit  |
| **Pageserver**     | WAL로 page를 재구성해서 compute에 전달        |
| **Object Storage** | 전체 이력을 영구 저장. 쿼리 경로에는 안 낌    |

compute가 데이터를 안 들고 있으니까 이런 게 가능해진다.

| 기능                            | 이유                                                     |
| ------------------------------- | -------------------------------------------------------- |
| **Autoscaling / Scale to zero** | compute만 늘리고 줄이면 됨. 안 쓰면 꺼둠                 |
| **Branching**                   | git branch처럼 DB 복제. copy-on-write라 데이터 복사 없음 |
| **시점 복구 (PITR)**            | 과거 시점에서 branch를 새로 따는 방식                    |

> **tradeoff**: 캐시에 있으면 일반 Postgres와 같지만, 캐시 miss가 나면 pageserver까지 네트워크를 한 번 타야 한다.

---

## 3. Lakehouse랑 어떻게 연결되나

![Lakehouse와 Lakebase 연결 방향](./images/lakebase/lakehouse-integration.png)

테이블마다 쓰는 쪽(writer)은 하나다. 어느 쪽이 쓰냐에 따라 기능이 나뉜다.

| 방향                 | 기능              | 한 줄 요약                                           |
| -------------------- | ----------------- | ---------------------------------------------------- |
| Lakehouse → Lakebase | **Synced Tables** | Gold 테이블을 Postgres로 동기화 → 앱에서 빠르게 조회 |
| Lakebase → Lakehouse | **Lakebase CDF**  | Postgres 변경분을 Delta 테이블로 저장                |
| Lakebase 바로 분석   | **Lakehouse//RT** | 운영 데이터를 복사 없이 분석 쿼리                    |

Lakebase → Lakehouse 방향이 재밌는 부분이다. 이걸 **LTAP**라고 부르는데,
pageserver가 데이터를 object storage에 내려놓을 때 **Parquet(columnar)으로도 같이 변환**해둔다.
그래서 CDC 파이프라인 없이 분석 엔진이 그 Parquet을 바로 읽는다.

![LTAP: pageserver가 Parquet으로 함께 내려놓는 흐름](./images/lakebase/ltap.png)

> **tradeoff**: Synced Tables는 GA지만, Lakebase CDF(Public Preview)와 Lakehouse//RT(Beta)는 아직 정식 기능이 아니다. (2026.10 AWS 기준)

---

## 4. 언제 쓰면 좋을까

| 상황                                                | 선택                             |
| --------------------------------------------------- | -------------------------------- |
| Databricks Apps 백엔드 (세션, 유저 상태, 채팅 이력) | ✅ Lakebase                      |
| Lakehouse 결과(피처, 예측값)를 앱에서 빠르게 조회   | ✅ Synced Tables                 |
| AI agent 메모리, 온라인 피처 스토어                 | ✅ Lakebase                      |
| 운영 DB → Lakehouse CDC를 따로 운영 중              | ✅ LTAP 계열 (Preview/Beta 확인) |
| 개발용으로 운영 DB 복제본이 필요                    | ✅ Branching                     |
| 대용량 분석만 필요                                  | ❌ 그냥 Lakehouse                |
| Databricks를 안 쓰는 앱                             | ❌ 일반 Postgres / Neon          |

---

## 마무리

정리하면서도 절반은 이해하고 절반은 이해하지 못해서, 좀 더 보강할 예정이다.

---

## 참조

- [A New Era of Databases: Lakebase — Databricks Blog](https://www.databricks.com/blog/what-is-a-lakebase)
- [Lakebase Postgres — Databricks Docs](https://docs.databricks.com/aws/en/oltp/projects/)
- [The lakebase architecture — Neon Docs](https://neon.com/docs/introduction/architecture-overview)
- [LTAP architecture — Databricks Docs](https://docs.databricks.com/aws/en/oltp/projects/ltap-overview)

---

> 이 글은 velog에 올렸던 「3세대 데이터베이스 : Lakebase」(2026-10-20)를 다듬은 글입니다.
