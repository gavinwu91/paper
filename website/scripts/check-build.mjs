import assert from 'node:assert/strict'
import { access, readFile } from 'node:fs/promises'
import { company, products, productPath } from '../src/catalog.js'

const read = (path) => readFile('dist/' + path, 'utf8')
const homepage = await read('index.html')
assert.match(homepage, /<h1[^>]*>海纳百川/)
assert.match(homepage, /留下回复方式/)
assert.match(homepage, /实际服务范围待确认/)
assert.equal(homepage.match(/name="description"/g)?.length, 1)
assert.match(homepage, /application\/ld\+json/)
assert.ok(homepage.includes(company.name))
await access('dist/images/hero.webp')

for (const { id, name } of products) {
  const path = productPath(id)
  const detail = await read(path.slice(1) + 'index.html')
  assert.ok(homepage.includes('href="' + path + '"'))
  assert.ok(detail.includes('<h1>' + name + '</h1>'))
  assert.ok(detail.includes('/?product=' + id + '#inquiry'))
  await access('dist/images/' + id + '.webp')
}
assert.match(await read('404.html'), /noindex/)
const robots = await read('robots.txt')
const sitemap = await read('sitemap.xml')
if (process.env.SITE_URL) {
  const origin = new URL(process.env.SITE_URL).origin
  assert.ok(robots.includes('Sitemap: ' + origin + '/sitemap.xml'))
  assert.ok(homepage.includes('rel="canonical" href="' + origin + '/"'))
  assert.equal(sitemap.match(/<loc>/g)?.length, products.length + 1)
} else {
  assert.match(robots, /Disallow: \//)
}
console.log('Verified homepage, ' + products.length + ' product pages, images, metadata and crawl configuration.')
