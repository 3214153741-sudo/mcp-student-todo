'use strict';
const $=s=>document.querySelector(s);
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,8);
const day=(offset=0)=>new Date(Date.now()+28800000+offset*86400000).toISOString().slice(0,10);
const beijing=value=>Date.parse(value+'+08:00');
const stamp=(offset,hour='20:00')=>day(offset)+'T'+hour;
const storeKey='zhiban.modao.interactive.v2';
const kinds=['作业','实验','考试','复习','项目','课程要求','其他'];
const pages = {board:['▦','待办'], imports:['⇣','导入'], courses:['▤','课程'], stats:['◔','学习复盘'], settings:['⚙','设置']};
const sources=['个人备忘','学习通','智慧树','微信通知'];
const providers={OpenAI:['gpt-4o','https://api.openai.com/v1'],Claude:['自定义 Claude 模型','https://api.anthropic.com'],DeepSeek:['自定义 DeepSeek 模型','https://api.deepseek.com'],Qwen:['自定义 Qwen 模型','https://dashscope.aliyuncs.com/compatible-mode/v1'],'自定义兼容服务':['','']};
function task(title,course,kind,due,source='个人备忘'){return {id:uid(),title,course,kind,due,source,notes:'',minutes:60,done:false}}
function initial(){return {tasks:[task('英语听力练习','eng','作业',stamp(0,'23:59')),task('整理路由协议笔记','net','复习',stamp(3)),task('确定小组项目分工','net','项目',''),{...task('复习第一单元','eng','复习',stamp(-1)),done:true}],courses:[{id:'net',name:'计算机网络',score:'实验 30%，期末考试 70%',exam:'网络层与传输层'},{id:'eng',name:'大学英语',score:'平时 40%，期末 60%',exam:'听力与阅读'}],chats:[{id:'group',name:'计算机网络群',kind:'群聊'}],inbox:[],seen:[],profile:null,reminders:true,defaultMinutes:60,read:[]}}
let db;try{db=JSON.parse(localStorage.getItem(storeKey))}catch{}if(!db||!Array.isArray(db.tasks))db=initial();
let persistent=true;function save(){try{localStorage.setItem(storeKey,JSON.stringify(db))}catch{persistent=false}}
const ui={page:Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'board',month:day().slice(0,7),selectedDay:'',q:'',method:'AI 读入',source:sources[0],mode:'文本',chat:'group',message:'',candidate:null,edit:'',course:'',settings:'提醒',provider:db.profile?.provider||'OpenAI',text:'',file:null,fileURL:'',sample:true,notice:'',statMonth:day().slice(0,7)};
const btn=(act,label,cls='',value='',attr='')=>`<button type="button" data-act="${act}" data-value="${esc(value)}" class="${cls}" ${attr}>${esc(label)}</button>`;
const input=(name,value='',type='text',attr='')=>`<input name="${name}" type="${type}" value="${esc(value)}" ${attr}>`;
const field=(label,control,wide=false)=>`<label class="field ${wide?'wide':''}"><span>${esc(label)}</span>${control}</label>`;
const opts=(list,value)=>list.map(([id,label])=>`<option value="${esc(id)}" ${id===value?'selected':''}>${esc(label)}</option>`).join('');
const select=(name,list,value)=>`<select name="${name}">${opts(list,value)}</select>`;
const choices=(list,active,act)=>`<div class="choice">${list.map(x=>btn(act,x,x===active?'chip active':'chip',x,'aria-pressed="'+(x===active)+'"')).join('')}</div>`;
const courseName=id=>db.courses.find(c=>c.id===id)?.name||'未归类';
const courses=()=>[['','未归类'],...db.courses.map(c=>[c.id,c.name])];
function monthOffset(month,n){let [y,m]=month.split('-').map(Number);return new Date(Date.UTC(y,m-1+n,1)).toISOString().slice(0,7)}
function urgency(t){if(!t.due)return ['时间待定','g'];const hours=(beijing(t.due)-Date.now())/36e5;return hours<0?['已逾期','r']:hours<=24?['24 小时内','r']:hours<=72?['3 天内','y']:['时间充裕','']}
function matches(t){const q=ui.q.trim().toLocaleLowerCase();return [t.title,courseName(t.course),t.source,t.kind,t.notes].join(' ').toLocaleLowerCase().includes(q)}
function listHtml(){const rows=db.tasks.filter(t=>!t.done&&matches(t)&&(!ui.selectedDay||t.due.startsWith(ui.selectedDay))).sort((a,b)=>(a.due||'9999').localeCompare(b.due||'9999'));return rows.map(t=>{const [label,color]=urgency(t);return `<article class="item"><div class="bar"><h3>${esc(t.title)}</h3><span class="pill ${color}">${label}</span></div><div class="meta">${esc(courseName(t.course))} · ${esc(t.kind)} · ${esc(t.due.replace('T',' ')||'待定')}</div>${t.notes?'<p class="muted">'+esc(t.notes)+'</p>':''}</article>`}).join('')||'<div class="empty">没有符合条件的待办</div>'}
function calendarHtml(){const start=new Date(ui.month+'-01T00:00:00Z'),days=new Date(Date.UTC(start.getUTCFullYear(),start.getUTCMonth()+1,0)).getUTCDate();const pad=(start.getUTCDay()+6)%7;let html='一二三四五六日'.split('').map(s=>'<span class="week">'+s+'</span>').join('')+'<span></span>'.repeat(pad);for(let n=1;n<=days;n++){const d=ui.month+'-'+String(n).padStart(2,'0'),count=db.tasks.filter(t=>!t.done&&t.due.startsWith(d)&&matches(t)).length;html+=`<button class="day ${d===day()?'today':''} ${d===ui.selectedDay?'chosen':''}" aria-label="${d}，${count}项待办" data-act="day" data-value="${d}">${n}${count?'<small>'+count+'项</small>':''}</button>`}return html}
function board(){const pending=db.tasks.filter(t=>!t.done);const metrics=[['未完成',pending.length],['临期',pending.filter(t=>['24 小时内','3 天内'].includes(urgency(t)[0])).length],['已逾期',pending.filter(t=>urgency(t)[0]==='已逾期').length]];return `<div class="stats">${metrics.map(([l,n])=>'<div class="stat">'+l+'<strong>'+n+'</strong></div>').join('')}</div><label class="field boardsearch">搜索任务或课程${input('search',ui.q,'search','aria-label="搜索待办" placeholder="搜索"')}</label><section class="panel"><div class="bar"><h2>截止日历</h2><div>${btn('month','‹','',-1,'aria-label="上一月"')} ${btn('month','本月','','0')} ${btn('month','›','',1,'aria-label="下一月"')}</div></div><p class="muted num">${ui.month.replace('-',' 年 ')} 月</p><div class="calendar" id="calendar">${calendarHtml()}</div></section><section class="panel"><div class="bar"><h2>${ui.selectedDay?esc(ui.selectedDay):'待完成清单'}</h2>${ui.selectedDay?btn('allDays','全部日期','btnlink'):''}</div><div id="rows">${listHtml()}</div></section>`}
function taskFields(t,editStatus=false){return `<div class="fields">${field('任务名称',input('title',t.title,'text','required maxlength="120" placeholder="例如：完成网络实验报告"'),true)}${field('所属课程',select('course',courses(),t.course))}${field('任务类型',select('kind',kinds.map(x=>[x,x]),t.kind))}${field('截止时间（北京时间）',input('due',t.due,'datetime-local'))}${field('提前提醒（分钟）',input('minutes',t.minutes??db.defaultMinutes,'number','required min="0" max="43200"'))}${field('备注',`<textarea name="notes" maxlength="3000">${esc(t.notes)}</textarea>`,true)}${editStatus?field('任务状态',select('done',[['false','待完成'],['true','已完成']],String(t.done))):''}</div>`}
function manual(){const old=db.tasks.find(t=>t.id===ui.edit);return `<section class="panel"><h2>新建 / 编辑任务</h2><div class="sectiongap">${field('选择任务',select('editTask',[['','＋ 新建任务'],...db.tasks.map(t=>[t.id,(t.done?'已完成 · ':'')+t.title])],ui.edit))}</div><form id="manual" class="sectiongap">${taskFields(old||{...task('','','作业',''),minutes:db.defaultMinutes},!!old)}<div class="actions"><button class="primary">${old?'保存修改':'确认新建'}</button>${old?btn('deleteTask','删除这项任务','danger',old.id):''}</div></form></section>`}
function example(){const course=db.courses[0]?.id||'';const source=ui.source;const titles={'个人备忘':{'文本':'整理课堂笔记','图片':'提交微积分习题','录音':'准备课堂展示'},'学习通':{'文本':'提交课程实验报告'},'智慧树':{'文本':'完成章节测验'},'微信通知':{'文本':'提交通信实验报告'}};const title=titles[source][source==='个人备忘'?ui.mode:'文本'];const due=stamp(2);return {...task(title,course,source==='学习通'?'实验':'作业',due,source),minutes:db.defaultMinutes,raw:`请在 ${due.replace('T',' ')} 前${title}。`}}
function resetMaterial(){ui.candidate=null;ui.text='';ui.file=null;if(ui.fileURL)URL.revokeObjectURL(ui.fileURL);ui.fileURL='';ui.sample=true;ui.message=''}
function memo(){const ex=example();let body='';if(ui.mode==='文本'){body=field('备忘录文本',`<textarea name="memoText" maxlength="20000">${esc(ui.sample?ex.raw:ui.text)}</textarea>`,true)}else{const pic=ui.mode==='图片';body=`<div class="summary">${ui.sample?(pic?'课件截图示例':'课堂录音示例')+' · '+esc(ex.raw):esc(ui.file?.name||'请选择文件')}</div>${field(pic?'选择图片':'选择音频',`<input type="file" name="file" accept="${pic?'image/*':'audio/*'}">`)}<div class="preview">${ui.fileURL?(pic?'<img alt="所选图片预览" src="'+esc(ui.fileURL)+'">':'<audio controls src="'+esc(ui.fileURL)+'"></audio>'):''}</div>`}return choices(['文本','图片','录音'],ui.mode,'mode')+body+`<div class="actions">${btn('extract',ui.sample?'读取示例并核对':'进入材料核对','primary')}${btn('sample','恢复示例')}</div><p class="meta sectiongap">预设材料使用演示提取结果；自选材料可预览并填写候选任务。在线原型使用本地数据。</p>`}
function platforms(){const ex=example();return `<div class="summary"><b>${esc(ui.source)} · 示例课程页</b><br>${esc(ex.raw)}<br>评分点：本项占 15%。期末范围：网络层与传输层。</div>${ui.message==='captured'?'<p class="notice">扩展已采集示例页面，可核对任务、评分点与考试范围。</p>'+btn('extract','生成候选任务','primary'):btn('capture','模拟扩展采集此页','primary')}`}
function wechat(){if(!db.chats.some(c=>c.id===ui.chat))ui.chat=db.chats[0]?.id||'';const chat=db.chats.find(c=>c.id===ui.chat);const rows=db.inbox.filter(m=>m.chat===ui.chat);return `<form id="subscribe"><div class="fields">${field('指定群名或私聊备注',input('name','','text','required maxlength="80" placeholder="精确输入会话标题"'))}${field('会话类型',select('chatKind',[['群聊','群聊'],['私聊','私聊']],'群聊'))}</div><div class="actions"><button>订阅会话</button></div></form><div class="sectiongap">${field('当前订阅',select('chat',db.chats.map(c=>[c.id,c.kind+' · '+c.name]),ui.chat))}</div>${chat?`<div class="actions">${btn('receive','模拟收到新通知','primary')}${btn('unsubscribe','取消当前订阅','btnlink')}</div>`:''}<p class="meta sectiongap">此处模拟安卓微信通知到达。真实转发由本地接收器和已授权的手机完成。</p>${rows.length?rows.map(m=>`<article class="item"><div class="meta">${esc(chat.name)} · ${esc(m.time)}</div><p>${esc(m.raw)}</p>${m.used?'<span class="pill">已转为待办</span>':btn('readMessage','核对此通知','',m.id)}</article>`).join(''):'<div class="empty">等待所选会话的新通知</div>'}`}
function review(){const t=ui.candidate;const platform=['学习通','智慧树'].includes(t.source);return `<section class="panel"><div class="bar"><h2>核对候选待办</h2><span class="pill">${esc(t.source)}</span></div><div class="summary">${esc(t.raw)}</div><form id="review"><label class="check"><input name="include" type="checkbox" checked>保存这项待办</label><div class="sectiongap">${taskFields(t)}</div>${platform?`<label class="check sectiongap"><input name="courseFacts" type="checkbox" checked>同时保存课程资料</label><div class="fields">${field('课程评分点',input('score','本项占 15%'))}${field('期末考试范围',input('exam','网络层与传输层'))}</div>`:''}<div class="actions"><button class="primary">确认保存选中内容</button>${btn('backSource','返回材料')}</div></form></section>`}
function imports(){return choices(['AI 读入','本地手动录入'],ui.method,'method')+(ui.method==='本地手动录入'?manual():ui.candidate?review():`<section class="panel"><h2>选择材料来源</h2>${choices(sources,ui.source,'source')}${ui.source==='个人备忘'?memo():ui.source==='微信通知'?wechat():platforms()}</section>`)}
function coursePage(){const c=db.courses.find(x=>x.id===ui.course);return `<div class="cols"><section class="panel"><div class="bar"><h2>我的课程</h2>${btn('course','新建课程','','')}</div>${db.courses.map(x=>`<article class="item"><div class="bar"><h3>${esc(x.name)}</h3>${btn('course','查看 / 编辑','',x.id)}</div><p class="meta">${db.tasks.filter(t=>t.course===x.id&&!t.done).length} 项待完成</p></article>`).join('')}</section><section class="panel"><h2>${c?'编辑课程':'新建课程'}</h2><form id="course"><div class="fields">${field('课程名称',input('name',c?.name,'text','required maxlength="80"'),true)}${field('评分规则',`<textarea name="score">${esc(c?.score)}</textarea>`,true)}${field('考试范围',`<textarea name="exam">${esc(c?.exam)}</textarea>`,true)}</div><div class="actions"><button class="primary">保存课程</button></div></form></section></div>`}
function stats(){const ts=db.tasks.filter(t=>t.due.startsWith(ui.statMonth)&&t.due);const done=ts.filter(t=>t.done).length;return `<section class="panel"><div class="bar"><h2>月度完成情况</h2>${field('截止月份',input('statMonth',ui.statMonth,'month'))}</div><div class="stats sectiongap"><div class="stat">本月截止<strong>${ts.length}</strong></div><div class="stat">已完成<strong>${done}</strong></div><div class="stat">完成率<strong>${ts.length?Math.round(done*100/ts.length)+'%':'—'}</strong></div></div><h3>任务类型占比</h3>${ts.length?kinds.map(k=>[k,ts.filter(t=>t.kind===k).length]).filter(x=>x[1]).map(([k,n])=>`<div class="item"><div class="bar"><span>${k}</span><span>${n} 项 · ${Math.round(n*100/ts.length)}%</span></div><div class="meter"><i style="width:${n*100/ts.length}%"></i></div></div>`).join(''):'<p class="empty">本月暂无数据</p>'}<h3 class="sectiongap">近三个月截止任务</h3><div class="row">${[-2,-1,0].map(n=>{const m=monthOffset(ui.statMonth,n);return '<span class="pill">'+m+' · '+db.tasks.filter(t=>t.due.startsWith(m)).length+' 项</span>'}).join('')}</div></section>`}
function settings(){const profile=db.profile?.provider===ui.provider?db.profile:null;const preset=providers[ui.provider];const now=Date.now();const pending=db.tasks.filter(t=>t.due&&!t.done).sort((a,b)=>a.due.localeCompare(b.due));return (ui.settings==='模型配置'?`<section class="panel"><h2>大语言模型 API 配置</h2><form id="model"><div class="fields">${field('服务商',select('provider',Object.keys(providers).map(x=>[x,x]),ui.provider))}${field('模型名称',input('model',profile?.model??preset[0],'text','required'))}${field('服务地址',input('url',profile?.url??preset[1],'url','required'),true)}${field('演示密钥',input('key','','password','placeholder="可留空，请使用虚构值" autocomplete="off"'),true)}</div><div class="actions"><button class="primary">保存配置</button>${btn('testModel','检查配置格式')}</div></form><p class="meta sectiongap">原型仅校验字段格式。密钥随页面关闭或切换清空；正式应用按配置调用服务商。</p></section>`:`<section class="panel"><h2>页面提醒</h2><form id="reminders"><label class="check"><input name="enabled" type="checkbox" ${db.reminders?'checked':''}>显示到期提醒</label><div class="sectiongap">${field('新任务默认提前提醒（分钟）',input('minutes',db.defaultMinutes,'number','min="0" max="43200" required'))}</div><div class="actions"><button class="primary">保存提醒设置</button></div></form></section><section class="panel"><h2>提醒时间表</h2>${db.reminders?(pending.map(t=>{const when=beijing(t.due)-t.minutes*60000;const time=new Date(when+28800000).toISOString().slice(0,16).replace('T',' ');const key=t.id+'/'+t.due+'/'+t.minutes;const arrived=now>=when;return `<div class="item"><div class="bar"><h3>${esc(t.title)}</h3><span class="pill">${arrived?(db.read.includes(key)?'已读':'已进入提醒时间'):'等待提醒'}</span></div><div class="meta">${time} · 提前 ${t.minutes} 分钟</div>${arrived&&!db.read.includes(key)?btn('ack','标记已读','',key):''}</div>`}).join('')||'<p class="empty">暂无带截止时间的任务</p>'):'<div class="empty">页面提醒已暂停</div>'}</section>`)}
function render() {
  const personal = ['courses', 'stats', 'settings'].includes(ui.page);
  const active = personal ? 'courses' : ui.page;
  const navigation = [
    ['board', '▦', '待办'],
    ['imports', '⇣', '导入'],
    ['courses', '⚙', '我的']
  ];
  $('#nav').innerHTML = navigation.map(([id, icon, title]) =>
    `<button data-act="nav" data-value="${id}" class="${active === id ? 'active' : ''}" ${active === id ? 'aria-current="page"' : ''}><span class="sym" aria-hidden="true">${icon}</span>${title}</button>`
  ).join('');
  const title = personal ? '我的' : pages[ui.page][1];
  $('#crumb').textContent = personal ? '系统维护与个人设置' : '';
  $('#title').textContent = title;
  document.title = title + ' · 学业管家';
  $('#clock').textContent = '北京时间 · ' + day();
  $('#status').textContent = ui.notice + (persistent ? '' : ' 当前容器仅保留本次演示。');
  const personalNav = personal ? '<div class="choice" aria-label="我的页面选项">' +
    btn('nav', '课程', ui.page === 'courses' ? 'primary' : '', 'courses') +
    btn('personalModel', '模型', ui.page === 'settings' && ui.settings === '模型配置' ? 'primary' : '') +
    btn('personalReminders', '提醒', ui.page === 'settings' && ui.settings === '提醒' ? 'primary' : '') +
    btn('nav', '学习复盘', ui.page === 'stats' ? 'primary' : '', 'stats') + '</div>' : '';
  const panel = ({board, imports, courses:coursePage, stats, settings})[ui.page]();
  $('#view').innerHTML = personalNav + panel;
}
function notice(s){ui.notice=s;render()}
function navigate(page){ui.page=page;ui.notice='';try{history.replaceState(null,'','#'+page)}catch{}render()}
function formTask(f,t){const title=String(f.get('title')||'').trim();if(!title)throw Error('请填写任务名称。');return {...t,title,course:f.get('course'),kind:f.get('kind'),due:f.get('due'),notes:f.get('notes').trim(),minutes:Number(f.get('minutes')),done:f.has('done')?f.get('done')==='true':!!t.done}}
function ready(t){ui.candidate=t;ui.notice='';render()}
function action(a,v){ui.notice='';
switch(a){
case 'nav':return navigate(v);
case 'personalModel':ui.settings = '模型配置'; return navigate('settings');
case 'personalReminders':ui.settings = '提醒'; return navigate('settings');
case 'month':ui.month=v==='0'?day().slice(0,7):monthOffset(ui.month,Number(v));ui.selectedDay='';break;
case 'day':ui.selectedDay=ui.selectedDay===v?'':v;break;
case 'allDays':ui.selectedDay='';break;
case 'method':ui.method=v;break;
case 'mode':ui.mode=v;resetMaterial();break;
case 'source':ui.source=v;resetMaterial();break;
case 'sample':resetMaterial();break;
case 'capture':ui.message='captured';break;
case 'extract':{const t=example();if(ui.source==='个人备忘'&&!ui.sample){if(ui.mode==='文本'?!ui.text.trim():!ui.file)return notice('请先填写或选择材料。');t.title='';t.due='';t.raw=ui.mode==='文本'?ui.text:ui.file.name;t.notes='';}return ready(t)}
case 'backSource':ui.candidate=null;break;
case 'receive':{const t=example();const last=db.inbox.filter(m=>m.chat===ui.chat).length;const suffix=last?'（第 '+(last+1)+' 次）':'';db.inbox.unshift({id:uid(),chat:ui.chat,time:new Date().toLocaleTimeString('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit'}),raw:t.raw+suffix,task:{...t,title:t.title+suffix},used:false});save();return notice('已收到当前会话的示例通知。')}
case 'readMessage':{const m=db.inbox.find(x=>x.id===v);if(m&&!m.used)return ready({...m.task,raw:m.raw,msg:m.id});return}
case 'unsubscribe':db.chats=db.chats.filter(c=>c.id!==ui.chat);db.inbox=db.inbox.filter(m=>m.chat!==ui.chat);ui.chat=db.chats[0]?.id||'';save();return notice('已取消订阅，已保存的任务仍可查看。');
case 'deleteTask':if(!ui.deleteConfirm||ui.deleteConfirm!==v){ui.deleteConfirm=v;$('#status').textContent='再点一次「删除这项任务」以确认。';return}db.tasks=db.tasks.filter(t=>t.id!==v);ui.edit='';ui.deleteConfirm='';save();return notice('已删除任务。');
case 'course':ui.course=v;break;
case 'settings':ui.settings=v;break;
case 'ack':db.read.push(v);save();return notice('提醒已标记为已读。');
case 'testModel':{const form=$('#model');if(!form.reportValidity())return;const u=form.elements.url.value;if(!/^https?:\/\//i.test(u))return notice('请填写 HTTP 或 HTTPS 服务地址。');$('#status').textContent='配置格式有效。本次演示未连接外部模型。';return}
default:return}
render()}
document.addEventListener('click',e=>{const b=e.target.closest('[data-act]');if(b)action(b.dataset.act,b.dataset.value||'')});
document.addEventListener('input',e=>{if(e.target.name==='search'){ui.q=e.target.value;$('#rows').innerHTML=listHtml();$('#calendar').innerHTML=calendarHtml()}if(e.target.name==='memoText'){ui.text=e.target.value;ui.sample=false;const b=$('[data-act=extract]');if(b)b.textContent='进入材料核对'}});
document.addEventListener('change',e=>{const {name,value}=e.target;if(name==='editTask'){ui.edit=value;ui.deleteConfirm=''}else if(name==='chat'){ui.chat=value;ui.candidate=null}else if(name==='statMonth'){if(!/^\d{4}-\d{2}$/.test(value))return;ui.statMonth=value}else if(name==='provider'){ui.provider=value}else if(name==='file'){const file=e.target.files[0];if(!file)return;if(file.size>6*1024*1024)return notice('请选择 6 MiB 以内的附件。');if(ui.fileURL)URL.revokeObjectURL(ui.fileURL);ui.file=file;ui.fileURL=URL.createObjectURL(file);ui.sample=false}else return;render()});
document.addEventListener('submit',e=>{e.preventDefault();const form=e.target,f=new FormData(form);try{
if(form.id==='manual'){const old=db.tasks.find(x=>x.id===ui.edit);const t=formTask(f,old||task('','','作业',''));if(old)db.tasks[db.tasks.indexOf(old)]=t;else db.tasks.push(t);ui.edit=t.id;ui.deleteConfirm='';save();return notice('已保存「'+t.title+'」。看板、日历与提醒已更新。')}
if(form.id==='review'){const draft=ui.candidate;if(!draft)return;const inc=f.has('include'),facts=f.has('courseFacts');if(!inc&&!facts){$('#status').textContent='请至少选择一项要保存的内容。';return}const t=inc?formTask(f,draft):null;const c=db.courses.find(x=>x.id===f.get('course'));if(facts&&!c){$('#status').textContent='保存评分点和考试范围前，请选择所属课程。';return}if(facts){for(const key of ['score','exam']){const val=f.get(key).trim();if(val&&!(c[key]||'').split('\n').includes(val))c[key]=[c[key],val].filter(Boolean).join('\n')}}if(t){const {raw,msg,...record}=t;db.tasks.push(record);ui.edit=t.id}const m=db.inbox.find(x=>x.id===draft.msg);if(m&&inc)m.used=true;ui.candidate=null;ui.message='';save();return notice((t?'已保存「'+t.title+'」。':'')+(facts?'已更新课程资料。':''))}
if(form.id==='subscribe'){const name=f.get('name').trim();if(!name){$('#status').textContent='请输入会话名称。';return}let c=db.chats.find(x=>x.name===name);if(c){ui.chat=c.id;return notice('该会话已订阅。')}c={id:uid(),name,kind:f.get('chatKind')};db.chats.push(c);ui.chat=c.id;save();return notice('已订阅「'+name+'」。')}
if(form.id==='course'){const name=f.get('name').trim();if(!name||db.courses.some(c=>c.id!==ui.course&&c.name===name)){ $('#status').textContent='请填写唯一的课程名称。';return}let c=db.courses.find(x=>x.id===ui.course);if(!c){c={id:uid()};db.courses.push(c)}Object.assign(c,{name,score:f.get('score').trim(),exam:f.get('exam').trim()});ui.course=c.id;save();return notice('课程资料已保存。')}
if(form.id==='model'){if(!/^https?:\/\//i.test(f.get('url'))||!f.get('model').trim()){ $('#status').textContent='请填写模型名称和有效的服务地址。';return}db.profile={provider:ui.provider,model:f.get('model').trim(),url:f.get('url').trim()};save();return notice('模型配置已保存。')}
if(form.id==='reminders'){db.reminders=f.has('enabled');db.defaultMinutes=Number(f.get('minutes'));save();return notice('提醒设置已保存。')}
}catch(err){$('#status').textContent=err.message}});
window.addEventListener('hashchange',()=>{const page=location.hash.slice(1);if(Object.hasOwn(pages,page))navigate(page)});
render();
