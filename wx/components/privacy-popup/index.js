// 微信用户隐私保护授权弹窗（配合 wx.onNeedPrivacyAuthorization 使用）
const listeners = []
let registered = false
let pendingResolves = []

function ensureListenerRegistered() {
  if (registered || typeof wx === 'undefined' || typeof wx.onNeedPrivacyAuthorization !== 'function') {
    return
  }
  registered = true
  wx.onNeedPrivacyAuthorization((resolve) => {
    pendingResolves.push(resolve)
    const active = listeners[listeners.length - 1]
    if (active) {
      active.openPopup()
    } else {
      resolve({ event: 'disagree' })
      pendingResolves = []
    }
  })
}

function flushPending(result) {
  const queue = pendingResolves.slice()
  pendingResolves = []
  queue.forEach((fn) => {
    try {
      fn(result)
    } catch (e) {
      // 忽略已失效的回调
    }
  })
}

Component({
  data: {
    visible: false,
    contractName: '《用户隐私保护指引》'
  },

  lifetimes: {
    attached() {
      ensureListenerRegistered()
      listeners.push(this)
      if (typeof wx.getPrivacySetting === 'function') {
        wx.getPrivacySetting({
          success: (res) => {
            if (res && res.privacyContractName) {
              this.setData({ contractName: res.privacyContractName })
            }
          }
        })
      }
      if (pendingResolves.length > 0) {
        this.openPopup()
      }
    },

    detached() {
      const idx = listeners.lastIndexOf(this)
      if (idx !== -1) {
        listeners.splice(idx, 1)
      }
    }
  },

  methods: {
    openPopup() {
      if (!this.data.visible) {
        this.setData({ visible: true })
      }
    },

    onOpenContract() {
      if (typeof wx.openPrivacyContract === 'function') {
        wx.openPrivacyContract({
          fail: () => {
            wx.showToast({ title: '暂无法打开隐私指引', icon: 'none' })
          }
        })
      }
    },

    onDisagree() {
      this.setData({ visible: false })
      flushPending({ event: 'disagree' })
      wx.showToast({ title: '需同意隐私指引后方可使用该功能', icon: 'none' })
    },

    onAgree() {
      this.setData({ visible: false })
      flushPending({ buttonId: 'privacy-agree-btn', event: 'agree' })
    }
  }
})
