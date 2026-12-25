/**
 * aikey.js - 사용자가 직접 넣은 OpenAI 키를 이 브라우저에만 보관한다.
 * '기억하기'를 고르면 localStorage(브라우저를 닫아도 남음),
 * 고르지 않으면 sessionStorage(탭을 닫으면 지워짐)를 쓴다.
 * 키는 질문을 보낼 때만 서버를 거쳐 OpenAI로 전달되고, 서버에 저장되지 않는다.
 */
const AI_KEY_PATTERN = /^sk-(?!ant-)[A-Za-z0-9_-]{16,300}$/;
const AI_KEY_ERROR = 'OpenAI 키는 sk-로 시작합니다. 키를 다시 확인해 주세요.';
const AI_KEY_HELP = `
    <ul>
        <li>키를 넣으면 AI가 답하고, 비워 두면 정해진 규칙으로 답합니다.</li>
        <li>AI를 쓴 만큼 키 주인의 OpenAI 계정에서 요금이 나갑니다.</li>
        <li>키는 이 브라우저에만 저장합니다. 질문할 때만 서버를 거쳐 OpenAI로 보내고, 서버에는 남기지 않습니다.</li>
        <li>함께 쓰는 컴퓨터에서는 '기억하기'를 끄세요. 만 14세 미만은 보호자와 함께 사용하세요.</li>
        <li>AI 답은 틀릴 수 있습니다. 이름, 학교, 연락처는 적지 마세요.</li>
    </ul>`;

// 키는 로그인한 계정마다 따로 둔다. (savedAuth는 auth.js에 있다)
function aiKeyName() {
    const auth = savedAuth();
    return `aiKey:${auth ? auth.email : 'guest'}`;
}

function getAiKey() {
    return sessionStorage.getItem(aiKeyName()) || localStorage.getItem(aiKeyName()) || '';
}

function removeAiKey() {
    sessionStorage.removeItem(aiKeyName());
    localStorage.removeItem(aiKeyName());
}

function saveAiKey(key, remember) {
    removeAiKey();
    (remember ? localStorage : sessionStorage).setItem(aiKeyName(), key);
}

// 화면의 'AI 키 있음/없음' 표시를 맞춘다.
function updateAiKeyStatus() {
    const key = getAiKey();
    document.getElementById('ai-key-badge').textContent = key ? '켜짐' : '꺼짐';
    document.getElementById('ai-mode-line').textContent = key
        ? '내 AI 키로 답합니다.'
        : "지금은 정해진 규칙으로 답합니다. 왼쪽의 'AI 키'를 넣으면 AI가 답합니다.";
    document.getElementById('ai-key-status').textContent = key
        ? `저장된 키: sk-…${key.slice(-4)}`
        : '저장된 키가 없습니다.';
    document.getElementById('ai-key-delete').disabled = !key;
}

(function setupAiKeyDialog() {
    const overlay = document.getElementById('ai-key-overlay');
    const form = document.getElementById('ai-key-form');
    const input = document.getElementById('ai-key-input');
    const remember = document.getElementById('ai-key-remember');
    const error = document.getElementById('ai-key-error');
    document.getElementById('ai-key-help').innerHTML = AI_KEY_HELP;

    const close = () => {
        input.value = '';
        error.textContent = '';
        overlay.classList.remove('active');
    };
    document.getElementById('ai-key-open').addEventListener('click', () => {
        updateAiKeyStatus();
        remember.checked = Boolean(localStorage.getItem(aiKeyName()));
        overlay.classList.add('active');
        input.focus();
    });
    document.getElementById('ai-key-close').addEventListener('click', close);
    overlay.addEventListener('click', e => { if (e.target === overlay) close(); });
    document.getElementById('ai-key-delete').addEventListener('click', () => {
        removeAiKey();
        updateAiKeyStatus();
        close();
    });
    form.addEventListener('submit', e => {
        e.preventDefault();
        const key = input.value.trim();
        if (!AI_KEY_PATTERN.test(key)) {
            error.textContent = AI_KEY_ERROR;
            return;
        }
        saveAiKey(key, remember.checked);
        updateAiKeyStatus();
        close();
    });
})();
