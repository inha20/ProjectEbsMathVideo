/**
 * app.js - 프론트엔드 애플리케이션 로직
 * EBS 수학 영상 학습 추천 시스템
 */

// ──────────────────────────────────────
// API 헬퍼
// ──────────────────────────────────────
const API = {
    async request(url, options = {}) {
        const headers = { ...(options.headers || {}), ...(await authHeader()) };
        const res = await fetch(url, { ...options, headers });
        if (res.status === 401) showLogin();
        if (res.status === 503) alert((await res.clone().json()).detail);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
    },
    post(url, data, headers = {}) {
        return this.request(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...headers },
            body: JSON.stringify(data),
        });
    },
    get(url) {
        return this.request(url);
    },
    delete(url) {
        return this.request(url, { method: 'DELETE' });
    },
};

// ──────────────────────────────────────
// 상태 관리
// ──────────────────────────────────────
const state = {
    chatHistory: [],
    currentView: 'chat',
};

// 화면에 그린 영상들. 카드에는 번호(data-video)만 적고 내용은 여기서 찾는다.
const videoStore = [];

function keepVideo(video) {
    videoStore.push(video);
    return videoStore.length - 1;
}

// ──────────────────────────────────────
// 네비게이션
// ──────────────────────────────────────
document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        const view = btn.dataset.view;
        switchView(view);
    });
});

function switchView(viewName) {
    // 버튼 활성화
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.querySelector(`[data-view="${viewName}"]`).classList.add('active');

    // 뷰 전환
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.getElementById(`view-${viewName}`).classList.add('active');

    state.currentView = viewName;

    // 뷰별 데이터 로드
    if (viewName === 'playlists') loadPlaylists();
    if (viewName === 'dashboard') loadDashboard();
}

// ──────────────────────────────────────
// 채팅 기능
// ──────────────────────────────────────
const chatInput = document.getElementById('chat-input');
const chatSendBtn = document.getElementById('chat-send-btn');
const chatMessages = document.getElementById('chat-messages');

chatSendBtn.addEventListener('click', sendMessage);
chatInput.addEventListener('keydown', e => {
    // 한글을 조합하는 중에 누른 Enter는 보내지 않는다.
    if (e.key === 'Enter' && !e.isComposing) sendMessage();
});

async function sendMessage() {
    const message = chatInput.value.trim();
    if (!message || chatInput.disabled) return;

    // 사용자 메시지 표시
    appendMessage('user', message);
    chatInput.value = '';
    chatInput.disabled = true;
    chatSendBtn.disabled = true;

    // 로딩 표시
    const loadingId = appendLoading();

    try {
        // API 호출 (AI 키가 있으면 함께 보낸다)
        await authReady;
        const key = getAiKey();
        const response = await API.post('/api/chat/', {
            message: message,
            history: state.chatHistory.slice(-10),
        }, key ? { 'X-OpenAI-Key': key } : {});

        removeLoading(loadingId);

        // 봇 응답 표시
        appendBotMessage(response);

        // 대화 이력 업데이트
        state.chatHistory.push({ role: 'user', content: message });
        state.chatHistory.push({ role: 'assistant', content: response.reply.slice(0, 8000) });

    } catch (err) {
        removeLoading(loadingId);
        appendMessage('bot', '죄송합니다. 오류가 발생했습니다. 다시 시도해주세요.');
    }

    chatInput.disabled = false;
    chatSendBtn.disabled = false;
    chatInput.focus();
}

function appendMessage(role, content) {
    const div = document.createElement('div');
    div.className = `message ${role}`;

    const avatar = role === 'user' ? '👤' : '🤖';
    div.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">
            <p>${escapeHtml(content)}</p>
        </div>
    `;

    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function appendBotMessage({ reply, recommended_videos: videos, mode, notice }) {
    const div = document.createElement('div');
    div.className = 'message bot';

    let cleanReply = escapeHtml(reply.trim());
    // 줄바꿈 → <br>
    cleanReply = cleanReply.replace(/\n/g, '<br>');
    // **bold** 처리
    cleanReply = cleanReply.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');

    let videosHtml = '';
    if (videos && videos.length > 0) {
        videosHtml = `
            <div class="recommended-videos">
                <p style="font-weight:600; margin-top:8px;">📺 추천 영상:</p>
                ${videos.map(v => `
                    <div class="rec-video-card" data-video="${keepVideo(v)}">
                        <div class="rec-video-title">${escapeHtml(v.title)}</div>
                        <div class="rec-video-meta">
                            <span>${v.source === 'ebs' ? '📗 EBS' : '▶️ YouTube'}</span>
                            <span>${getDifficultyLabel(v.difficulty)}</span>
                            <button type="button" class="mini-btn" data-action="add">+ 목록</button>
                        </div>
                        ${v.reason ? `<div class="rec-video-reason">💡 ${escapeHtml(v.reason)}</div>` : ''}
                    </div>
                `).join('')}
            </div>
        `;
    }

    div.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content">
            ${mode === 'ai' ? '<span class="mode-badge">✨ AI 답변</span>' : ''}
            <p>${cleanReply}</p>
            ${notice ? `<p class="notice">${escapeHtml(notice)}</p>` : ''}
            ${videosHtml}
        </div>
    `;

    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function appendLoading() {
    const id = 'loading-' + Date.now();
    const div = document.createElement('div');
    div.className = 'message bot';
    div.id = id;
    div.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content">
            <span class="loading"></span> 생각 중...
        </div>
    `;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return id;
}

function removeLoading(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

// ──────────────────────────────────────
// 영상 검색
// ──────────────────────────────────────
document.getElementById('search-btn').addEventListener('click', searchVideos);
document.getElementById('search-query').addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.isComposing) searchVideos();
});

async function searchVideos() {
    const query = document.getElementById('search-query').value.trim();
    const grade = document.getElementById('filter-grade').value;
    const difficulty = document.getElementById('filter-difficulty').value;
    if (!query && !grade && !difficulty) {
        toast('검색어를 입력하거나 학년·난이도를 골라 주세요.');
        document.getElementById('search-query').focus();
        return;
    }

    const grid = document.getElementById('search-results');
    grid.innerHTML = '<div class="empty-state"><span class="loading"></span><p>검색 중...</p></div>';

    try {
        const response = await API.post('/api/videos/search', {
            query: query,
            grade: grade || null,
            difficulty: difficulty || null,
            source: document.getElementById('filter-source').value || 'all',
            max_results: 12,
        });

        if (response.results && response.results.length > 0) {
            grid.innerHTML = response.results.map(v => createVideoCard(v)).join('');
        } else {
            grid.innerHTML = '<div class="empty-state"><span class="empty-icon">🔍</span><p>검색 결과가 없습니다</p></div>';
        }
    } catch (err) {
        grid.innerHTML = '<div class="empty-state"><span class="empty-icon">⚠️</span><p>검색 중 오류가 발생했습니다</p></div>';
    }
}

function createVideoCard(video) {
    const sourceClass = video.source === 'ebs' ? 'source-ebs' : 'source-youtube';
    const sourceLabel = video.source === 'ebs' ? 'EBS' : 'YouTube';
    const diffClass = `diff-${video.difficulty || 'medium'}`;
    const isSearchLink = video.url.includes('search_query=');

    return `
        <div class="video-card" data-video="${keepVideo(video)}">
            <span class="video-card-source ${sourceClass}">${sourceLabel}</span>
            <div class="video-card-title">${escapeHtml(video.title)}</div>
            <div class="video-card-meta">
                <span>📚 ${escapeHtml(video.topic || '')}</span>
                ${video.duration_seconds ? `<span>⏱️ ${formatDuration(video.duration_seconds)}</span>` : ''}
                ${video.grade ? `<span>🎓 ${escapeHtml(video.grade)}</span>` : ''}
            </div>
            <span class="video-card-difficulty ${diffClass}">${getDifficultyLabel(video.difficulty)}</span>
            <div class="video-card-actions">
                <button type="button" data-action="open">${isSearchLink ? '🔎 유튜브에서 찾기' : '▶ 재생'}</button>
                <button type="button" data-action="add">+ 목록에 추가</button>
            </div>
        </div>
    `;
}

// ──────────────────────────────────────
// 영상 카드 공통 동작: 열기, 담기, 이해도 표시
// ──────────────────────────────────────
document.addEventListener('click', e => {
    const card = e.target.closest('[data-video]');
    if (!card) return;
    const video = videoStore[Number(card.dataset.video)];
    const button = e.target.closest('button[data-action]');

    if (!button) {
        if (!e.target.closest('.video-rate')) openVideo(video, card);
        return;
    }
    const action = button.dataset.action;
    if (action === 'open') openVideo(video, card);
    if (action === 'add') addToPlaylist(video);
    if (action === 'rate') rateVideo(video, Number(button.dataset.score), card);
    if (action === 'remove') removeFromPlaylist(button.dataset.playlist, button.dataset.id);
});

// 서버에 보낼 영상 정보
function videoRef(video) {
    return {
        title: (video.title || '영상').slice(0, 200),
        url: video.url,
        source: video.source === 'ebs' ? 'ebs' : 'youtube',
        topic: (video.topic || '').slice(0, 100),
        subtopic: (video.subtopic || '').slice(0, 100),
        grade: (video.grade || '').slice(0, 10),
        difficulty: ['easy', 'medium', 'hard'].includes(video.difficulty) ? video.difficulty : 'medium',
        duration_seconds: Math.min(video.duration_seconds || 0, 86400),
    };
}

function openVideo(video, card) {
    window.open(video.url, '_blank', 'noopener');
    API.post('/api/videos/progress', { video: videoRef(video) }).catch(() => {});

    if (!card.querySelector('.video-rate')) {
        card.insertAdjacentHTML('beforeend', `
            <div class="video-rate">
                <span>보고 나서 알려 주세요</span>
                <button type="button" data-action="rate" data-score="100">이해했어요</button>
                <button type="button" data-action="rate" data-score="60">애매해요</button>
                <button type="button" data-action="rate" data-score="40">어려워요</button>
            </div>`);
    }
}

async function rateVideo(video, score, card) {
    try {
        await API.post('/api/videos/progress', { video: videoRef(video), quiz_score: score, completed: true });
        card.querySelector('.video-rate').textContent = '기록했어요. 학습 현황에 반영됩니다.';
    } catch (err) {
        toast('기록하지 못했어요. 잠시 뒤에 다시 해 주세요.');
    }
}

// ──────────────────────────────────────
// 재생목록
// ──────────────────────────────────────
const modalOverlay = document.getElementById('modal-overlay');
const createPlaylistBtn = document.getElementById('create-playlist-btn');
const modalClose = document.getElementById('modal-close');
const modalCancel = document.getElementById('modal-cancel');
const modalCreate = document.getElementById('modal-create');
const pickOverlay = document.getElementById('pick-overlay');
const detailOverlay = document.getElementById('detail-overlay');

let pendingVideo = null; // 새 재생목록을 만들면 바로 담을 영상

function closeCreateModal() {
    pendingVideo = null;
    modalOverlay.classList.remove('active');
}

createPlaylistBtn.addEventListener('click', () => modalOverlay.classList.add('active'));
modalClose.addEventListener('click', closeCreateModal);
modalCancel.addEventListener('click', closeCreateModal);
modalOverlay.addEventListener('click', e => {
    if (e.target === modalOverlay) closeCreateModal();
});

modalCreate.addEventListener('click', async () => {
    const name = document.getElementById('playlist-name').value.trim();
    if (!name) return;

    const desc = document.getElementById('playlist-desc').value.trim();

    try {
        const created = await API.post('/api/playlists/', { name, description: desc });
        const video = pendingVideo;
        closeCreateModal();
        document.getElementById('playlist-name').value = '';
        document.getElementById('playlist-desc').value = '';
        if (video) await putInPlaylist(created, video);
        loadPlaylists();
    } catch (err) {
        alert('재생목록 생성에 실패했습니다.');
    }
});

async function loadPlaylists() {
    const container = document.getElementById('playlists-container');

    try {
        const playlists = await API.get('/api/playlists/');

        if (playlists && playlists.length > 0) {
            container.innerHTML = playlists.map(p => `
                <div class="playlist-card" onclick="viewPlaylistDetail(${Number(p.id)})">
                    <div class="playlist-card-name">📋 ${escapeHtml(p.name)}</div>
                    <div class="playlist-card-desc">${escapeHtml(p.description || '설명 없음')}</div>
                    <div class="playlist-card-count">
                        <span>📺 ${p.video_count || 0}개 영상</span>
                    </div>
                </div>
            `).join('');
        } else {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">📝</span>
                    <p>아직 재생목록이 없습니다. 새로 만들어 보세요!</p>
                </div>
            `;
        }
    } catch (err) {
        container.innerHTML = '<div class="empty-state"><span class="empty-icon">⚠️</span><p>로드 실패</p></div>';
    }
}

async function viewPlaylistDetail(id) {
    let detail;
    try {
        detail = await API.get(`/api/playlists/${id}`);
    } catch (err) {
        toast('재생목록을 불러오지 못했어요.');
        return;
    }
    document.getElementById('detail-title').textContent = `📋 ${detail.name}`;
    document.getElementById('detail-list').innerHTML = detail.videos.length
        ? detail.videos.map(v => `
            <div class="detail-item" data-video="${keepVideo(v)}">
                <span class="detail-name">${escapeHtml(v.title)}</span>
                <button type="button" class="mini-btn" data-action="open">열기</button>
                <button type="button" class="mini-btn" data-action="remove" data-playlist="${Number(id)}" data-id="${Number(v.id)}">빼기</button>
            </div>`).join('')
        : '<p class="key-help">아직 담은 영상이 없습니다. 영상 검색이나 추천 영상의 "+ 목록"으로 담아 보세요.</p>';

    const remove = document.getElementById('detail-delete');
    remove.textContent = '재생목록 삭제';
    remove.dataset.armed = '';
    remove.onclick = async () => {
        if (!remove.dataset.armed) { // 한 번 더 눌러야 지운다
            remove.dataset.armed = 'yes';
            remove.textContent = '한 번 더 누르면 삭제';
            return;
        }
        try {
            await API.delete(`/api/playlists/${id}`);
            detailOverlay.classList.remove('active');
            loadPlaylists();
        } catch (err) {
            toast('삭제하지 못했어요.');
        }
    };
    detailOverlay.classList.add('active');
}

async function removeFromPlaylist(playlistId, videoId) {
    try {
        await API.delete(`/api/playlists/${playlistId}/videos/${videoId}`);
        await viewPlaylistDetail(Number(playlistId));
        loadPlaylists();
    } catch (err) {
        toast('빼지 못했어요.');
    }
}

async function addToPlaylist(video) {
    let playlists;
    try {
        playlists = await API.get('/api/playlists/');
    } catch (err) {
        toast('재생목록을 불러오지 못했어요.');
        return;
    }
    if (!playlists.length) {
        pendingVideo = video;
        modalOverlay.classList.add('active');
        toast('담을 재생목록을 먼저 만들어 주세요.');
        return;
    }
    if (playlists.length === 1) {
        putInPlaylist(playlists[0], video);
        return;
    }
    const list = document.getElementById('pick-list');
    list.innerHTML = playlists.map((p, i) => `
        <button type="button" class="pick-item" data-index="${i}">📋 ${escapeHtml(p.name)} <small>${p.video_count || 0}개</small></button>
    `).join('');
    list.onclick = e => {
        const item = e.target.closest('[data-index]');
        if (!item) return;
        pickOverlay.classList.remove('active');
        putInPlaylist(playlists[Number(item.dataset.index)], video);
    };
    document.getElementById('pick-new').onclick = () => {
        pickOverlay.classList.remove('active');
        pendingVideo = video;
        modalOverlay.classList.add('active');
    };
    pickOverlay.classList.add('active');
}

async function putInPlaylist(playlist, video) {
    try {
        const result = await API.post(`/api/playlists/${playlist.id}/videos`, { video: videoRef(video) });
        toast(result.added ? `'${playlist.name}'에 담았어요.` : '이미 담긴 영상이에요.');
        if (state.currentView === 'playlists') loadPlaylists();
    } catch (err) {
        toast('담지 못했어요.');
    }
}

[pickOverlay, detailOverlay].forEach(overlay => {
    overlay.addEventListener('click', e => {
        if (e.target === overlay || e.target.closest('.modal-close')) overlay.classList.remove('active');
    });
});

// ──────────────────────────────────────
// 대시보드
// ──────────────────────────────────────
async function loadDashboard() {
    try {
        const data = await API.get('/api/videos/dashboard/me');

        document.getElementById('stat-watched').textContent = data.total_watched;
        document.getElementById('stat-completed').textContent = data.total_completed;
        document.getElementById('stat-score').textContent = data.avg_quiz_score ? `${data.avg_quiz_score}%` : '–';
        document.getElementById('stat-topics').textContent = data.topics_studied;

        const weakList = document.getElementById('weak-topics-list');
        if (data.weak_topics && data.weak_topics.length > 0) {
            weakList.innerHTML = data.weak_topics.map(wt => `
                <div class="weak-topic-item">
                    <div class="weak-topic-info">
                        <h4>${escapeHtml([wt.topic, wt.subtopic].filter(Boolean).join(' — '))}</h4>
                        <p>${escapeHtml(wt.recommendation)}</p>
                    </div>
                    <div class="weak-topic-score" style="color: ${getScoreColor(wt.avg_score)}">
                        ${wt.avg_score}%
                    </div>
                </div>
            `).join('');
        } else {
            weakList.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">📈</span>
                    <p>영상을 보고 '애매해요'나 '어려워요'를 누르면 여기에 모입니다</p>
                </div>
            `;
        }
    } catch (err) {
        console.error('대시보드 로드 실패:', err);
    }
}

// ──────────────────────────────────────
// 유틸리티
// ──────────────────────────────────────
function toast(message) {
    const el = document.getElementById('toast');
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => el.classList.remove('show'), 2500);
}

function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function getDifficultyLabel(diff) {
    const labels = { easy: '🟢 기초', medium: '🟡 보통', hard: '🔴 심화' };
    return labels[diff] || '🟡 보통';
}

function formatDuration(seconds) {
    if (!seconds) return '--:--';
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
}

function getScoreColor(score) {
    if (score < 30) return '#ff4757';
    if (score < 50) return '#ffa502';
    if (score < 70) return '#ffd93d';
    return '#2ed573';
}

// ──────────────────────────────────────
// 초기화
// ──────────────────────────────────────
authReady.then(updateAiKeyStatus);
console.log('✅ EBS 수학 영상 학습 추천 시스템 로드 완료');
