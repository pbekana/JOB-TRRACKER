document.addEventListener("DOMContentLoaded", async () => {
  const signupSection = document.querySelector(".SIGNIN button");
  const loginSection = document.querySelector(".LOGIN button");

  const signupBtnHeader = document.querySelector(".signup button");
  const loginBtnHeader = document.querySelector(".login button");

  const demo = document.getElementById("demo");
  const sessionBanner = document.getElementById("auth-session-banner");
  const signedInEmailEl = document.getElementById("signed-in-email");
  const logoutBtn = document.getElementById("logout-btn");

  const cloud_container = document.querySelector(".cloud-container");
  const Export = document.querySelector(".Export");
  const Export_pdf = document.querySelector(".Export-pdf");
  const data_container = document.querySelector(".data-container");
  const security_container = document.querySelector(".security-container");
  const passwordSection = document.querySelector(".password");
  const Delete = document.querySelector(".Delete");

  const accountSections = [
    cloud_container, Export, Export_pdf, data_container, security_container, passwordSection, Delete
  ];

  let currentUser = null;

  function showAuthenticatedUI(user) {
    currentUser = user;
    accountSections.forEach(el => {
      if (el) el.classList.remove("hidden");
    });
    if (sessionBanner && signedInEmailEl) {
      signedInEmailEl.textContent = user.email;
      sessionBanner.classList.remove("hidden");
    }
  }

  function hideAuthenticatedUI() {
    currentUser = null;
    accountSections.forEach(el => {
      if (el) el.classList.add("hidden");
    });
    if (sessionBanner) {
      sessionBanner.classList.add("hidden");
    }
  }

  hideAuthenticatedUI();

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function csvCell(val) {
    const str = val == null ? "" : String(val);
    return '"' + str.replace(/"/g, '""') + '"';
  }

  // ---------------- Auth Form ----------------
  function ensureAuthForm(mode) {
    let form = document.getElementById("authForm");
    if (!form) {
      form = document.createElement("form");
      form.id = "authForm";
      form.style.display = "flex";
      form.style.flexDirection = "column";
      form.style.gap = "8px";
      form.style.maxWidth = "340px";

      const emailLabel = document.createElement("label");
      emailLabel.setAttribute("for", "fid");
      emailLabel.textContent = "Email:";

      const emailInput = document.createElement("input");
      emailInput.type = "email";
      emailInput.id = "fid";
      emailInput.name = "email";
      emailInput.required = true;
      emailInput.placeholder = "Enter your email";

      const passLabel = document.createElement("label");
      passLabel.setAttribute("for", "sid");
      passLabel.textContent = "Password (min 8 characters):";

      const passInput = document.createElement("input");
      passInput.type = "password";
      passInput.id = "sid";
      passInput.name = "password";
      passInput.required = true;
      passInput.placeholder = "Enter your password";

      const actions = document.createElement("div");
      actions.style.display = "flex";
      actions.style.gap = "8px";

      const registerBtn = document.createElement("button");
      registerBtn.type = "button";
      registerBtn.id = "registerSubmitBtn";
      registerBtn.textContent = "Register";

      const loginBtn = document.createElement("button");
      loginBtn.type = "button";
      loginBtn.id = "loginSubmitBtn";
      loginBtn.textContent = "Login";

      actions.append(registerBtn, loginBtn);
      form.append(emailLabel, emailInput, passLabel, passInput, actions);
      demo.appendChild(form);

      registerBtn.addEventListener("click", submitRegister);
      loginBtn.addEventListener("click", submitLogin);
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        if (form.dataset.mode === "register") {
          submitRegister();
        } else {
          submitLogin();
        }
      });
    }
    form.dataset.mode = mode || "login";
    const emailEl = document.getElementById("fid");
    if (emailEl) emailEl.focus();
  }

  async function submitRegister() {
    const email = (document.getElementById("fid")?.value || "").trim();
    const password = document.getElementById("sid")?.value || "";
    if (!email) {
      window.showToast("Please enter an email.", "warning");
      return;
    }
    if (password.length < 8) {
      window.showToast("Password must be at least 8 characters.", "warning");
      return;
    }

    try {
      const res = await window.jtFetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
        skipRedirect: true
      });
      if (!res.ok) {
        throw new Error(await window.jtAuth.parseErrorMessage(res));
      }
      const auth = await res.json();
      window.jtAuth.setSession(auth);
      showAuthenticatedUI(auth.user);
      window.showToast("Account created and signed in.", "success");
    } catch (err) {
      window.showToast("Registration failed: " + err.message, "error");
    }
  }

  async function submitLogin() {
    const emailInput = document.getElementById("fid");
    const passInput = document.getElementById("sid");
    if (!emailInput || !passInput) {
      ensureAuthForm("login");
      window.showToast("Enter your email and password to log in.", "info");
      return;
    }
    const email = emailInput.value.trim();
    const password = passInput.value;
    if (!email || !password) {
      window.showToast("Please enter email and password.", "warning");
      return;
    }

    try {
      const res = await window.jtFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
        skipRedirect: true
      });
      if (!res.ok) {
        throw new Error(await window.jtAuth.parseErrorMessage(res));
      }
      const auth = await res.json();
      window.jtAuth.setSession(auth);
      showAuthenticatedUI(auth.user);
      window.showToast("Login successful.", "success");
    } catch (err) {
      window.showToast("Login failed: " + err.message, "error");
    }
  }

  if (signupBtnHeader) {
    signupBtnHeader.addEventListener("click", (e) => {
      e.preventDefault();
      ensureAuthForm("register");
    });
  }
  if (loginBtnHeader) {
    loginBtnHeader.addEventListener("click", (e) => {
      e.preventDefault();
      if (!document.getElementById("authForm")) {
        ensureAuthForm("login");
      } else {
        submitLogin();
      }
    });
  }
  if (signupSection) {
    signupSection.addEventListener("click", (e) => {
      e.preventDefault();
      ensureAuthForm("register");
    });
  }
  if (loginSection) {
    loginSection.addEventListener("click", (e) => {
      e.preventDefault();
      if (!document.getElementById("authForm")) {
        ensureAuthForm("login");
      } else {
        submitLogin();
      }
    });
  }
  if (logoutBtn) {
    logoutBtn.addEventListener("click", () => window.jtAuth.logout());
  }

  // Restore existing authenticated session if valid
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

  // ---------------- Cloud toggle ----------------
  const cloudToggle = document.querySelector(".cloud-container input[type='checkbox']");
  if (cloudToggle) {
    cloudToggle.addEventListener("change", () => {
      window.showToast(
        cloudToggle.checked ? "Cloud Sync Enabled (demo only)" : "Cloud Sync Disabled",
        "info"
      );
    });
  }

  // ---------------- Export Applications CSV (never passwords) ----------------
  const exportCsvBtn = document.querySelector(".export-btnContainer button");
  if (exportCsvBtn) {
    exportCsvBtn.addEventListener("click", async (e) => {
      e.preventDefault();
      if (!currentUser) {
        window.showToast("Please sign in first.", "warning");
        return;
      }
      try {
        const res = await window.jtFetch("/api/applications?size=100");
        if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
        const page = await res.json();
        const apps = Array.isArray(page.content) ? page.content : [];
        const header = ["ID", "Company", "Job Title", "Status", "Interview Date", "Application Link", "Notes"];
        const rows = apps.map(a => [a.id, a.company, a.jobTitle, a.status, a.interviewDate, a.appLink, a.notes]);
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
        window.showToast("Export failed: " + err.message, "error");
      }
    });
  }

  // ---------------- Export Applications PDF ----------------
  const exportPdfBtn = document.querySelector(".export-btnPdf button");
  if (exportPdfBtn) {
    exportPdfBtn.addEventListener("click", async (e) => {
      e.preventDefault();
      if (!currentUser) {
        window.showToast("Please sign in first.", "warning");
        return;
      }
      try {
        const res = await window.jtFetch("/api/applications?size=100");
        if (!res.ok) throw new Error(await window.jtAuth.parseErrorMessage(res));
        const page = await res.json();
        const apps = Array.isArray(page.content) ? page.content : [];

        const pdfWindow = window.open("", "_blank");
        if (!pdfWindow) return;
        const rowsHtml = apps.map(a =>
          `<tr><td>${escapeHtml(a.company)}</td><td>${escapeHtml(a.jobTitle)}</td><td>${escapeHtml(a.status)}</td><td>${escapeHtml(a.interviewDate)}</td><td>${escapeHtml(a.notes)}</td></tr>`
        ).join("");
        pdfWindow.document.write(
          `<h1>JobTracker Applications (${escapeHtml(currentUser.email)})</h1>` +
          `<table border="1" cellpadding="6" cellspacing="0"><thead><tr><th>Company</th><th>Job Title</th><th>Status</th><th>Interview</th><th>Notes</th></tr></thead><tbody>${rowsHtml}</tbody></table>`
        );
        pdfWindow.document.close();
        pdfWindow.print();
      } catch (err) {
        window.showToast("PDF export failed: " + err.message, "error");
      }
    });
  }

  // ---------------- Change password ----------------
  const changePassBtn = document.querySelector(".password-btnContainer button");
  if (changePassBtn) {
    changePassBtn.addEventListener("click", (e) => {
      e.preventDefault();
      if (!currentUser) {
        window.showToast("Please sign in first.", "warning");
        return;
      }

      const fields = currentUser.authProvider === "LOCAL"
        ? [
            { label: "Current Password", type: "password", placeholder: "Enter current password", required: true },
            { label: "New Password (min 8 chars)", type: "password", placeholder: "Enter new password", required: true }
          ]
        : [
            { label: "New Password (min 8 chars)", type: "password", placeholder: "Enter new password", required: true }
          ];

      window.showPromptModal(
        fields,
        async function (vals) {
          const payload = currentUser.authProvider === "LOCAL"
            ? { currentPassword: vals[0], newPassword: vals[1] }
            : { currentPassword: "", newPassword: vals[0] };

          if ((payload.newPassword || "").length < 8) {
            window.showToast("New password must be at least 8 characters.", "warning");
            return;
          }

          const res = await window.jtFetch("/api/auth/password", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          if (res.ok) {
            window.showToast("Password updated!", "success");
          } else {
            window.showToast("Failed to update password: " + await window.jtAuth.parseErrorMessage(res), "error");
          }
        },
        null
      );
    });
  }

  // ---------------- Delete account ----------------
  const deleteBtn = document.querySelector(".delete-btnContainer button");
  if (deleteBtn) {
    deleteBtn.addEventListener("click", (e) => {
      e.preventDefault();
      if (!currentUser) {
        window.showToast("Please sign in first.", "warning");
        return;
      }

      window.showConfirm(
        "Are you sure you want to delete your account and all associated applications? This cannot be undone.",
        async function () {
          const res = await window.jtFetch("/api/auth/account", { method: "DELETE" });
          if (res.ok) {
            window.jtAuth.clearSession();
            window.showToast("Account deleted.", "success");
            location.reload();
          } else {
            window.showToast("Failed to delete account: " + await window.jtAuth.parseErrorMessage(res), "error");
          }
        },
        null
      );
    });
  }

  // ---------------- Google Login (only when configured on backend) ----------------
  const googleClientId = (document.body.dataset.googleClientId || "").trim();
  const googleBtnContainer = document.getElementById("google-signin-btn");
  if (googleClientId && googleBtnContainer && typeof google !== "undefined" && google.accounts && google.accounts.id) {
    google.accounts.id.initialize({
      client_id: googleClientId,
      callback: async function (response) {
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
          window.showToast("Google sign-in successful.", "success");
        } catch (err) {
          window.showToast("Google sign-in failed: " + err.message, "error");
        }
      }
    });
    google.accounts.id.renderButton(googleBtnContainer, {
      theme: "outline",
      size: "large",
      width: 250
    });
  }
});
