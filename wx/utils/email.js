/**
 * 通知邮箱识别、校验与数据兼容工具
 *
 * 注意：按安全约定，邮箱地址和验证码只在内存临时使用，不落盘、不输出日志。
 */

// 与后端 EmailCodes.normalize 保持一致：
// - 仅匹配单个常规 ASCII 邮箱（禁止连续点号、首尾点号、显示名或多个收件人）
// - 总长不超过 254 字符，@ 前本地部分不超过 64 字符
const ASCII_EMAIL_REGEX = /^[a-zA-Z0-9_%+~-]+(?:\.[a-zA-Z0-9_%+~-]+)*@(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$/

/**
 * 判断输入是否为常规单个 ASCII 邮箱地址
 * @param {string} value
 * @returns {boolean}
 */
function isEmailAddress(value) {
  if (typeof value !== 'string') return false
  const trimmed = value.trim()
  if (!trimmed || trimmed.length > 254) return false
  const atIndex = trimmed.indexOf('@')
  if (atIndex <= 0 || atIndex > 64) return false
  return ASCII_EMAIL_REGEX.test(trimmed)
}

/**
 * 校验 6 位数字验证码（保留前导零）
 * @param {string} code
 * @returns {boolean}
 */
function isValidEmailCode(code) {
  return /^\d{6}$/.test(String(code || '').trim())
}

/**
 * 对邮箱做前端界面展示脱敏（仅用于界面提示，不替代服务端脱敏）
 * @param {string} email
 * @returns {string}
 */
function maskEmailText(email) {
  const trimmed = String(email || '').trim()
  const atIndex = trimmed.indexOf('@')
  if (atIndex <= 0) return trimmed
  const local = trimmed.slice(0, atIndex)
  const domain = trimmed.slice(atIndex)
  if (local.length <= 2) {
    return local.slice(0, 1) + '***' + domain
  }
  return local.slice(0, 2) + '***' + domain
}

/**
 * 归一化后端返回的邮箱状态，向下兼容单邮箱与多邮箱结构
 * @param {object} raw - 响应中的 data 字段
 * @returns {{ available: boolean, verified: boolean, maskedEmail: string, defaultEmailId: number|null, verifiedEmailId: number|null, emails: Array<{ emailId: number|null, maskedEmail: string, isDefault: boolean }> }}
 */
function normalizeEmailProfile(raw) {
  const data = raw || {}
  const available = Boolean(data.available)
  const rawList = Array.isArray(data.emails) ? data.emails : []

  let emails = rawList
    .filter(item => item && item.maskedEmail)
    .map(item => ({
      emailId: item.emailId != null ? Number(item.emailId) : null,
      maskedEmail: String(item.maskedEmail),
      isDefault: Boolean(item.isDefault)
    }))

  // 向下兼容当前单邮箱响应（仅有 verified + maskedEmail）
  if (emails.length === 0 && data.verified && data.maskedEmail) {
    emails = [{
      emailId: data.defaultEmailId != null ? Number(data.defaultEmailId) : null,
      maskedEmail: String(data.maskedEmail),
      isDefault: true
    }]
  }

  const defaultItem = emails.find(item => item.isDefault) || emails[0] || null
  if (defaultItem && !emails.some(item => item.isDefault)) {
    defaultItem.isDefault = true
  }

  const defaultEmailId = data.defaultEmailId != null
    ? Number(data.defaultEmailId)
    : (defaultItem ? defaultItem.emailId : null)

  const verifiedEmailId = data.verifiedEmailId != null
    ? Number(data.verifiedEmailId)
    : null

  const verified = Boolean(data.verified || emails.length > 0)
  const maskedEmail = data.maskedEmail || (defaultItem ? defaultItem.maskedEmail : '')

  return {
    available,
    verified,
    maskedEmail,
    defaultEmailId,
    verifiedEmailId,
    emails
  }
}

/**
 * 创建空邮箱状态
 */
function createEmptyEmailProfile() {
  return {
    available: false,
    verified: false,
    maskedEmail: '',
    defaultEmailId: null,
    verifiedEmailId: null,
    emails: []
  }
}

module.exports = {
  isEmailAddress,
  isValidEmailCode,
  maskEmailText,
  normalizeEmailProfile,
  createEmptyEmailProfile
}
