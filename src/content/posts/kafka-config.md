---
title: "Kafka Producer·Consumer 설정 정리"
pubDatetime: 2022-10-23T17:10:49+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Kafka 프로듀서의 Accumulator·Sender 관련 옵션과 컨슈머의 fetch·세션·poll 관련 옵션을 한 곳에 정리했다."
tags: [kafka, producer, consumer, config]
topic: "스트리밍·Kafka"
---

> 2022년에 정리한 글입니다. 글에 적은 기본값은 당시 Kafka 3.x 클라이언트 기준입니다.

프로듀서와 컨슈머를 사용하면서 한번쯤 정리가 필요해 보여서, 자주 만지게 되는 옵션들을 프로듀서와 컨슈머로 나눠 적어본다.

![Kafka 설정 위치 다이어그램: Producer의 send()·Accumulator·Sender, Broker의 파티션과 Group Coordinator, Consumer의 Fetcher·poll() 루프·Heartbeat 스레드 사이에서 각 설정이 작동하는 지점](./images/kafka-config/config-touchpoints.svg)

## 1. Producer

프로듀서의 경우는 레코드를 send 할 때, 데이터를 바로 브로커로 보내는 게 아니라 비동기로 전송된다.

그 말은 버퍼에 데이터를 모아뒀다가 설정값에 따라 보내진다는 뜻이다.

2가지, Accumulator / Sender를 기억할 필요가 있어 보인다.

![](./images/kafka-config/producer-config.png)

### Accumulator

Accumulator는 레코드(데이터)를 저장하는 역할을 한다. 하위 옵션을 통해 컨트롤된다.

#### buffer.memory

프로듀서가 메시지(데이터)를 브로커로 보낼 때 버퍼가 저장할 수 있는 메모리 바이트 수다.
브로커로 메시지를 전달하는 것보다 빠르게 데이터가 쌓이게 된다면 버퍼가 부족할 수 있게 되는데, 그때 사용되는 게 max.block.ms이다.

#### max.block.ms

앞의 설명과 이어지는데, 버퍼가 가득 찼을 경우 데이터를 send 하지 못하도록 블록하는 시간이다.

#### batch.size

해당 옵션의 경우 버퍼에 담겨 있는 데이터를 묶어서 보내는 사이즈이다. 성능 향상에 도움을 준다.

### Sender

레코드(데이터)를 브로커로 보내는 역할을 한다. Accumulator 버퍼에 있는 데이터를 브로커에 비동기로 보낸다.

#### linger.ms

브로커로 메시지 전송 전 딜레이하는 시간이다. 이유는 부하 상황에 브로커에 부담을 덜 주기 위함이다.
각 파티션별 batch.size만큼 사이즈가 도달되었다면, linger.ms를 무시하고 데이터가 브로커로 전송된다.

#### retries

레코드(메시지) 전송 실패 시 재시도하는 횟수이다. 기본값은 2147483647이다.
메시지 재발송 관련해서는 해당 옵션보다는 delivery.timeout.ms로 제어한다.

#### delivery.timeout.ms

send 하고 성공/실패에 대해 결정하는 상한 시간이다. 브로커로부터 ack를 기다리는 시간이기도 하며, 실패 시 재전송에 허용된 시간이다. 재시도할 수 없는 오류가 나거나 재시도 횟수가 다 소모됐을 경우 해당 옵션과 별개로 먼저 에러를 발생할 수 있다.
`linger.ms + request.timeout.ms <= delivery.timeout.ms` 공식이 되어야 한다.

#### max.request.size

요청할 수 있는 최대 사이즈 지정 옵션

#### request.timeout.ms

요청한 응답에 대한 클라이언트 최대 대기 시간이다. 타임아웃 시간 동안 응답받지 못한다면 요청을 다시 보낸다.

## 2. Consumer

#### fetch.min.bytes

한 번에 가져올 수 있는 최소 데이터 사이즈.
지정한 크기보다 작다면 데이터가 누적될 때까지 기다림.

#### fetch.max.bytes

한 번에 가져올 수 있는 최대 데이터 사이즈.

#### fetch.max.wait.ms

fetch.min.bytes에 설정한 데이터보다 적은 경우 요청에 응답을 기다리는 최대 시간.
fetch.min.bytes는 한 번에 가져가는 최소 데이터 사이즈인데, 무한정 데이터가 차길 기다릴 수 없으니 시간 제약을 준다고 생각하자.

#### request.timeout.ms

요청에 대해 응답을 기다리는 최대 시간.

#### session.timeout.ms (default: 45sec)

컨슈머가 살아있는 것으로 판단하는 시간. (Kafka 3.0 이전 기본값은 10초)
이 시간 안에 컨슈머가 그룹 코디네이터에게 하트비트를 보내야 함.
**이 시간을 넘으면 장애로 판단하고 리밸런스를 시도함.**
세션 타임아웃이 짧다면 가비지 컬렉션이나 poll loop 완료 시간이 길어지는 것만으로도 리밸런스가 일어나기도 함.
**세션 타임아웃이 길다면 리밸런스보다 실제 오류 탐지 시간이 오래 걸림.**

#### heartbeat.interval.ms (default: 3sec)

그룹 코디네이터에게 얼마나 자주 하트비트를 보낼지 조정함. (하트비트는 poll()과 별도로 백그라운드 스레드에서 보낸다.)
session.timeout.ms와 밀접하며 반드시 session.timeout.ms의 값보다 작아야 하고, 일반적으로 1/3로 설정.

#### max.poll.records

단일 poll() 호출에 대한 최대 레코드 수를 조정.

#### max.poll.interval.ms

컨슈머가 하트비트를 주기적으로 보내는데, 하트비트만 보내고 메시지를 가져가지 않는 경우 무기한 파티션 점유를 막기 위함.
즉 컨슈머가 이 시간 안에 poll()을 호출하지 않으면 장애로 판단하며, 다른 컨슈머에게 메시지를 가져가도록 함.

---

> 이 글은 velog에 따로 올렸던 「Kafka Consumer Config」(2022-10-23), 「Kafka Producer Config 정리」(2022-11-05)를 합쳐 다듬은 글입니다.
