/**
 * auth.js - Firebase 이메일/비밀번호 로그인 (REST API)
 * 서버에 Firebase 설정이 없으면 아무것도 하지 않는다. 비밀번호는 저장하지 않는다.
 * 로그인·가입 창에서 본인 OpenAI 키를 함께 넣을 수 있다 (선택, aikey.js 참고).
 */
let firebaseKey = '';

const authReady = fetch('/api/auth-config')
    .then(res => (res.ok ? res.json() : { apiKey: '' }))
    .then(config => {
        firebaseKey = config.apiKey;
        if (!firebaseKey) return;
        if (savedAuth()) showLoggedIn(); else showLogin();
    });

function savedAuth() {
    return JSON.parse(sessionStorage.getItem('auth') || 'null');
}

function saveAuth(email, token, refresh, expiresIn) {
    const expires = Date.now() + (Number(expiresIn) - 60) * 1000;
    sessionStorage.setItem('auth', JSON.stringify({ email, token, refresh, expires }));
}

async function authHeader() {
    await authReady;
    if (!firebaseKey) return {};
    let auth = savedAuth();
    if (auth && Date.now() >= auth.expires) {
        const res = await fetch(`https://securetoken.googleapis.com/v1/token?key=${firebaseKey}`, {
            method: 'POST',
            body: new URLSearchParams({ grant_type: 'refresh_token', refresh_token: auth.refresh }),
        });
        if (res.ok) {
            const data = await res.json();
            saveAuth(auth.email, data.id_token, data.refresh_token, data.expires_in);
        } else {
            sessionStorage.removeItem('auth');
        }
        auth = savedAuth();
    }
    return auth ? { Authorization: `Bearer ${auth.token}` } : {};
}

function showLoggedIn() {
    document.getElementById('user-name').textContent = savedAuth().email;
    document.getElementById('user-grade').textContent = '눌러서 로그아웃';
    document.getElementById('user-info').title = '눌러서 로그아웃';
    document.getElementById('user-info').onclick = () => {
        sessionStorage.removeItem(aiKeyName()); // '기억하기'를 안 한 키는 로그아웃할 때 지운다
        sessionStorage.removeItem('auth');
        location.reload();
    };
    updateAiKeyStatus();
}

const LOGIN_ERRORS = {
    EMAIL_EXISTS: '이미 가입한 이메일입니다. 로그인을 눌러 주세요.',
    TOO_MANY_ATTEMPTS_TRY_LATER: '시도가 너무 많습니다. 잠시 뒤에 다시 해 주세요.',
};

function showLogin() {
    if (!firebaseKey || document.getElementById('login-overlay')) return;
    const overlay = document.createElement('div');
    overlay.id = 'login-overlay';
    overlay.className = 'modal-overlay active';
    // AI 키 칸은 form 밖에 둔다. 브라우저가 AI 키를 비밀번호로 저장하지 않게 하려는 것이다.
    overlay.innerHTML = `
        <div class="modal">
            <div class="modal-header"><h3>로그인</h3></div>
            <div class="modal-body">
                <form id="login-form">
                    <label for="login-email">이메일</label>
                    <input type="email" id="login-email" required autocomplete="username">
                    <label for="login-password">비밀번호 (6자 이상)</label>
                    <input type="password" id="login-password" required minlength="6" autocomplete="current-password">
                </form>
                <label for="login-ai-key">내 AI 키 (선택, OpenAI)</label>
                <input type="password" id="login-ai-key" placeholder="sk-... 없으면 비워 두세요" autocomplete="off">
                <label class="check"><input type="checkbox" id="login-ai-remember"> 이 컴퓨터에 기억하기</label>
                <div class="key-help">${AI_KEY_HELP}</div>
                <p id="login-error" class="form-error"></p>
            </div>
            <div class="modal-footer">
                <button class="btn-primary" form="login-form" value="signInWithPassword" style="order:2">로그인</button>
                <button class="btn-secondary" form="login-form" value="signUp">계정 만들기</button>
            </div>
        </div>`;
    const form = overlay.querySelector('#login-form');
    const keyInput = overlay.querySelector('#login-ai-key');
    const error = overlay.querySelector('#login-error');
    keyInput.addEventListener('keydown', e => {
        if (e.key === 'Enter') form.requestSubmit(overlay.querySelector('.btn-primary'));
    });
    form.addEventListener('submit', async e => {
        e.preventDefault();
        const action = e.submitter ? e.submitter.value : 'signInWithPassword';
        const aiKey = keyInput.value.trim();
        if (aiKey && !AI_KEY_PATTERN.test(aiKey)) {
            error.textContent = AI_KEY_ERROR;
            return;
        }
        const res = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:${action}?key=${firebaseKey}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                email: overlay.querySelector('#login-email').value,
                password: overlay.querySelector('#login-password').value,
                returnSecureToken: true,
            }),
        });
        if (!res.ok) {
            const reason = (await res.json().catch(() => ({}))).error?.message || '';
            error.textContent = LOGIN_ERRORS[reason.split(' ')[0]] || '이메일이나 비밀번호를 확인해 주세요.';
            return;
        }
        const data = await res.json();
        saveAuth(data.email, data.idToken, data.refreshToken, data.expiresIn);
        if (aiKey) saveAiKey(aiKey, overlay.querySelector('#login-ai-remember').checked);
        overlay.remove();
        showLoggedIn();
    });
    document.body.appendChild(overlay);
}
