package com.job_tracker.job.tracker;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class JobTrackerApplicationTests extends TestMysqlBase {

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Test
    void contextLoadsAndMigrationsAppliedCleanly() {
        List<String> tables = jdbcTemplate.queryForList("SHOW TABLES", String.class);
        assertThat(tables).contains("login_users", "app_user", "comp_user", "images", "flyway_schema_history");

        Integer v2Count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM flyway_schema_history WHERE version = '2' AND success = 1",
                Integer.class
        );
        assertThat(v2Count).isEqualTo(1);
    }
}
