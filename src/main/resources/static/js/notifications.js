(function () {
    'use strict';

    var TOKEN_KEY = 'jt_token';
    var EMAIL_KEY = 'loggedInEmail';

    function getToken() {
        return localStorage.getItem(TOKEN_KEY) || '';
    }

    function setSession(authResponse) {
        if (authResponse && authResponse.token) {
            localStorage.setItem(TOKEN_KEY, authResponse.token);
        }
        if (authResponse && authResponse.user && authResponse.user.email) {
            localStorage.setItem(EMAIL_KEY, authResponse.user.email);
        }
    }

    function clearSession() {
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(EMAIL_KEY);
    }

    async function parseErrorMessage(response) {
        var fallback = 'HTTP ' + response.status;
        try {
            var text = await response.text();
            if (!text) return fallback;
            try {
                var json = JSON.parse(text);
                if (json.fieldErrors) {
                    var details = Object.entries(json.fieldErrors)
                        .map(function (kv) { return kv[0] + ': ' + kv[1]; })
                        .join('; ');
                    return details || json.message || fallback;
                }
                return json.message || json.error || fallback;
            } catch (_) {
                return text;
            }
        } catch (_) {
            return fallback;
        }
    }

    async function jtFetch(url, options) {
        var opts = Object.assign({}, options || {});
        var headers = new Headers(opts.headers || {});
        var token = getToken();
        if (token && !headers.has('Authorization')) {
            headers.set('Authorization', 'Bearer ' + token);
        }
        opts.headers = headers;
        opts.credentials = 'same-origin';

        var skipRedirect = Boolean(opts.skipRedirect);
        delete opts.skipRedirect;

        var response = await fetch(url, opts);
        if (response.status === 401 && !skipRedirect) {
            clearSession();
            if (window.location.pathname !== '/Login') {
                window.location.href = '/Login';
            }
        }
        return response;
    }

    async function requireAuth() {
        try {
            var res = await jtFetch('/api/auth/me', { skipRedirect: true });
            if (!res.ok) {
                clearSession();
                if (window.location.pathname !== '/Login') {
                    window.location.href = '/Login';
                }
                return null;
            }
            var user = await res.json();
            if (user && user.email) {
                localStorage.setItem(EMAIL_KEY, user.email);
            }
            return user;
        } catch (err) {
            console.error('Auth check failed:', err);
            return null;
        }
    }

    async function logout() {
        try {
            await jtFetch('/api/auth/logout', { method: 'POST', skipRedirect: true });
        } catch (_) {}
        clearSession();
        window.location.href = '/Login';
    }

    /**
     * showToast(message, type)
     *
     * type: 'success' | 'error' | 'warning' | 'info' | undefined
     */
    function showToast(message, type) {
        var container = document.getElementById('toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-container';
            document.body.appendChild(container);
        }

        var toast = document.createElement('div');
        toast.className = 'sse-toast';

        if (type) {
            toast.classList.add('sse-toast--' + type);
        }

        if (type === 'error' || type === 'warning') {
            toast.style.pointerEvents = 'auto';
        }

        var textSpan = document.createElement('span');
        textSpan.textContent = message;
        toast.appendChild(textSpan);

        var dismissBtn = document.createElement('button');
        dismissBtn.textContent = '×';
        dismissBtn.className = 'sse-toast-dismiss';
        dismissBtn.setAttribute('aria-label', 'Dismiss notification');
        dismissBtn.addEventListener('click', function () {
            removeToast(toast);
        });
        toast.appendChild(dismissBtn);

        container.appendChild(toast);

        requestAnimationFrame(function () {
            requestAnimationFrame(function () {
                toast.classList.add('sse-toast--visible');
            });
        });

        var autoDismissMs = null;
        if (!type) {
            autoDismissMs = 5000;
        } else if (type === 'success' || type === 'info') {
            autoDismissMs = 4000;
        } else if (type === 'warning') {
            autoDismissMs = 5000;
        }

        if (autoDismissMs !== null) {
            setTimeout(function () {
                removeToast(toast);
            }, autoDismissMs);
        }
    }

    function removeToast(toast) {
        toast.classList.remove('sse-toast--visible');
        setTimeout(function () {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 350);
    }

    function showConfirm(message, onConfirm, onCancel) {
        var overlay = createOverlay();
        var modal = createModalBox();

        var p = document.createElement('p');
        p.textContent = message;
        modal.appendChild(p);

        var actions = document.createElement('div');
        actions.className = 'jt-modal-actions';

        var cancelBtn = document.createElement('button');
        cancelBtn.textContent = 'Cancel';
        cancelBtn.className = 'jt-btn-cancel';
        cancelBtn.addEventListener('click', function () {
            document.removeEventListener('keydown', escHandler);
            closeModal(overlay);
            if (typeof onCancel === 'function') onCancel();
        });

        var confirmBtn = document.createElement('button');
        confirmBtn.textContent = 'Confirm';
        confirmBtn.className = 'jt-btn-confirm';
        confirmBtn.addEventListener('click', function () {
            document.removeEventListener('keydown', escHandler);
            closeModal(overlay);
            if (typeof onConfirm === 'function') onConfirm();
        });

        actions.appendChild(cancelBtn);
        actions.appendChild(confirmBtn);
        modal.appendChild(actions);
        overlay.appendChild(modal);
        document.body.appendChild(overlay);

        var escHandler = function (e) {
            if (e.key === 'Escape') {
                closeModal(overlay);
                document.removeEventListener('keydown', escHandler);
                if (typeof onCancel === 'function') onCancel();
            }
        };
        document.addEventListener('keydown', escHandler);

        confirmBtn.focus();
    }

    function showPromptModal(fields, onSubmit, onCancel) {
        var overlay = createOverlay();
        var modal = createModalBox();
        var inputs = [];

        fields.forEach(function (field) {
            var fieldDiv = document.createElement('div');
            fieldDiv.className = 'jt-modal-field';

            var label = document.createElement('label');
            label.textContent = field.label || '';
            fieldDiv.appendChild(label);

            var input;
            if (field.type === 'select' && Array.isArray(field.options)) {
                input = document.createElement('select');
                field.options.forEach(function (opt) {
                    var optionEl = document.createElement('option');
                    optionEl.value = opt.value;
                    optionEl.textContent = opt.label;
                    input.appendChild(optionEl);
                });
            } else {
                input = document.createElement('input');
                input.type = field.type || 'text';
                input.placeholder = field.placeholder || '';
            }
            if (field.value !== undefined) input.value = field.value;
            if (field.required) input.required = true;
            fieldDiv.appendChild(input);

            modal.appendChild(fieldDiv);
            inputs.push(input);
        });

        var actions = document.createElement('div');
        actions.className = 'jt-modal-actions';

        var cancelBtn = document.createElement('button');
        cancelBtn.textContent = 'Cancel';
        cancelBtn.className = 'jt-btn-cancel';
        cancelBtn.type = 'button';
        cancelBtn.addEventListener('click', function () {
            document.removeEventListener('keydown', escHandler);
            closeModal(overlay);
            if (typeof onCancel === 'function') onCancel();
        });

        var okBtn = document.createElement('button');
        okBtn.textContent = 'OK';
        okBtn.className = 'jt-btn-confirm';
        okBtn.type = 'button';
        okBtn.addEventListener('click', function () {
            var valid = true;
            inputs.forEach(function (inp, i) {
                if (fields[i] && fields[i].required && !String(inp.value || '').trim()) {
                    inp.style.borderColor = '#ef4444';
                    valid = false;
                } else {
                    inp.style.borderColor = '';
                }
            });
            if (!valid) return;

            var values = inputs.map(function (inp) { return inp.value; });
            document.removeEventListener('keydown', escHandler);
            closeModal(overlay);
            if (typeof onSubmit === 'function') onSubmit(values);
        });

        actions.appendChild(cancelBtn);
        actions.appendChild(okBtn);
        modal.appendChild(actions);
        overlay.appendChild(modal);
        document.body.appendChild(overlay);

        if (inputs.length > 0) {
            inputs[0].focus();
        }

        var escHandler = function (e) {
            if (e.key === 'Escape') {
                closeModal(overlay);
                document.removeEventListener('keydown', escHandler);
                if (typeof onCancel === 'function') onCancel();
            }
        };
        document.addEventListener('keydown', escHandler);

        if (inputs.length > 0) {
            inputs[inputs.length - 1].addEventListener('keydown', function (e) {
                if (e.key === 'Enter') okBtn.click();
            });
        }
    }

    function createOverlay() {
        var overlay = document.createElement('div');
        overlay.className = 'jt-overlay';
        return overlay;
    }

    function createModalBox() {
        var modal = document.createElement('div');
        modal.className = 'jt-modal';
        return modal;
    }

    function closeModal(overlay) {
        overlay.style.opacity = '0';
        setTimeout(function () {
            if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
        }, 200);
    }

    function connectSseIfAuthenticated() {
        if (typeof EventSource === 'undefined' || !getToken()) {
            return;
        }
        var source = new EventSource('/api/notifications/stream');
        source.addEventListener('new-job', function (event) {
            showToast('New job added: ' + event.data, 'info');
        });
        source.onerror = function () {};
    }

    window.jtAuth = {
        getToken: getToken,
        setSession: setSession,
        clearSession: clearSession,
        requireAuth: requireAuth,
        logout: logout,
        parseErrorMessage: parseErrorMessage
    };
    window.jtFetch = jtFetch;
    window.showToast = showToast;
    window.showConfirm = showConfirm;
    window.showPromptModal = showPromptModal;

    if (window.location.pathname !== '/Login') {
        connectSseIfAuthenticated();
    }
}());
