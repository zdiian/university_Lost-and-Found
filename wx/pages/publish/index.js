/**
 * 发布页 — 寻物启事 / 失物招领
 *
 * 功能：
 *  - 类型切换（寻物/招领）
 *  - 本地选图（最多3张，可删除）
 *  - 标题、描述、分类、地点、时间、联系方式表单
 *  - 寻物模式支持"急寻"开关和悬赏
 *  - 提交时先把图片逐张传给后端，再调发布接口入库
 */
const toast = require('../../utils/toast')
const categoryApi = require('../../api/category')
const itemApi = require('../../api/item')
const userApi = require('../../api/user')
const unread = require('../../utils/unread')
const { upload } = require('../../utils/api')
const {
  isEmailAddress,
  maskEmailText,
  normalizeEmailProfile,
  createEmptyEmailProfile
} = require('../../utils/email')

const MAX_IMAGES = 3

Page({
  data: {
    type: 'lost',             // lost=寻物启事 found=失物招领
    categories: [],
    categoryIndex: -1,        // picker 选中的分类下标
    images: [],               // 本地临时图片路径
    maxImages: MAX_IMAGES,

    // 表单字段
    title: '',
    desc: '',
    location: '',
    happenTime: '',
    contact: '',
    urgent: false,
    reward: '',

    // 今天的日期（date picker 上限）
    today: '',

    // 邮件提醒状态
    emailAvailable: false,
    emailVerified: false,
    emailList: [],
    contactIsEmail: false,
    contactVerifiedInSession: false,
    emailNotify: false,
    selectedEmailId: null,
    selectedEmailDisplay: '',
    selectedPickerIndex: 0,
    emailPickerOptions: [],
    emailPickerLabels: [],

    // 页内验证邮箱弹窗
    showEmailVerify: false,
    emailVerifyTitle: '验证通知邮箱',
    emailVerifyInitial: '',
    emailVerifySetDefault: true,
    emailVerifyNotice: ''
  },

  onLoad(options) {
    // 仅在内存记录本轮已验证的明文邮箱 -> emailId 映射，不落盘不打日志
    this._sessionVerifiedEmails = {}

    // 计算今天日期 yyyy-MM-dd
    const d = new Date()
    const today = d.getFullYear() + '-' +
      String(d.getMonth() + 1).padStart(2, '0') + '-' +
      String(d.getDate()).padStart(2, '0')

    this.setData({ today, happenTime: this.data.happenTime || today })
    // 加载物品分类（picker 选择用）
    this.loadCategories()
  },

  onHide() {
    unread.stopUnreadPolling(this)
  },

  onUnload() {
    unread.stopUnreadPolling(this)
    this._sessionVerifiedEmails = {}
  },

  /** 从后端加载物品分类 */
  loadCategories() {
    categoryApi.selectCategoryAll().then(res => {
      const categories = (res.data || []).map(c => ({
        id: c.categoryId,
        name: c.categoryName
      }))
      this.setData({ categories })
    }).catch(() => {
      // 加载失败时分类列表留空，提交校验会提示重新选择
    })
  },

  onShow() {
    const app = getApp()

    // tabBar 页无法带 URL 参数，首页入口通过 globalData.publishType 指定类型
    if (app.globalData.publishType) {
      this.setData({ type: app.globalData.publishType === 'found' ? 'found' : 'lost' })
      app.globalData.publishType = ''
    }

    // 未登录不允许发布，引导去"我的"页登录
    if (!app.checkLogin()) {
      unread.stopUnreadPolling(this)
      unread.clearUnreadBadge()
      toast.info('请先登录后再发布')
      setTimeout(() => {
        wx.switchTab({ url: '/pages/mine/index' })
      }, 600)
      return
    }

    // 同步当前账号的通知邮箱服务与已验证列表
    this.loadEmailProfile()
    unread.startUnreadPolling(this)
  },

  /** 加载当前用户的通知邮箱状态 */
  loadEmailProfile() {
    userApi.getEmailProfile().then(res => {
      this.applyEmailProfile(normalizeEmailProfile(res.data))
    }).catch(() => {
      this.applyEmailProfile(createEmptyEmailProfile())
    })
  },

  /** 应用邮箱状态并刷新接收邮箱下拉选项 */
  applyEmailProfile(profile, preferredEmailId) {
    const emails = profile.emails || []
    let targetId = preferredEmailId !== undefined ? preferredEmailId : this.data.selectedEmailId

    let chosen = null
    if (targetId != null) {
      chosen = emails.find(item => item.emailId === targetId) || null
    }
    if (!chosen && emails.length > 0) {
      chosen = emails.find(item => item.isDefault) || emails[0]
    }

    const nextSelectedId = chosen ? chosen.emailId : null
    const nextNotify = profile.available && profile.verified ? this.data.emailNotify : false

    this.setData({
      emailAvailable: profile.available,
      emailVerified: profile.verified,
      emailList: emails,
      selectedEmailId: nextSelectedId,
      emailNotify: nextNotify
    }, () => {
      this.rebuildEmailPicker(this.data.contact)
    })
  },

  /** 根据已验证邮箱列表与当前填写的联系方式构建下拉选择器 */
  rebuildEmailPicker(contactValue) {
    const trimmed = String(contactValue || '').trim()
    const contactIsEmail = isEmailAddress(trimmed)
    const lowerEmail = contactIsEmail ? trimmed.toLowerCase() : ''
    const sessionMap = this._sessionVerifiedEmails || {}
    const contactVerifiedInSession = Boolean(lowerEmail && Object.prototype.hasOwnProperty.call(sessionMap, lowerEmail))

    const options = this.data.emailList.map(item => ({
      type: 'verified',
      emailId: item.emailId,
      maskedEmail: item.maskedEmail,
      label: item.maskedEmail + (item.isDefault ? '（个人默认邮箱）' : '（已验证邮箱）')
    }))

    if (contactIsEmail && !contactVerifiedInSession) {
      options.push({
        type: 'verify-contact',
        rawEmail: trimmed,
        label: '使用当前填写邮箱：' + maskEmailText(trimmed) + '（去验证）'
      })
    }

    if (this.data.emailList.length > 0) {
      options.push({
        type: 'verify-new',
        rawEmail: '',
        label: '+ 验证其他新邮箱'
      })
    }

    let selectedIdx = 0
    if (this.data.emailList.length > 0) {
      const foundIdx = options.findIndex(opt =>
        opt.type === 'verified' && opt.emailId === this.data.selectedEmailId
      )
      selectedIdx = foundIdx >= 0 ? foundIdx : 0
    }

    const activeOpt = options[selectedIdx]
    const selectedEmailDisplay = activeOpt && activeOpt.type === 'verified'
      ? activeOpt.label
      : '请选择已验证邮箱'

    this.setData({
      contactIsEmail,
      contactVerifiedInSession,
      emailPickerOptions: options,
      emailPickerLabels: options.map(opt => opt.label),
      selectedPickerIndex: selectedIdx,
      selectedEmailDisplay
    })
  },

  /** 切换类型 */
  onTypeChange(e) {
    this.setData({ type: e.currentTarget.dataset.type })
  },

  /** 选择图片 */
  chooseImage() {
    const remain = MAX_IMAGES - this.data.images.length
    if (remain <= 0) return

    wx.chooseMedia({
      count: remain,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
      success: (res) => {
        const paths = res.tempFiles.map(f => f.tempFilePath)
        this.setData({ images: this.data.images.concat(paths) })
      }
    })
  },

  /** 删除图片 */
  removeImage(e) {
    const index = e.currentTarget.dataset.index
    const images = this.data.images.slice()
    images.splice(index, 1)
    this.setData({ images })
  },

  /** 预览图片 */
  previewImage(e) {
    wx.previewImage({
      current: e.currentTarget.dataset.src,
      urls: this.data.images
    })
  },

  // ========== 表单输入 ==========
  onTitleInput(e) {
    this.setData({ title: e.detail.value })
  },

  onDescInput(e) {
    this.setData({ desc: e.detail.value })
  },

  onLocationInput(e) {
    this.setData({ location: e.detail.value })
  },

  onContactInput(e) {
    const contact = e.detail.value
    this.setData({ contact })
    this.rebuildEmailPicker(contact)
  },

  /** 勾选 / 取消勾选邮件提醒 */
  onToggleEmailNotify() {
    if (!this.data.emailAvailable) return
    if (this.data.emailNotify) {
      this.setData({ emailNotify: false })
      return
    }
    if (!this.data.emailVerified) {
      this.onVerifyContactEmail()
      return
    }
    this.setData({ emailNotify: true })
  },

  /** 下拉选择本帖接收提醒的邮箱 */
  onEmailRecipientChange(e) {
    const idx = Number(e.detail.value)
    const opt = this.data.emailPickerOptions[idx]
    if (!opt) return

    if (opt.type === 'verified') {
      this.setData({
        selectedPickerIndex: idx,
        selectedEmailId: opt.emailId,
        selectedEmailDisplay: opt.label,
        emailNotify: true
      })
      return
    }

    if (opt.type === 'verify-contact') {
      this.openVerifyModal(opt.rawEmail, '验证并使用当前邮箱')
      return
    }

    if (opt.type === 'verify-new') {
      this.openVerifyModal('', '验证新通知邮箱')
    }
  },

  /** 点击【验证邮箱】或【验证并使用当前填写的邮箱】 */
  onVerifyContactEmail() {
    const trimmed = (this.data.contact || '').trim()
    const initial = isEmailAddress(trimmed) ? trimmed : ''
    const title = this.data.emailVerified ? '验证并使用当前邮箱' : '验证通知邮箱'
    this.openVerifyModal(initial, title)
  },

  openVerifyModal(initialEmail, title) {
    const hasExisting = this.data.emailVerified
    this.setData({
      showEmailVerify: true,
      emailVerifyTitle: title || '验证通知邮箱',
      emailVerifyInitial: initialEmail || '',
      // 若个人主页已绑定默认邮箱，发帖页默认不覆盖默认邮箱，避免误关原帖子提醒
      emailVerifySetDefault: !hasExisting,
      emailVerifyNotice: hasExisting
        ? '验证后将添加到你的通知邮箱列表，默认仅用于本帖接收提醒，不影响你个人主页的默认邮箱。'
        : ''
    })
  },

  onCloseEmailVerify() {
    this.setData({ showEmailVerify: false })
  },

  onEmailVerified(e) {
    const detail = e.detail || {}
    const verifiedRaw = String(detail.verifiedEmail || '').trim().toLowerCase()
    const targetEmailId = detail.emailId != null ? Number(detail.emailId) : null

    if (verifiedRaw) {
      this._sessionVerifiedEmails = this._sessionVerifiedEmails || {}
      this._sessionVerifiedEmails[verifiedRaw] = targetEmailId
    }

    this.setData({ showEmailVerify: false, emailNotify: true })
    if (detail.profile) {
      this.applyEmailProfile(detail.profile, targetEmailId)
    } else {
      this.loadEmailProfile()
    }
  },

  onRewardInput(e) {
    this.setData({ reward: e.detail.value })
  },

  onCategoryChange(e) {
    this.setData({ categoryIndex: Number(e.detail.value) })
  },

  onDateChange(e) {
    this.setData({ happenTime: e.detail.value })
  },

  toggleUrgent() {
    this.setData({ urgent: !this.data.urgent })
  },

  /** 提交发布 */
  submit() {
    const { type, title, desc, categoryIndex, categories, location, happenTime, contact, urgent, reward, images } = this.data

    // 逐项校验
    if (!title.trim()) return toast.info('请填写标题')
    if (categoryIndex < 0) return toast.info('请选择物品分类')
    if (!desc.trim()) return toast.info('请填写详细描述')
    if (!location.trim()) return toast.info('请填写地点')
    if (!contact.trim()) return toast.info('请填写联系方式')

    const category = categories[categoryIndex]
    const shouldNotify = Boolean(this.data.emailAvailable && this.data.emailNotify)

    if (shouldNotify && !this.data.emailVerified) {
      return toast.info('请先验证通知邮箱，或取消勾选邮件提醒')
    }

    // 防止手快连点两次重复发布
    if (this.submitting) return
    this.submitting = true

    wx.showLoading({ title: '发布中...', mask: true })

    // 第一步：把本地图片逐张传到服务器，换成服务器地址
    Promise.all(images.map(path => upload(path))).then(urls => {
      // 第二步：组装后端要的字段格式提交发布
      const payload = {
        type,
        title: title.trim(),
        description: desc.trim(),
        categoryId: category.id,
        images: urls.join(','),
        location: location.trim(),
        happenTime,
        contact: contact.trim(),
        urgent: type === 'lost' && urgent ? 1 : 0,
        reward: type === 'lost' ? reward.trim() : ''
      }
      if (shouldNotify) {
        payload.emailNotify = true
        if (this.data.selectedEmailId != null) {
          payload.notifyEmailId = this.data.selectedEmailId
        }
      }
      return itemApi.insertItem(payload)
    }).then(() => {
      wx.hideLoading()
      this.submitting = false
      toast.success('发布成功')
      // tabBar 页没有返回栈：清空表单后回到首页查看新发布的信息
      setTimeout(() => {
        this.resetForm()
        wx.switchTab({ url: '/pages/index/index' })
      }, 1200)
    }).catch(() => {
      wx.hideLoading()
      this.submitting = false
      // 失败提示由请求封装统一弹出，这里只负责解锁按钮
    })
  },

  /** 发布成功后清空表单，方便下次进入重新填写 */
  resetForm() {
    this._sessionVerifiedEmails = {}
    const defaultItem = this.data.emailList.find(item => item.isDefault) || this.data.emailList[0] || null
    this.setData({
      type: 'lost',
      categoryIndex: -1,
      images: [],
      title: '',
      desc: '',
      location: '',
      happenTime: this.data.today,
      contact: '',
      urgent: false,
      reward: '',
      contactIsEmail: false,
      contactVerifiedInSession: false,
      emailNotify: false,
      selectedEmailId: defaultItem ? defaultItem.emailId : null
    }, () => {
      this.rebuildEmailPicker('')
    })
  }
})
