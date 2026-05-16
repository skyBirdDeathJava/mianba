function hasToken() {
    return !!localStorage.getItem('token');
}

function getAuthHeaders() {
    const token = localStorage.getItem('token');
    return token ? { 'Authorization': `Bearer ${token}` } : {};
}

function clearAuth() {
    localStorage.removeItem('token');
    try { localStorage.removeItem('user'); } catch (e) {}
}

async function fetchWithAuth(url, options = {}) {
    const headers = { ...getAuthHeaders(), ...(options.headers || {}) };
    return fetch(url, { ...options, headers });
}

async function verifyToken() {
    const token = localStorage.getItem('token');
    if (!token) return false;
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 5000);
        const res = await fetch('/api/user/info', {
            headers: { 'Authorization': `Bearer ${token}` },
            signal: controller.signal
        });
        clearTimeout(timeoutId);
        return res.ok;
    } catch (error) {
        return false;
    }
}

(function() {
    var _origFetch = window.fetch;
    window.fetch = function(input, init) {
        return _origFetch.call(window, input, init).then(function(res) {
            if (res.status === 401) {
                clearAuth();
                if (!window.location.pathname.includes('home.html')) {
                    window.location.href = '/home.html?expired=1';
                }
            }
            return res;
        });
    };
})();

document.addEventListener('auth:expired', function() {
    var authModal = document.getElementById('authModal');
    if (authModal) {
        authModal.classList.add('active');
    } else {
        window.location.href = '/home.html?expired=1';
    }
});

function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
}

function openAuthModal() {
    var modal = document.getElementById('authModal');
    if (modal) modal.classList.add('active');
}
function closeAuthModal() {
    var modal = document.getElementById('authModal');
    if (modal) modal.classList.remove('active');
}

function renderColorfulNickname(nickname, colors) {
    if (!nickname) return '';
    if (!colors || !Array.isArray(colors) || colors.length < 2) {
        return escapeHtml(nickname);
    }
    var match = nickname.match(/^([\u4e00-\u9fff]+)(.*?)(\d{4})$/);
    if (match) {
        var name = match[1];
        var symbol = match[2];
        var phone = match[3];
        return '<span style="color:' + colors[0] + ';font-weight:700">' + escapeHtml(name) + '</span><span style="color:#999">' + escapeHtml(symbol) + '</span><span style="color:' + colors[1] + ';font-weight:700">' + escapeHtml(phone) + '</span>';
    }
    return escapeHtml(nickname);
}