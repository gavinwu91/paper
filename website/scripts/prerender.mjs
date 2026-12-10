import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { build } from 'vite'

const result = await build({
  build: { ssr: 'src/entry-server.js', write: false, copyPublicDir: false },
})
const bundle = result.output.find((entry) => entry.type === 'chunk' && entry.isEntry)
const serverFile = new URL('../dist/.prerender.mjs', import.meta.url)
await writeFile(serverFile, bundle.code)
try {
  const { paths, render } = await import(serverFile.href)
  const template = await readFile('dist/index.html', 'utf8')
  const siteUrl = process.env.SITE_URL && new URL(process.env.SITE_URL)
  if (siteUrl && (!['https:', 'http:'].includes(siteUrl.protocol) || siteUrl.href !== siteUrl.origin + '/')) {
    throw new Error('SITE_URL must be an HTTP(S) origin without a subpath')
  }
  const origin = siteUrl?.origin
  for (const path of paths) {
    const page = await render(path, origin)
    const is404 = path === '/404.html'
    const preview = ['/tide/', '/city/'].includes(path)
    const metadata = [
      '<title>' + page.title + '</title>',
      '<meta name="description" content="' + page.description + '">',
      '<meta property="og:title" content="' + page.title + '">',
      '<meta property="og:description" content="' + page.description + '">',
      '<meta property="og:locale" content="zh_CN">',
      ...(origin && !is404 ? ['<link rel="canonical" href="' + origin + (preview ? '/' : path) + '">'] : []),
      ...(is404 || preview ? ['<meta name="robots" content="noindex">'] : [
        '<script type="application/ld+json">' + JSON.stringify(page.schema).replaceAll('<', '\\u003c') + '</script>',
      ]),
    ].join('\n    ')
    const html = template.replace(/<meta name="description"[^>]*>\s*/, '')
      .replace(/<title>.*?<\/title>/, () => metadata)
      .replace('<div id="app"></div>', () => '<div id="app">' + page.html + '</div>')
    const directory = is404 ? 'dist' : 'dist' + path
    await mkdir(directory, { recursive: true })
    await writeFile(is404 ? 'dist/404.html' : directory + 'index.html', html)
  }
  const urls = origin ? paths.filter((path) => path !== '/404.html' && !['/tide/', '/city/'].includes(path))
    .map((path) => '<url><loc>' + origin + path + '</loc></url>').join('\n') : ''
  await writeFile('dist/sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>\n')
  await writeFile('dist/robots.txt', origin ? 'User-agent: *\nAllow: /\nSitemap: ' + origin + '/sitemap.xml\n' : 'User-agent: *\nDisallow: /\n')
  console.log('Prerendered ' + paths.length + ' pages.')
} finally {
  const { unlink } = await import('node:fs/promises')
  await unlink(serverFile)
}
