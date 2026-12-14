package com.fast.mail.mapper;

import com.fast.message.domain.Message;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;

public interface NoticeQueueMapper {
    // 每个会话一行。保留第一条未读的到期时间，连续发言不推迟已排队任务。
    @Insert("""
            INSERT INTO email_notice(item_id, peer_id, message_id, due_at)
            SELECT i.item_id, #{fromUserId}, #{messageId}, NOW(3) + INTERVAL 30 SECOND
            FROM item i JOIN item_email s ON s.item_id = i.item_id AND s.user_id = i.user_id
            WHERE i.item_id = #{itemId} AND i.user_id = #{toUserId} AND i.status = 'open'
            ON DUPLICATE KEY UPDATE
                message_id = GREATEST(message_id, #{messageId}),
                attempts = IF(due_at IS NULL, 0, attempts),
                due_at = COALESCE(due_at, GREATEST(NOW(3) + INTERVAL 30 SECOND,
                    COALESCE(sent_at + INTERVAL 15 MINUTE, NOW(3))))
            """)
    void enqueue(Message message);

    @Select("""
            SELECT notice_id FROM email_notice WHERE due_at <= NOW(3)
            ORDER BY due_at LIMIT 25
            """)
    List<Long> due();

    // 原子领取，进程崩溃后允许其他实例在租期结束时重试。
    @Update("""
            UPDATE email_notice SET due_at = NOW(3) + INTERVAL 5 MINUTE
            WHERE notice_id = #{id} AND due_at <= NOW(3)
            """)
    int claim(Long id);

    @Select("SELECT message_id FROM email_notice WHERE notice_id = #{id}")
    Long latest(Long id);

    @Select("""
            SELECT u.email FROM email_notice n
            JOIN item_email s ON s.item_id = n.item_id
            JOIN user_email u ON u.user_id = s.user_id AND u.email_id = s.email_id
            JOIN item i ON i.item_id = s.item_id AND i.user_id = s.user_id
            JOIN message m ON m.message_id = n.message_id AND m.item_id = i.item_id
              AND m.to_user_id = i.user_id AND m.from_user_id = n.peer_id
            WHERE n.notice_id = #{id} AND n.message_id = #{messageId}
              AND m.is_read = 0 AND i.status = 'open'
            """)
    String recipient(Long id, Long messageId);

    @Update("""
            UPDATE email_notice SET due_at = IF(message_id = #{messageId}, NULL, NOW(3) + INTERVAL 30 SECOND),
                attempts = 0 WHERE notice_id = #{id}
            """)
    void skip(Long id, Long messageId);

    @Update("""
            UPDATE email_notice SET sent_at = NOW(3), due_at = NULL, attempts = 0 WHERE notice_id = #{id}
            """)
    void sent(Long id);

    @Update("""
            UPDATE email_notice SET due_at = CASE attempts
                WHEN 0 THEN NOW(3) + INTERVAL 1 MINUTE
                WHEN 1 THEN NOW(3) + INTERVAL 5 MINUTE
                ELSE NULL END,
                attempts = attempts + 1 WHERE notice_id = #{id}
            """)
    void failed(Long id);
}
