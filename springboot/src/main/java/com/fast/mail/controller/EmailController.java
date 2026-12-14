package com.fast.mail.controller;

import com.fast.mail.service.EmailPreferences;
import com.fast.system.domain.AjaxResult;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

@RestController
@RequiredArgsConstructor
public class EmailController {
    private final EmailPreferences preferences;

    public record Address(String email) {}
    public record Verification(String email, String code, Boolean setDefault) {}
    public record Subscription(Boolean emailNotify, Long notifyEmailId) {}

    @GetMapping("/system/user/profile/email")
    public AjaxResult status() {
        return AjaxResult.success(preferences.status());
    }

    @PostMapping("/system/user/profile/email/code")
    public AjaxResult sendCode(@RequestBody Address body) {
        return AjaxResult.success(preferences.requestCode(body.email()));
    }

    @PostMapping("/system/user/profile/email/verify")
    public AjaxResult verify(@RequestBody Verification body) {
        return AjaxResult.success(preferences.verify(body.email(), body.code(), body.setDefault()));
    }

    @PutMapping("/system/user/profile/email/{emailId}/default")
    public AjaxResult setDefault(@PathVariable Long emailId) {
        return AjaxResult.success(preferences.setDefault(emailId));
    }

    @DeleteMapping("/system/user/profile/email/{emailId}")
    public AjaxResult unbindOne(@PathVariable Long emailId) {
        preferences.unbind(emailId);
        return AjaxResult.success();
    }

    @DeleteMapping("/system/user/profile/email")
    public AjaxResult unbind() {
        preferences.unbind(null);
        return AjaxResult.success();
    }

    @GetMapping("/item/item/{itemId}/email-notify")
    public AjaxResult subscription(@PathVariable Long itemId) {
        return AjaxResult.success(preferences.subscription(itemId));
    }

    @PutMapping("/item/item/{itemId}/email-notify")
    public AjaxResult subscribe(@PathVariable Long itemId, @RequestBody Subscription body) {
        preferences.setSubscription(itemId, body.emailNotify(), body.notifyEmailId());
        return AjaxResult.success(preferences.subscription(itemId));
    }
}
