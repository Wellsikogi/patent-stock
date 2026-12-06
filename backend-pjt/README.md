# Backend PJT

Django 기반 백엔드 서버입니다.  
유저 인증(JWT), 관심분야 설정, 클릭 로그 수집 기능을 제공합니다.

---

## 사전 준비

- Python 3.10
- Docker (Kafka + PostgreSQL 실행용)
- 프로젝트 루트의 가상환경 활성화

```bash
source /home/ssafy/de_pjt/.venv/bin/activate
```

---

## 실행 순서

### STEP 1. Docker 실행 (Kafka + PostgreSQL)

```bash
cd /home/ssafy/de_pjt/data-pjt
docker-compose up -d
```

정상 실행 확인:
```bash
docker ps
# kafka, postgres, zookeeper 컨테이너가 Up 상태여야 합니다
```

---

### STEP 2. PostgreSQL 초기 테이블 설정

처음 실행하는 경우에만 필요합니다.  
VS Code PostgreSQL Explorer 또는 아래 명령어로 SQL 파일을 순서대로 실행합니다.

```bash
docker exec -i postgres psql -U ssafyuser -d stock < /home/ssafy/de_pjt/data-pjt/postgres/init.sql
docker exec -i postgres psql -U ssafyuser -d stock < /home/ssafy/de_pjt/data-pjt/postgres/003_stock_upserts.sql
docker exec -i postgres psql -U ssafyuser -d stock < /home/ssafy/de_pjt/data-pjt/postgres/sample.sql
```

---

### STEP 3. Django 마이그레이션

```bash
cd /home/ssafy/de_pjt/backend-pjt
python manage.py migrate
```

> `makemigrations`는 불필요합니다. migration 파일이 이미 포함되어 있습니다.

---

### STEP 4. 서버 실행 (터미널 2개 필요)

**터미널 1 — Django 서버**
```bash
cd /home/ssafy/de_pjt/backend-pjt
python manage.py runserver
```

**터미널 2 — Kafka 컨슈머** (클릭 로그 수집용)
```bash
cd /home/ssafy/de_pjt/backend-pjt
python manage.py consume_clicks
```

---

## API 테스트 (curl)

### 회원가입

```bash
curl -X POST http://localhost:8000/api/users/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","email":"test@test.com","password":"test1234!","password2":"test1234!","interests":["IT/기술","경제"]}'
```

응답에서 `access` 토큰을 복사해서 저장:
```bash
TOKEN="복사한_access_토큰"
```

---

### 로그인

```bash
curl -X POST http://localhost:8000/api/users/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"test1234!"}'
```

---

### 프로필 조회

```bash
curl http://localhost:8000/api/users/profile/ \
  -H "Authorization: Bearer $TOKEN"
```

---

### 관심분야 수정

```bash
curl -X PUT http://localhost:8000/api/users/profile/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"interests":["IT/기술","경제","스포츠"]}'
```

---

### 클릭 이벤트 전송

```bash
curl -X POST http://localhost:8000/api/users/clicks/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"theme_name":"IT/기술"}'
```

터미널 2(Kafka 컨슈머)에서 아래 출력이 나오면 정상입니다:
```
[처리] user_id=1 theme=IT/기술
```

---

### 클릭 로그 조회

```bash
curl http://localhost:8000/api/users/clicks/logs/ \
  -H "Authorization: Bearer $TOKEN"
```

---

## DB 확인

```bash
# 유저 확인
docker exec -it postgres psql -U ssafyuser -d stock -c "SELECT id, username, email FROM auth_user;"

# 관심분야 확인
docker exec -it postgres psql -U ssafyuser -d stock -c "SELECT * FROM users_userinterest;"

# 클릭 로그 확인
docker exec -it postgres psql -U ssafyuser -d stock -c "SELECT * FROM users_userclicklog;"
```

---

## API 엔드포인트 정리

| 메서드 | URL | 기능 | 인증 |
|--------|-----|------|------|
| POST | `/api/users/register/` | 회원가입 + 관심분야 설정 | 불필요 |
| POST | `/api/users/login/` | 로그인 → JWT 발급 | 불필요 |
| POST | `/api/users/token/refresh/` | access 토큰 재발급 | 불필요 |
| GET | `/api/users/profile/` | 내 정보 + 관심분야 조회 | Bearer |
| PUT | `/api/users/profile/` | 관심분야 수정 | Bearer |
| POST | `/api/users/clicks/` | 클릭 이벤트 전송 | Bearer |
| GET | `/api/users/clicks/logs/` | 클릭 로그 조회 | Bearer |
