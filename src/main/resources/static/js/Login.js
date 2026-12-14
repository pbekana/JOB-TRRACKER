document.addEventListener("DOMContentLoaded", async () => {
    const signupBtnHeader = document.getElementById("header-signup-btn");
    const loginBtnHeader = document.getElementById("header-login-btn");
    const modeSignupBtn = document.getElementById("mode-signup-btn");
    const modeLoginBtn = document.getElementById("mode-login-btn");

    const demo = document.getElementById("demo");
    const sessionBanner = document.getElementById("auth-session-banner");
    const signedInEmailEl = document.getElementById("signed-in-email");
    const logoutBtn = document.getElementById("logout-btn");
    const accountToolsCard = document.getElementById("account-tools-card");

    let currentUser = null;

    function tr(key, vars, fallback) {
        if (window.jtI18n && typeof window.jtI18n.t === "function") {
            const val = window.jtI18n.t(key, vars);
            if (val !== key) return val;
        }
        return fallback || key;
    }

    function showAuthenticatedUI(user) {
        currentUser = user;
        if (accountToolsCard) accountToolsCard.classList.remove("hidden");
        if (sessionBanner && signedInEmailEl) {
            signedInEmailEl.textContent = user.email;
            sessionBanner.classList.remove("hidden");
        }
        if (window.jtI18n) {
            window.jtI18n.syncFromUser(user);
        }
    }

    function hideAuthenticatedUI() {
        currentUser = null;
        if (accountToolsCard) accountToolsCard.classList.add("hidden");
        if (sessionBanner) sessionBanner.classList.add("hidden");
    }

    hideAuthenticatedUI();

    function csvCell(val) {
        const str = val == null ? "" : String(val);
        return '"' + str.replace(/"/g, '""') + '"';
    }

    function ensureAuthForm(mode) {
        let form = document.getElementById("authForm");
        if (!form) {
            form = document.createElement("form");
            form.id = "authForm";
            form.className = "auth-form";

            const emailLabel = document.createElement("label");
            emailLabel.setAttribute("for", "fid");
            emailLabel.setAttribute("data-i18n", "login.emailLabel");
            emailLabel.textContent = tr("login.emailLabel", null, "Email:");

            const emailInput = document.createElement("input");
            emailInput.type = "email";
            emailInput.id = "fid";
            emailInput.name = "email";
            emailInput.required = true;
            emailInput.setAttribute("data-i18n-placeholder", "login.emailPlaceholder");
            emailInput.placeholder = tr("login.emailPlaceholder", null, "Enter your email");

            const passLabel = document.createElement("label");
            passLabel.setAttribute("for", "sid");
            passLabel.setAttribute("data-i18n", "login.passwordLabel");
            passLabel.textContent = tr("login.passwordLabel", null, "Password (min 8 characters):");

            const passInput = document.createElement("input");
            passInput.type = "password";
            passInput.id = "sid";
            passInput.name = "password";
            passInput.required = true;
            passInput.setAttribute("data-i18n-placeholder", "login.passwordPlaceholder");
            passInput.placeholder = tr("login.passwordPlaceholder", null, "Enter your password");

            const actions = document.createElement("div");
            actions.className = "auth-form-actions";

            const loginBtn = document.createElement("button");
            loginBtn.type = "button";
            loginBtn.id = "loginSubmitBtn";
            loginBtn.className = "jt-btn-primary";
            loginBtn.setAttribute("data-i18n", "login.loginBtn");
            loginBtn.textContent = tr("login.loginBtn", null, "Login");

            const registerBtn = document.createElement("button");
            registerBtn.type = "button";
            registerBtn.id = "registerSubmitBtn";
            registerBtn.className = "jt-btn-secondary";
            registerBtn.setAttribute("data-i18n", "login.registerBtn");
            registerBtn.textContent = tr("login.registerBtn", null, "Register");

            actions.append(loginBtn, registerBtn);
            form.append(emailLabel, emailInput, passLabel, passInput, actions);
            demo.appendChild(form);

            registerBtn.addEventListener("click", submitRegister);
            loginBtn.addEventListener("click", submitLogin);
            form.addEventListener("submit", e => {
                e.preventDefault();
                if (form.dataset.mode === "register") submitRegister();
                else submitLogin();
            });
        }
        form.dataset.mode = mode || "login";
        const emailEl = document.getElementById("fid");
        if (emailEl) emailEl.focus();
    }

    async function submitRegister() {
        const email = (document.getElementById("fid")?.value || "").trim();
        const password = document.getElementById("sid")?.value || "";
        if (!email || password.length < 8) {
            window.showToast(tr("login.passwordLabel", null, "Enter email and at least 8 character password."), "warning");
            return;
        }
        try {
            const res = await window.jtFetch("/api/auth/register", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email, password }),
                skipRedirect: true
            });
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            const auth = await res.json();
            window.jtAuth.setSession(auth);
            showAuthenticatedUI(auth.user);
            window.showToast(tr("login.accountCreated", null, "Account created and signed in."), "success");
        } catch (err) {
            window.showToast(err.message, "error");
        }
    }

    async function submitLogin() {
        const emailInput = document.getElementById("fid");
        const passInput = document.getElementById("sid");
        if (!emailInput || !passInput) {
            ensureAuthForm("login");
            return;
        }
        const email = emailInput.value.trim();
        const password = passInput.value;
        if (!email || !password) {
            window.showToast(tr("login.signInPrompt", null, "Please enter email and password."), "warning");
            return;
        }
        try {
            const res = await window.jtFetch("/api/auth/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email, password }),
                skipRedirect: true
            });
            if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
            const auth = await res.json();
            window.jtAuth.setSession(auth);
            showAuthenticatedUI(auth.user);
            window.showToast(tr("login.loginSuccess", null, "Login successful."), "success");
        } catch (err) {
            window.showToast(err.message, "error");
        }
    }

    if (signupBtnHeader) signupBtnHeader.addEventListener("click", () => ensureAuthForm("register"));
    if (modeSignupBtn) modeSignupBtn.addEventListener("click", () => ensureAuthForm("register"));
    if (loginBtnHeader) loginBtnHeader.addEventListener("click", () => ensureAuthForm("login"));
    if (modeLoginBtn) modeLoginBtn.addEventListener("click", () => ensureAuthForm("login"));
    if (logoutBtn) logoutBtn.addEventListener("click", () => window.jtAuth.logout());

    try {
        const meRes = await window.jtFetch("/api/auth/me", { skipRedirect: true });
        if (meRes.ok) {
            const user = await meRes.json();
            showAuthenticatedUI(user);
        } else {
            window.jtAuth.clearSession();
            ensureAuthForm("login");
        }
    } catch (_) {
        ensureAuthForm("login");
    }

    const cloudToggle = document.getElementById("cloud-sync-toggle");
    if (cloudToggle) {
        cloudToggle.addEventListener("change", () => {
            window.showToast(cloudToggle.checked ? "Cloud Sync Enabled" : "Cloud Sync Disabled", "info");
        });
    }

    const exportCsvBtn = document.getElementById("export-csv-btn");
    if (exportCsvBtn) {
        exportCsvBtn.addEventListener("click", async () => {
            if (!currentUser) return window.showToast(tr("login.signInPrompt"), "warning");
            try {
                const res = await window.jtFetch("/api/applications?size=100");
                if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
                const page = await res.json();
                const apps = Array.isArray(page.content) ? page.content : [];
                const header = ["ID", "Company", "Job Title", "Status", "Interview Date", "Interview Time", "Application Link", "Notes"];
                const rows = apps.map(a => [a.id, a.company, a.jobTitle, a.status, a.interviewDate, a.interviewTime, a.appLink, a.notes]);
                const csv = [header, ...rows].map(r => r.map(csvCell).join(",")).join("\n");

                const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
                const link = document.createElement("a");
                link.href = URL.createObjectURL(blob);
                link.download = "applications.csv";
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                URL.revokeObjectURL(link.href);
            } catch (err) {
                window.showToast(err.message, "error");
            }
        });
    }

    const exportPdfBtn = document.getElementById("export-pdf-btn");
    if (exportPdfBtn) {
        exportPdfBtn.addEventListener("click", async () => {
            if (!currentUser) return window.showToast(tr("login.signInPrompt"), "warning");
            try {
                const lang = window.jtI18n ? window.jtI18n.getLanguage() : "en";
                const res = await window.jtFetch("/api/timeline/export/pdf?lang=" + encodeURIComponent(lang));
                if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = "job-tracker-timeline.pdf";
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                URL.revokeObjectURL(url);
                window.showToast(tr("timeline.exportSuccess", null, "PDF exported."), "success");
            } catch (err) {
                window.showToast(err.message, "error");
            }
        });
    }

    const changePassBtn = document.getElementById("change-password-btn");
    if (changePassBtn) {
        changePassBtn.addEventListener("click", () => {
            if (!currentUser) return window.showToast(tr("login.signInPrompt"), "warning");
            const fields = currentUser.authProvider === "LOCAL"
                ? [
                    { label: "Current Password", type: "password", required: true },
                    { label: "New Password (min 8 chars)", type: "password", required: true }
                ]
                : [{ label: "New Password (min 8 chars)", type: "password", required: true }];

            window.showPromptModal(fields, async vals => {
                const payload = currentUser.authProvider === "LOCAL"
                    ? { currentPassword: vals[0], newPassword: vals[1] }
                    : { currentPassword: "", newPassword: vals[0] };
                const res = await window.jtFetch("/api/auth/password", {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });
                if (res.ok) window.showToast(tr("login.passwordUpdated", null, "Password updated!"), "success");
                else window.showToast(await window.jtAuth.parseErrorMessage(res), "error");
            });
        });
    }

    const deleteBtn = document.getElementById("delete-account-btn");
    if (deleteBtn) {
        deleteBtn.addEventListener("click", () => {
            if (!currentUser) return window.showToast(tr("login.signInPrompt"), "warning");
            window.showConfirm(
                tr("login.deleteAccountConfirm", null, "Delete your account and all associated applications?"),
                async () => {
                    const res = await window.jtFetch("/api/auth/account", { method: "DELETE" });
                    if (res.ok) {
                        window.jtAuth.clearSession();
                        window.showToast(tr("login.accountDeleted", null, "Account deleted."), "success");
                        location.reload();
                    } else {
                        window.showToast(await window.jtAuth.parseErrorMessage(res), "error");
                    }
                }
            );
        });
    }

    const googleClientId = (document.body.dataset.googleClientId || "").trim();
    const googleBtnContainer = document.getElementById("google-signin-btn");
    if (googleClientId && googleBtnContainer && typeof google !== "undefined" && google.accounts && google.accounts.id) {
        google.accounts.id.initialize({
            client_id: googleClientId,
            callback: async response => {
                try {
                    const res = await window.jtFetch("/api/auth/google", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ idToken: response.credential }),
                        skipRedirect: true
                    });
                    if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
                    const auth = await res.json();
                    window.jtAuth.setSession(auth);
                    showAuthenticatedUI(auth.user);
                    window.showToast(tr("login.googleSuccess", null, "Google sign-in successful."), "success");
                } catch (err) {
                    window.showToast(err.message, "error");
                }
            }
        });
        google.accounts.id.renderButton(googleBtnContainer, { theme: "outline", size: "large", width: 250 });
    }
});
