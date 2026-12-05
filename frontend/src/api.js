export async function api(path, { method = 'GET', body, token } = {}) {
  const headers = { Accept: 'application/json' }
  if (body) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      cache: 'no-store',
    })
  } catch {
    throw new Error('无法连接服务，请检查 FastAPI 是否已启动')
  }

  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    const detail = data?.detail
    const message = typeof detail === 'string'
      ? detail
      : response.status === 422 ? '请检查必填字段、日期和输入长度' : `服务响应异常（${response.status}）`
    throw Object.assign(new Error(message), { status: response.status })
  }
  return {
    data,
    requestId: response.headers.get('X-Request-ID'),
    hasMore: response.headers.get('X-Has-More') === 'true',
  }
}
