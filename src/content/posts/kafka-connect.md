---
title: "Kafka Connect 맛보기: Connect와 Connector"
pubDatetime: 2023-08-06T13:44:43+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "늘어나는 Pub/Sub 개발 공수를 줄이기 위해 나온 Kafka Connect와 Source·Sink Connector의 개념을 짧게 정리했다."
tags: [kafka, kafka-connect, til]
topic: "스트리밍·Kafka"
---

오랜만에 궁금했던 Kafka Connect에 대해 읽고 정리해보고자 한다.

# Kafka Connect

Kafka Connect는 기존 Kafka를 사용하면서 비즈니스 요건에 따라 계속 생기는 Pub/Sub 개발의 비용을 줄이고 효과적으로 관리하고자 나왔다고 한다.

![Kafka Connect 도입 전: 요건마다 Producer·Topic·Consumer를 따로 개발](./images/kafka-connect/before-connect.png)

위 사진 예시처럼 기존에는 하나의 DB에서 가져오는 요건이었지만,
추가적으로 100개 이상으로 늘어났을 경우 그 수만큼 공수가 발생하게 된다.
이러한 불편함을 해소하고자 나온 게 Kafka Connect라고 한다.

## Kafka Connector

카프카 커넥트는 프레임워크이고 커넥터는 커넥트 안에서 동작하는 플러그인이다. 우리가 커넥트 프레임워크를 실행하고 특정 플러그인을 실행시키면 우리가 원하는 행동(수집 및 적재)을 할 수 있다.

- Source Connector - Source System의 데이터를 카프카 토픽으로 Publish하는 커넥터(Producer 역할)
- Sink Connector - 카프카 토픽의 데이터를 Subscribe해서 Target System에 반영하는 커넥터(Consumer 역할)

![Kafka Connect 도입 후: Source·Sink Connector와 설정 파일로 처리](./images/kafka-connect/with-connect.png)

첫 번째 예시를 들었던 내용을 Kafka Connect를 활용한다면 두 번째 예시 사진처럼 해결할 수 있다.

물론 설정 파일이 늘어나는 것에 대해서는 어쩔 수 없는 것 같다.

해당 부분에 대해 좀 더 학습 후 추가적으로 정리할 예정.

---

> 이 글은 velog에 올렸던 「Kafka Connect」(2023-08-06)를 다듬은 글입니다.
