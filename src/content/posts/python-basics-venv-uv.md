---
title: "파이썬 기초와 환경 관리(venv·uv)"
pubDatetime: 2025-09-19T14:00:07+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "변수·자료구조·조건문·반복문·함수 같은 파이썬 핵심 문법과 venv·pip·uv로 프로젝트 환경을 관리하는 방법을 한 글에 정리했다."
tags: [python, venv, pip, uv]
topic: "CS 노트"
---

> 환경 관리 도구 비교는 2025년 9월 기준입니다. uv는 빠르게 바뀌고 있어 세부 명령은 공식 문서를 확인하는 편이 좋습니다.

파이썬을 처음 배울 때 문법이 쉽다고 하는데 막상 시작하면 어디서부터 손을 대야 할지 막막하다.  
변수, 조건문, 반복문, 함수, 자료구조 — 이 다섯 가지만 제대로 잡으면 대부분의 기초 문제는 풀린다.  
그래서 파이썬 핵심 문법을 실용적인 관점에서 정리해보고, 마지막에는 예전에 따로 정리해 둔 venv·pip·uv 환경 관리 도구 비교를 붙였다.

> 파이썬은 **인터프리터 언어**로, 별도의 빌드(컴파일) 단계 없이 코드를 바로 실행한다.  
> 들여쓰기(indentation)로 코드 블록을 구분하는 게 가장 큰 특징이다.  
> 문법이 간결해서 배우기 쉽고, 데이터 분석·웹·자동화 등 범용적으로 쓰인다.

---

## 1. 변수와 자료형

### 기본 자료형

파이썬은 변수 선언 시 타입을 명시하지 않는다. 값을 할당하면 타입이 자동으로 결정된다.

```python
# 정수 (int)
age = 25

# 실수 (float)
price = 9900.0

# 문자열 (str)
name = "홍길동"

# 불리언 (bool)
is_active = True

# 타입 확인
print(type(age))     # <class 'int'>
print(type(name))    # <class 'str'>
```

### 타입 변환

```python
num_str = "42"
num = int(num_str)      # str → int
pi = float("3.14")      # str → float
text = str(100)         # int → str
```

### 자료형 비교

| 자료형     | 예시                | 특징                             |
| ---------- | ------------------- | -------------------------------- |
| `int`      | `42`, `-7`          | 정수, 크기 제한 없음             |
| `float`    | `3.14`, `-0.5`      | 부동소수점                       |
| `str`      | `"안녕"`, `'hello'` | 불변(immutable)                  |
| `bool`     | `True`, `False`     | `int`의 서브클래스 (`True == 1`) |
| `NoneType` | `None`              | 값 없음을 나타낼 때              |

---

## 2. 연산자

### 산술 연산자

```python
a, b = 10, 3

print(a + b)   # 13  (덧셈)
print(a - b)   # 7   (뺄셈)
print(a * b)   # 30  (곱셈)
print(a / b)   # 3.333... (나눗셈, float 반환)
print(a // b)  # 3   (몫, int 반환)
print(a % b)   # 1   (나머지)
print(a ** b)  # 1000 (거듭제곱)
```

### 비교 / 논리 연산자

```python
# 비교
print(10 > 3)    # True
print(10 == 10)  # True
print(10 != 5)   # True

# 논리
print(True and False)  # False
print(True or False)   # True
print(not True)        # False
```

---

## 3. 자료구조

파이썬의 핵심 내장 자료구조 4가지다. 각각 용도가 다르므로 상황에 맞게 쓰는 게 중요하다.

### List (리스트)

순서가 있고, **수정 가능**한 배열이다.

```python
fruits = ["사과", "바나나", "딸기"]

fruits.append("포도")       # 추가
fruits.remove("바나나")     # 삭제
fruits[0] = "망고"          # 수정

print(fruits)   # ['망고', '딸기', '포도']
print(len(fruits))  # 3

# 슬라이싱
nums = [0, 1, 2, 3, 4, 5]
print(nums[1:4])   # [1, 2, 3]
print(nums[::-1])  # [5, 4, 3, 2, 1, 0]  (역순)
```

### Tuple (튜플)

순서가 있고, **수정 불가능**한 배열이다. 좌표, 고정된 설정값 등에 쓴다.

```python
point = (37.5665, 126.9780)  # 서울 위도/경도

x, y = point  # 언패킹
print(x)  # 37.5665
```

### Dictionary (딕셔너리)

**key-value 쌍**으로 데이터를 저장한다. 검색이 빠르다 (O(1)).

```python
user = {
    "name": "홍길동",
    "age": 25,
    "city": "서울"
}

print(user["name"])          # 홍길동
print(user.get("email", "없음"))  # 없음 (키 없을 때 기본값)

user["email"] = "user@example.com"  # 추가
del user["city"]                     # 삭제

# 전체 순회
for key, value in user.items():
    print(f"{key}: {value}")
```

### Set (집합)

**중복 없음**, 순서 없음. 합집합/교집합/차집합 연산에 유용하다.

```python
a = {1, 2, 3, 4}
b = {3, 4, 5, 6}

print(a | b)  # {1, 2, 3, 4, 5, 6}  합집합
print(a & b)  # {3, 4}              교집합
print(a - b)  # {1, 2}              차집합

# 중복 제거 트릭
nums = [1, 1, 2, 3, 3, 4]
unique = list(set(nums))  # [1, 2, 3, 4]
```

### 자료구조 비교

| 자료구조 | 순서      | 중복     | 수정 | 주요 용도                 |
| -------- | --------- | -------- | ---- | ------------------------- |
| `list`   | ✅        | ✅       | ✅   | 순서 있는 데이터 목록     |
| `tuple`  | ✅        | ✅       | ❌   | 변경 불필요한 고정 데이터 |
| `dict`   | ✅ (3.7+) | key 불가 | ✅   | key 기반 빠른 조회        |
| `set`    | ❌        | ❌       | ✅   | 중복 제거, 집합 연산      |

---

## 4. 조건문

```python
score = 85

if score >= 90:
    grade = "A"
elif score >= 80:
    grade = "B"
elif score >= 70:
    grade = "C"
else:
    grade = "F"

print(f"학점: {grade}")  # 학점: B
```

### 한 줄 조건문 (삼항 연산자)

```python
age = 20
status = "성인" if age >= 18 else "미성년자"
print(status)  # 성인
```

---

## 5. 반복문

### for 문

```python
# 리스트 순회
for fruit in ["사과", "바나나", "딸기"]:
    print(fruit)

# range로 숫자 순회
for i in range(5):       # 0, 1, 2, 3, 4
    print(i)

for i in range(1, 6):    # 1, 2, 3, 4, 5
    print(i)

for i in range(0, 10, 2):  # 0, 2, 4, 6, 8
    print(i)

# enumerate로 인덱스 함께
fruits = ["사과", "바나나", "딸기"]
for idx, fruit in enumerate(fruits):
    print(f"{idx}: {fruit}")
```

### while 문

```python
count = 0
while count < 5:
    print(count)
    count += 1
```

### 반복 제어

```python
for i in range(10):
    if i == 3:
        continue   # 3은 건너뜀
    if i == 7:
        break      # 7에서 종료
    print(i)
# 출력: 0 1 2 4 5 6
```

---

## 6. 컴프리헨션 (Comprehension)

반복문으로 새로운 자료구조를 만들 때, 파이썬은 더 짧고 읽기 좋은 문법을 제공한다.  
이게 컴프리헨션이다. `list`, `dict`, `set` 세 가지 형태가 있다.

> 컴프리헨션은 **"무엇을 / 어디서 / 어떤 조건으로"** 라는 구조로 읽으면 된다.  
> `[표현식 for 변수 in 반복가능객체 if 조건]`

### 리스트 컴프리헨션

```python
# 일반 방식
squares = []
for x in range(5):
    squares.append(x ** 2)

# 컴프리헨션 — 같은 결과, 한 줄로
squares = [x ** 2 for x in range(5)]
print(squares)  # [0, 1, 4, 9, 16]
```

읽는 방법: `x의 제곱을` / `range(5)에서 x를 꺼내서` / `(조건 없음)`

```python
# 조건 포함 — 짝수의 제곱만
even_squares = [x ** 2 for x in range(10) if x % 2 == 0]
print(even_squares)  # [0, 4, 16, 36, 64]

# 문자열 처리
names = ["  홍길동  ", "  이철수  ", "  박영희  "]
cleaned = [name.strip() for name in names]
print(cleaned)  # ['홍길동', '이철수', '박영희']

# 중첩 리스트 펼치기
matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
flat = [num for row in matrix for num in row]
print(flat)  # [1, 2, 3, 4, 5, 6, 7, 8, 9]
```

### 딕셔너리 컴프리헨션

`{key: value for ...}` 형태로 딕셔너리를 만든다.

```python
# 단어 길이 딕셔너리
words = ["python", "java", "go"]
length_map = {word: len(word) for word in words}
print(length_map)  # {'python': 6, 'java': 4, 'go': 2}

# key-value 뒤집기
original = {"a": 1, "b": 2, "c": 3}
inverted = {v: k for k, v in original.items()}
print(inverted)  # {1: 'a', 2: 'b', 3: 'c'}

# 조건 포함 — 점수 60 이상만
scores = {"철수": 85, "영희": 55, "민준": 92, "지수": 48}
passed = {name: score for name, score in scores.items() if score >= 60}
print(passed)  # {'철수': 85, '민준': 92}
```

### 셋 컴프리헨션

`{표현식 for ...}` 형태. 중복이 자동으로 제거된다.

```python
nums = [1, 2, 2, 3, 3, 3, 4]
unique_squares = {x ** 2 for x in nums}
print(unique_squares)  # {1, 4, 9, 16}
```

### 일반 for문 vs 컴프리헨션

|             | 일반 for문       | 컴프리헨션              |
| ----------- | ---------------- | ----------------------- |
| 코드 길이   | 3~4줄            | 1줄                     |
| 가독성      | 단계별로 명확    | 익숙해지면 더 직관적    |
| 성능        | 보통             | 약간 빠름 (내부 최적화) |
| 적합한 경우 | 로직이 복잡할 때 | 단순 변환/필터링        |

> **언제 컴프리헨션을 쓰지 말아야 하나?**  
> 조건이 2개 이상 중첩되거나, 로직이 복잡하면 오히려 가독성이 떨어진다.  
> 한 줄로 쓰는 게 목적이 아니라, **읽기 쉬운 코드**가 목적임을 기억하자.

```python
# 이건 너무 복잡 — 그냥 for문이 낫다
result = [f(x) for x in data if condition1(x) if condition2(x)]

# 이 정도까지가 적당
result = [x * 2 for x in data if x > 0]
```

---

## 7. 함수

### 기본 함수

```python
def greet(name):
    return f"안녕하세요, {name}님!"

print(greet("홍길동"))  # 안녕하세요, 홍길동님!
```

### 기본값 매개변수 / 키워드 인자

```python
def introduce(name, age=20, city="서울"):
    return f"{name}, {age}세, {city} 거주"

print(introduce("홍길동"))                    # 홍길동, 20세, 서울 거주
print(introduce("이철수", 30, "부산"))        # 이철수, 30세, 부산 거주
print(introduce("박영희", city="제주"))       # 박영희, 20세, 제주 거주
```

### 가변 인자

인자 개수가 정해지지 않을 때 쓰는 문법이다. `*args`와 `**kwargs` 두 가지가 있다.

> `*args` → 위치 인자를 **튜플**로 받는다.  
> `**kwargs` → 키워드 인자를 **딕셔너리**로 받는다.

#### *args — 개수 제한 없는 위치 인자

```python
def total(*args):
    print(type(args))  # <class 'tuple'>
    return sum(args)

print(total(1, 2, 3))         # 6
print(total(10, 20, 30, 40))  # 100
```

`*args`로 들어온 값은 함수 안에서 **튜플**로 다룬다.  
이름이 꼭 `args`일 필요는 없다. `*numbers`, `*items` 등 의미에 맞게 써도 된다.

```python
def log(level, *messages):
    for msg in messages:
        print(f"[{level}] {msg}")

log("INFO", "서버 시작")                     # [INFO] 서버 시작
log("ERROR", "DB 연결 실패", "재시도 중...")  # 두 줄 출력
```

#### **kwargs — 개수 제한 없는 키워드 인자

```python
def profile(**kwargs):
    print(type(kwargs))  # <class 'dict'>
    for key, value in kwargs.items():
        print(f"{key}: {value}")

profile(name="홍길동", age=25, city="서울")
# name: 홍길동
# age: 25
# city: 서울
```

`**kwargs`로 들어온 값은 함수 안에서 **딕셔너리**로 다룬다.

```python
def create_user(**kwargs):
    # 기본값 설정 후 덮어쓰기 패턴
    user = {"role": "user", "active": True}
    user.update(kwargs)
    return user

print(create_user(name="홍길동", role="admin"))
# {'role': 'admin', 'active': True, 'name': '홍길동'}
```

#### 함께 쓰기

일반 인자, `*args`, `**kwargs`를 함께 쓸 때는 **순서**가 중요하다.

```
def func(일반인자, *args, **kwargs)
          ↑         ↑        ↑
       고정 인자   튜플    딕셔너리
       (필수)    (선택)    (선택)
```

```python
def order(store, *items, **options):
    print(f"매장: {store}")
    print(f"주문: {items}")
    print(f"옵션: {options}")

order("강남점", "아메리카노", "라떼", size="tall", ice=True)
# 매장: 강남점
# 주문: ('아메리카노', '라떼')
# 옵션: {'size': 'tall', 'ice': True}
```

#### *args vs **kwargs 비교

|                | `*args`                | `**kwargs`        |
| -------------- | ---------------------- | ----------------- |
| 호출 방식      | `func(1, 2, 3)`        | `func(a=1, b=2)`  |
| 함수 내부 타입 | `tuple`                | `dict`            |
| 순서 의미      | 있음                   | 없음 (key로 접근) |
| 주요 용도      | 개수 모를 때 목록 전달 | 옵션/설정값 전달  |

### 람다 함수

이름 없는 간단한 함수. `sorted`, `map`, `filter`와 자주 쓰인다.

```python
square = lambda x: x ** 2
print(square(5))  # 25

# sorted에서 활용
users = [{"name": "철수", "age": 30}, {"name": "영희", "age": 25}]
sorted_users = sorted(users, key=lambda u: u["age"])
print(sorted_users)  # 영희(25) → 철수(30) 순
```

---

## 8. 문자열 다루기

### f-string (권장)

```python
name = "홍길동"
age = 25

# f-string (Python 3.6+)
print(f"이름: {name}, 나이: {age}")

# 표현식도 가능
print(f"내년 나이: {age + 1}")
print(f"대문자: {name.upper()}")
```

### 주요 문자열 메서드

```python
text = "  Hello, Python!  "

text.strip()          # "Hello, Python!"  (앞뒤 공백 제거)
text.lower()          # "  hello, python!  "
text.upper()          # "  HELLO, PYTHON!  "
text.replace("Python", "파이썬")  # "  Hello, 파이썬!  "
text.split(", ")      # ['  Hello', 'Python!  ']
", ".join(["a", "b", "c"])  # "a, b, c"

"python" in text.lower()   # True (포함 여부)
text.startswith("  He")    # True
```

---

## 9. 예외 처리

에러가 발생해도 프로그램이 멈추지 않게 처리하는 방법이다.

```python
try:
    num = int(input("숫자 입력: "))
    result = 10 / num
    print(f"결과: {result}")

except ValueError:
    print("숫자가 아닙니다.")

except ZeroDivisionError:
    print("0으로 나눌 수 없습니다.")

except Exception as e:
    print(f"예상치 못한 오류: {e}")

finally:
    print("항상 실행됩니다.")  # 파일 닫기, 연결 해제 등에 활용
```

---

## 10. 실행 흐름 요약

```
Python 코드 실행 흐름

코드 파일 (.py)
  ↓
인터프리터 (CPython)
  ↓
바이트코드 (.pyc) 컴파일
  ↓
PVM (Python Virtual Machine) 실행
  ↓
결과 출력
```

---

## 11. 환경 관리: venv · pip · uv

문법을 익히고 나면 바로 부딪히는 게 프로젝트마다 다른 라이브러리 버전을 어떻게 관리하느냐다. 예전에 따로 정리해 둔 Python 환경 관리 도구 비교를 이어 붙인다.

![venv·pip와 uv 역할 비교 다이어그램: venv와 pip를 따로 쓰면 venv로 격리 환경을 만들고 pip로 PyPI 패키지를 설치한다. uv는 가상환경 생성, 패키지 설치, pyproject.toml과 uv.lock 기반 재현, uv run과 uvx 실행을 한 도구로 처리한다.](./images/python-basics-venv-uv/venv-pip-vs-uv.svg)

### 1. venv

- **역할**: 프로젝트별 독립적인 파이썬 실행 환경 생성
- **왜 쓰는가?**
  - 프로젝트마다 필요한 라이브러리 버전이 다를 수 있음
  - 전역 설치 시 충돌 방지 불가 → venv로 프로젝트별 격리
- **비유**: 프로젝트 전용 "작은 파이썬 설치본"

---

### 2. pip

- **역할**: PyPI(Python Package Index)에서 패키지를 설치/삭제하는 도구
- **왜 쓰는가?**
  - 외부 라이브러리(requests, pandas 등)를 쉽게 내려받아 사용
  - 사실상 모든 파이썬 개발자의 기본 툴
- **한계**
  - 의존성 충돌 관리가 약함
  - lock 파일(환경 재현) 지원이 미약

---

### 3. uv

- **역할**: venv + pip + 현대적 패키지 매니저 기능을 통합한 차세대 도구
- **왜 쓰는가?**
  - **빠름**: Rust 기반, 글로벌 캐시 활용 → 설치 속도 대폭 향상
  - **안정적**: `pyproject.toml`, `uv.lock` 으로 재현 가능한 환경 보장
  - **편리함**: `uv add/remove`, `uv run`, `uvx` 등 통합 CLI 제공
  - **일회성 실행**: `uvx`로 패키지를 바로 실행 (npm의 `npx` 역할)
- **비유**: Maven/Gradle 같은 **프로젝트 관리 + 빌드 + 의존성 관리 툴**

---

### 비교

| 도구     | 역할             | 왜 쓰는가                              | 한계                      |
| -------- | ---------------- | -------------------------------------- | ------------------------- |
| **venv** | 독립 파이썬 환경 | 프로젝트별 버전 충돌 방지              | 패키지 관리 기능 없음     |
| **pip**  | 패키지 설치기    | PyPI에서 라이브러리 설치               | 충돌 관리/재현성 부족     |
| **uv**   | 통합 관리 도구   | 빠름, 안정적, 재현성 확보, 현대적 관리 | 별도 설치 필요, 아직 신흥 |

---

### 언제 어떤 걸 쓰면 좋은가?

- **작은 실험/간단 스크립트** → `venv + pip`
- **협업/장기 프로젝트/재현성 중요** → `uv` 권장

---

## 참조

- [파이썬 공식 문서](https://docs.python.org/ko/3/)
- [점프 투 파이썬](https://wikidocs.net/book/1)
- [Python Tutor (코드 시각화)](https://pythontutor.com/)

---

> 이 글은 velog에 따로 올렸던 「파이썬」(2025-09-19), 「파이썬 기초」(2026-06-09)를 합쳐 다듬은 글입니다.
