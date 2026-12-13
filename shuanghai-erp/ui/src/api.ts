export type CatalogType = 'customers' | 'suppliers' | 'products'
export type OrderKind = 'PURCHASE' | 'SALE'
export type WarehouseCode = 'SHARED' | 'HAISHENG' | 'HAIZHILIAN'

export interface BillingEntity { code: string; name: string; registrationLabel: string }
export interface Warehouse { code: WarehouseCode; label: string; entityCode: string | null }
export interface Partner {
  id: number; name: string; contact: string; phone: string; address: string; active: boolean
}
export interface Product {
  id: number; sku: string; name: string; spec: string; baseUnit: string; caseUnits: number; active: boolean;
  defaultPurchasePrice: number | null
}
export interface Stock {
  productId: number; sku: string; name: string; spec: string; baseUnit: string; caseUnits: number; quantity: number;
  shippedByEntity: Record<string, number>
}
export interface StockMovement {
  orderId: number; kind: OrderKind; entityName: string; partnerName: string; baseUnit: string;
  quantityChange: number; createdAt: string; voidedAt: string | null
}
export interface StockOrder {
  id: number; kind: OrderKind; entityName: string; warehouse: WarehouseCode; partnerName: string;
  total: number; note: string; createdAt: string; voidedAt: string | null
}
export interface Line {
  productId: number; sku: string; name: string; spec: string; unitLabel: string; baseUnit: string;
  caseUnits: number; quantity: number; baseQuantity: number; unitPrice: number
}
export interface OrderDetail { order: StockOrder; lines: Line[] }

export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly code?: string) { super(message) }
}

interface CsrfToken { headerName: string; token: string }
let csrfRequest: Promise<CsrfToken> | undefined

export function clearCsrf() { csrfRequest = undefined }

function csrf() {
  if (!csrfRequest) {
    const request = api<CsrfToken>('/auth/csrf')
    csrfRequest = request
    void request.catch(() => { if (csrfRequest === request) clearCsrf() })
  }
  return csrfRequest
}

async function fetchApi(path: string, init: RequestInit) {
  try {
    return await fetch('/api' + path, { ...init, credentials: 'same-origin', cache: 'no-store' })
  } catch {
    throw new ApiError(0, '无法连接服务，请检查后端是否已启动。')
  }
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const headers = new Headers()
  let payload: BodyInit | undefined
  if (body instanceof URLSearchParams) payload = body
  else if (body !== undefined) {
    headers.set('Content-Type', 'application/json')
    payload = JSON.stringify(body)
  }
  let response: Response
  if (['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    response = await fetchApi(path, { method, headers })
  } else {
    const attachToken = async () => {
      const token = await csrf()
      headers.set(token.headerName, token.token)
    }
    await attachToken()
    response = await fetchApi(path, { method, headers, body: payload })
    if (response.status === 403 && (await response.clone().json().catch(() => ({}))).code === 'CSRF') {
      clearCsrf()
      await attachToken()
      response = await fetchApi(path, { method, headers, body: payload })
    }
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    if (response.status === 401 && error.code === 'UNAUTHENTICATED' && path !== '/auth/session') {
      window.dispatchEvent(new Event('erp-session-ended'))
    }
    throw new ApiError(response.status, error.message || '操作失败，请稍后重试。', error.code)
  }
  return response.status === 204 ? undefined as T : response.json()
}

export const errorText = (error: unknown) => error instanceof Error ? error.message : '操作失败，请稍后重试。'
export const money = (amount: number) => amount.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const dateTime = (value: string) => new Date(value).toLocaleString('zh-CN', {
  timeZone: 'Asia/Shanghai', hour12: false,
})
export const orderNumber = (order: Pick<StockOrder, 'kind' | 'id'>) => (order.kind === 'SALE' ? 'XS-' : 'CG-') + String(order.id).padStart(6, '0')
