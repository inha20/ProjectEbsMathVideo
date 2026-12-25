# ProjectEbsMathVideo

## 📐 EBS 수학 영상 학습 추천 시스템

학생과 AI의 대화를 통해 학생에게 필요한 **유튜브 영상 링크**와 **EBS 영상 링크**를 불러오는 프로그램입니다.
**유튜브 재생목록 만들기**와 **EBS 강좌 추천** 기능을 제공합니다.

---

## 🔗 바로 써보기

**https://inha20.github.io/ProjectEbsMathVideo/**

이메일로 계정을 만들고 로그인하면 사용할 수 있습니다. 본인 OpenAI 키를 넣으면 AI가 답하고, 없으면 정해진 규칙으로 답합니다. 강의 목록은 교육과정에 맞춘 예시라서, 누르면 유튜브 검색 결과가 열립니다. 접속이 없으면 서버가 꺼지므로, 위 주소는 대기 화면에서 서버를 깨운 뒤(보통 30초) 앱으로 넘겨 줍니다. 학생 크레딧으로 운영해서 예고 없이 중단될 수 있습니다. 배포 방법은 [ProjectWeatherCloth1의 Azure Container Apps 안내](https://github.com/inha20/ProjectWeatherCloth1#azure-container-apps)를 보세요.

---

## ✨ 주요 기능

| 기능 | 설명 |
|---|---|
| 🤖 **AI 학습 도우미** | 대화에서 학년/단원/난이도를 파악해 영상 추천. 내 OpenAI 키를 넣으면 AI가 답함 |
| 🔍 **통합 영상 검색** | EBS + YouTube에서 수학 강의를 학년/난이도별로 검색 |
| 📋 **재생목록 관리** | 개인 재생목록 생성/편집/삭제 (CRUD) |
| 📊 **학습 대시보드** | 열어본 영상, '이해했어요/애매해요/어려워요' 표시로 더 연습할 단원 분석 |
| 🎯 **추천 엔진** | Rule-based + Score-based 하이브리드 추천 |
| 📌 **이어보기** | 시청 위치 저장 API (화면에는 아직 없음) |

---

## ⚙️ 기술 스택

| 영역 | 기술 |
|---|---|
| Backend | Python 3.11+ / FastAPI / SQLAlchemy |
| Frontend | HTML5 + CSS3 + Vanilla JavaScript |
| Database | SQLite (dev) → PostgreSQL (prod) |
| AI | OpenAI (기본 모델 `gpt-6-luna`), 키는 사용자가 화면에서 입력 |
| Video API | YouTube Data API v3 |
| Auth | JWT (python-jose + bcrypt) |

---

## 🚀 실행 방법

### 1. 의존성 설치
```bash
pip install -r requirements.txt
```

### 2. 환경 변수 설정
```bash
cp .env.example .env
# 필요하면 .env 파일을 고치세요 (API 키는 없어도 됩니다)
```

> API 키가 없어도 동작합니다. 챗봇은 정해진 규칙으로 답하고, 영상은 유튜브 검색 결과로 연결합니다.

### AI 키 (선택)
로그인·가입 창이나 왼쪽의 **AI 키** 버튼에 본인 OpenAI 키(`sk-...`)를 넣으면 AI가 답합니다.
- 키는 그 브라우저에만 저장합니다. '이 컴퓨터에 기억하기'를 끄면 탭을 닫을 때 지워집니다.
- 질문을 보낼 때만 서버를 거쳐 OpenAI로 전달하며, 서버는 키를 저장하거나 로그에 남기지 않습니다.
- 쓴 만큼 키 주인의 OpenAI 계정에 요금이 청구됩니다 (선불 크레딧 필요).
- 중·고등학생 대상이라 시스템 안내문에 안전 수칙을 넣었습니다. 만 14세 미만은 보호자와 함께 쓰세요.
- Gemini API는 18세 미만이 쓸 수 있는 서비스에서의 사용을 약관으로 금지해 지원하지 않습니다.

### 3. 서버 실행
```bash
python main.py
```

### 4. 접속
- **웹 UI**: http://localhost:8000
- **API 문서 (Swagger)**: http://localhost:8000/docs

---

## 📁 프로젝트 구조

```
ProjectEbsMathVideo/
├── main.py                  # FastAPI 앱 진입점
├── config.py                # 환경 변수 설정
├── database.py              # DB 엔진/세션
├── models.py                # ORM 모델 (User, Video, Progress, Playlist)
├── schemas.py               # Pydantic 스키마
├── services/
│   ├── chat_service.py      # AI 챗봇 (OpenAI + 규칙)
│   ├── video_service.py     # 화면의 영상을 DB에 연결
│   ├── youtube_service.py   # YouTube API 연동
│   ├── ebs_service.py       # EBS 영상 데이터 관리
│   ├── recommendation_service.py  # 추천 엔진
│   └── playlist_service.py  # 재생목록 CRUD
├── routers/
│   ├── chat.py              # /api/chat 엔드포인트
│   ├── videos.py            # /api/videos 엔드포인트
│   ├── playlists.py         # /api/playlists 엔드포인트
│   └── users.py             # /api/users 엔드포인트
├── templates/
│   └── index.html           # 메인 페이지
├── static/
│   ├── css/style.css        # 프리미엄 다크 테마
│   └── js/                  # app.js(화면), auth.js(로그인), aikey.js(AI 키)
├── data/
│   └── ebs_math_videos.json # EBS 영상 시드 데이터
├── tests/
│   └── test_*.py            # 추천·AI 채팅·영상 기능 테스트
├── docs/
│   ├── analysis.md          # 프로젝트 분석 보고서 (11개 섹션)
│   ├── architecture.md      # 시스템 아키텍처
│   └── api_docs.md          # REST API 명세
└── requirements.txt
```

---

## 🏗️ 시스템 아키텍처

```
[Client: HTML/CSS/JS] → [FastAPI Server] → [SQLite DB]
                                        → [OpenAI API]
                                        → [YouTube Data API]
```

### 추천 엔진 흐름
```
학생 채팅 → AI가 학년/단원/난이도 추출
          → Rule-based: EBS 필터링 + YouTube 검색
          → Score-based: 퀴즈 점수 기반 취약 단원 보강
          → 추천 사유와 함께 결과 반환
```

---

## 📖 문서

- [프로젝트 분석 보고서](docs/analysis.md) — 11개 섹션 분석 + 면접 Q&A 10개
- [시스템 아키텍처](docs/architecture.md) — 전체 구조도
- [REST API 명세](docs/api_docs.md) — 엔드포인트 목록

---

## 🧪 테스트

```bash
python -m pytest tests/ -v
```

---

## 📄 라이선스

MIT License

## 컨테이너·쿠버네티스 배포

### Docker Compose
```bash
export JWT_SECRET_KEY=<긴 임의 문자열>
docker compose up -d --build
```
접속: http://localhost:8000

### Kubernetes (minikube) + Argo CD
> **이미지 공개 설정:** ghcr.io에 처음 게시한 패키지는 기본이 비공개라서 그대로 두면 Pod가 `ImagePullBackOff`가 됩니다.
> GitHub 프로필 → Packages → `ebsmathvideo` → Package settings → Change visibility → **Public** 으로 바꾼 뒤 배포하세요.

```bash
kubectl create namespace ebsmathvideo
kubectl create secret generic ebsmathvideo-secret -n ebsmathvideo --from-literal=JWT_SECRET_KEY=<긴 임의 문자열>
kubectl apply -f argocd-application.yaml   # Argo CD 설치 후
```
Argo CD 없이 올리려면 `kubectl apply -n ebsmathvideo -f k8s/`.

새 버전 배포: PR 머지 → Actions가 `ghcr.io/inha20/ebsmathvideo:<커밋 해시>` 게시 → `k8s/`의 이미지 태그를 바꾸는 PR 머지 → Argo CD 반영.

## 오라클 DB · Firebase 로그인 (선택)

설정하지 않으면 위의 방식 그대로 동작합니다. **아래 값은 저장소에 커밋하지 마세요.**

### 오라클 Autonomous Database
콘솔에서 DB를 만들고 앱 전용 사용자를 만든 뒤(`ADMIN` 계정은 쓰지 않기), TLS 접속 문자열을 사용합니다.

```bash
kubectl create secret generic oracle-secret -n ebsmathvideo \
  --from-literal=ORACLE_DSN='<TLS 접속 문자열>' \
  --from-literal=ORACLE_USER='<사용자>' \
  --from-literal=ORACLE_PASSWORD='<비밀번호>'
```
지갑(mTLS)을 쓰려면 지갑 폴더를 마운트하고 `ORACLE_WALLET_DIR`, `ORACLE_WALLET_PASSWORD`를 추가합니다.

### 용량 차단
앱 사용자의 테이블·인덱스 사용량이 `DB_QUOTA_GB`(기본 20)의 `DB_BLOCK_PERCENT`(기본 90)% 이상이면 503으로 접속을 막습니다.
- 60초마다 확인하며, 상태 확인 주소는 막지 않습니다.
- PostgreSQL에서도 동작하며, 이때는 데이터베이스 전체 크기를 셉니다.
- 오라클에서는 DB 전체가 아니라 이 사용자의 사용량입니다. 두 앱이 DB 하나를 나눠 쓰면 한도를 나눠 설정하세요.
- 요금을 막는 기능은 아닙니다.

### Firebase 로그인
Firebase 콘솔에서 Authentication의 **이메일/비밀번호**를 켠 뒤 설정합니다.

```bash
kubectl create configmap firebase-config -n ebsmathvideo \
  --from-literal=FIREBASE_PROJECT_ID='<프로젝트 ID>' \
  --from-literal=FIREBASE_WEB_API_KEY='<웹 API 키>'
```
외부에 공개할 때는 HTTPS를 먼저 적용하세요.

설정을 바꾼 뒤에는 `kubectl rollout restart deploy -n ebsmathvideo`를 실행합니다.
