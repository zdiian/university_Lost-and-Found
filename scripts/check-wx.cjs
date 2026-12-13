// node scripts/check-wx.cjs。仅在本机读取配置，不发网络请求。
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const root = path.resolve(__dirname, '../wx')
const read = file => fs.readFileSync(path.join(root, file), 'utf8').replace(/^\uFEFF/, '')
const exists = file => fs.existsSync(path.join(root, file))
function check(condition, message) {
  if (!condition) throw new Error(message)
}

const files = fs.readdirSync(root, { recursive: true })
const jsonFiles = files.filter(f => f.endsWith('.json'))
const scripts = files.filter(f => f.endsWith('.js'))
for (const file of jsonFiles) {
  try {
    JSON.parse(read(file))
  } catch {
    throw new Error('JSON 无法解析 ' + file)
  }
}
const pages = JSON.parse(read('app.json')).pages
for (const page of pages) {
  for (const ext of ['js', 'json', 'wxml', 'wxss']) {
    check(exists(page + '.' + ext), '页面文件不完整 ' + page)
  }
}
for (const file of scripts) {
  const code = read(file)
  new vm.Script(code, { filename: file })
  for (const [, ref] of code.matchAll(/require\(['"](\.[^'"]+)['"]\)/g)) {
    const target = path.join(path.dirname(file), ref)
    check(exists(target) || exists(target + '.js') || exists(target + '/index.js') ||
      target === 'config.local', '模块路径无效 ' + file)
  }
  check(!/DEEPSEEK_API_KEY|WX_SECRET|JWT_SECRET|DB_PASSWORD|jscode2session|sk-[a-zA-Z0-9]{20,}/.test(code),
    '客户端出现后端配置 ' + file)
  if (file.startsWith('pages' + path.sep) || file.startsWith('api' + path.sep)) {
    check(!/https?:\/\/[\w.-]+/.test(code), '请集中配置服务地址 ' + file)
  }
}
const template = JSON.parse(read('project.config.example.json'))
check(template.appid === 'touristappid', '模板中不能放入个人 AppID')
if (exists('project.config.json')) {
  const current = JSON.parse(read('project.config.json'))
  check(Boolean(current.appid), '本机项目未填 AppID')
}
for (const version of ['develop', 'trial', 'release']) {
  let app
  const config = { development: 'http://localhost:8080', production: 'https://example.invalid' }
  vm.runInNewContext(read('app.js'), {
    require: () => config,
    wx: { getAccountInfoSync: () => ({ miniProgram: { envVersion: version } }) },
    App: value => { app = value }
  })
  check(app.globalData.baseUrl === config[version === 'develop' ? 'development' : 'production'],
    '环境选择错误 ' + version)
}
console.log('PASS', pages.length, 'pages,', scripts.length, 'JS,', jsonFiles.length, 'JSON, develop/trial/release')
