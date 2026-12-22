'use strict'

const APP_VERSION='0.4.10'
const APP_VERSION_CODE=22
const LATEST_APK_URL='https://rgkjdnyvkpcrylaqfjgl.supabase.co/storage/v1/object/public/releases/PSB-Assistant-latest.apk'
const GITHUB_URL='https://github.com/hnq2006422/psb-study-helper'
const DOWNLOAD_PAGE_URL='https://hnq2006422.github.io/psb-study-helper/'
const isEn=()=>typeof state!=='undefined'&&state.lang==='en'
const L=(zh,en)=>isEn()?en:zh

const EN_DATA={
 appTitle:'PSB Helper',
 appSubtitle:'Version '+APP_VERSION,
 tabs:['Home','School','News','Me'],
 groups:['Study','Forms & Fees','Support'],
 names:['Food','Housing','Guides'],
 categories:['Student Pass','Banking','Mobile','Government','Healthcare'],
 months:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],
 weekdays:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],
 notices:{
  '重要通知':'Important Notices',
  '学校通知':'School Notices',
  '选课安排':'Course Enrolment',
  '考试安排':'Exam Schedule',
  '校园活动':'Campus Events',
  '就业发展':'Career & Internships'
 },
 settings:{
  favs:'My Favorites',
  notices:'Notifications',
  dark:'Dark Mode',
  lang:'Language',
  cache:'Clear Cache',
  share:'Share App',
  updates:'Check Updates',
  privacy:'Privacy Policy',
  about:'About'
 },
 newsSchools:{
  psb:{id:'psb',name:'PSB Official',sub:'PSB Academy',filters:['All','Notice Board','Resources','Campus Life']},
  uon:{id:'uon',name:'UON Official',sub:'UON Singapore',filters:['All','Dates & Cal','Study & Forms','Campus Life']}
 },
 schoolDetail:{
  term:'Find full-term timetables by course and intake',
  calendar:'Check term dates, breaks, and exam weeks',
  hub:'Enrol in courses, view results, and transcripts',
  uni:'Access university systems and study resources',
  ps:'Manage student admin requests and fee receipts',
  lib:'Search e-books, journals, and academic papers',
  forms:'Leave, absence, resits, and official letter requests',
  appeal:'Assignment extensions, adverse circumstances, and appeals',
  pay:'Check supported payment channels and instructions',
  ask:'Browse FAQs and contact the university support team',
  contact:'Check campus phone numbers and counter hours',
  campus:'Find campus locations, blocks, and transit routes',
  care:'Explore learning support and book counselling sessions',
  ori:'Activate your account and view orientation guides'
 },
 records:{
  today:['Timetable','PSB','Check today or tomorrow classes and rooms','课表 教室 timetable schedule'],
  canvas:['Canvas','UON','Course materials, assignments, and learning hub','网课 课件 作业'],
  mail:['NUmail','UON','Read and send university emails','student email outlook 邮箱 学生邮箱'],
  'app:attendance':['Attendance','Qwickly','Open Qwickly Attendance for class check-in','签到 打卡 考勤 check in'],
  term:['Term Timetable','PSB · UON','Find full-term schedules by course and cohort','课表 下载 timetable schedule'],
  calendar:['SG Calendar','UON','Check annual academic calendar by term code','校历 学期 trimester semester'],
  hub:['myHub','UON','Enrolment, grades, and academic records','选课 成绩 成绩单 grade'],
  uni:['myUni Portal','UON','Access university portals and study resources','门户 系统 my university'],
  ps:['Student Portal','PSB','PSB personal admin services and receipts','个人服务 缴费 回执 portal'],
  forms:['Forms & Admin','PSB','Updates, leave, absence, resits, and official letters','请假 补考 在读证明 表格'],
  appeal:['Appeals & Special','UON','Grade reviews, extensions, and adverse circumstances','申诉 延期 缺考 复核'],
  pay:['Tuition Payment','PSB','View official PSB tuition payment options','学费 支付 缴费 payment'],
  ask:['AskUON Support','UON','Frequently asked questions and support desk','咨询 问答 客服'],
  contact:['Contact & Hours','PSB','Phone numbers, counters, and service hours','联系 办公时间 电话'],
  campus:['Campus Maps','PSB','Campus addresses and public transport routes','校区 地址 交通'],
  care:['Care & Counselling','PSB','Academic accommodations and counselling bookings','心理 咨询 预约'],
  ori:['Orientation Guide','UON','New student activation, handbook, and enrolment','新生 入学 激活 手册'],
  access:['PSBAccess Guide','PSB','Official student app guide and technical support','应用 使用指引'],
  res:['Student Resources','PSB','Learning resource centres and student policies','学生资源 政策'],
  lib:['UON Library','UON','Collections, e-resources, and research support','图书馆 论文 文献 library'],
  sys:['System Guides','UON','How-to guides for university IT systems','系统 说明'],
  email:['Email Setup','UON','Set up NUmail on your devices','邮箱 设置 numail'],
  prop:['PropertyGuru','','Browse Singapore rental apartments and rooms','租房 房源'],
  nine:['99.co','','Search condos and residential rentals','租房 公寓'],
  car:['Carousell','','Find room rentals and shared flats','合租 租房'],
  sg:['PSB Housing Info','PSB','Official accommodation options and arrival guide','宿舍 住宿'],
  cea:['CEA Agent Check','','Verify licensed property agents by phone number','中介 核实 防骗'],
  ica:['ICA Student Pass','','Student Pass rules for private education institutions','签证 准证 stp'],
  int:['PSB Int\'l Guide','PSB','Student Pass and arrival checklist','国际学生 准证'],
  dbs:['DBS Bank','','Account opening guide for students','星展银行 开户'],
  ocbc:['OCBC Bank','','How new arrivals can open an OCBC account','华侨银行 开户'],
  uob:['UOB Bank','','Student account options and requirements','大华银行 开户'],
  simba:['SIMBA','','Mobile SIM plans and data packages','电话卡 手机卡'],
  singtel:['Singtel','','Postpaid and prepaid mobile plans','电话卡 套餐'],
  star:['StarHub','','Prepaid SIM and mobile services','预付卡 电话卡'],
  m1:['M1','','Mobile data and student phone plans','手机 套餐'],
  singpass:['Singpass','','Singapore digital identity platform','政府 数字身份'],
  ins:['Student Insurance','PSB','Medical coverage, clinics, and claims guide','医保 保险 报销'],
  moh:['Healthcare Finder','','MOH directory of Singapore clinics and hospitals','医院 诊所 看病'],
  'cat:0':['Student Pass','','ICA Student Pass, PSB Int\'l Guide, Forms & Admin','准证 签证'],
  'cat:1':['Banking','','DBS Bank, OCBC Bank, UOB Bank','银行 开户'],
  'cat:2':['Mobile','','SIMBA, Singtel, StarHub, M1','手机 通信 电话卡'],
  'cat:3':['Government','','Singpass','政府 身份'],
  'cat:4':['Healthcare','','Student Insurance, Healthcare Finder','医疗 医院 诊所'],
  'life:0':['Food','','Dining guides and nearby restaurants','美食 餐厅'],
  'life:1':['Housing','','Rental platforms and agent verification','租房 住宿'],
  'life:2':['Guides','','Student Pass, banking, mobile, and healthcare','留学办事 指南']
 },
 foods:{
  'food-killiney-ms':{
   name:'Killiney Kopitiam (Marina Square)',
   category:'Cafe & Snacks',
   reason:'Right in B1 of the same mall as PSB — super convenient for kaya toast and kopi before 8:30 AM lectures.',
   menu:'Charcoal Kaya Butter Toast set, soft-boiled eggs, Kopi/Teh, Laksa, Curry Chicken, Mee Siam',
   source:'Marina Square Directory & Killiney Official Menu'
  },
  'food-gourmet-paradise-ms':{
   name:'Gourmet Paradise Food Court (Marina Square)',
   category:'Local Food',
   reason:'Air-conditioned food court downstairs from campus with plenty of stalls for a quick lunch break.',
   menu:'Chinese noodles, economical cai fan, chicken rice, and local beverage stalls',
   source:'Marina Square Merchant Directory'
  },
  'food-dianxiaoer-ms':{
   name:'Dian Xiao Er (Marina Square)',
   category:'Chinese Cuisine',
   reason:'Popular Chinese restaurant 2 minutes on foot from classrooms, great for group lunches with comforting homestyle flavours.',
   menu:'Signature Herbal Roast Duck (Angelica/Ten-Wonder), Homemade Tofu, Assam Grouper, wok dishes',
   source:'Dian Xiao Er Official Menu & Marina Square Directory'
  },
  'food-putien-ms':{
   name:'PUTIEN (Marina Square)',
   category:'Chinese Cuisine',
   reason:'Reliable Fujian restaurant with consistent quality, ideal for project team meals or hosting visiting family.',
   menu:'100-Second Stewed Yellow Croaker, Stir-fried Heng Hwa Bee Hoon, Fujian Seafood Lor Mee, Fried Yam',
   source:'PUTIEN Official Menu & Marina Square Directory'
  },
  'food-astons-ms':{
   name:'ASTONS Steak & Salad (Marina Square)',
   category:'Western & Grill',
   reason:'On the same Main Wing level with unlimited access to the 60+ item salad, soup, and dessert bar when ordering a main.',
   menu:'Chargrilled Chicken, Sirloin/Ribeye Steak, seafood mains with Supreme Salad Bar',
   source:'Marina Square Directory & ASTONS Official Website'
  }
 }
}

function localizeRecord(rec){
 if(!rec||!isEn())return rec
 const hit=EN_DATA.records[rec[0]]
 if(!hit)return rec
 const zhAliases=[rec[2]||'',rec[5]||''].filter(Boolean).join(' ')
 return [rec[0],rec[1],hit[0],hit[1],hit[2],(hit[3]||'')+' '+zhAliases]
}
function localizeFood(f){
 if(!f||!isEn())return f
 const hit=EN_DATA.foods[f.id]
 return hit?{...f,...hit}:f
}
function localizeNoticeLabel(key){
 return isEn()?(EN_DATA.notices[key]||key):key
}
