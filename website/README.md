# 北京海盛鼎铭商贸有限公司官网

现有 Vue 3 + Vite 项目，使用 Vue 服务端渲染在构建时生成静态 HTML。首页和 7 个品类详情可以直接访问，浏览器加载脚本后启用品类筛选、场景组合、区域切换与采购清单。图标使用 Lucide。

## 本地启动

需要 Node.js 22.12 或更新版本。

```sh
npm ci
npm run dev
```

用 `npm run build` 构建到 `dist/`，用 `npm run preview` 查看生产产物，用 `npm test` 构建并检查生成的 HTML、图片和 SEO 文件。

## 文件与配置

| 文件 | 用途 |
| --- | --- |
| `src/App.vue` | 首页、产品详情、区域示意和清单交互 |
| `src/catalog.js` | 公司联系方式、品类资料、采购场景和区位示意坐标 |
| `src/style.css` | 响应式布局、颜色、排版和减弱动效设置 |
| `src/entry-server.js`、`scripts/prerender.mjs` | HTML 预渲染、页面元数据、结构化数据及站点地图 |
| `public/images/` | 原创无商标 AI 示意图，均已转换为 WebP |
| `public/brand.svg` | 品牌标志「折纸海潮」 |

## 部署

发布目录为 `dist/`。静态托管应将目录 URL 解析到对应的 `index.html`，未知路由返回 `404.html`，并设置 HTTP 404 状态。

PowerShell 中用正式站点域名设置 `SITE_URL` 并构建，例如：

```powershell
$env:SITE_URL = 'https://example.com'
npm run build
```

配置正式域名后才会输出 canonical 和 sitemap 路径，并开放 robots 抓取。当前页面为简体中文，品类路由使用语言中立的标识，后续新增英文时可扩展独立语言路径及 hreflang。

## 待确认资料

- 公司电话、邮箱、详细地址及真实地图定位。站内图采用布局坐标示意，高德链接按行政区名称查询，未配置总部点位。
- 实际服务范围、产品照片、规格、包装、库存与报价。请按已核实的信息更新 `src/catalog.js` 和图片。
- 询价通过同域 /api/inquiries 提交，管理端和后端启动方式见上级 README。

