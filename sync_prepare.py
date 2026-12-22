"""Convert crawled PSB/UON notices into Chinese APK feed cards with official pinning and safe deletion diffing."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
NOTICES_DIR = BASE_DIR / "crawled_notices"

# Curated Chinese card overrides for known official student pages/notices.
KNOWN_ZH_ARTICLES: dict[str, dict[str, object]] = {
    "psb-homepage-notice": {
        "tag": "闭校通知",
        "date": "2026-12-25 ~ 2027-01-03",
        "expiry": "2027-01-03",
        "title": "PSB 校区年终圣诞及新年放假闭校通知",
        "summary": "PSB Academy 校区将于 2026 年 12 月 25 日至 2027 年 1 月 3 日期间关闭。",
        "points": [
            "闭校时间：2026 年 12 月 25 日至 2027 年 1 月 3 日（圣诞及新年假期）。",
            "假期期间如需办理柜台或校园业务，请提前安排时间或留意学校邮件通知。",
        ],
        "note": "官方首页置顶通知，假期结束后将随官网横幅撤下自动同步移除。",
    },
    "uon-dates-school": {
        "tag": "重要日期",
        "date": "2026-12-21 ~ 2027-01-11",
        "title": "UON 年终闭校、重开与新加坡毕业典礼重要日期",
        "summary": "纽卡斯尔大学（UON）将于 2026 年 12 月 21 日起年终闭校，2027 年 1 月 11 日重新开放。",
        "points": [
            "2026 年 11 月 14 日：新加坡校区毕业典礼（Graduation - Singapore）。",
            "2026 年 12 月 21 日：UON 年度闭校（University Shutdown for 2026）。",
            "2027 年 1 月 11 日：UON 恢复办公与服务（University Re-opens for 2027）。",
        ],
        "note": "来源为 UON 官方 Key Dates 页面，具体服务安排请结合 PSB 校区放假时间。",
    },
    "uon-dates-enrolment": {
        "tag": "选课日程",
        "date": "2026-2027 学年",
        "title": "UON 新加坡 2027 开学、迎新周与退选课截止（Census Date）",
        "summary": "汇总 UON 新加坡三学期制（Tri）与两学期制（Sem）2027 年开学及 Census 退选课截止日期。",
        "points": [
            "Trimester 1：1 月 18 日新加坡 Census Date；1 月 25–29 日迎新周；2 月 1 日开学；2 月 26 日常规 Census Date。",
            "Semester 1：2 月 15–19 日迎新周；2 月 22 日开学；3 月 19 日 Census Date。",
            "Trimester 2：5 月 3–7 日迎新周；5 月 10 日开学及新加坡 Census Date；Trimester 3 / Sem 2：8 月 16 日开学。",
        ],
        "note": "Census Date 是无学术惩罚退课/调整选课的关键截止日，务必先确认自己的学期代码。",
    },
    "uon-dates-exams": {
        "tag": "考试日程",
        "date": "2026-2027 学年",
        "title": "UON 新加坡 2026-2027 考试周、补考与出分（Fully Graded）日期",
        "summary": "整理 UON 官方 Key Dates 中与新加坡校区相关的考试开始日、重考及成绩公布时间。",
        "points": [
            "2026 T3 补考：12 月 14–18 日；2027 T1 新加坡考试周：4 月 16 日开始，4 月 19 日放榜。",
            "2027 S1 新加坡考试周：5 月 21 日开始，6 月 18 日放榜；T2 考试：7 月 30 日开始，8 月 2 日放榜。",
            "2027 S2 / T3 新加坡考试周：11 月 12 日开始，11 月 15 日放榜。",
        ],
        "note": "具体科目考试时间与考场安排请以个人系统课表和考务通知为准。",
    },
    "uon-calendar": {
        "tag": "官方校历",
        "date": "2026-2029",
        "title": "UON 2026–2029 新加坡官方校历（含 PDF 与 Word 下载）",
        "summary": "UON 官网已公布 2027、2028 及 2029 年新加坡校区正式校历，方便提前规划学期与假期。",
        "points": [
            "官网同时提供 2026 年现行新加坡校历以及 2027–2029 年 Singapore Academic Calendar PDF。",
            "2026 学年现行课程安排不受 2027 年起新校历微调影响。",
        ],
        "note": "可点击下方“查看官方原文”直接下载对应年份的新加坡校历文件。",
    },
    "psb-identi3-26jan2027": {
        "tag": "职业工作坊",
        "date": "2027-01-26",
        "expiry": "2027-01-26",
        "title": "Identi3 职业探索工作坊：发现性格优势与职业方向",
        "summary": "PSB 就业服务中心举办互动工作坊，通过性格分析帮助在校生和校友匹配适合的职业路径。",
        "points": [
            "时间：2027 年 1 月 26 日（周二）19:00 – 21:00（新加坡时间）。",
            "地点：Main Wing，Classroom A15；面向人群：PSB 在校生与校友。",
            "需提前通过官方活动页上的报名链接（bit.ly/id3jan27）预约参加。",
        ],
        "note": "官网当前活动预告重点推荐场次，建议尽早报名确认名额。",
    },
    "uon-orientation": {
        "tag": "选课指南",
        "date": "2026-2027",
        "title": "UON 新加坡新生迎新与每学期选课激活指南",
        "summary": "新入读或每学期开课前，需按新加坡迎新指南完成学生账号激活、选课手册核对及系统同步。",
        "points": [
            "在官网 Activation & Enrolment 栏下载选课手册（2026-SGP-ENROLMT-INFO-BOOKLET）和新加坡学生手册。",
            "使用录取通知书上的学生编号激活账号并在每学期开课前添加课程。",
            "系统同步通常需要 6 至 24 小时，完成后再登录 Canvas 和学生邮箱（NUmail）。",
        ],
        "note": "学校要求日常联系必须使用官方 NUmail 学生邮箱。",
    },
    "psb-forms": {
        "tag": "事务表格",
        "date": "长期有效",
        "title": "PSB 学生事务表格总入口（请假、补考、申诉与准证）",
        "summary": "汇集 PSB 在读期间各类学业申请与学生准证办理在线表格入口。",
        "points": [
            "学业类：缺勤/请假申请（LOA）、缺考/重考申请、成绩复核申诉（Module Result Appeal）、休学/延期及成绩单证明。",
            "学生准证与关怀：Student Pass 续签与取消申请、心理关怀预约（Student Care & Guidance）、储物柜申请。",
        ],
        "note": "请根据自己所读项目层次（Certificate/Diploma 或本科/硕士）选择对应表格链接。",
    },
    "uon-forms": {
        "tag": "学业表格",
        "date": "长期有效",
        "title": "UON 学生申请与评估指南（休学、免修、考试延期与成绩申诉）",
        "summary": "整理 UON 在读生常用申请表，包含休学、学分转换、特殊情况考试改期及最终成绩申诉入口。",
        "points": [
            "选课与学籍：Leave of Absence、逾期选课、学分减免（RPL）、个人信息变更及在读/GPA 证明申请。",
            "考试与申诉：Adverse Circumstances（特殊情况延期/补考）、个人/小组作业封面页、最终成绩申诉（Appeal）。",
        ],
        "note": "大多数在线申请需通过 AskUON 系统提交。",
    },
    "psb-clubs": {
        "tag": "学生社团",
        "date": "长期有效",
        "title": "PSB 学生社团与行业学生分会总览",
        "summary": "介绍 PSB 校内工程、科技、传媒等行业学生分会以及中国学生会等兴趣与国际社群。",
        "points": [
            "行业分会：IES、IET、新加坡计算机学会（SCS）、Google Developer Group（GDG-PSBA）、IPRS 传媒社等。",
            "文化与兴趣：中国学生会（Chinese Student Club）、全球学生会、领导力与运动健康社团。",
            "可通过页面顶部的 Microsoft Forms 链接在线报名加入社团。",
        ],
        "note": "社团活动和招新时间以各社团通知为准。",
    },
    "psb-careers": {
        "tag": "就业服务",
        "date": "长期有效",
        "title": "PSB 就业服务全指南（职业诊所、导师计划与 Kinobi 求职平台）",
        "summary": "PSB Career Services 为学生提供从大一规划、1对1简历指导到校园招聘会的全流程支持。",
        "points": [
            "1 对 1 职业诊所（Career Clinic）：每月底开放，可预约 HR 专家修改简历与模拟面试。",
            "PSB Career Portal（Kinobi 平台）：集中发布新加坡实习与全职岗位，内置简历与面试训练。",
            "还包含行业参访、Career Fair 双年校园招聘会及校友导师配对项目。",
        ],
        "note": "如有疑问可发邮件至 career.services@psb-academy.edu.sg。",
    },
    "psb-news-far-east": {
        "tag": "校企合作",
        "date": "2026-11-18",
        "title": "PSB 与 Far East Hospitality 达成三年合作，助力酒店旅游学生实践就业",
        "summary": "PSB Academy 与远东酒店集团签署三年合作备忘录，强化行业实践与酒店管理人才培养。",
        "points": [
            "发布于 2026 年 11 月 18 日，双方将合作拓展行业实践与人才培养机会。",
            "有助于商科及酒店旅游管理方向同学了解新加坡本地酒店行业动态与就业通道。",
        ],
        "note": "具体实习或岗位开放情况请留意学院与 Career Services 后续通知。",
    },
    "psb-news-beyond60": {
        "tag": "奖学金",
        "date": "2025-05-15",
        "title": "PSB 推出 210 万新元 Beyond60 教育奖学金计划",
        "summary": "PSB Academy 设立 S$2.1m Beyond60 计划，通过合作公益机构资助 30 名学生完成学业。",
        "points": [
            "奖学金项目由 PSB 联合 raiSE、United Women Singapore、Care Corner 等机构遴选。",
            "覆盖高等教育全额学费资助，支持不同背景学生继续升学。",
        ],
        "note": "想了解当前开放申请的奖学金项目，可同时查看 PSB 官网 Scholarship 页面。",
    },
    "psb-news-paramedicine": {
        "tag": "新课程",
        "date": "2025-04-08",
        "title": "PSB 联合考文垂大学与 COSEM 推出急救医疗荣誉学士新课程",
        "summary": "PSB 与 Coventry University 及 COSEM 合作在新加坡开设 Paramedic Science 专业课程。",
        "points": [
            "包含 Bachelor of Science with Honours in Paramedic Science 等方向。",
            "公告同步宣布了 The Cathay 新校区启用及混合式教学空间投入使用。",
        ],
        "note": "课程招生和具体入学时间以官网课程页为准。",
    },
    "psb-news-cathay": {
        "tag": "校区动态",
        "date": "2024-10-01",
        "title": "PSB 正式启用 The Cathay 校区（超 28,000 平方英尺）",
        "summary": "位于 The Cathay 的新校区提供逾 28,000 平方英尺教学空间，服务多所合作大学课程。",
        "points": [
            "配备混合式教学教室与学生活动区域，位于多美歌地铁站附近。",
            "未来在 2027 年 Tai Seng 新校区启用过渡期内，部分课程仍在 The Cathay 开展。",
        ],
        "note": "个人具体上课校区请务必以系统课表为准。",
    },
    "psb-student-resources": {
        "tag": "学生资源",
        "date": "长期有效",
        "title": "PSB 学生资源中心总入口（表格、政策、课表与学习支持）",
        "summary": "集中汇集 PSB 在校生常用课表查询、事务申请表、图书馆、保险及支付方式官方入口。",
        "points": [
            "可一站式跳转课表（Class Schedules）、线上表格、学习资源中心及版权指引。",
            "包含学生保险、学生守则与心理支持等在校重要保障入口。",
        ],
        "note": "新生与在校生建议将本页作为常驻办事索引。",
    },
    "psb-student-care": {
        "tag": "心理关怀",
        "date": "长期有效",
        "title": "PSB 学生关怀与心理健康支持（Student Care & Guidance）",
        "summary": "PSB 为在读学生提供免费且保密的一对一心理咨询、情绪辅导与学业压力支持服务。",
        "points": [
            "由学校专业辅导团队提供学业适应、人际沟通与情绪减压面谈或线上支持。",
            "校内紧急情况或心理困惑均可通过官方渠道提前预约。",
        ],
        "note": "所有在读学生均可免费预约使用。",
    },
    "psb-student-insurance": {
        "tag": "医疗保险",
        "date": "长期有效",
        "title": "PSB 在校生医疗与住院意外保险指南（Student Insurance）",
        "summary": "说明 PSB 学院为全日制学生统一投保的团体住院与手术医疗保障及理赔流程。",
        "points": [
            "涵盖保险生效期间的住院及特定意外医疗费用保障与保单查询入口。",
            "页面提供保单条款摘要、保险理赔申请流程及理赔联系邮箱说明。",
        ],
        "note": "就医前建议先核对自身保单保障范围与理赔所需单据。",
    },
    "psb-general-policies": {
        "tag": "通用政策",
        "date": "长期有效",
        "title": "PSB 学院通用规章与隐私合规政策（General Policies）",
        "summary": "公布 PSB 学院学费保护计划（FPS）、个人数据保护（PDPA）及校园通用管理规范。",
        "points": [
            "详细说明私校理事会规范下的学费保障机制与标准学生合同要求。",
            "列明信息隐私权、投诉处理渠道及校园通用合规定则。",
        ],
        "note": "涉及退费、投诉与合同权益时建议查阅原文条款。",
    },
    "psb-student-policies": {
        "tag": "学生守则",
        "date": "长期有效",
        "title": "PSB 在校生学业规章与行为守则（Student Policies）",
        "summary": "汇总 PSB 出勤率要求、学术诚信、考试纪律及日常校园行为管理规定。",
        "points": [
            "明确国际学生出勤率达标线及缺勤请假、学术不端处理规范。",
            "包含考场规则、补考重修及学生手册相关约束说明。",
        ],
        "note": "持有 Student Pass 同学务必留意每月出勤率要求。",
    },
    "psb-academic-consultations": {
        "tag": "学业辅导",
        "date": "长期有效",
        "title": "PSB 一对一学术辅导与学习支持预约",
        "summary": "提供学术写作、数学基础、学习规划等免费 1 对 1 或小组辅导预约服务。",
        "points": [
            "帮助同学提升英文论文写作、引用规范及专业课学习效率。",
            "可通过页面指引在线预约学校学习支持导师时段。",
        ],
        "note": "作业季与考前建议提前预约辅导时段。",
    },
    "psb-lrc": {
        "tag": "图书资源",
        "date": "长期有效",
        "title": "PSB 图书馆与学习资源中心（LRC）使用指南",
        "summary": "介绍 PSB 实体与电子图书馆开放时间、借阅权限、自习空间及线上文献检索方式。",
        "points": [
            "覆盖校园图书馆位置、借还书规则及数据库检索支持。",
            "关联数字图书馆及开放存取学术资源入口。",
        ],
        "note": "进入图书馆及使用自习区请携带有效学生证。",
    },
    "psb-lrc-digital": {
        "tag": "数字资源",
        "date": "长期有效",
        "title": "PSB 电子图书馆与在线数据库资源（Digital Resources）",
        "summary": "提供电子书、期刊论文及研究型数据库的远程访问入口与账号登录说明。",
        "points": [
            "支持校外远程检索英文学术文献、电子期刊与行业报告。",
            "适合撰写论文、课程报告及毕业设计检索参考资料。",
        ],
        "note": "需使用 PSB 学生账号登录对应数字资源门户。",
    },
    "psb-lrc-public": {
        "tag": "开放资源",
        "date": "长期有效",
        "title": "PSB 公共开放学术资源目录（Public Access Resources）",
        "summary": "整理免费开放获取的电子图书、科研数据库与学科学习辅助网站汇总。",
        "points": [
            "无需额外付费即可查阅新加坡国家图书馆及国际开放期刊资源。",
            "按学科与资源类型分类整理，方便快速查找学习资料。",
        ],
        "note": "适合作为课程辅助阅读与文献拓展入口。",
    },
    "psb-lrc-copyright": {
        "tag": "版权指南",
        "date": "长期有效",
        "title": "PSB 学习资料版权与合理使用规范（Copyright Guidelines）",
        "summary": "说明在学习、作业引用及教材复印过程中应遵守的新加坡版权法规定。",
        "points": [
            "规范教材电子扫描、文献摘录及图片引用的合理边界。",
            "提醒同学们在做作业与报告时规范标注参考文献出处。",
        ],
        "note": "学术写作请同步遵循各合作大学的查重与引用格式要求。",
    },
    "psb-modes-of-payment": {
        "tag": "缴费方式",
        "date": "长期有效",
        "title": "PSB 学费及杂费官方缴费方式说明（Modes of Payment）",
        "summary": "列出 PSB 认可的 PayNow、电汇（TT）、银行卡及学生分期等官方付款渠道与账号细节。",
        "points": [
            "涵盖本地 PayNow / FAST 转账及海外跨境汇款银行账号信息。",
            "说明转账备注学号要求及付款后核销凭证提交指引。",
        ],
        "note": "缴费务必核对官网最新收款账户信息，谨防虚假转账链接。",
    },
    "psb-online-bill-payment": {
        "tag": "在线缴费",
        "date": "长期有效",
        "title": "PSB 在线账单缴费入口与付款流程指引",
        "summary": "提供 PSB 在线支付门户操作说明，方便在线缴付学费及考试重修等费用。",
        "points": [
            "支持通过学生在线缴费通道核对账单金额并完成付款。",
            "页面附有在线付款步骤说明及财务咨询联系方式。",
        ],
        "note": "付款后请保存电子回执以便学籍财务对账。",
    },
    "psb-merchant-discounts": {
        "tag": "学生优惠",
        "date": "长期有效",
        "title": "PSB 学生专属合作商户折扣与福利清单",
        "summary": "凭 PSB 有效学生证可在指定餐饮、生活娱乐与服务合作商户享受专属优惠折扣。",
        "points": [
            "汇集校周边及合作商家的学生折扣优惠明细与兑换条件。",
            "通常需现场出示有效学生证（Student Card）核验。",
        ],
        "note": "具体优惠幅度与有效期以商户现场及官网最新列表为准。",
    },
    "psb-opencert": {
        "tag": "证书核验",
        "date": "长期有效",
        "title": "PSB 电子毕业证书（OpenCert）官方验证入口",
        "summary": "用于验证 PSB 学院颁发的 `.opencert` 数字证书真实性与防伪信息。",
        "points": [
            "支持在线查验 PSB 电子文凭与成绩单数字签名真伪。",
            "方便毕业生向雇主或升学机构快速提供可验证学历文件。",
        ],
        "note": "仅适用于含 OpenCert 数字防伪格式的电子证书。",
    },
    "psb-schedule-psb": {
        "tag": "PSB课表",
        "date": "长期有效",
        "title": "PSB 学院直属课程（Certificate / Diploma）课表查询",
        "summary": "提供 PSB 自授证书与大专课程的最新学期排课表下载与教室查看入口。",
        "points": [
            "涵盖全日制与非全日制 PSB 直属课程分期课表入口。",
            "可查阅上课日期、时段及对应校区教室安排。",
        ],
        "note": "如与个人学生门户排课存在差异，请以学院邮件和系统课表为准。",
    },
    "psb-schedule-uon": {
        "tag": "UON课表",
        "date": "长期有效",
        "title": "纽卡斯尔大学（UON）新加坡校区官方课表入口",
        "summary": "集中展示 UON 与 PSB 合作开设的本硕专业分学期课表文件与排课更新。",
        "points": [
            "包含商科、IT、工程及传媒等 UON 专业每学期课表 PDF/索引。",
            "方便开学前核对授课教师、上课时间及实验/讨论课安排。",
        ],
        "note": "课表可能随学期开课微调，请定期刷新查看最新版本。",
    },
    "psb-campus-life": {
        "tag": "校园生活",
        "date": "长期有效",
        "title": "PSB 校园生活总览（社团、职业服务与学生活动）",
        "summary": "全面介绍 PSB 学生社团、就业指导中心、学长导师计划与丰富校园社区体验。",
        "points": [
            "覆盖校园文化融入、兴趣社团、心理支持与跨国交流项目。",
            "提供新生快速融入新加坡校园生活的各类官方参与入口。",
        ],
        "note": "在校期间建议积极参与社团和职业工作坊积累本地经验。",
    },
    "psb-mentoring": {
        "tag": "导师计划",
        "date": "长期有效",
        "title": "PSB 学生导师配对计划（Mentoring Programme）",
        "summary": "由高年级优秀学生导师结对协助新生熟悉 PSB 课程节奏与校园生活。",
        "points": [
            "帮助新生快速上手选课、小组作业沟通与校园设施使用。",
            "优秀在校生也可申请成为 Peer Mentor 锻炼领导与沟通能力。",
        ],
        "note": "招募与配对时间可留意 Student Life 邮箱与官网入口。",
    },
    "psb-leadership": {
        "tag": "领导力",
        "date": "长期有效",
        "title": "PSB 学生领导力培养与发展项目（Leadership Development）",
        "summary": "面向在校生开展学生领袖训练营、团队协作与社团组织能力培养计划。",
        "points": [
            "培养项目统筹、公众演讲、跨文化团队协作等职场软实力。",
            "适合计划竞选社团骨干或参与大型校园活动筹备的同学。",
        ],
        "note": "参与记录可作为履历经历与综合素质证明。",
    },
    "psb-campus-locations": {
        "tag": "校区地址",
        "date": "长期有效",
        "title": "PSB 各大校区详细地址、地铁交通与分布指南",
        "summary": "列明 PSB Marina Square 城市主校区、STEM 校区及过渡教学点地址与公共交通路线。",
        "points": [
            "包含具体大厦地址、邮编及最近地铁站步行路线指引。",
            "方便新生上课、考试或前往学生服务中心办理线下事务。",
        ],
        "note": "请先确认课表注明教室代码再对应前往具体校区。",
    },
    "psb-contact-hours": {
        "tag": "办公时间",
        "date": "长期有效",
        "title": "PSB 校园开放时间与学生服务中心办公时段",
        "summary": "公布 PSB 各校区教学楼开放时间、学生服务柜台与假期办公联系渠道。",
        "points": [
            "涵盖周一至周六学生服务接待时段、电话及官方服务邮箱。",
            "含新加坡公共假期闭校与节假日调整说明。",
        ],
        "note": "前往线下柜台办理 Student Pass 或证件前请先核对当日开放时段。",
    },
    "psb-faq": {
        "tag": "学校FAQ",
        "date": "长期有效",
        "title": "PSB Academy 入学与校园常见问题解答（FAQ）",
        "summary": "解答关于 PSB 学院认证（EduTrust）、合作大学学位、学费、入学与校园服务常见问题。",
        "points": [
            "汇总课程学制、学位认证、国际生要求与入学流程常见疑问。",
            "适合新生及在读生快速核查校方标准政策口径。",
        ],
        "note": "如需专项解答可直接联系学院学生支持团队。",
    },
    "psb-scholarships": {
        "tag": "奖学金",
        "date": "长期有效",
        "title": "PSB 奖学金项目与在线申请指南",
        "summary": "介绍面向优秀国际生及本地生的学业奖学金类型、申请资格与在线递交入口。",
        "points": [
            "包含卓越奖学金（Merit Scholarship）与专项合作助学奖励说明。",
            "列明申请所需成绩单、推荐材料与评估要求。",
        ],
        "note": "具体开放申请窗口期及名额以官网申请页最新更新为准。",
    },
    "psb-funding-support": {
        "tag": "助学资助",
        "date": "长期有效",
        "title": "PSB 课程学费资助与补贴方案参考（Course Funding Support）",
        "summary": "汇总 PSB 合资格课程的补贴、分期付款支持与企业资助项目概览。",
        "points": [
            "主要涵盖 SkillsFuture、UTAP 及合作资助计划参考（多面向新加坡公民/PR）。",
            "同时说明可配合使用的学费付款与资助申请对接渠道。",
        ],
        "note": "不同资助方案对国籍与课程有特定资格要求，报读前请核实。",
    },
    "psb-mobility": {
        "tag": "跨校交流",
        "date": "长期有效",
        "title": "PSB 跨国合作大学短期交流项目（Campus Mobility）",
        "summary": "介绍在读生申请前往英国、澳洲等合作大学本校短期游学或交换体验的机会。",
        "points": [
            "提供合作高校短期海外游学、文化参访及学期交流渠道说明。",
            "列明大致申请条件与过往海外交流项目案例介绍。",
        ],
        "note": "申请需提前关注合作大学名额、签证与学分衔接要求。",
    },
    "psb-bti": {
        "tag": "破冰迎新",
        "date": "长期有效",
        "title": "PSB Break The Ice 新生破冰迎新活动介绍",
        "summary": "由国际学生办公室与学生事务团队组织的新生入学破冰体验与社交活动。",
        "points": [
            "帮助各批次新生通过破冰互动认识跨专业同学并熟悉新加坡校园文化。",
            "通常伴随新生大礼包与学生组织现场答疑介绍。",
        ],
        "note": "具体场次时间请关注新生入学邮件邀请。",
    },
    "psb-club-fair": {
        "tag": "社团招新",
        "date": "长期有效",
        "title": "PSB 校园社团招新展（Campus Club Fair）",
        "summary": "展示 PSB 各学生社团与专业分会集中招新展活动内容及现场报名方式。",
        "points": [
            "可一次性了解校内体育、文艺、志愿服务、专业学会等全部社团。",
            "现场设有体验互动与新成员登记通道。",
        ],
        "note": "错过线下展位仍可通过 Student Clubs 页面表单报名入社。",
    },
    "psb-gan": {
        "tag": "文化交流",
        "date": "长期有效",
        "title": "PSB 跨文化交流与国际社交项目（Global Awareness）",
        "summary": "鼓励不同国籍与文化背景的同学参与跨文化工作坊与多元社群交流活动。",
        "points": [
            "开展节庆文化展、国际话题沙龙及跨国文化融合体验。",
            "助力国际学生拓宽社交圈并提升跨文化沟通能力。",
        ],
        "note": "适合想交到各国朋友、丰富校园履历的同学参加。",
    },
    "uon-campus-sg": {
        "tag": "UON新加坡",
        "date": "长期有效",
        "title": "纽卡斯尔大学（UON）新加坡校区校园服务与生活总览",
        "summary": "UON 官网专门面向新加坡校区（PSB 联合教学）学生的校园资源、支持服务与活动介绍。",
        "points": [
            "汇总 UON 新加坡校区学生支持、图书馆、学术写作与校友网络入口。",
            "帮助同学们同时善用 PSB 现场服务与 UON 澳洲本部在线资源。",
        ],
        "note": "纯新加坡校区定向页面，可直接作为 UON 学生常用索引。",
    },
    "uon-graduation-sg": {
        "tag": "新加坡毕业",
        "date": "长期有效",
        "title": "UON 新加坡校区毕业典礼当天流程与须知（On the Day）",
        "summary": "说明参加 UON 新加坡毕业典礼当天的签到、着装租借、入场时间及亲友观礼安排。",
        "points": [
            "包含毕业生检录时间、学位服着装要求与现场摄影指引。",
            "可作为准毕业生筹备毕业典礼和邀请家长到场观礼的官方参考。",
        ],
        "note": "每年毕业典礼具体场馆与场次时间请以最新邮件邀请为准。",
    },
}

KNOWN_EN_ARTICLES: dict[str, dict[str, object]] = {
    "psb-homepage-notice": {
        "tag": "Campus Closure",
        "date": "2026-12-25 ~ 2027-01-03",
        "title": "PSB Academy Year-End Christmas & New Year Campus Closure",
        "summary": "PSB Academy campuses will be closed from 25 December 2026 to 3 January 2027.",
        "points": [
            "Closure period: 25 Dec 2026 to 3 Jan 2027 (Christmas & New Year holiday).",
            "Plan counter visits and student services in advance and monitor official emails.",
        ],
        "note": "Homepage pinned notice; automatically removed when the banner ends.",
    },
    "uon-dates-school": {
        "tag": "Shutdown Dates",
        "date": "2026-12-21 ~ 2027-01-11",
        "title": "UON Year-End Shutdown, Re-opening & Singapore Graduation Dates",
        "summary": "The University of Newcastle closes for year-end shutdown on 21 Dec 2026 and re-opens on 11 Jan 2027.",
        "points": [
            "14 Nov 2026: Graduation ceremony in Singapore.",
            "21 Dec 2026: University shutdown for 2026 begins.",
            "11 Jan 2027: University services and offices re-open for 2027.",
        ],
        "note": "Check alongside PSB Academy campus closure hours for local services.",
    },
    "uon-dates-enrolment": {
        "tag": "Enrolment Dates",
        "date": "2026-2027",
        "title": "UON Singapore 2027 Term Start, Orientation & Census Dates",
        "summary": "Key 2027 commencement, orientation, and Census drop deadlines for UON Singapore Trimester & Semester terms.",
        "points": [
            "Trimester 1: SG Census 18 Jan; Orientation 25–29 Jan; Classes start 1 Feb; General Census 26 Feb.",
            "Semester 1: Orientation 15–19 Feb; Classes start 22 Feb; Census Date 19 Mar.",
            "Trimester 2: Orientation 3–7 May; Start & SG Census 10 May; T3 / Sem 2 starts 16 Aug.",
        ],
        "note": "Census Date is the deadline to withdraw or adjust courses without academic penalty.",
    },
    "uon-dates-exams": {
        "tag": "Exam Dates",
        "date": "2026-2027",
        "title": "UON Singapore 2026–2027 Exams, Resits & Fully Graded Dates",
        "summary": "Official UON Singapore exam periods, supplementary resit windows, and grade release dates.",
        "points": [
            "2026 T3 Resits: 14–18 Dec; 2027 T1 SG Exams start 16 Apr (Graded 19 Apr).",
            "2027 S1 SG Exams start 21 May (Graded 18 Jun); T2 Exams start 30 Jul (Graded 2 Aug).",
            "2027 S2 / T3 SG Exams start 12 Nov (Graded 15 Nov).",
        ],
        "note": "Always confirm individual exam venues and times in your personal timetable.",
    },
    "uon-calendar": {
        "tag": "Academic Calendar",
        "date": "2026-2029",
        "title": "UON 2026–2029 Singapore Academic Calendars (PDF & Word)",
        "summary": "Official UON Singapore academic calendars for 2026 through 2029 are published for term and break planning.",
        "points": [
            "Includes both the current 2026 Singapore calendar and 2027–2029 Singapore Academic Calendar PDFs.",
            "Ongoing 2026 teaching schedules are unaffected by minor 2027 calendar updates.",
        ],
        "note": "Tap 'Open Official Page' below to download the PDF for your year.",
    },
    "psb-identi3-26jan2027": {
        "tag": "Career Workshop",
        "date": "2027-01-26",
        "title": "Career Readiness Workshop - Discover Your Personality (Identi3)",
        "summary": "Interactive PSB Career Services workshop helping students and alumni uncover strengths and career paths.",
        "points": [
            "When: Tuesday, 26 January 2027, 19:00 – 21:00 (SGT).",
            "Where: Main Wing, Classroom A15; Open to current PSB students and alumni.",
            "Advance registration required via the official registration link (bit.ly/id3jan27).",
        ],
        "note": "Featured upcoming event; register early to reserve a seat.",
    },
    "uon-orientation": {
        "tag": "Orientation",
        "date": "2026-2027",
        "title": "UON Singapore Orientation & Term Enrolment Activation Guide",
        "summary": "Step-by-step account activation, enrolment booklet, and system setup guide for new & returning UON SG students.",
        "points": [
            "Download the Singapore Enrolment Booklet and Student Handbook under Activation & Enrolment.",
            "Activate your student account using your offer letter student ID before each term starts.",
            "Allow 6–24 hours for system sync before signing into Canvas and NUmail.",
        ],
        "note": "Official university correspondence must use your NUmail student email.",
    },
    "psb-forms": {
        "tag": "Student Forms",
        "date": "Ongoing",
        "title": "PSB Student Forms Directory (Leave, Resits, Appeals & STP)",
        "summary": "Central portal for PSB Academy academic request forms and Student's Pass administration.",
        "points": [
            "Academic: Leave of Absence (LOA), Absence/Resit applications, Module Result Appeals, Deferment & Transcripts.",
            "STP & Care: Student's Pass renewal/cancellation, Student Care appointments, and locker applications.",
        ],
        "note": "Select the form matching your programme level (Certificate/Diploma or Degree/Master).",
    },
    "uon-forms": {
        "tag": "Forms & Guides",
        "date": "Ongoing",
        "title": "UON Singapore Student Forms & Assessment Requests",
        "summary": "Essential forms for Leave of Absence, credit transfer (RPL), Adverse Circumstances, and final grade appeals.",
        "points": [
            "Enrolment & Status: Leave of Absence, late enrolment, RPL credit claims, personal detail updates & letters.",
            "Exams & Appeals: Adverse Circumstances extensions/resits, assignment coversheets, and Final Grade Appeals.",
        ],
        "note": "Most online applications are submitted directly via AskUON.",
    },
    "psb-clubs": {
        "tag": "Student Clubs",
        "date": "Ongoing",
        "title": "PSB Student Clubs & Industry Chapters Overview",
        "summary": "Explore engineering, tech, media industry student chapters and cultural/interest clubs at PSB Academy.",
        "points": [
            "Industry Chapters: IES, IET, Singapore Computer Society (SCS), GDG-PSBA, and IPRS.",
            "Interest & Cultural: Chinese Student Club, Global Student Club, Leadership, and sports groups.",
            "Join any club directly using the Microsoft Forms sign-up link at the top of the page.",
        ],
        "note": "Recruitment schedules vary by club; check official club updates.",
    },
    "psb-careers": {
        "tag": "Career Services",
        "date": "Ongoing",
        "title": "PSB Career Services Guide (Clinics, Mentoring & Kinobi Portal)",
        "summary": "End-to-end employability support including 1-on-1 resume clinics, alumni mentoring, and career fairs.",
        "points": [
            "1-on-1 Career Clinic: Month-end sessions with HR advisors for resume review and mock interviews.",
            "PSB Career Portal (Kinobi): Curated Singapore internships, full-time jobs, and AI interview practice.",
            "Includes company visits, biannual Career Fairs, and alumni career mentoring.",
        ],
        "note": "Enquiries can be sent to career.services@psb-academy.edu.sg.",
    },
    "psb-news-far-east": {
        "tag": "Press Releases",
        "date": "2026-11-18",
        "title": "PSB Academy & Far East Hospitality Sign 3-Year Partnership",
        "summary": "Three-year MOU between PSB Academy and Far East Hospitality to expand hospitality student pathways.",
        "points": [
            "Announced on 18 November 2026 to strengthen industry attachment and talent development.",
            "Provides business & hospitality students with direct Singapore industry insights and opportunities.",
        ],
        "note": "Watch Career Services announcements for upcoming internship openings.",
    },
    "psb-news-beyond60": {
        "tag": "Scholarships",
        "date": "2025-05-15",
        "title": "PSB Academy Launches S$2.1m Beyond60 Education Initiative",
        "summary": "S$2.1m Beyond60 scholarship initiative funding 30 students across community partner organisations.",
        "points": [
            "Partnered with raiSE, United Women Singapore, Care Corner, and community charities.",
            "Provides full higher-education tuition support for eligible students from diverse backgrounds.",
        ],
        "note": "See the PSB Scholarship Application page for currently open scholarships.",
    },
    "psb-news-paramedicine": {
        "tag": "Press Releases",
        "date": "2025-04-08",
        "title": "PSB Launches Paramedic Science Honours Degree with Coventry & COSEM",
        "summary": "New Bachelor of Science (Hons) in Paramedic Science delivered in Singapore with Coventry University and COSEM.",
        "points": [
            "Offers Singapore-based honours degree pathways in Paramedic Science.",
            "Highlighted alongside flexible hybrid teaching spaces at The Cathay campus.",
        ],
        "note": "Check official programme pages for upcoming intakes and entry criteria.",
    },
    "psb-news-cathay": {
        "tag": "Press Releases",
        "date": "2024-10-01",
        "title": "PSB Academy Unveils 28,000+ sq ft Campus at The Cathay",
        "summary": "Over 28,000 sq ft of teaching and student space at The Cathay serving partner university programmes.",
        "points": [
            "Equipped with hybrid lecture rooms and student lounges steps from Dhoby Ghaut MRT.",
            "Remains active for selected classes during the 2027 transition to Tai Seng campuses.",
        ],
        "note": "Verify your exact classroom location on your personal timetable.",
    },
    "psb-student-resources": {
        "tag": "Student Resources",
        "date": "Ongoing",
        "title": "PSB Student Resources Hub (Timetables, Forms & Policies)",
        "summary": "Central directory for PSB class schedules, online forms, library portals, insurance, and payment guides.",
        "points": [
            "Quick access to Class Schedules, Student Services forms, Learning Resources Centre & copyright rules.",
            "Links directly to student medical insurance, student policies, and pastoral care.",
        ],
        "note": "Bookmark this directory for everyday administrative and academic needs.",
    },
    "psb-student-care": {
        "tag": "Student Care",
        "date": "Ongoing",
        "title": "PSB Student Care & Guidance (Confidential Counselling)",
        "summary": "Free, confidential 1-on-1 counselling, academic adjustment, and wellbeing support for PSB students.",
        "points": [
            "In-person and online sessions with trained counsellors for stress management and personal support.",
            "Advance booking and urgent support channels available through official student care contacts.",
        ],
        "note": "Complimentary and confidential for all currently enrolled PSB students.",
    },
    "psb-student-insurance": {
        "tag": "Insurance",
        "date": "Ongoing",
        "title": "PSB Student Medical & Hospitalisation Insurance Guide",
        "summary": "Overview of group hospitalisation & surgical insurance coverage and claim procedures for full-time students.",
        "points": [
            "Explains policy coverage periods, outpatient/inpatient terms, and policy verification links.",
            "Provides step-by-step claim submission instructions and insurer contact emails.",
        ],
        "note": "Review policy benefits and required documents prior to medical visits.",
    },
    "psb-general-policies": {
        "tag": "General Policies",
        "date": "Ongoing",
        "title": "PSB Academy General Policies, FPS & PDPA Compliance",
        "summary": "Details PSB Academy's Fee Protection Scheme (FPS), Personal Data Protection (PDPA), and student contract terms.",
        "points": [
            "Outlines SkillsFuture Singapore private education tuition protection and refund rules.",
            "Covers data privacy, grievance procedures, and institutional governance policies.",
        ],
        "note": "Refer to the official policy page for formal refund or contract clauses.",
    },
    "psb-student-policies": {
        "tag": "Student Policies",
        "date": "Ongoing",
        "title": "PSB Student Code of Conduct, Attendance & Academic Rules",
        "summary": "Official rules covering minimum attendance thresholds, academic integrity, exam conduct, and campus standards.",
        "points": [
            "States mandatory monthly attendance rules for Student's Pass holders and leave procedures.",
            "Covers examination guidelines, resits, and student handbook regulations.",
        ],
        "note": "Student's Pass holders must closely maintain required monthly attendance.",
    },
    "psb-academic-consultations": {
        "tag": "Academic Support",
        "date": "Ongoing",
        "title": "PSB 1-on-1 Academic Consultations & Learning Support",
        "summary": "Free 1-on-1 and small-group consultations covering academic writing, maths foundations, and study skills.",
        "points": [
            "Supports essay structure, academic referencing, and subject-specific study strategies.",
            "Online booking slots available with PSB learning support advisors.",
        ],
        "note": "Book early ahead of major coursework deadlines and exam weeks.",
    },
    "psb-lrc": {
        "tag": "Library / LRC",
        "date": "Ongoing",
        "title": "PSB Learning Resources Centre (LRC) & Library Guide",
        "summary": "Opening hours, study spaces, borrowing rules, and research access for PSB Academy libraries.",
        "points": [
            "Covers campus study spaces, physical borrowing privileges, and reference support.",
            "Connects to Digital Resources and Public Access academic repositories.",
        ],
        "note": "Carry your valid student card when visiting the library and study areas.",
    },
    "psb-lrc-digital": {
        "tag": "Digital Library",
        "date": "Ongoing",
        "title": "PSB Digital Resources & Online Research Databases",
        "summary": "Off-campus login portal for e-books, academic journals, and full-text research databases.",
        "points": [
            "Enables 24/7 remote search across peer-reviewed journals, e-books, and industry reports.",
            "Essential for literature reviews, coursework essays, and final-year projects.",
        ],
        "note": "Sign in using your official PSB student credentials.",
    },
    "psb-lrc-public": {
        "tag": "Open Resources",
        "date": "Ongoing",
        "title": "PSB Public Access Academic Resources Directory",
        "summary": "Curated index of free open-access e-books, journals, NLB Singapore resources, and study portals.",
        "points": [
            "No extra subscription needed for Singapore National Library & open-access journals.",
            "Organised by academic discipline for fast supplementary research.",
        ],
        "note": "Great starting point for extra readings and open reference materials.",
    },
    "psb-lrc-copyright": {
        "tag": "Copyright",
        "date": "Ongoing",
        "title": "PSB Copyright Guidelines & Fair Use for Students",
        "summary": "Singapore Copyright Act rules governing textbook copying, digital scans, and fair academic citations.",
        "points": [
            "Sets fair-dealing limits on textbook scanning, excerpts, and media reuse in coursework.",
            "Reminds students to cite all references properly across assignments.",
        ],
        "note": "Follow your partner university referencing style alongside plagiarism rules.",
    },
    "psb-modes-of-payment": {
        "tag": "Payment Modes",
        "date": "Ongoing",
        "title": "PSB Official Tuition & Fee Payment Channels",
        "summary": "Accepted PayNow, bank telegraphic transfer (TT), card, and instalment channels with official bank details.",
        "points": [
            "Lists local PayNow/FAST details and international wire instructions.",
            "Explains student ID reference format and proof-of-payment submission steps.",
        ],
        "note": "Always verify bank account details directly on the official website before transferring.",
    },
    "psb-online-bill-payment": {
        "tag": "Online Payment",
        "date": "Ongoing",
        "title": "PSB Online Bill Payment Portal & Instructions",
        "summary": "Self-service portal guide for viewing tuition invoices and paying academic or resit fees online.",
        "points": [
            "Pay outstanding bills and review invoice balances securely online.",
            "Includes step-by-step checkout guidance and Finance contact info.",
        ],
        "note": "Save your digital payment receipt for student finance records.",
    },
    "psb-merchant-discounts": {
        "tag": "Student Perks",
        "date": "Ongoing",
        "title": "PSB Student & Alumni Merchant Discounts Directory",
        "summary": "Exclusive dining, lifestyle, and retail discounts across Singapore partner merchants for PSB cardholders.",
        "points": [
            "Lists participating merchants, discount tiers, and validity terms.",
            "Requires presenting a valid PSB student or alumni pass at checkout.",
        ],
        "note": "Check individual merchant terms on the official perks page before visiting.",
    },
    "psb-opencert": {
        "tag": "OpenCert",
        "date": "Ongoing",
        "title": "PSB Authenticate OpenCert Digital Certificates",
        "summary": "Official portal for verifying `.opencert` digital graduation certificates and academic transcripts.",
        "points": [
            "Allows instant cryptographic verification of PSB digital diplomas and transcripts.",
            "Helpful when sharing verified credentials with employers or universities.",
        ],
        "note": "Valid for official `.opencert` digital files issued by PSB Academy.",
    },
    "psb-schedule-psb": {
        "tag": "PSB Timetables",
        "date": "Ongoing",
        "title": "PSB Certificate & Diploma Class Schedules",
        "summary": "Download latest term timetables and classroom schedules for PSB-awarded Certificate and Diploma courses.",
        "points": [
            "Covers full-time and part-time PSB-awarded programme intakes.",
            "Lists lecture dates, session times, and assigned campus rooms.",
        ],
        "note": "Check your student email or portal for any last-minute timetable updates.",
    },
    "psb-schedule-uon": {
        "tag": "UON Timetables",
        "date": "Ongoing",
        "title": "University of Newcastle (UON) Singapore Class Schedules",
        "summary": "Term-by-term official class timetable PDFs for UON degree programmes taught at PSB Academy.",
        "points": [
            "Includes Business, IT, Engineering, and Communication module schedules each term.",
            "Check lecturer assignments, lecture times, and tutorial/lab slots before term start.",
        ],
        "note": "Schedules may update near term commencement; refresh periodically.",
    },
    "psb-campus-life": {
        "tag": "Campus Life",
        "date": "Ongoing",
        "title": "PSB Campus Life Overview (Clubs, Careers & Activities)",
        "summary": "Explore PSB student clubs, career clinics, peer mentoring, and campus community experiences.",
        "points": [
            "Covers student engagement, cultural integration, clubs, and international programmes.",
            "Gateway to getting involved outside the classroom at PSB Academy.",
        ],
        "note": "Join clubs and career workshops early to build local connections.",
    },
    "psb-mentoring": {
        "tag": "Mentoring",
        "date": "Ongoing",
        "title": "PSB Student Mentoring Programme",
        "summary": "Senior peer mentors guide new students on coursework pacing, campus life, and settling into Singapore.",
        "points": [
            "Helps freshmen navigate module routines, group projects, and campus facilities.",
            "Experienced students can also apply to serve as Peer Mentors.",
        ],
        "note": "Watch Student Life emails for mentor matching and recruitment dates.",
    },
    "psb-leadership": {
        "tag": "Leadership",
        "date": "Ongoing",
        "title": "PSB Student Leadership Development Programme",
        "summary": "Workshops and training camps developing teamwork, public speaking, and club leadership skills.",
        "points": [
            "Builds project management, cross-cultural communication, and employability skills.",
            "Recommended for club executive committees and student event organisers.",
        ],
        "note": "Participation strengthens your co-curricular transcript and resume.",
    },
    "psb-campus-locations": {
        "tag": "Campuses",
        "date": "Ongoing",
        "title": "PSB Campus Locations, MRT Access & Addresses",
        "summary": "Addresses, postal codes, and MRT directions for PSB City Campus (Marina Square), STEM, and Cathay.",
        "points": [
            "Includes street addresses, building levels, and nearest MRT station walking routes.",
            "Use alongside your timetable room code to confirm which campus to attend.",
        ],
        "note": "Always double-check the campus prefix on your class schedule.",
    },
    "psb-contact-hours": {
        "tag": "Contact Hours",
        "date": "Ongoing",
        "title": "PSB Campus Opening & Student Service Counter Hours",
        "summary": "Operating hours, phone lines, and email contacts for PSB campuses and Student Services counters.",
        "points": [
            "Lists Monday–Saturday campus access times, hotlines, and counter hours.",
            "Notes Singapore public holiday closures and adjusted festive schedules.",
        ],
        "note": "Verify counter opening times before visiting in person for Student Pass matters.",
    },
    "psb-faq": {
        "tag": "FAQ",
        "date": "Ongoing",
        "title": "PSB Academy Admissions & Campus FAQ",
        "summary": "Frequently asked questions covering EduTrust accreditation, partner degrees, fees, and student services.",
        "points": [
            "Answers common questions on programme duration, degree recognition, and admissions.",
            "Quick reference for official policies and prospective/current student enquiries.",
        ],
        "note": "Contact Student Services directly for case-specific questions.",
    },
    "psb-scholarships": {
        "tag": "Scholarships",
        "date": "Ongoing",
        "title": "PSB Academy Scholarships & Application Guide",
        "summary": "Scholarship tiers, eligibility requirements, and online application steps for local & international students.",
        "points": [
            "Covers Merit Scholarships and partner-supported study grants.",
            "Details academic transcript, reference, and interview requirements.",
        ],
        "note": "Check current intake deadlines and availability on the official page.",
    },
    "psb-funding-support": {
        "tag": "Funding",
        "date": "Ongoing",
        "title": "PSB Course Funding Support & Subsidies",
        "summary": "Overview of SkillsFuture, UTAP, instalment options, and sponsorship support for eligible courses.",
        "points": [
            "Covers SkillsFuture Credit, UTAP, and corporate sponsorship schemes (mostly SG Citizens/PRs).",
            "Links to payment plans and funding guidance contacts.",
        ],
        "note": "Eligibility depends on nationality and programme; confirm before enrolment.",
    },
    "psb-mobility": {
        "tag": "Mobility",
        "date": "Ongoing",
        "title": "PSB Campus Mobility & Short-Term Overseas Programmes",
        "summary": "Short-term study trips and exchange opportunities at PSB partner universities in the UK and Australia.",
        "points": [
            "Details overseas summer/winter immersion and partner campus visits.",
            "Covers eligibility guidelines and highlights from past student cohorts.",
        ],
        "note": "Plan early for partner university quotas, visas, and credit alignment.",
    },
    "psb-bti": {
        "tag": "Orientation",
        "date": "Ongoing",
        "title": "PSB Break The Ice (BTI) Freshmen Welcome Series",
        "summary": "Social mixer and campus onboarding series run by the International Office and Student Affairs team.",
        "points": [
            "Helps new intakes meet peers across disciplines and settle into Singapore.",
            "Often includes welcome packs and live student support Q&A.",
        ],
        "note": "Look out for BTI session invitations in your student email.",
    },
    "psb-club-fair": {
        "tag": "Club Fair",
        "date": "Ongoing",
        "title": "PSB Campus Club Fair & Sign-up Guide",
        "summary": "Campus-wide showcase where PSB student clubs and chapters recruit new members each term.",
        "points": [
            "Explore sports, arts, community service, and academic chapters in one showcase.",
            "On-site booths and interactive activities for easy club registration.",
        ],
        "note": "Missed the booth fair? Join anytime via the Student Clubs online form.",
    },
    "psb-gan": {
        "tag": "Global Awareness",
        "date": "Ongoing",
        "title": "PSB Global Awareness & Networking Programme",
        "summary": "Cross-cultural workshops, festive showcases, and global student networking events at PSB Academy.",
        "points": [
            "Features cultural exchanges, international student dialogues, and community showcases.",
            "Helps international and local students build friendships and cross-cultural skills.",
        ],
        "note": "Open to all students interested in multicultural campus life.",
    },
    "uon-campus-sg": {
        "tag": "Singapore Campus",
        "date": "Ongoing",
        "title": "University of Newcastle (UON) Singapore Campus Overview",
        "summary": "Official UON guide to student support services, library access, and campus life in Singapore.",
        "points": [
            "Consolidates UON Singapore student support, library, academic skills & alumni links.",
            "Helps students combine on-site PSB services with UON Australia online resources.",
        ],
        "note": "Dedicated Singapore portal—great bookmark for UON degree students.",
    },
    "uon-graduation-sg": {
        "tag": "Graduation",
        "date": "Ongoing",
        "title": "UON Singapore Graduation Day Guide (On the Day)",
        "summary": "Check-in times, academic regalia hire, seating, and guest guidelines for UON Singapore Graduation.",
        "points": [
            "Covers graduate registration, gowning requirements, and ceremony photography tips.",
            "Useful reference for graduating students and visiting family guests.",
        ],
        "note": "Always follow venue and session timings in your official graduation email.",
    },
}

# Specific path matches MUST precede shorter parent prefixes so `/campus-life/student-clubs` doesn't hit `/campus-life`.
TITLE_OR_URL_MAP: list[tuple[str, str]] = [
    ("psb_homepage_notice", "psb-homepage-notice"),
    ("年终假期闭校", "psb-homepage-notice"),
    ("年终闭校", "uon-dates-school"),
    ("退选课截止", "uon-dates-enrolment"),
    ("考试周、补考与放榜", "uon-dates-exams"),
    ("新加坡官方校历", "uon-calendar"),
    ("identi3-26jan2027", "psb-identi3-26jan2027"),
    ("singapore-orientation", "uon-orientation"),
    ("singapore-campus-forms", "uon-forms"),
    ("forms-and-guides", "uon-forms"),
    ("graduation/on-the-day/singapore", "uon-graduation-sg"),
    ("campus-life/singapore", "uon-campus-sg"),
    ("student-services/forms", "psb-forms"),
    ("student-services/modes-of-payment", "psb-modes-of-payment"),
    ("student-services/merchant-discounts", "psb-merchant-discounts"),
    ("learning-resources-centre/digital-resources", "psb-lrc-digital"),
    ("public-access-resources", "psb-lrc-public"),
    ("copyright-guidelines", "psb-lrc-copyright"),
    ("learning-resources-centre", "psb-lrc"),
    ("class-schedules/psb-academy", "psb-schedule-psb"),
    ("class-schedules/the-university-of-newcastle-australia", "psb-schedule-uon"),
    ("student-resources/student-care", "psb-student-care"),
    ("student-resources/student-insurance", "psb-student-insurance"),
    ("student-resources/general-policies", "psb-general-policies"),
    ("student-resources/student-policies", "psb-student-policies"),
    ("student-resources/academic-consultations", "psb-academic-consultations"),
    ("student-resources/authenticate-opencert", "psb-opencert"),
    ("campus-life/student-clubs", "psb-clubs"),
    ("student-clubs", "psb-clubs"),
    ("campus-life/career-services", "psb-careers"),
    ("career-services", "psb-careers"),
    ("campus-life/mentoring-programme", "psb-mentoring"),
    ("leadership-development", "psb-leadership"),
    ("visit-us/campus-locations", "psb-campus-locations"),
    ("contact-hours", "psb-contact-hours"),
    ("about-psb-academy/faq", "psb-faq"),
    ("scholarship-application", "psb-scholarships"),
    ("course-funding-support", "psb-funding-support"),
    ("campus-mobility-programme", "psb-mobility"),
    ("online-bill-payment", "psb-online-bill-payment"),
    ("break-the-ice", "psb-bti"),
    ("campus-club-fair", "psb-club-fair"),
    ("global-awareness-and-networking", "psb-gan"),
    ("far-east-hospitality", "psb-news-far-east"),
    ("beyond60-initiative", "psb-news-beyond60"),
    ("paramedicine-courses", "psb-news-paramedicine"),
    ("unveils-cathay-campus", "psb-news-cathay"),
    ("/student-resources", "psb-student-resources"),
    ("/campus-life", "psb-campus-life"),
]

# Already hardcoded in assets/news.js (`publicCount = 2`); skip duplicating in synced cloud rows.
BUILTIN_URLS = (
    "https://www.psb-academy.edu.sg/new-campuses-faq",
    "https://www.psb-academy.edu.sg/virtual-notice-board/newsroom/psb-academy-launches-multi-campus-learning-ecosystem-with-specialised-campuses",
)


def configure_stdio() -> None:
    """Ensure UTF-8 stdout/stderr on Windows."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def make_stable_id(school: str, kind: int, url: str, title: str) -> str:
    """Generate a deterministic APK-compliant ID (`^[a-z0-9-]{1,80}$`)."""
    tail = url.rstrip("/").rsplit("/", 1)[-1].lower()
    if tail in ("", "highlights", "dates"):
        digest = hashlib.sha1(f"{school}:{kind}:{title}".encode("utf-8")).hexdigest()[:10]
        raw = f"{school.lower()}-{kind}-{digest}"
    else:
        raw = f"{school.lower()}-{kind}-{tail}"
    cleaned = re.sub(r"[^a-z0-9-]+", "-", raw).strip("-")[:75]
    return cleaned or f"notice-{kind}"


def translate_highlight_or_uon_event(item: dict[str, object]) -> dict[str, object] | None:
    """Provide clean Chinese card metadata for known Highlights and UON 2027 student events."""
    title = str(item["title"])
    t_lower = title.lower()

    if "university of newcastle" in t_lower and "graduation" in t_lower:
        return {
            "tag": "校园焦点",
            "date": "2026-11-14",
            "title": "纽卡斯尔大学（UON）2026 新加坡毕业典礼回顾",
            "summary": "2026 年 11 月 14 日，UON 在 PSB 学院完成学业的 2026 届毕业生隆重举行毕业典礼。",
            "points": [
                "典礼集中庆祝 UON 在新加坡校区的本硕毕业生顺利完成学业。",
                "官网 Highlights 栏目将其列为 Spotlight 焦点动态。",
            ],
            "note": "毕业生可关注校友网络与职业支持服务。",
            "en": {
                "tag": "Spotlight",
                "date": "2026-11-14",
                "title": "The University of Newcastle, Australia Graduation Ceremony 2026",
                "summary": "UON Class of 2026 graduates at PSB Academy celebrated at their Singapore graduation ceremony on 14 November 2026.",
                "points": [
                    "Honoured bachelor's and master's graduates completing UON programmes in Singapore.",
                    "Featured under Spotlight in PSB's Virtual Notice Board Highlights.",
                ],
                "note": "Graduates can connect with UON & PSB alumni career services.",
            },
        }
    if "la trobe" in t_lower and "graduation" in t_lower:
        return {
            "tag": "校园焦点",
            "date": "2026-11",
            "title": "拉筹伯大学（La Trobe）2026 届 PSB 毕业典礼",
            "summary": "商科、护理与生命科学学院毕业生分两场典礼庆祝顺利完成拉筹伯大学在 PSB 的课程。",
            "points": ["官网 Spotlight 重点报道的 2026 年 11 月毕业典礼活动。"],
            "note": "来源：PSB Virtual Notice Board Highlights。",
            "en": {
                "tag": "Spotlight",
                "date": "2026-11",
                "title": "La Trobe University Graduation Ceremony 2026",
                "summary": "Business, nursing, and life sciences graduates celebrated across two La Trobe graduation ceremonies at PSB.",
                "points": ["Featured Spotlight story from November 2026 in PSB Highlights."],
                "note": "Source: PSB Virtual Notice Board Highlights.",
            },
        }
    if "hertfordshire" in t_lower and "graduation" in t_lower:
        return {
            "tag": "校园焦点",
            "date": "2026-11",
            "title": "赫特福德大学（UH）2026 届 PSB 毕业典礼",
            "summary": "商管、数据科学与机器人 AI 专业毕业生共同庆祝在 PSB 学院顺利毕业。",
            "points": ["官网 Spotlight 重点报道的 2026 年 11 月毕业典礼活动。"],
            "note": "来源：PSB Virtual Notice Board Highlights。",
            "en": {
                "tag": "Spotlight",
                "date": "2026-11",
                "title": "University of Hertfordshire Graduation Ceremony 2026",
                "summary": "Business, data science, and robotics/AI graduates celebrated their University of Hertfordshire graduation at PSB.",
                "points": ["Featured Spotlight story from November 2026 in PSB Highlights."],
                "note": "Source: PSB Virtual Notice Board Highlights.",
            },
        }
    if "break the ice" in t_lower:
        return {
            "tag": "新生破冰",
            "date": "2026-11-18",
            "title": "PSB 11 月新生 Break The Ice（BTI）破冰活动回顾",
            "summary": "PSB 国际办公室于 2026 年 11 月 18 日为 11 月入学 Certificate 新生举办年度收官破冰活动。",
            "points": ["新生通过团队游戏与互动结识同班同学，快速融入 PSB 校园环境。"],
            "note": "新生可留意后续迎新及国际学生办公室邮件通知。",
            "en": {
                "tag": "International Office",
                "date": "2026-11-18",
                "title": "Break The Ice (BTI) – November Freshmen Social",
                "summary": "PSB International Office hosted the final 2026 BTI session on 18 November for new Certificate students.",
                "points": ["Helped new students bond through icebreaker games and adjust to campus life."],
                "note": "Watch International Office emails for upcoming orientation mixers.",
            },
        }
    if "well-being session" in t_lower:
        return {
            "tag": "心理关怀",
            "date": "2026-11-19",
            "title": "PSB 中英双语心理健康工作坊（Well-being Session）",
            "summary": "Student Care 团队于 11 月 19 日举办 1 小时中英双语减压与情绪管理讲座。",
            "points": [
                "通过正念练习与实际案例帮助新生应对留学压力与情绪管理。",
                "在校生如需预约心理咨询，可通过 App“学校 -> 学习与心理支持”提交申请。",
            ],
            "note": "支持英语和中文交流，心理关怀服务面向所有在校生。",
            "en": {
                "tag": "Student Care & Guidance",
                "date": "2026-11-19",
                "title": "Well-being Session – Take a Pause, Take Care!",
                "summary": "One-hour bilingual mindfulness and stress management workshop hosted by PSB Student Care on 19 November.",
                "points": [
                    "Shared practical coping strategies and mindfulness exercises for student life.",
                    "Book confidential counselling anytime via School -> Student Care.",
                ],
                "note": "Counselling support is available in both English and Mandarin.",
            },
        }
    if "midday mic" in t_lower:
        return {
            "tag": "职业分享",
            "date": "2026-11",
            "title": "The Midday Mic：AI 时代的未来职场与理财规划分享",
            "summary": "嘉宾 Ku Swee Yong 结合 AI 对就业市场的影响，分享职业转型与早起储蓄理财建议。",
            "points": ["涵盖职业规划、AI 冲击应对与个人财务韧性等实用话题。"],
            "note": "更多类似校园分享会可在 PSB Events 与 Student Life 关注。",
            "en": {
                "tag": "Student Life",
                "date": "2026-11",
                "title": "The Midday Mic: Future Iffy – Careers & Financial Resilience",
                "summary": "Speaker Ku Swee Yong shared insights on navigating AI career shifts and building early financial resilience.",
                "points": ["Covered career adaptability, AI trends, and smart saving habits for students."],
                "note": "Follow PSB Events & Student Life for future campus talks.",
            },
        }
    if "medical diagnostics" in t_lower:
        return {
            "tag": "行业讲座",
            "date": "2026-11-11",
            "title": "医疗诊断行业讲座：IONM 术中神经监测职业发展路径",
            "summary": "Pulsemed Diagnostics 团队面向健康与生命科学学院学生介绍医疗诊断行业机遇。",
            "points": ["主讲术中神经监测（IONM）在新加坡及全球医疗领域的应用与岗位方向。"],
            "note": "适合健康与生命科学专业同学拓展行业视野。",
            "en": {
                "tag": "Career Services",
                "date": "2026-11-11",
                "title": "Industry Talk – Career Pathway in Medical Diagnostics",
                "summary": "Pulsemed Diagnostics introduced Health & Life Sciences students to intraoperative neuromonitoring (IONM) careers.",
                "points": ["Explored clinical IONM roles across Singapore and global healthcare settings."],
                "note": "Recommended for Health & Life Sciences students exploring clinical careers.",
            },
        }

    # UON 2027 Commencing Student Events
    if "trimester 1 2027" in t_lower or "semester 1 2027" in t_lower:
        term = "2027 Trimester 1（三学期制）" if "trimester 1" in t_lower else "2027 Semester 1（两学期制）"
        if "online welcome" in t_lower:
            return {
                "tag": "线上迎新",
                "date": "2027-01" if "trimester 1" in t_lower else "2027-02",
                "title": f"UON {term} 线上迎新会（Online Welcome Session）",
                "summary": f"面向即将入读 {term} 的新生举办线上欢迎会，介绍校园系统、支持服务与学习资源。",
                "points": ["可点击下方“查看官方原文”在线报名预约参与。", "了解新生入学必备服务与起步指南。"],
                "note": "请核对活动页面显示的澳洲/新加坡时区转换时间。",
            }
        if "getting set up online" in t_lower:
            return {
                "tag": "系统激活",
                "date": "2027 开学前",
                "title": f"UON {term} 线上系统配置指导（Getting Set Up Online）",
                "summary": f"1 小时线上说明会，手把手带新生配置 {term} 所需的 myUni、Canvas 等学校系统。",
                "points": ["适合首次使用 UON 学生门户的新生。", "可在线提问解决账号和系统设置问题。"],
                "note": "请核对活动页面具体日期与新加坡时区对应时间。",
            }
        if "how to library" in t_lower:
            return {
                "tag": "图书馆讲座",
                "date": "2027 开学前",
                "title": f"UON {term}「如何使用图书馆」线上讲座",
                "summary": "介绍如何检索 UON 在线电子书、期刊论文及获取图书馆馆员学术支持。",
                "points": ["帮助新生提前熟悉英文文献检索与作业参考资料查找方法。"],
                "note": "所有 UON 合作课程学生均可使用 UON 在线图书馆资源。",
            }
        if "open foundation" in t_lower:
            return {
                "tag": "预科说明",
                "date": "2027 开学前",
                "title": f"UON {term} 开放预科（Open Foundation）线上说明会",
                "summary": "面向 2027 Semester 1 Open Foundation 预科新生的线上入门指导，介绍学习方法与课程节奏。",
                "points": ["帮助预科新生提前了解大学学习技巧与时间规划安排。"],
                "note": "具体时间与报名方式请点击“查看官方原文”确认。",
            }
        if "smart study" in t_lower:
            return {
                "tag": "学习技巧",
                "date": "2027 开学前",
                "title": f"UON {term} SMART 高效学习方法线上讲座",
                "summary": "帮助新生提前掌握大学时间管理、笔记与学术写作技巧，更快适应新学期节奏。",
                "points": ["覆盖学习计划制定、学术技能与时间管理实用策略。"],
                "note": "推荐新生在正式开课前报名参与。",
            }
    return None


def normalize_date_str(raw: str) -> str:
    """Normalize English/ISO date strings like '18th November, 2026' into 'YYYY-MM-DD'."""
    text = str(raw or "").strip()
    if not text or text in ("长期有效", "Ongoing"):
        return text
    cleaned = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", text, flags=re.I)
    cleaned = re.sub(r"\s+", " ", cleaned.replace(",", " "))
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return text


def extract_article_body(raw_markdown: str, title: str = "", limit: int = 3800) -> str:
    """Strip site navigation menus, popups, and footers to keep only the clean article body."""
    raw_lines = str(raw_markdown or "").splitlines()
    start_idx = 0
    title_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]{4,}", title)[:4]]
    h1_indices = [
        i
        for i, line in enumerate(raw_lines)
        if re.match(r"^(?:\*\s+)?#\s+", line.strip()) or line.strip().lower().startswith("**posted on:**")
    ]
    if h1_indices:
        best = h1_indices[0]
        if title_words:
            for idx in h1_indices:
                low = raw_lines[idx].lower()
                if sum(1 for w in title_words if w in low) >= min(2, len(title_words)):
                    best = idx
                    break
        start_idx = best

    footer_markers = (
        "quick links",
        "follow us",
        "subscribe to our",
        "related news",
        "related articles",
        "you may also like",
        "psb academy pte ltd",
        "back to top",
        "cpe reg",
        "erfp reg",
        "© 20",
    )
    skip_exact = {"* 1", "Scroll Down", "Share this on:", "All items displayed.", "PreviousNext"}
    kept: list[str] = []
    for raw in raw_lines[start_idx:]:
        s = raw.strip()
        if not s or s in skip_exact:
            continue
        if s.startswith(("![", "* [![", "---", "* * *")):
            continue
        if any(noise in s.lower() for noise in ("javascript:void", "close popup", "#close-lightbox", "privacy policy")):
            continue
        if s.startswith("[Home](") and "|" in s:
            continue
        if len(kept) >= 5 and any(m in s.lower() for m in footer_markers):
            break
        kept.append(s)
    return "\n".join(kept)[:limit]


def fallback_article(item: dict[str, object]) -> dict[str, object]:
    """Build a clean fallback APK card for any newly discovered future notice."""
    lines = []
    for raw in str(item.get("content_markdown") or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith(("![", "* [![", "---", "* * *", "#")):
            continue
        if re.match(r"^(\*\s*)?\[[^\]]+\]\([^)]+\)$", s):
            continue
        if any(noise in s.lower() for noise in ("javascript:void", "**posted on:**", "close popup", "back to top", "privacy policy")):
            continue
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s).lstrip("*- ").strip()
        if len(plain) >= 12:
            lines.append(plain)
    summary = (lines[0] if lines else str(item["title"]))[:120]
    points = [line[:140] for line in lines[:3]] or [str(item["title"])]
    default_date = "长期有效" if item.get("is_permanent") else str(item.get("date") or str(item.get("fetched_at") or "")[:10])
    return {
        "tag": str(item.get("official_tag") or item["category"]),
        "date": default_date,
        "title": str(item["title"]),
        "summary": summary,
        "points": points,
        "note": "直接收录自学校官方栏目，请点击下方查看官方原文完整内容。",
    }


def fallback_en_article(item: dict[str, object]) -> dict[str, object]:
    """Build a concise English fallback sub-card from the crawled official English text."""
    lines = []
    for raw in str(item.get("content_markdown") or "").splitlines():
        s = raw.strip()
        if not s or s.startswith(("![", "* [![", "---", "* * *", "#")):
            continue
        if re.match(r"^(\*\s*)?\[[^\]]+\]\([^)]+\)$", s):
            continue
        if any(noise in s.lower() for noise in ("javascript:void", "**posted on:**", "close popup", "back to top", "privacy policy")):
            continue
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s).lstrip("*- ").strip()
        if len(plain) >= 12:
            lines.append(plain)
    title = str(item["title"])
    summary = (lines[0] if lines else title)[:140]
    points = [line[:150] for line in lines[:3]] or [title]
    default_date = "Ongoing" if item.get("is_permanent") else str(item.get("date") or str(item.get("fetched_at") or "")[:10])
    return {
        "tag": str(item.get("official_tag") or ("Campus Life" if int(item["kind"]) == 3 else "Notice Board")),
        "date": default_date,
        "title": title,
        "summary": summary,
        "points": points,
        "note": "Official notice summary. Tap 'Open Official Page' below for full details.",
    }


def parse_llm_json(raw_text: str) -> dict[str, object]:
    """Parse JSON returned by an LLM, stripping optional markdown code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    return parsed if isinstance(parsed, dict) else {}


def resolve_llm_providers() -> list[tuple[str, str, str | None, str]]:
    """Build ordered (name, api_key, base_url, model) translation candidates from env vars."""
    providers: list[tuple[str, str, str | None, str]] = []
    generic_key = (os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()
    if generic_key:
        providers.append(
            (
                "openai",
                generic_key,
                (os.getenv("OPENAI_BASE_URL") or "").strip() or None,
                (os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL") or "gpt-4o-mini").strip(),
            )
        )
    zhipu_key = (os.getenv("ZHIPU_API_KEY") or "").strip()
    if zhipu_key:
        providers.append(
            (
                "zhipu",
                zhipu_key,
                (os.getenv("ZHIPU_BASE_URL") or "https://open.bigmodel.cn/api/paas/v4/").strip(),
                (os.getenv("ZHIPU_MODEL") or "glm-4-flash").strip(),
            )
        )
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if gemini_key:
        providers.append(
            (
                "gemini",
                gemini_key,
                (os.getenv("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai/").strip(),
                (os.getenv("GEMINI_MODEL") or "gemini-3.8-flash").strip(),
            )
        )
    return providers


def maybe_llm_translate(item: dict[str, object], cache: dict[str, dict[str, object]], content_hash: str) -> dict[str, object] | None:
    """Translate and summarize unseen notices using configured OpenAI/Zhipu/Gemini keys."""
    if content_hash in cache:
        return cache[content_hash]
    providers = resolve_llm_providers()
    if not providers:
        return None
    try:
        import openai
    except Exception as exc:
        print(f"[WARN] Optional LLM translation skipped (openai SDK missing): {exc}", file=sys.stderr)
        return None

    body = extract_article_body(str(item.get("content_markdown") or ""), str(item.get("title") or ""), limit=3800)
    known_date = normalize_date_str(str(item.get("date") or ""))
    if not known_date:
        posted = re.search(
            r"Posted\s+on\s*:?\s*\*?\*?\s*(\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]+,?\s+20\d{2})",
            body,
            flags=re.I,
        )
        if posted:
            known_date = normalize_date_str(posted.group(1))

    prompt = (
        "请严格依据下面清洗后的学校官方通知正文，翻译并总结为严格 JSON 对象（同时输出中文版与精简英文版）。\n"
        "重要规则：不要自行猜测或编造日期；如果“已知官网发布日期”非空，date 字段必须原样填写该日期；如果为空且正文未写明确日期，date 填空字符串。\n"
        "字段必须包含："
        "title（中文标题）, date（YYYY-MM-DD 或空字符串）, summary（1-2句中文摘要）, "
        "points（2-3条具体中文要点数组，须来自正文事实）, note（1句中文提醒）, "
        "en_title（英文标题）, en_summary（1-2句英文摘要）, "
        "en_points（2-3条具体英文要点数组，须来自正文事实）, en_note（1句英文提醒）。\n\n"
        f"已知官网发布日期：{known_date or '未知'}\n"
        f"原标题：{item['title']}\n正文：\n{body}"
    )

    for provider_name, api_key, base_url, model in providers:
        try:
            client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=30)
            try:
                resp = client.chat.completions.create(
                    model=model,
                    response_format={"type": "json_object"},
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                )
            except Exception:
                resp = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                )
            parsed = parse_llm_json(resp.choices[0].message.content or "{}")
            if isinstance(parsed.get("points"), list) and parsed.get("title") and parsed.get("summary"):
                parsed["tag"] = str(item.get("official_tag") or item["category"])
                if known_date:
                    resolved_date = known_date
                else:
                    cand = normalize_date_str(str(parsed.get("date") or ""))
                    yr = re.match(r"^(20\d{2})", cand)
                    resolved_date = cand if (yr and yr.group(1) in body) else ""
                parsed["date"] = resolved_date
                if parsed.get("en_title") and parsed.get("en_summary"):
                    en_pts = parsed.get("en_points")
                    parsed["en"] = {
                        "tag": str(item.get("official_tag") or ""),
                        "date": resolved_date,
                        "title": str(parsed["en_title"]),
                        "summary": str(parsed["en_summary"]),
                        "points": [str(p) for p in en_pts] if isinstance(en_pts, list) and en_pts else [str(parsed["en_summary"])],
                        "note": str(parsed.get("en_note") or "Tap below to view the official notice."),
                    }
                cache[content_hash] = parsed
                return parsed
        except Exception as exc:
            print(f"[WARN] {provider_name} translation failed ({model}): {exc}", file=sys.stderr)
    return None


def _resolve_known_key(url: str, title: str) -> str | None:
    """Return matching curated article key for a URL or title, or None."""
    url_norm = url.lower().rstrip("/")
    title_lower = title.lower()
    for needle, mapped in TITLE_OR_URL_MAP:
        if needle.startswith("/"):
            if url_norm.endswith(needle):
                return mapped
        elif needle in url_norm or needle in title_lower:
            return mapped
    return None


def _build_en_block(
    school: str,
    pinned: bool,
    item: dict[str, object],
    zh_meta: dict[str, object],
    en_meta: dict[str, object],
) -> dict[str, object]:
    """Build normalized English display fields for a single APK article."""
    en_base_tag = str(
        en_meta.get("tag")
        or item.get("official_tag")
        or ("Campus Life" if int(item["kind"]) == 3 else ("Student Resources" if int(item["kind"]) == 2 else "Notice Board"))
    )
    if en_base_tag.startswith("Pinned · "):
        en_base_tag = en_base_tag[len("Pinned · ") :]
    en_tag = f"Pinned · {en_base_tag}" if pinned and en_base_tag else en_base_tag
    en_date = str(en_meta.get("date") or zh_meta.get("date") or item.get("date") or str(item.get("fetched_at") or "")[:10])
    if en_date == "长期有效":
        en_date = "Ongoing"
    return {
        "source": "PSB Academy" if school == "PSB" else "UON Singapore",
        "tag": en_tag,
        "date": en_date,
        "title": str(en_meta["title"]),
        "summary": str(en_meta["summary"]),
        "points": [str(p) for p in en_meta["points"]],
        "note": str(en_meta["note"]),
    }


def build_apk_article(item: dict[str, object], cache: dict[str, dict[str, object]], content_hash: str) -> tuple[str, dict[str, object]]:
    """Map one crawled notice into an APK-valid article and return (stable_id, article)."""
    reused = item.get("reused_article")
    if isinstance(reused, dict):
        base_tag = str(reused.get("tag") or item.get("official_tag") or item["category"])
        if base_tag.startswith("置顶 · "):
            base_tag = base_tag[len("置顶 · ") :]
        pinned = bool(item.get("pinned"))
        out = dict(reused)
        out["kind"] = int(item["kind"])
        out["tag"] = f"置顶 · {base_tag}" if pinned else base_tag
        existing_en = out.get("en")
        if isinstance(existing_en, dict) and existing_en.get("title"):
            out["en"] = _build_en_block(str(item["school"]), pinned, item, out, existing_en)
        else:
            known_key = str(out.get("id") or "")
            en_meta = KNOWN_EN_ARTICLES.get(known_key)
            if not en_meta:
                matched_key = _resolve_known_key(str(item.get("url") or ""), str(item.get("title") or ""))
                if matched_key:
                    en_meta = KNOWN_EN_ARTICLES.get(matched_key)
            if not en_meta:
                hl = translate_highlight_or_uon_event(item)
                if hl and isinstance(hl.get("en"), dict):
                    en_meta = hl["en"]
            if not en_meta and str(item.get("content_markdown") or "").strip():
                llm = maybe_llm_translate(item, cache, content_hash)
                if llm and isinstance(llm.get("en"), dict):
                    en_meta = llm["en"]
            out["en"] = _build_en_block(str(item["school"]), pinned, item, out, en_meta or fallback_en_article(item))
        return str(out["id"]), out

    url = str(item["url"])
    title = str(item["title"])
    school = str(item["school"])
    kind = int(item["kind"])
    pinned = bool(item.get("pinned"))

    known_key = _resolve_known_key(url, title)

    if known_key and known_key in KNOWN_ZH_ARTICLES:
        meta = dict(KNOWN_ZH_ARTICLES[known_key])
        stable_id = known_key
        en_meta = KNOWN_EN_ARTICLES.get(known_key)
    else:
        stable_id = make_stable_id(school, kind, url, title)
        meta = translate_highlight_or_uon_event(item) or maybe_llm_translate(item, cache, content_hash) or fallback_article(item)
        en_meta = meta.get("en") if isinstance(meta.get("en"), dict) else None

    if not en_meta:
        en_meta = fallback_en_article(item)

    base_tag = str(meta.get("tag") or item.get("official_tag") or item["category"])
    tag = f"置顶 · {base_tag}" if pinned and not base_tag.startswith("置顶") else base_tag
    article: dict[str, object] = {
        "id": stable_id,
        "school": "psb" if school == "PSB" else "uon",
        "kind": kind,
        "source": "PSB Academy" if school == "PSB" else "UON 新加坡",
        "tag": tag,
        "date": str(meta.get("date") or item.get("date") or str(item.get("fetched_at") or "")[:10]),
        "title": str(meta["title"]),
        "summary": str(meta["summary"]),
        "points": [str(p) for p in meta["points"]],
        "note": str(meta["note"]),
        "url": url,
        "en": _build_en_block(school, pinned, item, meta, en_meta),
    }
    if meta.get("expiry"):
        article["expiry"] = str(meta["expiry"])
    return stable_id, article


def compute_hash(article: dict[str, object], pinned: bool) -> str:
    """Return a short stable hash representing article content + pinned status."""
    payload = json.dumps({"article": article, "pinned": pinned}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def prepare_school_feed(school_dir: Path, cache: dict[str, dict[str, object]]) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Prepare one school's notices with independent diffing and anti-wipe protection."""
    notices = json.loads((school_dir / "notices.json").read_text(encoding="utf-8"))
    status_path = school_dir / "crawl_status.json"
    source_status = (
        json.loads(status_path.read_text(encoding="utf-8")).get("sources", {})
        if status_path.is_file()
        else {}
    )
    state_path = school_dir / "sync_state.json"
    prev_state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {"items": {}}
    prev_items: dict[str, dict[str, object]] = prev_state.get("items", {})

    current_map: dict[str, dict[str, object]] = {}
    for item in notices:
        url = str(item["url"])
        if any(url.rstrip("/") == b.rstrip("/") for b in BUILTIN_URLS):
            continue
        raw_hash = hashlib.sha256(
            f"{item['title']}\n{item.get('content_markdown', '')}".encode("utf-8")
        ).hexdigest()[:12]
        stable_id, article = build_apk_article(item, cache, raw_hash)
        pinned = bool(item.get("pinned"))
        entry_hash = compute_hash(article, pinned)
        current_map[stable_id] = {
            "id": stable_id,
            "school_key": str(item.get("school_key") or school_dir.name),
            "pinned": pinned,
            "is_permanent": bool(item.get("is_permanent")),
            "source_key": str(item.get("source_key") or ""),
            "hash": entry_hash,
            "raw_hash": raw_hash,
            "expires_at": article.get("expiry"),
            "article": article,
        }

    # Anti-deletion guard: keep previous items from any source that failed to fetch this run.
    preserved_ids: list[str] = []
    removed_ids: list[str] = []
    for old_id, old_entry in prev_items.items():
        if old_id in current_map:
            continue
        src_key = str(old_entry.get("source_key") or "")
        if src_key and source_status.get(src_key) is False:
            current_map[old_id] = old_entry
            preserved_ids.append(old_id)
        else:
            removed_ids.append(old_id)

    added_ids = [nid for nid in current_map if nid not in prev_items]
    updated_ids = [
        nid
        for nid, entry in current_map.items()
        if nid in prev_items and prev_items[nid].get("hash") != entry.get("hash")
    ]
    school_items = list(current_map.values())
    (school_dir / "apk_feed.json").write_text(
        json.dumps(school_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    school_diff = {
        "updated_at": now,
        "total": len(school_items),
        "added": added_ids,
        "updated": updated_ids,
        "removed": removed_ids,
        "preserved_on_error": preserved_ids,
    }
    state_path.write_text(
        json.dumps({"last_diff": school_diff, "items": current_map}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return school_items, school_diff


def prepare_synced_feed(notices_dir: Path, school_arg: str | None = None, config_path: Path = BASE_DIR / "sources_config.json") -> dict[str, object]:
    """Prepare per-school feeds and merge active schools into apk_feed_synced.json."""
    load_dotenv(BASE_DIR / ".env")
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    schools_cfg: dict[str, object] = cfg.get("schools") or {}
    if school_arg == "all":
        targets = list(schools_cfg.keys())
    elif school_arg:
        targets = [school_arg]
    else:
        targets = [str(s) for s in (cfg.get("active_schools") or list(schools_cfg.keys()))]

    cache_path = notices_dir / "translation_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}

    state_path = notices_dir / "sync_state.json"
    prev_state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {"items": {}}
    prev_items: dict[str, dict[str, object]] = prev_state.get("items", {})

    merged: dict[str, dict[str, object]] = {}
    per_school_diff: dict[str, object] = {}
    for school_key in targets:
        school_dir = notices_dir / school_key
        if not (school_dir / "notices.json").is_file():
            continue
        school_items, s_diff = prepare_school_feed(school_dir, cache)
        per_school_diff[school_key] = s_diff
        for entry in school_items:
            merged[str(entry["id"])] = entry

    added_ids = [nid for nid in merged if nid not in prev_items]
    updated_ids = [
        nid
        for nid, entry in merged.items()
        if nid in prev_items and prev_items[nid].get("hash") != entry.get("hash")
    ]
    removed_ids = [nid for nid in prev_items if nid not in merged]

    pinned_entries = [e for e in merged.values() if e.get("pinned")]
    normal_entries = sorted(
        [e for e in merged.values() if not e.get("pinned") and not e.get("is_permanent")],
        key=lambda e: str(e["article"].get("date") or ""),
        reverse=True,
    )
    permanent_entries = sorted(
        [e for e in merged.values() if not e.get("pinned") and e.get("is_permanent")],
        key=lambda e: (int(e["article"].get("kind") or 1), str(e.get("school_key") or ""), str(e["article"].get("title") or "")),
    )

    ordered: list[dict[str, object]] = []
    for idx, entry in enumerate(pinned_entries, start=1):
        ordered.append({**entry, "sort_order": idx})
    for idx, entry in enumerate(normal_entries, start=100):
        ordered.append({**entry, "sort_order": idx})
    for idx, entry in enumerate(permanent_entries, start=max(200, 100 + len(normal_entries))):
        ordered.append({**entry, "sort_order": idx})

    (notices_dir / "apk_feed_synced.json").write_text(
        json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    diff_report = {
        "updated_at": now,
        "schools": targets,
        "total": len(ordered),
        "pinned": len(pinned_entries),
        "added": added_ids,
        "updated": updated_ids,
        "removed": removed_ids,
        "per_school": per_school_diff,
    }
    state_path.write_text(
        json.dumps({"last_diff": diff_report, "items": {e["id"]: e for e in ordered}}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    return diff_report


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="按学校目录整理中文通知卡片并合并同步清单。")
    parser.add_argument("--dir", type=Path, default=NOTICES_DIR, help="通知数据根目录（默认 crawled_notices）。")
    parser.add_argument("--school", default=None, help="指定学校（如 uon、psb 或 all；留空则按 active_schools）。")
    return parser.parse_args()


def main() -> int:
    """Run feed preparation and print diff summary."""
    configure_stdio()
    args = parse_args()
    diff = prepare_synced_feed(args.dir, school_arg=args.school)
    print(
        f"[OK] Prepared {diff['total']} APK notices for {diff['schools']} ({diff['pinned']} pinned) | "
        f"+{len(diff['added'])} added, ~{len(diff['updated'])} updated, -{len(diff['removed'])} removed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
