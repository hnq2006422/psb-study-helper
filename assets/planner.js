'use strict'

// Use the phone's local calendar day, including around midnight.
const twoDigits = n => String(n).padStart(2,'0')
const dayKey = date => [date.getFullYear(),twoDigits(date.getMonth()+1),twoDigits(date.getDate())].join('-')
const plannerWeekdays=()=>isEn()?EN_DATA.weekdays:[...'一二三四五六日']
let planDate = new Date()
let lastToday = dayKey(planDate)

function dayButton(date,today){
 const key=dayKey(date)
 const tasks=state.tasks[key]||[]
 const pending=tasks.filter(t=>!t.done).length
 const selected=key===dayKey(planDate)
 const mark=tasks.length?(pending?' pending':' finished'):''
 const label=key+(tasks.length?(isEn()?(', '+tasks.length+' tasks, '+pending+' pending'):('，'+tasks.length+' 项任务，'+pending+' 项待办')):'')
 return btn('plan-day:'+date.getDate(),'<span>'+date.getDate()+'</span>','day'+mark,
  'aria-label="'+label+'" aria-pressed="'+selected+'"'+(key===today?' aria-current="date"':''))
}

function taskRow(task,index){
 const name=escapeHTML(task.text)
 return '<div class="task-row">'+
  btn('plan-toggle:'+index,'<span>'+(task.done?icon('Check',14):'')+'</span>','task-check',
   'role="checkbox" aria-checked="'+task.done+'" aria-label="'+name+'"')+
  btn('plan-edit:'+index,'<span>'+name+'</span>'+icon('ChevronRight',16),'task-name','aria-label="'+L('编辑 ','Edit ')+name+'"')+'</div>'
}

function plannerView(){
 const today=dayKey(new Date())
 const year=planDate.getFullYear(), month=planDate.getMonth()
 const offset=(new Date(year,month,1).getDay()+6)%7
 const length=new Date(year,month+1,0).getDate()
 const cells=Array.from({length},(_,i)=>dayButton(new Date(year,month,i+1),today))
 const key=dayKey(planDate)
 const tasks=state.tasks[key]||[]
 const heading=isEn()?((key===today?'Today · ':'')+EN_DATA.months[month]+' '+planDate.getDate()):((key===today?'今天 · ':'')+(month+1)+'月'+planDate.getDate()+'日')
 const monthTitle=isEn()?(EN_DATA.months[month]+' '+year):(year+'年'+(month+1)+'月')
 const agenda=tasks.length
  ?'<div class="agenda"><h3>'+heading+'</h3>'+btn('plan-add',icon('Plus',17)+L('添加任务','Add Task'),'new-task')+'</div>'+tasks.map(taskRow).join('')
  :'<div class="agenda-empty"><div class="empty-copy"><b>'+(key===today?L('今日暂无待办','No tasks today'):L('该日暂无待办','No tasks planned'))+'</b><span>'+L('点任意日期添加计划','Tap any day to add a task')+'</span></div>'+btn('plan-add',icon('Plus',16)+L('添加任务','Add Task'),'empty-add')+'</div>'
 return '<div class="month-bar"><h2>'+monthTitle+'</h2>'+
  btn('plan-today','<span>'+L('回到今天','Today')+'</span>','jump-today')+
  btn('plan-month:-1',icon('ChevronRight',20),'prev','aria-label="'+L('上个月','Previous month')+'"')+
  btn('plan-month:1',icon('ChevronRight',20),'','aria-label="'+L('下个月','Next month')+'"')+'</div>'+
  '<div class="month-grid">'+plannerWeekdays().map(w=>'<small>'+w+'</small>').join('')+
  '<span></span>'.repeat(offset)+cells.join('')+'</div>'+agenda
}

function updatePlanner(reveal=false){
 const planner=byId('planner')
 planner.innerHTML=plannerView()
 if(reveal){
  const row=planner.querySelector('.task-row')||planner.querySelector('.agenda')
  row.scrollIntoView({block:'nearest'})
 }
}

function saveTasks(items,destination,item){
 const tasks={...state.tasks}
 const key=dayKey(planDate)
 if(items.length)tasks[key]=items
 else delete tasks[key]
 if(destination)tasks[destination]=[item,...(tasks[destination]||[])]
 if(!persist({tasks}))return
 if(destination)planDate=new Date(destination+'T12:00:00')
 if(document.querySelector('.overlay'))goBack()
 updatePlanner(Boolean(destination))
}

function taskEditor(index){
 const key=dayKey(planDate)
 const items=state.tasks[key]||[]
 const task=items[index]
 sheet(task?L('编辑任务','Edit Task'):L('添加任务','Add Task'),
  '<form id="task-form" class="form"><label>'+L('任务内容','Task')+'<input id="task-text" placeholder="'+L('输入要完成的事项','What needs to be done?')+'" maxlength="160" autocomplete="off" enterkeyhint="done" required></label>'+
  '<label>'+L('日期','Date')+'<input type="date" id="task-date" value="'+key+'" min="1000-01-01" max="9999-12-31" required></label>'+
  '<button type="submit" class="action">'+L('保存','Save')+'</button>'+
  (task?btn('plan-delete:'+index,L('删除任务','Delete Task'),'cancel danger'):'')+'</form>')
 const input=byId('task-text')
 input.value=task?.text||''
 input.focus()
 byId('task-form').onsubmit=e=>{
  e.preventDefault()
  const text=input.value.trim()
  if(!text){toast(L('请输入任务内容','Please enter a task'));input.focus();return}
  const destination=byId('task-date').value
  const item={text,done:task?.done||false}
  if(task&&destination===key){
   saveTasks(items.map((t,i)=>i===index?item:t))
  }else{
   saveTasks(items.filter((_,i)=>i!==index),destination,item)
  }
 }
}

function plannerAction(type,id){
 const index=Number(id)
 const items=state.tasks[dayKey(planDate)]||[]
 switch(type){
  case 'plan-month':{
   const target=new Date(planDate.getFullYear(),planDate.getMonth()+index,1)
   if(target.getFullYear()<1000||target.getFullYear()>9999)return
   const last=new Date(target.getFullYear(),target.getMonth()+1,0).getDate()
   target.setDate(Math.min(planDate.getDate(),last))
   planDate=target
   updatePlanner()
   break
  }
  case 'plan-day':planDate.setDate(index);updatePlanner(true);break
  case 'plan-today':planDate=new Date();updatePlanner(true);break
  case 'plan-add':taskEditor();break
  case 'plan-edit':taskEditor(index);break
  case 'plan-toggle':saveTasks(items.map((t,i)=>i===index?{...t,done:!t.done}:t));break
  case 'plan-delete':
   goBack()
   sheet(L('删除这项任务？','Delete this task?'),'<p class="delete-text">'+escapeHTML(items[index].text)+'</p>'+
    btn('plan-confirm:'+index,L('确认删除','Delete'),'action danger')+btn('close',L('取消','Cancel'),'cancel'))
   break
  case 'plan-confirm':saveTasks(items.filter((_,i)=>i!==index));break
 }
}

function refreshToday(){
 const today=dayKey(new Date())
 if(today===lastToday||document.querySelector('.overlay'))return
 if(dayKey(planDate)===lastToday)planDate=new Date()
 lastToday=today
 if(byId('planner'))updatePlanner()
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshToday()})
setInterval(refreshToday,60000)
