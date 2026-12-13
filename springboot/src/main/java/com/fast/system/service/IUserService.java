package com.fast.system.service;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.fast.system.domain.User;

import java.util.List;

public interface IUserService {
    User authenticate(String userName, String password);
    User selectUserByUserName(String userName);
    User selectUserByUserId(Long userId);
    boolean registerUser(User newUser);
    int updateUserAvatar(Long userId, String avatar);
    int updateProfile(Long userId, User input);
    int changePassword(Long userId, String oldPassword, String newPassword);
    int resetUserPwd(Long userId, String newPassword);
    int updateUser(User user);
    List<User> selectUserList(User user);
    Page<User> selectUserList(Page<User> page, User user);
    int insertUser(User user);
    int deleteUserByUserIds(Long[] userIds);
    User selectUserByWxOpenId(String wxOpenId);
}
