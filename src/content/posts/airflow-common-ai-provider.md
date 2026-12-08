---
title: "Airflow Common AI Provider: DAG 안에서 LLM·에이전트 쓰기"
pubDatetime: 2026-05-03T16:28:32+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Airflow DAG 안에서 LLM 호출과 AI 에이전트를 네이티브 오퍼레이터로 쓰게 해 주는 공식 provider 패키지 common-ai의 주요 기능을 정리했다."
tags: [airflow, ai, llm, pydantic-ai]
topic: "오케스트레이션·운영"
---

> `apache-airflow-providers-common-ai` 0.1.0(2026년 4월 릴리즈) 기준으로 정리한 글입니다. 0.x 버전이라 이후 API가 바뀌었을 수 있습니다.

PydanticAI 관련해서 찾아보다가 우연히 Airflow AI 관련 정보를 보게 되어서 정리해보려고 한다.

Airflow DAG 안에서 LLM 호출과 AI 에이전트를 **별도 프레임워크 없이** 네이티브 오퍼레이터로 쓸 수 있게 해주는 공식 provider 패키지다.

## 배경

기존에는 Airflow에서 LLM을 쓰려면 PythonOperator 안에서 직접 API를 호출하거나, LangChain 등을 직접 붙여야 했다. 팀마다 구현 방식이 달랐고 표준이 없었다.

`common-ai` provider는 이걸 Airflow 생태계 안으로 가져온 것이다. 내부 런타임은 **Pydantic AI** 기반이라 타입 안전성과 구조화 출력이 기본 제공된다.

## 주요 스펙

| 항목        | 내용                                                     |
| ----------- | -------------------------------------------------------- |
| 패키지      | `apache-airflow-providers-common-ai`                     |
| 버전        | 0.1.0 (0.x → breaking change 가능)                       |
| 최소 요구   | **Apache Airflow 3.0+**                                  |
| 내부 런타임 | Pydantic AI                                              |
| 지원 모델   | OpenAI, Anthropic, Google, Azure, Bedrock, Ollama 등 20+ |
| Operator 수 | 6개                                                      |
| Toolset 수  | 5개                                                      |

## 핵심 기능

### 1. LLMOperator — 단순 LLM 호출

```python
from airflow.providers.common.ai.operators.llm import LLMOperator

summarize = LLMOperator(
    task_id="summarize_report",
    prompt="다음 내용을 3줄로 요약해줘: {{ ti.xcom_pull('extract') }}",
    llm_conn_id="my_gemini_conn",
)
```

### 2. AgentOperator — 툴 호출 포함 에이전트

```python
from airflow.providers.common.ai.operators.agent import AgentOperator
from airflow.providers.common.ai.toolsets.sql import SQLToolset

analyze = AgentOperator(
    task_id="analyze_trends",
    prompt="Q4 매출 데이터에서 이상 패턴을 찾아줘",
    llm_conn_id="my_openai_conn",
    toolsets=[SQLToolset(db_conn_id="trino_default")],
)
```

### 3. Durable 실행 — 비용 절감 retry

LLM 에이전트가 10단계 중 8단계에서 실패해도, retry 시 앞 단계를 **재호출하지 않는다**.
각 단계 응답이 ObjectStorage에 캐싱되어 실패 지점부터 재개한다.

![durable 실행 비교 다이어그램: durable=False이면 8단계에서 실패했을 때 retry가 1단계부터 다시 LLM을 호출한다. durable=True이면 1~7단계 응답이 ObjectStorage에 캐시되어 retry 때 캐시를 읽고 8단계부터 LLM 호출을 재개한다.](./images/airflow-common-ai-provider/durable-retry.svg)

```python
AgentOperator(
    task_id="analyze_trends",
    prompt="전 지역 분기별 트렌드 분석",
    llm_conn_id="my_openai_conn",
    toolsets=[SQLToolset(db_conn_id="trino_default")],
    durable=True,  # retry 시 LLM 재호출 없음
)
```

### 4. Human-in-the-Loop

에이전트 실행 중 사람의 승인이 필요한 경우 Airflow UI에서 바로 검토/승인할 수 있다.

```python
from datetime import timedelta

AgentOperator(
    task_id="sensitive_analysis",
    prompt="고객 데이터 기반 이탈 예측 수행",
    llm_conn_id="my_anthropic_conn",
    enable_hitl_review=True,
    max_hitl_iterations=5,
    hitl_timeout=timedelta(minutes=30),
)
```

### 5. 자동 로깅 & 감사

- 토큰 사용량 → Airflow 메타데이터 DB 기록
- 툴 호출 내역 → INFO 레벨 로그 (인자값은 DEBUG)
- 전체 대화 히스토리 저장 → 사후 감사 가능

정리한 내용을 바탕으로 샘플 테스트는 따로 진행해 볼 예정이다.

## 참고 자료

- [공식 발표 블로그](https://airflow.apache.org/blog/common-ai-provider/)
- [Pydantic AI 공식 문서](https://ai.pydantic.dev/)
- [Astronomer AI SDK (community)](https://github.com/astronomer/airflow-ai-sdk)

---

> 이 글은 velog에 올렸던 「Airflow Ai Common Provider」(2026-05-03)를 다듬은 글입니다.
