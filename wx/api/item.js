/**
 * 失物/寻物信息相关 API
 */
const { get, post, put, del } = require('../utils/api')

/**
 * 分页查询物品列表（首页/搜索/详情相关推荐用）
 * @param {object} params - 查询参数（pageNum、pageSize、type、categoryId、status、urgent、keyword）
 * @returns {Promise}
 */
function selectItemList(params = {}) {
  return get('/item/item/selectItemList', params, { isToken: false })
}

/**
 * 查询我发布的物品列表（我的发布页用，需要登录）
 * @param {object} params - 查询参数（pageNum、pageSize、status）
 * @returns {Promise}
 */
function selectMyItemList(params = {}) {
  return get('/item/item/selectMyItemList', params)
}

/**
 * 首页统计数字（全部/招领/寻物的条数）
 * @returns {Promise}
 */
function selectItemStats() {
  return get('/item/item/selectItemStats', {}, { isToken: false })
}

/**
 * 根据物品ID查询物品详情
 * @param {number} itemId - 物品ID
 * @returns {Promise}
 */
function selectItemByItemId(itemId) {
  return get('/item/item/selectItemByItemId/' + itemId, {}, { isToken: false })
}

/**
 * 发布物品信息（需要登录）
 * 加载提示由发布页自己控制（要先传图再提交，全程一个loading）
 * @param {object} data - 物品表单数据
 * @returns {Promise}
 */
function insertItem(data) {
  return post('/item/item/insertItem', data)
}

/**
 * 标记物品为已完成（只能标记自己发布的）
 * @param {number} itemId - 物品ID
 * @returns {Promise}
 */
function finishItem(itemId) {
  return put('/item/item/finishItem/' + itemId, {}, { showLoading: true })
}

/**
 * 浏览量+1（详情页打开时悄悄调一下，失败也无所谓）
 * @param {number} itemId - 物品ID
 * @returns {Promise}
 */
function increaseViews(itemId) {
  return put('/item/item/increaseViews/' + itemId, {}, { isToken: false })
}

/**
 * 删除自己发布的物品
 * @param {number} itemId - 物品ID
 * @returns {Promise}
 */
function deleteMyItem(itemId) {
  return del('/item/item/deleteMyItem/' + itemId, {}, { showLoading: true })
}

/**
 * 查询本人单个帖子的私聊邮件提醒状态
 * @param {number} itemId - 物品ID
 * @param {object} options - 请求附加项
 * @returns {Promise}
 */
function getItemEmailNotify(itemId, options = {}) {
  return get('/item/item/' + itemId + '/email-notify', {}, { silent: true, ...options })
}

/**
 * 更新本人单个帖子的私聊邮件提醒开关与接收邮箱
 * @param {number} itemId - 物品ID
 * @param {object} data
 * @param {boolean} data.emailNotify - 是否开启邮件提醒
 * @param {number|null} [data.notifyEmailId] - 指定接收提醒的已验证邮箱ID（可选，省略则走默认邮箱）
 * @returns {Promise}
 */
function updateItemEmailNotify(itemId, data) {
  const payload = {
    emailNotify: Boolean(data.emailNotify)
  }
  if (payload.emailNotify && data.notifyEmailId != null) {
    payload.notifyEmailId = Number(data.notifyEmailId)
  }
  return put('/item/item/' + itemId + '/email-notify', payload, { showLoading: true })
}

module.exports = {
  selectItemList,
  selectMyItemList,
  selectItemStats,
  selectItemByItemId,
  insertItem,
  finishItem,
  increaseViews,
  deleteMyItem,
  getItemEmailNotify,
  updateItemEmailNotify
}
