'use strict';
const $ = id => document.getElementById(id);
let ticket='', cfg, info, rows=[], personal=false, generation=0, timer, step=0;
const fmt = n => n.toLocaleString('en-US');
const hms='https://omero.hms.harvard.edu';
const svgNS='http://www.w3.org/2000/svg';
for(let i=1;i<470;i++){
  const u=(i*0.618034)%1, a=i*7.13, r=1+Math.sin(i*32)*.28;
  const x=101+Math.cos(a)*Math.sqrt(u)*51*r, y=43+Math.sin(a)*Math.sqrt(u)*31*r;
  const dot=document.createElementNS(svgNS,'circle');
  for(const [k,v] of Object.entries({cx:x,cy:y,r:.5+u*1.4,fill:'currentColor',opacity:.3+.7*u}))dot.setAttribute(k,v);
  $('cells').append(dot);
}
function error(message=''){
  $('error').textContent=message;
  $('error').hidden=!message;
  if(message) $('error').scrollIntoView({block:'nearest'});
}
async function api(action,data={},key=ticket){
  let r;
  try {
    r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Session':key},body:JSON.stringify(data)});
  } catch {throw Error('The local launcher is unavailable. Keep it open and reconnect.')}
  const result=await r.json();
  if(!r.ok)throw Error(result.error||'Local request failed.');
  return result;
}
function show(index){
  step=index;
  error();
  document.querySelectorAll('nav span').forEach((s,i)=>{
    s.className=i===index?'current':i<index?'past':'';
    if(i===index)s.setAttribute('aria-current','step');else s.removeAttribute('aria-current');
  });
  $('intro').hidden=index>1;
  ['connection','source','editor','export'].forEach((id,i)=>$(id).hidden=index!==i);
  $('disconnect').hidden=!ticket;
  window.scrollTo(0,0);
}
function forget(){
  ticket='';$('ticket').value='';$('user').value='';$('password').value='';
  info=null; rows=[];$('rows').replaceChildren();$('image').value='';$('title').value='';
  $('preview').removeAttribute('src');$('storyname').textContent='';$('session').textContent='Local app';
  for(const k of ['roiStats','roiMessages','reportItems','roiResult'])$(k).replaceChildren();
  $('sets').replaceChildren();$('metadata').textContent='';$('search').value='';$('counts').textContent='';$('resolution').replaceChildren();
  clearTimeout(timer); generation++; show(0);
}
$('disconnect').onclick=()=>{
  if(step===3&&!confirm('End this session? Unfinished exports and temporary files will be removed.'))return;
  api('disconnect').catch(()=>{}); forget(); access(false);
};
window.addEventListener('pagehide',()=>{
  if(ticket)fetch('/api/disconnect',{method:'POST',headers:{'Content-Type':'application/json','X-Session':ticket},body:'{}',keepalive:true}).catch(()=>{});
  forget();
});
$('help').onclick=()=>$('guide').showModal();
$('dismiss').onclick=()=>$('guide').close();
function connectLabel(){
  $('connect').textContent=personal?'Sign in to OMERO →':'Continue with public access →';
}
async function access(signed){
  personal=signed;
  const seq=++generation;
  error();connectLabel();
  $('private').setAttribute('aria-pressed',signed);
  $('public').setAttribute('aria-pressed',!signed);
  $('credentials').hidden=!signed;
  $('instances').hidden=true;
  $('publicTip').hidden=signed;
  $('password').value='';
  $('user').required=$('password').required=signed;
  $('destination').textContent=$('base').value;
  $('connect').disabled=!cfg;
  if(!signed||!cfg)return;
  $('connect').disabled=true;
  $('connect').textContent='Checking server…';
  try{
    const r=await api('servers',{base:$('base').value});
    if(seq!==generation)return;
    $('instance').replaceChildren(...r.choices.map(c=>new Option(c.name+' · '+c.id,c.id)));
    $('instances').hidden=r.choices.length<2;
    $('connect').disabled=false;
  }catch(e){if(seq===generation)error(e.message+' Select Sign in to retry.')}
  finally{if(seq===generation)connectLabel();}
}
$('private').onclick=()=>access(true);
$('public').onclick=()=>access(false);
$('base').onchange=()=>access(personal);
$('login').onsubmit=async e=>{
  e.preventDefault();error();
  const button=$('connect'), base=$('base').value;
  if(button.disabled)return;
  const seq=generation;
  button.disabled=true;button.textContent='Connecting…';
  const data={base,private:personal};
  if(personal)Object.assign(data,{server:$('instance').value,username:$('user').value,password:$('password').value});
  $('password').value='';
  try{
    const req=api('connect',data);delete data.password;
    const r=await req;
    if(seq!==generation){api('disconnect',{},r.ticket).catch(()=>{});return;}
    ticket=r.ticket;$('user').value='';$('session').textContent=r.account;
    $('host').textContent='Source server · '+base;
    $('roiExample').hidden=$('pvExample').hidden=$('example').hidden=base!==hms;
    show(1);$('image').focus();
  }catch(e){if(seq===generation)error(e.message);}
  finally{if(seq===generation){button.disabled=false;connectLabel();}}
};
$('roiExample').onclick=()=>{$('image').value=hms+'/pathviewer/viewer/#?slide=1604831&q_dataset=17116&rotate=0&cgs=54604&x=17404&y=16675&t=0&z=0&zoom=5.727&tabs=SD&c0=1FF00000-FF&c1=100FF000-FF&c2=10000FF0-FF&cg=0,0,0&gc=0';$('load').focus();};
$('pvExample').onclick=()=>{$('image').value=hms+'/pathviewer/viewer/#?slide=1917571&q_dataset=23166&tabs=VD&cgs=120759&x=18916&y=16110&t=0&z=0&zoom=5.676&rotate=0';$('load').focus();};
$('example').onclick=()=>{$('image').value=hms+'/webclient/?show=image-2163657';$('load').focus();};
$('lookup').onsubmit=async e=>{
  e.preventDefault();error();
  const seq=generation;
  $('load').disabled=true;$('load').textContent='Reading image metadata…';
  try{
    const d=await api('inspect',{source:$('image').value});
    if(seq!==generation)return;
    info=d;build();show(2);
    $('preview').hidden=true;$('previewText').hidden=false;$('previewText').textContent='Loading thumbnail…';
    api('preview',{id:d.id}).then(r=>{
      if(info!==d)return;
      $('preview').src='data:image/jpeg;base64,'+r.jpeg;
      $('preview').hidden=false;$('previewText').hidden=true;
    }).catch(()=>{if(info===d)$('previewText').textContent='Thumbnail unavailable';});
  }catch(e){if(seq===generation)error(e.message);}
  finally{$('load').disabled=false;$('load').textContent='Load image →';}
};
$('back').onclick=()=>show(1);
function showIssues(report,section,list){
  $(section).open=false;
  $(section).hidden=!report?.details.length;
  $(list).replaceChildren();
  if(!report)return;
  for(const msg of report.details){
    const elem=document.createElement('p');elem.textContent=msg;$(list).append(elem);
  }
  const extra=report.skipped+report.warnings-report.details.length;
  if(extra>0)$(list).append(document.createTextNode(extra+' more issues.'));
}
function displayAnnotations(s){
  const include=$('includeROIs');
  include.disabled=!s.valid;
  include.checked=s.valid>0;
  $('authors').checked=false;
  $('authorOption').hidden=!s.authors;
  $('layerBy').value='category';
  $('layerBy').querySelector('[value=author]').disabled=!s.authors;
  $('roiStats').textContent=s.source==='Unavailable'?'ROI lookup unavailable. Image export is still available.':
    s.rois+' ROIs · '+s.valid+' supported · '+s.skipped+' skipped'+(s.valid?' · '+Object.entries(s.types).map(([k,v])=>v+' '+k+(v===1?'':'s')).join(', '):'')+' · '+s.source;
  $('roiPrivacy').textContent=(s.authors?'':'Author information unavailable. ')+
    (s.unnamed?'Using ROI IDs for '+s.unnamed+' unnamed '+(s.unnamed===1?'shape. ':'shapes. '):'')+
    'Includes available labels and descriptions for matching planes and channels.';
  showIssues(s,'roiWarnings','roiMessages');
  include.onchange=()=>{$('roiOptions').hidden=!include.checked};
  include.onchange();
  $('layerBy').onchange=()=>{if($('layerBy').value==='author')$('authors').checked=true};
  $('authors').onchange=()=>{if(!$('authors').checked&&$('layerBy').value==='author')$('layerBy').value='category'};
}

function build(){
  const d=info;
  $('title').value=d.name;
  $('metadata').textContent='ID '+d.id+'  ·  '+fmt(d.width)+' × '+fmt(d.height)+' px  ·  '+d.channels.length+' channels'+(d.mpp?'  ·  '+Number(d.mpp.toPrecision(4))+' µm/px':'');
  $('resolution').replaceChildren(...d.levels.map(l=>new Option(fmt(l.width)+' × '+fmt(l.height)+' px'+(l.scale===1?' · Original':' · 1/'+Number(l.scale.toPrecision(4))),l.index)));
  const recommended=d.levels.find(l=>l.width*l.height*d.channels.length<=65000000 && l.count*d.channels.length<=cfg.maxTiles)||d.levels.at(-1);
  $('resolution').value=recommended.index;
  $('flipH').checked=$('flipV').checked=false;
  $('planes').hidden=d.nz===1&&d.nt===1;
  for(const key of ['z','t']){
    $(key).max=d['n'+key];
    $(key).value=d[key]+1;
  }
  displayAnnotations(d.roiSummary);
  const sets=d.groupSets, saved=sets.length>0;
  $('grouping').hidden=saved;
  for(const id of ['onHeader','sets','restore'])$(id).hidden=!saved;
  $('groupHeader').hidden=saved;
  $('sets').replaceChildren(...sets.map(s=>new Option('PathViewer · '+s.id,s.id)));
  if(saved&&!d.selectedSet)$('sets').prepend(new Option('Choose a saved set',''));
  $('sets').value=d.selectedSet||'';
  $('sets').disabled=sets.length===1;
  renderRows();
}
function renderRows(){
  const d=info, source=d.groupSets.find(s=>s.id===$('sets').value);
  const needsChoice=d.groupSets.length&&!source;
  $('inference').classList.toggle('warn',!!(d.groupWarning||needsChoice));
  $('inference').textContent=needsChoice?'Multiple saved sets found. Choose the PathViewer configuration to export.':
    source?'Saved PathViewer groups. Include keeps a marker in the file. On controls its initial visibility in each group.':
    (d.groupWarning?d.groupWarning+' ':'')+(d.inferred?'Cycles inferred from nuclear markers. ':'Suggested groups of five. ')+'Check the assignments before export.';
  $('search').value='';$('grouping').value='auto';$('rows').replaceChildren();
  $('rows').parentElement.scrollTop=0;
  const stack=needsChoice?[]:source?source.groups.flatMap((g,i)=>g.members.map(m=>({
    ...d.channels[m.n-1],...m,group:g.name,sourceGroup:i
  }))):d.channels;
  $('caveat').textContent='The thumbnail shows the server view. Export uses linear grayscale JPEGs.'+
    (stack.some(c=>c.approx)?' Some source LUTs, nonlinear or inverted settings cannot be reproduced.':'')+
    (source?.groups.some(g=>g.unnamed)?' Unassigned holds the unnamed PathViewer group.':'');
  let groupInput, header;
  rows=stack.map((c,i)=>{
    if(source && stack[i-1]?.sourceGroup!==c.sourceGroup){
      const section=$('rows').insertRow();section.className='setRow';
      const cell=section.insertCell();cell.colSpan=5;
      const bar=document.createElement('div');bar.className='row';
      groupInput=document.createElement('input');groupInput.value=c.group;groupInput.maxLength=160;
      groupInput.setAttribute('aria-label','Group name · '+c.group);
      const summary=document.createElement('span'),toggle=document.createElement('button');
      toggle.className='link';
      toggle.onclick=()=>{
        const members=rows.filter(r=>r.c.sourceGroup===c.sourceGroup&&r.checked.checked);
        const on=members.some(r=>!r.visible.checked);
        for(const r of members)r.visible.checked=on;
        estimate();
      };
      bar.append(groupInput,summary,toggle);cell.append(bar);
      header={section,summary,toggle};
    }
    const tr=$('rows').insertRow();
    if(source)tr.className='saved';
    function input(name,type,value){
      const el=document.createElement('input');el.type=type;
      el.setAttribute('aria-label',name+' · '+c.name+' · '+c.n+' · '+c.group);
      if(type==='number')el.step='any';
      el.value=value;tr.insertCell().append(el);return el;
    }
    const checked=input('Include','checkbox',c.n);
    checked.checked=true;
    const label=document.createElement('label');
    label.append(checked,document.createTextNode(c.n+'. '+c.name));
    tr.cells[0].append(label);
    const visible=source?input('On','checkbox',c.n):null;
    if(visible)visible.checked=c.active;
    const color=input('Color','color','#'+c.color);
    const lo=input('Minimum','number',c.lo);
    const hi=input('Maximum','number',c.hi);
    const group=source?groupInput:input('Group','text',c.group);
    group.maxLength=160;
    if(!source)group.oninput=()=>{$('grouping').value='custom';};
    return {tr,c,checked,color,lo,hi,group,visible,header};
  });
  estimate();
}
$('restore').onclick=renderRows;
$('sets').onchange=renderRows;
$('grouping').onchange=()=>{
  for(const {c,group} of rows)group.value=({auto:c.group,one:'Overview',four:'Group '+Math.ceil(c.n/4),single:'Ch '+c.n+' · '+c.name})[$('grouping').value].slice(0,160);
  estimate();
};
$('search').oninput=()=>{
  const q=$('search').value.trim().toLowerCase();
  for(const {c,tr,group,header} of rows){
    tr.hidden=!(c.n+'. '+c.name+' '+group.value).toLowerCase().includes(q);
    if(header)header.section.hidden=true;
  }
  for(const r of rows)if(r.header&&!r.tr.hidden)r.header.section.hidden=false;
};
for(const id of ['all','none','active'])$(id).onclick=()=>{
  for(const row of rows)row.checked.checked=id==='all'||(id==='active'&&row.c.active);
  estimate();
};
function selection(){
  return rows.filter(r=>r.checked.checked).map(r=>({n:r.c.n,color:r.color.value.slice(1),lo:r.lo.valueAsNumber,hi:r.hi.valueAsNumber,group:r.group.value.trim(),
    sourceGroup:r.c.sourceGroup,active:r.visible?.checked??true}));
}
function estimate(){
  const selected=selection(),l=info.levels.find(l=>l.index===+$('resolution').value);
  const markers=new Set(selected.map(c=>c.n)).size;
  const count=new Set(selected.map(c=>[c.n,c.lo,c.hi].join('/'))).size*l.count;
  const groups=new Set(selected.map(c=>c.group)).size;
  const members=new Map();
  for(const r of rows){
    if(!r.header)continue;
    r.tr.classList.toggle('omitted',!r.checked.checked);
    for(const el of [r.visible,r.color,r.lo,r.hi])el.disabled=!r.checked.checked;
    if(!members.has(r.header))members.set(r.header,[]);
    if(r.checked.checked)members.get(r.header).push(r);
  }
  for(const [h,items] of members){
    const on=items.filter(r=>r.visible.checked).length;
    h.summary.textContent=on+' of '+items.length+' on';
    h.toggle.disabled=!items.length;
    h.toggle.textContent=on===items.length?'Hide all':'Show all';
  }
  const problem=selected.find(c=>!c.group||!(c.lo<c.hi));
  $('estimate').textContent=markers+(markers===1?' channel · ':' channels · ')+groups+(groups===1?' waypoint':' waypoints');
  let reason='';
  if(info.groupSets.length&&!$('sets').value)reason='Choose a saved configuration.';
  else if(!selected.length)reason='Select at least one marker.';
  else if(problem)reason='Check the group and range for channel '+problem.n+'.';
  else if(members.size&&new Set(selected.map(c=>c.sourceGroup)).size!==groups)reason='Give each saved group a unique name.';
  else if(count>cfg.maxTiles)reason='Too many tiles. Choose a smaller resolution or fewer channels.';
  else if(!$('title').value.trim())reason='Enter a title.';
  else if(['z','t'].some(k=>!$(k).checkValidity()||!$(k).value))reason='Check the Z plane and time point.';
  const off=[...members.values()].filter(rs=>rs.length&&rs.every(r=>!r.visible.checked)).length;
  $('detail').textContent=fmt(count)+(count===1?' tile · ':' tiles · ')+(reason||
    (off?off+' group'+(off>1?'s start':' starts')+' with all markers off. Use Show all to change visibility.':'500 MB tile limit. The final HTML can be larger.'));
  $('create').disabled=!!reason;
}
$('editor').addEventListener('input',estimate);
$('create').onclick=async()=>{
  const seq=generation;
  $('create').disabled=true;error();
  const data={id:info.id,flipH:$('flipH').checked,flipV:$('flipV').checked,includeROIs:$('includeROIs').checked,
    roiOptions:{layer:$('layerBy').value,authors:$('authors').checked},title:$('title').value,level:+$('resolution').value,z:+$('z').value-1,t:+$('t').value-1,groupSet:$('sets').value||null,channels:selection()};
  try{
    const state=await api('export',data);
    if(seq!==generation)return;
    show(3);$('storyname').textContent=data.title;
    $('done').hidden=true;$('cancel').hidden=false;$('cancel').disabled=false;$('cancel').textContent='Cancel export';
    report(state,seq);
  }catch(e){if(seq===generation)error(e.message);}
  finally{$('create').disabled=false;}
};
function report(s,seq){
  if(seq!==generation)return;
  if(s.state==='error'){show(2);error(s.message);return;}
  $('phase').textContent=s.phase;
  $('progress').max=s.total||1;$('progress').value=s.count;
  $('counts').textContent=s.count+' / '+s.total+' tiles · '+(s.size/1e6).toFixed(1)+' MB received';
  if(s.state==='done'){
    const r=s.roiReport;
    $('roiResult').textContent=r?r.imported+' source shapes included · '+r.skipped+' skipped · '+r.copies+' waypoint marks':'Annotations excluded';
    showIssues(r||info.roiSummary,'roiReport','reportItems');
    $('phase').textContent='Your story is ready';
    $('counts').textContent=s.total+(s.total===1?' tile · ':' tiles · ')+(s.bytes/1e6).toFixed(1)+' MB standalone HTML';
    $('cancel').hidden=true;$('done').hidden=false;$('ticket').value=ticket;return;
  }
  timer=setTimeout(async()=>{
    try{report(await api('status'),seq);}
    catch(e){if(seq===generation){show(2);error(e.message);}}
  },650);
}
$('cancel').onclick=async()=>{
  $('cancel').disabled=true;$('cancel').textContent='Canceling…';
  try{await api('cancel');}catch(e){error(e.message);}
};
$('edit').onclick=()=>show(2);
show(0);
api('config').then(r=>{
  cfg=r;$('base').replaceChildren(...r.hosts.map(h=>new Option(h,h)));access(personal);
}).catch(e=>error(e.message));

// Read the selected story locally. Only the current trusted template is fetched.
$('upgrade').onclick=()=>$('legacy').click();
$('legacy').onchange=async()=>{
  const file=$('legacy').files[0];
  if(!file)return;
  const status=$('upgradeStatus');
  $('upgrade').disabled=true;
  status.textContent='Checking story settings and image tiles…';
  try{
    const response=await fetch('/viewer.tpl');
    if(!response.ok)throw Error('Cannot load the Slideport viewer. Restart the local app.');
    const template=await response.text();
    requireThat(template.split('__PAYLOAD__').length===2,'Invalid Slideport viewer.');
    const copy=await upgradeFile(file,template,ex=>{
      requireThat(ex.Images?.length===1 && ex.Channels?.length && ex.Groups?.length &&
        ex.Stories?.some(s=>s.Waypoints?.length),'Select an embedded Slideport story.');
    });
    const link=document.createElement('a');
    link.download=file.name.replace(/\.html?$/i,'')+'-Slideport-1.3.html';
    link.href=URL.createObjectURL(copy);
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),60000);
    status.textContent='Open the downloaded copy to check your annotations. The original file is unchanged.';
  }catch(e){
    status.textContent='Upgrade failed. '+e.message;
  }finally{
    $('upgrade').disabled=false;
    $('legacy').value='';
  }
};
