/**
 * 通知邮箱验证弹窗组件
 *
 * 严格遵循安全约定：邮箱与验证码仅存于组件内存，关闭或验证成功后立即清空，不写日志、不落盘。
 */
const userApi = require('../../api/user')
const toast = require('../../utils/toast')
const { isEmailAddress, isValidEmailCode, normalizeEmailProfile } = require('../../utils/email')

Component({
  properties: {
    visible: {
      type: Boolean,
      value: false,
      observer(val) {
        if (val) {
          this.setData({
            email: (this.properties.initialEmail || '').trim(),
            code: '',
            sendingCode: false,
            verifying: false,
            asDefault: this.properties.setDefault,
            codeHint: ''
          })
        } else {
          this.clearSensitiveState()
        }
      }
    },
    title: {
      type: String,
      value: '验证通知邮箱'
    },
    initialEmail: {
      type: String,
      value: ''
    },
    setDefault: {
      type: Boolean,
      value: true
    },
    showSetDefaultOption: {
      type: Boolean,
      value: false
    },
    notice: {
      type: String,
      value: ''
    }
  },

  data: {
    email: '',
    code: '',
    countdown: 0,
    sendingCode: false,
    verifying: false,
    asDefault: true,
    codeHint: ''
  },

  lifetimes: {
    detached() {
      this.stopTimer()
    }
  },

  methods: {
    stopProp() {},

    stopTimer() {
      if (this._timer) {
        clearInterval(this._timer)
        this._timer = null
      }
    },

    clearSensitiveState() {
      this.stopTimer()
      this.setData({
        email: '',
        code: '',
        countdown: 0,
        sendingCode: false,
        verifying: false,
        codeHint: ''
      })
    },

    onClose() {
      this.clearSensitiveState()
      this.triggerEvent('close')
    },

    onEmailInput(e) {
      this.setData({ email: e.detail.value })
    },

    onCodeInput(e) {
      // 保留前导零，仅提取 6 位数字字符
      const clean = String(e.detail.value || '').replace(/\D/g, '').slice(0, 6)
      this.setData({ code: clean })
    },

    toggleAsDefault() {
      this.setData({ asDefault: !this.data.asDefault })
    },

    startCountdown(seconds) {
      this.stopTimer()
      const initial = Math.max(1, Number(seconds) || 60)
      this.setData({ countdown: initial })
      this._timer = setInterval(() => {
        const next = this.data.countdown - 1
        if (next <= 0) {
          this.stopTimer()
          this.setData({ countdown: 0 })
        } else {
          this.setData({ countdown: next })
        }
      }, 1000)
    },

    handleSendCode() {
      if (this.data.sendingCode || this.data.countdown > 0) return

      const email = (this.data.email || '').trim()
      if (!isEmailAddress(email)) {
        toast.info('请输入有效的常规邮箱地址')
        return
      }

      this.setData({ sendingCode: true })
      userApi.sendEmailCode(email).then(res => {
        const data = res.data || {}
        // 若后端检测到该邮箱已在当前账号下验证过，直接回传并选中，避免重复发信
        if (data.alreadyVerified) {
          userApi.getEmailProfile().then(profileRes => {
            const profile = normalizeEmailProfile(profileRes.data)
            const emailId = data.emailId != null ? Number(data.emailId) : profile.defaultEmailId
            this.clearSensitiveState()
            toast.success('该邮箱已验证，已为你选中')
            this.triggerEvent('verified', {
              profile,
              emailId,
              verifiedEmail: email
            })
          }).catch(() => {
            this.setData({ sendingCode: false })
          })
          return
        }

        const retryAfter = Number(data.retryAfterSeconds) || 60
        const expiresIn = Number(data.expiresInSeconds) || 600
        const expiresMin = Math.max(1, Math.round(expiresIn / 60))
        this.startCountdown(retryAfter)
        this.setData({
          sendingCode: false,
          codeHint: '验证码已发送，' + expiresMin + ' 分钟内有效（若未收到请查看垃圾箱）'
        })
        toast.success('验证码已发送')
      }).catch(() => {
        this.setData({ sendingCode: false })
      })
    },

    handleVerify() {
      if (this.data.verifying) return

      const email = (this.data.email || '').trim()
      const code = String(this.data.code || '').trim()

      if (!isEmailAddress(email)) {
        toast.info('请输入有效的常规邮箱地址')
        return
      }
      if (!isValidEmailCode(code)) {
        toast.info('请输入 6 位数字验证码')
        return
      }

      this.setData({ verifying: true })
      userApi.verifyEmailCode({
        email,
        code,
        setDefault: this.data.asDefault
      }).then(res => {
        const profile = normalizeEmailProfile(res.data)
        const emailId = profile.verifiedEmailId != null
          ? profile.verifiedEmailId
          : profile.defaultEmailId
        this.clearSensitiveState()
        toast.success('邮箱验证成功')
        this.triggerEvent('verified', {
          profile,
          emailId,
          verifiedEmail: email
        })
      }).catch(() => {
        this.setData({ verifying: false })
      })
    }
  }
})
