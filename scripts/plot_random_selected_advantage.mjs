// Generate the two-panel random-winner heatmap from the archived benchmark.
// Node.js 18+; no dependencies, model calls, or benchmark execution.
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

function render(csv) {
  const lines=csv.trim().split(/\r?\n/), header=lines.shift().split(",");
  const rows=lines.map((l)=>{const a=l.split(",");if(a.length!==header.length)throw Error("Unexpected CSV format");return Object.fromEntries(header.map((h,i)=>[h,a[i]]));});
  if(rows.length!==322)throw Error("Expected the complete historical 322-row matrix");
  const partitions=[500,2000,8000,32000,128000], levels=[0.512,1.024,2.048,4.096];
  const panels=[{w:"uniform",title:"Uniform workload",method:"Random_Uniform",positions:"1;3;5;11",label:"[1, 3, 5, 11]",x:105},{w:"zipf",title:"Zipfian workload",method:"Random_Zipf",positions:"6;7;-10;-5",label:"[6, 7, −10, −5]",x:575}];
  const matrix=panels.map(p=>partitions.map(n=>levels.map(bpk=>{
    const b= Math.round(n*bpk/8);
    const find=method=>{const a=rows.filter(r=>r.workload===p.w&&r.algorithm===method&&+r.partition_size===n&&+r.budget_bytes===b);if(a.length!==1)throw Error(`Missing or duplicate ${p.w}/${method}/${n}/${b}`);return a[0];};
    const j=find(p.method),f=find("OptimizedBloom");
    if(j.positions!==p.positions||+j.false_negatives!==0||+f.false_negatives!==0||+j.query_partition_pairs!==+f.query_partition_pairs||+j.nominal_bpk!==bpk||+f.nominal_bpk!==bpk)throw Error("Mismatched benchmark row");
    const v=+j.pruning_pct-+f.pruning_pct;if(!Number.isFinite(v))throw Error("Invalid pruning score");return v;
  })));
  const limit=55, stops=["#67001f","#b2182b","#d6604d","#f4a582","#fddbc7","#f7f7f7","#d1e5f0","#92c5de","#4393c3","#2166ac","#053061"];
  const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
  const color=v=>{const t=Math.max(0,Math.min(10,(v/limit+1)*5)),i=Math.min(9,Math.floor(t)),f=t-i;return rgb(stops[i]).map((a,k)=>Math.round(a+(rgb(stops[i+1])[k]-a)*f));};
  const ink="#202832",muted="#53616c",cellW=88,cellH=52,y0=139;
  const out=[`<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="520" viewBox="0 0 1120 520" role="img" aria-labelledby="title description">`,`<title id="title">Pruning advantage of random-selected Joint Character Maps</title>`,`<desc id="description">Two side-by-side heatmaps show the difference in pruning percentage points between a fixed random-selected JCM and Optimized Bloom for five partition sizes and four bits-per-key budgets. Positive blue cells favor JCM; negative red cells favor Bloom. The original selection configuration is outlined.</desc>`,`<rect width="1120" height="520" fill="#ffffff"/>`,`<g font-family="DejaVu Sans, Arial, sans-serif" fill="${ink}">`];
  const tx=(x,y,s,opts="")=>`<text x="${x}" y="${y}" ${opts}>${s}</text>`;
  out.push(tx(560,36,"Pruning advantage of random-selected Joint Character Maps",'text-anchor="middle" font-size="25" font-weight="700"'),tx(560,63,"Shalla | Selected Joint CM minus Optimized Bloom filter | Percentage points",`text-anchor="middle" font-size="15" fill="${muted}"`));
  panels.forEach((p,k)=>{
    out.push(tx(p.x+176,103,p.title,'text-anchor="middle" font-size="19" font-weight="600"'),tx(p.x+176,123,`Selected positions: ${p.label}`,`text-anchor="middle" font-size="13" fill="${muted}"`));
    partitions.forEach((n,i)=>{
      out.push(tx(p.x-10,y0+i*cellH+cellH/2+5,n.toLocaleString("en-US"),'text-anchor="end" font-size="14"'));
      levels.forEach((b,j)=>{
        const v=matrix[k][i][j],c=color(v),x=p.x+j*cellW,y=y0+i*cellH,lum=.2126*c[0]+.7152*c[1]+.0722*c[2];
        out.push(`<rect x="${x}" y="${y}" width="${cellW}" height="${cellH}" fill="rgb(${c.join(",")})" stroke="#fff" stroke-width="1"/>`,tx(x+cellW/2,y+cellH/2+5,`${v>=0?"+":"−"}${Math.abs(v).toFixed(1)}`,`text-anchor="middle" font-size="16" fill="${lum<140?"#fff":ink}"${i===2&&j===0?' font-weight="700"':""}`));
        if(i===2&&j===0)out.push(`<rect x="${x+2}" y="${y+2}" width="${cellW-4}" height="${cellH-4}" fill="none" stroke="#162b40" stroke-width="2.5"/>`);
      });
    });
    levels.forEach((b,j)=>out.push(tx(p.x+(j+.5)*cellW,420,b.toFixed(3),'text-anchor="middle" font-size="14"')));
    out.push(tx(p.x+176,449,"Bits per key",'text-anchor="middle" font-size="16"'));
  });
  out.push(tx(22,269,"Partition size",'text-anchor="middle" font-size="16" transform="rotate(-90 22 269)"'));
  const grad=stops.map((s,i)=>`<stop offset="${i*10}%" stop-color="${s}"/>`).join("");
  out.push(`<defs><linearGradient id="scale" x1="0%" y1="100%" x2="0%" y2="0%">${grad}</linearGradient></defs>`,`<rect x="966" y="${y0}" width="20" height="${5*cellH}" fill="url(#scale)" stroke="#65717a" stroke-width=".6"/>`);
  for(const v of [-50,-25,0,25,50]){const y=y0+5*cellH*(limit-v)/(2*limit);out.push(`<path d="M986 ${y}h5" stroke="${ink}"/>`,tx(995,y+4,v>0?`+${v}`:v<0?`−${-v}`:"0",'font-size="12"'));}
  out.push(tx(1061,269,"Pruning advantage (pp)",'text-anchor="middle" font-size="15" transform="rotate(-90 1061 269)"'));
  out.push(tx(560,482,"Blue: Joint CM wins. Red: Bloom wins. Outlined cells: original selection configuration (8,000 rows, 0.512 BPK).",`text-anchor="middle" font-size="13" fill="${muted}"`),tx(560,502,"Positions are fixed across all settings; no per-cell reselection.",`text-anchor="middle" font-size="12" fill="${muted}"`),"</g></svg>");
  return {svg:out.join("\n")+"\n",matrix};
}

const input = fileURLToPath(new URL("../results/position_budget_sensitivity.csv", import.meta.url));
const output = fileURLToPath(new URL("../results/figures/random_selected_pruning_advantage.svg", import.meta.url));
mkdirSync(dirname(output), { recursive: true });
writeFileSync(output, render(readFileSync(input, "utf8")).svg, "utf8");
console.log(output);
