/**
 * 我的发布页面
 *
 * 展示当前用户发布的寻物启事 / 失物招领信息，
 * 支持按状态筛选（全部 / 进行中 / 已完成），
 * 支持标记完成（已找回 / 已归还）和删除。
 *
 * 数据说明：已对接后端接口，按当前登录用户查询
 */
const toast = require('../../utils/toast')
const itemApi = require('../../api/item')
const userApi = require('../../api/user')
const { formatItemList } = require('../../utils/format')
const { normalizeEmailProfile, createEmptyEmailProfile } = require('../../utils/email')

Page({
  data: {
    // 状态筛选：all=全部 open=进行中 done=已完成
    activeStatus: 'all',
    // 各状态数量（Tab 上的角标）
    counts: { all: 0, open: 0, done: 0 },
    // 当前展示的列表
    list: [],

    // 邮件提醒服务与单帖控制弹层状态
    emailAvailable: false,
    emailVerified: false,
    emailList: [],
    emailPickerOptions: [],
    emailPickerLabels: [],
    showNotifySheet: false,
    sheetLoading: false,
    sheetItemId: null,
    sheetItemTitle: '',
    sheetEmailNotify: false,
    sheetEmailId: null,
    sheetPickerIndex: 0,
    sheetEmailDisplay: '',
    showEmailVerify: false,
    emailVerifyTitle: '验证通知邮箱'
  },

  onShow() {
    // 没登录就看不了自己的发布，引导回"我的"页登录
    const app = getApp()
    if (!app.checkLogin()) {
      toast.info('请先登录')
      setTimeout(() => {
        wx.switchTab({ url: '/pages/mine/index' })
      }, 600)
      return
    }
    this.refreshList()
    this.loadEmailProfile()
  },

  stopProp() {},

  loadEmailProfile() {
    userApi.getEmailProfile().then(res => {
      this.applyEmailProfile(normalizeEmailProfile(res.data))
    }).catch(() => {
      this.applyEmailProfile(createEmptyEmailProfile())
    })
  },

  applyEmailProfile(profile, preferredEmailId) {
    const emails = profile.emails || []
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

    const targetId = preferredEmailId !== undefined ? preferredEmailId : this.data.sheetEmailId
    let chosen = null
    if (targetId != null) {
      chosen = emails.find(e => e.emailId === targetId) || null
    }
    if (!chosen && emails.length > 0) {
      chosen = emails.find(e => e.isDefault) || emails[0]
    }
    const chosenId = chosen ? chosen.emailId : null
    const selectedIdx = Math.max(0, options.findIndex(o => o.type === 'verified' && o.emailId === chosenId))
    const activeOpt = options[selectedIdx]

    this.setData({
      emailAvailable: profile.available,
      emailVerified: profile.verified,
      emailList: emails,
      emailPickerOptions: options,
      emailPickerLabels: options.map(o => o.label),
      sheetEmailId: chosenId,
      sheetPickerIndex: selectedIdx,
      sheetEmailDisplay: activeOpt && activeOpt.type === 'verified' ? activeOpt.label : '请选择接收邮箱'
    })
  },

  /** 从后端拉取我发布的全部信息，再按筛选条件展示 */
  refreshList() {
    itemApi.selectMyItemList({ pageNum: 1, pageSize: 100 }).then(res => {
      const myItems = formatItemList(res.rows)
      const { activeStatus } = this.data

      const list = activeStatus === 'all'
        ? myItems
        : myItems.filter(it => it.status === activeStatus)

      this.setData({
        list,
        counts: {
          all: myItems.length,
          open: myItems.filter(it => it.status === 'open').length,
          done: myItems.filter(it => it.status === 'done').length
        }
      })
    }).catch(() => {
      // 加载失败时展示空状态
      this.setData({ list: [], counts: { all: 0, open: 0, done: 0 } })
    })
  },

  /** 切换状态筛选 */
  onStatusChange(e) {
    const status = e.currentTarget.dataset.status
    this.setData({ activeStatus: status }, () => this.refreshList())
  },

  /** 点击卡片 → 详情页 */
  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({ url: '/pages/detail/index?id=' + id })
  },

  /** 去发布（空状态引导按钮） */
  goPublish() {
    wx.switchTab({ url: '/pages/publish/index' })
  },

  /**
   * 标记完成：寻物 → 已找回，招领 → 已归还
   * catchtap 阻止冒泡，避免触发卡片跳详情
   */
  onFinishTap(e) {
    const { id, type } = e.currentTarget.dataset
    const doneText = type === 'found' ? '已归还失主' : '已找回物品'

    toast.confirm(`确认标记为「${doneText}」吗？`, '提示').then(() => {
      itemApi.finishItem(id).then(() => {
        this.refreshList()
        toast.success('已标记完成')
      }).catch(() => {})
    }).catch(() => {})
  },

  /** 删除发布 */
  onDeleteTap(e) {
    const id = e.currentTarget.dataset.id

    toast.confirm('删除后无法恢复，确定删除这条发布吗？', '提示').then(() => {
      itemApi.deleteMyItem(id).then(() => {
        this.refreshList()
        toast.success('已删除')
      }).catch(() => {})
    }).catch(() => {})
  },

  // ========================
  //  单帖私聊邮件提醒控制
  // ========================

  onOpenNotifySheet(e) {
    const { id, title } = e.currentTarget.dataset
    this.setData({
      showNotifySheet: true,
      sheetLoading: true,
      sheetItemId: id,
      sheetItemTitle: title || ''
    })

    itemApi.getItemEmailNotify(id).then(res => {
      const data = res.data || {}
      const emailNotify = Boolean(data.emailNotify)
      const notifyEmailId = data.notifyEmailId != null ? Number(data.notifyEmailId) : null
      const notifyMasked = data.maskedEmail || ''
      this.syncSheetSelection(emailNotify, notifyEmailId, notifyMasked)
    }).catch(() => {
      this.syncSheetSelection(false, null, '')
    })
  },

  syncSheetSelection(emailNotify, notifyEmailId, notifyMasked) {
    const emails = this.data.emailList || []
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
    const chosenId = chosen ? chosen.emailId : null
    const options = this.data.emailPickerOptions || []
    const selectedIdx = Math.max(0, options.findIndex(o => o.type === 'verified' && o.emailId === chosenId))
    const activeOpt = options[selectedIdx]

    this.setData({
      sheetLoading: false,
      sheetEmailNotify: emailNotify,
      sheetEmailId: chosenId,
      sheetPickerIndex: selectedIdx,
      sheetEmailDisplay: (activeOpt && activeOpt.type === 'verified')
        ? activeOpt.label
        : (notifyMasked || '请选择接收邮箱')
    })
  },

  onCloseNotifySheet() {
    this.setData({ showNotifySheet: false })
  },

  onToggleSheetNotify() {
    if (!this.data.sheetItemId) return
    const nextState = !this.data.sheetEmailNotify
    if (nextState && !this.data.emailVerified) {
      this.onOpenVerifyModal()
      return
    }
    this.saveSheetNotify(nextState, this.data.sheetEmailId)
  },

  onSheetRecipientChange(e) {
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

    this.saveSheetNotify(true, opt.emailId, '已更新接收邮箱')
  },

  saveSheetNotify(emailNotify, notifyEmailId, successMsg) {
    const itemId = this.data.sheetItemId
    if (!itemId) return
    itemApi.updateItemEmailNotify(itemId, { emailNotify, notifyEmailId }).then(res => {
      const data = res.data || {}
      const nextNotify = typeof data.emailNotify === 'boolean' ? data.emailNotify : emailNotify
      const nextId = data.notifyEmailId != null ? Number(data.notifyEmailId) : notifyEmailId
      const nextMasked = data.maskedEmail || ''
      this.syncSheetSelection(nextNotify, nextId, nextMasked)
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
      this.applyEmailProfile(detail.profile, targetEmailId)
    } else {
      this.loadEmailProfile()
    }
    if (this.data.sheetItemId) {
      this.saveSheetNotify(true, targetEmailId, '已验证并开启邮件提醒')
    }
  }
})
