# Apify 云端部署说明（已针对 2GB 内存与 UON 防误删优化）

本压缩包内含全套最新双校（PSB 官网 + UON 新加坡）爬虫、自动分类、可选 OpenAI 中文翻译与单表 Supabase 同步脚本，已内置：
- **2GB 内存防爆**：分学校独立开关 Chromium 浏览器、`memory_saving_mode=True`、`max_pages_before_recycle=12` 及 `--disable-dev-shm-usage`；
- **云端安全防删**：即使 `newcastle.edu.au` 拒绝 Apify 云端机房 IP，[sync_to_supabase.py](./sync_to_supabase.py) 也会自动保留云端原有的 UON 数据不被删除，仅更新 PSB。

---

## 替换/部署到你的 Apify Actor（以 `<your-actor-id>` 为例）

1. **上传源码覆盖原有 Actor（或新建 Actor）**：
   - 将本包内所有文件（含 `.actor/`、`Dockerfile`、`requirements.txt`、`apify_entry.py`、`*.py`、`sources_config.json`）上传至 Actor 源码目录（Git 仓库或 Apify `Source -> Multiple files / Upload ZIP`）。
   - 注意：**不要**上传你电脑上的 `.env` 和 `.venv`。
2. **在 Apify 配置环境变量**（Actor 页面 → `Source` 或 `Settings` → `Environment variables`）：
   - `SUPABASE_URL` = `https://your-project.supabase.co`
   - `SUPABASE_SECRET_KEY` = 你的 `sb_secret_...` 密钥（**务必勾选 Secret 加密**）
   - `ZHIPU_API_KEY` / `GEMINI_API_KEY` = *(可选)* 智谱 `glm-4-flash` 或 Google `gemini-3.8-flash` 免费 Key（**勾选 Secret**，支持同时填写互相兜底；也兼容通用的 `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `OPENAI_MODEL`）
3. **Build & Run**：
   - 点 **Build** 构建镜像；
   - 默认运行配置为 `2048 MB`（2 GB）、超时 `300` 秒；先点 **Start** 测试跑通一次，日志出现 `[OK] Synced Supabase:` 即接入完成。
4. **保持每天 3 次定时任务（Schedules）**：
   - Cron：`0 7,13,19 * * *`
   - 时区（Timezone）：`Asia/Singapore`（东八区 07:00、13:00、19:00）
   - 内存：`2048 MB`
