package com.job_tracker.job.tracker;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import javax.sql.DataSource;
import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class SseAndConnectionPoolIntegrationTests extends TestMysqlBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private DataSource dataSource;

    @Autowired
    private NotificationService notificationService;

    @Autowired
    private CompRepository compRepository;

    @Autowired
    private AppRepository appRepository;

    @Autowired
    private ImageRepository imageRepository;

    @Autowired
    private LoginRepository loginRepository;

    private String token;

    @BeforeEach
    void setup() throws Exception {
        notificationService.closeAllEmitters();
        compRepository.deleteAll();
        appRepository.deleteAll();
        imageRepository.deleteAll();
        loginRepository.deleteAll();

        MvcResult regRes = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"sse@example.com\",\"password\":\"SsePass123!\"}"))
                .andExpect(status().isCreated())
                .andReturn();
        token = objectMapper.readTree(regRes.getResponse().getContentAsString()).get("token").asText();
    }

    @Test
    void openingManySseStreamsDoesNotLeakHikariConnectionsAndCompletesCleanly() throws Exception {
        List<MvcResult> sseResults = new ArrayList<>();
        for (int i = 0; i < 15; i++) {
            MvcResult asyncRes = mockMvc.perform(get("/api/notifications/stream")
                            .header("Authorization", "Bearer " + token))
                    .andExpect(status().isOk())
                    .andExpect(request().asyncStarted())
                    .andReturn();
            sseResults.add(asyncRes);
        }

        if (dataSource instanceof HikariDataSource hikari) {
            assertThat(hikari.getHikariPoolMXBean().getActiveConnections()).isZero();
        }

        // Subsequent DB-backed endpoints must respond without pool exhaustion
        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("sse@example.com"));

        mockMvc.perform(get("/api/dashboard").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalApplications").value(0));

        // Creating an application broadcasts post-commit without throwing or holding locks
        mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"Acme\",\"jobTitle\":\"Platform Engineer\",\"status\":\"APPLIED\"}"))
                .andExpect(status().isCreated());

        // Completing emitters allows async dispatches to complete with 200 OK and event payload
        notificationService.closeAllEmitters();
        MvcResult latest = sseResults.get(sseResults.size() - 1);
        mockMvc.perform(asyncDispatch(latest))
                .andExpect(status().isOk());
        assertThat(latest.getResponse().getContentAsString()).contains("Platform Engineer at Acme");
    }
}
