// ================= Backend Dashboard Fetch =================
async function getDashboardData() {
    try {
        const response = await window.jtFetch("/api/dashboard");
        if (!response.ok) throw new Error(await window.jtAuth.parseErrorMessage(response));
        return await response.json();
    } catch (err) {
        console.error("Error fetching dashboard data:", err);
        return {
            totalApplications: 0,
            stages: { applied: 0, interviewing: 0, offer: 0, rejected: 0 }
        };
    }
}

// ================= Update Dashboard =================
async function updateDashboard() {
    const dashboardData = await getDashboardData();
    const stages = dashboardData.stages || {};

    document.querySelector(".tnum").textContent = dashboardData.totalApplications ?? 0;
    document.querySelector(".applied p:last-child").textContent = stages.applied ?? 0;
    document.querySelector(".interviewing p:last-child").textContent = stages.interviewing ?? 0;
    document.querySelector(".offer p:last-child").textContent = stages.offer ?? 0;
    document.querySelector(".rejected p:last-child").textContent = stages.rejected ?? 0;
}

// ================= Quick Actions =================
function setupQuickActions(user) {
    const profile = document.getElementById("prof-a");
    const username = document.getElementById("username");
    const userBio = document.getElementById("userBio");
    const profBtn = document.getElementById("prof-btn");
    const containerProfile = document.getElementById("container-profile");

    if (user && user.email && username) {
        username.textContent = user.email;
    }

    if (profile && containerProfile) {
        profile.addEventListener("click", (e) => {
            e.preventDefault();
            e.stopPropagation();
            containerProfile.hidden = !containerProfile.hidden;
        });

        document.addEventListener("click", (e) => {
            if (!containerProfile.contains(e.target) && e.target !== profile) {
                containerProfile.hidden = true;
            }
        });
    }

    if (profBtn) {
        profBtn.addEventListener("click", () => {
            window.showPromptModal(
                [
                    { label: "Name", placeholder: "John Doe" },
                    { label: "Bio", placeholder: "e.g. Web Developer" },
                    { label: "Image URL", placeholder: "https://..." }
                ],
                function (vals) {
                    if (vals[0] && username) username.textContent = vals[0];
                    if (vals[1] && userBio) userBio.textContent = vals[1];
                    if (vals[2] && /^https?:\/\//.test(vals[2].trim())) {
                        document.getElementById("img").src = vals[2].trim();
                    }
                }
            );
        });
    }
}

// ================= DOMContentLoaded =================
document.addEventListener("DOMContentLoaded", async () => {
    const user = await window.jtAuth.requireAuth();
    if (!user) return;

    const addBtn = document.querySelector(".fbutton button");
    const viewBtn = document.querySelector(".lbutton button");

    if (addBtn) {
        addBtn.addEventListener("click", (e) => {
            e.preventDefault();
            window.location.href = "/Applications";
        });
    }

    if (viewBtn) {
        viewBtn.addEventListener("click", () => {
            window.location.href = "/Applications";
        });
    }

    setupQuickActions(user);
    updateDashboard();
});
