/**
 * auth.js - Firebase 이메일/비밀번호 로그인 (REST API)
 * 서버에 Firebase 설정이 없으면 아무것도 하지 않는다. 비밀번호는 저장하지 않는다.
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
    document.getElementById('user-info').onclick = () => {
        sessionStorage.removeItem('auth');
        location.reload();
    };
}

function showLogin() {
    if (!firebaseKey || document.getElementById('login-overlay')) return;
    const overlay = document.createElement('div');
    overlay.id = 'login-overlay';
    overlay.className = 'modal-overlay active';
    overlay.innerHTML = `
        <form class="modal">
            <div class="modal-header"><h3>로그인</h3></div>
            <div class="modal-body">
                <label for="login-email">이메일</label>
                <input type="email" id="login-email" required autocomplete="username">
                <label for="login-password">비밀번호 (6자 이상)</label>
                <input type="password" id="login-password" required minlength="6" autocomplete="current-password">
                <p id="login-error"></p>
            </div>
            <div class="modal-footer">
                <button class="btn-primary" value="signInWithPassword" style="order:2">로그인</button>
                <button class="btn-secondary" value="signUp">계정 만들기</button>
            </div>
        </form>`;
    overlay.querySelector('form').addEventListener('submit', async e => {
        e.preventDefault();
        const action = e.submitter ? e.submitter.value : 'signInWithPassword';
        const res = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:${action}?key=${firebaseKey}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                email: document.getElementById('login-email').value,
                password: document.getElementById('login-password').value,
                returnSecureToken: true,
            }),
        });
        if (!res.ok) {
            document.getElementById('login-error').textContent = '이메일이나 비밀번호를 확인해 주세요.';
            return;
        }
        const data = await res.json();
        saveAuth(data.email, data.idToken, data.refreshToken, data.expiresIn);
        overlay.remove();
        showLoggedIn();
    });
    document.body.appendChild(overlay);
}
