import { createSSRApp } from 'vue'
import { renderToString } from 'vue/server-renderer'
import App from './App.vue'
import { company, products, productPath } from './catalog.js'

export const paths = ['/', '/tide/', '/city/', '/solutions/property/', ...products.map(({ id }) => productPath(id)), '/404.html']

export async function render(path, origin) {
  const product = products.find(({ id }) => productPath(id) === path)
  const propertyPage = path === '/solutions/property/'
  const title = propertyPage ? '北京楼宇物业用纸采购｜海盛鼎铭' : product ? product.name + '采购选型｜海盛鼎铭' : path === '/' ? '海盛鼎铭｜北京商用生活用纸采购' : '页面未找到｜海盛鼎铭'
  const description = product
    ? product.intro + '查看' + product.name + '的采购核对项，生成询价清单。'
    : propertyPage
      ? '按公共洗手间、前台会议室和保洁库选大盘纸、擦手纸和抽纸，核对纸架规格并整理楼宇采购询价。'
      : '海盛鼎铭位于北京通州，面向酒店、餐饮、物业和办公场景，供应卷纸、大盘纸、餐巾纸、抽纸、擦手纸等商用生活用纸，并提供采购清单工具。'
  const organization = {
    '@type': 'Organization',
    name: company.name,
    address: { '@type': 'PostalAddress', addressLocality: '北京市', addressRegion: '通州区', addressCountry: 'CN' },
    ...(origin && { url: origin + '/', logo: origin + '/brand.svg' }),
  }
  const schema = {
    '@context': 'https://schema.org',
    '@graph': [organization, ...(product ? [{
      '@type': 'WebPage', name: title, description,
      about: { '@type': 'Thing', name: product.name },
      ...(origin && { url: origin + path }),
    }] : [])],
  }
  return {
    html: await renderToString(createSSRApp(App, { path })),
    title: path === '/city/' ? '一张纸展开一座城｜海盛鼎铭' : path === '/tide/' ? '纸向未来｜海盛鼎铭' : title, description, schema,
  }
}
