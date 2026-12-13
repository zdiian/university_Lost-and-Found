-- 仅适用于没有该索引的旧库。先在隔离副本排查重名，冲突时停止，由管理员核对。
-- 新库的 lost-items-init.sql 已包含此索引，不要重复执行。
ALTER TABLE `user` ADD UNIQUE INDEX `uk_user_name` (`user_name`);
