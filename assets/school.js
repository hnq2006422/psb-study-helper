const detailText={
 term:'按课程和班级查找整学期课表',calendar:'查看学期安排、假期和考试周',
 hub:'选课、查成绩、查看成绩单',uni:'进入大学系统，获取学习资源',
 ps:'办理个人事务，查询缴费回执',lib:'查找电子书、期刊和学术论文',
 forms:'请假、缺考、补考及证明申请',appeal:'作业延期、特殊情况及成绩申诉',
 pay:'查看付款渠道和缴费步骤',ask:'查询常见问题，联系大学支持团队',
 contact:'查看联系电话和柜台服务时间',campus:'查找校区位置及交通路线',
 care:'了解学习支持，预约心理咨询',ori:'激活账号，查看迎新和选课指南'
}
function serviceRow(raw){
 const [id,i]=raw
 const [, ,name,org]=localizeRecord(raw)
 const ext=id!=='calendar'
 const desc=L(detailText[id]||'',EN_DATA.schoolDetail[id]||'')
 return btn(go(id),'<i class="service-icon">'+icon(i,21)+'</i><div class="service-main"><div class="cut"><b>'+name+'</b><small>'+org+'</small>'+icon(ext?'ArrowUpRight':'ChevronRight',16)+'</div><p>'+desc+'</p></div>','service')
}

let schoolKind=0
function schoolHead(){
 return btn('setting:dark',icon(state.dark?'Sun':'Moon',20),'head-act','aria-label="'+L('切换明暗模式','Toggle Dark Mode')+'"')
}
function catalogItems(){
 return [school.slice(0,5).concat([extras.find(r=>r[0]==='lib')]),school.slice(5,8),school.slice(8)]
}
function schoolRows(query=''){
 const q=norm(query)
 if(!q)return card(catalogItems()[schoolKind].map(serviceRow).join(''))
 const results=[...systems,...school,...extras].filter(r=>score(r,q)||norm(detailText[r[0]]||'').includes(q)||norm(EN_DATA.schoolDetail[r[0]]||'').includes(q))
 return results.length?collection(results):empty('SearchX',L('未找到相关服务','No matching services'),L('试试「成绩」「请假」或「邮箱」','Try "grades", "leave", or "email"'))
}
function schoolPage(){
 const search='<div class="search guide-search">'+icon('Search',19)+'<input id="school-query" placeholder="'+L('搜索学校服务','Search school services')+'" aria-label="'+L('搜索学校服务','Search school services')+'" autocomplete="off">'+btn('directory:clear',icon('CircleX',17),'clear','hidden aria-label="'+L('清空搜索','Clear search')+'"')+'</div>'
 const tabs='<div class="feed-chips catalogue" role="group" aria-label="'+L('学校服务分类','Service Categories')+'">'+groups.map((g,i)=>btn('directory:'+i,L(g[0],EN_DATA.groups[i]),'','aria-pressed="'+(schoolKind===i)+'"')).join('')+'</div>'
 return search+tabs+'<div id="school-list">'+schoolRows()+'</div>'
}
function displaySchoolResults(){
 const val=byId('school-query').value
 byId('school-list').innerHTML=schoolRows(val)
 document.querySelector('.school .clear').hidden=!val
 document.querySelector('.catalogue').hidden=Boolean(norm(val))
 document.querySelector('.school').scrollTop=0
}
document.addEventListener('input',e=>{if(e.target.id==='school-query')displaySchoolResults()})
function switchDirectory(id){
 if(id==='clear'){
   byId('school-query').value='';displaySchoolResults();byId('school-query').focus();return
 }
 schoolKind=Number(id)
 document.querySelectorAll('.catalogue button').forEach((el,index)=>el.setAttribute('aria-pressed',String(index===schoolKind)))
 displaySchoolResults()
}
