---
title: "Apache Gravitino: 이기종 메타데이터를 묶는 통합 카탈로그"
pubDatetime: 2025-08-29T10:00:24+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "여러 데이터 소스의 메타데이터를 하나의 카탈로그로 묶어 엔진에 일관되게 제공하는 Apache Gravitino의 구조와 장단점을 짧게 메모했다."
tags: [gravitino, metadata, catalog, governance, til]
topic: "레이크하우스·테이블 포맷"
---

> 2025년 8월에 정리한 메모입니다.

내부적으로 메타데이터 및 데이터 거버넌스 관점에서 어떤 걸 활용하면 좋을지 고민하던 중에 좋은 오픈소스를 발견해서 기본적인 정리를 해본다.

> Apache Gravitino는 **이기종 데이터 소스들의 메타데이터를 통합 관리**하고, REST API와 엔진별 커넥터를 통해 다양한 엔진(Spark, Flink, Trino 등)에서 일관되게 접근할 수 있도록 하는 **메타데이터 서비스 플랫폼**이다.

## Gravitino Architecture

![Gravitino 계층 구조 다이어그램: Client Layer의 Spark, Flink, Trino, BI 툴이 Service Layer의 통합 카탈로그 서비스에 접근하고, Metalake 아래 테이블·파일·모델·메시지 큐 Catalog가 Catalog Layer의 실제 데이터 소스와 연결된다.](./images/apache-gravitino/gravitino-layers.svg)
_Apache Gravitino 공식 문서를 참고해 다시 그림_

- **Client Layer**: Spark, Flink, Trino 같은 엔진, BI 툴이 Gravitino에 연결
- **Service Layer**: 메타데이터 관리, 통합 카탈로그 서비스, 권한 제어, API 제공
- **Catalog Layer**: 실제 데이터 소스(RDBMS, Data Lake, 메시지 큐, 파일 등)

## 장점

1. **메타데이터 통합 관리**: 다양한 이기종 소스를 카탈로그 단위로 묶어 일관성 제공
2. **표준화된 접근**: REST API(Iceberg REST 카탈로그 포함)와 엔진 커넥터로 다양한 엔진에서 동일한 방식으로 접근 가능
3. **확장성**: 카탈로그 플러그인 아키텍처로 새로운 데이터 소스를 쉽게 추가 가능
4. **데이터 거버넌스 기반**: 권한 제어, 감사 로깅, 접근 정책 같은 기능을 통합 적용 가능
5. **데이터 패브릭/메쉬 지향**: 분산된 데이터를 하나의 가상 계층에서 관리 가능

## 단점

1. **젊은 프로젝트**: 2025년에 Apache 인큐베이터를 졸업했지만 아직 기능 성숙도가 낮고, 문서나 사례가 부족
2. **성능 오버헤드**: 모든 메타데이터 요청이 Gravitino를 경유 → 지연(latency) 가능성
3. **운영 복잡성**: 자체 서버 구성 및 고가용성/이중화 구성 필요
4. **에코시스템 미성숙**: 기존 Hive Metastore, Glue, Unity Catalog 대비 커뮤니티나 툴링 부족

---

> 이 글은 velog에 올렸던 「Apache Gravitino」(2025-08-29)를 다듬은 글입니다.
