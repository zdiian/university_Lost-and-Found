package com.fast.mail.service;

import com.fast.item.domain.Item;
import com.fast.item.mapper.ItemMapper;
import com.fast.mail.mapper.EmailMapper;
import com.fast.mail.mapper.EmailMapper.Binding;
import com.fast.system.exception.BusinessException;
import com.fast.system.utils.SecurityUtils;
import lombok.RequiredArgsConstructor;
import org.springframework.mail.MailException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
@RequiredArgsConstructor
public class EmailPreferences {
    private static final int MAX_ADDRESSES = 5;
    private final EmailMapper emails;
    private final ItemMapper items;
    private final EmailCodes codes;
    private final EmailDelivery delivery;

    public record Choice(Long emailId, String maskedEmail, boolean isDefault) {}
    public record Status(boolean available, boolean verified, String maskedEmail, Long defaultEmailId,
                         Long verifiedEmailId, List<Choice> emails) {}
    public record Subscription(boolean emailNotify, Long notifyEmailId, String maskedEmail) {}
    public record CodeResult(boolean alreadyVerified, Long emailId, int retryAfterSeconds, int expiresInSeconds) {}

    private String mask(String email) {
        int at = email.indexOf('@');
        String prefix = email.substring(0, at >= 5 ? 2 : 1);
        String suffix = at >= 6 ? email.substring(at - 2, at) : "";
        return prefix + "***" + suffix + email.substring(at);
    }

    public Status status() {
        if (!delivery.enabled()) return new Status(false, false, "", null, null, List.of());
        return status(SecurityUtils.getUserId(), null);
    }

    private Status status(Long userId, Long verifiedId) {
        List<Choice> choices = emails.addresses(userId).stream()
                .map(row -> new Choice(row.id(), mask(row.address()), row.primary())).toList();
        Choice primary = choices.stream().filter(Choice::isDefault).findFirst().orElse(null);
        return new Status(true, !choices.isEmpty(), primary == null ? "" : primary.maskedEmail(),
                primary == null ? null : primary.emailId(), verifiedId, choices);
    }

    public CodeResult requestCode(String address) {
        delivery.requireEnabled();
        Long userId = SecurityUtils.getUserId();
        String email = EmailCodes.normalize(address);
        List<Binding> current = emails.addresses(userId);
        for (Binding binding : current) {
            if (binding.address().equals(email)) return new CodeResult(true, binding.id(), 0, 0);
        }
        checkCapacity(current);
        String code = codes.issue(userId, email);
        try {
            delivery.send(email, "校园失物招领｜邮箱验证",
                    "验证码为 " + code + "，10 分钟内有效。请勿转发给他人。若非本人操作，请忽略此邮件。");
        } catch (MailException e) {
            codes.cancel(userId);
            throw new BusinessException("验证邮件发送失败，请稍后重试");
        }
        return new CodeResult(false, null, EmailCodes.RESEND_SECONDS, EmailCodes.TTL_SECONDS);
    }

    private void checkCapacity(List<Binding> current) {
        if (current.size() >= MAX_ADDRESSES) {
            throw new BusinessException("最多可绑定 " + MAX_ADDRESSES + " 个邮箱，请先解绑不用的邮箱");
        }
    }

    @Transactional
    public Status verify(String address, String code, Boolean setDefault) {
        delivery.requireEnabled();
        Long userId = SecurityUtils.getUserId();
        String email = EmailCodes.normalize(address);
        codes.consume(userId, email, code);
        emails.lockUser(userId);
        List<Binding> current = emails.addresses(userId);
        if (current.stream().noneMatch(row -> row.address().equals(email))) {
            checkCapacity(current);
            emails.bind(userId, email);
        }
        Long verifiedId = emails.verifiedId(userId, email);
        if (current.isEmpty() || !Boolean.FALSE.equals(setDefault)) {
            changeDefault(userId, verifiedId);
        }
        return status(userId, verifiedId);
    }

    private void changeDefault(Long userId, Long emailId) {
        emails.clearDefault(userId);
        if (emails.setDefault(userId, emailId) != 1) {
            throw new AccessDeniedException("只能选择本人已验证的邮箱");
        }
    }

    @Transactional
    public Status setDefault(Long emailId) {
        delivery.requireEnabled();
        Long userId = SecurityUtils.getUserId();
        emails.lockUser(userId);
        changeDefault(userId, emailId);
        return status(userId, null);
    }

    @Transactional
    public void unbind(Long emailId) {
        delivery.requireEnabled();
        Long userId = SecurityUtils.getUserId();
        emails.lockUser(userId);
        if (emailId == null) {
            codes.cancel(userId);
            emails.unbindAll(userId);
            return;
        }
        if (emails.unbind(userId, emailId) != 1) {
            throw new AccessDeniedException("只能解绑本人已验证的邮箱");
        }
        List<Binding> remaining = emails.addresses(userId);
        if (!remaining.isEmpty() && remaining.stream().noneMatch(Binding::primary)) {
            changeDefault(userId, remaining.getFirst().id());
        }
    }

    private Item ownedItem(Long itemId, Long userId) {
        Item item = items.selectById(itemId);
        if (item == null || !userId.equals(item.getUserId())) {
            throw new AccessDeniedException("只能管理本人帖子的提醒");
        }
        return item;
    }

    public Subscription subscription(Long itemId) {
        delivery.requireEnabled();
        Long userId = SecurityUtils.getUserId();
        ownedItem(itemId, userId);
        Binding selected = emails.destination(itemId, userId);
        return selected == null ? new Subscription(false, null, "")
                : new Subscription(true, selected.id(), mask(selected.address()));
    }

    @Transactional
    public void setSubscription(Long itemId, Boolean enabled, Long emailId) {
        delivery.requireEnabled();
        if (enabled == null) throw new BusinessException("请选择是否开启提醒");
        Long userId = SecurityUtils.getUserId();
        Item item = ownedItem(itemId, userId);
        if (!enabled) {
            emails.unsubscribe(itemId, userId);
            return;
        }
        if (!"open".equals(item.getStatus())) throw new BusinessException("仅进行中的帖子可开启提醒");
        Long selected = emails.lockVerified(userId, emailId);
        if (selected == null) {
            if (emailId == null) throw new BusinessException("请先验证邮箱");
            throw new AccessDeniedException("只能选择本人已验证的邮箱");
        }
        if (selected.equals(emails.selected(itemId, userId))) return;
        // 改选地址时取消原地址的待发任务，不将旧私聊提醒转寄到新地址。
        emails.unsubscribe(itemId, userId);
        emails.subscribe(itemId, userId, selected);
    }
}
