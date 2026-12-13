# 双海进销存 Android App

Flutter Android 客户端。App 连接现有 Spring Boot ERP，使用员工或管理员账号登录。

## 第一版功能

| 页面 | 能做什么 |
| --- | --- |
| 登录与改密 | 填写 ERP 服务地址、账号和密码。初始密码登录后进入改密；登录过期时返回登录页。 |
| 库存 | 搜索商品，查看共用库存剩余量、整箱换算和按公司抬头累计的出货量。点击商品查看出入库和作废冲回。 |
| 单据 | 切换采购入库、销售出库，按页查看历史，查看明细、成交单价、开单主体、往来单位和作废状态。 |
| 我的 | 查看当前账号与服务地址、修改密码、退出登录。 |

这一版手机端支持查库存和单据。采购开单、销售开单、作废、档案维护和员工管理在现有 Web 后台办理。

## Android 本地运行

使用稳定版 Flutter、Android SDK 和 Python 3.9 或以上。在 `mobile/` 下执行：

```powershell
flutter doctor -v
python tool/prepare_android.py
flutter pub get
flutter devices
flutter run --dart-define=ERP_API_BASE_URL=https://erp.example.com
```

初始化脚本通过本机 Flutter SDK 生成 Android runner 和 Gradle Wrapper，设置应用名和网络权限。它保留现有 Android runner。登录页可以修改预填地址，例如 `https://erp.example.com` 或 `https://erp.example.com/api`。

### 模拟器连接本机 ERP

仅用于本机调试。启动后端时临时设置 `ERP_SECURE_COOKIE=false`，Android 官方模拟器可用宿主机地址 `10.0.2.2`。用以下命令启动 Flutter 调试版：

```powershell
flutter run --dart-define=ERP_ALLOW_LOCAL_HTTP=true --dart-define=ERP_API_BASE_URL=http://10.0.2.2:8081
```

正式环境使用 HTTPS 和 `ERP_SECURE_COOKIE=true`。App 会话仅保存在进程内存，关闭 App 或会话过期后需重新登录。密码不存入应用配置。

## 分析、测试和构建

```powershell
flutter analyze
flutter test
flutter build apk --debug --dart-define=ERP_API_BASE_URL=https://erp.example.com
```

接口测试用本机 HTTP 替身检查服务地址、登录表单、CSRF、会话 Cookie 轮换、库存归属和登录过期处理。正式发布需配置 Android 签名，并在目标设备上联调真实 ERP。
