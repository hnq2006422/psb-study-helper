'use strict'
const NEWS_SCHOOLS = {
  psb: {
    id: 'psb',
    name: 'PSB 官网',
    sub: 'PSB Academy',
    filters: ['全部', '官方公告板', '学生资源', '校园生活']
  },
  uon: {
    id: 'uon',
    name: 'UON 官网',
    sub: '纽卡斯尔大学新加坡',
    filters: ['全部', '日程与校历', '学业与办事', '校园生活']
  }
}

const guides=[
  {
    "id": "move-faq",
    "school": "psb",
    "kind": 1,
    "public": true,
    "source": "PSB Academy",
    "tag": "常见问题",
    "date": "2026-09-29",
    "title": "2027 年搬迁后，去哪上课？",
    "summary": "2027 年起，课程将分批迁至新校区。部分课程仍在 The Cathay 上课，请以个人课表为准。",
    "points": [
      "工程、技术、媒体及传播相关课程主要安排在 16 Tai Seng Street。",
      "健康与生命科学课程主要安排在 29 Tai Seng Street。",
      "商科、管理和预科课程安排在 SingPost Centre。"
    ],
    "note": "两个 Tai Seng 校区预计于 2027 年第一季度末准备就绪，仍待监管批准。个人课程的搬迁日期以学校另行通知为准。",
    "url": "https://www.psb-academy.edu.sg/new-campuses-faq%E2%80%AF",
    "en": {
      "source": "PSB Academy",
      "tag": "Campus Move FAQ",
      "date": "2026-09-29",
      "title": "Where Will Classes Move Starting in 2027?",
      "summary": "From 2027, programmes will transition in phases to the new campuses. Some modules remain at The Cathay — always check your personal timetable.",
      "points": [
        "Engineering, technology, media, and communications programmes move primarily to 16 Tai Seng Street.",
        "Health and life sciences programmes are primarily hosted at 29 Tai Seng Street.",
        "Business, management, and foundation programmes will be anchored at SingPost Centre."
      ],
      "note": "The two Tai Seng campuses are targeted for completion by end-Q1 2027, subject to regulatory approvals. Refer to official notices for your cohort schedule."
    }
  },
  {
    "id": "move-plan",
    "school": "psb",
    "kind": 1,
    "public": true,
    "source": "PSB Academy",
    "tag": "搬迁计划",
    "date": "2026-08-04",
    "title": "PSB 公布三座新校区建设计划",
    "summary": "学校计划在大成和巴耶利峇增设三座校区，预计于 2027 年上半年陆续启用，仍待审批。",
    "points": [
      "大成（Tai Seng）将增设两个校区，新总部设在 29 Tai Seng Street。",
      "巴耶利峇（Paya Lebar）的 SingPost Centre 将设商科与管理校区。",
      "新增空间包括护理实训室、网络安全模拟实验室和无人机测试区，校园总面积预计增加约 60%。"
    ],
    "note": "这是学校公布的整体规划。各专业的上课地点可参考新校区常见问题，最终请以个人课表为准。",
    "url": "https://www.psb-academy.edu.sg/virtual-notice-board/newsroom/psb-academy-launches-multi-campus-learning-ecosystem-with-specialised-campuses",
    "en": {
      "source": "PSB Academy",
      "tag": "Expansion Plan",
      "date": "2026-08-04",
      "title": "PSB Unveils Multi-Campus Ecosystem with Three New Sites",
      "summary": "PSB Academy will launch three specialised campuses across Tai Seng and Paya Lebar from 1H 2027, pending regulatory approvals.",
      "points": [
        "Two campuses in Tai Seng, including a new flagship headquarters at 29 Tai Seng Street.",
        "A Business & Management campus at SingPost Centre in Paya Lebar.",
        "Adds nursing skills labs, cyber security ranges, and drone testing zones, expanding total campus space by around 60%."
      ],
      "note": "Check the Campus Move FAQ and your individual timetable to confirm your classroom location."
    }
  }
]
const publicCount=guides.length
let feedQuery='',feedKind=0,feedSchool=''

function articleSchool(g){
 if(g.school==='uon'||String(g.source||'').toUpperCase().includes('UON'))return 'uon'
 try{if(new URL(g.url).origin==='https://www.newcastle.edu.au')return 'uon'}catch{}
 return 'psb'
}
function currentSchool(){
 const picked=feedSchool||userPrefs().newsSchool||'psb'
 return NEWS_SCHOOLS[picked]?picked:'psb'
}
function currentSchoolConfig(sch=currentSchool()){
 return NEWS_SCHOOLS[sch]||NEWS_SCHOOLS.psb
}
function schoolView(sch=currentSchool()){
 const base=currentSchoolConfig(sch)
 return (isEn()&&EN_DATA.newsSchools[sch])?EN_DATA.newsSchools[sch]:base
}
function articleView(g){
 if(!g||!isEn()||!g.en||!g.en.title)return g
 return {
  ...g,
  title:g.en.title,
  summary:g.en.summary||g.summary,
  points:(Array.isArray(g.en.points)&&g.en.points.length)?g.en.points:g.points,
  note:g.en.note||g.note,
  tag:g.en.tag||g.tag,
  source:g.en.source||g.source,
  date:g.en.date||g.date
 }
}
function schoolSectionName(g){
 const sch=articleSchool(g)
 return schoolView(sch).filters[g.kind]||L('学校通知','Notice')
}
function topicDisplayLabel(sch,canonKey){
 const base=currentSchoolConfig(sch).filters
 const idx=base.indexOf(canonKey)
 return idx>0?(schoolView(sch).filters[idx]||canonKey):canonKey
}
function selectedTopics(sch=currentSchool()){
 const list=currentSchoolConfig(sch).filters.slice(1)
 const saved=userPrefs().newsTopicsBySchool?.[sch]
 const chosen=list.filter(n=>saved?.includes(n))
 return chosen.length?chosen:list
}
function newsHead(page){
 if(page===2)return '<div class="news-actions">'+btn('feed:sources',icon('Info',16)+L('来源说明','Sources'))+
  btn('topic:edit',icon('FilePenLine',16)+L('编辑栏目','Sections'),'edit-link')+'</div>'

 return ''
}

function showSources(){
 sheet(L('资讯来源说明','Notice Sources'),'<div class="source-group"><h3>'+icon('University',20)+L('双校官网直接同步','Synced from Official School Websites')+'</h3><p>'+L('资讯页按学校官网分为「PSB 官网」（官方公告板、学生资源、校园生活 3 大官方板块）与「UON 官网（仅新加坡校区）」（日程与校历、学业与办事、校园生活 3 大官方板块），栏目直接照抄官网原有板块结构。','News is grouped into PSB Official (Notice Board, Resources, Campus Life) and UON Official SG (Dates & Cal, Study & Forms, Campus Life), matching each school website\'s original sections.')+'</p></div>'+
 '<p class="source-note">'+L('两条校区搬迁公告内置在应用中，其余通知与常驻指南由云端定时同步。请点击文章底部“查看官方原文”确认最新详情。','Two campus relocation guides are built in; all other notices and permanent resources sync automatically from cloud. Tap "Open Official Page" inside any article for complete details.')+'</p>'+btn('close',L('知道了','Got it'),'action'))
}
const NEW_WINDOW_MS=3*86400000
function addedTimeMs(g){
 const raw=String(g&&g.addedAt||'').trim()
 if(!raw)return 0
 const normalized=/^\d{4}-\d{2}-\d{2}$/.test(raw)?raw+'T00:00:00+08:00':raw
 const ms=Date.parse(normalized)
 return Number.isFinite(ms)?ms:0
}
function isRecentNew(g){
 const ts=addedTimeMs(g)
 if(!ts)return false
 const age=Date.now()-ts
 return age>=-3600000&&age<NEW_WINDOW_MS
}
function tags(g){
 const v=articleView(g)
 const newBadge=isRecentNew(g)?'<span class="guide-new">'+L('近3天新增','NEW')+'</span>':''
 return '<span class="guide-meta">'+newBadge+'<span class="guide-tag">'+schoolSectionName(g)+'</span><span class="guide-key">'+v.tag+'</span><small>'+(v.date||'')+'</small></span>'
}
function guideLink(g,detail=false){
 const v=articleView(g)
 return btn('feed:open'+guides.indexOf(g),detail?icon('ExternalLink',18)+L('查看官方原文','Open Official Page'):L('官方原文','Official')+icon('ArrowUpRight',15),detail?'guide-direct':'guide-source','aria-label="'+L('查看官方原文','Open Official Page')+' · '+v.title+'"')
}
function availableGuides(){
 const today=new Date(Date.now()+8*3600000).toISOString().slice(0,10)
 return guides.filter(g=>(!g.expiry||today<=g.expiry))
}
function isHidden(g){return userPrefs().newsHidden?.includes(g.id)}
function newsResults(){
 return availableGuides().filter(g=>!isHidden(g)).map(g=>{
  const v=articleView(g),sch=articleSchool(g)
  const keywords=[schoolView(sch).name,currentSchoolConfig(sch).name,schoolSectionName(g),currentSchoolConfig(sch).filters[g.kind]||'',g.tag,v.tag,g.title,v.title,...g.points,...v.points].join(' ')
  return ['article:'+guides.indexOf(g),'Newspaper',v.title,v.source,v.summary,keywords]
 })
}
function feedCards(){
 const sch=currentSchool()
 const schCfg=currentSchoolConfig(sch)
 const schView=schoolView(sch)
 const q=norm(feedQuery)
 const selected=selectedTopics(sch)
 const items=availableGuides().filter(g=>{
  if(articleSchool(g)!==sch)return false
  const sec=schCfg.filters[g.kind]
  const matchKind=feedKind?g.kind===feedKind:selected.includes(sec)
  const v=articleView(g)
  return matchKind&&norm([schCfg.name,schView.name,sec,schView.filters[g.kind]||'',g.title,v.title,g.summary,v.summary,g.tag,v.tag,g.source,g.note,v.note,...g.points,...v.points].join(' ')).includes(q)
 })
 items.sort((a,b)=>{
  const na=isRecentNew(a),nb=isRecentNew(b)
  if(na!==nb)return Number(nb)-Number(na)
  if(na)return addedTimeMs(b)-addedTimeMs(a)
  return 0
 })
 const hidden=items.filter(isHidden)
 const cards=items.filter(g=>!isHidden(g)).map(g=>{
  const i=guides.indexOf(g),v=articleView(g)
  return '<article class="guide-card" data-sch="'+articleSchool(g)+'" data-new="'+(isRecentNew(g)?'1':'0')+'">'+btn('feed:read'+i,
   '<span class="guide-copy">'+tags(g)+'<b>'+v.title+'</b><span class="guide-summary">'+v.summary+'</span></span>','guide-read')+
   '<div class="guide-foot"><span>'+icon('University',16)+v.source+'</span>'+(g.public?btn('feed:hide'+i,L('隐藏','Hide'),'hide-post','aria-label="'+L('隐藏','Hide')+' · '+v.title+'"'):'')+guideLink(g)+'</div></article>'
 }).join('')
 const restore=hidden.length?btn('feed:restore',L('管理已隐藏公告（'+hidden.length+'）','Hidden notices ('+hidden.length+')'),'topic-count'):''
 const heading='<div class="feed-summary">'+(!feedKind?btn('topic:edit',schView.name+L(' · 已选 '+selected.length+' 栏',' · '+selected.length+' sections')+icon('ChevronRight',15),'topic-count'):'')+restore+'</div>'
 const empty='<div class="waiting">'+icon('Newspaper',30)+'<p>'+(q?L('没有匹配的资讯','No matching notices'):hidden.length?L('本栏公告已隐藏','All notices in this section are hidden'):L('暂无该栏目资讯','No notices in this section yet'))+'</p>'+(q?btn('feed:clear',L('清空搜索','Clear search'),'choose'):'')+'</div>'
 return heading+newsStatus()+(cards||(newsLoadStatus?'':empty))
}
function manageHidden(){
 const rows=guides.map((g,i)=>isHidden(g)?btn('feed:undo'+i,'<span>'+articleView(g).title+'</span><b>'+L('恢复','Restore')+'</b>','restore-post'):'').join('')
 sheet(L('已隐藏的公告','Hidden Notices'),rows+btn('close',L('完成','Done'),'action'))
}
function feedAction(id){
 if(id==='sources')return showSources()
 if(id==='retry')return refreshSchoolNews(true)
 if(id==='restore')return manageHidden()
 if(id.startsWith('school-')){
  const nextSchool=id.slice(7)
  if(!NEWS_SCHOOLS[nextSchool]||nextSchool===currentSchool())return
  feedSchool=nextSchool
  feedKind=0
  positions[2]=0
  if(current().page===2)current().scroll=0
  savePrefs({newsSchool:nextSchool})
  render()
  return
 }
 if(id.startsWith('hide')||id.startsWith('undo')){
  const g=guides[Number(id.slice(4))]
  const hiding=id.startsWith('hide')
  if(!g?.public)return
  const hidden=(userPrefs().newsHidden||[]).filter(key=>key!==g.id)
  if(hiding)hidden.push(g.id)
  if(!savePrefs({newsHidden:hidden}))return
  if(!hiding)goBack()
  showMatches()
  toast(hiding?L('已隐藏，可在「管理已隐藏公告」中恢复','Hidden. Restore anytime under Hidden Notices'):L('已恢复公告','Notice restored'))
  return
 }
 if(id.startsWith('read'))return push('article:'+id.slice(4))
 if(id.startsWith('open')){const g=current().article||guides[Number(id.slice(4))];if(g)Phone.open(g.url);return}
 if(id==='clear'){feedQuery='';byId('guide-query').value='';showMatches();byId('guide-query').focus();return}
 if(id.startsWith('kind')){
  feedKind=Number(id.slice(4))
  document.querySelectorAll('.feed-chips button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===feedKind)))
  document.querySelector('main').scrollTop=0
  showMatches()
 }
}
function resetFeed(){
 feedKind=0
 feedQuery=''
 positions[2]=0
 if(current().page===2)current().scroll=0
}
function news(){
 const sch=currentSchool()
 const schView=schoolView(sch)
 const switchBtns=['psb','uon'].map(k=>{
   const item=schoolView(k)
   return btn('feed:school-'+k,'<span>'+item.name+'</span><small>'+item.sub+'</small>','','role="tab" aria-selected="'+(k===sch)+'"')
  }).join('')
 const chips='<div class="feed-chips'+(schView.filters.length===4?' cols-4':'')+'" role="group" aria-label="'+schView.name+L('官网栏目',' sections')+'">'+schView.filters.map((name,i)=>
  btn('feed:kind'+i,name,'','aria-pressed="'+(i===feedKind)+'"')).join('')+'</div>'
 return '<div class="school-switch" role="tablist" aria-label="'+L('选择学校官网','Select School')+'">'+switchBtns+'</div>'+
  '<div class="guide-search search">'+icon('Search',19)+'<input id="guide-query" placeholder="'+L('搜索 '+schView.name+' 标题、栏目或关键词','Search '+schView.name+' notices & keywords')+'" aria-label="'+L('搜索资讯','Search news')+'" value="'+escapeHTML(feedQuery)+'">'+btn('feed:clear',icon('CircleX',17),'clear','aria-label="'+L('清空搜索','Clear search')+'"'+(feedQuery?'':' hidden'))+'</div>'+chips+
  '<div id="guide-list" aria-live="polite">'+feedCards()+'</div>'
}
function guideDetail(g){
 const v=articleView(g)
 return '<article class="guide-card guide-detail">'+tags(g)+'<h2>'+v.title+'</h2>'+
 '<p class="agency">'+L('信息来源　','Source  ')+v.source+'</p>'+
 '<div class="detail-row"><h3>'+L('中文摘要','Summary')+'</h3><p>'+v.summary+'</p></div>'+
 '<div class="detail-row"><h3>'+L('核心要点','Key Points')+'</h3><ul>'+v.points.map(point=>'<li>'+point+'</li>').join('')+'</ul></div>'+
 '<div class="detail-row note"><h3>'+L('说明','Note')+'</h3><p>'+v.note+'</p></div></article>'+guideLink(g,true)
}
function showMatches(){
 byId('guide-list').innerHTML=feedCards()
 document.querySelector('.guide-search .clear').hidden=!feedQuery
}
document.addEventListener('input',e=>{
 if(e.target.id==='guide-query'){feedQuery=e.target.value;showMatches()}
})

let draftTopics=[]
function topicRows(list){
 const sch=currentSchool()
 const icons=['Bell','BookOpen','BriefcaseBusiness','CalendarDays','FileCheck']
 return '<div class="topic-list">'+list.map((name,i)=>
  btn('topic:pick'+i,icon(icons[i]||'Bell',20)+'<b>'+topicDisplayLabel(sch,name)+'</b><span>'+icon('Check',15)+'</span>','pick','aria-pressed="'+draftTopics.includes(name)+'"')).join('')+'</div>'
}
function updateTopicEditor(){
 const list=currentSchoolConfig().filters.slice(1)
 const count=draftTopics.length
 const save=byId('save-choice')
 save.disabled=!count
 save.textContent=count?L('保存选择（'+count+' 栏）','Save ('+count+' selected)'):L('请至少选择一个栏目','Pick at least 1 section')
 document.querySelectorAll('.topic-list .pick').forEach((button,i)=>{
  button.setAttribute('aria-pressed',String(draftTopics.includes(list[i])))
 })
 byId('select-everything').disabled=count===list.length
}
function editTopics(){
 const sch=currentSchool()
 const schCfg=currentSchoolConfig(sch)
 const schView=schoolView(sch)
 draftTopics=[...selectedTopics(sch)]
 sheet(L('编辑 '+schView.name+' 栏目','Edit '+schView.name+' Sections'),'<p>'+L('选择「全部」中默认展示的官网栏目，偏好自动保存在本机。','Choose sections shown under "All". Preferences are saved locally on this device.')+'</p>'+
  '<div class="topic-head">'+schView.name+L(' 官网栏目',' Sections')+btn('topic:all',L('全选','Select All'),'','id="select-everything"')+'</div>'+
  topicRows(schCfg.filters.slice(1))+
  '<div class="topic-buttons">'+btn('close',L('取消','Cancel'),'cancel')+btn('topic:save',L('保存选择','Save'),'action','id="save-choice"')+'</div>')
 updateTopicEditor()
}
function topicAction(id){
 const sch=currentSchool()
 const list=currentSchoolConfig(sch).filters.slice(1)
 if(id==='edit')return editTopics()
 if(id==='all'){draftTopics=[...list];updateTopicEditor();return}
 if(id.startsWith('pick')){
  const topic=list[Number(id.slice(4))]
  const add=!draftTopics.includes(topic)
  draftTopics=add?[...draftTopics,topic]:draftTopics.filter(n=>n!==topic)
  updateTopicEditor()
  return
 }
 if(id==='save'){
  if(!draftTopics.length)return toast(L('请至少选择一个栏目','Please pick at least 1 section'))
  const bySchool={...(userPrefs().newsTopicsBySchool||{}),[sch]:list.filter(n=>draftTopics.includes(n))}
  if(!savePrefs({newsTopicsBySchool:bySchool}))return
  goBack()
  if(current().page!==2)remember()
  resetFeed()
  render()
  toast(L('已保存 '+draftTopics.length+' 个栏目','Saved '+draftTopics.length+' sections'))
 }
}
