/** Same-origin website API. Static previews can render without a running backend. */
export async function requestJson(path, options = {}) {
  const response = await fetch('/api/' + path, {
    ...options,
    signal: options.signal ?? AbortSignal.timeout(10000),
    headers: { Accept: 'application/json', ...options.headers },
  })
  if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('官网接口暂时不可用')
  }
  return response.json()
}

export const loadPublicContact = () => requestJson('public/contact')
export const sendInquiry = body => requestJson('inquiries', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

