"""
video_service.py - 화면에 보인 영상을 DB의 영상과 연결
검색·추천 결과는 DB에 없는 것도 있어서, 재생목록이나 학습 기록에 남길 때 저장한다.
"""

from sqlalchemy.orm import Session

from models import Video


def get_or_create_video(db: Session, ref) -> Video:
    """
    주소와 보이는 글자(제목·단원)가 모두 같은 영상이 있으면 그것을, 없으면 새로 만든다.
    주소만 보고 다시 쓰면, 한 사용자가 먼저 적어 둔 제목이 다른 학생에게 보일 수 있다.
    ref: schemas.VideoRef
    """
    topic = ref.topic or "수학"
    video = db.query(Video).filter(
        Video.url == ref.url, Video.title == ref.title,
        Video.topic == topic, Video.subtopic == ref.subtopic,
    ).first()
    if video:
        return video
    video = Video(
        title=ref.title,
        url=ref.url,
        source=ref.source,
        topic=topic,
        subtopic=ref.subtopic,
        grade=ref.grade,
        difficulty=ref.difficulty,
        duration_seconds=ref.duration_seconds,
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return video
