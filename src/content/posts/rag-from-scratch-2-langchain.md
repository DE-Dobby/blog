---
title: "RAG 직접 만들어보면서 이해하기 (2): LangChain LCEL로 옮겨보기"
pubDatetime: 2026-07-01T14:32:39+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "1편에서 직접 연결한 RAG 파이프라인을 LangChain LCEL과 Chroma로 옮겨 보며 프레임워크가 대신해 주는 부분과 여전히 신경 써야 하는 부분을 비교했다."
tags: [ai, rag, langchain, chroma]
topic: "AI"
series: "RAG 직접 만들어보기"
seriesOrder: 3
---

이전 편(1편)에서 프레임워크 없이 RAG 파이프라인을 직접 연결해봤다. 이번엔 그 파이프라인을 LangChain(LCEL)으로 옮겨보면서, 프레임워크가 대신 해주는 부분과 여전히 직접 신경 써야 하는 부분이 뭔지 비교해본다.

> LCEL(LangChain Expression Language)은 `|` 연산자로 컴포넌트를 파이프처럼 연결하는 LangChain의 체이닝 문법이다.
> retriever, prompt, llm 같은 각 단계를 Runnable로 추상화해서, 직접 짠 함수 호출 순서를 선언적인 파이프라인으로 표현할 수 있게 해준다.

---

## 1. 왜 LangChain으로 옮겼나

1편 마지막에 "앞으로 해볼 것"으로 남겨뒀던 것 중 하나가 직접 구현한 파이프라인을 프레임워크로 옮겨서 차이점을 비교해보는 것이었다. 원리는 1편에서 어느 정도 손에 익었으니, 이번엔 그 원리를 프레임워크가 어떻게 추상화하는지에 초점을 맞췄다.

## 2. 스택 비교

| 역할           | 1편 (직접 구현)                   | 2편 (LangChain)                            |
| -------------- | --------------------------------- | ------------------------------------------ |
| 오케스트레이션 | 직접 짠 함수 호출 (`ask()`)       | LangChain LCEL                             |
| 임베딩 모델    | `bge-m3` (Ollama)                 | `bge-m3` (Ollama, 동일)                    |
| LLM            | `qwen3:8b` (Ollama)               | `qwen3:8b` (Ollama, 동일)                  |
| 벡터 DB        | Milvus Lite                       | Chroma                                     |
| 청킹           | `langchain-text-splitters`만 차용 | LangChain `RecursiveCharacterTextSplitter` |
| 문서 로드      | 직접 파일 읽기                    | LangChain `DirectoryLoader`                |

임베딩·LLM 모델은 그대로 두고, 파이프라인을 감싸는 레이어만 LangChain으로 바꾼 셈이다. 벡터 DB는 Milvus Lite에서 Chroma로 바꿨는데, 둘 다 로컬 파일 기반이라 실습 목적에서는 큰 차이가 없다.

## 3. 프로젝트 구조

```
rag-langchain-ex/
├── rag/
│   ├── config.py   # .env에서 모델명, 경로, 파라미터 로드
│   ├── ingest.py   # 문서 로드 → 청킹 → Chroma 저장
│   └── chain.py    # LCEL 체인 (retriever → prompt → llm)
├── main.py         # CLI 진입점 (ingest / query)
├── .env.example    # 환경변수 템플릿
└── requirements.txt
```

CLI 인터페이스는 1편과 동일하게 두 개의 명령만 가진다.

```bash
python main.py ingest --dir ./docs [--reset]
python main.py query "질문" [--sources]
```

## 4. 질의 — LCEL 체인

![LCEL 체인 데이터 흐름 다이어그램: 입력 질문이 둘로 갈라져 한쪽은 retriever와 format_docs를 거쳐 context가 되고, 다른 쪽은 RunnablePassthrough로 question이 된다. 두 값을 딕셔너리로 묶어 prompt, ChatOllama, StrOutputParser를 거쳐 스트리밍 답변이 나온다.](./images/rag-from-scratch-2-langchain/lcel-flow.svg)

`rag/chain.py`가 이 프로젝트의 핵심이다. LCEL의 파이프(`|`) 문법으로 retriever → prompt → llm → parser를 그대로 연결한다.

```python
def build_chain():
    vectorstore = load_vectorstore()
    retriever = vectorstore.as_retriever(search_kwargs={"k": TOP_K})

    prompt = ChatPromptTemplate.from_template(PROMPT_TEMPLATE)
    llm = ChatOllama(model=LLM_MODEL, base_url=OLLAMA_BASE_URL)

    chain = (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain, retriever
```

여기서 눈여겨볼 부분은 딕셔너리 `{"context": ..., "question": ...}`가 그 자체로 Runnable이라는 점이다. LCEL은 이렇게 병렬로 실행될 입력들을 딕셔너리로 묶어서 다음 단계(prompt)에 넘길 수 있게 해준다. `question`은 `RunnablePassthrough()`로 그대로 흘려보내고, `context`는 `retriever | format_docs`로 검색 결과를 하나의 문자열로 합쳐서 넣는다.

프롬프트는 컨텍스트 기반으로만 답하고, 모르면 모른다고 답하도록 지시하는 전형적인 RAG 프롬프트를 쓴다. 1편에서 직접 짠 f-string 프롬프트와 내용상 거의 동일하다.

```
다음 컨텍스트를 바탕으로 질문에 답하세요.
모르는 경우 모른다고 답하세요.

컨텍스트:
{context}

질문: {question}
```

`chain.stream(question)`으로 토큰 단위 스트리밍 출력을 받는다. `--sources` 옵션을 주면 답변 전에 검색된 청크(파일 경로 + 앞부분 200자)를 먼저 보여줘서, 답변의 근거를 눈으로 확인할 수 있다.

## 5. 직접 돌려보니

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

ollama pull bge-m3
ollama pull qwen3:8b

mkdir docs && echo "LCEL은 LangChain의 체인 구성 문법이다." > docs/sample.md

python main.py ingest --dir ./docs --reset
python main.py query "LCEL이 뭐야?" --sources
```

로컬 Ollama 서버가 떠 있고 두 모델이 받아져 있다면, 문서를 인제스트한 뒤 질문에 대해 근거 청크와 함께 스트리밍 답변이 출력된다.

---

## 6. 직접 구현 vs LangChain, 뭐가 달라졌나

같은 파이프라인을 두 번 만들어보니 차이가 코드량보다 **"어디까지 내가 알아야 하는가"** 에서 갈렸다.

| 항목                    | 1편 (직접 구현)                                    | 2편 (LangChain)                                   |
| ----------------------- | -------------------------------------------------- | ------------------------------------------------- |
| 질문·청크 임베딩 정합성 | 직접 신경 써서 같은 임베딩 모델 사용               | retriever가 내부적으로 처리, 신경 쓸 필요 없음    |
| 컨텍스트 조합           | `"\n\n---\n\n".join(...)`으로 직접 문자열 결합     | `retriever \| format_docs`로 선언적으로 처리      |
| 파이프라인 가독성       | 함수 호출 순서를 코드로 따라가야 함                | `\|` 연산자로 데이터 흐름이 한눈에 보임           |
| 디버깅 난이도           | 각 단계가 평범한 함수라 print로 바로 확인 가능     | Runnable 내부 동작까지 추적해야 하는 경우 발생    |
| 벡터 DB 세부 설정       | 인덱스 타입, 유사도 방식을 직접 선택(FLAT, COSINE) | Chroma 기본값에 의존, 세부 옵션이 추상화되어 있음 |
| 확장성                  | 새 기능(reranker 등) 추가 시 직접 구현 필요        | 생태계에 이미 있는 컴포넌트를 갈아 끼우기 쉬움    |

가장 크게 체감한 차이는, 1편에서 직접 짜면서 이해했던 "질문과 청크는 같은 임베딩 공간에 있어야 한다"는 원리를, 2편에서는 retriever가 알아서 처리해주니 신경 쓸 필요가 없어졌다는 점이다.

> **tradeoff**: 직접 구현은 모든 단계를 눈으로 확인할 수 있어 원리 학습엔 유리하지만, 기능을 늘릴수록 보일러플레이트가 늘어난다. LangChain은 파이프라인이 짧아지고 생태계 컴포넌트를 바로 쓸 수 있지만, 내부 추상화 뒤에서 무슨 일이 일어나는지 모르면 사소한 함정에 걸리기 쉽다. 원리를 먼저 익히고 프레임워크로 옮기는 순서(1편 → 2편)가 그래서 유효했다고 느꼈다.

## 7. 앞으로 해볼 것

| 방향              | 내용                                                                   |
| ----------------- | ---------------------------------------------------------------------- |
| PDF / 이미지 처리 | 텍스트 파일 외에 PDF, 이미지 문서도 파싱해서 인제스트할 수 있도록 확장 |
| Reranker          | 검색 결과를 재정렬해 정밀도 향상                                       |
| FastAPI 연동      | 파이프라인을 API로 감싸서 챗봇 화면과 연계                             |
| LangGraph 적용    | LCEL 체인을 넘어서 그래프 기반 흐름 제어까지 확장                      |

다음 편에서는 LangGraph 혹은 PDF를 적용해볼 예정.

---

> 이 글은 velog에 올렸던 「RAG 직접 만들어보면서 이해하기 (2)」(2026-07-01)를 다듬은 글입니다.
