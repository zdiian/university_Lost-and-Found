/**
 * 用户相关 API
 */
const { get, post, put, del } = require('../utils/api')

/**
 * 获取用户详细信息
 * @param {number} userId - 用户ID
 * @returns {Promise}
 */
function selectUserByUserId(userId) {
  return get('/system/user/selectUserByUserId/' + userId)
}

/**
 * 修改用户个人资料
 * @param {object} data - 用户资料
 * @returns {Promise}
 */
function updateProfile(data) {
  return put('/system/user/profile', data, { showLoading: true })
}

/**
 * 查询当前用户通知邮箱服务与绑定状态
 * @param {object} options - 请求附加项
 * @returns {Promise}
 */
function getEmailProfile(options = {}) {
  return get('/system/user/profile/email', {}, { silent: true, ...options })
}

/**
 * 发送通知邮箱验证码
 * @param {string} email - 单个常规 ASCII 邮箱
 * @returns {Promise}
 */
function sendEmailCode(email) {
  return post('/system/user/profile/email/code', { email })
}

/**
 * 校验通知邮箱验证码并绑定
 * @param {object} params
 * @param {string} params.email - 邮箱地址
 * @param {string} params.code - 6位数字验证码字符串（保留前导零）
 * @param {boolean} [params.setDefault] - 是否设为默认通知邮箱（多邮箱扩展字段，省略时服务端默认 true）
 * @returns {Promise}
 */
function verifyEmailCode(params) {
  const payload = {
    email: params.email,
    code: String(params.code || '')
  }
  if (typeof params.setDefault === 'boolean') {
    payload.setDefault = params.setDefault
  }
  return post('/system/user/profile/email/verify', payload)
}

/**
 * 切换账号默认通知邮箱（多邮箱扩展接口）
 * @param {number} emailId - 已验证邮箱ID
 * @returns {Promise}
 */
function setDefaultEmail(emailId) {
  return put('/system/user/profile/email/' + emailId + '/default', {}, { showLoading: true })
}

/**
 * 解绑通知邮箱（传 emailId 时解绑单个邮箱，不传时解绑全部并关闭提醒）
 * @param {number} [emailId]
 * @returns {Promise}
 */
function unbindEmail(emailId) {
  const url = emailId != null
    ? '/system/user/profile/email/' + emailId
    : '/system/user/profile/email'
  return del(url, {}, { showLoading: true })
}

module.exports = {
  selectUserByUserId,
  updateProfile,
  getEmailProfile,
  sendEmailCode,
  verifyEmailCode,
  setDefaultEmail,
  unbindEmail
}
