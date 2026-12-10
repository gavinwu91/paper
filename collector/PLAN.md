# 获客系统（collector）开发计划

> 本文是写代码时的依据。开始编码前按顺序读：本文 → `collector/README.md`（客户类型与优先级）→ `backend/persistence/src/main/resources/schema.sql` 和 `crm.sql`（表结构）→ `backend/persistence/.../PaperStore.java`（现有代码风格）。
>
> 第 13 节是**待确认的问题**。没有答案的项先按文中的默认做法写，并在代码里标 `TODO(确认)`。

---

## 1. 背景：整个项目要做成什么

家里做北京生活用纸批发（海盛鼎铭商贸），传统上靠线下人脉销售。目标是建立一套**多渠道获客 + 统一客户管理**的互联网销售体系：

| 渠道 | 作用 | 状态 |
| --- | --- | --- |
| 企业官网（`website/`） | 线上门面，SEO 搜索获客，询价入口 | 已上线第一版 |
| **企业数据库主动开发（`collector/`）** | 采集北京潜在企业客户，筛选后由销售联系 | **本文要做的** |
| 招投标监控 | 发现已有纸品采购需求的单位 | 本文第二阶段 |
| 抖音短视频 | 内容获客（供应商家已验证此路可行） | 运营工作，不在本仓库 |
| 地图商户入驻、1688 | 本地搜索与批发平台获客 | 运营工作，不在本仓库 |
| 微信私域 | 成交客户的复购 | 运营工作，后续 CRM 支持 |

所有渠道的线索最后都进入**同一个后端和数据库**（`backend/` + MySQL），在管理后台（`admin/`）里统一去重、分配、跟进、报价、成交和复购。这就是"获客中台"。

日常跟进客户的是家里人，所以后台要简单：系统负责把线索整理好、排好优先级，人只跟进值得跟进的。

## 2. collector 的职责边界

**collector 负责：**

1. 从合法渠道采集北京企业的公开信息
2. 清洗、去重、合并
3. 补充官网上的公开联系方式
4. 给线索打分
5. 写入 `sales_lead` 等表

**collector 不负责（由 backend 和 admin 做）：**

- 线索分配、跟进记录、转客户、报价、订单
- 发邮件、打电话等对外联系。第一期不做任何自动群发，见第 11 节。

## 3. 技术决策

| 项 | 决定 | 理由 |
| --- | --- | --- |
| 语言 | **Java 25 + Spring Boot 4.1.2**（与 backend 一致） | 用户是 Java 程序员，便于自己维护。README 里早先写的 Python 方案作废。 |
| 形态 | `collector/` 下**独立的 Spring Boot 应用**，不开 Web 端口，用命令行子命令运行；以后可加定时任务 | 采集任务耗时长、会失败重试，与官网后端分开进程，互不影响 |
| 数据访问 | `JdbcTemplate`，风格同 `PaperStore` | 与现有代码一致，不引入 JPA |
| HTTP | JDK `HttpClient`，或 Spring `RestClient` | 够用 |
| 网页解析 | Jsoup。只有页面必须靠脚本渲染时才考虑 Playwright（第一期不引入） | |
| 数据库 | 与 backend 共用 MySQL 8 | 表结构归 backend 管，collector 只读写，不建表 |
| 中间件 | 第一期**不用** Redis、Kafka、XXL-JOB | 采集进度记在 MySQL 的 `collect_task` 表里就够了 |
| AI 分析 | 第二阶段。接 OpenAI 兼容接口（本地 Qwen 或 Gemma） | 只做分类和打分建议，不负责编造事实 |

## 4. 第一期范围与验收

**采集范围，三类客户：**

1. 酒店、度假村、民宿
2. 写字楼、商业综合体
3. 物业公司、保洁公司

**目标：**

| 指标 | 目标 |
| --- | --- |
| 有效企业样本 | 500 家以上（去重后，有电话或官网） |
| 高优先级线索 | 30 条，由销售人工确认值得联系 |
| 有效沟通 | 5 次，即对方愿意了解报价或要样品 |

**验收标准**：采集数量不是重点，关键是能不能找到真正的采购方、拿到询价。先挑 2～3 个区试跑（默认朝阳、海淀、顺义），流程跑通后再扩到全市。

## 5. 数据源

### 5.1 高德地图 POI 2.0（主力，P0）

- 接口：多边形搜索 `https://restapi.amap.com/v5/place/polygon`，参数包括 `key`、`polygon`、`types`、`keywords`、`page_size`、`page_num`、`show_fields=business`。**写代码前先打开官方文档核对参数和返回字段**，以文档为准。
- 返回的关键字段：`id`、`name`、`type`、`typecode`、`address`、`location`（"lng,lat"，GCJ-02 坐标）、`adname`（区）、`business.tel`。
- **限制：同一组查询条件最多翻页拿到约 200 条。** 所以必须做网格拆分：
  - 北京范围约为经度 115.42～117.51、纬度 39.44～41.06。按区试跑时，用该区的外包矩形。
  - 先切成约 5km × 5km 的格子，每个格子对应 `collect_task` 表里一条 `pending` 记录。
  - 采集一个格子时先查第 1 页拿到 `count`。如果 `count` 达到上限（≥ 200），就把格子标为 `split`，切成 4 个子格子（`depth + 1`）重新入队。否则逐页采完，标为 `done`。
  - 每页采完更新 `page_done`，中断后从断点继续。
- **分类**（具体编码从高德《POI 分类编码表》查，做成配置，不要写死在代码里）：
  - 酒店度假村：住宿服务 `100000`，靠名称或 type 中的"度假村"区分度假村。
  - 写字楼：商务住宅 `120000` 中的楼宇、商务写字楼小类。
  - 商业综合体：购物服务 `060000` 中的商场小类。
  - 物业、保洁：生活服务 `070000`，再用 `keywords=物业`、`keywords=保洁` 单独各跑一遍。
- **配额**：每天调用次数有限，在配置里设每日上限，达到上限就退出，第二天继续。请求间隔默认 300ms，遇到限流错误码就等待后重试（指数退避，最多 3 次）。
- 每条原始返回都写入 `lead_source.raw`，`source_ref` 填高德的 POI `id`。

### 5.2 北京市公共数据开放平台（补充，P0）

- 平台上有一个"宾馆酒店"数据集（由市残联提供），约 4249 条，2024-03 更新。字段有名称、地址、区划、街道、酒店类型、经纬度。
- 由用户在 data.beijing.gov.cn **手动下载** CSV 或 Excel，collector 提供 `import-opendata <文件>` 命令导入。不要去绕过登录。
- 先确认文件里经纬度用的是哪个坐标系，必要时转换成 GCJ-02。
- `source = open_data`，`source_ref` = 数据集编号 + 行号，或该行自带的 id。

### 5.3 官网公开联系方式提取（P0）

只处理有 `website` 的线索。高德 POI 不一定带官网，没有的先跳过；不要去抓搜索引擎找官网。

1. 先读 `robots.txt`，禁止访问的就不抓。
2. 抓首页，再找同域名下链接文字含"联系 / 联系我们 / contact / 关于 / about / 合作"的页面，最多再抓 3 页。
3. 用正则提取邮箱、座机、手机号，以及"商务合作 / 采购 / 招商"附近的文字作为 `purpose`。每条都记录 `source_url`。
4. 限速：同一个域名每 2 秒最多 1 个请求，超时 10 秒。User-Agent 用通用名称（如 `PaperCollector/0.1`），不放任何个人信息。
5. 遇到验证码、需要登录或返回 403、429，就记录下来跳过，**不要尝试绕过**。

### 5.4 招投标公告（第二阶段，P1）

- 来源：中国政府采购网、北京市政府采购网、北京市公共资源交易服务平台。
- 关键词：卫生纸、卷纸、大盘纸、擦手纸、抽纸、餐巾纸、纸巾、生活用纸、保洁用品、清洁用品。
- 写入 `tender_notice`，从中解析出采购单位，按名称匹配或新建 `sales_lead`（类别：医疗、学校、机关、养老）。有合同到期日的，提前 60 天生成 `crm_task`（类型"招标"）。
- 低频访问，每次请求间隔 3 秒以上。遇到验证码就停下，改为手动导入。

### 5.5 企业信息（人工，暂不开发）

国家企业信用信息公示系统和企查查、天眼查的网页版，由销售在跟进重点客户时手动查，把统一社会信用代码、集团关系填进后台。第一期**不接付费 API，也不批量抓取**。

## 6. 处理流程

```text
采集原始记录 → 标准化 → 去重合并为 sales_lead → 官网补充联系方式 → 打分 → （第二阶段）AI 分析
```

### 6.1 标准化

- `normalized_name`：全角转半角，去掉空格，去掉括号及其中的内容（如"（国贸店）"），统一小写。品牌名从括号前的部分提取，写入 `brand`。
- 电话：拆成多条，去掉空格和横线，区分座机和手机（`1[3-9]\d{9}` 为手机）。
- 区县：优先用来源自带的区县字段（如高德的 `adname`），没有的话从地址里匹配北京 16 个区名。

### 6.2 去重规则（按顺序判断）

1. 同一个 `source + source_ref` 已存在：更新那条记录。
2. `normalized_name` 相同且两点距离 < 100 米：视为同一家。
3. 有一个电话号码相同且两点距离 < 300 米：视为同一家。
4. 都不满足：新建一条线索。

合并时保留所有来源，往 `lead_source` 追加记录。字段取值优先级：人工 > 官网 > 高德 > 开放数据。

### 6.3 连锁与集团

- 采集完一批后统计北京每个 `brand` 的门店数，写入 `chain_size`。
- 目标是逐步建立"集团 → 门店"的关系。一个物业公司或连锁品牌拿下一次，可能就进入几十个项目，所以连锁和集团要优先开发。第一期只用 `brand` 和 `chain_size` 表达。

### 6.4 打分规则（0～100，第一期按规则算，不用 AI）

| 条件 | 加分 |
| --- | --- |
| 类别：酒店、度假村 | +40 |
| 类别：物业、保洁 | +35 |
| 类别：写字楼、商业综合体 | +30 |
| 类别：餐饮、医疗、学校、养老 | +25 |
| 类别：健身、洗浴等休闲场所 | +15 |
| 有座机或总机 | +10 |
| 有官网 | +5 |
| 有商务或采购邮箱 | +10 |
| `chain_size` ≥ 3 | +10 |
| `chain_size` ≥ 10 | 再 +10 |
| 名称或类型含"度假村 / 国际 / 大酒店 / 宾馆"，或四星、五星 | +10 |
| 出现在招投标公告中 | +20 |
| 勿扰 | 归零 |

总分超过 100 按 100 计。打分规则放在配置或单独的类里，方便调整。

### 6.5 AI 分析（第二阶段）

输入线索资料和官网文本，输出 JSON：类型、规模推测、采购场景、推荐产品（用官网品类代码）、优先级建议、理由。结果存入 `lead_analysis`。

**提示词必须要求**：不确定的标为"未知或待核实"，不能编造客房数、员工数等事实。

## 7. 数据库

表结构由 backend 的 `crm.sql` 统一维护，collector 不建表。

### 7.1 编码前要先改 crm.sql

`crm.sql` 还没在任何数据库执行过，所以**直接改它的 CREATE 语句**，不用写 ALTER：

1. **新增 `lead_contact` 表**：线索的多种联系方式。`sales_lead.phone` 字段保留，作为汇总显示用。

   ```sql
   CREATE TABLE IF NOT EXISTS lead_contact (
     id            BIGINT AUTO_INCREMENT PRIMARY KEY,
     lead_id       BIGINT       NOT NULL,
     contact_type  VARCHAR(20)  NOT NULL COMMENT 'phone 座机 / mobile 手机 / email / website / wechat / form 在线表单',
     contact_value VARCHAR(300) NOT NULL,
     purpose       VARCHAR(20)  NOT NULL DEFAULT '未知' COMMENT '总机 / 前台 / 商务合作 / 采购 / 客服 / 未知',
     is_personal   BOOLEAN      NOT NULL DEFAULT FALSE COMMENT '疑似个人信息，如个人手机号或个人邮箱',
     source_url    VARCHAR(500),
     verified      BOOLEAN      NOT NULL DEFAULT FALSE COMMENT '是否经人工核验',
     do_not_contact BOOLEAN     NOT NULL DEFAULT FALSE,
     collected_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
     UNIQUE KEY uk_lead_contact (lead_id, contact_type, contact_value(191)),
     CONSTRAINT fk_lead_contact_lead FOREIGN KEY (lead_id) REFERENCES sales_lead(id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='线索联系方式';
   ```

2. **新增 `lead_analysis` 表**（第二阶段用，可以先建）：字段为 `lead_id`、`model`、`scale_guess`、`scenes`、`products`、`priority`、`reasons`、`raw JSON`、`created_at`。
3. **`sales_lead` 增加 `parent_id BIGINT NULL`**，外键指向自身，表示所属集团或总部。
4. **`sales_lead.category` 的取值说明里补充 `mall`（商业综合体）和 `resort`（度假村）**。也可以把度假村放在 `sub_category` 里，二选一，选定后写进注释。

### 7.2 让 backend 启动时执行 crm.sql

在 `backend/app/src/main/resources/application.properties` 里加一行：

```properties
spring.sql.init.schema-locations=classpath:schema.sql,classpath:crm.sql
```

## 8. 代码结构

```text
collector/
├── pom.xml                      # 独立 Spring Boot 4.1.2 / Java 25，不引用 backend 模块
├── README.md                    # 背景与客户优先级
├── PLAN.md                      # 本文
└── src/
    ├── main/java/cn/haisheng/paper/collector/
    │   ├── Collector.java       # 启动类，按命令行参数分发子命令
    │   ├── config/              # CollectorProperties（@ConfigurationProperties）
    │   ├── amap/                # AmapClient、GridPlanner（四叉树拆分）、AmapCollectJob
    │   ├── opendata/            # OpenDataImporter（CSV/Excel）
    │   ├── website/             # RobotsCheck、SiteContactExtractor
    │   ├── tender/              # 第二阶段
    │   ├── pipeline/            # Normalizer、Deduplicator、LeadMerger、Scorer
    │   └── store/               # LeadStore、TaskStore（JdbcTemplate）
    ├── main/resources/
    │   ├── application.properties
    │   └── amap-categories.yml  # 高德分类编码到 category 的映射
    └── test/java/...            # 对 Normalizer、Deduplicator、GridPlanner、Scorer、
                                 # SiteContactExtractor 写单元测试，不依赖网络
```

## 9. 运行方式（命令行子命令）

```text
java -jar collector.jar plan-grid  --source amap --category hotel --district 朝阳区   # 生成网格任务
java -jar collector.jar collect    --source amap [--limit 每日调用上限]                 # 执行待采集任务，可断点续采
java -jar collector.jar import-opendata <文件路径>
java -jar collector.jar enrich-website [--limit N]                                     # 从官网补联系方式
java -jar collector.jar chain                                                          # 统计连锁门店数
java -jar collector.jar score                                                          # 重新打分
java -jar collector.jar stats                                                          # 输出各类别、各区的数量统计
```

每个命令都要能重复执行（幂等）。

## 10. 配置（全部用环境变量，不提交到仓库）

| 变量 | 说明 |
| --- | --- |
| `PAPER_DB_URL` / `PAPER_DB_USER` / `PAPER_DB_PASSWORD` | 与 backend 相同 |
| `AMAP_KEY` | 高德 Web 服务 Key |
| `AMAP_DAILY_LIMIT` | 每日调用上限，默认 3000 |
| `AMAP_INTERVAL_MS` | 请求间隔，默认 300 |
| `COLLECTOR_USER_AGENT` | 默认 `PaperCollector/0.1` |

## 11. 合规硬规则（写进代码，不只写在文档里）

1. **不抓取**大众点评、美团、携程、抖音等平台，**不绕过**验证码、登录、限流和 robots 规则，**不购买**来路不明的号码库或邮箱库。
2. 只采集企业的**公开业务联系方式**。疑似个人信息（个人手机号、姓名加邮箱）要标 `is_personal = true`。后台默认不显示这些信息，也不用于群发。
3. 第一期**不做邮件群发**。以后要做定向邮件时，必须满足：
   - 只发给企业商务或采购邮箱
   - 逐条人工审核
   - 每天限量
   - 邮件里写清楚公司身份并提供退订方式
   - 对方拒绝后标记 `do_not_contact`，之后永不再发
4. 每条数据都保留来源 URL 和采集时间，可以追溯、核验和删除。

## 12. 编码步骤（按顺序做，每步完成后提交一次）

1. [ ] 按 7.1 修改 `crm.sql`，按 7.2 修改 `application.properties`
2. [ ] 搭建 `collector/` 的 Maven 工程，写启动类、配置类和子命令分发
3. [ ] 写 `Normalizer`、`Deduplicator`、`Scorer` 及其单元测试
4. [ ] 写 `LeadStore` 和 `TaskStore`：写入线索、来源、联系方式，读写任务状态
5. [ ] 写 `AmapClient`、`GridPlanner`、`AmapCollectJob`，用一个区和一个类别实际跑通
6. [ ] 写 `OpenDataImporter`
7. [ ] 写 `SiteContactExtractor` 和 robots 检查
8. [ ] 写 `chain`、`score`、`stats` 命令
9. [ ] 更新 `collector/README.md` 的技术栈和运行说明
10. [ ] （backend 和 admin）管理后台加"线索池"页面：筛选、查看来源、分配、转为客户。可以单独开任务做。
11. [ ] 第二阶段：招投标采集、AI 分析

## 13. 待用户确认的问题

1. **高德 Web 服务 Key**：是否已申请？是个人认证还是企业认证？这决定每日配额。
2. **MySQL 在哪**：本机没装 MySQL，也没有 Docker。开发时用哪个库（本机装 MySQL 8 或用远程测试库）？单元测试默认不连数据库。
3. **试跑区域**：默认朝阳、海淀、顺义，是否需要调整？
4. **AI 模型**（第二阶段）：本地 Qwen 或 Gemma 的接口地址。
5. **度假村、商业综合体**：作为独立的 `category`，还是放在 `sub_category` 里？默认作为独立 `category`。

## 14. 以后的方向（不在本期）

- 管理后台：线索池、AI 分析结果展示、渠道来源统计（抖音、百度、地图、1688、企业库各带来多少客户，成交率多少）
- 产品数据统一：以 `product` 表为唯一来源，自动生成官网产品页、报价单、抖音文案、PDF 产品目录（产品参数必须以真实资料为准）
- 复购提醒、客户分级、转介绍
- 先服务自己家把生意跑通，以后再考虑做成给其他批发商用的多租户 SaaS
