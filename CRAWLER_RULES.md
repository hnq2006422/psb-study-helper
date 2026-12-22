# PSB 留学助手 · 第一性原理采集与分类规则

核心原则：**App 资讯页先选学校官网（PSB 官网 / UON 官网），再直接展示官网原有栏目**。  
爬虫**100% 照抄官网页面的来源板块与 URL 目录归类**，不再猜测跨校混合分类；AI 如果启用，**只负责中文翻译与摘要**，绝不介入分类判断；云端数据库只保留现有的单表 `psb_member_news`，不再额外建表。

---

## 1. 前端与爬虫对齐的官方栏目（先选学校 → 再选栏目）

### A. PSB 官网（`psb`，严格照抄官网 3 大顶级菜单）
| 栏目编号 | 网页展示栏目 | 对应 PSB 官网真实板块 / URL 规则 | 置顶与卡片徽章 |
| :---: | :--- | :--- | :--- |
| `1` | **官方公告板** | 官网 `Virtual Notice Board`（`/virtual-notice-board/{newsroom,events,highlights}`）+ 首页闭校横幅 + `/new-campuses-faq` | 保留首页横幅/焦点置顶，卡片直接保留官网 `Press Releases` / `Events` / `Spotlight` / `Career Services` 等标签 |
| `2` | **学生资源** | 官网 `Student Resources`（`/student-resources*`）+ 办事政策常驻页（`faq`、`campus-locations`、`contact-hours`、`scholarship-application`、`course-funding-support`、`online-bill-payment`、`copyright-guidelines`） | 常驻服务页（`sort_order 200+`）；课表只收 `psb-academy` 与 `uon` |
| `3` | **校园生活** | 官网 `Campus Life`（`/campus-life*` + `break-the-ice`、`campus-club-fair`、`leadership-development`、`global-awareness-and-networking`、`campus-mobility-programme`） | 涵盖社团、就业服务、导师计划、领导力等 |

### B. UON 官网（`uon`，仅限新加坡校区，严格照抄官网 3 大板块）
| 栏目编号 | 网页展示栏目 | 对应 UON 官网真实板块 / URL 规则 | 说明 |
| :---: | :--- | :--- | :--- |
| `1` | **日程与校历** | `/dates` + `/our-uni/academic-calendar` | 合并关键日程（闭校、选课/Census、考试放榜）与 2026–2029 官方校历目录 |
| `2` | **学业与办事** | `/study/new-students/...` + `/current-students/study-essentials/...` | 涵盖新加坡迎新激活指南、校区常用表格与评估申请、毕业典礼须知 |
| `3` | **校园生活** | `/campus-life/singapore` | UON 新加坡校区校园服务与生活总览（当前已暂停 UON 采集，仅保留现有 8 条） |

---

## 2. 自动发现与排除规则

1. **三层自动发现**（配置在 [`sources_config.json`](./sources_config.json)）：
   - 官方 `sitemap.xml` 按前缀自动收录新增常驻页；
   - PSB `/student-resources` 与 `/campus-life` 枢纽页外链扫描补齐未入 Sitemap 的页面；
   - 首页与 `/virtual-notice-board/{events, highlights, newsroom}` 每次实时追踪新增或删帖。
2. **明确排除**：
   - `Alumni Engagement`、`News Reports`、非在校生专属活动、`The Know` 外链追踪页、媒体联络与奖项水文；
   - 招生课程介绍 `/courses/`、博客 `/blog`、教师简介、学生专访 `/student-stories/`、其他合作大学课表；
   - UON 澳洲本土预科 `open-foundation`、校友、科研 `HDR` 与毕业生名单 `graduate-list`。

---

## 3. 数据存储与同步规则（极简单表）

- 仅使用 Supabase 现有的 **`public.psb_member_news`**（`id`, `sort_order`, `article` JSONB），无需新建多余表或跑额外建表 SQL。
- 本地按学校隔离存放在 `crawled_notices/psb/` 与 `crawled_notices/uon/`，运行日志写本地 `logs/sync.log`。
- 断网保护：任一采集源失败时保留其历史条目不删库；全部正常且官网删帖时同步删除云端对应条目。
