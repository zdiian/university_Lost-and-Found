package com.fast.mail.mapper;

import org.apache.ibatis.annotations.Delete;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;

public interface EmailMapper {
    record Binding(Long id, String address, boolean primary) {}

    @Select("""
            SELECT email_id, email, COALESCE(is_default, 0)
            FROM user_email WHERE user_id = #{userId} ORDER BY is_default DESC, email_id
            """)
    List<Binding> addresses(Long userId);

    @Select("SELECT email_id FROM user_email WHERE user_id = #{userId} AND email = #{email}")
    Long verifiedId(Long userId, String email);

    // 同一账号的验证、默认切换和解绑串行执行，包含首次绑定尚无邮箱行的情况。
    @Select("SELECT user_id FROM `user` WHERE user_id = #{userId} FOR UPDATE")
    Long lockUser(Long userId);

    @Insert("INSERT INTO user_email(user_id,email) VALUES (#{userId},#{email})")
    void bind(Long userId, String email);

    @Update("UPDATE user_email SET is_default = NULL WHERE user_id = #{userId} AND is_default = 1")
    void clearDefault(Long userId);

    @Update("UPDATE user_email SET is_default = 1 WHERE user_id = #{userId} AND email_id = #{emailId}")
    int setDefault(Long userId, Long emailId);

    @Delete("DELETE FROM user_email WHERE user_id = #{userId}")
    void unbindAll(Long userId);

    @Delete("DELETE FROM user_email WHERE user_id = #{userId} AND email_id = #{emailId}")
    int unbind(Long userId, Long emailId);

    @Select("""
            SELECT email_id FROM user_email WHERE user_id = #{userId}
            AND (email_id = #{emailId} OR (#{emailId} IS NULL AND is_default = 1)) FOR UPDATE
            """)
    Long lockVerified(Long userId, Long emailId);

    @Select("SELECT email_id FROM item_email WHERE item_id = #{itemId} AND user_id = #{userId}")
    Long selected(Long itemId, Long userId);

    @Select("""
            SELECT u.email_id, u.email, COALESCE(u.is_default, 0)
            FROM item_email s JOIN user_email u ON u.user_id = s.user_id AND u.email_id = s.email_id
            WHERE s.item_id = #{itemId} AND s.user_id = #{userId}
            """)
    Binding destination(Long itemId, Long userId);

    @Insert("INSERT INTO item_email(item_id,user_id,email_id) VALUES (#{itemId},#{userId},#{emailId})")
    void subscribe(Long itemId, Long userId, Long emailId);

    @Delete("DELETE FROM item_email WHERE item_id = #{itemId} AND user_id = #{userId}")
    void unsubscribe(Long itemId, Long userId);
}
