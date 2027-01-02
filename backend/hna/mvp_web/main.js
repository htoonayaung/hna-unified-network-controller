"use strict";
const $=id=>document.getElementById(id);
const svgNS="http://www.w3.org/2000/svg";
let token="", data=null, selected=null, preview=null, generation=0, detailGeneration=0, planGeneration=0;
const text=(el,value)=>{el.textContent=String(value??"—");return el;};
function el(tag,content,cls){const n=document.createElement(tag);if(content!==undefined)text(n,content);if(cls)n.className=cls;return n;}
function svg(tag,attrs={}){const n=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));return n;}
const names=()=>new Map(data.devices.map(d=>[d.id,d.name]));
const name=id=>names().get(id)||"Unknown";
const mbps=n=>n===null||n===undefined?"Unknown":(n/1e6).toLocaleString("en-US")+" Mbps";
function clock(){$("clock").textContent=new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});}
clock();setInterval(clock,10000);

async function api(path,options={}){
 const response=await fetch(path,{...options,cache:"no-store",credentials:"omit",headers:{"Authorization":"Bearer "+token,...(options.headers||{})}});
 if(!response.ok){const p=await response.json().catch(()=>({}));throw new Error(p.message||p.detail||"Request failed ("+response.status+")");}
 return response.json();
}
function lock(){
 generation++;detailGeneration++;planGeneration++;token="";data=null;preview=null;selected=null;
 $("workspace").hidden=true;$("signin").hidden=false;$("logout").hidden=true;
 $("token").value="";$("login-error").textContent="";$("plan-error").textContent="";
 for(const id of ["topology","device-detail","tunnels","inventory","result","notes"])$(id).replaceChildren();
}
$("logout").addEventListener("click",lock);
$("login-form").addEventListener("submit",async e=>{
 e.preventDefault();const run=++generation;token=$("token").value.trim();$("token").value="";text($("login-error"),"");
 try{let payload=await api("/api/v1/live/state");if(payload.mode==="UNAVAILABLE"&&payload.source!=="none")payload=await api("/api/v1/mvp/state");if(run!==generation)return;initialize(payload);$("signin").hidden=true;$("workspace").hidden=false;$("logout").hidden=false;}
 catch(err){if(run!==generation)return;token="";text($("login-error"),err.message);}
});
function initialize(payload){
 data=payload;preview=null;selected=null;detailGeneration++;planGeneration++;
 text($("m-routers"),data.devices.length);
 text($("m-links"),new Set(data.snapshot.links.map(e=>e.physical_id)).size);
 text($("m-tunnels"),data.tunnels.length);
 text($("fixture-rev"),data.mode+" · "+(data.revision||""));document.body.dataset.mode=data.mode;
 text($("inventory-count"),data.devices.length+" devices · "+data.mode);
 for(const [id,defaultName] of [["src","R1"],["dst","R10"]]){
  const select=$(id);select.replaceChildren();
  for(const d of data.devices){const opt=el("option",d.name);opt.value=d.id;opt.selected=d.name===defaultName;select.append(opt);}
 }
 $("result").replaceChildren(el("p","Preview uses the server's CSPF engine. No reservation or router changes.","sub"));
 $("device-detail").replaceChildren(el("span","DEVICE INSPECTOR","eyebrow"),el("p","Select a router to inspect outgoing links and configured tunnel intent."));
 text($("link-info"),"Select a router or link to inspect.");
 text($("plan-error"),"");$("calculate").disabled=data.mode==="UNAVAILABLE"||data.mode==="STALE";
 renderGraph();renderTables();
 $("notes").replaceChildren(...data.notes.map(n=>el("div",n)));
}
$("refresh").addEventListener("click",async()=>{
 const run=++generation;detailGeneration++;planGeneration++;
 try{let payload=await api("/api/v1/live/state");if(payload.mode==="UNAVAILABLE"&&payload.source!=="none")payload=await api("/api/v1/mvp/state");if(run===generation)initialize(payload);}
 catch(err){if(run===generation)text($("plan-error"),err.message);}
});
function renderGraph(){
 const graph=$("topology");graph.replaceChildren();
 const defs=svg("defs");const pattern=svg("pattern",{id:"grid",width:24,height:24,patternUnits:"userSpaceOnUse"});pattern.append(svg("circle",{cx:1,cy:1,r:1,fill:"#527089",opacity:.19}));defs.append(pattern);graph.append(defs,svg("rect",{width:940,height:450,fill:"url(#grid)"}));
 const map=new Map(data.devices.map(d=>[d.id,d]));const byPhysical=new Map();
 data.snapshot.links.forEach(e=>{if(!byPhysical.has(e.physical_id))byPhysical.set(e.physical_id,[]);byPhysical.get(e.physical_id).push(e);});
 const routeSets={primary:new Set(preview?.primary?.edge_ids||[]),backup:new Set(preview?.backup?.edge_ids||[])};
 const base=svg("g"), paths=svg("g"), labels=svg("g"), hits=svg("g"),nodes=svg("g");
 for(const edges of byPhysical.values()){
  const edge=edges[0],a=map.get(edge.src),b=map.get(edge.dst);
  if(!a||!b)continue;
  const geom={x1:a.x,y1:a.y,x2:b.x,y2:b.y};
  const eligible=edges.every(e=>e.state==="up"&&e.quality==="verified"&&e.unreserved_bps[7]!==null);
  base.append(svg("line",{...geom,class:"edge"+(eligible?"":" unavailable")}));
  for(const type of ["primary","backup"]){
   if(edges.some(e=>routeSets[type].has(e.id))) paths.append(svg("line",{...geom,class:"path-"+type}));
  }
  const cost=svg("text",{x:(a.x+b.x)/2,y:(a.y+b.y)/2-5,class:"edge-cost"});
  text(cost,edges.every(e=>e.metric===edge.metric)?edge.metric:"↔");labels.append(cost);
  const hit=svg("line",{...geom,class:"edge-hit",tabindex:0,role:"button","aria-label":a.name+" to "+b.name+" link"});
  const inspect=()=>text($("link-info"),edges.map(e=>name(e.src)+" → "+name(e.dst)+": cost "+e.metric+" · "+e.state+" / "+e.quality+" · priority 7 available "+mbps(e.unreserved_bps[7])).join(" | "));
  hit.addEventListener("click",inspect);hit.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();inspect();}});hits.append(hit);
 }
 for(const d of data.devices){
  const g=svg("g",{class:"node"+(selected===d.id?" selected":""),tabindex:0,role:"button","aria-label":"Inspect "+d.name,"aria-pressed":String(selected===d.id),transform:"translate("+d.x+" "+d.y+")"});
  g.append(svg("circle",{r:34,class:"node-halo"}),svg("circle",{r:24,class:"node-ring"}),svg("circle",{r:10,class:"node-core"}));
  const label=svg("text",{y:48,class:"node-label"});text(label,d.name);
  const role=svg("text",{y:61,class:"node-role"});text(role,d.role);
  g.append(label,role);
  g.addEventListener("click",()=>selectDevice(d.id));
  g.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();selectDevice(d.id);}});
  nodes.append(g);
 }
 graph.append(base,paths,labels,hits,nodes);
}
async function selectDevice(id){
 selected=id;const run=++detailGeneration;renderGraph();
 $("device-detail").replaceChildren(el("span","DEVICE INSPECTOR","eyebrow"),el("p","Loading "+name(id)+"…"));
 try{
  const p=await api((data.mode==="SYNTHETIC"?"/api/v1/mvp/devices/":"/api/v1/live/devices/")+encodeURIComponent(id));
  if(run!==detailGeneration||!data)return;
  const d=p.device,header=el("div",undefined,"detail-row");
  for(const [k,v] of [["Router",d.name],["Role",d.role],["Platform",d.vendor],["Management",d.management_status],["Tunnel intents",p.tunnels.length]]){
   const item=el("span",k);item.append(el("b",v));header.append(item);
  }
  const links=el("div",undefined,"detail-links");
  for(const edge of p.outgoing_links)links.append(el("span","→ "+name(edge.dst)+" · cost "+edge.metric+" · "+edge.state+" / "+edge.quality+" · "+mbps(edge.unreserved_bps[7]),"chip"+(edge.state!=="up"||edge.quality!=="verified"?" warn":"")));
  $("device-detail").replaceChildren(el("span","DEVICE INSPECTOR · "+data.mode,"eyebrow"),header,links);
 }catch(err){if(run===detailGeneration)text($("device-detail"),err.message);}
}
function renderTables(){
 const rows=$("tunnels");rows.replaceChildren();
 for(const t of data.tunnels){
  const r=el("tr");
  for(const [v,c] of [[t.id,""],[name(t.headend),""],[name(t.tailend),""],[(t.configured_nodes||[]).map(name).join(" → ")||"—","intent"],[t.operational_state,"intent"]])r.append(el("td",v,c));
  rows.append(r);
 }
 const inv=$("inventory");inv.replaceChildren();
 for(const d of data.devices){
  const b=el("button");b.type="button";b.append(el("i"),el("strong",d.name),el("span",d.role));
  b.addEventListener("click",()=>selectDevice(d.id));inv.append(b);
 }
}
function nodeList(value){
 const list=value.split(",").map(s=>s.trim().toUpperCase()).filter(Boolean);
 const ids=new Map(data.devices.map(d=>[d.name,d.id]));
 return list.map(n=>{if(!ids.has(n))throw new Error("Unknown node: "+n);return ids.get(n);});
}
function clearPreview(){
 planGeneration++;preview=null;
 if(data)renderGraph();
 $("result").replaceChildren(el("p","Preview uses the server's CSPF engine. No reservation or router changes.","sub"));
 text($("plan-error"),"");$("calculate").disabled=data.mode==="UNAVAILABLE"||data.mode==="STALE";
}
$("plan-form").addEventListener("input",clearPreview);
$("plan-form").addEventListener("submit",async e=>{
 e.preventDefault();clearPreview();const run=++planGeneration;
 try{
  const bandwidth=Number($("bandwidth").value);
  if(!Number.isSafeInteger(bandwidth)||bandwidth<1||bandwidth>100000)throw new Error("Enter a positive whole Mbps value.");
  const body={src:$("src").value,dst:$("dst").value,bandwidth_bps:bandwidth*1000000,setup_priority:7,holding_priority:7,
              required_nodes:nodeList($("required").value),excluded_nodes:nodeList($("excluded").value),backup_mode:$("backup").value};
  $("calculate").disabled=true;
  const live=data.mode!=="SYNTHETIC";
  const payload=await api(live?"/api/v1/live/preview":"/api/v1/mvp/preview",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(run!==planGeneration||!data)return;
  if(!live&&(payload.mode!=="SYNTHETIC"||payload.revision!==data.revision))throw new Error("Fixture changed. Refresh before planning.");
  if(live&&payload.mode!=="LIVE")throw new Error("Live CSPF preview refused: "+payload.mode+" (activation disabled)");
  preview=payload.result;renderGraph();
  const result=$("result");result.replaceChildren(el("span","CANDIDATE RESULT · "+data.mode+" · activation disabled","eyebrow"));
  function route(label,path,status,cls){
   const row=el("div",undefined,"result-route "+cls);
   row.append(el("strong",label+" · "+status));
   if(path){row.append(el("div",path.nodes.map(name).join(" → ")),el("p","TE metric "+path.metric+" · "+path.edge_ids.length+" hops"));}
   result.append(row);
  }
  route("Primary",preview.primary,preview.status,"primary-result");
  if(preview.backup_status!=="NOT_REQUESTED")route("Backup",preview.backup,preview.backup_status,"backup");
  result.append(el("p","Preview only. No bandwidth reserved; no operational change.","sub"));
 }catch(err){if(run===planGeneration)text($("plan-error"),err.message);}
 finally{if(run===planGeneration)$("calculate").disabled=false;}
});
