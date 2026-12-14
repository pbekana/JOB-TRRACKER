async function getDashboardData() {
    try {
        const response = await window.jtFetch("/api/dashboard");
        if (!response.ok) throw new Error(await window.jtAuth.parseErrorMessage(response));
        return await response.json();
    } catch (err) {
        console.error("Error fetching dashboard data:", err);
        return {
            totalApplications: 0,
            stages: { applied: 0, interviewing: 0, offer: 0, rejected: 0 },
            weeklyActivity: { mon: 0, tue: 0, wed: 0, thu: 0, fri: 0, sat: 0, sun: 0 }
        };
    }
}

async function updateDashboard() {
    const dashboardData = await getDashboardData();
    const stages = dashboardData.stages || {};
    const weekly = dashboardData.weeklyActivity || {};

    const totalEl = document.querySelector(".tnum");
    const appliedEl = document.querySelector(".applied p:last-child");
    const interviewingEl = document.querySelector(".interviewing p:last-child");
    const offerEl = document.querySelector(".offer p:last-child");
    const rejectedEl = document.querySelector(".rejected p:last-child");

    if (totalEl) totalEl.textContent = dashboardData.totalApplications ?? 0;
    if (appliedEl) appliedEl.textContent = stages.applied ?? 0;
    if (interviewingEl) interviewingEl.textContent = stages.interviewing ?? 0;
    if (offerEl) offerEl.textContent = stages.offer ?? 0;
    if (rejectedEl) rejectedEl.textContent = stages.rejected ?? 0;

    const days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
    const maxVal = Math.max(1, ...days.map(d => Number(weekly[d] || 0)));
    days.forEach(day => {
        const count = Number(weekly[day] || 0);
        const countEl = document.getElementById(`count-${day}`);
        const barEl = document.getElementById(`bar-${day}`);
        if (countEl) countEl.textContent = String(count);
        if (barEl) {
            const pct = count > 0 ? Math.max(12, Math.round((count / maxVal) * 100)) : 4;
            barEl.style.height = `${pct}%`;
        }
    });
}

document.addEventListener("DOMContentLoaded", async () => {
    const user = await window.jtAuth.requireAuth();
    if (!user) return;

    function updateGreeting() {
        const greetingEl = document.getElementById("welcome-greeting");
        if (!greetingEl) return;
        if (window.jtI18n && user.email) {
            greetingEl.textContent = window.jtI18n.t("dashboard.welcomeBack", { email: user.email });
        } else if (user.email) {
            greetingEl.textContent = "Welcome back, " + user.email;
        }
    }

    updateGreeting();
    window.addEventListener("jt:languagechange", updateGreeting);

    const addBtn = document.getElementById("dash-add-btn");
    const viewBtn = document.getElementById("dash-view-btn");
    if (addBtn) addBtn.addEventListener("click", () => { window.location.href = "/Applications"; });
    if (viewBtn) viewBtn.addEventListener("click", () => { window.location.href = "/Applications"; });

    await updateDashboard();
});
