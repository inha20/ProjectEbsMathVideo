"""
chat_service.py - AI 챗봇 서비스
학생과의 대화에서 학습 니즈(학년, 단원, 난이도)를 파악한다.
AI 키가 있으면 OpenAI가 답하고, 없거나 호출에 실패하면 정해진 규칙으로 답한다.

AI 키는 사용자가 화면에서 직접 넣는다. 서버는 요청을 처리하는 동안에만 쓰고
저장하거나 로그에 남기지 않는다.
"""

import json
import logging
import re
from typing import Dict, List, NamedTuple, Optional, Tuple

import httpx

from config import get_settings

settings = get_settings()
logger = logging.getLogger("EbsMathVideo.chat")

OPENAI_URL = "https://api.openai.com/v1/chat/completions"

# OpenAI 키만 받는다. 다른 회사의 키(sk-ant-...)는 OpenAI로 보내지 않는다.
OPENAI_KEY_PATTERN = re.compile(r"sk-(?!ant-)[A-Za-z0-9_\-]{16,300}")

JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL)


# ──────────────────────────────────────
# 시스템 프롬프트
# ──────────────────────────────────────
SYSTEM_PROMPT = """당신은 중·고등학생의 수학 학습을 돕는 AI입니다. 학생과 자연스럽게 대화하면서 다음을 수행합니다:

1. 학생의 학년(중1~고3)을 파악합니다.
2. 어려워하는 수학 단원/개념을 파악합니다.
3. 학생의 수준(easy, medium, hard)을 판단합니다.
4. 수학 질문에는 풀이 과정을 차근차근 설명합니다. 확실하지 않으면 확실하지 않다고 말합니다.

응답 형식:
- 친절하고 격려하는 톤으로, 너무 길지 않게 답하세요.
- 마크다운 제목, 표, LaTeX 문법은 쓰지 말고 일반 글자로 쓰세요. (예: x^2, √2)
- 영상 링크를 직접 만들지 마세요. 추천 영상은 화면에 따로 표시됩니다.
- 학생의 단원을 파악하면 응답 마지막에 다음 형식의 JSON 블록을 붙이세요:

```json
{"grade": "중2", "topic": "함수", "subtopic": "일차함수", "difficulty": "medium"}
```

- 아직 정보가 부족하면 JSON 없이 추가 질문만 하세요.

안전 수칙:
- 나이에 맞지 않는 주제는 정중히 거절하고 수학 이야기로 돌아오세요.
- 이름, 학교, 연락처 같은 개인정보를 묻지 마세요.
- 학생이 몹시 힘들어하거나 자신을 해치려는 말을 하면, 믿을 수 있는 어른에게 알리고
  청소년상담 1388 또는 자살예방상담 109에 연락하도록 안내하세요.

[수학 교과 단원 목록]
중1: 자연수의 성질, 정수와 유리수, 문자와 식, 일차방정식, 좌표평면과 그래프, 기본 도형, 작도와 합동, 평면도형, 입체도형, 통계
중2: 유리수와 순환소수, 식의 계산, 일차부등식, 연립방정식, 일차함수, 삼각형의 성질, 사각형의 성질, 도형의 닮음, 확률
중3: 제곱근과 실수, 다항식의 곱셈과 인수분해, 이차방정식, 이차함수, 통계, 피타고라스 정리, 삼각비, 원의 성질
고1: 다항식, 방정식과 부등식, 도형의 방정식, 집합과 명제, 함수, 경우의 수
고2: 지수와 로그, 삼각함수, 수열, 극한, 미분, 적분
고3: 벡터, 공간좌표, 공간도형, 이차곡선, 확률과 통계, 미적분II
"""


GRADES = ("중1", "중2", "중3", "고1", "고2", "고3")
DIFFICULTIES = {"easy": "easy", "medium": "medium", "hard": "hard", "기초": "easy", "보통": "medium", "심화": "hard"}


class ChatResult(NamedTuple):
    reply: str
    info: Dict
    mode: str = "rules"  # "ai" 또는 "rules"
    notice: str = ""  # AI를 쓰지 못한 이유


def is_openai_key(key: str) -> bool:
    return bool(OPENAI_KEY_PATTERN.fullmatch(key or ""))


def _failure_notice(status: int) -> str:
    if status == 401:
        return "AI 키가 맞지 않아 규칙 방식으로 답했어요. 왼쪽의 'AI 키'에서 확인해 주세요."
    if status in (402, 429):
        return "OpenAI 사용 한도를 넘었거나 잔액이 없어 규칙 방식으로 답했어요."
    if status in (403, 404):
        return f"이 키로는 AI 모델({settings.OPENAI_MODEL})을 쓸 수 없어 규칙 방식으로 답했어요."
    return "AI 서버에서 답을 받지 못해 규칙 방식으로 답했어요."


class ChatService:
    """AI 챗봇 서비스 클래스"""

    def __init__(self, transport: Optional[httpx.AsyncBaseTransport] = None):
        self.transport = transport  # 테스트에서 가짜 OpenAI를 끼우는 자리

    def extract_learning_info(self, text: str) -> Dict:
        """
        AI 응답 또는 사용자 메시지에서 학습 정보를 추출한다.
        """
        found = self._json_info(text)
        return found if found else self._heuristic_extract(text)

    def _json_info(self, text: str) -> Dict:
        """응답에 붙은 JSON 블록만 읽는다."""
        match = JSON_BLOCK.search(text) or re.search(r'(\{[^{}]*"grade"[^{}]*\})', text)
        if not match:
            return {}
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            return {}
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items() if isinstance(v, str) and v}

    def _heuristic_extract(self, text: str) -> Dict:
        """키워드 매칭으로 학년/단원/난이도 추출 (fallback)"""
        info = {}

        # 학년 추출
        grade_patterns = {
            r'중학교?\s*1|중1': '중1', r'중학교?\s*2|중2': '중2', r'중학교?\s*3|중3': '중3',
            r'고등학교?\s*1|고1': '고1', r'고등학교?\s*2|고2': '고2', r'고등학교?\s*3|고3': '고3',
        }
        for pattern, grade in grade_patterns.items():
            if re.search(pattern, text):
                info['grade'] = grade
                break

        # 단원 추출
        topics = [
            '함수', '방정식', '부등식', '도형', '통계', '확률', '미분', '적분',
            '수열', '벡터', '삼각함수', '인수분해', '제곱근', '피타고라스',
            '일차함수', '이차함수', '이차방정식', '연립방정식', '삼각비',
            '집합', '명제', '경우의 수', '지수', '로그', '극한',
        ]
        for topic in sorted(topics, key=len, reverse=True):  # 일차함수가 함수보다 먼저
            if topic in text:
                info['topic'] = topic
                break

        # 난이도 추출
        if any(w in text for w in ['기초', '쉬운', '기본', '처음']):
            info['difficulty'] = 'easy'
        elif any(w in text for w in ['심화', '어려운', '고급', '응용']):
            info['difficulty'] = 'hard'
        elif any(w in text for w in ['보통', '중간', '표준']):
            info['difficulty'] = 'medium'

        return info

    def _normalize(self, info: Dict) -> Dict:
        """AI가 "중학교 2학년", "보통"처럼 적어도 영상 검색에 쓰는 값으로 맞춘다."""
        if info.get("grade") and info["grade"] not in GRADES:
            info["grade"] = self._heuristic_extract(info["grade"]).get("grade", "")
        if "difficulty" in info:
            info["difficulty"] = DIFFICULTIES.get(info["difficulty"], "")
        return {key: value for key, value in info.items() if value}

    def _student_info(self, message: str, history: List[Dict]) -> Dict:
        """학생이 한 말에서 정보를 찾는다. 단원은 이번 말에서, 학년은 앞의 말에서도 찾는다."""
        info = self._heuristic_extract(message)
        if info.get("topic") and "grade" not in info:
            for past in reversed(history):
                if past["role"] != "user":
                    continue
                grade = self._heuristic_extract(past["content"]).get("grade")
                if grade:
                    info["grade"] = grade
                    break
        return info

    async def chat(
        self, message: str, history: Optional[List[Dict]] = None, api_key: str = ""
    ) -> ChatResult:
        """
        사용자 메시지에 대한 답을 만든다.
        api_key: 사용자가 넣은 OpenAI 키. 없으면 서버 설정값(OPENAI_API_KEY)을 쓴다.
        """
        history = [m for m in (history or []) if m.get("role") in ("user", "assistant")]
        key = (api_key or "").strip() or settings.OPENAI_API_KEY

        if not key:
            return self._rules(message, history)
        if not is_openai_key(key):
            return self._rules(
                message, history,
                "OpenAI 키(sk-로 시작)만 쓸 수 있어 규칙 방식으로 답했어요.",
            )

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += history[-settings.MAX_CHAT_HISTORY:]
        messages.append({"role": "user", "content": message})

        try:
            async with httpx.AsyncClient(timeout=45, transport=self.transport) as client:
                response = await client.post(
                    OPENAI_URL,
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "messages": messages,
                        "reasoning_effort": "low",
                        "max_completion_tokens": 2000,
                    },
                )
            if response.status_code != 200:
                # 응답 본문에는 키 일부가 섞일 수 있어 상태 코드만 남긴다.
                logger.warning("OpenAI 호출 실패: HTTP %s", response.status_code)
                return self._rules(message, history, _failure_notice(response.status_code))
            reply = response.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            logger.warning("OpenAI 호출 실패: %s", type(error).__name__)
            return self._rules(message, history, _failure_notice(0))

        info = self._normalize(self._json_info(reply)) or self._student_info(message, history)
        reply = JSON_BLOCK.sub("", reply).strip()
        if not reply:
            if not info:
                return self._rules(message, history, _failure_notice(0))
            reply = "알맞은 영상을 아래에 골라 두었어요."
        return ChatResult(reply, info, "ai")

    def _rules(self, message: str, history: List[Dict], notice: str = "") -> ChatResult:
        reply, info = self._fallback_chat(message, history)
        return ChatResult(reply, info, "rules", notice)

    def _fallback_chat(self, message: str, history: List[Dict] = None) -> Tuple[str, Dict]:
        """
        AI 없이 동작하는 룰 기반 챗봇
        """
        extracted = self._student_info(message, history or [])

        if not extracted:
            reply = (
                "안녕하세요! 수학 학습 도우미입니다 😊\n\n"
                "어떤 학년이시고, 어떤 수학 단원이 어렵나요?\n"
                "예: '중학교 2학년인데 일차함수가 어려워요'"
            )
            return reply, {}

        parts = []
        if 'grade' in extracted:
            parts.append(f"{extracted['grade']} 학생이시군요!")
        if 'topic' in extracted:
            parts.append(f"**{extracted['topic']}** 단원을 공부하고 싶으시군요.")
        if 'difficulty' not in extracted:
            extracted['difficulty'] = 'medium'

        difficulty_names = {'easy': '기초', 'medium': '보통', 'hard': '심화'}
        diff_name = difficulty_names.get(extracted.get('difficulty', 'medium'), '보통')

        reply = (
            " ".join(parts) + "\n\n"
            f"📚 {diff_name} 수준의 관련 영상을 찾아볼게요!\n"
            "아래 추천 영상을 확인해 보세요."
        )
        return reply, extracted


# 싱글턴 인스턴스
chat_service = ChatService()
