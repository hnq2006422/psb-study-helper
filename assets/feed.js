'use strict'
let newsLoadStatus='',lastNewsFetch=0
window.newsSyncMeta=null
let releaseLoadStatus='',lastReleaseCheck=0,latestRelease=null
function parseSemver(v){
 const m=String(v||'').trim().replace(/^[vV]/,'').match(/^(\d+)\.(\d+)\.(\d+)$/)
 return m?m.slice(1).map(Number):null
}
function compareVersions(a,b){
 const pa=parseSemver(a),pb=parseSemver(b)
 if(!pa||!pb)return 0
 for(let i=0;i<3;i++){if(pa[i]!==pb[i])return pa[i]-pb[i]}
 return 0
}
function safeDownloadPage(url){
 if(!url)return DOWNLOAD_PAGE_URL
 try{
  const u=new URL(String(url))
  if(u.protocol==='https:'&&!u.username&&!u.password&&
    ((u.origin==='https://hnq2006422.github.io'&&u.pathname.startsWith('/psb-study-helper/'))||
     (u.origin==='https://github.com'&&u.pathname.startsWith('/hnq2006422/psb-study-helper/releases/'))))
   return u.href
 }catch{}
 return DOWNLOAD_PAGE_URL
}
function validateRelease(raw){
 if(!raw||typeof raw!=='object')throw Error('release')
 const ver=String(raw.latestVersion||raw.version||'').trim().replace(/^[vV]/,'')
 if(!parseSemver(ver))throw Error('version')
 const link=new URL(String(raw.apkUrl||''))
 if(link.protocol!=='https:'||link.origin!=='https://rgkjdnyvkpcrylaqfjgl.supabase.co'||
   link.username||link.password||!link.pathname.startsWith('/storage/v1/object/public/releases/')||
   !link.pathname.toLowerCase().endsWith('.apk'))throw Error('apkUrl')
 return {
  latestVersion:ver,
  versionCode:Number.isInteger(raw.versionCode)?raw.versionCode:0,
  apkUrl:link.href,
  downloadPageUrl:safeDownloadPage(raw.downloadPageUrl),
  fileSizeBytes:Number(raw.fileSizeBytes)>0?Number(raw.fileSizeBytes):0,
  publishedAt:String(raw.publishedAt||''),
  notesZh:String(raw.notesZh||''),
  notesEn:String(raw.notesEn||'')
 }
}
function hasAppUpdate(){
 if(!latestRelease)return false
 const cmp=compareVersions(latestRelease.latestVersion,APP_VERSION)
 return cmp>0||(cmp===0&&latestRelease.versionCode>APP_VERSION_CODE)
}
function formatFileSize(bytes){
 if(!bytes||bytes<=0)return ''
 return bytes<1024*1024?Math.max(1,Math.round(bytes/1024))+' KB':(bytes/1048576).toFixed(1)+' MB'
}
function refreshUpdateUI(){
 if(current().page==='setting:updates'){
  const main=document.querySelector('main')
  if(main)main.innerHTML=settingsPage('updates')
 }else if(current().page===3){
  remember();render()
 }
}
async function checkAppUpdate(silent=false){
 if(releaseLoadStatus==='loading')return
 if(silent&&Date.now()-lastReleaseCheck<300000)return
 releaseLoadStatus='loading'
 if(!silent)refreshUpdateUI()
 try{
  const raw=await window.fetchLatestRelease()
  latestRelease=validateRelease(raw)
  releaseLoadStatus='ok'
  lastReleaseCheck=Date.now()
  if(!silent){
   toast(hasAppUpdate()?L('发现新版本 V'+latestRelease.latestVersion,'New version V'+latestRelease.latestVersion+' available'):L('当前已是最新版本','You are up to date'))
  }
 }catch(err){
  releaseLoadStatus='error'
  if(window.recordDiag)window.recordDiag('update',(err&&err.message)||'check failed')
  if(!silent)toast(L('检查更新失败，请稍后重试','Update check failed. Please retry'))
 }
 refreshUpdateUI()
}
function userPrefs(){return state.newsPrefs}
function savePrefs(update){return persist({newsPrefs:{...userPrefs(),...update}})}
function formatSyncTime(iso){
 const s=String(iso||'')
 const m=s.match(/^\d{4}-(\d{2}-\d{2})T(\d{2}:\d{2})/)
 return m?(m[1]+' '+m[2]):s.slice(5,16).replace('T',' ')
}
function newsStatus(){
 if(newsLoadStatus==='loading')return '<div class="cloud-status" role="status">'+L('正在加载学校资讯…','Loading school notices…')+'</div>'
 if(newsLoadStatus==='error'){
  return '<div class="cloud-status" role="status">'+
   L(guides.length>publicCount?'更新失败，已保留上次的资讯':'暂时无法加载更多学校资讯',guides.length>publicCount?'Refresh failed — showing saved notices':'Unable to load more school notices')+
   btn('feed:retry',L('重试','Retry'))+'</div>'
 }
 const meta=window.newsSyncMeta
 if(!meta||!meta.lastCheckedAt)return ''
 const recentNew=guides.filter(g=>articleSchool(g)===currentSchool()&&isRecentNew(g)).length
 return '<div class="cloud-status sync-bar" role="status"><span>'+L('云端更新于 ','Cloud synced ')+escapeHTML(formatSyncTime(meta.lastCheckedAt))+
  ' · '+(recentNew?'<strong class="sync-new">'+L('近3天新增 '+recentNew+' 条',recentNew+' new (3d)')+'</strong>':L('近3天暂无新增','No new in 3d'))+
  '</span>'+btn('feed:retry',L('刷新','Refresh'))+'</div>'
}
function readEn(en){
 if(!en||typeof en!=='object'||!Array.isArray(en.points)||!en.points.every(s=>typeof s==='string'))return null
 if(!['title','summary','note','tag','source'].every(k=>typeof en[k]==='string'))return null
 return {
  title:escapeHTML(en.title),
  summary:escapeHTML(en.summary),
  tag:escapeHTML(en.tag),
  source:escapeHTML(en.source),
  note:escapeHTML(en.note),
  date:escapeHTML(String(en.date||'')),
  points:en.points.map(escapeHTML)
 }
}
function readArticle({article:g}){
 if(!g||!Number.isInteger(g.kind)||g.kind<1||g.kind>5||
   typeof g.id!=='string'||!/^[a-z0-9-]{1,80}$/.test(g.id)||
   !Array.isArray(g.points)||!g.points.every(s=>typeof s==='string')||
   !['title','note','source','tag','summary','url'].every(k=>typeof g[k]==='string'))
   throw Error('article')
 const link=new URL(g.url)
 if(!['https://www.psb-academy.edu.sg','https://www.newcastle.edu.au'].includes(link.origin)||
   link.username||link.password)throw Error('source')
 const school=(g.school==='uon'||String(g.source).toUpperCase().includes('UON')||link.origin==='https://www.newcastle.edu.au')?'uon':'psb'
 return {kind:g.kind,school,id:g.id,url:link.href,expiry:g.expiry||'',addedAt:escapeHTML(String(g.added_at||'')),points:g.points.map(escapeHTML),
  title:escapeHTML(g.title),summary:escapeHTML(g.summary),tag:escapeHTML(g.tag),
  source:escapeHTML(g.source),note:escapeHTML(g.note),date:escapeHTML(g.date),en:readEn(g.en)}
}
function updateNews(){
 if(current().page===2)showMatches()
 if(current().page==='search')document.querySelector('main').innerHTML=searchResults()
}
function installNews(rows){
 if(!Array.isArray(rows))throw Error("rows")
 const list=[],ids=new Set(guides.slice(0,publicCount).map(g=>g.id))
 let meta=null
 for(const row of rows){
  const raw=row&&row.article
  if(raw&&(raw.type==='meta'||raw.id==='sync-meta')){
   meta=raw
   continue
  }
  if(raw&&(raw.type==='release'||raw.id==='app-release')){
   try{latestRelease=validateRelease(raw);releaseLoadStatus='ok';lastReleaseCheck=Date.now()}catch{}
   continue
  }
  try{
   const article=readArticle(row)
   if(ids.has(article.id))continue
   list.push(article);ids.add(article.id)
  }catch{}
 }
 if(rows.length&&!list.length&&!meta)throw Error("invalid news")
 window.newsSyncMeta=meta
 guides.splice(publicCount,Infinity,...list)
}
async function refreshSchoolNews(force=false){
 if(newsLoadStatus==='loading'||(!force&&Date.now()-lastNewsFetch<60000))return
 newsLoadStatus='loading'
 updateNews()
 try{
  const rows=await window.fetchSchoolNews()
  installNews(rows)
  newsLoadStatus=''
  lastNewsFetch=Date.now()
  try{Phone.cacheNews(JSON.stringify(rows))}catch{}
  if(force)toast(L('已刷新云端最新资讯','Cloud notices refreshed'))
 }catch(err){
  newsLoadStatus='error'
  if(window.recordDiag)window.recordDiag('news',(err&&err.message)||'fetch failed')
 }
 updateNews()
}
function startNews(){
 try{installNews(JSON.parse(Phone.readNews()))}catch{}
 refreshSchoolNews()
 checkAppUpdate(true)
 window.addEventListener('online',()=>{refreshSchoolNews(true);checkAppUpdate(true)})
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&current().page===2)refreshSchoolNews()})
}

;(()=>{
const base='https://rgkjdnyvkpcrylaqfjgl.supabase.co'
const apikey='sb_publishable_21QBigseTqPznRkNtFa3vQ_-OhNG-IB'
async function request(url,opts={}){
 if(!String(url).startsWith(base+'/'))throw Error('origin')
 const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),12000)
 try {
  return await fetch(url,{...opts,credentials:'omit',cache:'no-store',redirect:'error',signal:abort.signal})
 } finally {clearTimeout(timer)}
}
window.fetchSchoolNews=async function(){
 const res=await request(base+'/rest/v1/psb_member_news?select=article&order=sort_order.asc,id.asc',{headers:{apikey}})
 if(!res.ok)throw Error('news '+res.status)
 return res.json()
}
window.fetchLatestRelease=async function(){
 const res=await request(base+'/rest/v1/psb_member_news?select=article&id=eq.app-release&limit=1',{headers:{apikey}})
 if(!res.ok)throw Error('release '+res.status)
 const rows=await res.json()
 const art=rows&&rows[0]&&rows[0].article
 if(!art)throw Error('missing')
 return art
}

})()