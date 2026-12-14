(function () {
    'use strict';

    var TOKEN_KEY = 'jt_token';
    var EMAIL_KEY = 'loggedInEmail';
    var authenticatedFlag = false;
    var cachedNotifications = [];
    var cachedUnreadCount = 0;
    var legacyToastTimer = null;

    function tr(key, vars, fallback) {
        if (window.jtI18n && typeof window.jtI18n.t === 'function') {
            var res = window.jtI18n.t(key, vars);
            if (res !== key) return res;
        }
        return fallback !== undefined ? fallback : key;
    }

    function getToken() {
        return localStorage.getItem(TOKEN_KEY) || '';
    }

    function isAuthenticated() {
        return authenticatedFlag || Boolean(getToken());
    }

    function setSession(authResponse) {
        authenticatedFlag = true;
        if (authResponse && authResponse.token) {
            localStorage.setItem(TOKEN_KEY, authResponse.token);
        }
        if (authResponse && authResponse.user) {
            if (authResponse.user.email) {
                localStorage.setItem(EMAIL_KEY, authResponse.user.email);
            }
            if (window.jtI18n && typeof window.jtI18n.syncFromUser === 'function') {
                window.jtI18n.syncFromUser(authResponse.user);
            }
        }
    }

    function clearSession() {
        authenticatedFlag = false;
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
        if (!headers.has('Accept-Language') && window.jtI18n && typeof window.jtI18n.getLanguage === 'function') {
            headers.set('Accept-Language', window.jtI18n.getLanguage());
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
            authenticatedFlag = true;
            if (user && user.email) {
                localStorage.setItem(EMAIL_KEY, user.email);
            }
            if (window.jtI18n && typeof window.jtI18n.syncFromUser === 'function') {
                window.jtI18n.syncFromUser(user);
            }
            updateProfileLabels(user);
            connectSseIfAuthenticated();
            refreshNotifications();
            return user;
        } catch (err) {
            console.error('Auth check failed:', err);
            return null;
        }
    }

    async function logout() {
        closeSse();
        try {
            await jtFetch('/api/auth/logout', { method: 'POST', skipRedirect: true });
        } catch (_) {}
        clearSession();
        window.location.href = '/Login';
    }

    function updateProfileLabels(user) {
        var emailEl = document.getElementById('jt-profile-email') || document.getElementById('username');
        if (emailEl && user && user.email) {
            emailEl.textContent = user.email;
        }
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
        dismissBtn.type = 'button';
        dismissBtn.className = 'sse-toast-dismiss';
        dismissBtn.setAttribute('aria-label', tr('common.close', null, 'Dismiss notification'));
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
            autoDismissMs = 4500;
        } else if (type === 'warning') {
            autoDismissMs = 5500;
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
        p.style.margin = '0';
        p.textContent = message;
        modal.appendChild(p);

        var actions = document.createElement('div');
        actions.className = 'jt-modal-actions';

        var cancelBtn = document.createElement('button');
        cancelBtn.type = 'button';
        cancelBtn.textContent = tr('common.cancel', null, 'Cancel');
        cancelBtn.className = 'jt-btn-cancel';
        cancelBtn.addEventListener('click', function () {
            document.removeEventListener('keydown', escHandler);
            closeModal(overlay);
            if (typeof onCancel === 'function') onCancel();
        });

        var confirmBtn = document.createElement('button');
        confirmBtn.type = 'button';
        confirmBtn.textContent = tr('common.confirm', null, 'Confirm');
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
            } else if (field.type === 'textarea') {
                input = document.createElement('textarea');
                input.placeholder = field.placeholder || '';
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
        cancelBtn.textContent = tr('common.cancel', null, 'Cancel');
        cancelBtn.className = 'jt-btn-cancel';
        cancelBtn.type = 'button';
        cancelBtn.addEventListener('click', function () {
            document.removeEventListener('keydown', escHandler);
            closeModal(overlay);
            if (typeof onCancel === 'function') onCancel();
        });

        var okBtn = document.createElement('button');
        okBtn.textContent = tr('common.ok', null, 'OK');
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
                if (e.key === 'Enter' && e.target.tagName !== 'TEXTAREA') okBtn.click();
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

    // ---------------- Notification Drawer & Persistence ----------------
    async function refreshNotifications() {
        var listEl = document.getElementById('jt-notif-list');
        var badgeEl = document.getElementById('jt-notif-badge');
        if (!listEl && !badgeEl) return;
        if (!isAuthenticated() && !getToken()) return;

        try {
            var res = await jtFetch('/api/notifications', { skipRedirect: true });
            if (!res.ok) return;
            var data = await res.json();
            cachedUnreadCount = typeof data.unreadCount === 'number' ? data.unreadCount : 0;
            cachedNotifications = Array.isArray(data.notifications) ? data.notifications : [];
            renderNotifications();
        } catch (_) {}
    }

    function renderNotifications() {
        var badgeEl = document.getElementById('jt-notif-badge');
        var listEl = document.getElementById('jt-notif-list');

        if (badgeEl) {
            if (cachedUnreadCount > 0) {
                badgeEl.textContent = cachedUnreadCount > 9 ? '9+' : String(cachedUnreadCount);
                badgeEl.hidden = false;
            } else {
                badgeEl.hidden = true;
            }
        }

        if (!listEl) return;
        listEl.innerHTML = '';

        if (!cachedNotifications || cachedNotifications.length === 0) {
            var emptyDiv = document.createElement('div');
            emptyDiv.className = 'jt-notif-empty';
            emptyDiv.textContent = tr('notifications.empty', null, 'No notifications yet.');
            listEl.appendChild(emptyDiv);
            return;
        }

        cachedNotifications.forEach(function (n) {
            var item = document.createElement('div');
            item.className = 'jt-notif-item' + (n.read ? '' : ' unread');

            var top = document.createElement('div');
            top.className = 'jt-notif-item-top';

            var isNewJob = n.type === 'NEW_JOB';
            var isNow = n.type === 'INTERVIEW_REMINDER_NOW';

            var tag = document.createElement('span');
            tag.className = 'jt-notif-tag ' + (isNewJob ? 'jt-notif-tag--job' : (isNow ? 'jt-notif-tag--now' : 'jt-notif-tag--reminder'));
            tag.textContent = isNewJob
                ? tr('notifications.newJobBadge', null, 'New Job')
                : (isNow ? tr('notifications.startingNowBadge', null, 'Starting Now') : tr('notifications.reminderBadge', null, 'Reminder'));

            var timeSpan = document.createElement('span');
            timeSpan.className = 'jt-notif-time';
            if (isNewJob) {
                var addedFormatted = window.jtI18n ? window.jtI18n.formatDate(n.scheduledDate || n.createdAt) : (n.scheduledDate || '');
                timeSpan.textContent = tr('notifications.addedOn', { date: addedFormatted }, addedFormatted);
            } else if (window.jtI18n) {
                timeSpan.textContent = window.jtI18n.formatReminderTiming(n.type, n.scheduledDate, n.scheduledTime);
            }
            top.append(tag, timeSpan);

            var titleP = document.createElement('p');
            titleP.className = 'jt-notif-title';
            if (isNewJob) {
                titleP.textContent = tr('notifications.newJobAdded', {
                    title: n.title || '',
                    company: n.company || ''
                }, n.message || n.title || '');
            } else {
                titleP.textContent = (n.title || 'Interview') + (n.company ? ' — ' + n.company : '');
            }

            var metaP = document.createElement('p');
            metaP.className = 'jt-notif-meta';
            if (!isNewJob && n.scheduledDate) {
                var formattedDt = window.jtI18n
                    ? window.jtI18n.formatDateTime(n.scheduledDate, n.scheduledTime)
                    : (n.scheduledDate + (n.scheduledTime ? ' ' + n.scheduledTime : ''));
                metaP.textContent = tr('notifications.scheduledFor', { dateTime: formattedDt }, formattedDt);
            } else {
                metaP.textContent = n.company || '';
            }

            var actions = document.createElement('div');
            actions.className = 'jt-notif-actions';

            if (n.linkUrl && /^\/[^/]/.test(n.linkUrl)) {
                var link = document.createElement('a');
                link.className = 'jt-notif-link';
                link.href = n.linkUrl;
                link.textContent = tr('notifications.viewJob', null, 'View details');
                link.addEventListener('click', function () {
                    if (!n.read) {
                        markNotificationRead(n.id, false);
                    }
                });
                actions.appendChild(link);
            } else {
                actions.appendChild(document.createElement('span'));
            }

            if (!n.read) {
                var readBtn = document.createElement('button');
                readBtn.type = 'button';
                readBtn.className = 'jt-notif-read-btn';
                readBtn.textContent = tr('notifications.markRead', null, 'Mark read');
                readBtn.addEventListener('click', function () {
                    markNotificationRead(n.id, true);
                });
                actions.appendChild(readBtn);
            }

            item.append(top, titleP, metaP, actions);
            listEl.appendChild(item);
        });
    }

    async function markNotificationRead(id, reRender) {
        try {
            var res = await jtFetch('/api/notifications/' + encodeURIComponent(id) + '/read', {
                method: 'PATCH',
                skipRedirect: true
            });
            if (!res.ok) return;
            var updated = await res.json();
            cachedNotifications = cachedNotifications.map(function (item) {
                if (item.id === id) return updated;
                return item;
            });
            cachedUnreadCount = cachedNotifications.filter(function (i) { return !i.read; }).length;
            if (reRender) renderNotifications();
        } catch (_) {}
    }

    async function markAllNotificationsRead() {
        try {
            var res = await jtFetch('/api/notifications/read-all', {
                method: 'POST',
                skipRedirect: true
            });
            if (!res.ok) return;
            cachedNotifications = cachedNotifications.map(function (item) {
                return Object.assign({}, item, { read: true });
            });
            cachedUnreadCount = 0;
            renderNotifications();
            showToast(tr('notifications.allMarkedRead', null, 'All notifications marked as read.'), 'success');
        } catch (_) {}
    }

    // ---------------- SSE Stream ----------------
    var activeEventSource = null;

    function closeSse() {
        if (activeEventSource) {
            try {
                activeEventSource.close();
            } catch (_) {}
            activeEventSource = null;
        }
    }

    function connectSseIfAuthenticated() {
        if (typeof EventSource === 'undefined' || !isAuthenticated() || activeEventSource) {
            return;
        }
        var source = new EventSource('/api/notifications/stream');
        activeEventSource = source;

        source.addEventListener('new-job', function (event) {
            if (legacyToastTimer) clearTimeout(legacyToastTimer);
            legacyToastTimer = setTimeout(function () {
                legacyToastTimer = null;
                showToast('New job added: ' + event.data, 'info');
            }, 80);
        });

        source.addEventListener('notification', function (event) {
            if (legacyToastTimer) {
                clearTimeout(legacyToastTimer);
                legacyToastTimer = null;
            }
            try {
                var dto = JSON.parse(event.data);
                var exists = cachedNotifications.some(function (n) { return n.id === dto.id; });
                if (!exists) {
                    cachedNotifications.unshift(dto);
                    if (!dto.read) cachedUnreadCount += 1;
                    renderNotifications();
                }
                if (dto.type === 'NEW_JOB') {
                    showToast(tr('notifications.toastNewJob', {
                        title: dto.title || '',
                        company: dto.company || ''
                    }, dto.message || 'New job added'), 'info');
                } else {
                    var timing = window.jtI18n
                        ? window.jtI18n.formatReminderTiming(dto.type, dto.scheduledDate, dto.scheduledTime)
                        : (dto.scheduledTime || '');
                    showToast(tr('notifications.toastReminder', {
                        title: dto.title || '',
                        company: dto.company || '',
                        timing: timing
                    }, dto.message || 'Interview reminder'), dto.type === 'INTERVIEW_REMINDER_NOW' ? 'warning' : 'info');
                }
            } catch (_) {}
        });

        source.onerror = function () {
            if (source.readyState === EventSource.CLOSED && activeEventSource === source) {
                activeEventSource = null;
            }
        };
    }

    function initSharedHeader() {
        var header = document.querySelector('.jt-header');
        var navToggle = document.getElementById('jt-nav-toggle');
        if (header && navToggle) {
            navToggle.addEventListener('click', function (e) {
                e.stopPropagation();
                var open = header.classList.toggle('jt-nav-open');
                navToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
            });
        }

        var langBtn = document.getElementById('jt-lang-toggle');
        if (langBtn && window.jtI18n) {
            langBtn.addEventListener('click', async function () {
                var next = window.jtI18n.getLanguage() === 'es' ? 'en' : 'es';
                await window.jtI18n.setLanguage(next, { persist: isAuthenticated() });
            });
        }

        var notifBtn = document.getElementById('jt-notif-btn');
        var notifPanel = document.getElementById('jt-notif-panel');
        var markAllBtn = document.getElementById('jt-notif-markall-btn');
        var profileBtn = document.getElementById('jt-profile-btn');
        var profileMenu = document.getElementById('jt-profile-menu');

        if (notifBtn && notifPanel) {
            notifBtn.addEventListener('click', function (e) {
                e.preventDefault();
                e.stopPropagation();
                if (profileMenu) profileMenu.hidden = true;
                notifPanel.hidden = !notifPanel.hidden;
                if (!notifPanel.hidden) {
                    refreshNotifications();
                }
            });
        }

        if (markAllBtn) {
            markAllBtn.addEventListener('click', function () {
                markAllNotificationsRead();
            });
        }

        if (profileBtn && profileMenu) {
            var storedEmail = localStorage.getItem(EMAIL_KEY);
            if (storedEmail) {
                updateProfileLabels({ email: storedEmail });
            }
            profileBtn.addEventListener('click', function (e) {
                e.preventDefault();
                e.stopPropagation();
                if (notifPanel) notifPanel.hidden = true;
                profileMenu.hidden = !profileMenu.hidden;
            });
        }

        var editProfBtn = document.getElementById('jt-edit-profile-btn');
        if (editProfBtn && typeof window.editProfile !== 'function') {
            editProfBtn.addEventListener('click', function () {
                window.location.href = '/Settings';
            });
        }

        document.addEventListener('click', function (e) {
            if (notifPanel && !notifPanel.hidden && !notifPanel.contains(e.target) && (!notifBtn || !notifBtn.contains(e.target))) {
                notifPanel.hidden = true;
            }
            if (profileMenu && !profileMenu.hidden && !profileMenu.contains(e.target) && (!profileBtn || !profileBtn.contains(e.target))) {
                profileMenu.hidden = true;
            }
            if (header && header.classList.contains('jt-nav-open') && !header.contains(e.target)) {
                header.classList.remove('jt-nav-open');
                if (navToggle) navToggle.setAttribute('aria-expanded', 'false');
            }
        });
    }

    window.jtAuth = {
        getToken: getToken,
        isAuthenticated: isAuthenticated,
        setSession: setSession,
        clearSession: clearSession,
        requireAuth: requireAuth,
        logout: logout,
        parseErrorMessage: parseErrorMessage
    };
    window.jtFetch = jtFetch;
    window.jtNotifications = {
        refresh: refreshNotifications,
        render: renderNotifications
    };
    window.showToast = showToast;
    window.showConfirm = showConfirm;
    window.showPromptModal = showPromptModal;

    document.addEventListener('DOMContentLoaded', function () {
        initSharedHeader();
        if (window.location.pathname !== '/Login' && isAuthenticated()) {
            connectSseIfAuthenticated();
            refreshNotifications();
        }
    });

    window.addEventListener('jt:languagechange', function () {
        renderNotifications();
    });

    if (window.location.pathname !== '/Login') {
        window.addEventListener('pagehide', closeSse);
        window.addEventListener('beforeunload', closeSse);
        window.addEventListener('pageshow', function (event) {
            if (event.persisted && isAuthenticated()) {
                connectSseIfAuthenticated();
                refreshNotifications();
            }
        });
        document.addEventListener('visibilitychange', function () {
            if (document.visibilityState === 'visible' && isAuthenticated()) {
                refreshNotifications();
            }
        });
        setInterval(function () {
            if (document.visibilityState === 'visible' && isAuthenticated()) {
                refreshNotifications();
            }
        }, 60000);
    }
}());
