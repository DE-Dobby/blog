---
title: "JVM 구조와 객체 직렬화"
pubDatetime: 2023-01-29T15:50:08+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "JVM의 네 가지 구성요소와 Runtime Data Area를 정리하고, JVM 메모리 위 객체를 바이트로 바꾸는 직렬화·역직렬화가 왜 필요한지 정리했다."
tags: [java, jvm, serialization, til]
topic: "CS 노트"
---

> Java를 쓰면서 JVM에 대해 너무 잘 알지 못하고 쓰는 것 같아 정리하면서 머리에 넣어 보고자 한다.

앞부분에서 JVM 구조와 메모리 영역을 정리하고, 뒷부분에서는 그 메모리(힙/스택)에 올라가 있는 객체를 바깥으로 내보내는 직렬화·역직렬화를 이어서 정리한다.

## 1. JVM 개요

JVM은 자바 가상머신이며, 자바 바이트코드를 실행할 수 있는 주체로, JVM 덕분에 CPU나 OS와 별개로 독립적으로 동작 가능하다.

## 2. JVM 구조

![JVM 실행 흐름 다이어그램: javac가 만든 .class 바이트코드를 Class Loader가 Runtime Data Area에 올리고, Execution Engine이 인터프리터와 JIT로 실행하며 Garbage Collector가 힙을 정리한다](./images/jvm-serialization/jvm-execution-flow.svg)

JVM의 경우 크게 Garbage Collector, Execution Engine, Class Loader, Runtime Data Area 4가지로 나뉜다.

### 2.1 Class Loader

JVM 내로 클래스 파일을 로드하고, 링크를 통해 배치하는 작업을 수행하는 모듈이다. 런타임 시에 동적으로 클래스를 로드한다.

### 2.2 Execution Engine

클래스 로더를 통해 JVM 내의 Runtime Data Area에 배치된 바이트 코드들을 명령어 단위로 읽어서 실행한다. JIT 컴파일러 방식을 사용하는데,
JIT는 바이트 코드를 어셈블러 같은 네이티브 코드로 바꿈으로써 실행이 빠르지만, 역시 변환하는 데 비용이 발생한다. 이 같은 이유로 JVM은 모든 코드를 JIT 컴파일러 방식으로 실행하지 않고, 인터프리터 방식을 사용하다가 일정한 기준이 넘어가면 JIT 컴파일러 방식으로 실행한다.

### 2.3 Garbage Collector

Garbage Collector(GC)는 힙 메모리 영역에 생성된 객체들 중에서 참조되지 않은 객체들을 탐색 후 제거하는 역할을 한다. 이때, GC가 역할을 하는 시간은 언제인지 정확히 알 수 없다.

### 2.4 Runtime Data Area

JVM의 메모리 영역으로, 자바 애플리케이션을 실행할 때 사용되는 데이터들을 적재하는 영역이다. 이 영역은 크게 Method Area, Heap Area, Stack Area, PC Register, Native Method Stack으로 나눌 수 있다.

![JVM Runtime Data Area 다이어그램: Method Area와 Heap은 모든 쓰레드가 공유하고, Stack·PC Register·Native Method Stack은 쓰레드마다 따로 생긴다](./images/jvm-serialization/jvm-runtime-data-areas.svg)

#### Method Area

- 공유 자원 영역
- 클래스, 메서드 정보, 필드, Static 변수 저장

#### Heap Area

- 공유 자원 영역
- new 키워드로 생성된 객체와 배열이 생성되는 영역
- GC를 통해 참조되지 않은 객체가 제거되는 영역

#### Stack Area

- 메서드 호출 시마다 각각 스택 프레임 생성
- 해당 메서드 안에서 사용되는 값, 지역 변수, 파라미터, 지역 변수로서 선언된 객체에 대한 참조값 등이 저장되는 영역

#### PC Register

- 쓰레드가 시작될 때마다 생성되는 공간으로, 쓰레드마다 하나씩 존재
- 쓰레드가 어떤 부분을 무슨 명령으로 실행해야 할지에 대한 기록을 하는 부분으로, 현재 수행 중인 JVM 명령의 주소를 갖는다.

#### Native Method Stack

- 자바 외 언어로 작성된 네이티브 코드를 위한 메모리 영역

## 3. 객체 직렬화와 역직렬화

직렬화는 객체를 바이트로 바꿔서 지금 JVM 밖(파일, 네트워크, 다른 JVM)에서도 쓸 수 있게 만드는 것이고, 역직렬화는 그 바이트를 다시 객체로 되돌리는 것이다.

결국 JVM 메모리(힙/스택)에 있는 객체를 바이트로 내보내고, 바이트를 다시 객체로 JVM에 올리는 두 방향을 묶어서 부르는 말이다.

![직렬화 흐름 다이어그램: JVM A 힙의 객체를 직렬화해 바이트 스트림으로 만들고, 파일이나 네트워크를 거쳐 JVM B에서 역직렬화해 힙의 객체로 복원한다](./images/jvm-serialization/serialization-flow.svg)

## 4. 직렬화를 하는 이유

개발 언어로 무엇을 사용하든(C++, C, C#, Java...) 사용하는 데이터들의 메모리 구조는 크게 2가지로 나뉜다.

### 값 형식 데이터(Value Type)

메서드의 매개변수 또는 메서드 내 지역변수로 사용하는 int, float, char 등 값 형식 데이터들은 스택에 메모리가 쌓이고 직접 접근이 가능하다.

### 참조 형식 데이터(Reference Type)

자바에서 객체, C#에서 Object가 해당된다.
해당 형식의 변수를 선언하면 힙에 메모리가 할당되고, 스택에서는 이 힙 메모리를 참조하는(힙의 메모리 번지 주소를 가지고 있는) 구조로 되어 있다.

![스택과 힙 다이어그램: 스택의 int 변수에는 값이 그대로 있고, 객체 변수에는 힙 객체의 주소만 있어 그 주소가 힙의 실제 객체를 가리킨다](./images/jvm-serialization/stack-heap.svg)

이 두 가지 데이터 중에서 디스크에 저장하거나 통신에는 값 형식 데이터(Value Type)만 가능하다.

참조 형식 데이터(Reference Type)는 실제 데이터 값이 아닌 힙에 할당되어 있는 메모리 번지 주소를 가지고 있기 때문에 저장, 통신에 사용할 수 없다.

결과적으로 데이터를 통신이나 저장하기 위해서는 실제 데이터 값이 필요하기에 직렬화 과정이 필요하다.

참고: [자바 직렬화, 그것이 알고싶다. 훑어보기편 (우아한형제들 기술 블로그)](https://woowabros.github.io/experience/2017/10/17/java-serialize.html)

---

> 이 글은 velog에 따로 올렸던 「JVM 구조 및 동작방식」(2023-01-29), 「객체 직렬화 및 역직렬화 개념 정리」(2023-01-29)를 합쳐 다듬은 글입니다.
