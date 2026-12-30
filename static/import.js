// Parsed after Mosaic has serialized its standalone shell. Never included in a story.
(() => {
 const dlg=$('dlg');
 let selection=[], ticket=null;
 document.title='Slideport · Import to Mosaic';
 const link='<div class="row"><button id="spHome">All sources</button><a style="color:var(--accent)" href="/">OMERO / PathViewer</a></div>';
 const files='<input hidden id="spFiles" type="file" multiple accept=".tif,.tiff,.svs,.vsi,.qptiff,.jpg,.jpeg,.png,.webp,.zip">'+
   '<input hidden id="spFolder" type="file" multiple webkitdirectory>';
 const fileTip='<p class="muted">SVS, QPTIFF and VSI use a temporary copy on this computer. For Olympus slides, choose the parent folder containing the .vsi and its matching _name_ folder.</p>';
 const names=f=>f.webkitRelativePath||f.name;
 const directory=f=>names(f).slice(0,-f.name.length);
 const bitmap=f=>/\.(jpe?g|png|webp)$/i.test(f.name);
 function menu(mode='files'){
  discard();
  const remote=mode==='minerva';
  modal(remote?'Slideport · Minerva story':mode==='folder'?'Slideport · Import folder':'Slideport · Import to Mosaic',link+
   (mode==='folder'?'<p>Select the top folder. Slideport lists supported images and exhibits recursively. Choose one to open, then use <b>Open</b> to return to the list.</p>':'')+
   (remote?urlInput():'<p>Open a source, adjust the view, then choose <b>Save as → Single HTML</b> or <b>ZIP package</b>.</p>')+
   '<div class="studio-grid">'+
   (remote?'':option('spChoose','image','Choose files','OME-TIFF, SVS, VSI, QPTIFF, PNG, JPEG, WebP or ZIP'))+
   option('spBrowse','folder','Import folder','Find images and Minerva exhibits in subfolders')+
   (remote?option('spZip','export','Open ZIP','Minerva exhibit and tiles'):option('spRemote','link','Minerva story','Fetch a URL or open a local story'))+
   option('spAuthor','book','Minerva Author','Pair a project JSON with its OME-TIFF')+'</div>'+
   (remote?'<p class="muted">For an offline exhibit, select its folder with all tile directories or a ZIP containing exhibit.json.</p>':fileTip)+
   files+'<div id="spList"></div>');
  $('spHome').onclick=()=>menu();
  $('spHome').hidden=!remote;
  if(remote){
   wireURL();
   $('spZip').onclick=()=>$('archive').click();
  }else{
   $('spChoose').onclick=()=>$('spFiles').click();
   $('spRemote').onclick=()=>menu('minerva');
  }
  $('spBrowse').onclick=()=>$('spFolder').click();
  $('spAuthor').onclick=()=>{studio('sources');$('pickAuthor').click()};
  for(const input of [$('spFiles'),$('spFolder')]) input.onchange=()=>{
   if(!input.files.length)return;
   selection=Array.from(input.files);
   input.value='';
   list(true);
  };
  if(selection.length)list(false);
  if(mode==='folder'){$('spBrowse').classList.add('primary');$('spBrowse').focus()}
 }
 function list(auto){
  const root=$('spList');
  root.replaceChildren();
  put('error','');
  const exhibits=new Set(selection.filter(f=>/^exhibit\.json$/i.test(f.name)).map(directory));
  const roots=new Set([...exhibits,...selection.filter(f=>/^index\.html?$/i.test(f.name)).map(directory)]);
  function isTile(f){
   if(!tileName.test(f.name))return false;
   const path=names(f);
   for(let i=-1;;){
    if(roots.has(path.slice(0,i+1)))return true;
    i=path.indexOf('/',i+1);
    if(i<0)return false;
   }
  }
  const items=selection.filter(f=>{
   if(names(f).split('/').some(p=>p.startsWith('.')||p==='__MACOSX'))return false;
   if(/^exhibit\.json$/i.test(f.name))return true;
   if(/^index\.html?$/i.test(f.name))return !exhibits.has(directory(f))&&f.size<=16e6;
   if(bitmap(f))return !isTile(f);
   return /\.(tiff?|svs|vsi|qptiff|zip)$/i.test(f.name);
  }).sort((a,b)=>names(a).localeCompare(names(b),undefined,{numeric:true}));
  if(!items.length)return put('error','No supported images or exhibits found. Include exhibit.json or index.html with its tiles, or choose image files.');

  root.innerHTML='<hr><div class="row"><b id="spCount"></b><button id="spClear">Clear selection</button></div>'+
   '<label>Filter by name or folder<input type="text" id="spSearch"></label><div id="spResults"></div>';
  $('spClear').onclick=()=>{selection=[];root.replaceChildren()};
  const render=()=>{
   const target=$('spResults'), query=$('spSearch').value.toLowerCase();
   const visible=items.filter(f=>names(f).toLowerCase().includes(query));
   target.replaceChildren();
   put('spCount',visible.length+' of '+items.length+' sources');
   if(visible.length>1&&visible.every(bitmap)){
    const b=document.createElement('button');
    b.textContent='Combine as aligned channels';b.onclick=()=>choose('images',visible);target.append(b);
   }
   for(const f of visible.slice(0,100)){
    const button=document.createElement('button');
    button.className='option';button.style.overflowWrap='anywhere';
    button.textContent=names(f);button.onclick=()=>open(f);target.append(button);
   }
   if(visible.length>100)target.append('Showing the first 100. Refine the filter to see more.');
  };
  $('spSearch').oninput=render;render();
  if(auto&&items.length===1)open(items[0]);
 }
 function choose(id,files){
  const dt=new DataTransfer();
  for(const f of files)dt.items.add(f);
  $(id).files=dt.files;
  return $(id).onchange({target:$(id)});
 }
 async function open(f){
  try{
   if(bitmap(f))return choose('images',[f]);
   if(/\.zip$/i.test(f.name))return choose('archive',[f]);
   if(/\.tiff?$/i.test(f.name))return loadSource(f);
   if(/\.(json|html?)$/i.test(f.name)){
    const prefix=directory(f), entries=new Map();
    for(const file of selection){
     const path=names(file);
     if(path.startsWith(prefix)&&tileName.test(path))entries.set(path.slice(prefix.length),file);
    }
    let config=f;
    if(/\.html?$/i.test(f.name)){
     const data=embeddedExhibit(await f.text());
     check(data,'Missing embedded exhibit. Choose a complete exhibit folder or use the original story URL.');
     config=new Blob([JSON.stringify(data)]);
    }
    check(config.size<=16e6,'Exhibit metadata exceeds 16 MB.');
    const local=readConfig((await config.text()).trim());
    prepareRemote(local,new URL(location.href));
    const image=local.Images[0];
    if(/^https?:\/\//i.test(image.Path)){
     // Match a saved remote directory to a local prefix, never contact it.
     const paths=new Set([...entries.keys()].map(k=>k.slice(0,k.lastIndexOf('/'))));
     const sources=[...(local.Channels||[]),...local.Groups].map(c=>c.Path).filter(Boolean);
     const candidates=new Set();
     for(const dir of paths)for(const layer of sources){
      if(dir===layer)candidates.add('');
      else if(dir.endsWith('/'+layer))candidates.add(dir.slice(0,-layer.length-1));
     }
     check(candidates.size===1,'Could not match the saved tile folders uniquely. Choose one complete exhibit or use the original URL.');
     image.Path=[...candidates][0];
    }
    entries.set('exhibit.json',new Blob([JSON.stringify(local)]));
    return await openPublished(entries);
   }
   await inspect(f);
  }catch(e){if(dlg.open)problem(e)}
 }
 async function post(name,body,key='',signal){
  const r=await fetch('/slides/'+name,{method:'POST',body,headers:{'X-Session':key},signal,keepalive:name==='discard'});
  if(!r.ok)throw Error((await r.json()).error||'Slide conversion failed.');
  return r;
 }
 function discard(key=ticket){
  if(key)post('discard','{}',key).catch(()=>{});
  if(key===ticket)ticket=null;
 }
 async function inspect(f){
  const kind=f.name.split('.').pop().toLowerCase();
  const base=directory(f)+'_'+f.name.slice(0,-4)+'_/';
  const parts=[f], manifest={kind,files:[['',f.size]]};
  if(kind==='vsi'){
   for(const file of selection){
    if(names(file).startsWith(base)&&/\.ets$/i.test(file.name)){
     manifest.files.push([names(file).slice(base.length),file.size]);
     parts.push(file);
    }
   }
   if(parts.length===1&&!confirm('No matching _name_/stackN/*.ets files selected. Continue only for a self-contained VSI. Otherwise cancel and choose Import folder.'))return;
  }
  const json=new TextEncoder().encode(JSON.stringify(manifest));
  const head=new DataView(new ArrayBuffer(4));head.setUint32(0,json.length);
  const blob=new Blob([head,json,...parts],{type:'application/octet-stream'});
  check(blob.size<=64*1024**3,'Choose a slide smaller than 64 GiB.');
  modal('Reading slide','<progress></progress><p id="spStatus"></p>');
  put('spStatus','Inspecting '+f.name+' · '+parts.length+' file(s) · '+(blob.size/1048576).toFixed(1)+' MiB on this computer');
  const pending=$('spStatus');
  if(!(await (await post('available','{}')).json()).available)
   throw Error('This installation needs the slide reader. Install requirements-slides.txt and restart Slideport.');
  if(!pending.isConnected||!dlg.open)return;
  const result=await (await post('stage',blob)).json();
  if(!pending.isConnected||!dlg.open)return discard(result.ticket);
  ticket=result.ticket;
  configure(f,kind,result.scenes);
 }
 function configure(f,kind,scenes){
  const fields=['x','y','w','h','z','t','factor'];
  const labels=['X','Y','Width','Height','Z (from 0)','Time (from 0)','Downsample by'];
  modal('Choose a slide region','<p id="spStatus"></p><label>Scene<select id="spScene"></select></label>'+
   '<div class="numbers">'+fields.map((k,i)=>'<label>'+labels[i]+'<input type="number" required id="sp-'+k+'"></label>').join('')+'</div>'+
   '<label><input type="checkbox" id="spRGB"> Keep RGB colors (8-bit brightfield)</label>'+
   '<p id="spSummary" class="muted"></p><div class="row"><button id="spBack">Back</button><button class="primary" id="spBuild">Continue</button></div>');
  const select=$('spScene'),rgb=$('spRGB');
  const spec=()=>scenes[select.selectedIndex];
  const settings=()=>Object.fromEntries(fields.map(k=>[k,$('sp-'+k).valueAsNumber]));
  function validate(){
   const s=spec(),{x,y,w,h,z,t,factor}=settings();
   const a=Math.max(1,Math.floor(w/factor)),b=Math.max(1,Math.floor(h/factor));
   const ok=fields.every(k=>$('sp-'+k).validity.valid)&&x+w<=s.w&&y+h<=s.h;
   const fits=a*b<=32e6&&a*b*s.c<=128e6&&(!rgb.checked||Math.max(a,b)<=16000);
   $('spBuild').disabled=!ok||!fits;
   put('spSummary',!ok?'Enter a region inside the slide and valid Z and time indices.':
    a+' × '+b+' px · '+s.c+' channels'+(fits?'':' · Increase downsampling or reduce the region to fit the viewer.'));
  }
  function reset(){
   const s=spec();
   put('spStatus',f.name+' · '+s.w+' × '+s.h+' px · '+(s.labels.filter(Boolean).join(', ')||s.c+' channels'));
   rgb.disabled=s.c!==3||!s.byte;
   rgb.checked=!rgb.disabled&&(kind==='svs'||(kind==='vsi'&&!s.labels.some(Boolean)));
   const limit=Math.min(32e6,128e6/s.c);
   const factor=Math.ceil(Math.max(1,Math.sqrt(s.w*s.h/limit),rgb.checked?Math.max(s.w,s.h)/16000:1));
   fields.forEach((k,i)=>{
    const el=$('sp-'+k);
    el.min=[0,0,1,1,0,0,1][i];el.max=[s.w-1,s.h-1,s.w,s.h,s.z-1,s.t-1,65536][i];
    el.value=[0,0,s.w,s.h,0,0,factor][i];el.oninput=validate;
   });
   validate();
  }
  scenes.forEach((s,i)=>select.add(new Option((i+1)+' · '+s.name+' · '+s.w+' × '+s.h,i)));
  select.onchange=reset;rgb.onchange=validate;reset();
  $('spBack').onclick=()=>menu();
  $('spBuild').onclick=async()=>{
   const s=spec(), cfg={...settings(),scene:select.selectedIndex,rgb:rgb.checked};
   const key=ticket;ticket=null;
   modal('Converting region','<progress id="spRender"></progress><p>Reading slide pixels on this computer…</p>');
   const pending=$('spRender');
   try{
    const blob=await (await post('render',JSON.stringify(cfg),key)).blob();
    if(!pending.isConnected||!dlg.open)return;
    const name=f.name.replace(/\.[^.]+$/,'');
    const file=new File([blob],name+(cfg.rgb?'.png':'.ome.tif'),{type:blob.type});
    if(!cfg.rgb)return loadSource(file);
    await choose('images',[file]);
    const dx=cfg.w/Math.max(1,Math.floor(cfg.w/cfg.factor)),dy=cfg.h/Math.max(1,Math.floor(cfg.h/cfg.factor));
    if($('mpp')&&s.spacing&&Math.abs(dx-dy)<.001*dx)$('mpp').value=s.spacing*dx;
   }catch(e){if(pending.isConnected&&dlg.open)problem(e)}
  };
 }
 $('open').onclick=()=>menu();
 $('open').title='Open Slideport sources or return to the selected folder';
 dlg.addEventListener('close',()=>{
  if(dlg.open)return;
  discard();
  if(!im)menu();
 });
 window.addEventListener('pagehide',()=>discard());
 menu(location.hash.slice(1));
})();
