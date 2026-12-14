-- 依赖 V002。停写、备份并在隔离副本验证，先停用所有旧投递进程。
-- MySQL DDL 逐条提交。出错时停止，按 docs/DATABASE.md 恢复邮件模块备份。
ALTER TABLE item_email DROP FOREIGN KEY fk_email_binding;

ALTER TABLE user_email
    ADD UNIQUE KEY uk_mail_address (user_id, email),
    ADD COLUMN email_id BIGINT NOT NULL AUTO_INCREMENT,
    ADD COLUMN is_default TINYINT NULL DEFAULT NULL,
    DROP PRIMARY KEY,
    ADD PRIMARY KEY (email_id),
    ADD UNIQUE KEY uk_mail_owner (user_id, email_id),
    ADD UNIQUE KEY uk_mail_default (user_id, is_default);

-- V002 中每个账号只有一个已验证地址，保留该地址及已有订阅和待发任务。
UPDATE user_email SET is_default = 1;
ALTER TABLE item_email ADD COLUMN email_id BIGINT NULL;
UPDATE item_email s JOIN user_email u ON u.user_id = s.user_id
SET s.email_id = u.email_id;
ALTER TABLE item_email
    MODIFY COLUMN email_id BIGINT NOT NULL,
    ADD CONSTRAINT fk_email_binding FOREIGN KEY (user_id, email_id)
        REFERENCES user_email (user_id, email_id) ON DELETE CASCADE;
