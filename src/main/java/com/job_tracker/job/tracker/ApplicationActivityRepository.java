package com.job_tracker.job.tracker;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface ApplicationActivityRepository extends JpaRepository<ApplicationActivity, Long> {

    @Query("""
            SELECT act FROM ApplicationActivity act
            JOIN FETCH act.application app
            WHERE act.owner.id = :ownerId
            ORDER BY act.occurredAt ASC, act.id ASC
            """)
    List<ApplicationActivity> findAllByOwnerWithApplication(@Param("ownerId") Long ownerId);

    @Query("""
            SELECT act FROM ApplicationActivity act
            JOIN FETCH act.application app
            WHERE act.owner.id = :ownerId AND app.id = :applicationId
            ORDER BY act.occurredAt ASC, act.id ASC
            """)
    List<ApplicationActivity> findAllByOwnerAndApplicationId(
            @Param("ownerId") Long ownerId,
            @Param("applicationId") Long applicationId
    );

    boolean existsByApplicationIdAndEventType(Long applicationId, TimelineEventType eventType);

    boolean existsByApplicationIdAndEventTypeAndEventDateAndEventTime(
            Long applicationId,
            TimelineEventType eventType,
            String eventDate,
            String eventTime
    );
}
