---
title: "Kafka Producer 이슈 해결: 브로커가 내려가도 에러를 못 잡던 문제"
pubDatetime: 2022-11-05T16:16:55+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "타겟 Kafka 브로커 장애를 프로듀서가 제때 잡지 못하던 문제를 delivery.timeout.ms 등 타임아웃·재시도 옵션 조정으로 해결한 기록이다."
tags: [kafka, producer, troubleshooting]
topic: "스트리밍·Kafka"
---

> 2022년에 겪은 이슈입니다. 글에 적은 기본값은 당시 Kafka 2.x~3.x 클라이언트 기준입니다.

실시간 프로젝트 도중 발생했던 프로듀서 관련 이슈 해결에 대해서 적어본다.

## 상황

타겟 카프카로 메시지를 보내는 도중 장애를 일으키는 상황을 테스트하던 중,
타겟 카프카 브로커가 내려갔음에도 불구하고 에러 상황을 캐치하지 못하는 상황이 발생했다.

모듈 점검을 하다 보니 Producer 옵션이 모두 기본값으로 되어 있어서, 우리가 원하는 시간 내에 장애를 캐치하지 못하는 상황이 발생한 것이다.

## retries만으로는 안 됐다

처음에는 retries 옵션만 수정하면 문제를 해결할 수 있을 거라고 생각했다. retries 옵션은 레코드 send 후 에러 발생 시 재시도하는 횟수를 설정하는데, 기본값이 2147483647로 되어 있기 때문이다. 하지만 아니었다.

옵션을 찾아보니 재시도 횟수를 다 채우지 않아도 재시도를 멈추는 설정이 바로 delivery.timeout.ms였다.

## delivery.timeout.ms와 관련 옵션

delivery.timeout.ms는 레코드를 send 하고 성공/실패를 결정하는 시간에 대한 옵션이다. 브로커로부터 ack를 받기 위해 대기하는 시간이며, 실패 시 재전송에 대해서도 허용되는 시간이다. 복구할 수 없는 에러가 발생하거나 재시도 횟수를 다 소모하게 되면 delivery.timeout.ms 설정 시간보다 일찍 에러가 발생할 수 있다.

그리하여 delivery.timeout.ms 옵션을 수정하게 되었는데, delivery.timeout.ms는 request.timeout.ms와 linger.ms 두 옵션 값의 합보다 같거나 커야 하는 규칙이 있다.

- **request.timeout.ms**: 요청한 응답에 대해 클라이언트가 기다리는 최대 시간이다. 이 시간 동안 응답을 받지 못하면, 재시도 횟수가 남아 있는 경우 요청을 다시 보내고 그렇지 않으면 실패로 처리한다.
- **linger.ms**: 메시지를 보내는 데 있어서 약간의 딜레이를 주는 옵션이다. 그 이유는 메시지를 모아서 보내 브로커에게 주는 부하를 줄이기 위함이라고 보면 된다.

![Producer 전송 단계별 타임아웃 옵션](./images/kafka-producer-issue/producer-retries.png)

이미지 출처: [Conduktor - Kafka Producer Retries](https://www.conduktor.io/kafka/kafka-producer-retries)

## 해결

delivery.timeout.ms / request.timeout.ms / linger.ms / retries 옵션을 수정해서 이슈를 해결하게 되었다.

---

> 이 글은 velog에 올렸던 「Kafka Producer 이슈 해결」(2022-11-05)을 다듬은 글입니다.
