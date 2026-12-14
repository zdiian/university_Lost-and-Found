-- 可选模块，依赖基础 user、item、message 表。仅在空白模块上执行一次。
-- 启用前备份并验证隔离副本。逐条 DDL 隐式提交，失败时停止并核对现状。
-- 回退先关闭 MAIL_ENABLED，再按 email_notice、item_email、user_email 顺序恢复或移除新表。
CREATE TABLE user_email (
    user_id INT NOT NULL,
    email VARCHAR(254) NOT NULL,
    verified_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    CONSTRAINT fk_email_user FOREIGN KEY (user_id) REFERENCES `user` (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE item_email (
    item_id INT NOT NULL,
    user_id INT NOT NULL,
    PRIMARY KEY (item_id),
    CONSTRAINT fk_email_item FOREIGN KEY (item_id) REFERENCES item (item_id) ON DELETE CASCADE,
    CONSTRAINT fk_email_binding FOREIGN KEY (user_id) REFERENCES user_email (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE email_notice (
    notice_id BIGINT NOT NULL AUTO_INCREMENT,
    item_id INT NOT NULL,
    peer_id INT NOT NULL,
    message_id INT NOT NULL,
    due_at DATETIME(3) NULL,
    sent_at DATETIME(3) NULL,
    attempts INT NOT NULL DEFAULT 0,
    PRIMARY KEY (notice_id),
    UNIQUE KEY uk_notice_conversation (item_id, peer_id),
    KEY idx_notice_due (due_at),
    CONSTRAINT fk_notice_subscription FOREIGN KEY (item_id) REFERENCES item_email (item_id) ON DELETE CASCADE,
    CONSTRAINT fk_notice_peer FOREIGN KEY (peer_id) REFERENCES `user` (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
