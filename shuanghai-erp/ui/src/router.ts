import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { useAuthStore } from './authStore'

const catalog = () => import('./CatalogPage.vue')
const orders = () => import('./OrdersPage.vue')

export const navigation: { label: string; routes: RouteRecordRaw[] }[] = [
  {
    label: '基础资料',
    routes: [
      { path: '/customers', component: catalog, props: { type: 'customers' }, meta: { title: '客户' } },
      { path: '/suppliers', component: catalog, props: { type: 'suppliers' }, meta: { title: '供应商管理' } },
      { path: '/products', component: catalog, props: { type: 'products' }, meta: { title: '商品' } },
    ],
  },
  {
    label: '进销存',
    routes: [
      { path: '/purchase', component: orders, props: { kind: 'PURCHASE' }, meta: { title: '采购入库' } },
      { path: '/sales', component: orders, props: { kind: 'SALE' }, meta: { title: '销售出库' } },
      { path: '/stock', component: () => import('./StockPage.vue'), meta: { title: '库存查询' } },
    ],
  },
]

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/customers' },
    { path: '/login', component: () => import('./LoginPage.vue'), meta: { title: '登录' } },
    { path: '/password', component: () => import('./PasswordPage.vue'), meta: { title: '修改密码' } },
    { path: '/accounts', component: () => import('./AccountsPage.vue'), meta: { title: '员工账号', administrator: true } },
    ...navigation.flatMap(group => group.routes),
    { path: '/:pathMatch(.*)*', redirect: '/customers' },
  ],
  scrollBehavior: (_to, _from, savedPosition) => savedPosition ?? { top: 0 },
})

export function destination(redirect: unknown) {
  if (typeof redirect === 'string' && (redirect === '/accounts' || navigation.some(group => group.routes.some(route => route.path === redirect)))) {
    return redirect
  }
  return '/customers'
}

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.restore().catch(() => { /* The login page keeps a retry path if the service is unavailable. */ })
  if (to.path === '/login') {
    if (!auth.account) return true
    if (auth.account.mustChangePassword) return { path: '/password', query: { next: to.query.next } }
    return destination(to.query.next)
  }
  if (!auth.account) return { path: '/login', query: { next: to.path } }
  if (auth.account.mustChangePassword && to.path !== '/password') return { path: '/password', query: { next: to.path } }
  if (to.meta.administrator && !auth.account.administrator) return '/customers'
  return true
})

router.afterEach(to => { document.title = to.meta.title ? `${to.meta.title} · 双海进销存` : '双海进销存' })
