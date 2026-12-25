"""
routers/playlists.py - 재생목록 API 라우터
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from schemas import PlaylistCreate, PlaylistAddVideo, PlaylistResponse, PlaylistDetailResponse, VideoResponse
from services.playlist_service import playlist_service
from services.video_service import get_or_create_video
from database import get_db
from core.auth import current_user
from models import User, Video, PlaylistVideo

router = APIRouter(prefix="/api/playlists", tags=["재생목록"])


@router.post("/", response_model=PlaylistResponse)
async def create_playlist(
    data: PlaylistCreate, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    """새 재생목록 생성"""
    playlist = playlist_service.create_playlist(
        db, user_id=user.id, name=data.name, description=data.description
    )
    video_count = playlist_service.get_playlist_video_count(db, playlist.id)
    return PlaylistResponse(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        is_public=playlist.is_public,
        video_count=video_count,
        created_at=playlist.created_at,
    )


@router.get("/", response_model=List[PlaylistResponse])
async def get_playlists(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """내 재생목록 전체 조회"""
    playlists = playlist_service.get_user_playlists(db, user_id=user.id)
    result = []
    for p in playlists:
        video_count = playlist_service.get_playlist_video_count(db, p.id)
        result.append(PlaylistResponse(
            id=p.id,
            name=p.name,
            description=p.description,
            is_public=p.is_public,
            video_count=video_count,
            created_at=p.created_at,
        ))
    return result


@router.get("/{playlist_id}")
async def get_playlist_detail(playlist_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """재생목록 상세 조회 (영상 목록 포함)"""
    playlist = playlist_service.get_playlist_detail(db, playlist_id, user_id=user.id)
    if not playlist:
        raise HTTPException(status_code=404, detail="재생목록을 찾을 수 없습니다")

    videos = []
    for pv in playlist.playlist_videos:
        v = pv.video
        if v:
            videos.append({
                "id": v.id,
                "title": v.title,
                "url": v.url,
                "source": v.source,
                "topic": v.topic,
                "subtopic": v.subtopic,
                "grade": v.grade,
                "difficulty": v.difficulty,
                "duration_seconds": v.duration_seconds,
                "position": pv.position,
            })

    return {
        "id": playlist.id,
        "name": playlist.name,
        "description": playlist.description,
        "videos": videos,
    }


@router.post("/{playlist_id}/videos")
async def add_video_to_playlist(
    playlist_id: int, data: PlaylistAddVideo, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    """재생목록에 영상 추가"""
    if not playlist_service.get_playlist_detail(db, playlist_id, user_id=user.id):
        raise HTTPException(status_code=404, detail="재생목록을 찾을 수 없습니다")
    if data.video:
        video_id = get_or_create_video(db, data.video).id
    elif data.video_id and db.get(Video, data.video_id):
        video_id = data.video_id
    else:
        raise HTTPException(status_code=404, detail="영상을 찾을 수 없습니다")

    url = db.get(Video, video_id).url
    if db.query(PlaylistVideo).join(Video, PlaylistVideo.video_id == Video.id).filter(
        PlaylistVideo.playlist_id == playlist_id, Video.url == url
    ).first():
        return {"message": "이미 들어 있는 영상입니다", "added": False}
    pv = playlist_service.add_video_to_playlist(db, playlist_id, video_id, data.position)
    return {"message": "영상이 추가되었습니다", "added": True, "position": pv.position}


@router.delete("/{playlist_id}/videos/{video_id}")
async def remove_video_from_playlist(
    playlist_id: int, video_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    """재생목록에서 영상 제거"""
    if not playlist_service.get_playlist_detail(db, playlist_id, user_id=user.id):
        raise HTTPException(status_code=404, detail="재생목록을 찾을 수 없습니다")
    success = playlist_service.remove_video_from_playlist(db, playlist_id, video_id)
    if not success:
        raise HTTPException(status_code=404, detail="영상을 찾을 수 없습니다")
    return {"message": "영상이 제거되었습니다"}


@router.delete("/{playlist_id}")
async def delete_playlist(playlist_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """재생목록 삭제"""
    success = playlist_service.delete_playlist(db, playlist_id, user_id=user.id)
    if not success:
        raise HTTPException(status_code=404, detail="재생목록을 찾을 수 없습니다")
    return {"message": "재생목록이 삭제되었습니다"}
