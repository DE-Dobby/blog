---
title: "RAG 직접 만들어보면서 이해하기 (1): 프레임워크 없이 파이프라인 연결하기"
pubDatetime: 2026-07-01T09:52:33+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Ollama bge-m3·qwen3와 Milvus Lite로 프레임워크 없이 RAG 파이프라인을 직접 연결하며 청킹·임베딩·검색·프롬프트 구성이 어떻게 이어지는지 정리했다."
tags: [ai, rag, ollama, milvus-lite]
topic: "AI"
series: "RAG 직접 만들어보기"
seriesOrder: 2
---

전 회사에서 AI 관련 프로젝트를 하면서 RAG, MCP, AI Agent 같은 것들을 옆에서 계속 접했다.
그런데 프레임워크나 다른 사람이 짜둔 코드로 동작하는 걸 보기만 했지, 내부에서 실제로 무슨 일이 일어나는지는 제대로 모르고 넘어간 부분이 많았다.

그래서 하나씩 직접 구현해보면서 원리를 체감해보기로 했다. 첫 번째로 RAG부터 프레임워크 없이 파이프라인을 처음부터 직접 연결해보면서, 임베딩·벡터 검색·프롬프트 구성이 어떻게 이어지는지 정리해본다.

> RAG(Retrieval-Augmented Generation)는 LLM이 답변을 생성하기 전에 관련 문서를 먼저 검색해서 참고하게 하는 방식이다.
> LLM은 학습 시점의 데이터만 알고 있어서 최신 정보나 특정 도메인 지식을 모른다.
> RAG는 이 한계를 외부 문서를 검색해 프롬프트에 끼워넣는 방식으로 보완한다.

---

## 1. RAG 기본 구조

```
[순수 LLM]   질문 → LLM → 답변  (학습 데이터 범위 안에서만 답)

[RAG]        질문 → 문서 검색 → 검색 결과 + 질문 → LLM → 답변
```

단순하게 말하면 **"관련 문서를 찾아서 LLM한테 컨텍스트로 던져주는 것"** 이다.

### 기술 스택

로컬 환경에서 전부 돌아가도록 구성했다.

| 역할    | 도구                                                |
| ------- | --------------------------------------------------- |
| 임베딩  | Ollama `bge-m3` (1024차원, 한국어 포함 다국어 지원) |
| LLM     | Ollama `qwen3:8b`                                   |
| 벡터 DB | Milvus Lite (로컬 파일 기반, Docker 불필요)         |
| 청킹    | `langchain-text-splitters` (청킹 로직만 사용)       |

### 파이프라인 구조

![로컬 RAG 구성도 다이어그램: 문서 파일을 토큰 기준 512/64로 청킹해 Ollama bge-m3로 임베딩하고 Milvus Lite에 저장한다. 질문도 같은 bge-m3로 임베딩해 Milvus Lite에서 top-5를 찾고, 프롬프트를 구성해 Ollama qwen3:8b가 답변한다.](./images/rag-from-scratch-1/local-rag.svg)

RAG는 크게 두 단계로 나뉜다.

```
[인제스트]  문서 파일 → 청킹 → 임베딩 → Milvus Lite 저장

[쿼리]      질문 → 임베딩 → 유사도 검색 → 프롬프트 구성 → LLM → 답변
```

### 프로젝트 구조

```
rag-ex/
├── rag/
│   ├── config.py          # 모델명, 경로, 파라미터
│   ├── core/              # 임베딩, LLM, 청킹, 벡터 저장소
│   └── pipeline/          # ingest, query 파이프라인
├── main.py                # CLI
└── requirements.txt
```

---

## 2. 청킹 — 왜 토큰 수 기준으로 잘라야 하나

문서를 통째로 임베딩하면 안 된다. 임베딩 모델은 입력받을 수 있는 최대 토큰 수가 정해져 있고, 문서 전체를 하나의 벡터로 만들면 검색할 때 원하는 부분을 정확하게 찾기도 어렵다. 그래서 문서를 적당한 크기의 청크로 분할한다.

```python
def make_chunker(tokenizer_name, chunk_size, chunk_overlap):
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
    return RecursiveCharacterTextSplitter.from_huggingface_tokenizer(
        tokenizer,
        chunk_size=chunk_size,      # 512 토큰
        chunk_overlap=chunk_overlap, # 64 토큰 겹침
    )
```

여기서 중요한 건 **글자 수가 아닌 토큰 수 기준**으로 잘라야 한다는 점이다. 한국어는 영어보다 토큰 수가 많이 나오는 경우가 있어서, 글자 수로 자르면 모델의 최대 입력을 초과할 수 있다.

`chunk_overlap`은 청크 경계에서 문장이 뚝 잘릴 때를 대비해 앞뒤 청크가 조금씩 겹치게 만드는 옵션이다.

---

## 3. 임베딩 — 텍스트를 벡터로

청크를 숫자 배열(벡터)로 변환한다. 의미가 비슷한 텍스트는 벡터 공간에서 가까운 위치에 매핑된다.

```python
class OllamaEmbedder(BaseEmbedder):
    def embed(self, text: str) -> list[float]:
        response = self.client.embeddings(model=self.model, prompt=text)
        return list(response.embedding)  # 1024차원 벡터

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]
```

---

## 4. 벡터 저장 — Milvus Lite

벡터와 원문 텍스트를 함께 저장한다. 검색 결과로 벡터만 가져오면 의미가 없고, 원문을 꺼내서 프롬프트에 넣어야 하기 때문이다.

```python
def insert(self, texts: list[str], vectors: list[list[float]]) -> None:
    data = [{"vector": v, "text": t} for v, t in zip(vectors, texts)]
    self.client.insert(self.collection_name, data)
```

| 설정        | 선택             | 이유                                                     |
| ----------- | ---------------- | -------------------------------------------------------- |
| 인덱스 타입 | FLAT (완전 탐색) | 데이터가 많지 않아 충분                                  |
| 유사도      | COSINE           | 벡터의 크기보다 방향(의미) 기준이라 텍스트 임베딩에 적합 |

---

## 5. 검색 + 생성 — 실제 RAG 동작

```python
def ask(question: str) -> tuple[str, list[dict]]:
    # 질문도 같은 임베딩 모델로 벡터화
    query_vector = embedder.embed(question)

    # 저장된 청크 중 가장 유사한 5개 검색
    hits = store.search(query_vector, top_k=5)

    # 검색된 청크를 컨텍스트로 프롬프트 구성
    context = "\n\n---\n\n".join(hit["text"] for hit in hits)
    prompt = f"""아래 컨텍스트를 참고하여 질문에 답하세요.
컨텍스트에 없는 내용은 모른다고 말하세요.

컨텍스트:
{context}

질문: {question}
답변:"""

    return llm.generate(prompt), hits
```

핵심은 **질문과 청크를 같은 임베딩 모델로 변환**해야 한다는 점이다. 같은 벡터 공간에 있어야 거리를 비교할 수 있다. 그래서 인제스트할 때 쓴 bge-m3를 쿼리할 때도 그대로 쓴다.

---

## 6. 직접 돌려보니

샘플 문서를 넣고 질문을 던져봤다.

```bash
$ python main.py ingest --dir data/
data/rag_intro.txt: 2 chunks
data/llm_basics.txt: 2 chunks
done — total vectors: 4

$ python main.py query "Fine-tuning과 RAG의 차이점은?" --sources
```

```
Fine-tuning과 RAG의 주요 차이점은 다음과 같습니다.

1. 모델 가중치 변경 여부
   - Fine-tuning: 모델의 가중치를 변경하여 특정 도메인 성능을 높입니다.
   - RAG: 가중치를 변경하지 않고 외부 데이터를 동적으로 검색해 활용합니다.
...

--- sources ---
[1] score=0.37  RAG(Retrieval-Augmented Generation)란 무엇인가...
[2] score=0.54  프롬프트 엔지니어링...
```

`--sources` 옵션으로 어떤 청크를 참고해서 답변을 만들었는지도 확인할 수 있다.

---

## 7. 앞으로 해볼 것

| 방향                       | 내용                                                                   |
| -------------------------- | ---------------------------------------------------------------------- |
| PDF / 이미지 처리          | 텍스트 파일 외에 PDF, 이미지 문서도 파싱해서 인제스트할 수 있도록 확장 |
| Reranker                   | 검색 결과를 재정렬해 정밀도 향상                                       |
| FastAPI 연동               | 파이프라인을 API로 감싸서 챗봇 화면과 연계                             |
| LangChain / LangGraph 적용 | 직접 구현한 파이프라인을 프레임워크로 옮겨보면서 차이점 비교           |

직접 만들어보니 RAG 자체는 개념적으로 단순하다. 어려운 건 **품질을 올리는 것**이다. 청크 크기, top-k, 프롬프트 구성에 따라 결과가 크게 달라진다고 한다.

임베딩 모델의 동작 원리, 벡터 DB의 인덱싱·유사도 계산 방식, LLM 자체의 동작 원리 같은 각 기술의 세부 내용까지 완벽하게 이해했다고 보긴 어렵다. 이 부분들은 이후에 각각 따로 정리하면서 이해를 단단히 다질 예정이다.

다음 편에서는 추가로 해볼 것들을 붙여 가면서 실습할 예정이다.

---

> 이 글은 velog에 올렸던 「RAG 직접 만들어보면서 이해하기 (1)」(2026-07-01)를 다듬은 글입니다.
