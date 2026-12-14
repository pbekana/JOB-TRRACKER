package com.job_tracker.job.tracker;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class FrontendSsrAndAssetIntegrationTests extends TestMysqlBase {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void allThymeleafPagesRenderWithoutErrorsAndIncludeUnifiedNavigationAndI18n() throws Exception {
        String[] appPages = {"/", "/Applications", "/Companies", "/Timeline", "/Settings", "/Contacts", "/Resources", "/About", "/Home"};
        for (String path : appPages) {
            mockMvc.perform(get(path))
                    .andExpect(status().isOk())
                    .andExpect(content().contentTypeCompatibleWith(MediaType.TEXT_HTML))
                    .andExpect(content().string(containsString("/css/common.css")))
                    .andExpect(content().string(containsString("/js/i18n.js")))
                    .andExpect(content().string(containsString("/js/notifications.js")))
                    .andExpect(content().string(containsString("href=\"/Timeline\"")))
                    .andExpect(content().string(containsString("id=\"jt-notif-btn\"")));
        }

        // Verify Login page includes i18n, notifications, language toggle, and no error
        mockMvc.perform(get("/Login"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("/css/common.css")))
                .andExpect(content().string(containsString("/js/i18n.js")))
                .andExpect(content().string(containsString("id=\"jt-lang-toggle\"")));

        // Verify Timeline-specific controls (standalone Export PDF button, search input)
        mockMvc.perform(get("/Timeline"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("id=\"timeline-export-pdf-btn\"")))
                .andExpect(content().string(containsString("id=\"timeline-search-input\"")));

        // Verify Applications page has interview time input and inline timeline container
        mockMvc.perform(get("/Applications"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("id=\"interview-time\"")))
                .andExpect(content().string(containsString("id=\"app-inline-timeline\"")));

        // Verify Companies page does not ship hardcoded fake job cards (renders real user cards via JS)
        mockMvc.perform(get("/Companies"))
                .andExpect(status().isOk())
                .andExpect(content().string(not(containsString("Software Engineer"))))
                .andExpect(content().string(containsString("data-status=\"APPLIED\"")))
                .andExpect(content().string(containsString("data-status=\"HIRED\"")));

        // Verify Settings page includes language and timezone selectors
        mockMvc.perform(get("/Settings"))
                .andExpect(status().isOk())
                .andExpect(content().string(containsString("id=\"language\"")))
                .andExpect(content().string(containsString("id=\"timezone\"")))
                .andExpect(content().string(containsString("id=\"detect-tz-btn\"")));
    }

    @Test
    void allSharedAndPageStaticAssetsServeSuccessfully() throws Exception {
        String[] assets = {
                "/css/common.css",
                "/css/Timeline.css",
                "/css/companies.css",
                "/css/application.css",
                "/css/JOBTRACKER.css",
                "/css/settings.css",
                "/css/Login.css",
                "/css/contacts.css",
                "/css/resources.css",
                "/js/i18n.js",
                "/js/notifications.js",
                "/js/Timeline.js",
                "/js/companies.js",
                "/js/application.js",
                "/js/JOB_TRACKER.js",
                "/js/Login.js",
                "/js/darkmode.js",
                "/images/default-company.png"
        };

        for (String asset : assets) {
            mockMvc.perform(get(asset))
                    .andExpect(status().isOk());
        }
    }
}
