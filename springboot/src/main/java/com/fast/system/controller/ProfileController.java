package com.fast.system.controller;

import com.fast.system.domain.AjaxResult;
import com.fast.system.domain.SubmitPwdBody;
import com.fast.system.domain.User;
import com.fast.system.service.IUserService;
import com.fast.system.service.WxContentSecurityService;
import com.fast.system.utils.SecurityUtils;
import com.fast.system.utils.Uploads;
import jakarta.annotation.Resource;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;

@RestController
@RequestMapping("/system/user/profile")
public class ProfileController extends BaseController {
    @Resource
    private IUserService userService;
    @Resource
    private WxContentSecurityService contentSecurity;

    @PostMapping("/avatar")
    public AjaxResult avatar(@RequestParam MultipartFile file) throws IOException {
        contentSecurity.checkImage(SecurityUtils.getLoginUser().getWxOpenId(), file);
        String url = "/profile/avatar/" + Uploads.save(file, true);
        if (userService.updateUserAvatar(SecurityUtils.getUserId(), url) == 0) return error("头像更新失败");
        return success().put("imgUrl", url);
    }

    public record ProfileUpdate(String userName, String nickName, String avatar, Integer sex) {}

    @PutMapping
    public AjaxResult updateProfile(@RequestBody ProfileUpdate input) {
        var current = SecurityUtils.getLoginUser();
        contentSecurity.checkText(current.getWxOpenId(), 1, input.nickName(), input.userName());
        User user = new User();
        user.setUserName(input.userName() != null ? input.userName() : input.nickName());
        user.setAvatar(input.avatar());
        user.setSex(input.sex());
        return toAjax(userService.updateProfile(current.getUserId(), user));
    }

    @PutMapping("/updatePwd")
    public AjaxResult updatePwd(@RequestBody SubmitPwdBody body) {
        return toAjax(userService.changePassword(SecurityUtils.getUserId(), body.getOldPassword(), body.getNewPassword()));
    }
}
