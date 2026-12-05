<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from './api.js'

const categories = {
  umbrella: '雨伞', electronics: '电子设备', card: '证件和卡片',
  clothing: '衣物和配饰', books: '书籍和文具', other: '其他',
}
const statuses = { pending_claim: '待认领', pending_handover: '待交接', returned: '已归还', searching: '寻找中', resolved: '已找回' }
const postTypes = { found: '招领帖', lost: '寻物帖' }
const sessionKey = 'campus-lost-found-token'
const token = ref(sessionStorage.getItem(sessionKey) || '')
const user = ref(null)
const credentials = reactive({ username: '', password: '' })
const form = reactive(emptyPost())
const posts = ref([])
const listType = ref('found')
const listPage = ref(1)
const hasMore = ref(false)
const notices = ref([])
const noticesLoading = ref(false)
const noticesError = ref('')
const matchDetail = ref(null)
const detailLoading = ref(false)
const loading = ref(true)
const checkingSession = ref(Boolean(token.value))
const signingIn = ref(false)
const publishing = ref(false)
const loginError = ref('')
const listError = ref('')
const postError = ref('')
const published = ref(null)
const timeFormatter = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  timeZone: 'Asia/Shanghai', hourCycle: 'h23',
})

function emptyPost() {
  return { type: 'found', title: '', category: '', campus: '', building: '', location_detail: '', occurred_on: '', description: '' }
}

function signOut() {
  token.value = ''
  user.value = null
  sessionStorage.removeItem(sessionKey)
  credentials.username = ''
  credentials.password = ''
  published.value = null
  postError.value = ''
  loginError.value = ''
  notices.value = []
  noticesError.value = ''
  noticesLoading.value = false
  matchDetail.value = null
  detailLoading.value = false
  Object.assign(form, emptyPost())
}

async function restoreSession() {
  if (!token.value) return
  try {
    user.value = (await api('/me', { token: token.value })).data
    loadNotifications()
  } catch (error) {
    if (error.status === 401) signOut()
    loginError.value = error.message
  } finally {
    checkingSession.value = false
  }
}

async function signIn() {
  signingIn.value = true
  loginError.value = ''
  try {
    const { data } = await api('/auth/login', { method: 'POST', body: credentials })
    const profile = await api('/me', { token: data.access_token })
    sessionStorage.setItem(sessionKey, data.access_token)
    token.value = data.access_token
    user.value = profile.data
    loadNotifications()
  } catch (error) {
    loginError.value = error.message
  } finally {
    credentials.password = ''
    signingIn.value = false
  }
}

async function loadPosts() {
  loading.value = true
  listError.value = ''
  try {
    const query = new URLSearchParams({ type: listType.value, page: listPage.value })
    if (listType.value === 'found') query.set('status', 'pending_claim')
    const { data, hasMore: next } = await api(`/posts?${query}`)
    posts.value = data
    hasMore.value = next
  } catch (error) {
    listError.value = error.message
  } finally {
    loading.value = false
  }
}

function showPosts(type, page = 1) {
  listType.value = type
  listPage.value = page
  posts.value = []
  hasMore.value = false
  return loadPosts()
}

async function loadNotifications() {
  const session = token.value
  noticesLoading.value = true
  noticesError.value = ''
  try {
    const { data } = await api('/me/notifications', { token: session })
    if (session === token.value) notices.value = data
  } catch (error) {
    if (session === token.value) noticesError.value = error.message
  } finally {
    if (session === token.value) noticesLoading.value = false
  }
}

async function viewMatch(postId) {
  const session = token.value
  detailLoading.value = true
  matchDetail.value = null
  noticesError.value = ''
  try {
    const { data } = await api(`/posts/${postId}`)
    if (session === token.value) matchDetail.value = data
  } catch (error) {
    if (session === token.value) noticesError.value = error.message
  } finally {
    if (session === token.value) detailLoading.value = false
  }
}

async function publish() {
  publishing.value = true
  postError.value = ''
  published.value = null
  try {
    const { data, requestId } = await api('/posts', { method: 'POST', body: form, token: token.value })
    published.value = { id: data.id, requestId }
    Object.assign(form, emptyPost(), { type: data.type })
    await showPosts(data.type)
  } catch (error) {
    if (error.status === 401) {
      const draft = { ...form }
      signOut()
      Object.assign(form, draft)
      loginError.value = error.message
    } else {
      postError.value = error.message
    }
  } finally {
    publishing.value = false
  }
}

onMounted(() => {
  loadPosts()
  restoreSession()
})
</script>

<template>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand"><span class="brand-mark" aria-hidden="true">寻</span>校园失物招领</div>
      <div v-if="user" class="account">
        <span>{{ user.display_name }} <small>@{{ user.username }}</small></span>
        <button class="quiet" type="button" :disabled="publishing" @click="signOut">退出</button>
      </div>
      <a v-else class="quiet" href="#account-panel">账号登录</a>
    </div>
  </header>

  <main class="layout">
    <section class="board" aria-labelledby="board-title">
      <div class="board-header">
        <div>
          <h1 id="board-title">{{ listType === 'found' ? '招领公告' : '寻物公告' }}</h1>
          <div class="list-switch" aria-label="帖子类型">
            <button v-for="(label, type) in postTypes" :key="type" type="button" class="quiet"
              :aria-pressed="listType === type" :disabled="loading || publishing" @click="showPosts(type)">{{ label }}</button>
          </div>
        </div>
        <button class="quiet refresh" type="button" :disabled="loading || publishing" @click="loadPosts">刷新列表</button>
      </div>

      <p v-if="loading && !posts.length" class="notice" role="status">正在读取帖子…</p>
      <p v-else-if="listError" class="notice error" role="alert">{{ listError }}</p>
      <div v-else-if="!posts.length" class="notice empty">
        <h2>这页暂无{{ postTypes[listType] }}</h2>
      </div>

      <ul v-if="posts.length" class="post-list">
        <li v-for="post in posts" :key="post.id">
          <article class="post-card">
            <div class="card-top">
              <span class="category">{{ categories[post.category] }}</span>
              <span class="post-status">{{ statuses[post.status] }}</span>
            </div>
            <h2>{{ post.title }}</h2>
            <p class="description">{{ post.description }}</p>
            <dl class="post-details">
              <div><dt>{{ post.type === 'found' ? '捡到地点' : '丢失地点' }}</dt><dd>{{ post.campus }} · {{ post.building }} · {{ post.location_detail }}</dd></div>
              <div><dt>{{ post.type === 'found' ? '捡到日期' : '丢失日期' }}</dt><dd><time :datetime="post.occurred_on">{{ post.occurred_on }}</time></dd></div>
            </dl>
            <footer class="post-footer">
              <span>{{ post.publisher_name }}</span>
              <time :datetime="post.created_at">{{ timeFormatter.format(new Date(post.created_at)) }} 发布</time>
              <span class="post-number">#{{ post.id }}</span>
            </footer>
          </article>
        </li>
      </ul>
      <nav v-if="listPage > 1 || hasMore" class="page-controls" aria-label="帖子分页">
        <button type="button" class="quiet" :disabled="listPage === 1 || loading || publishing" @click="showPosts(listType, listPage - 1)">上一页</button>
        <span>第 {{ listPage }} 页</span>
        <button type="button" class="quiet" :disabled="!hasMore || loading || publishing" @click="showPosts(listType, listPage + 1)">下一页</button>
      </nav>
    </section>

    <aside id="account-panel" class="panel" aria-labelledby="panel-title">
      <template v-if="checkingSession">
        <h2 id="panel-title">正在恢复登录</h2>
        <p role="status">正在核对账号…</p>
      </template>
      <template v-else-if="!user">
        <h2 id="panel-title">账号登录</h2>
        <p class="panel-intro">使用预建账号登录后，即可发布帖子和查看提醒。</p>
        <form class="form" @submit.prevent="signIn">
          <label for="username">账号
            <input id="username" v-model.trim="credentials.username" autocomplete="username" maxlength="32" required />
          </label>
          <label for="password">密码
            <input id="password" v-model="credentials.password" type="password" autocomplete="current-password" maxlength="128" required />
          </label>
          <p v-if="loginError" class="error" role="alert">{{ loginError }}</p>
          <button class="primary" type="submit" :disabled="signingIn">{{ signingIn ? '正在登录…' : '登录' }}</button>
        </form>
      </template>
      <template v-else>
        <h2 id="panel-title">发布{{ postTypes[form.type] }}</h2>
        <div v-if="published" class="result" role="status">
          <strong>发布成功 · 帖子 #{{ published.id }}</strong>
          <span v-if="published.requestId">请求 ID <code>{{ published.requestId }}</code></span>
        </div>
        <form class="form" @submit.prevent="publish">
          <label for="post-type">帖子类型
            <select id="post-type" v-model="form.type" :disabled="publishing">
              <option v-for="(label, type) in postTypes" :key="type" :value="type">{{ label }}</option>
            </select>
          </label>
          <label for="title">物品名称
            <input id="title" v-model.trim="form.title" placeholder="如黑色折叠伞" maxlength="80" required />
          </label>
          <div class="fields">
            <label for="category">类别
              <select id="category" v-model="form.category" required>
                <option value="" disabled>请选择</option>
                <option v-for="(label, value) in categories" :key="value" :value="value">{{ label }}</option>
              </select>
            </label>
            <label for="occurred-on">{{ form.type === 'found' ? '捡到日期' : '丢失日期' }}
              <input id="occurred-on" v-model="form.occurred_on" type="date" min="1000-01-01" max="9999-12-31" required />
            </label>
          </div>
          <div class="fields">
            <label for="campus">校区
              <input id="campus" v-model.trim="form.campus" placeholder="如主校区" maxlength="50" required />
            </label>
            <label for="building">楼栋
              <input id="building" v-model.trim="form.building" placeholder="如图书馆" maxlength="60" required />
            </label>
          </div>
          <label for="location-detail">具体地点
            <input id="location-detail" v-model.trim="form.location_detail" placeholder="如二楼自习区" maxlength="120" required />
          </label>
          <label for="description">公开描述
            <textarea id="description" v-model.trim="form.description" placeholder="描述物品外观或当时的情况" rows="3" maxlength="1000" required></textarea>
          </label>
          <p v-if="postError" class="error" role="alert">{{ postError }}</p>
          <button class="primary" type="submit" :disabled="publishing || loading">{{ publishing ? '正在发布…' : `发布${postTypes[form.type]}` }}</button>
        </form>
        <section class="notifications" aria-labelledby="notifications-title">
          <div class="notifications-header">
            <h2 id="notifications-title">匹配提醒</h2>
            <button type="button" class="quiet" :disabled="noticesLoading" @click="loadNotifications">刷新提醒</button>
          </div>
          <p v-if="noticesError" class="error" role="alert">{{ noticesError }}</p>
          <p v-else-if="noticesLoading && !notices.length" role="status">正在读取提醒…</p>
          <p v-else-if="!noticesLoading && !notices.length">暂无匹配提醒。</p>
          <ul v-if="notices.length">
            <li v-for="notice in notices" :key="notice.id">
              <p>你的「{{ notice.lost_title }}」可能匹配「{{ notice.found_title }}」。</p>
              <button type="button" class="quiet" :disabled="detailLoading" @click="viewMatch(notice.found_post_id)">查看招领帖 #{{ notice.found_post_id }}</button>
            </li>
          </ul>
          <article v-if="matchDetail" class="notice" aria-label="候选招领帖">
            <h3>{{ matchDetail.title }}</h3>
            <p>{{ matchDetail.campus }} · {{ matchDetail.building }} · {{ matchDetail.location_detail }}</p>
            <p>{{ matchDetail.occurred_on }} 捡到 · {{ statuses[matchDetail.status] }}</p>
            <p>{{ matchDetail.description }}</p>
          </article>
        </section>
      </template>
    </aside>
  </main>
</template>
