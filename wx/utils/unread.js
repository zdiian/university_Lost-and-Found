/**
 * 底部「消息」Tab 未读角标管理与轻量轮询
 *
 * 复用现有会话列表接口（GET /message/message/selectMyConversationList），
 * 静默汇总所有会话的 unreadCount，通过 wx.setTabBarBadge / wx.removeTabBarBadge
 * 维护底部第 4 个 Tab（索引 3）的未读数字提示。
 */
const messageApi = require('../api/message')

const MESSAGE_TAB_INDEX = 3
const POLL_INTERVAL = 5000

let pollTimer = null
let activeOwner = null
let inFlight = false

/** 计算所有会话的未读总数 */
function calcTotalUnread(list) {
  if (!Array.isArray(list)) return 0
  return list.reduce((sum, item) => {
    const count = Number(item && item.unreadCount) || 0
    return sum + (count > 0 ? count : 0)
  }, 0)
}

/** 将未读总数应用到底部「消息」Tab 角标（仅在 TabBar 页面生效，异常静默吞掉） */
function applyTabBarBadge(total) {
  const count = Number(total) || 0
  try {
    if (count > 0) {
      const text = count > 99 ? '99+' : String(count)
      if (typeof wx !== 'undefined' && typeof wx.setTabBarBadge === 'function') {
        wx.setTabBarBadge({
          index: MESSAGE_TAB_INDEX,
          text,
          fail() {}
        })
      }
    } else if (typeof wx !== 'undefined' && typeof wx.removeTabBarBadge === 'function') {
      wx.removeTabBarBadge({
        index: MESSAGE_TAB_INDEX,
        fail() {}
      })
    }
  } catch (e) {
    // 非 TabBar 页或基础库切换瞬间可能抛错，静默忽略
  }
}

/** 立即清除未读角标 */
function clearUnreadBadge() {
  applyTabBarBadge(0)
}

/**
 * 静默拉取一次会话列表并刷新底部角标
 * @param {Function} [onList] 可选回调，接收 (list, total) 供消息页同步渲染列表
 * @returns {Promise<number>}
 */
function refreshUnreadBadge(onList) {
  const app = typeof getApp === 'function' ? getApp() : null
  if (!app || typeof app.checkLogin !== 'function' || !app.checkLogin()) {
    clearUnreadBadge()
    return Promise.resolve(0)
  }

  if (inFlight) return Promise.resolve(-1)
  inFlight = true

  return messageApi.selectMyConversationList({ silent: true }).then(res => {
    const list = Array.isArray(res && res.data) ? res.data : []
    const total = calcTotalUnread(list)
    applyTabBarBadge(total)
    if (typeof onList === 'function') {
      onList(list, total)
    }
    return total
  }).catch(() => {
    // 网络抖动或未登录时静默处理，不弹出打扰用户的提示
    if (!app.checkLogin()) {
      clearUnreadBadge()
    }
    return -1
  }).finally(() => {
    inFlight = false
  })
}

/**
 * 在 TabBar 页面显示时启动未读角标轮询（立即刷新一次，之后每 5 秒刷新）
 * @param {object} owner 当前页面实例，避免切换 Tab 时旧页 onHide 误停新页定时器
 * @param {Function} [onList] 可选回调，供消息页同步刷新列表
 */
function startUnreadPolling(owner, onList) {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  activeOwner = owner || null
  refreshUnreadBadge(onList)

  const app = typeof getApp === 'function' ? getApp() : null
  if (!app || typeof app.checkLogin !== 'function' || !app.checkLogin()) {
    return
  }

  pollTimer = setInterval(() => {
    if (owner && activeOwner !== owner) return
    refreshUnreadBadge(onList)
  }, POLL_INTERVAL)
}

/**
 * 页面隐藏或卸载时停止轮询
 * @param {object} [owner] 当前页面实例；若已切换至其他 Tab 页则不误停
 */
function stopUnreadPolling(owner) {
  if (owner && activeOwner && activeOwner !== owner) return
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  activeOwner = null
}

module.exports = {
  MESSAGE_TAB_INDEX,
  POLL_INTERVAL,
  calcTotalUnread,
  applyTabBarBadge,
  clearUnreadBadge,
  refreshUnreadBadge,
  startUnreadPolling,
  stopUnreadPolling
}
