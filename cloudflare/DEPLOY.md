# 零成本 Serverless 部署指南（Cloudflare Pages + Workers + KV，全程免绑信用卡）

这套架构**完全不需要租云服务器，也无需绑定信用卡**：前端走 CDN 静态托管，卡密与各省职位表分片 JSON 全部存在免费 KV 里（必须通过卡密鉴权才下发，彻底防止 F12 免费扒数据；单值上限 25MB、免费容量 1GB，目前 7 省合集仅约 19MB，空间绰绰有余）。如未来扩展到全国超大容量，再按需在 `wrangler.toml` 启用 R2 即可自动切换。

## 日常更新数据（2 分钟全网生效）

1. 在本地启动一次开发后台，拖入新发布的官方省考 Excel 职位表入库；
2. 导出最新各省分片 JSON：
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe export_serverless_data.py
   ```
3. 一键同步到 Cloudflare KV：
   ```powershell
   cd ..\cloudflare
   npm.cmd run upload:kv
   ```
全网付费买家刷新网页立刻就能查到最新省份的岗位！

## 首次上公网部署步骤

### 1. 部署后端 Workers + KV（免绑卡）
```powershell
cd cloudflare
npm.cmd install
npx.cmd wrangler login

# 创建 KV 命名空间，把输出的 id 填入 wrangler.toml 的 ACCESS_KV.id
npx.cmd wrangler kv namespace create ACCESS_KV

# 设置管理员口令和签名密钥
npx.cmd wrangler secret put ADMIN_TOKEN
npx.cmd wrangler secret put SECRET_KEY

# 【可选】配置飞书机器人自动提醒新省考公告（0 元免费，无需 AI）
npx.cmd wrangler secret put FEISHU_WEBHOOK
# 如果飞书机器人开启了「签名校验」，再额外执行：
# npx.cmd wrangler secret put FEISHU_SECRET

# 部署 Worker（记住输出的 https://kaogong-board-api.xxx.workers.dev 地址）
npm.cmd run deploy

# 上传各省数据分片到 KV
npm.cmd run upload:kv
```

### 1.5 配置飞书群机器人（1 分钟搞定）
1. 在飞书手机/电脑端建一个只有你自己的群（例如「考公公告监控」）；
2. 群右上角 **设置 → 群机器人 → 添加机器人 → 自定义机器人**；
3. 取个名字（如「考公公告哨兵」），复制生成的 **Webhook 地址**（形如 `https://open.feishu.cn/open-apis/bot/v2/hook/xxxx`）；
4. 在 `cloudflare/` 目录运行 `npx.cmd wrangler secret put FEISHU_WEBHOOK`，粘贴地址回车即可；
5. 每天北京时间 **09:30 / 17:30** 会自动巡检各省官网，发现新省考公告立刻发卡片提醒到你的飞书群（首次运行自动记录历史基线，不会刷屏）。

> 如需改用 R2 对象存储（10GB 免费，需在 Cloudflare 后台绑卡开通 R2）：取消 `wrangler.toml` 中 `[[r2_buckets]]` 注释，运行 `npx.cmd wrangler r2 bucket create kaogong-data` 后执行 `npm.cmd run upload:r2` 即可，Worker 会自动优先读 R2。

### 2. 部署前端静态页（Cloudflare Pages 或腾讯云 EdgeOne Pages）
1. 在 `frontend/` 目录新增 `.env.production`：
   ```env
   VITE_DATA_MODE=serverless
   VITE_API_BASE=https://kaogong-board-api.你的子域.workers.dev
   ```
2. 执行 `npm.cmd run build`，将 `frontend/dist/` 拖入 Cloudflare Pages / EdgeOne Pages 即可 0 元上线。
   - **国内微信/小红书用户推荐**：若有已备案域名，把 `frontend/dist/` 托管在 **腾讯云 EdgeOne Pages**，并给 Worker 绑定自定义国内友好域名，微信内打开速度最快。
