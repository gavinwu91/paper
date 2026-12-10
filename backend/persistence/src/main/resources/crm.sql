-- =====================================================================
-- CRM 扩展表（MySQL 8.0+，utf8mb4）
--
-- 在 schema.sql 已有表（customer / inquiry / item / followup /
-- customer_note / site_contact / guide_entry）的基础上新增，不修改原表：
-- 客户的扩展字段放在 customer_profile（与 customer 一对一）。
-- 全部使用 CREATE TABLE IF NOT EXISTS，可重复执行。
--
-- 注意：Spring 按分号切分语句，注释和 COMMENT 中不要出现分号。
-- MySQL 8 中 LEAD、ORDER 是保留字，所以表名用 sales_lead、sales_order。
-- =====================================================================


-- ---------------------------------------------------------------------
-- 一、账号
-- ---------------------------------------------------------------------

-- 后台账号（替代 application.properties 里的单一 admin 账号）
CREATE TABLE IF NOT EXISTS sys_user (
  id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(60)  NOT NULL,
  password_hash VARCHAR(100) NOT NULL COMMENT 'BCrypt 哈希，不存明文',
  display_name  VARCHAR(60)  NOT NULL,
  phone         VARCHAR(40),
  role          VARCHAR(20)  NOT NULL DEFAULT 'SALES' COMMENT 'ADMIN 管理员 / SALES 销售',
  enabled       BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_sys_user_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='后台账号';


-- ---------------------------------------------------------------------
-- 二、线索池（collector 采集结果）
-- ---------------------------------------------------------------------

-- 潜在客户线索，多个来源合并后的一条记录
CREATE TABLE IF NOT EXISTS sales_lead (
  id              BIGINT AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(160) NOT NULL COMMENT '原始名称',
  normalized_name VARCHAR(160) NOT NULL COMMENT '归一名称（去掉分店括号等），用于去重',
  brand           VARCHAR(100) COMMENT '品牌，用于识别连锁',
  category        VARCHAR(30)  NOT NULL COMMENT 'hotel 酒店民宿 / restaurant 餐饮 / office 写字楼 / property 物业 / cleaning 保洁 / medical 医疗 / school 学校 / eldercare 养老 / leisure 健身洗浴KTV美容 / other',
  sub_category    VARCHAR(60)  COMMENT '细分类型，如 经济型酒店、火锅',
  district        VARCHAR(30)  COMMENT '北京区县，如 朝阳区',
  address         VARCHAR(300),
  lng             DECIMAL(10,6) COMMENT 'GCJ-02 经度',
  lat             DECIMAL(10,6) COMMENT 'GCJ-02 纬度',
  phone           VARCHAR(200) COMMENT '公开业务电话，多个用逗号分隔',
  website         VARCHAR(300),
  credit_code     CHAR(18)     COMMENT '统一社会信用代码',
  chain_size      INT          COMMENT '同品牌在北京的门店数',
  scale_note      VARCHAR(200) COMMENT '规模说明，如 四星 / 200 间房',
  score           INT          NOT NULL DEFAULT 0 COMMENT '线索评分，越高越优先',
  status          VARCHAR(20)  NOT NULL DEFAULT '新线索' COMMENT '新线索 / 已分配 / 跟进中 / 已转客户 / 无效 / 勿扰',
  owner_id        BIGINT       COMMENT '负责销售',
  customer_id     BIGINT       COMMENT '转为客户后对应的 customer.id',
  verified_at     DATE         COMMENT '最近一次核实日期',
  created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_lead_status_score (status, score),
  KEY idx_lead_category_district (category, district),
  KEY idx_lead_name (normalized_name),
  KEY idx_lead_phone (phone(40)),
  KEY idx_lead_brand (brand),
  KEY idx_lead_owner (owner_id),
  CONSTRAINT fk_lead_owner    FOREIGN KEY (owner_id)    REFERENCES sys_user(id),
  CONSTRAINT fk_lead_customer FOREIGN KEY (customer_id) REFERENCES customer(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='线索池';

-- 线索的每一条原始来源，保留来源 URL 和抓取时间
CREATE TABLE IF NOT EXISTS lead_source (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  lead_id     BIGINT       NOT NULL,
  source      VARCHAR(30)  NOT NULL COMMENT 'amap / baidu / tencent / ccgp 政府采购 / open_data 政府开放数据 / association 行业协会 / manual 手工录入',
  source_ref  VARCHAR(100) NOT NULL COMMENT '来源方的唯一编号，如高德 POI id、公告编号',
  url         VARCHAR(500),
  raw         JSON         COMMENT '原始返回数据',
  fetched_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_lead_source_ref (source, source_ref),
  KEY idx_lead_source_lead (lead_id),
  CONSTRAINT fk_lead_source_lead FOREIGN KEY (lead_id) REFERENCES sales_lead(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='线索来源';

-- 销售对线索的跟进记录（转客户之前）
CREATE TABLE IF NOT EXISTS lead_activity (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  lead_id     BIGINT        NOT NULL,
  user_id     BIGINT        NOT NULL,
  channel     VARCHAR(20)   NOT NULL COMMENT '电话 / 微信 / 拜访 / 短信 / 其他',
  result      VARCHAR(20)   NOT NULL COMMENT '未接通 / 有意向 / 无需求 / 要求勿扰 / 其他',
  note        VARCHAR(1000),
  next_date   DATE          COMMENT '下次联系日期',
  created_at  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_lead_activity_lead (lead_id),
  CONSTRAINT fk_lead_activity_lead FOREIGN KEY (lead_id) REFERENCES sales_lead(id) ON DELETE CASCADE,
  CONSTRAINT fk_lead_activity_user FOREIGN KEY (user_id) REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='线索跟进记录';


-- ---------------------------------------------------------------------
-- 三、采集任务与招投标
-- ---------------------------------------------------------------------

-- 地图 POI 网格采集任务（四叉树拆分，支持断点续采）
CREATE TABLE IF NOT EXISTS collect_task (
  id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  source        VARCHAR(30)   NOT NULL COMMENT 'amap / baidu / tencent',
  type_code     VARCHAR(20)   NOT NULL COMMENT 'POI 分类编码，如 100000',
  parent_id     BIGINT        COMMENT '拆分前的上级格子',
  depth         INT           NOT NULL DEFAULT 0,
  min_lng       DECIMAL(10,6) NOT NULL,
  min_lat       DECIMAL(10,6) NOT NULL,
  max_lng       DECIMAL(10,6) NOT NULL,
  max_lat       DECIMAL(10,6) NOT NULL,
  status        VARCHAR(20)   NOT NULL DEFAULT 'pending' COMMENT 'pending 待采 / running / done 完成 / split 已拆分 / failed',
  result_count  INT           COMMENT '接口返回的结果总数',
  page_done     INT           NOT NULL DEFAULT 0 COMMENT '已采到第几页',
  error         VARCHAR(500),
  updated_at    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_collect_task_status (source, type_code, status),
  CONSTRAINT fk_collect_task_parent FOREIGN KEY (parent_id) REFERENCES collect_task(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='POI 网格采集任务';

-- 政府采购和招投标公告（纸品、保洁用品相关）
CREATE TABLE IF NOT EXISTS tender_notice (
  id                BIGINT AUTO_INCREMENT PRIMARY KEY,
  source            VARCHAR(30)    NOT NULL COMMENT 'ccgp 中国政府采购网 / bjgp 北京市政府采购网 / bjggzy 北京市公共资源交易平台',
  url               VARCHAR(500)   NOT NULL,
  title             VARCHAR(300)   NOT NULL,
  notice_type       VARCHAR(20)    NOT NULL COMMENT '采购公告 / 中标公告 / 成交公告 / 合同公告 / 更正公告',
  buyer             VARCHAR(160)   COMMENT '采购单位',
  buyer_district    VARCHAR(30),
  agency            VARCHAR(160)   COMMENT '代理机构',
  winner            VARCHAR(160)   COMMENT '中标或成交供应商',
  budget            DECIMAL(14,2)  COMMENT '预算金额（元）',
  amount            DECIMAL(14,2)  COMMENT '中标金额（元）',
  keywords          VARCHAR(200)   COMMENT '命中的关键词，如 卫生纸,擦手纸',
  publish_date      DATE           NOT NULL,
  deadline          DATETIME       COMMENT '投标截止时间',
  contract_end_date DATE           COMMENT '合同到期日，用于提前跟进',
  lead_id           BIGINT         COMMENT '关联的采购单位线索',
  fetched_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_tender_url (url(255)),
  KEY idx_tender_publish (publish_date),
  KEY idx_tender_contract_end (contract_end_date),
  KEY idx_tender_buyer (buyer),
  CONSTRAINT fk_tender_lead FOREIGN KEY (lead_id) REFERENCES sales_lead(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='招投标公告';


-- ---------------------------------------------------------------------
-- 四、客户档案
-- ---------------------------------------------------------------------

-- 客户扩展资料（与 customer 一对一，不改动原表）
CREATE TABLE IF NOT EXISTS customer_profile (
  customer_id         BIGINT PRIMARY KEY,
  category            VARCHAR(30)  COMMENT '同 sales_lead.category',
  district            VARCHAR(30),
  address             VARCHAR(300),
  credit_code         CHAR(18)     COMMENT '统一社会信用代码',
  level               CHAR(1)      NOT NULL DEFAULT 'C' COMMENT 'A 重点 / B 普通 / C 待培养',
  scale_note          VARCHAR(200) COMMENT '规模说明，如 3 家门店 / 管理 5 栋楼',
  owner_id            BIGINT       COMMENT '负责销售',
  lead_id             BIGINT       COMMENT '由哪条线索转来',
  purchase_cycle_days INT          COMMENT '平均采购周期（天），由订单计算',
  next_reorder_date   DATE         COMMENT '预计下次补货日期，用于复购提醒',
  do_not_contact      BOOLEAN      NOT NULL DEFAULT FALSE COMMENT '勿扰',
  created_at          TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_profile_owner (owner_id),
  KEY idx_profile_reorder (next_reorder_date),
  CONSTRAINT fk_profile_customer FOREIGN KEY (customer_id) REFERENCES customer(id),
  CONSTRAINT fk_profile_owner    FOREIGN KEY (owner_id)    REFERENCES sys_user(id),
  CONSTRAINT fk_profile_lead     FOREIGN KEY (lead_id)     REFERENCES sales_lead(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户扩展资料';

-- 客户的多个联系人（采购、店长、财务等）
CREATE TABLE IF NOT EXISTS customer_contact (
  id             BIGINT AUTO_INCREMENT PRIMARY KEY,
  customer_id    BIGINT       NOT NULL,
  name           VARCHAR(60)  NOT NULL,
  title          VARCHAR(60)  COMMENT '职务，如 采购经理',
  phone          VARCHAR(40),
  wechat         VARCHAR(60),
  email          VARCHAR(160),
  is_primary     BOOLEAN      NOT NULL DEFAULT FALSE COMMENT '主要联系人',
  do_not_contact BOOLEAN      NOT NULL DEFAULT FALSE,
  note           VARCHAR(500),
  created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_contact_customer (customer_id),
  CONSTRAINT fk_contact_customer FOREIGN KEY (customer_id) REFERENCES customer(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户联系人';


-- ---------------------------------------------------------------------
-- 五、产品、报价、订单
-- ---------------------------------------------------------------------

-- 产品（SKU）。category 与官网品类代码一致
CREATE TABLE IF NOT EXISTS product (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  sku         VARCHAR(40)   NOT NULL,
  category    VARCHAR(40)   NOT NULL COMMENT 'toilet-roll / jumbo-roll / napkins / cocktail-napkins / facial-tissues / hand-towels / kitchen-towels',
  name        VARCHAR(120)  NOT NULL,
  spec        VARCHAR(200)  COMMENT '规格，如 3 层 200 节 x 10 卷',
  unit        VARCHAR(10)   NOT NULL DEFAULT '箱',
  list_price  DECIMAL(10,2) COMMENT '标准价（元）',
  active      BOOLEAN       NOT NULL DEFAULT TRUE,
  UNIQUE KEY uk_product_sku (sku),
  KEY idx_product_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='产品';

-- 报价单
CREATE TABLE IF NOT EXISTS sales_quote (
  id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  quote_no      VARCHAR(30)   NOT NULL,
  customer_id   BIGINT        NOT NULL,
  inquiry_id    CHAR(36)      COMMENT '对应的官网询价，可为空',
  owner_id      BIGINT        NOT NULL,
  status        VARCHAR(20)   NOT NULL DEFAULT '草稿' COMMENT '草稿 / 已发送 / 已接受 / 已拒绝 / 已失效',
  valid_until   DATE,
  total_amount  DECIMAL(12,2) NOT NULL DEFAULT 0,
  note          VARCHAR(1000),
  created_at    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_quote_no (quote_no),
  KEY idx_quote_customer (customer_id),
  CONSTRAINT fk_quote_customer FOREIGN KEY (customer_id) REFERENCES customer(id),
  CONSTRAINT fk_quote_inquiry  FOREIGN KEY (inquiry_id)  REFERENCES inquiry(id),
  CONSTRAINT fk_quote_owner    FOREIGN KEY (owner_id)    REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报价单';

CREATE TABLE IF NOT EXISTS sales_quote_item (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  quote_id    BIGINT        NOT NULL,
  product_id  BIGINT        COMMENT '为空时按 product_name 自由填写',
  product_name VARCHAR(120) NOT NULL,
  spec        VARCHAR(200),
  unit        VARCHAR(10)   NOT NULL,
  quantity    DECIMAL(12,2) NOT NULL,
  unit_price  DECIMAL(10,2) NOT NULL,
  amount      DECIMAL(12,2) NOT NULL,
  KEY idx_quote_item_quote (quote_id),
  CONSTRAINT fk_quote_item_quote   FOREIGN KEY (quote_id)   REFERENCES sales_quote(id) ON DELETE CASCADE,
  CONSTRAINT fk_quote_item_product FOREIGN KEY (product_id) REFERENCES product(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报价明细';

-- 订单
CREATE TABLE IF NOT EXISTS sales_order (
  id               BIGINT AUTO_INCREMENT PRIMARY KEY,
  order_no         VARCHAR(30)   NOT NULL,
  customer_id      BIGINT        NOT NULL,
  quote_id         BIGINT        COMMENT '由哪张报价单转来',
  owner_id         BIGINT        NOT NULL,
  order_date       DATE          NOT NULL,
  status           VARCHAR(20)   NOT NULL DEFAULT '待发货' COMMENT '待发货 / 已发货 / 已完成 / 已取消',
  total_amount     DECIMAL(12,2) NOT NULL DEFAULT 0,
  paid_amount      DECIMAL(12,2) NOT NULL DEFAULT 0,
  delivery_address VARCHAR(300),
  delivered_at     DATE,
  note             VARCHAR(1000),
  created_at       TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_order_no (order_no),
  KEY idx_order_customer_date (customer_id, order_date),
  KEY idx_order_owner (owner_id),
  CONSTRAINT fk_order_customer FOREIGN KEY (customer_id) REFERENCES customer(id),
  CONSTRAINT fk_order_quote    FOREIGN KEY (quote_id)    REFERENCES sales_quote(id),
  CONSTRAINT fk_order_owner    FOREIGN KEY (owner_id)    REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单';

CREATE TABLE IF NOT EXISTS sales_order_item (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  order_id     BIGINT        NOT NULL,
  product_id   BIGINT,
  product_name VARCHAR(120)  NOT NULL,
  spec         VARCHAR(200),
  unit         VARCHAR(10)   NOT NULL,
  quantity     DECIMAL(12,2) NOT NULL,
  unit_price   DECIMAL(10,2) NOT NULL,
  amount       DECIMAL(12,2) NOT NULL,
  KEY idx_order_item_order (order_id),
  KEY idx_order_item_product (product_id),
  CONSTRAINT fk_order_item_order   FOREIGN KEY (order_id)   REFERENCES sales_order(id) ON DELETE CASCADE,
  CONSTRAINT fk_order_item_product FOREIGN KEY (product_id) REFERENCES product(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单明细';


-- ---------------------------------------------------------------------
-- 六、待办提醒
-- ---------------------------------------------------------------------

-- 销售待办：回访、补货提醒、报价、拜访、招标跟进
CREATE TABLE IF NOT EXISTS crm_task (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  owner_id     BIGINT       NOT NULL,
  type         VARCHAR(20)  NOT NULL COMMENT '回访 / 补货 / 报价 / 拜访 / 招标 / 其他',
  title        VARCHAR(200) NOT NULL,
  customer_id  BIGINT,
  lead_id      BIGINT,
  tender_id    BIGINT,
  due_date     DATE         NOT NULL,
  done         BOOLEAN      NOT NULL DEFAULT FALSE,
  done_at      TIMESTAMP    NULL,
  note         VARCHAR(1000),
  created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_task_owner_due (owner_id, done, due_date),
  CONSTRAINT fk_task_owner    FOREIGN KEY (owner_id)    REFERENCES sys_user(id),
  CONSTRAINT fk_task_customer FOREIGN KEY (customer_id) REFERENCES customer(id),
  CONSTRAINT fk_task_lead     FOREIGN KEY (lead_id)     REFERENCES sales_lead(id),
  CONSTRAINT fk_task_tender   FOREIGN KEY (tender_id)   REFERENCES tender_notice(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='销售待办';
