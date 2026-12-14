package com.fast.mail.service;

import com.fast.mail.mapper.NoticeQueueMapper;
import com.fast.message.domain.Message;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@EnableScheduling
@RequiredArgsConstructor
public class EmailNotices {
    private final NoticeQueueMapper queue;
    private final EmailDelivery delivery;

    /** 留言已独立提交。提醒模块故障不能让用户重发已保存的留言。 */
    public void enqueue(Message message) {
        if (!delivery.enabled()) return;
        try {
            queue.enqueue(message);
        } catch (RuntimeException e) {
            log.warn("邮件提醒入队失败，留言已保存，异常类型 {}", e.getClass().getSimpleName());
        }
    }

    @Scheduled(fixedDelay = 3000)
    public void dispatch() {
        if (!delivery.enabled()) return;
        try {
            for (Long id : queue.due()) {
                if (queue.claim(id) == 1) deliver(id);
            }
        } catch (RuntimeException e) {
            log.warn("邮件提醒队列暂不可用，异常类型 {}", e.getClass().getSimpleName());
        }
    }

    private void deliver(Long id) {
        Long latest = queue.latest(id);
        if (latest == null) return;
        String email = queue.recipient(id, latest);
        if (email == null) {
            queue.skip(id, latest);
            return;
        }
        try {
            delivery.send(email, "校园失物招领｜有人回复了您的帖子",
                    "您发布的帖子收到新的未读私聊。请打开校园失物招领小程序，进入消息中心查看。"
                    + "\n如需关闭提醒，请在我的发布中关闭该帖提醒，或在个人主页解绑邮箱。");
        } catch (RuntimeException e) {
            queue.failed(id);
            log.warn("邮件提醒发送失败，异常类型 {}", e.getClass().getSimpleName());
            return;
        }
        queue.sent(id);
    }
}
