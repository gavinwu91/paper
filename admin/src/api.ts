export interface Row {
  ID: string | number
  COMPANY: string
  CONTACT: string
  STATUS?: string
  SOURCE?: string
  SCENE?: string
  DISTRICT?: string
  CREATED_AT?: string
  NEXT_DATE?: string
  NOTES?: string
  INQUIRIES?: number
}
export interface Log { ID:number; NOTE:string; CREATED_AT:string; AGENT:string; STATUS?:string; NEXT_DATE?:string }
export interface CustomerDetail { customer:Row; inquiries:Row[]; notes:Log[] }
export interface InquiryDetail { inquiry:Row; items:{PRODUCT:string;QUANTITY:string;SPEC:string}[]; related:Row[]; history:Log[] }

async function request(path:string, options?:RequestInit):Promise<Response> {
  const response = await fetch('/api/admin/' + path, options)
  if (response.status === 401 || response.redirected) {
    location.assign('/login')
    throw new Error('请重新登录')
  }
  if (!response.ok) throw new Error('操作失败，请稍后重试')
  return response
}
export async function api<T>(path:string):Promise<T> {
  return (await request(path)).json()
}
export async function save(path:string, body:object) {
  const {token} = await api<{token:string}>('token')
  await request(path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-TOKEN':token},body:JSON.stringify(body)})
}
