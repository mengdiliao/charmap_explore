// Generate preliminary-study mechanism figures from existing benchmark results.
// Node.js 18+, no third-party packages, no AI calls or benchmark execution.
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

function generate(csv) {
  const lines=csv.trim().split(/\r?\n/),cols=lines.shift().split(",");
  const rows=lines.map(l=>{const a=l.split(",");if(a.length!==cols.length)throw Error("Invalid CSV row");return Object.fromEntries(cols.map((c,i)=>[c,a[i]]));});
  if(rows.length!==322)throw Error("Expected 322 historical rows");
  const P=[500,2000,8000,32000,128000], B=[.512,1.024,2.048,4.096];
  const panels=[{id:"uniform",title:"Uniform",method:"Random_Uniform",positions:"1;3;5;11",label:"[1, 3, 5, 11]"},{id:"zipf",title:"Zipfian",method:"Random_Zipf",positions:"6;7;-10;-5",label:"[6, 7, −10, −5]"}];
  const data=panels.map(w=>P.map(p=>B.map(bpk=>{
    const budget=p*bpk/8;
    const get=method=>{const r=rows.filter(r=>r.workload===w.id&&r.algorithm===method&&+r.partition_size===p&&+r.budget_bytes===budget);if(r.length!==1)throw Error("Missing/duplicate "+[w.id,method,p,budget]);return r[0];};
    const j=get(w.method),b=get("OptimizedBloom"),o=get("Oracle");
    if(j.positions!==w.positions||[j,b,o].some(r=>+r.false_negatives!==0||r.query_partition_pairs!==o.query_partition_pairs||+r.nominal_bpk!==bpk))throw Error("Inconsistent rows");
    const v={p,bpk,budget,oracle:+o.pruning_pct,ceiling:+j.exact_joint_pruning_pct,actual:+j.pruning_pct,bloom:+b.pruning_pct,ndv:+j.mean_token_ndv,fullNDV:+b.mean_token_ndv,saturation:+j.mean_saturation_pct,bloomSaturation:+b.mean_saturation_pct,k:+b.bloom_k};
    if(Object.values(v).some(x=>!Number.isFinite(x))||v.actual>v.ceiling+1e-8||v.ceiling>v.oracle+1e-8||v.bloom>v.oracle+1e-8)throw Error("Invalid scores");
    return {...v,projection:v.oracle-v.ceiling,hashing:v.ceiling-v.actual,bloomLoss:v.oracle-v.bloom,ndvRatio:100*v.ndv/v.fullNDV};
  })));
  const files={};
  const ink="#202832",muted="#53616c",green="#087e75",blue="#3e679c",amber="#e6ad64",slate="#aebdcc",grid="#e2e6e9",gold="#a66e23";
  const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  const tx=(x,y,s,o="")=>`<text x="${x}" y="${y}" ${o}>${esc(s)}</text>`;
  const rect=(x,y,w,h,fill,attr="")=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" ${attr}/>`;
  const line=(x,y,X,Y,c=ink,extra="")=>`<line x1="${x}" y1="${y}" x2="${X}" y2="${Y}" stroke="${c}" ${extra}/>`;
  const fmt=v=>v.toFixed(1), small=v=>v.toFixed(2);
  function frame(title,subtitle,height=580){
    const W=1120,a=[`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${height}" viewBox="0 0 ${W} ${height}" role="img"><title>${esc(title)}</title><desc>${esc(subtitle)}</desc>`,rect(0,0,W,height,"#fff"),`<g font-family="DejaVu Sans, Arial, sans-serif" fill="${ink}">`,tx(560,35,title,'text-anchor="middle" font-size="25" font-weight="700"'),tx(560,62,subtitle,`text-anchor="middle" font-size="14" fill="${muted}"`)];
    return {a,save(name){files[name]=a.concat("</g></svg>").join("\n")+"\n";}};
  }
  function legend(a,items,y){
    let widths=items.map(x=>Math.max(112,x[0].length*7.5+36)),x=(1120-widths.reduce((s,v)=>s+v,0))/2;
    items.forEach(([label,c,style],i)=>{if(style==="dash"||style==="line")a.push(line(x,y-5,x+23,y-5,c,`stroke-width="2.6" ${style==="dash"?'stroke-dasharray="6 4"':""}`));else a.push(rect(x,y-15,18,14,c));a.push(tx(x+28,y-3,label,'font-size="13"'));x+=widths[i];});
  }
  function heading(a,x,w){a.push(tx(x,103,w.title+" workload",'text-anchor="middle" font-size="19" font-weight="600"'),tx(x,125,"Selected positions: "+w.label,`text-anchor="middle" font-size="13" fill="${muted}"`));}
  function axes(a,x0,y0,w,h,labels,xtitle,ytitle,scale=100){
    const y=v=>y0+h-h*v/scale;
    for(let v=0;v<=scale;v+=20){a.push(line(x0,y(v),x0+w,y(v),grid),tx(x0-10,y(v)+5,v+'%', 'text-anchor="end" font-size="13"'));}
    a.push(line(x0,y0+h,x0+w,y0+h,muted));
    labels.forEach((v,i)=>a.push(tx(x0+20+i*(w-40)/(labels.length-1),y0+h+22,v,'text-anchor="middle" font-size="13"')));
    a.push(tx(x0+w/2,y0+h+48,xtitle,'text-anchor="middle" font-size="15"'));
    if(ytitle)a.push(tx(x0-59,y0+h/2,ytitle,`transform="rotate(-90 ${x0-59} ${y0+h/2})" text-anchor="middle" font-size="15"`));
    return {y,x:i=>x0+20+i*(w-40)/(labels.length-1)};
  }
  function plotLine(a,ax,vals,c,style="",markers=true){
    a.push(`<polyline points="${vals.map((v,i)=>`${ax.x(i)},${ax.y(v)}`).join(" ")}" fill="none" stroke="${c}" stroke-width="2.7" ${style?'stroke-dasharray="6 4"':""}/>`);
    if(markers)vals.forEach((v,i)=>a.push(`<circle cx="${ax.x(i)}" cy="${ax.y(v)}" r="4.3" fill="${c}" stroke="white" stroke-width="1"/>`));
  }
  function footer(a,s,y){a.push(tx(560,y,s,`text-anchor="middle" font-size="12" fill="${muted}"`));}
  // Figure 2.1: side-by-side exact decomposition at the original selection setting.
  {
    const {a,save}=frame("Decomposition of pruning performance","Shalla | Partition size = 8,000 | 0.512 bits per key",480);
    panels.forEach((w,i)=>{
      const x0=105+i*540, width=380, Y=155, d=data[i][2][0], x=v=>x0+width*v/100;
      heading(a,x0+width/2,w);
      for(let v=0;v<=100;v+=20)a.push(line(x(v),Y+32,x(v),Y+210,grid),tx(x(v),Y+230,v+"%",'text-anchor="middle" font-size="12"'));
      a.push(tx(x0-12,Y+82,"Joint CM",'text-anchor="end" font-size="14" font-weight="600"'),tx(x0-12,Y+150,"Bloom",'text-anchor="end" font-size="14" font-weight="600"'));
      let offset=0;
      for(const [v,c] of [[d.actual,green],[d.hashing,amber],[d.projection,slate]]){a.push(rect(x(offset),Y+53,width*v/100,44,c));if(v>=8)a.push(tx(x(offset+v/2),Y+80,fmt(v),'text-anchor="middle" font-size="13" font-weight="600" '+(c===green?'fill="#fff"':"")));offset+=v;}
      a.push(rect(x(0),Y+121,width*d.bloom/100,44,blue),rect(x(d.bloom),Y+121,width*d.bloomLoss/100,44,amber),tx(x(d.bloom/2),Y+148,fmt(d.bloom),'text-anchor="middle" font-size="12" font-weight="600" fill="white"'),tx(x(d.bloom+d.bloomLoss/2),Y+148,fmt(d.bloomLoss),'text-anchor="middle" font-size="13"'));
      a.push(line(x(d.ceiling),Y+25,x(d.ceiling),Y+100,gold,'stroke-width="1.6" stroke-dasharray="4 3"'),tx(x(d.ceiling),Y+18,"Ceiling "+small(d.ceiling)+"%",`text-anchor="end" font-size="12" fill="${gold}"`),line(x(d.oracle),Y+38,x(d.oracle),Y+173,ink,'stroke-width="1.3" stroke-dasharray="4 3"'),tx(x(d.oracle),Y+188,"Oracle "+small(d.oracle)+"%",'text-anchor="end" font-size="12"'));
      a.push(tx(x0+width/2,Y+250,"Pruning rate (%) / loss (pp)",'text-anchor="middle" font-size="13"'));
    });
    legend(a,[["Actual Joint CM",green],["Hashing loss",amber],["Projection loss",slate],["Optimized Bloom",blue]],434);
    footer(a,"Each bar ends at Oracle; hashing and projection losses are measured in percentage points.",462);
    save("performance_decomposition.svg");
  }
  // Figure 2.2: ceiling and actual rates vs memory, with shaded losses.
  {
    const {a,save}=frame("Pruning performance and theoretical limits","Shalla | Fixed partition size = 8,000 | Positions remain fixed",530);
    panels.forEach((w,i)=>{
      const x0=95+i*540, width=445, d=data[i][2],ax=axes(a,x0,150,width,255,B.map(v=>v.toFixed(3)),"Bits per key",i===0?"Pruning rate (%)":"");
      heading(a,x0+width/2,w);
      const first=d[0],last=d[d.length-1];
      if(d.some(v=>Math.abs(v.oracle-first.oracle)>1e-7||Math.abs(v.ceiling-first.ceiling)>1e-7))throw Error("Ceiling should not change with memory");
      a.push(rect(ax.x(0),ax.y(first.oracle),ax.x(3)-ax.x(0),ax.y(first.ceiling)-ax.y(first.oracle),slate,'opacity=".32"'));
      a.push(`<polygon points="${ax.x(0)},${ax.y(first.ceiling)} ${ax.x(3)},${ax.y(last.ceiling)} ${d.slice().reverse().map((v,j)=>`${ax.x(3-j)},${ax.y(v.actual)}`).join(" ")}" fill="${amber}" opacity=".28"/>`);
      plotLine(a,ax,d.map(v=>v.oracle),ink,"dash",false);plotLine(a,ax,d.map(v=>v.ceiling),gold,"dash",false);plotLine(a,ax,d.map(v=>v.actual),green);plotLine(a,ax,d.map(v=>v.bloom),blue);
      // Exact values remain in the companion table; labels here identify the fixed ceiling.
      a.push(tx(ax.x(0)+7,ax.y(first.oracle)+15,"Oracle "+small(first.oracle)+"%",'font-size="12"'),tx(ax.x(0)+7,ax.y(first.ceiling)-7,"Joint CM ceiling "+small(first.ceiling)+"%",`font-size="12" fill="${gold}"`));
    });
    legend(a,[["Actual Joint CM",green,"line"],["Optimized Bloom",blue,"line"],["Oracle",ink,"dash"],["Joint CM ceiling",gold,"dash"],["Hashing loss",amber],["Projection loss",slate]],484);
    footer(a,"Shaded areas represent loss in percentage points; the Bloom hash counts are 1, 1, 1 and 3 from left to right.",512);
    save("memory_budget_performance_limits.svg");
  }
  // Figure 2.3: losses and actual pruning as partition size changes.
  {
    const {a,save}=frame("Projection and hashing loss across partition sizes","Shalla | Fixed budget = 0.512 bits per key",535);
    panels.forEach((w,i)=>{
      const x0=95+i*540,width=445,d=data[i].map(r=>r[0]),ax=axes(a,x0,150,width,255,["500","2K","8K","32K","128K"],"Partition size",i===0?"Pruning rate (%) / loss (pp)":"");
      heading(a,x0+width/2,w);
      d.forEach((v,j)=>{let offset=0;for(const [n,c] of [[v.actual,green],[v.hashing,amber],[v.projection,slate]]){a.push(rect(ax.x(j)-29,ax.y(offset+n),58,ax.y(offset)-ax.y(offset+n),c));if(n>=8)a.push(tx(ax.x(j),ax.y(offset+n/2)+4,fmt(n),'text-anchor="middle" font-size="12" '+(c===green?'fill="white"':"")));offset+=n;}});
      plotLine(a,ax,d.map(v=>v.bloom),blue,"dash");
      a.push(tx(ax.x(0)+3,ax.y(d[0].oracle)-7,"Oracle",'font-size="12"'));
    });
    legend(a,[["Actual Joint CM",green],["Hashing loss",amber],["Projection loss",slate],["Optimized Bloom",blue,"dash"]],484);
    footer(a,"The top of each stacked bar is the Oracle for that partition size, not a constant 100%.",514);
    save("partition_size_information_loss.svg");
  }
  // Figure 2.4: independent dataset-side evidence (no workload-specific weighting).
  {
    const {a,save}=frame("Projected cardinality and bitmap saturation","Shalla | Fixed budget = 0.512 bits per key",520);
    const d=data.map(m=>m.map(r=>r[0]));
    const x0=95,width=445, x1=635;
    const labels=["500","2K","8K","32K","128K"];
    a.push(tx(x0+width/2,103,"Projected NDV / full-key NDV",'text-anchor="middle" font-size="18" font-weight="600"'),tx(x1+width/2,103,"Mean bitmap saturation",'text-anchor="middle" font-size="18" font-weight="600"'));
    const l=axes(a,x0,135,width,255,labels,"Partition size","NDV ratio (%)"),r=axes(a,x1,135,width,255,labels,"Partition size","Saturation (%)");
    const zc="#8055a6";
    plotLine(a,l,d[0].map(v=>v.ndvRatio),green);plotLine(a,l,d[1].map(v=>v.ndvRatio),zc);
    plotLine(a,r,d[0].map(v=>v.bloomSaturation),blue,"dash");plotLine(a,r,d[0].map(v=>v.saturation),green);plotLine(a,r,d[1].map(v=>v.saturation),zc);
    if(d[0].some((v,i)=>Math.abs(v.bloomSaturation-d[1][i].bloomSaturation)>1e-7))throw Error("Bloom saturation inconsistent");
    legend(a,[["Uniform-selected Joint CM",green,"line"],["Zipfian-selected Joint CM",zc,"line"],["Optimized Bloom",blue,"dash"]],466);
    footer(a,"NDV ratio = mean projected NDV / mean full-key NDV; saturation = mean fraction of set bitmap bits.",494);
    save("projected_ndv_bitmap_saturation.svg");
  }
  // A machine-readable companion table for all forty primary grid settings.
  const header=["workload","positions","partition_size","bits_per_key","budget_bytes","bloom_k","oracle_pct","jcm_ceiling_pct","actual_jcm_pct","optimized_bloom_pct","projection_loss_pp","hashing_loss_pp","bloom_loss_pp","jcm_minus_bloom_pp","mean_projected_ndv","mean_full_key_ndv","projected_ndv_ratio_pct","jcm_saturation_pct","bloom_saturation_pct"];
  const out=[header.join(",")];panels.forEach((w,i)=>data[i].flat().forEach(v=>out.push([w.id,w.positions,v.p,v.bpk,v.budget,v.k,...[v.oracle,v.ceiling,v.actual,v.bloom,v.projection,v.hashing,v.bloomLoss,v.actual-v.bloom,v.ndv,v.fullNDV,v.ndvRatio,v.saturation,v.bloomSaturation].map(n=>n.toFixed(9))].join(","))));
  files["performance_limits.csv"]=out.join("\n")+"\n";
  return files;
}

const input=fileURLToPath(new URL("../results/position_budget_sensitivity.csv", import.meta.url));
const out=fileURLToPath(new URL("../results/figures/", import.meta.url));
mkdirSync(out,{recursive:true});
for(const [name,content] of Object.entries(generate(readFileSync(input,"utf8")))){
  const path=join(out,name);writeFileSync(path,content,"utf8");console.log(path);
}
