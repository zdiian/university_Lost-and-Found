CREATE TABLE IF NOT EXISTS notifications (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    recipient_id INT UNSIGNED NOT NULL,
    lost_post_id INT UNSIGNED NOT NULL,
    found_post_id INT UNSIGNED NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_notifications_recipient FOREIGN KEY (recipient_id) REFERENCES users(id),
    CONSTRAINT fk_notifications_lost FOREIGN KEY (lost_post_id) REFERENCES posts(id),
    CONSTRAINT fk_notifications_found FOREIGN KEY (found_post_id) REFERENCES posts(id),
    CONSTRAINT uq_notifications_match UNIQUE (recipient_id, lost_post_id, found_post_id),
    INDEX ix_notifications_recipient_created (recipient_id, created_at DESC, id DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
