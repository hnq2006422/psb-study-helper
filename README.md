# PSB 助手 / PSB Helper

> 面向新加坡 **PSB Academy** 与 **University of Newcastle (UON Singapore)** 学生的免费、无广告、中英双语开源校园助手工具。  
> *An independent, free, ad-free, bilingual (Chinese / English) companion app for PSB Academy and UON Singapore students. Not an official university application.*

[![Version](https://img.shields.io/badge/version-0.4.10-blue.svg)](https://github.com/hnq2006422/psb-study-helper/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Platform](https://img.shields.io/badge/platform-Android-brightgreen.svg)](https://github.com/hnq2006422/psb-study-helper/releases/latest)

---

## 下载安装 / Download (Android)

- **专属下载页（推荐 · 手机友好）**: https://hnq2006422.github.io/psb-study-helper/
- **GitHub Releases**: [下载最新版 `PSB-Assistant-0.4.10.apk`](https://github.com/hnq2006422/psb-study-helper/releases/latest)
- **Supabase 直连永久链接（始终指向最新安卓版）**: https://rgkjdnyvkpcrylaqfjgl.supabase.co/storage/v1/object/public/releases/PSB-Assistant-latest.apk

> 提示：微信内如无法直接下载 `.apk`，请点击右上角「在浏览器打开」后安装。

---

## 核心功能 / Features

- **全应用 + 全部公告中英双语切换**：在「我的 / Me」设置页与深色模式并排一键切换 `简体中文` / `English`，并支持双语关键词搜索（例如英文界面下搜 `课表` 或 `timetable` 都能命中）。
- **常用校园入口与课表**：快捷直达课表查询、Canvas、NUmail 学生邮箱、Qwickly Attendance 考勤签到、新加坡校历 PDF、myHub、myUni、Student Portal、表格申请、学费缴纳与心理支持。
- **双校官网结构同步资讯**：
  - **PSB 官网**：官方公告板、学生资源、校园生活（3 大官方板块，置顶与「今日新增」提示）；
  - **UON 官网（新加坡校区）**：日程与校历、学业与办事、校园生活（保留历史 8 条；当前云端暂停 UON 采集）。
  - 分类**完全照抄官网原始菜单与 URL**，AI 仅用于翻译和摘要，绝不介入分类判断。
- **本地任务日历 & 校园生活指南**：内置月历任务规划、Marina Square 周边餐饮收藏与添加、租房平台与 CEA 中介核实、学生准证/银行/通信/医疗办事目录。
- **应用内检查更新 & 一键分享**：通过 Supabase 检测最新版本并唤起浏览器下载覆盖升级（保留本地日历任务与收藏）；内置长期有效的分享文案与链接弹窗。
- **隐私友好**：日历、收藏、点赞、添加的餐厅图片及偏好均保存在手机本地，不收集学校账号、密码、证件或支付信息。

---

## 架构概览 / Architecture

```text
PSB / UON 官网
      │  (每天 07:00 / 13:00 / 19:00 SGT · Apify 2GB 云端容器)
      ▼
crawl_psb_notices.py ──▶ sync_prepare.py ──▶ sync_to_supabase.py
  (增量对比抓取)         (双语翻译与摘要)      (安全写入与防误删)
                                                    │
                                                    ▼
                                         Supabase (单表 + Storage)
                                         ├── psb_member_news (只读公开列 article)
                                         └── releases/ (公开安装包存储桶)
                                                    │
                                                    ▼
                                         Android WebView App (assets/)
                                         (内置 publishable 只读 Key，无后台权限)
```

### 安全设计说明 / Security Model
- APK 内仅包含只读的 `sb_publishable_...` 公开密钥，只能读取 `psb_member_news` 表的 `article` 列：
  - `INSERT` / `UPDATE` / `DELETE` 及读取其他列均返回 `401` 拒绝；
  - Supabase Storage `releases` 桶写入/覆盖均被 RLS 返回 `403` 拒绝；
- 所有写入与管理凭证（`SUPABASE_SECRET_KEY`、`ZHIPU_API_KEY` 等）仅保存于本地 `.env` 与 Apify 加密环境变量，**绝不进入客户端代码或 Git 仓库**。

---

## 目录结构 / Repository Layout

| 路径 | 说明 |
|---|---|
| `assets/` | App 前端核心网页应用（HTML / CSS / JS，含 `lang.js` 双语字典与 `feed.js` 同步/更新模块） |
| `preview_app.py` | 本地手机壳桌面预览服务器（默认 `http://127.0.0.1:8765/`） |
| `crawl_psb_notices.py` | PSB 官网增量对比爬虫（基于 Crawl4AI / Playwright） |
| `sync_prepare.py` | 双语摘要与英文卡片整理（可选 Zhipu / Gemini / OpenAI 兼容翻译） |
| `sync_to_supabase.py` | Supabase 单表安全同步脚本（含断网防删保护、`sync-meta` 与 `app-release` 保护） |
| `run_sync.py` | 一键串行编排采集 → 整理 → 同步 |
| `apify_entry.py` / `Dockerfile` / `.actor/` | Apify Actor 云端定时运行入口与镜像配置 |
| `publish_release.py` | 自动上传版本 APK、`PSB-Assistant-latest.apk`、`latest.json` 及更新 `app-release` 元记录 |
| `sources_config.json` / `CRAWLER_RULES.md` | 采集源与官网对齐分类规则 |

---

## 本地运行与自部署 / Quick Start

```bash
# 1. 创建虚拟环境并安装依赖
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt

# 2. 复制环境变量模板（切勿提交 .env）
cp .env.example .env

# 3. 本地预览前端界面
python preview_app.py --port 8765

# 4. 手动试跑采集与同步（dry-run 不写入数据库）
python run_sync.py --dry-run
```

Apify 2 GB 云端部署与定时任务说明详见 [APIFY_DEPLOY.md](./APIFY_DEPLOY.md)；采集规则详见 [CRAWLER_RULES.md](./CRAWLER_RULES.md)。

---

## 免责声明 / Disclaimer

本项目为学生独立开发并开源的免费工具，**与 PSB Academy 及 The University of Newcastle, Australia (UON) 无官方隶属关系**。课程安排、考试日期、搬迁信息与校内政策请始终以学校官方通知及个人课表为准。
