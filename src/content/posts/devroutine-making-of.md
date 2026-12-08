---
title: "DevRoutine 만들기: Codex·Claude로 혼자 만든 개발자 학습 앱"
pubDatetime: 2026-12-08T20:00:00+09:00
description: "Spark부터 CS 지식, AI까지 18과목을 매일 한 수업씩 이어 공부하는 앱 DevRoutine을 AI 코딩 도구로 혼자 만들고 무료로 운영하기까지의 기록."
tags: [devroutine, side-project, ai, pwa]
topic: "AI"
ogImage: ./images/devroutine-making-of/scene-b11.png
---

> 아직 지인 몇 명에게만 공개해 다듬고 있는 앱이라, 주소는 공개하지 않습니다.

## 왜 만들었나

공부할 거리는 많은데 이어서 공부하기가 어려웠다. 어디까지 읽었는지 잊고, 동작은 머릿속에 그려지지 않고, 틀린 문제는 다시 보지 않았다.

그래서 **읽던 곳에서 다시 시작하고, 동작은 눈으로 보고, 틀린 건 다시 푸는** 학습 앱을 직접 만들었다.

<div class="phone-row">
  <figure><img src="/blog/images/devroutine-making-of/login.png" alt="로그인: 읽던 곳에서, 다시." width="778" height="1560" loading="lazy" decoding="async" /><figcaption>로그인: 읽던 곳에서, 다시.</figcaption></figure>
  <figure><img src="/blog/images/devroutine-making-of/home.png" alt="홈: 이어보기, 오늘의 문제, 전체 진도" width="778" height="1560" loading="lazy" decoding="async" /><figcaption>홈: 이어보기, 오늘의 문제, 전체 진도</figcaption></figure>
</div>

## 한눈에 보기

|          |                                                             |
| -------- | ----------------------------------------------------------- |
| **과목** | 18개 · 데이터 엔지니어링 5 · 인프라·CS 4 · AI 9             |
| **읽기** | 교재 387절 · 용어 사전 758개                                |
| **보기** | 애니메이션 장면·실습 290편                                  |
| **풀기** | 오늘의 학습 · 알림 퀴즈 · 단계별 문제 · 모의고사 · 오답노트 |
| **훈련** | 장애 대응 42개 · 버그 찾기 34개 · 면접 97문항 (AI 채점)     |

## 1. 눈으로 보는 장면

가장 공을 들인 부분이다. 글로 읽으면 헷갈리는 동작을 **단계별 애니메이션**으로 만들었다. 재생·일시 정지·다시 보기가 되고, 옆에 해설이 붙는다.

<figure class="scene-video">
  <video autoplay loop muted playsinline preload="auto" width="1400" height="788" poster="/blog/images/devroutine-making-of/scene-b11-poster.png" aria-label="Spark 셔플: 같은 키가 같은 목적지에서 만난다">
    <source src="/blog/images/devroutine-making-of/scene-b11.mp4" type="video/mp4" />
    <source src="/blog/images/devroutine-making-of/scene-b11.webm" type="video/webm" />
    <img src="/blog/images/devroutine-making-of/scene-b11-poster.png" alt="Spark 셔플: 같은 키가 같은 목적지에서 만난다" width="1400" height="788" />
  </video>
  <figcaption>Spark 셔플: 같은 키가 같은 목적지에서 만난다</figcaption>
</figure>

<figure class="scene-video">
  <video autoplay loop muted playsinline preload="auto" width="1400" height="788" poster="/blog/images/devroutine-making-of/scene-lb10-poster.png" aria-label="LLM KV 캐시: 기존 K·V는 재사용하고 새 위치만 계산한다">
    <source src="/blog/images/devroutine-making-of/scene-lb10.mp4" type="video/mp4" />
    <source src="/blog/images/devroutine-making-of/scene-lb10.webm" type="video/webm" />
    <img src="/blog/images/devroutine-making-of/scene-lb10-poster.png" alt="LLM KV 캐시: 기존 K·V는 재사용하고 새 위치만 계산한다" width="1400" height="788" />
  </video>
  <figcaption>LLM KV 캐시: 기존 K·V는 재사용하고 새 위치만 계산한다</figcaption>
</figure>

## 2. 매일 조금씩 푸는 구조

- **오늘의 학습:** 개념 1개, 복습 5문제, 약점 3문제, 다음 단계 1문제. 약 12분이면 끝난다.
- **알림 퀴즈:** 하루 최대 3번, 푸시로 5문제씩 온다. 평소 앱을 여는 시간 10분 전에 맞춰 보낼 수도 있다.
- **단계별 문제 → 모의고사:** 과목마다 5단계를 통과하면 모의고사(20문제·40분·합격 70%)가 열린다.
- **오답노트:** 틀린 문제는 자동으로 모이고, 다시 맞히면 "극복"으로 빠진다. 남은 오답은 다음 날 복습에 먼저 나온다.

<div class="phone-row">
  <figure><img src="/blog/images/devroutine-making-of/today.png" alt="오늘의 학습" width="778" height="1560" loading="lazy" decoding="async" /><figcaption>오늘의 학습</figcaption></figure>
  <figure><img src="/blog/images/devroutine-making-of/notify-quiz.png" alt="알림 퀴즈 설정" width="778" height="1560" loading="lazy" decoding="async" /><figcaption>알림 퀴즈 설정</figcaption></figure>
  <figure><img src="/blog/images/devroutine-making-of/wrong-note.png" alt="오답노트" width="778" height="1560" loading="lazy" decoding="async" /><figcaption>오답노트</figcaption></figure>
</div>

## 3. 실무처럼 훈련하기

- **장애 대응:** 실제 온콜처럼 알림과 로그를 보고 첫 조치부터 고른다. "새벽 배치가 OOM으로 죽었어요" 같은 상황이 42개 있다.
- **버그 찾기:** 코드에서 원인이 되는 줄을 60초 안에 찾는다.
- **면접 모드:** 서술형으로 답하면 AI가 채점하고, 모범답안과 꼬리 질문이 이어진다.

<div class="phone-row">
  <figure><img src="/blog/images/devroutine-making-of/scenario.png" alt="장애 대응 시나리오" width="778" height="1560" loading="lazy" decoding="async" /><figcaption>장애 대응 시나리오</figcaption></figure>
  <figure><img src="/blog/images/devroutine-making-of/bughunt.png" alt="버그 찾기" width="778" height="1560" loading="lazy" decoding="async" /><figcaption>버그 찾기</figcaption></figure>
</div>

## 4. 면접 채점은 Jev로

서술형 채점이 가장 어려웠다. 키워드만 보면 단어 나열에도 점수가 나오고, 큰 모델에 "몇 점이냐"고 물으면 점수가 흔들린다.

그래서 질문마다 **채점 포인트 2~3개**를 정해 두고, [Jev](/blog/posts/jev-typesafe-ai/)가 **포인트마다 설명했는지를 확률로 판정**하게 했다. 점수의 이유가 포인트 단위로 보인다.

<div class="phone-row">
  <figure><img src="/blog/images/devroutine-making-of/iv-3-result.png?v=2" alt="잘 답한 경우: 세 포인트 모두 통과, 94점" width="858" height="950" loading="lazy" decoding="async" /><figcaption>잘 답한 경우: 세 포인트 모두 통과, 94점</figcaption></figure>
  <figure><img src="/blog/images/devroutine-making-of/iv-w3-result.png?v=2" alt="부족한 경우: 저장 레벨과 unpersist를 빠뜨려 33점" width="858" height="950" loading="lazy" decoding="async" /><figcaption>부족한 경우: 저장 레벨과 unpersist를 빠뜨려 33점</figcaption></figure>
</div>

왼쪽은 세 포인트를 모두 설명한 답(94점), 오른쪽은 "cache와 persist는 비슷하다"는 짧은 답(33점)이다. 무엇이 빠졌는지가 바로 보인다.

AI 채점은 하루 5회로 제한하고, 넘거나 실패하면 키워드 채점으로 바뀐다.

## 5. 무료로 운영하기

- **정적 호스팅과 관리형 DB의 무료 플랜**만 쓴다. 앱은 정적 파일로 올리고, 계정·기록·오답은 DB에 저장한다.
- 알림과 정기 수집은 **무료 한도 안에 들어가도록** 횟수를 계산했다.
- AI 채점은 **하루 5회 상한**으로 비용이 늘지 않게 막았다.

## 6. AI로 만들며 직접 판단한 것

코드와 콘텐츠 대부분은 Codex·Claude와 함께 만들었다. 만들고 써 보고 고치는 주기가 하루에도 몇 번씩 돌 만큼 빨랐다. 그래도 직접 판단해야 하는 게 있었다.

- **내용이 맞는가:** 그럴듯하지만 틀린 설명을 직접 검수했다. (예: LLM 온도 설명)
- **숫자가 맞는가:** 화면마다 진도가 다르게 계산되는 문제를 직접 써 보며 찾았다.
- **써도 되는 자료인가:** 교재 그림은 라이선스를 확인했고, 외부 글은 제목과 링크만 쓴다.

## 지금은

보안과 안정성을 더 다듬어야 해서 **지인 몇 명에게만 소개해** 직접 써 보게 하면서 완성도를 올리고 있다. 들어온 의견을 고치고, **과목도 계속 추가하는 중**이다.

## 배운 점

AI 덕분에 혼자서도 이 규모의 앱을 만들 수 있었다. 하지만 무엇을 만들지, 무엇이 맞는지는 결국 직접 정해야 했다. **만드는 속도가 빨라질수록 판단하는 일의 비중이 커졌다.**
