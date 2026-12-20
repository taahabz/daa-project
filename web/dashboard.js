"use strict";
const $ = id => document.getElementById(id);
const {runs,benchmark} = JSON.parse($("bundle").textContent);
const names = {"full":"Full dataset · 10k blocks","1m-blocks":"1M · 10k blocks","1m-whole":"1M · one graph","100k-whole":"100k · one graph","100k":"100k · 10k blocks","10k":"10k · one graph","demo":"Teaching fixture"};
const fmt = n => n.toLocaleString("en-US");
const pct = n => n == null ? "—" : (100*n).toFixed(2)+"%";
const el = (tag,text) => { const node=document.createElement(tag); node.textContent=text; return node; };
let selected="full", ringIndex=0, leg=0, active="overview", serial=0;
function result(){return runs[selected]}
function ring(){return result().ring_examples[ringIndex] || []}
function table(id, headings, rows, highlight=-1){
  const t=document.createElement("table"), head=t.createTHead().insertRow();
  headings.forEach(s=>head.append(el("th",s)));
  const body=t.createTBody();
  rows.forEach((values,i)=>{const tr=body.insertRow();if(i===highlight) tr.className="current";values.forEach(v=>tr.append(el("td",v)))});
  $(id).replaceChildren(t);
  if(!rows.length) $(id).append(el("p","No matching records."));
}
function graph(id,steps,focus){
  const box=$(id);box.replaceChildren();
  if(!steps.length){const p=el("p","No time-ordered ring recorded in this run.");p.className="empty";box.append(p);return}
  const canvas=document.createElement("canvas");box.append(canvas);
  canvas.setAttribute("role","img");canvas.setAttribute("aria-label",steps.map(s=>s[1]).concat(steps.at(-1)[2]).join(" → "));
  const w=canvas.clientWidth,h=265;if(!w)return;
  const scale=window.devicePixelRatio || 1;canvas.width=w*scale;canvas.height=h*scale;
  const c=canvas.getContext("2d");c.scale(scale,scale);
  const n=steps.length,points=steps.map((_,i)=>{const a=2*Math.PI*i/n-(n===2?Math.PI:Math.PI/2);return [w/2+Math.cos(a)*Math.max(18,(w-108)/2),h/2+Math.sin(a)*83]});
  points.forEach(([x,y],i)=>{
    const [u,v]=points[(i+1)%n],dist=Math.hypot(u-x,v-y),dx=(u-x)/dist,dy=(v-y)/dist;
    const offset=n===2?7:0;
    const ex=u-21*dx-offset*dy,ey=v-21*dy+offset*dx;
    c.strokeStyle=c.fillStyle=i===focus?"#ffc76c":"#70bd9c";c.lineWidth=i===focus?3:1.6;c.beginPath();c.moveTo(x+20*dx-offset*dy,y+20*dy+offset*dx);c.lineTo(ex,ey);c.stroke();
    c.beginPath();c.moveTo(ex,ey);c.lineTo(ex-10*dx-4*dy,ey-10*dy+4*dx);c.lineTo(ex-10*dx+4*dy,ey-10*dy-4*dx);c.fill();
  });
  points.forEach(([x,y],i)=>{
    c.fillStyle=i===focus?"#ffd38a":"#bfebc8";c.beginPath();c.arc(x,y,16,0,2*Math.PI);c.fill();
    c.fillStyle="#193c30";c.textAlign="center";c.font="bold 13px system-ui";c.fillText(i+1,x,y+5);
    if(n<=9){c.font="11px monospace";c.fillStyle="#e5eee7";c.fillText(steps[i][1].split("/").at(-1),x,y+32)}
  });
}
function metricBar(parent,label,values){
  const row=el("div","");row.className="bar";row.append(el("strong",label),el("small",values.map(pct).join(" / ")));
  values.forEach((v,i)=>{const track=el("div","");track.className=i?"track alt":"track";const b=el("b","");b.style.width=(100*(v||0))+"%";track.append(b);row.append(track)});
  parent.append(row);
}
function showEvidence(){
  const steps=ring(), row=steps[leg];graph("graph",steps,leg);
  $("prev").disabled=leg===0;$("next").disabled=leg+1>=steps.length;
  $("step").textContent=steps.length?"Leg "+(leg+1)+" of "+steps.length:"";
  $("detail").replaceChildren();
  if(row){const dl=el("dl","");["CSV record","Sender","Receiver","Timestamp","Amount paid","IBM / fixture label"].forEach((k,i)=>dl.append(el("dt",k),el("dd",i===5?(row[i]?"Laundering":"Legitimate"):row[i])));$("detail").append(dl)}
  table("ledger",["Leg","Sender","Receiver","Time","Paid"],steps.map((s,i)=>[i+1,...s.slice(1,5)]),leg);
  const q=$("search").value.toLowerCase();
  table("samples",["Row","Sender","Receiver","Label","Detector"],result().examples.filter(e=>e.join(" ").toLowerCase().includes(q)));
}
function render(){
  const d=result();$("source").textContent=d.input+"  /  "+fmt(d.block_size)+" rows per block";
  $("stats").replaceChildren();
  [["Transactions",fmt(d.rows)],["Labelled transfers",fmt(d.positive)],["Time-ordered cycles",fmt(d.ordered_cycles)],["Processing time",d.elapsed_seconds+" s"]].forEach(([k,v])=>{
    const card=el("div","");card.className="stat";card.append(el("span",k),el("strong",v));$("stats").append(card)});
  $("bars").replaceChildren();
  const rows=Object.entries(d.metrics).map(([k,v])=>{metricBar($("bars"),k,[v.precision,v.recall]);return [k,fmt(v.TP),fmt(v.FP),fmt(v.FN),pct(v.precision),pct(v.recall)]});
  table("metrics",["Detector","True positives","False positives","False negatives","Precision","Recall"],rows);
  $("ring").replaceChildren(...d.ring_examples.map((r,i)=>new Option("Ring "+(i+1)+" · "+r.length+" legs",i)));
  $("ring").value=ringIndex;$("ring").disabled=!d.ring_examples.length;
  graph("preview",ring(),0);showEvidence();
}
function tab(id){
  active=id;
  document.querySelectorAll("[data-tab]").forEach(b=>{const on=b.dataset.tab===id;b.classList.toggle("active",on);b.setAttribute("aria-pressed",on);$(b.dataset.tab).hidden=!on});
  if(id==="evidence")showEvidence();if(id==="overview")graph("preview",ring(),0);
}
function selectRun(key){selected=key;ringIndex=Math.max(0,result().ring_examples.findIndex(r=>r.length>=3));leg=0;$("search").value="";$("run").value=key;render()}
Object.keys(runs).forEach(k=>$("run").add(new Option(names[k],k)));$("run").onchange=()=>selectRun($("run").value);
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>tab(b.dataset.tab));
$("explore").onclick=()=>tab("evidence");$("ring").onchange=()=>{ringIndex=+$("ring").value;leg=0;showEvidence()};
$("prev").onclick=()=>{leg--;showEvidence()};$("next").onclick=()=>{leg++;showEvidence()};
$("search").oninput=showEvidence;
$("download").onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(result(),null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="ringtrace-"+selected+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$("benchmark-note").textContent=benchmark.repeats+" measured runs per prefix of IBM HI-Small, using "+fmt(benchmark.block_size)+" rows per block. Elapsed time includes reading the compressed data.";
const longest = Math.max(...benchmark.runs.map(r=>r.median_seconds));
for(const r of benchmark.runs){
  const bar=el("div","");bar.className="bar";bar.append(el("strong",fmt(r.rows)+" rows"),el("small",r.median_seconds+" s"));
  const track=el("div","");track.className="track";const fill=el("b","");fill.style.width=100*r.median_seconds/longest+"%";track.append(fill);bar.append(track);$("timing-chart").append(bar);
}
table("runtime",["Transactions","Individual runs (s)","Median (s)","Rows / second"],benchmark.runs.map(r=>[fmt(r.rows),r.seconds.join(" · "),r.median_seconds,fmt(Math.round(r.rows/r.median_seconds))]));
table("costs",["Stage","Method","Cost"],[["Candidate accounts","Tarjan SCC","O(V + E)"],["Account rings","Johnson enumeration","O((V + E)(C + 1))"],["Ordered transfers","Prefix / suffix feasibility","O(k² log(m + 1) + T) per cycle"],["Fan patterns","Sort + sliding window","O(N log N)"]]);
$("costs").append(el("p","V accounts, E directed links, C elementary cycles, k legs per cycle, m events per link, T qualifying event entries visited, N transfers."));
const offline=location.protocol==="file:";
$("lab-note").textContent=offline?"For live analysis, run .venv/bin/python app.py in daa-project and open http://127.0.0.1:8765. Saved experiments and the explorer work offline.":"Use a bundled dataset or an IBM-format CSV up to 7 MiB. Uploaded data is processed locally. Export your results to keep a copy.";
$("submit").disabled=offline;
$("dataset").onchange=()=>{$("file-label").hidden=$("dataset").value!=="upload"};
$("form").onsubmit=async e=>{
  e.preventDefault();$("submit").disabled=true;$("status").textContent="Analyzing transfers…";
  try{
    const payload={dataset:$("dataset").value};
    for(const k of ["limit","block_size","minutes","peers","max_amount"])payload[k]=Number($(k).value);
    if(payload.dataset==="upload"){const f=$("file").files[0];if(!f||f.size>7*1024*1024)throw Error("Choose a CSV under 7 MiB.");payload.csv=await f.text()}
    const response=await fetch("/api/analyze",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const data=await response.json();if(!response.ok)throw Error(data.error);
    const key="session-"+(++serial);runs[key]=data;$("run").add(new Option("Session "+serial+" · "+fmt(data.rows)+" rows",key));
    selectRun(key);tab("overview");$("status").textContent="Analysis complete.";
  }catch(err){$("status").textContent=err.message}finally{$("submit").disabled=offline}
};
window.addEventListener("resize",()=>{if(active==="overview")graph("preview",ring(),0);if(active==="evidence")graph("graph",ring(),leg)});
selectRun("full");tab("overview");
