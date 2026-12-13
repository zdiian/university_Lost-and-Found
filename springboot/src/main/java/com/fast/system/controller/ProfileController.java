package com.fast.system.controller;

import com.fast.system.domain.AjaxResult;
import com.fast.system.domain.SubmitPwdBody;
import com.fast.system.domain.User;
import com.fast.system.service.IUserService;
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

    @PostMapping("/avatar")
    public AjaxResult avatar(@RequestParam MultipartFile file) throws IOException {
        String url = "/profile/avatar/" + Uploads.save(file, true);
        if (userService.updateUserAvatar(SecurityUtils.getUserId(), url) == 0) return error("头像更新失败");
        return success().put("imgUrl", url);
    }

    @PutMapping
    public AjaxResult updateProfile(@RequestBody User user) {
        return toAjax(userService.updateProfile(SecurityUtils.getUserId(), user));
    }

    @PutMapping("/updatePwd")
    public AjaxResult updatePwd(@RequestBody SubmitPwdBody body) {
        return toAjax(userService.changePassword(SecurityUtils.getUserId(), body.getOldPassword(), body.getNewPassword()));
    }
}
