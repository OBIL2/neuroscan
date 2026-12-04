// Vite uses the local Django server unless a deployment URL is configured.
const base = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api').replace(/\/+$/, '')

export async function request(path, { method = 'GET', body, token, signal } = {}) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(body)
  }

  let response
  try {
    response = await fetch(base + path, { method, headers, body, signal })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new Error('Server not reachable, try again.')
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)

  // Django returns HTTP 200 for an image it rejects as a non-MRI.
  if (!response.ok || !data || data.status === 'invalid_image') {
    const message = response.status === 401
      ? (token ? 'Your session expired. Sign in again.' : 'Incorrect username or password.')
      : data?.error || data?.detail || 'The server could not complete the request.'
    throw Object.assign(new Error(message), {
      status: response.status,
      fields: data?.fields || {},
    })
  }
  return data
}
