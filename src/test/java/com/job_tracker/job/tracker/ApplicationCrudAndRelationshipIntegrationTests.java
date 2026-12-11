package com.job_tracker.job.tracker;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ApplicationCrudAndRelationshipIntegrationTests extends TestMysqlBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private LoginRepository loginRepository;

    @Autowired
    private AppRepository appRepository;

    @Autowired
    private CompRepository compRepository;

    @Autowired
    private ImageRepository imageRepository;

    private String token;

    @BeforeEach
    void setup() throws Exception {
        compRepository.deleteAll();
        appRepository.deleteAll();
        imageRepository.deleteAll();
        loginRepository.deleteAll();

        MvcResult res = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"crud@example.com\",\"password\":\"CrudPass12345!\"}"))
                .andExpect(status().isCreated())
                .andReturn();
        token = objectMapper.readTree(res.getResponse().getContentAsString()).get("token").asText();
    }

    @Test
    void fullCrudLongTextAndValidationWorkAgainstMysql() throws Exception {
        String longDescription = "D".repeat(1200);
        String longNotes = "N".repeat(600);

        String createBody = objectMapper.writeValueAsString(new java.util.LinkedHashMap<>() {{
            put("company", "Stripe");
            put("jobTitle", "Staff Backend Engineer");
            put("description", longDescription);
            put("appLink", "https://stripe.com/jobs/123");
            put("interviewDate", "2026-12-20");
            put("notes", longNotes);
            put("status", "APPLIED");
            put("createKanbanCard", false);
        }});

        MvcResult createRes = mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(createBody))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.description").value(longDescription))
                .andExpect(jsonPath("$.notes").value(longNotes))
                .andExpect(jsonPath("$.kanbanCardId").isEmpty())
                .andReturn();

        long appId = objectMapper.readTree(createRes.getResponse().getContentAsString()).get("id").asLong();

        // GET by ID
        mockMvc.perform(get("/api/applications/" + appId).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.company").value("Stripe"));

        // PUT full update
        String putBody = objectMapper.writeValueAsString(new java.util.LinkedHashMap<>() {{
            put("company", "Stripe Inc");
            put("jobTitle", "Principal Engineer");
            put("description", "Updated " + longDescription);
            put("appLink", "https://stripe.com/jobs/456");
            put("interviewDate", "2026-12-28");
            put("notes", "Updated notes");
            put("status", "INTERVIEWING");
        }});
        mockMvc.perform(put("/api/applications/" + appId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(putBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.jobTitle").value("Principal Engineer"))
                .andExpect(jsonPath("$.status").value("INTERVIEWING"));

        // PATCH partial update
        mockMvc.perform(patch("/api/applications/" + appId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"OFFER\",\"notes\":\"Offer received\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("OFFER"))
                .andExpect(jsonPath("$.notes").value("Offer received"))
                .andExpect(jsonPath("$.company").value("Stripe Inc"));

        // Invalid input returns 400
        mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"\",\"jobTitle\":\"Eng\",\"appLink\":\"javascript:alert(1)\",\"interviewDate\":\"bad-date\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors").exists());

        // Nonexistent ID returns 404
        mockMvc.perform(get("/api/applications/999999").header("Authorization", "Bearer " + token))
                .andExpect(status().isNotFound());

        // DELETE removes application cleanly
        mockMvc.perform(delete("/api/applications/" + appId).header("Authorization", "Bearer " + token))
                .andExpect(status().isNoContent());
        mockMvc.perform(get("/api/applications/" + appId).header("Authorization", "Bearer " + token))
                .andExpect(status().isNotFound());
    }

    @Test
    void filteringSortingAndPaginationWorkServerSide() throws Exception {
        createApp("Alpha", "Java Dev", "APPLIED", "2026-12-15", "Spring");
        createApp("Beta", "Frontend Dev", "INTERVIEWING", "2026-12-20", "React");
        createApp("Gamma", "Backend Lead", "INTERVIEWING", "2026-12-22", "Spring Boot");

        mockMvc.perform(get("/api/applications?status=INTERVIEWING&page=0&size=1&sort=company,asc")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalElements").value(2))
                .andExpect(jsonPath("$.totalPages").value(2))
                .andExpect(jsonPath("$.content[0].company").value("Beta"));

        mockMvc.perform(get("/api/applications?keyword=spring&company=gam")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalElements").value(1))
                .andExpect(jsonPath("$.content[0].company").value("Gamma"));

        mockMvc.perform(get("/api/applications?interviewDate=2026-12-20&jobTitle=Front")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalElements").value(1))
                .andExpect(jsonPath("$.content[0].company").value("Beta"));

        // Invalid sort property rejected with 400
        mockMvc.perform(get("/api/applications?sort=owner,asc")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isBadRequest());
    }

    @Test
    void appUserAndCompUserRelationshipSyncAndDeleteSafely() throws Exception {
        // 1. Create application without Kanban card, then link a Kanban card via POST /api/jobs
        long appId = createApp("Delta", "Platform Eng", "APPLIED", "", "First note");

        MvcResult cardRes = mockMvc.perform(post("/api/jobs")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"applicationId\":" + appId + ",\"notes\":\"Kanban linked\"}"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.applicationId").value(appId))
                .andExpect(jsonPath("$.title").value("Platform Eng - Delta"))
                .andExpect(jsonPath("$.status").value("APPLIED"))
                .andReturn();
        long cardId = objectMapper.readTree(cardRes.getResponse().getContentAsString()).get("id").asLong();

        // Duplicate Kanban card for same application fails with 409
        mockMvc.perform(post("/api/jobs")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"applicationId\":" + appId + "}"))
                .andExpect(status().isConflict());

        // Moving Kanban card to PHONE_SCREEN updates linked AppUser to INTERVIEWING
        mockMvc.perform(patch("/api/jobs/" + cardId + "/status")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"PHONE_SCREEN\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("PHONE_SCREEN"));

        mockMvc.perform(get("/api/applications/" + appId).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("INTERVIEWING"))
                .andExpect(jsonPath("$.kanbanStatus").value("PHONE_SCREEN"));

        // Patching AppUser to OFFER syncs Kanban card to OFFER
        mockMvc.perform(patch("/api/applications/" + appId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"OFFER\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.kanbanStatus").value("OFFER"));

        // Deleting Kanban card keeps AppUser intact and clears link
        mockMvc.perform(delete("/api/jobs/" + cardId).header("Authorization", "Bearer " + token))
                .andExpect(status().isNoContent());

        mockMvc.perform(get("/api/applications/" + appId).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.kanbanCardId").isEmpty());

        // 2. Deleting an AppUser cascades to delete its linked Kanban card cleanly
        MvcResult appWithCardRes = mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"company\":\"Epsilon\",\"jobTitle\":\"SRE\",\"status\":\"APPLIED\",\"createKanbanCard\":true}"))
                .andExpect(status().isCreated())
                .andReturn();
        JsonNode appWithCard = objectMapper.readTree(appWithCardRes.getResponse().getContentAsString());
        long app2Id = appWithCard.get("id").asLong();
        long card2Id = appWithCard.get("kanbanCardId").asLong();

        mockMvc.perform(delete("/api/applications/" + app2Id).header("Authorization", "Bearer " + token))
                .andExpect(status().isNoContent());

        assertThat(compRepository.findById(card2Id)).isEmpty();
    }

    @Test
    void concurrentApplicationCreationsPersistAllRecordsSafely() throws Exception {
        int threads = 5;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Callable<Integer>> tasks = new ArrayList<>();
        for (int i = 0; i < threads; i++) {
            final int idx = i;
            tasks.add(() -> mockMvc.perform(post("/api/applications")
                            .header("Authorization", "Bearer " + token)
                            .contentType(MediaType.APPLICATION_JSON)
                            .content("{\"company\":\"Concurrent-" + idx + "\",\"jobTitle\":\"Engineer\",\"status\":\"APPLIED\"}"))
                    .andReturn().getResponse().getStatus());
        }
        List<Future<Integer>> futures = pool.invokeAll(tasks);
        pool.shutdown();
        for (Future<Integer> f : futures) {
            assertThat(f.get()).isEqualTo(201);
        }

        mockMvc.perform(get("/api/stats").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(threads));
    }

    private long createApp(String company, String title, String status, String interviewDate, String notes) throws Exception {
        String body = objectMapper.writeValueAsString(new java.util.LinkedHashMap<>() {{
            put("company", company);
            put("jobTitle", title);
            put("status", status);
            put("interviewDate", interviewDate);
            put("notes", notes);
        }});
        MvcResult res = mockMvc.perform(post("/api/applications")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString()).get("id").asLong();
    }
}
