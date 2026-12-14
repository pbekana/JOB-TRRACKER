package com.job_tracker.job.tracker;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Collection;
import java.util.List;
import java.util.Optional;

public interface NotificationRepository extends JpaRepository<Notification, Long> {

    List<Notification> findTop50ByOwnerIdOrderByCreatedAtDescIdDesc(Long ownerId);

    List<Notification> findByOwnerIdAndReadFalseOrderByCreatedAtDescIdDesc(Long ownerId);

    long countByOwnerIdAndReadFalse(Long ownerId);

    boolean existsByOwnerIdAndDedupKey(Long ownerId, String dedupKey);

    Optional<Notification> findByIdAndOwnerId(Long id, Long ownerId);

    @Modifying
    @Query("DELETE FROM Notification n WHERE n.application.id = :appId AND n.type IN :types AND n.read = false")
    void deleteUnreadRemindersByApplicationId(
            @Param("appId") Long appId,
            @Param("types") Collection<NotificationType> types
    );
}
