import assert from 'node:assert/strict'
import { access, readFile } from 'node:fs/promises'
import { places } from '../src/city.js'
import { company, products, productPath, districts } from '../src/catalog.js'

const read = (path) => readFile('dist/' + path, 'utf8')
const homepage = await read('index.html')
assert.match(homepage, /<h1[^>]*>海纳百川/)
assert.match(homepage, /留下回复方式/)
assert.ok(homepage.includes('href="/solutions/property/"'))
const city = await read('city/index.html')
assert.match(homepage, /对比纸品/)
assert.match(city, /class="model"/)
for (const [index, place] of places.entries()) {
  assert.ok(city.includes('href="#city-stop-' + index + '"'))
  assert.ok(city.includes('id="city-stop-' + index + '"'))
  assert.ok(city.includes(place.spot))
}
for (const product of products) {
  assert.ok(homepage.includes('aria-label="' + product.name + '加入采购清单"'))
}
const property = await read('solutions/property/index.html')
assert.match(property, /一栋楼的用纸/)
assert.match(property, /id="inquiry"/)
assert.match(property, /aria-pressed="true"[^>]*>[^]*?公共洗手间/)
assert.match(property, /<title>北京楼宇物业用纸采购｜海盛鼎铭<\/title>/)
assert.match(homepage, /从通州出发，北京 16 区可达/)
assert.equal(districts.length, 16)
assert.equal(homepage.match(/class="arc"/g)?.length, districts.length - 1)
for (const {name} of districts) assert.ok(homepage.includes('>' + name + '区</title>'))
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
  assert.equal(sitemap.match(/<loc>/g)?.length, products.length + 2)
} else {
  assert.match(robots, /Disallow: \//)
}
console.log('Verified homepage, city stops, catalog actions, ' + products.length + ' product pages, property route, images, metadata and crawl configuration.')
