// Generate the two Layer 3 figures from archived exact profiles and benchmark rows.
// Node.js 18+, no third-party packages, model calls, or benchmark execution.
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

function generate(profileText,proposalText,sweepText){
  function parse(text){
    const records=[];let row=[],field="",quoted=false;
    for(let i=0;i<text.length;i++){
      const c=text[i];
      if(c==='"'){if(quoted&&text[i+1]==='"'){field+='"';i++;}else quoted=!quoted;}
      else if(c===","&&!quoted){row.push(field);field="";}
      else if((c==="\n"||c==="\r")&&!quoted){if(c==="\r"&&text[i+1]==="\n")i++;row.push(field);if(row.some(v=>v!==""))records.push(row);row=[];field="";}
      else field+=c;
    }
    if(quoted)throw Error("Unterminated quoted CSV field");
    if(field||row.length){row.push(field);records.push(row);}
    const header=records.shift();
    return records.map(r=>{if(r.length!==header.length)throw Error("CSV column mismatch");return Object.fromEntries(header.map((h,i)=>[h,r[i]]));});
  }
  const profile=parse(profileText),proposals=parse(proposalText),sweep=parse(sweepText);
  const sizes=[500,2000,8000,32000,128000],workloads=[{id:"uniform",title:"Uniform"},{id:"zipf",title:"Zipfian"}],types=["pair","four"];
  const one=(rows,predicate,label)=>{const r=rows.filter(predicate);if(r.length!==1)throw Error("Missing/duplicate "+label);return r[0];};
  const getProfile=(type,p)=>one(profile,r=>r.tuple===type&&+r.partition_size===p,type+"/"+p);
  const anchor=(rows,w,algorithm)=>one(rows,r=>r.workload===w&&r.algorithm===algorithm&&+r.partition_size===8000&&+r.budget_bytes===512,w+"/"+algorithm);
  const random=proposals.filter(r=>r.group==="Random"&&r.positions.split(";").length===4&&+r.partition_size===8000&&+r.budget_bytes===512);
  const ids=[...new Set(random.map(r=>r.proposal_id))].sort((a,b)=>a.localeCompare(b,"en",{numeric:true}));
  if(ids.length!==8||random.length!==16)throw Error("Expected eight original four-position random designs on both workloads");
  const pairData=workloads.map(w=>types.map(t=>sizes.map(p=>+getProfile(t,p)[w.id+"_exact_pruning_pct"])));
  const candidates=[{id:"Reference",positions:"0;1;-2;-1",scores:workloads.map(w=>+anchor(sweep,w.id,"ReferenceJointCM").pruning_pct)},...ids.map(id=>{
    const rs=workloads.map(w=>one(random,r=>r.workload===w.id&&r.proposal_id===id,id+"/"+w.id));
    if(rs[0].positions!==rs[1].positions||rs.some(r=>+r.false_negatives!==0))throw Error("Invalid random candidate");
    return {id,positions:rs[0].positions,scores:rs.map(r=>+r.pruning_pct)};
  })];
  const bloom=workloads.map(w=>+anchor(sweep,w.id,"OptimizedBloom").pruning_pct);
  if([...pairData.flat(2),...candidates.flatMap(r=>r.scores),...bloom].some(v=>!Number.isFinite(v)||v<0||v>100))throw Error("Invalid pruning score");
  if(pairData.some(w=>w[0].some((v,i)=>v>w[1][i])))throw Error("Nested projection ceiling inconsistent");
  const ink="#202832",muted="#53616c",green="#087e75",blue="#3e679c",reference="#879bad",grid="#e2e6e9",paper="#ffffff";
  const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  const tx=(x,y,s,o="")=>`<text x="${x}" y="${y}" ${o}>${esc(s)}</text>`;
  const rect=(x,y,w,h,fill,attr="")=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" ${attr}/>`;
  const line=(x,y,X,Y,c=ink,extra="")=>`<line x1="${x}" y1="${y}" x2="${X}" y2="${Y}" stroke="${c}" ${extra}/>`;
  const positionLabel=s=>"["+s.split(";").map(v=>v.replace("-","−")).join(", ")+"]";
  const W=1120,files={};
  function frame(title,subtitle,height){
    const out=[`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${height}" viewBox="0 0 ${W} ${height}" role="img"><title>${esc(title)}</title><desc>${esc(subtitle)}</desc>`,rect(0,0,W,height,paper),`<g font-family="DejaVu Sans, Arial, sans-serif" fill="${ink}">`,tx(560,35,title,'text-anchor="middle" font-size="25" font-weight="700"'),tx(560,63,subtitle,`text-anchor="middle" font-size="14" fill="${muted}"`)];
    return {out,save(name){files[name]=out.concat("</g></svg>").join("\n")+"\n";}};
  }
  function legend(out,items,y){
    const widths=items.map(([t])=>Math.max(145,t.length*7.5+42));
    let x=(W-widths.reduce((s,n)=>s+n,0))/2;
    items.forEach(([label,c,style],i)=>{if(style==="line"||style==="dash"){out.push(line(x,y-5,x+25,y-5,c,`stroke-width="2.8" ${style==="dash"?'stroke-dasharray="6 4"':""}`));if(style==="line")out.push(`<circle cx="${x+12.5}" cy="${y-5}" r="3.5" fill="${c}"/>`);}else out.push(rect(x,y-15,18,14,c));out.push(tx(x+31,y-3,label,'font-size="13"'));x+=widths[i];});
  }
  const footer=(a,s,y)=>a.push(tx(560,y,s,`text-anchor="middle" font-size="12" fill="${muted}"`));
  // Figure 6: exact membership over two nested reference projections. No hash/budget comparison.
  {
    const {out:a,save}=frame("Impact of character count on the Joint CM ceiling","Shalla | Two-character vs. four-character projection | Exact projected membership",505);
    workloads.forEach((w,i)=>{
      const x0=95+540*i,width=440,top=128,height=264,y=v=>top+height-height*v/60,x=j=>x0+20+j*(width-40)/4;
      a.push(tx(x0+width/2,104,w.title+" workload",'text-anchor="middle" font-size="19" font-weight="600"'));
      for(let v=0;v<=60;v+=10)a.push(line(x0,y(v),x0+width,y(v),grid),tx(x0-10,y(v)+5,v+"%",'text-anchor="end" font-size="13"'));
      a.push(line(x0,y(0),x0+width,y(0),muted));
      sizes.forEach((p,j)=>a.push(tx(x(j),y(0)+26,p.toLocaleString("en-US"),'text-anchor="middle" font-size="13"')));
      a.push(tx(x0+width/2,y(0)+48,"Partition size",'text-anchor="middle" font-size="14"'));
      pairData[i].forEach((vals,k)=>{
        const c=k===0?blue:green;
        a.push(`<polyline points="${vals.map((v,j)=>`${x(j)},${y(v)}`).join(" ")}" fill="none" stroke="${c}" stroke-width="2.8"/>`);
        vals.forEach((v,j)=>{
          a.push(`<circle cx="${x(j)}" cy="${y(v)}" r="4.3" fill="${c}" stroke="white" stroke-width="1"/>`);
          // Separate small neighboring values near the bottom of the plot.
          const label=v<1?v.toFixed(2):v.toFixed(1),isNear=k===0&&v<2;
          const yy=y(v)+(isNear?-10: -9),xx=x(j)+(isNear?-12:0);
          a.push(tx(xx,yy,label,`text-anchor="${isNear?"end":"middle"}" font-size="11" fill="${c}"`));
        });
      });
    });
    a.push(tx(24,260,"Joint CM ceiling (%)",'transform="rotate(-90 24 260)" text-anchor="middle" font-size="15"'));
    legend(a,[["2 characters [0, −1]",blue,"line"],["4 characters [0, 1, −2, −1]",green,"line"]],465);
    footer(a,"Exact projected membership has no bitmap budget; this comparison does not measure actual hashed pruning.",490);
    save("character_count_ceiling.svg");
  }
  // Figure 7: all historical four-position random controls, plus reference, on both workloads.
  {
    const {out:a,save}=frame("Impact of character position selection","Shalla | Four characters | Partition size = 8,000 | 0.512 bits per key",627);
    const start=137,step=43,barH=25,plotWidth=360;
    a.push(tx(28,103,"Character positions",'font-size="15" font-weight="600"'));
    candidates.forEach((r,j)=>{
      const y=start+j*step;
      a.push(tx(28,y+barH/2+5,positionLabel(r.positions),`font-size="14" font-weight="${j===0?"600":"400"}"`));
      if(j===0)a.push(tx(28,y+barH/2+20,"Reference",`font-size="10" fill="${muted}"`));
    });
    workloads.forEach((w,i)=>{
      const x0=220+445*i,x=v=>x0+plotWidth*v/25,b=bloom[i];
      a.push(tx(x0+plotWidth/2,101,w.title+" workload",'text-anchor="middle" font-size="19" font-weight="600"'),tx(x0+plotWidth/2,120,"Optimized Bloom: "+b.toFixed(2)+"%",`text-anchor="middle" font-size="12" fill="${blue}"`));
      for(let t=0;t<=25;t+=5)a.push(line(x(t),start-8,x(t),start+8*step+barH+8,grid),tx(x(t),start+8*step+barH+27,t+"%",'text-anchor="middle" font-size="13"'));
      candidates.forEach((r,j)=>{
        const v=r.scores[i],y=start+j*step,c=j===0?reference:green;
        a.push(rect(x0,y,plotWidth*v/25,barH,c));
        a.push(tx(x(v)+6,y+barH/2+5,v.toFixed(2),`font-size="13" font-weight="${v===Math.max(...candidates.map(r=>r.scores[i]))?"600":"400"}"`));
      });
      a.push(line(x(b),start-9,x(b),start+8*step+barH+8,blue,'stroke-width="2" stroke-dasharray="6 4"'));
      a.push(tx(x0+plotWidth/2,start+8*step+barH+49,"Actual pruning rate (%)",'text-anchor="middle" font-size="14"'));
    });
    legend(a,[["Reference Joint CM",reference],["Random Joint CM",green],["Optimized Bloom",blue,"dash"]],588);
    footer(a,"The same eight randomly sampled four-position sets are shown in the same order for both workloads.",615);
    save("character_position_selection.svg");
  }
  return {files,summary:{pairData,candidates,bloom,ndv:types.map(t=>+getProfile(t,8000).ndv_mean)}};
}

const read=p=>readFileSync(fileURLToPath(new URL(p,import.meta.url)),"utf8");
const out=fileURLToPath(new URL("../results/figures/",import.meta.url));
mkdirSync(out,{recursive:true});
const {files}=generate(read("../results/joint_profile/partitions.csv"),read("../runs/experiment3_unified_hashing/proposal_results.csv"),read("../results/position_budget_sensitivity.csv"));
for(const [name,content] of Object.entries(files)){const path=join(out,name);writeFileSync(path,content,"utf8");console.log(path);}
