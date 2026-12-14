package com.fast.mail.service;

import com.fast.system.exception.BusinessException;
import org.springframework.core.env.Environment;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSenderImpl;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.Properties;

@Component
public class EmailDelivery {
    private static final String SMTP_TIMEOUT_MILLIS = "30000";
    private final JavaMailSenderImpl sender = new JavaMailSenderImpl();
    private final String from;
    private final boolean enabled;

    public EmailDelivery(Environment env) {
        enabled = env.getProperty("MAIL_ENABLED", Boolean.class, false);
        from = env.getProperty("MAIL_FROM", "");
        if (!enabled) return;

        String host = env.getRequiredProperty("MAIL_HOST");
        String mode = env.getProperty("MAIL_SECURITY", "starttls");
        boolean ssl = "ssl".equals(mode);
        boolean local = "local".equals(mode) && "127.0.0.1".equals(host);
        if (host.isBlank() || from.isBlank() || (!local && !ssl && !"starttls".equals(mode))) {
            throw new IllegalStateException("请检查 MAIL_HOST、MAIL_FROM 和 MAIL_SECURITY");
        }
        sender.setHost(host);
        sender.setPort(env.getProperty("MAIL_PORT", Integer.class, ssl ? 465 : 587));
        sender.setDefaultEncoding(StandardCharsets.UTF_8.name());
        Properties props = sender.getJavaMailProperties();
        for (String timeout : new String[]{"connectiontimeout", "timeout", "writetimeout"}) {
            props.setProperty("mail.smtp." + timeout, SMTP_TIMEOUT_MILLIS);
        }
        if (!local) {
            String username = env.getRequiredProperty("MAIL_USERNAME");
            String password = env.getRequiredProperty("MAIL_PASSWORD");
            if (username.isBlank() || password.isBlank()) {
                throw new IllegalStateException("请检查 MAIL_USERNAME 和 MAIL_PASSWORD");
            }
            sender.setUsername(username);
            sender.setPassword(password);
            props.setProperty("mail.smtp.auth", "true");
            props.setProperty("mail.smtp.ssl.checkserveridentity", "true");
            if (ssl) {
                props.setProperty("mail.smtp.ssl.enable", "true");
            } else {
                props.setProperty("mail.smtp.starttls.enable", "true");
                props.setProperty("mail.smtp.starttls.required", "true");
            }
        }
    }

    public boolean enabled() {
        return enabled;
    }

    public void requireEnabled() {
        if (!enabled) throw new BusinessException("邮件提醒服务尚未启用");
    }

    public void send(String email, String subject, String text) {
        requireEnabled();
        SimpleMailMessage message = new SimpleMailMessage();
        message.setFrom(from);
        message.setTo(email);
        message.setSubject(subject);
        message.setText(text);
        sender.send(message);
    }
}
