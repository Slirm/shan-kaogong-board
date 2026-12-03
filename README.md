# 考公省考智能选岗看板（Shan Kaogong Board）

一套面向私域变现与个人高效选岗的**零成本轻量级考公智能选岗看板**。采用「**本地数据加工厂（FastAPI + SQLite）+ 云端零成本 Serverless（Cloudflare Pages + 同域 Functions + KV + Cron 飞书哨兵）**」双模式架构，免租云服务器、免绑信用卡即可 0 元部署上公网。

## 核心亮点

- **智能三态选岗匹配引擎（完全符合 / 存疑待核对 / 暂不符合）**
  - 内置教育部专业目录大类展开（如填「软件工程」自动匹配「计算机类」「工学」等大类）；
  - **支持分学历分段专业精准判定**（例如 `研究生：不限；本科：经济学类...` 会按考生学历分别提取对应分段，绝不误判）；
  - 自动高亮备注里的隐性门槛（最低服务年限、体能测评、限性别、法考/六级/CPA 证书、基层工作经历等）。
- **严格招考年份隔离与多维精准筛选**
  - 独立「招考年份」切换，当前考季与往年参考数据严格隔离，无数据省份自动隐藏；
  - 省份 → 对应市区二级联动、考试类别动态聚合、「仅看招 2 人及以上」「只看不限专业」高频勾选；
  - 首屏默认单省加载 + `localStorage` 本地记忆筛选状态，手机微信端流畅不卡顿。
- **一键收藏对比 & Excel 导出防乱码**
  - 个人档案与收藏夹全存在浏览器本地，无需注册账号；
  - 懒加载生成 `.xlsx` 文件，职位代码、地区代码强制保留文本格式，彻底避免长数字变成科学计数法。
- **私域卡密门禁与隐藏管理后台**
  - 卡密 + 单码设备绑定上限（默认 2 台），支持永久管理员卡密（`never_expires`），一次验证长期免登；
  - 管理后台隐藏在 `/?ops=kaogong-admin` 路由下（前端路由级代码分割，普通买家不加载后台代码），内置输错 5 次锁定 15 分钟防爆破保护。
- **免费官网公告定时哨兵（0 AI、0 元）**
  - 基于 Cloudflare Workers Cron，在每年 **10 月～次年 3 月** 每天北京时间 **05:00** 自动巡检各省官方招考网页，去重比对后通过**飞书群机器人**（同时兼容企业微信 / PushPlus）第一时间推送新公告卡片。

## 架构概览

```mermaid
flowchart LR
    A["本地数据加工厂\nFastAPI + SQLite + Excel/ZIP清洗"] -->|"export_serverless_data.py"| B["各省精简 JSON 分片"]
    B -->|"npm run upload:kv"| C["Cloudflare KV\n卡密 + 职位分片 + 巡检去重"]
    D["考生浏览器 / 微信"] -->|"HTTPS 同域免跨域"| E["Cloudflare Pages\nVue 3 前端 + Functions API"]
    E <--> C
    F["Cloudflare Workers Cron\n10月-3月 每日05:00"] -->|"巡检 .gov.cn"| G["飞书机器人推送新公告"]
    F <--> C
```

## 目录结构

```text
kaogong-board/
├── backend/                     # 本地数据加工厂与开发后端（FastAPI + SQLite）
│   ├── app/
│   │   ├── routers/             # 鉴权、岗位检索、隐藏后台路由
│   │   ├── majors.py            # 教育部专业大类展开与分学历专业提取
│   │   ├── matcher.py           # 三态匹配引擎
│   │   ├── table_cleaner.py     # 多省官方 Excel/ZIP 通用清洗与入库
│   │   └── scrapers.py          # 官方招考公告巡检引擎
│   ├── scripts/                 # 批量入库脚本
│   └── export_serverless_data.py # 导出各省 Serverless JSON 分片
├── frontend/                    # Vue 3 + Vite 响应式前端 + Cloudflare Pages Functions
│   ├── functions/api/[[path]].js # 同域 API 代理（直接复用 cloudflare/src/index.js）
│   ├── src/
│   │   ├── components/          # AccessGate / ProfileBar / PositionBoard / PositionDialog / AnnouncementTab / AdminPanel
│   │   ├── services/            # 双模式统一数据层（FastAPI / Serverless）
│   │   └── utils/               # 浏览器端毫秒级匹配引擎 & Excel 导出
│   └── wrangler.toml            # Cloudflare Pages 配置
├── cloudflare/                  # Cloudflare Workers（KV 鉴权 + 定时巡检哨兵）
│   ├── src/
│   │   ├── index.js             # 卡密鉴权、KV/R2 分片下发、管理后台 API
│   │   └── monitor.js           # 零成本官网公告定时巡检 + 飞书/企微/PushPlus 推送
│   ├── scripts/                 # upload-kv.mjs / upload-r2.mjs 数据同步脚本
│   ├── wrangler.toml            # Worker 与 Cron 触发器配置
│   └── DEPLOY.md                # 完整零成本部署手册
└── start-dev.ps1                # Windows 本地一键启动脚本
```

## 本地快速启动（开发模式）

### 1. 启动后端（FastAPI）
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. 启动前端（Vite）
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

打开 `http://localhost:5173/`（本地开发演示码：`KG-DEMO-2026`；隐藏管理后台：`http://localhost:5173/?ops=kaogong-admin`，默认开发口令：`kaogong-admin-2026`）。

## 零成本部署到公网（Cloudflare Pages + KV + Cron）

详细步骤见 [cloudflare/DEPLOY.md](cloudflare/DEPLOY.md)，核心只需 4 步（全程免绑信用卡）：

1. 在 `cloudflare/` 安装 `wrangler` 并登录，创建 `ACCESS_KV` 命名空间，填入 `cloudflare/wrangler.toml` 与 `frontend/wrangler.toml`；
2. 通过 `wrangler secret put` 与 `wrangler pages secret put` 加密写入 `ADMIN_TOKEN`、`SECRET_KEY` 及可选的 `FEISHU_WEBHOOK`；
3. 本地导入官方 Excel 职位表后，执行 `python export_serverless_data.py` 与 `npm.cmd run upload:kv` 同步分片数据；
4. 部署 Worker（承载定时飞书巡检）与 Pages（承载前端与同域 `/api/*` 函数）：
   ```powershell
   cd cloudflare && npm.cmd run deploy
   cd ../frontend && npm.cmd run build && node ..\cloudflare\node_modules\wrangler\bin\wrangler.js pages deploy dist --project-name kaogong-board --branch main
   ```

## 数据与合规说明

- 本仓库仅包含系统源码与清洗/匹配工具链，**不包含**任何内置职位表数据、数据库文件或私密凭证（均已通过 `.gitignore` 排除）；
- 职位表与招考公告数据均需从各省公务员局 / 人社厅 / 考试院等官方 `.gov.cn` 渠道公开获取并导入，报考前请务必以官方公告原文为准。
