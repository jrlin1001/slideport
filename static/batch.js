// Only the local launcher loads this file, after Mosaic has captured its offline shell.
// Keep the active viewer untouched. Each iteration holds one story until its write closes.
function slideportBatch(inputs,{names,bitmap,scanner,back}){
 const dlg=$('dlg');
 const count=inputs.length;
 const relative=f=>f.webkitRelativePath?f.webkitRelativePath.split('/').slice(1).join('/'):f.name;
 const example=inputs[0];
 const folder=example.webkitRelativePath?.split('/')[0];
 const results=[];
 let output,stopping=false;

 modal('Batch convert images',
  '<div id="batchSetup"><strong id="batchSource"></strong><p id="batchExample" class="muted" style="overflow-wrap:anywhere"></p>'+
  '<p>One HTML file per image, preserving subfolders. Existing files are skipped. Exhibits, individual exhibit tiles and ZIP archives are excluded.</p>'+
  '<details><summary>Automatic settings</summary><p>All channels, four per panel, with per-image percentile contrast. Large slides are reduced to fit. Scanner files use the first scene, Z slice and time point. PNG, JPEG and WebP files stay separate.</p>'+
  '<p>VSI with external pixels requires the matching companion folder. Check the scale and channel names before sharing. Original files stay unchanged.</p></details>'+
  '<p><button id="batchChoose">Choose output folder</button></p><p id="batchDestination" style="overflow-wrap:anywhere"></p></div>'+
  '<div id="batchProgress" hidden><b id="batchCurrent" style="overflow-wrap:anywhere"></b><progress id="batchMeter" style="width:100%"></progress>'+
  '<p id="batchStats" role="status"></p><div id="batchLog" style="max-height:32vh;overflow:auto;overflow-wrap:anywhere"></div></div>'+
  '<div class="row spread" style="margin-top:16px;flex-wrap:wrap"><button id="batchBack">Back to files</button>'+
  '<button id="batchReport" hidden>Save CSV report</button><button id="batchStop" hidden>Stop after current</button>'+
  '<button id="batchStart" class="primary" disabled>Convert all</button></div>');
 put('batchSource',count+(count===1?' image':' images')+(folder?' in '+folder:' selected'));
 put('batchExample','Example output · '+relative(example)+'.html');
 $('batchMeter').max=count;
 $('batchBack').onclick=back;
 if(typeof window.showDirectoryPicker!=='function'){
  $('batchChoose').disabled=true;
  put('error','Use desktop Chrome or Edge at the address printed by the local Slideport launcher. Batch conversion requires folder write access.');
  return;
 }
 $('batchChoose').onclick=async()=>{
  put('error','');
  try{
   output=await window.showDirectoryPicker({id:'slideport-output',mode:'readwrite'});
   put('batchDestination','Save in '+(output.name||'selected folder'));
   $('batchStart').disabled=false;
  }catch(e){
   if(e.name!=='AbortError')put('error','Choose a writable output folder. '+e.message);
  }
 };
 $('batchStart').onclick=run;
 $('batchStop').onclick=()=>{
  stopping=true;
  $('batchStop').disabled=true;
  put('batchStop','Stopping after this image…');
 };
 $('batchReport').onclick=()=>{
  const quote=value=>{
   const text=String(value);
   return '"'+(/^\s*[=+@-]/.test(text)?"'":'')+text.replaceAll('"','""')+'"';
  };
  const lines=[['Input','Output','Status','Details'],...results];
  saveFile(new Blob(['\uFEFF',lines.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}),'Slideport-batch.csv');
 };

 async function fromOME(file,title,progress){
  const src=await readOME(file),jobs=src.planes;
  check(jobs.length<=512,'More than 512 channels. Select a subset in Local files.');
  // Power-of-two steps keep the reducedPlane sampling grid aligned to tile boundaries.
  let factor=1;
  const pixels=()=>Math.ceil(src.w/factor)*Math.ceil(src.h/factor);
  while(pixels()>32e6||pixels()*jobs.length>128e6){
   factor*=2;
   check(factor<=2048,'Image too large. Convert a smaller region in Local files.');
  }
  const region={x:0,y:0,w:Math.ceil(src.w/factor),h:Math.ceil(src.h/factor)};
  const groups=[];
  for(let i=0;i<jobs.length;i+=4){
   const panel=jobs.slice(i,i+4);
   groups.push({Name:'Panel '+(groups.length+1),Channels:panel.map(c=>c.label),Colors:panel.map(c=>c.color)});
  }
  const plan={jobs,groups,first:groups[0].Name,waypoints:groups.map(g=>({
   Name:g.Name,Description:g.Channels.join(' · '),Group:g.Name,MosaicFit:true
  }))};
  const {d,map}=await convertOME(src,plan,region,[1,99.9],title,src.mpp*factor,
    (i,label)=>progress(i<jobs.length?'Channel '+(i+1)+' of '+jobs.length+' · '+label:'Preparing tiles'),factor);
  return {d,map,factor,multiple:src.multiple};
 }
 async function fromBitmap(file,title,mpp){
  const ext=file.name.split('.').pop().toLowerCase().replace('jpg','jpeg');
  check(file.size<=HTML_LIMIT,'Image exceeds 500 MB.');
  const image=await createImageBitmap(file);
  const {width:w,height:h}=image;
  image.close();
  check(w*h<=100e6&&Math.max(w,h)<=16000,'Image exceeds 100 MP or 16,000 px per side.');
  const d={Title:title,PixelsPerMicron:mpp?1/mpp:0,
   Images:[{Name:'Image',Path:'images',Width:w,Height:h,MaxLevel:0,TileSize:[w,h]}],
   Channels:[{Name:title,Path:'c0',Rendered:true}],
   Groups:[{Name:'Composite',Channels:[title],Colors:[palette[0]]}],
   Stories:[{Name:title,Waypoints:[{Name:'Overview',Group:'Composite',MosaicFit:true}]}]};
  return {d,map:new Map([['images/c0/0_0_0.'+ext,file]]),factor:1};
 }
 async function convert(input,progress){
  const title=input.name.replace(/(\.ome)?\.[^.]+$/i,'').trim()||'Image';
  const source=/\.(svs|qptiff|vsi)$/i.test(input.name)?await scanner(input,progress):
   {file:input,factor:1,notes:[],mpp:0};
  const {d,map,factor,multiple}=bitmap(source.file)?await fromBitmap(source.file,title,source.mpp):
   await fromOME(source.file,title,progress);
  const rows=Array.from(map,([key,value])=>[key,{key,value}]);
  const bytes=rows.reduce((total,[,tile])=>total+tile.value.size,0);
  check(bytes<=HTML_LIMIT,'More than 500 MB of tiles. Use a smaller region or fewer markers.');
  progress('Embedding images');
  const html=await embeddedHTML(d,rows,bytes);
  put('error','');
  const image=d.Images[0], notes=source.notes;
  const reduction=source.factor*factor;
  if(reduction>1)notes.push('Reduced by '+reduction+'×');
  if(multiple)notes.push('First series only');
  if(!d.PixelsPerMicron)notes.push('Uncalibrated');
  const detail=[image.Width+' × '+image.Height+' px',d.Channels.length+' ch',(html.size/1e6).toFixed(1)+' MB',...notes].join(' · ');
  return {html,detail};
 }
 async function exists(dir,name){
  try{await dir.getFileHandle(name);return true}
  catch(e){if(e.name==='NotFoundError')return false;throw e}
 }
 async function save(dir,name,blob){
  // Check again after rendering in case a collaborator has just added the story.
  if(await exists(dir,name))return false;
  const file=await dir.getFileHandle(name,{create:true});
  if((await file.getFile()).size)return false;
  let stream;
  try{
   stream=await file.createWritable({mode:'exclusive'});
   if((await file.getFile()).size){await stream.abort();return false}
   await stream.write(blob);
   await stream.close();
  }catch(e){
   if(stream)await stream.abort().catch(()=>{});
   // Do not leave a failed empty placeholder that would be skipped on retry.
   try{
    const current=await dir.getFileHandle(name);
    if(await current.isSameEntry(file)&&!(await current.getFile()).size)await dir.removeEntry(name);
   }catch{}
   throw e;
  }
  return true;
 }
 async function process(input,index){
  const path=relative(input)+'.html';
  const progress=phase=>put('batchCurrent',(index+1)+' / '+count+' · '+names(input)+' · '+phase);
  progress('Checking destination');
  try{
   const parts=path.split('/'),name=parts.pop();
   let dir=output;
   for(const component of parts)dir=await dir.getDirectoryHandle(component,{create:true});
   if(!await exists(dir,name)){
    progress('Reading image');
    const {html,detail}=await convert(input,progress);
    progress('Saving');
    if(await save(dir,name,html))return [names(input),path,'Saved',detail];
   }
   return [names(input),path,'Skipped','Output already exists'];
  }catch(e){
   return [names(input),path,'Failed',e.message||'Could not convert this image.'];
  }
 }
 async function run(){
  $('batchStart').disabled=true;
  $('batchSetup').hidden=$('batchStart').hidden=$('batchBack').hidden=true;
  $('close').disabled=true;
  $('batchProgress').hidden=$('batchStop').hidden=false;
  dlg.oncancel=e=>e.preventDefault();
  const warn=e=>{e.preventDefault();e.returnValue=''};
  window.addEventListener('beforeunload',warn);
  const total={Saved:0,Skipped:0,Failed:0};
  const log=$('batchLog');
  try{
   for(const [i,input] of inputs.entries()){
    if(stopping)break;
    const result=await process(input,i);
    results.push(result);
    const [file,path,status,detail]=result;
    total[status]++;
    $('batchMeter').value=results.length;
    put('error','');
    put('batchStats',total.Saved+' saved · '+total.Skipped+' skipped · '+total.Failed+' failed');
    const row=document.createElement('p');
    row.textContent=status+' · '+(status==='Saved'?path:file)+' — '+detail;
    if(status==='Failed')row.style.color='#ffabab';
    log.prepend(row);
    if(log.children.length>100)log.lastChild.remove();
   }
   const remaining=count-results.length;
   put('batchCurrent',(remaining?'Stopped · '+remaining+' left':'Finished')+' · '+(output.name||'selected folder'));
   for(let i=results.length;i<count;i++)results.push([names(inputs[i]),'','Not run','Stopped by user']);
   if(results.length>100)log.append('See the CSV report for all results.');
  }finally{
   window.removeEventListener('beforeunload',warn);
   dlg.oncancel=null;
   $('close').disabled=false;
   $('batchBack').hidden=$('batchReport').hidden=false;
   $('batchStop').hidden=true;
  }
 }
}
