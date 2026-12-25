"""
youtube_service.py - YouTube Data API 연동 서비스
수학 교육 영상 검색 및 메타데이터 수집
"""

from typing import List, Dict, Optional
from config import get_settings
from services.ebs_service import youtube_search_url

settings = get_settings()


class YouTubeService:
    """YouTube Data API v3 기반 영상 검색 서비스"""

    def __init__(self):
        self._youtube = None

    @property
    def youtube(self):
        """YouTube API 클라이언트 (lazy init)"""
        if self._youtube is None and settings.YOUTUBE_API_KEY:
            from googleapiclient.discovery import build
            self._youtube = build("youtube", "v3", developerKey=settings.YOUTUBE_API_KEY)
        return self._youtube

    def _parse_duration(self, iso_duration: str) -> int:
        """ISO 8601 duration → 초 변환 (PT1H2M3S → 3723)"""
        import re
        match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', iso_duration or '')
        if not match:
            return 0
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        seconds = int(match.group(3) or 0)
        return hours * 3600 + minutes * 60 + seconds

    async def search_videos(
        self,
        query: str,
        grade: Optional[str] = None,
        topic: Optional[str] = None,
        max_results: int = 10,
        difficulty: Optional[str] = None,
    ) -> List[Dict]:
        """
        YouTube에서 수학 관련 영상을 검색한다.
        - query: 검색어
        - grade: 학년 (검색어에 추가)
        - topic: 단원 (검색어에 추가)
        """
        if not self.youtube:
            return self._search_links(query, grade, topic, difficulty)[:max_results]

        # 검색어 조합
        search_query = f"수학 {query}"
        if grade:
            search_query = f"{grade} {search_query}"
        if topic:
            search_query = f"{search_query} {topic}"
        search_query += " 강의"
        # 고른 난이도는 검색어에 넣고, 결과에도 그 난이도를 붙인다
        search_query += {"easy": " 기초 개념", "hard": " 심화"}.get(difficulty, "")

        try:
            # 검색 요청
            search_response = self.youtube.search().list(
                q=search_query,
                part="snippet",
                type="video",
                maxResults=max_results,
                order="relevance",
                videoCategoryId="27",  # Education
                relevanceLanguage="ko",
                regionCode="KR",
            ).execute()

            if not search_response.get("items"):
                return []

            # 영상 ID 수집
            video_ids = [item["id"]["videoId"] for item in search_response["items"]]

            # 상세 정보 조회 (재생시간, 조회수)
            videos_response = self.youtube.videos().list(
                part="contentDetails,statistics,snippet",
                id=",".join(video_ids),
            ).execute()

            results = []
            for item in videos_response.get("items", []):
                snippet = item["snippet"]
                stats = item.get("statistics", {})
                content = item.get("contentDetails", {})

                results.append({
                    "title": snippet["title"],
                    "url": f"https://www.youtube.com/watch?v={item['id']}",
                    "thumbnail_url": snippet["thumbnails"].get("medium", {}).get("url", ""),
                    "source": "youtube",
                    "channel_name": snippet["channelTitle"],
                    "description": snippet.get("description", "")[:200],
                    "duration_seconds": self._parse_duration(content.get("duration", "")),
                    "view_count": int(stats.get("viewCount", 0)),
                    "topic": topic or query or "수학",
                    "grade": grade or "",
                    "difficulty": difficulty or "medium",
                })

            return results

        except Exception as e:
            print(f"[YouTubeService] API 오류: {e}")
            return self._search_links(query, grade, topic, difficulty)[:max_results]

    def _search_links(
        self, query: str, grade: Optional[str] = None, topic: Optional[str] = None,
        difficulty: Optional[str] = None,
    ) -> List[Dict]:
        """
        API 키가 없거나 호출에 실패하면, 가짜 영상을 만들지 않고 유튜브 검색 결과로 가는 링크를 준다.
        """
        words = [w for w in (grade, "수학", topic, query) if w]
        base = " ".join(dict.fromkeys(words))[:80]
        # 주소가 500자를 넘으면 재생목록에 담지 못하므로 긴 검색어는 잘라 둔다
        while len(youtube_search_url(f"{base} 개념 강의")) > 500:
            base = base[:-1]
        variants = [("개념 강의", "easy"), ("문제 풀이", "medium"), ("심화 문제", "hard")]
        return [
            {
                "title": f"유튜브에서 찾기: {base} {label}",
                "url": youtube_search_url(f"{base} {label}"),
                "thumbnail_url": "",
                "source": "youtube",
                "channel_name": "유튜브 검색",
                "description": "유튜브 검색 결과 화면을 엽니다.",
                "duration_seconds": 0,
                "view_count": 0,
                "topic": topic or query or "수학",
                "grade": grade or "",
                "difficulty": level,
            }
            for label, level in variants
            if difficulty in (None, "", level)
        ]


# 싱글턴 인스턴스
youtube_service = YouTubeService()
