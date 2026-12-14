/**
 * 物品详情页
 *
 * 功能：
 *  - 图片轮播 + 当前页码
 *  - 物品完整信息（类型、状态、分类、地点、时间、酬谢）
 *  - 发布人信息卡
 *  - 相关推荐（同分类的其他物品）
 *  - 底部操作栏：查看联系方式/认领
 *
 * 数据说明：详情、相关推荐均已对接后端接口，打开时浏览量+1
 */
const toast = require('../../utils/toast')
const itemApi = require('../../api/item')
const userApi = require('../../api/user')
const { formatItem, formatItemList } = require('../../utils/format')
const { normalizeEmailProfile, createEmptyEmailProfile } = require('../../utils/email')

Page({
  data: {
    item: null,
    currentSwiper: 0,   // 当前轮播页码
    related: [],        // 相关推荐
    isMine: false,      // 是不是我自己发布的（自己发的不能自己联系自己）

    // 本人进行中帖子的私聊邮件提醒状态
    emailAvailable: false,
    emailVerified: false,
    emailList: [],
    emailNotify: false,
    selectedEmailId: null,
    selectedEmailDisplay: '',
    selectedPickerIndex: 0,
    emailPickerOptions: [],
    emailPickerLabels: [],
    showEmailVerify: false,
    emailVerifyTitle: '验证通知邮箱'
  },

  onLoad(options) {
    this.loadDetail(options.id)
  },

  /** 从后端加载物品详情 */
  loadDetail(id) {
    itemApi.selectItemByItemId(id).then(res => {
      const item = formatItem(res.data)
      if (!item) {
        toast.error('信息不存在')
        setTimeout(() => wx.navigateBack(), 1200)
        return
      }

      // 对比发布人ID和当前登录用户ID，是自己发的就不展示沟通入口
      const app = getApp()
      const myId = app.globalData.userInfo && app.globalData.userInfo.userId
      const isMine = app.checkLogin() && myId && Number(myId) === Number(item.userId)

      this.setData({ item, isMine })
      // 浏览量+1，悄悄调一下就行，失败也不影响看详情
      itemApi.increaseViews(id).catch(() => {})
      // 加载同分类的相关推荐
      this.loadRelated(item)
      // 本人进行中的帖子：拉取邮箱服务和单帖提醒状态
      if (isMine && item.status === 'open') {
        this.loadEmailNotifyState(item.id)
      }
    }).catch(() => {
      toast.error('信息不存在')
      setTimeout(() => wx.navigateBack(), 1200)
    })
  },

  /** 加载相关推荐：同分类、进行中的其他物品，最多3条 */
  loadRelated(item) {
    itemApi.selectItemList({
      pageNum: 1,
      pageSize: 4,
      categoryId: item.categoryId,
      status: 'open'
    }).then(res => {
      // 把自己这条去掉，最多留3条
      const related = formatItemList(res.rows)
        .filter(it => it.id !== item.id)
        .slice(0, 3)
      this.setData({ related })
    }).catch(() => {
      // 推荐加载失败就不展示，不影响详情
    })
  },

  /** 轮播切换 */
  onSwiperChange(e) {
    this.setData({ currentSwiper: e.detail.current })
  },

  /** 预览大图 */
  previewImage(e) {
    const current = e.currentTarget.dataset.src
    wx.previewImage({
      current,
      urls: this.data.item.images
    })
  },

  /** 联系认领/联系失主 → 进入对话页（未登录先去登录） */
  goChat() {
    const app = getApp()
    if (!app.checkLogin()) {
      toast.info('请先登录后联系')
      setTimeout(() => {
        wx.switchTab({ url: '/pages/mine/index' })
      }, 600)
      return
    }

    // 自己发的信息没必要自己跟自己聊，拦一道兜底
    if (this.data.isMine) {
      toast.info('这是你自己发布的信息')
      return
    }

    wx.navigateTo({ url: '/pages/chat/index?itemId=' + this.data.item.id })
  },

  /** 加载本人帖子的邮件提醒状态与已验证邮箱列表 */
  loadEmailNotifyState(itemId) {
    Promise.all([
      userApi.getEmailProfile().catch(() => ({ data: createEmptyEmailProfile() })),
      itemApi.getItemEmailNotify(itemId).catch(() => ({ data: { emailNotify: false } }))
    ]).then(([profileRes, notifyRes]) => {
      const profile = normalizeEmailProfile(profileRes.data)
      const notifyData = notifyRes.data || {}
      const emailNotify = Boolean(notifyData.emailNotify)
      const notifyEmailId = notifyData.notifyEmailId != null ? Number(notifyData.notifyEmailId) : null
      const notifyMasked = notifyData.maskedEmail || ''
      this.applyEmailNotifyState(profile, emailNotify, notifyEmailId, notifyMasked)
    })
  },

  applyEmailNotifyState(profile, emailNotify, notifyEmailId, notifyMasked) {
    const emails = profile.emails || []
    let chosen = null
    if (notifyEmailId != null) {
      chosen = emails.find(e => e.emailId === notifyEmailId) || null
    }
    if (!chosen && notifyMasked) {
      chosen = emails.find(e => e.maskedEmail === notifyMasked) || null
    }
    if (!chosen && emails.length > 0) {
      chosen = emails.find(e => e.isDefault) || emails[0]
    }

    const options = emails.map(e => ({
      type: 'verified',
      emailId: e.emailId,
      maskedEmail: e.maskedEmail,
      label: e.maskedEmail + (e.isDefault ? '（个人默认邮箱）' : '（已验证邮箱）')
    }))
    if (emails.length > 0) {
      options.push({
        type: 'verify-new',
        label: '+ 验证其他新邮箱'
      })
    }

    const chosenId = chosen ? chosen.emailId : null
    const selectedIdx = Math.max(0, options.findIndex(o => o.type === 'verified' && o.emailId === chosenId))
    const activeOpt = options[selectedIdx]

    this.setData({
      emailAvailable: profile.available,
      emailVerified: profile.verified,
      emailList: emails,
      emailNotify: profile.available ? emailNotify : false,
      selectedEmailId: chosenId,
      selectedPickerIndex: selectedIdx,
      emailPickerOptions: options,
      emailPickerLabels: options.map(o => o.label),
      selectedEmailDisplay: (activeOpt && activeOpt.type === 'verified')
        ? activeOpt.label
        : (notifyMasked || '请选择接收邮箱')
    })
  },

  onToggleEmailNotify() {
    if (!this.data.item || !this.data.emailAvailable) return
    const nextState = !this.data.emailNotify
    if (nextState && !this.data.emailVerified) {
      this.onOpenVerifyModal()
      return
    }
    this.saveItemEmailNotify(nextState, this.data.selectedEmailId)
  },

  onRecipientChange(e) {
    const idx = Number(e.detail.value)
    const opt = this.data.emailPickerOptions[idx]
    if (!opt) return

    if (opt.type === 'verify-new') {
      this.setData({
        showEmailVerify: true,
        emailVerifyTitle: '验证新通知邮箱'
      })
      return
    }

    this.saveItemEmailNotify(true, opt.emailId, '已更新接收邮箱')
  },

  saveItemEmailNotify(emailNotify, notifyEmailId, successMsg) {
    const itemId = this.data.item && this.data.item.id
    if (!itemId) return
    itemApi.updateItemEmailNotify(itemId, { emailNotify, notifyEmailId }).then(res => {
      const data = res.data || {}
      const nextNotify = typeof data.emailNotify === 'boolean' ? data.emailNotify : emailNotify
      const nextId = data.notifyEmailId != null ? Number(data.notifyEmailId) : notifyEmailId
      const nextMasked = data.maskedEmail || ''
      const profile = {
        available: this.data.emailAvailable,
        verified: this.data.emailVerified,
        emails: this.data.emailList
      }
      this.applyEmailNotifyState(profile, nextNotify, nextId, nextMasked)
      toast.success(successMsg || (nextNotify ? '已开启邮件提醒' : '已关闭邮件提醒'))
    }).catch(() => {})
  },

  onOpenVerifyModal() {
    this.setData({
      showEmailVerify: true,
      emailVerifyTitle: this.data.emailVerified ? '验证新通知邮箱' : '绑定通知邮箱'
    })
  },

  onCloseVerifyModal() {
    this.setData({ showEmailVerify: false })
  },

  onEmailVerified(e) {
    const detail = e.detail || {}
    const targetEmailId = detail.emailId != null ? Number(detail.emailId) : null
    this.setData({ showEmailVerify: false })
    if (detail.profile) {
      this.applyEmailNotifyState(detail.profile, this.data.emailNotify, targetEmailId, '')
    }
    this.saveItemEmailNotify(true, targetEmailId, '已验证并开启邮件提醒')
  },

  /** 跳转相关推荐 */
  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.redirectTo({ url: '/pages/detail/index?id=' + id })
  }
})
