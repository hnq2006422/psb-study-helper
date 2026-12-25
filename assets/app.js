'use strict'
const app = document.getElementById('app')
const tabs = [['House','首页'],['University','学校'],['Newspaper','资讯'],['UserRound','我的']]
const names = ['美食','租房','留学办事']
const filters = ['全部通知','学校通知','选课安排','考试安排','校园活动','就业发展']
const categories = ['学生准证','银行开户','手机通信','政府服务','医疗服务']
const choices = ['重要通知',...filters.slice(1)]
const state = {dark:false,lang:'zh',favs:[],likes:[],foods:[],tasks:{},notices:['重要通知'],...JSON.parse(Phone.read())}
// Carry forward local preferences from previous versions without loading a session.
if(!state.newsPrefs){
 const previous=Object.values(state.memberPrefs||{})
 const preferred=state.guestNewsPrefs||(previous.length===1?previous[0]:{})
 state.newsPrefs={newsTopics:preferred.newsTopics??state.newsTopics,newsHidden:preferred.newsHidden??state.newsHidden}
}
let stack = [{page:0}], positions=[0,0,0,0], order=0, photoData='', busy=false, timer, navAnim=''
const current = () => stack[stack.length-1]
const byId = id => document.getElementById(id)
const escapeHTML = value => String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
function icon(key,size=21) {
 const shape=ICONS[key].map(([el,props])=>'<'+el+' '+Object.entries(props).map(([k,v])=>k+'="'+v+'"').join(' ')+'/>').join('')
 return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85">'+shape+'</svg>'
}
function btn(action,body,cls='',attr=''){
 return '<button type="button" class="'+cls+'" data-act="'+escapeHTML(action)+'" '+attr+'>'+body+'</button>'
}
function toast(text){
 clearTimeout(timer)
 byId('feedback').textContent=text
 timer=setTimeout(()=>byId('feedback').textContent='',2000)
}
const DIAG_KEY='psb_diag_v1'
function readDiag(){
 try{const a=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');return Array.isArray(a)?a:[]}catch{return []}
}
function recordDiag(tag,detail){
 try{
  const clean=String(detail||'').replace(/https?:\/\/[^\s?#]+\?[^\s]*/g,'[url]').replace(/\s+/g,' ').trim().slice(0,140)
  const d=new Date(),ts=String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')
  const list=readDiag()
  list.push('['+ts+'] '+String(tag||'err')+': '+(clean||'unknown'))
  localStorage.setItem(DIAG_KEY,JSON.stringify(list.slice(-15)))
 }catch{}
}
window.recordDiag=recordDiag
window.addEventListener('error',e=>recordDiag('js',e.message||(e.target&&e.target.tagName)||'runtime'))
window.addEventListener('unhandledrejection',e=>recordDiag('promise',(e.reason&&(e.reason.message||e.reason))||'rejected'))
function buildDiagReport(){
 const logs=readDiag()
 const syncTime=window.newsSyncMeta&&window.newsSyncMeta.lastCheckedAt?formatSyncTime(window.newsSyncMeta.lastCheckedAt):'none'
 const lines=[
  'PSB 助手诊断信息 / Diagnostics',
  '版本: V'+APP_VERSION+' (code '+APP_VERSION_CODE+')',
  '语言/主题: '+(isEn()?'en':'zh')+' / '+(state.dark?'dark':'light'),
  '屏幕: '+window.innerWidth+'x'+window.innerHeight,
  '时间: '+new Date().toISOString().slice(0,16).replace('T',' ')+' UTC',
  '资讯状态: '+(newsLoadStatus||'ok')+' | 上次同步: '+syncTime+' | 条数: '+guides.length,
  '更新状态: '+(releaseLoadStatus||'idle'),
  '最近异常 ('+logs.length+'):',
  ...(logs.length?logs.map(l=>'- '+l):['- 无 / None'])
 ]
 return lines.join('\n')
}
function persist(update){
 const next={...state,...update}
 try{
  if(Phone.save(JSON.stringify(next),next.dark)){
   Object.assign(state,next)
   return true
  }
 }catch(e){}
 toast(L('保存失败，请检查手机存储空间','Save failed. Please check device storage'))
 return false
}
const systems=[
 ['today','CalendarDays','课表查询','PSB','查看今天或明天的上课时间和教室','上课 教室 时间 timetable schedule'],
 ['canvas','BookOpen','Canvas','UON','课程资料、作业与学习管理','课程 作业 网课 课件'],
 ['mail','Mail','学生邮箱','UON','收发大学邮件','email numail outlook 邮件'],
 ['app:attendance','UserCheck','考勤签到','','打开 Qwickly Attendance 应用','签到 打卡 考勤 出勤 点名 qwickly attendance quickly check in']]
const ids=['term','calendar','hub','uni','ps','forms','appeal','pay','ask','contact','campus','care','ori']
const terms=[
 ['按课程和班级查找整学期的安排','课表下载 下载课表 timetable schedule'],
 ['按学期代码查看年度校历','学期 考试 时间 trimester semester calendar tri sem'],
 ['选课、成绩和个人学业信息','选课 成绩 查分 result grade 成绩单'],
 ['访问校内系统和学习资源','门户 特殊情况 my university'],
 ['PSB 个人服务与缴费回执','portal 发票 付款'],
 ['资料修改、请假、缺考与证明等校内手续','在读证明 补考 学籍 休学 复核 准证续办 取消 留学 表格 申请 leave'],
 ['大学成绩申诉、评估延期及特殊情况','请假 缺考 复核 成绩 学分 作业延期 appeal adverse'],
 ['查看 PSB 官方付款说明','支付 缴费 payment tuition'],
 ['大学常见问题及咨询渠道','问答 帮助 客服'],
 ['电话、接待时间和学生服务说明','办公 联系方式 联系电话 前台'],
 ['查看校区位置与到达信息','地点 地址 campus 学校位置'],
 ['学习便利安排、心理咨询与预约','帮助 学生关怀 预约 counselling'],
 ['新加坡迎新、账号激活与选课指南','新生 注册 学生手册 handbook orientation 激活']]
const school = groups.flatMap(g=>g.slice(1)).map((r,i)=>[ids[i],...r,...terms[i]])
const extras=[
 ['access','Smartphone','PSBAccess 使用指引','PSB','官方应用与技术支持'],
 ['res','BookMarked','PSB 学生资源','PSB','资源中心与学生政策'],
 ['lib','Library','UON 图书馆','UON','馆藏与在线资源','library 论文 文献'],
 ['sys','PanelsTopLeft','学生系统使用说明','UON','学校系统与技术支持','系统帮助'],
 ['email','Mail','邮箱设置指南','UON','在设备上设置 NUmail','邮箱设置 email support']]
const rentals=[
 ['prop','House','PropertyGuru','','查找新加坡出租房源'],
 ['nine','Building2','99.co','','搜索公寓与住宅租赁信息'],
 ['car','KeyRound','Carousell','','查看房间出租信息'],
 ['sg','GraduationCap','PSB 官方住宿资源','PSB','宿舍与抵新指引','学生公寓'],
 ['cea','UserCheck','CEA 房产中介核实','','按联系电话核对登记资料','查中介 防骗']]
const errands=[
 [['ica','Plane','ICA 学生准证','','新加坡私立院校学生准证办理','签证 visa student pass stp'],['int','GraduationCap','PSB 国际学生指引','PSB','学生准证与入学信息','签证 国际学生资源'],school.find(item=>item[0]==='forms')],
 [['dbs','Landmark','DBS 星展银行','','开户指南'],['ocbc','Landmark','OCBC 华侨银行','','赴新开户渠道与条件'],['uob','Landmark','UOB 大华银行','','账户类型及开户说明']],
 [['simba','Smartphone','SIMBA','','移动通信服务'],['singtel','Smartphone','Singtel','','手机套餐与号码'],['star','Smartphone','StarHub','','预付卡服务'],['m1','Smartphone','M1','','手机与通信套餐']],
 [['singpass','ShieldCheck','Singpass','','新加坡数字身份服务']],
 [['ins','ShieldCheck','PSB 学生保险','PSB','保险范围、门诊与理赔信息','医疗保险 看病 报销 medical insurance'],['moh','Hospital','医疗机构查询','','新加坡卫生部医疗机构目录','医院 诊所 就医 clinic']]]
const categoryIcons=['Plane','Landmark','Smartphone','ShieldCheck','Hospital']
const categoryItems=categories.map((n,i)=>['cat:'+i,categoryIcons[i],n,'',errands[i].map(r=>r[2]).join('、'),['签证 student pass','银行卡 办卡 开户','电话卡 手机卡 sim','政府','看病'][i]])
const lifeItems=names.map((n,i)=>['life:'+i,['Utensils','House','BriefcaseBusiness'][i],n,'',['餐饮美食与附近餐厅','租房住宿与中介核实','准证、银行、通信和医疗'][i]])
const go = id => id==='calendar'||id.includes(':') ? id : 'link:'+id
function result(raw){
 const [id,i,n,s,d]=localizeRecord(raw)
 return btn(go(id), icon(i,22)+'<div><b>'+escapeHTML(n)+'</b><small>'+escapeHTML(s)+'</small><p>'+escapeHTML(d)+'</p></div>'+icon(go(id).startsWith('link:')?'ArrowUpRight':'ChevronRight',18),'result')
}
const card = content=>'<div class="card">'+content+'</div>'
const collection = rows => card(rows.map(result).join(''))
function row(action,i,n,s='',tail=''){
 return btn(action,icon(i)+escapeHTML(n)+'<small>'+escapeHTML(s)+'</small>'+(tail||icon(action.startsWith('link:')?'ArrowUpRight':'ChevronRight',18)),'row')
}
function home(){
 return '<div class="home-sec">'+L('学习工具','STUDY TOOLS')+'</div>'+
 '<div class="tool-grid">'+systems.map((r,idx)=>{const [id,i,n]=localizeRecord(r);return btn(go(id),'<span class="tool-ic'+(idx===0?' hero':'')+'">'+icon(i,21)+'</span><b>'+n+'</b>','tool-card')}).join('')+'</div>'+
 '<div class="home-sec">'+L('校园生活','CAMPUS LIFE')+'</div>'+
 '<div class="life-grid">'+lifeItems.map(r=>{const [id,i,n]=localizeRecord(r);return btn(id,'<span class="life-ic">'+icon(i,20)+'</span><b>'+n+'</b>','life-card')}).join('')+'</div>'+
 '<section class="planner card" id="planner" aria-label="'+L('任务日历','Task Calendar')+'">'+plannerView()+'</section>'
}

function empty(i,n,d=''){
 return '<div class="center">'+icon(i,42)+'<b>'+n+'</b><p>'+d+'</p></div>'
}

const toggle = on => '<span class="toggle '+(on?'yes':'')+'" role="switch" aria-checked="'+on+'"></span>'
function me(){
 const schView=schoolView()
 const shortSchool=L(schView.name,currentSchool().toUpperCase())
 return settings.map((group,index)=>{
  const prefs=index===0?row('topic:edit','Newspaper',L('资讯偏好','News Topics'),shortSchool+L(' · 已选 '+selectedTopics().length+' 栏',' · '+selectedTopics().length+' sections')):''
  return card(prefs+group.map(([k,i,n])=>{
   const sub=k==='updates'?(hasAppUpdate()?L('新版本 V'+latestRelease.latestVersion,'New V'+latestRelease.latestVersion):'V'+APP_VERSION):k==='lang'?L('简体中文','English'):''
   const tail=k==='dark'?toggle(state.dark):''
   return row('setting:'+k,i,L(n,EN_DATA.settings[k]),sub,tail)
  }).join(''))
 }).join('')
}


function sheet(title,content){
 clearTimeout(timer);byId('feedback').textContent=''
 document.querySelectorAll('.overlay.closing').forEach(el=>el.remove())
 const modal=document.createElement('div')
 modal.className='overlay'
 modal.innerHTML='<section class="sheet" role="dialog" aria-modal="true"><div class="grab"></div><div class="sheethead">'+title+btn('close',icon('X'),'close','aria-label="'+L('关闭','Close')+'"')+'</div>'+content+'</section>'
 app.append(modal)
 const panel=modal.firstChild
 modal.querySelector('.close').focus()
 let y=0,dy=0,dragging=false
 modal.ontouchstart=e=>{
  if(panel.scrollTop===0){y=e.touches[0].clientY;dy=0;dragging=true;panel.style.transition='none'}
 }
 modal.ontouchmove=e=>{
  if(!dragging)return
  dy=Math.max(0,e.touches[0].clientY-y)
  if(dy>0&&panel.scrollTop===0){
   panel.style.transform='translateY('+dy+'px)'
   modal.style.opacity=String(Math.max(0.35,1-dy/360))
  }
 }
 modal.ontouchend=()=>{
  if(!dragging)return
  dragging=false
  panel.style.transition=''
  if(dy>85&&panel.scrollTop===0)closeOverlay(modal)
  else{panel.style.transform='';modal.style.opacity=''}
 }
}
function closeOverlay(overlay){
 if(!overlay||overlay.classList.contains('closing'))return
 overlay.classList.add('closing')
 setTimeout(()=>overlay.remove(),185)
}
function calendar(){
 const years=[2027,2026]
 const today=new Date()
 const year=today.getFullYear()+(today.getMonth()===11?1:0)
 const files=years.filter(y=>y>=year-1).map(y=>btn('link:pdf'+(y%100),icon('FileText')+L(y+' 年新加坡校历 PDF',y+' SG Academic Calendar PDF')+icon('ArrowUpRight',19),'key')).join('')
 const directory=year>=2027?btn('link:cal',icon('CalendarDays')+L('官方校历目录','Official Calendar Directory')+icon('ArrowUpRight',19),'key'):''
 sheet(L('新加坡校历','Singapore Academic Calendar'),'<p>'+L('请按选课记录中的学期代码，查看校历对应行。','Match the term code from your enrolment record to the calendar rows below.')+'</p><div class="guide"><div><b><strong>Tri</strong>'+L('三学期制','Trimester')+'</b><span>Singapore Trimester</span></div><div><b><strong>Sem</strong>'+L('两学期制','Semester')+'</b><span>Singapore Semester</span></div></div>'+files+directory)
}
function searchBox(food=false){
 return '<div class="search '+(food?'foodsearch':'')+'">'+icon('Search',20)+'<input type="text" id="query" autocomplete="off" enterkeyhint="search" placeholder="'+(food?L('搜索餐厅、地址或菜系','Search restaurants, addresses or cuisine'):L('搜索学校服务、资讯和生活服务','Search services, news & campus life'))+'" value="'+escapeHTML(current().q||'')+'">'+btn('clear',icon('CircleX',18),'clear','aria-label="'+L('清空','Clear')+'"')+'</div>'
}
const allFoods=()=>[...state.foods,...SEED].map(localizeFood)
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/[\s.·-]/g,'')
function fuzzy(word,keyword){
 if(!/^[a-z]{4,}$/.test(keyword)||Math.abs(word.length-keyword.length)>1)return false
 let i=0,j=0,errors=0
 while(i<word.length&&j<keyword.length){
  if(word[i]===keyword[j]){i++;j++;continue}
  if(++errors>1)return false
  if(word.length>=keyword.length)i++
  if(keyword.length>=word.length)j++
 }
 return errors+word.length-i+keyword.length-j<=1
}
function score(raw,q){
 const [, ,name,org,description,aliases='']=localizeRecord(raw)
 const n=norm(name)
 if(n===q)return 4
 if(n.includes(q)||norm(aliases).includes(q))return 3
 if(norm(org+name+description).includes(q))return 2
 if([name,...aliases.split(' ')].some(w=>fuzzy(norm(w),q)))return 1
 return 0
}
function searchResults(){
 const q=norm(current().q||'')
 if(!q)return ''
 const groups=[[L('资讯','News'),newsResults()],[L('学校服务','School Services'),[...systems,...school,...extras]],[L('生活服务','Campus Life'),[...lifeItems,...categoryItems,...rentals,...errands.flat().filter(r=>r[0]!=='forms')]],[L('餐厅','Dining'),allFoods().map(f=>['food:'+f.id,'Utensils',f.name,'',f.address,f.category])]]
 let html=''
 for(const [title,items] of groups){
  const found=items.map(item=>[item,score(item,q)]).filter(([,s])=>s).sort((a,b)=>b[1]-a[1]).map(([item])=>item)
  if(found.length)html+='<h2>'+title+'</h2>'+collection(found)
 }
 return html||empty('SearchX',L('没有找到相关内容','No results found'),L('请试试更短的关键词。','Try shorter keywords.'))
}
function foodActions(id){
 return '<div class="buttons">'+[['likes','ThumbsUp',L('赞','Like'),L('已赞','Liked')],['favs','Bookmark',L('收藏','Save'),L('已收藏','Saved')]].map(([type,i,a,b])=>{
  const active=state[type].includes(id)
  return btn(type+':'+id,icon(i,18)+(active?b:a),active?'active':'','aria-pressed="'+active+'"')
 }).join('')+'</div>'
}
function foodList(saved=false){
 const q=norm(current().q||'')
 let records=allFoods()
 if(saved)records=state.favs.map(id=>records.find(f=>f.id===id)).filter(Boolean)
 else if(!order)records.sort((a,b)=>Number(state.likes.includes(b.id))-Number(state.likes.includes(a.id)))
 records=records.filter(f=>norm(f.name+f.category+f.address).includes(q))
 return records.map(f=>{
  const image=f.photo?'<img class="thumb" alt="" src="'+escapeHTML(f.photo)+'">':'<span class="thumb">'+icon('Utensils',26)+'</span>'
  return '<div class="food card">'+btn('food:'+f.id,image+'<div><b>'+escapeHTML(f.name)+'</b><p>'+escapeHTML(f.category)+'</p></div>'+icon('ChevronRight',18),'foodopen')+foodActions(f.id)+'</div>'
 }).join('')||empty(saved?'Bookmark':'SearchX',saved?L('还没有收藏的餐厅','No saved restaurants yet'):L('没有找到相关餐厅','No matching restaurants'))
}
function dining(){
 return searchBox(true)+'<div class="chips">'+[L('热门','Popular'),L('最新','Newest')].map((n,i)=>btn('sort:'+i,n,i===order?'active':'')).join('')+btn('add',icon('Plus',18)+L('添加餐厅','Add Place'),'add')+'</div>'+
 (order?'':'<p class="muted">'+L('热门按本机点赞排序','Popular places sorted by your likes')+'</p>')+'<div id="matches">'+foodList()+'</div>'
}
function detail(f){
 return '<div class="article card">'+(f.photo?'<img alt="'+L('餐厅图片','Restaurant photo')+'" class="photo" src="'+escapeHTML(f.photo)+'">':'')+
 '<h1>'+escapeHTML(f.name)+'</h1><p>'+escapeHTML(f.category)+(f.price?L(' · 人均 S$',' · Est. S$')+escapeHTML(f.price):'')+'</p>'+
 '<h2>'+L('地址','Address')+'</h2><p>'+escapeHTML(f.address)+'</p>'+btn('map:'+f.id,icon('Navigation',18)+L('地图导航','Directions'),'action')+
 [[L('推荐理由','Why Go'),f.reason],[L('餐品','Highlights'),f.menu],[L('资料来源','Source'),f.source?L('V0.2.0 内置资料 · ','Built-in Guide · ')+f.source:L('本机添加','Added on device')]].map(([t,v])=>v?'<h2>'+t+'</h2><p>'+escapeHTML(v)+'</p>':'').join('')+'</div><div class="card food">'+foodActions(f.id)+'</div>'
}
function form(){
 return `<form id="restaurant" class="card form">
 <label>${L('餐厅名称','Name')}<input required name="name" maxlength="68" placeholder="${L('请输入店名','Restaurant name')}"></label>
 <label>${L('地址','Address')}<input required name="address" maxlength="180" placeholder="${L('商场、门牌号或街道地址','Mall, unit or street address')}"></label>
 <label>${L('类别','Cuisine / Category')}<input name="category" maxlength="25" placeholder="${L('如中餐、咖啡店（选填）','e.g. Chinese, Cafe (optional)')}"></label>
 <label>${L('人均消费（新币）','Avg Spend (SGD)')}<input name="price" type="number" min="0" max="9999" step="0.01" inputmode="decimal" placeholder="${L('选填','Optional')}"></label>
 <label>${L('推荐理由','Notes')}<textarea name="reason" maxlength="400" placeholder="${L('选填','Optional')}" rows="3"></textarea></label>
 <label class="pick">${icon('ImagePlus')}${L('选择图片（选填）','Add Photo (optional)')}<input id="picture" type="file" accept="image/*"></label>
 <img hidden id="preview" class="photo" alt="${L('图片预览','Photo preview')}">
 <p class="muted">${L('餐厅和图片仅保存在本机。','Places and photos are stored locally on this device only.')}</p>
 <button type="submit" class="action">${L('保存餐厅','Save Place')}</button></form>`
}
async function preparePhoto(file){
 if(!file)return
 if(!file.type.startsWith('image/')||file.size>20*1024*1024){toast(L('请选择 20 MB 以内的图片','Please choose an image under 20 MB'));return}
 const view=current()
 busy=true
 const submit=document.querySelector('button[type=submit]')
 submit.disabled=true
 try{
  const image=await createImageBitmap(file,{resizeWidth:1024,resizeQuality:'high'})
  if(view!==current())return
  if(image.height>6000)throw Error('ratio')
  const canvas=document.createElement('canvas')
  canvas.width=image.width;canvas.height=image.height
  canvas.getContext('2d').drawImage(image,0,0)
  image.close()
  const encoded=canvas.toDataURL('image/jpeg',0.8)
  if(encoded.length>4000000)throw Error('size')
  photoData=encoded
  byId('preview').src=photoData
  byId('preview').hidden=false
 }catch(e){toast(L('图片无法处理，请换一张图片','Could not process this image, please pick another'))}
 finally{busy=false;submit.disabled=false}
}
function addFood(event){
 event.preventDefault()
 if(busy)return
 const data=new FormData(event.target)
 const f={id:'food-'+Date.now().toString(16)}
 for(const field of ['name','address','category','price','reason'])f[field]=data.get(field).trim()
 if(!f.name||!f.address){toast(L('请填写餐厅名称和地址','Please enter name and address'));return}
 if(!f.category)f.category=L('其他','Other')
 if(allFoods().some(r=>norm(r.name)===norm(f.name)&&norm(r.address)===norm(f.address))){toast(L('已有同名同地址餐厅，请核对分店','Same restaurant & address already exists'));return}
 if(photoData){
  f.photo=f.id+'.jpg'
  if(!Phone.photo(f.photo,photoData.split(',')[1])){toast(L('图片保存失败，请重试','Failed to save image, please retry'));return}
 }
 if(!persist({foods:[f,...state.foods]})){
  if(f.photo)Phone.discard(f.photo)
  return
 }
 photoData=''
 stack.pop()
 if(current().page==='life:0'){
  current().q='';current().scroll=0;order=1
 }else stack.push({page:'life:0'})
 render()
 toast(L('餐厅已保存到本机','Restaurant saved to device'))
}
function renderUpdatesPage(){
 const cur='V'+APP_VERSION
 const btnText=releaseLoadStatus==='loading'?L('正在检查…','Checking…'):L('重新检查','Check Again')
 const checkBtn=btn('update:check',icon('RefreshCw',17)+btnText,'cancel',releaseLoadStatus==='loading'?'disabled':'')
 if(releaseLoadStatus==='loading'&&!latestRelease){
  return '<div class="article card update-card"><span class="update-badge">'+icon('RefreshCw',15)+L('正在检查更新','Checking')+'</span><h2>'+L('当前版本 ','Current Version ')+cur+'</h2><p>'+L('正在连接云端检查最新版本…','Checking cloud release manifest…')+'</p></div>'
 }
 if(releaseLoadStatus==='error'){
  return '<div class="article card update-card"><span class="update-badge warn">'+L('连接失败','Offline')+'</span><h2>'+L('当前版本 ','Current Version ')+cur+'</h2><p>'+L('暂时无法连接更新服务，请检查网络后重试。','Unable to reach the update service. Please check your connection and try again.')+'</p><div class="update-actions">'+btn('update:check',icon('RefreshCw',17)+L('重试','Retry'),'action')+'</div></div>'
 }
 if(latestRelease){
  const rel=latestRelease
  const notes=escapeHTML(isEn()?(rel.notesEn||rel.notesZh):(rel.notesZh||rel.notesEn))
  const size=formatFileSize(rel.fileSizeBytes)
  const date=escapeHTML(formatSyncTime(rel.publishedAt))
  const meta=[size?L('约 ','~')+size:'',date].filter(Boolean).join(' · ')
  if(hasAppUpdate()){
   return '<div class="article card update-card"><span class="update-badge newer">'+L('发现新版本','Update Available')+'</span><h2>V'+escapeHTML(rel.latestVersion)+'</h2>'+
    '<p class="update-meta">'+L('当前 ','Current ')+cur+(meta?' · '+meta:'')+'</p>'+
    (notes?'<div class="update-notes"><h3>'+L('更新内容','What\'s New')+'</h3><p>'+notes+'</p></div>':'')+
    '<div class="update-actions">'+btn('update:download',icon('ExternalLink',17)+L('前往下载页更新','Open Download Page'),'action')+checkBtn+'</div>'+
    '<p class="update-tip">'+L('将在浏览器打开「PSB 助手」下载页，手动点击按钮下载安装（不会因残留标签页反复弹窗，保留日历任务与收藏）。','Opens the PSB Helper download page in your browser. Tap the button there to install safely while keeping your tasks and favorites.')+'</p></div>'
  }
  return '<div class="article card update-card"><span class="update-badge ok">'+icon('Check',15)+L('已是最新版本','Up to Date')+'</span><h2>'+L('当前版本 ','Current Version ')+cur+'</h2>'+
   (meta?'<p class="update-meta">'+L('云端发布于 ','Released ')+escapeHTML(date)+(size?' · '+size:'')+'</p>':'')+
   (notes?'<div class="update-notes"><h3>'+L('当前版本说明','Release Notes')+'</h3><p>'+notes+'</p></div>':'')+
   '<div class="update-actions">'+checkBtn+'</div></div>'
 }
 return '<div class="article card update-card"><h2>'+L('当前版本 ','Current Version ')+cur+'</h2><p>'+L('点击下方按钮检查是否有可升级的新版本。','Tap below to check Supabase for a newer release.')+'</p><div class="update-actions">'+btn('update:check',icon('RefreshCw',17)+L('检查更新','Check for Updates'),'action')+'</div></div>'
}
function shareVersion(){
 return (typeof latestRelease!=='undefined'&&latestRelease&&hasAppUpdate())?latestRelease.latestVersion:APP_VERSION
}
function shareMessage(){
 const v='V'+shareVersion()
 return isEn()
  ? 'PSB Helper '+v+'\nFree bilingual Android companion for PSB Academy & UON Singapore students — timetables, attendance check-in, task calendar, school portals, campus guides & auto-synced official notices.\n\nDownload Page (always latest):\n'+DOWNLOAD_PAGE_URL+'\n\nGitHub (Open Source):\n'+GITHUB_URL+'\n\nTip: If opened inside WeChat, tap "..." and choose "Open in Browser" to download.'
  : 'PSB 助手 '+v+'\n面向新加坡 PSB 与 UON 学生的免费双语工具，支持课表查询、考勤签到、任务日历、校历、学校系统、校园生活与双校官网公告自动同步。\n\n最新版下载页（长期有效）：\n'+DOWNLOAD_PAGE_URL+'\n\nGitHub 开源地址：\n'+GITHUB_URL+'\n\n提示：微信内如无法直接下载，请点击右上角「在浏览器打开」后安装。'
}
function copyText(text,okMsg){
 const fallback=()=>{
  const el=document.createElement('textarea')
  el.value=text
  el.setAttribute('readonly','')
  el.style.cssText='position:fixed;top:-999px;opacity:0'
  document.body.append(el)
  el.select()
  el.setSelectionRange(0,text.length)
  let ok=false
  try{ok=document.execCommand('copy')}catch{}
  el.remove()
  toast(ok?okMsg:L('自动复制失败，请长按上方文字复制','Copy failed — please long-press the text above'))
 }
 if(navigator.clipboard&&navigator.clipboard.writeText){
  navigator.clipboard.writeText(text).then(()=>toast(okMsg),fallback)
 }else fallback()
}
function showShareSheet(){
 const msg=shareMessage()
 sheet(L('分享应用','Share App'),
  '<p class="share-note">'+L('点击会打开「PSB 助手」专属下载页，发到微信群长期有效，不会卡住浏览器标签页。','Shares the dedicated PSB Helper download page — safe to pin in group chats.')+'</p>'+
  '<textarea id="share-preview" class="share-preview" readonly rows="10" aria-label="'+L('分享文案','Share message')+'">'+escapeHTML(msg)+'</textarea>'+
  '<div class="update-actions">'+
  btn('share:all',icon('Share2',17)+L('复制文案和链接','Copy Message & Link'),'action')+
  btn('share:link',icon('ExternalLink',17)+L('仅复制下载链接','Copy Download Link'),'cancel')+
  btn('share:open',icon('ArrowUpRight',17)+L('打开下载页','Open Download Page'),'cancel')+
  '</div>')
}
function settingsPage(key){
 if(key==='favs')return foodList(true)
 if(key==='notices')return card(choices.map((n,j)=>row('notice:'+j,'Bell',localizeNoticeLabel(n),'',toggle(state.notices.includes(n)))).join(''))+'<p class="muted">'+L('偏好仅保存在本机，远程推送尚未开通。','Preferences are saved locally; remote push notifications are not yet enabled.')+'</p>'
 if(key==='updates')return renderUpdatesPage()
 if(key==='privacy')return isEn()
  ? `<div class="article card"><h2>Local Storage</h2><p>Calendar tasks, favorites, likes, custom restaurants and photos, dark mode, language choice, hidden notices, and section/notification preferences stay in your local app directory. Search queries remain in memory and no browsing history is logged.</p><h2>School News & Updates</h2><p>When online, published notices and the public release version manifest are fetched from Supabase and cached locally without uploading personal data. Section filters and hidden notices only affect this device. Clearing cache keeps your tasks, favorites, restaurants, and preferences.</p><h2>External Services</h2><p>Canvas and Student Email prefer the installed Canvas Student and Outlook apps and fall back to web pages. School portals, rental sites, official agencies, and map links open in external apps or browsers subject to their own privacy policies.</p><h2>Permissions & Data Removal</h2><p>Only photos you select are processed locally. The app never collects school passwords, IDs, or payment details. Uninstalling or clearing app data removes local records.</p></div>`
  : `<div class="article card"><h2>本机保存</h2><p>日历任务、收藏、点赞、自己添加的餐厅与所选图片、深色模式、语言偏好、隐藏的资讯、资讯类别和通知偏好保存在本机应用目录。搜索词仅在当前页面使用。应用不记录浏览历史。</p><h2>学校资讯与更新</h2><p>联网时从 Supabase 读取已发布的学校资讯以及公开的最新版本信息（不上传任何个人数据），并在本机缓存。资讯类别和已隐藏的公告只在这台设备上生效。清理缓存不会清除偏好，也不会上传日历、收藏或餐厅记录。</p><h2>外部服务</h2><p>Canvas 和学生邮箱优先打开已安装的 Canvas Student 和 Outlook，无法启动时打开对应学校网页。点击学校系统、租房平台、机构网站或地图后，由手机浏览器或相应应用打开。地图导航会向地图服务传递餐厅地址。外部服务执行各自的隐私政策。</p><h2>权限与清理</h2><p>应用仅处理你主动选择的图片，不收集学校密码、证件、银行卡或支付信息。清理缓存保留日历任务、收藏、餐厅及偏好。清除应用数据或卸载会移除本版本机资料。</p></div>`
 const diagLogs=readDiag()
 return '<div class="article card"><h2>'+L('PSB 助手','PSB Helper')+'</h2><p>'+L('版本 ','Version ')+APP_VERSION+'</p><p>'+L('面向新加坡 PSB Academy 与 University of Newcastle 学生的免费双语工具。由独立开发者制作，非学校官方应用。','Free bilingual helper app for PSB Academy and University of Newcastle students in Singapore. Built independently, not an official university app.')+'</p><p>'+L('课程和办理要求以学校发布的信息为准。','Always refer to official school communications for academic and administrative rules.')+'</p></div>'+
  '<div class="article card diag-card"><h2>'+L('问题反馈与诊断','Diagnostics & Feedback')+'</h2><p>'+L('仅记录版本、屏幕尺寸、同步状态及最近 15 条异常摘要，不含日历任务、照片或搜索记录。','Records only app version, screen size, sync status, and up to 15 recent error summaries — never tasks, photos, or searches.')+'</p>'+
  '<p class="diag-count">'+L('当前记录异常：'+diagLogs.length+' 条','Recorded errors: '+diagLogs.length)+'</p>'+
  '<div class="update-actions">'+
  btn('diag:copy',icon('Share2',17)+L('复制诊断信息','Copy Diagnostics'),'action')+
  btn('diag:issue',icon('ArrowUpRight',17)+L('去 GitHub 反馈问题','Report Issue on GitHub'),'cancel')+
  (diagLogs.length?btn('diag:clear',L('清空异常记录','Clear Error Log'),'cancel'):'')+
  '</div></div>'+
  '<div class="article card diag-card"><h2>'+L('图标许可','Icon License')+'</h2><small>'+escapeHTML(LICENSE)+'</small></div>'
}
const back=()=>btn('back',icon('ArrowLeft',24),'back','aria-label="'+L('返回','Back')+'"')
function pageContent(page){
 if(typeof page==='number')return [page?L(tabs[page][1],EN_DATA.tabs[page]):L('PSB 助手','PSB Helper'),[home,schoolPage,news,me][page](),['home','school','news','mine'][page]]
 if(page==='search')return ['',searchResults(),'results']
 if(page==='add')return [L('添加餐厅','Add Place'),form()]
 const [type,id]=page.split(':')
 if(type==='article'&&!current().article&&!guides[id])return [L('资讯','News'),news(),'news']
 if(type==='article')return [L('资讯详情','Notice Details'),guideDetail(current().article||guides[id]),'newsdetail']
 if(type==='life'){
  if(id==='0')return [L('美食','Food'),dining()]
  if(id==='1')return [L('租房','Housing'),collection(rentals)]
  return [L('留学办事','Guides'),card(categories.map((n,j)=>row('cat:'+j,categoryIcons[j],L(n,EN_DATA.categories[j]))).join(''))]
 }
 if(type==='cat')return [L(categories[id],EN_DATA.categories[id]),collection(errands[id])]
 if(type==='setting'){
  const item=settings.flat().find(s=>s[0]===id)
  return [item?L(item[2],EN_DATA.settings[item[0]]):L('设置','Settings'),settingsPage(id)]
 }
 if(type==='food')return [L('餐厅详情','Place Details'),detail(allFoods().find(f=>f.id===id))]
 throw Error('未知页面')
}
function remember(){
 current().scroll=document.querySelector('main')?.scrollTop||0
 if(stack.length===1)positions[current().page]=current().scroll
}
function render(){
 const {page,scroll}=current()
 const [title,content,cls='']=pageContent(page)
 const logo=page===0?'<div class="mark">'+icon('GraduationCap',24)+'</div>':''
 const homeBadge=page===0?'<span class="school-pill">PSB · UON</span>':''
 const header=page==='search'?'<div class="toolbar">'+back()+searchBox()+'</div>':
  '<header class="head">'+(stack.length>1?back():logo)+'<h1>'+title+'</h1>'+homeBadge+(page===1?schoolHead():newsHead(page))+'</header>'
 const nav='<nav class="nav">'+tabs.map(([i,n],j)=>btn('tab:'+j,'<i>'+icon(i,23)+'</i>'+L(n,EN_DATA.tabs[j]),'tab'+(j===stack[0].page?' sel':''))).join('')+'</nav>'
 document.documentElement.lang=isEn()?'en':'zh-CN'
 document.title=L('PSB 助手','PSB Helper')
 const metaTheme=document.querySelector('meta[name="theme-color"]')
 if(metaTheme)metaTheme.setAttribute('content',state.dark?'#0D0F12':'#F4F7FB')
 app.classList.toggle('dark',state.dark)
 const animCls=navAnim?' anim-'+navAnim:''
 navAnim=''
 app.innerHTML=header+'<main class="'+(cls+animCls).trim()+'">'+content+'</main>'+nav
 const main=document.querySelector('main')
 const topBar=app.querySelector('.head,.toolbar')
 main.scrollTop=scroll||0
 const syncTop=()=>topBar&&topBar.classList.toggle('scrolled',main.scrollTop>6)
 syncTop()
 main.addEventListener('scroll',syncTop,{passive:true})

 if(byId('query')){
  const input=byId('query')
  input.oninput=()=>{
   current().q=input.value
   if(page==='search')main.innerHTML=searchResults()
   else byId('matches').innerHTML=foodList()
   main.scrollTop=0
  }
  input.onkeydown=e=>{if(e.key==='Enter')input.blur()}
 }
 if(page==='add'){
  byId('restaurant').onsubmit=addFood
  byId('picture').onchange=e=>preparePhoto(e.target.files[0])
 }
}
function tab(index){
 remember()
 const again=current().page===2
 navAnim=current().page===index?'':'tab'
 stack=[{page:index,scroll:positions[index]}]
 render()
 if(index===2)refreshSchoolNews(again)
}
function push(page){
 remember()
 navAnim='push'
 stack.push({page,article:String(page).startsWith('article:')?guides[page.slice(8)]:undefined})
 render()
 if(page==='search')byId('query').focus()
}
function goBack(){
 const overlay=document.querySelector('.overlay:not(.closing)')
 if(overlay)closeOverlay(overlay)
 else if(stack.length>1){navAnim='pop';stack.pop();photoData='';render()}
 else if(current().page!==0)tab(0)
 else return false
 return true
}
function changeList(field,id){
 const list=state[field]
 const adding=!list.includes(id)
 if(!persist({[field]:adding?[id,...list]:list.filter(item=>item!==id)}))return
 remember()
 render()
 toast(field==='notices'?L('偏好已保存到本机','Preferences saved to device'):field==='likes'?(adding?L('已点赞','Liked'):L('已取消点赞','Unliked')):(adding?L('已收藏','Saved to favorites'):L('已取消收藏','Removed from favorites')))
}
app.onclick=event=>{
 if(event.target.classList.contains('overlay')){goBack();return}
 const action=event.target.closest('button')?.dataset.act
 if(!action)return
 const [type,id]=action.split(':')
 if(type.startsWith('plan-'))return plannerAction(type,id)
 switch(type){
  case 'tab':tab(Number(id));break
  case 'close':case 'back':goBack();break
  case 'clear':byId('query').value='';byId('query').oninput();byId('query').focus();break
  case 'calendar':calendar();break
  case 'app':if(id==='attendance')Phone.openAttendance();break
  case 'link':if(URLS[id])Phone.open(URLS[id]);else toast(L('链接暂不可用','Link unavailable'));break
  case 'map':Phone.open('https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(allFoods().find(f=>f.id===id).address));break
  case 'directory':return switchDirectory(id)
  case 'feed':return feedAction(id)
  case 'topic':return topicAction(id)
  case 'sort':order=Number(id);current().scroll=0;render();break
  case 'favs':case 'likes':changeList(type,id);break
  case 'notice':changeList('notices',choices[id]);break
  case 'setting':
   if(id==='dark'||id==='2'){
    if(persist({dark:!state.dark})){remember();render();toast(L(state.dark?'已开启深色模式':'已关闭深色模式',state.dark?'Dark mode enabled':'Light mode enabled'))}
   }else if(id==='lang'){
    if(persist({lang:isEn()?'zh':'en'})){remember();render();toast(isEn()?'Switched to English':'已切换为简体中文')}
   }else if(id==='cache'||id==='3'){
    sheet(L('清理缓存','Clear Cache'),'<p>'+L('清理临时网页缓存。日历任务、收藏、餐厅和图片、点赞及个人设置均会保留。','Clear temporary web cache. Your calendar tasks, favorites, restaurants, photos, likes, and settings will be preserved.')+'</p>'+btn('clean',L('确认清理','Clear Cache'),'action')+btn('close',L('取消','Cancel'),'cancel'))
   }else if(id==='share'||id==='4')showShareSheet()
   else if(id==='updates'){push(action);if(!lastReleaseCheck||Date.now()-lastReleaseCheck>10000)checkAppUpdate(false)}
   else push(action)
   break
  case 'share':
   if(id==='all')copyText(shareMessage(),L('已复制文案和链接，去微信粘贴发给同学即可','Copied message & link — ready to paste'))
   else if(id==='link')copyText(DOWNLOAD_PAGE_URL,L('已复制下载页链接','Copied download page link'))
   else if(id==='open')Phone.open(DOWNLOAD_PAGE_URL)
   break
  case 'update':
   if(id==='check')checkAppUpdate(false)
   else if(id==='download')Phone.open((latestRelease&&latestRelease.downloadPageUrl)||DOWNLOAD_PAGE_URL)
   break
  case 'diag':
   if(id==='copy')copyText(buildDiagReport(),L('已复制诊断信息，粘贴发给开发者即可','Diagnostics copied — paste when reporting'))
   else if(id==='issue')Phone.open(GITHUB_URL+'/issues')
   else if(id==='clear'){try{localStorage.removeItem(DIAG_KEY)}catch{};remember();render();toast(L('已清空异常记录','Error log cleared'))}
   break
  case 'clean':goBack();Phone.clearCache();break
  case 'add':photoData='';push(action);break
  default:push(action)
 }
}
render()
startNews()

