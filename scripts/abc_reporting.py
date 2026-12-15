"""Reproducible CSVs, matched random controls and optional PNG figures."""
from collections import defaultdict, Counter
import csv
import random
import statistics
from abc_design import WORKLOADS, aliases, design_id, load, save
from abc_evaluation import read_cache, read_candidates, cache_key
from abc_api import token_breakdown
from abc_overheads import preparation_measurements, preparation_rows, design_overheads

def write_csv(path,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w",encoding="utf-8",newline="") as f:
        if fields:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)

def group_of(condition):
    return condition.split("_")[0]

def usage_cost(usage,rates):
    if rates is None:return None
    ordinary=usage.get("input_tokens");output=usage.get("output_tokens")
    if ordinary is None or output is None:return None
    creation=usage.get("cache_creation_input_tokens",0) or 0
    read=usage.get("cache_read_input_tokens",0) or 0
    if (creation and rates[2] is None) or (read and rates[3] is None):return None
    return (ordinary*rates[0]+output*rates[1]+creation*(rates[2] or 0)+read*(rates[3] or 0))/1e6

def report(out,cfg,plots=False,rates=None):
    rows,statuses=read_candidates(out,cfg)
    cache=read_cache(out,cfg)
    report_dir=out/"report";report_dir.mkdir(exist_ok=True)
    baselines=[cache[cache_key(id,w)] for id in ("Oracle","OptimizedBloom") for w in WORKLOADS
               if cache_key(id,w) in cache]
    candidates=[];groups=defaultdict(list)
    sizes=cfg["sample_sizes"]
    for row in rows:
        condition=row["condition"];group=group_of(condition)
        pos=row.get("positions")
        for w in row["workloads"]:
            result=cache.get(cache_key(design_id(pos),w)) if row["status"]=="valid" else None
            for alias in aliases(group):
                k=len(pos) if isinstance(pos,list) else None
                n={"B2":sizes[1],"B3":sizes[1],"C1":sizes[0],"C2":sizes[1],"C3":sizes[2],"C4":sizes[3]}.get(alias,0)
                data={"group":alias,"source_condition":condition,"proposal_id":row["id"],
                      "workload":w,"candidate_status":row["status"],
                      "evaluation_status":"evaluated" if result else "not_evaluated",
                      "character_count":k,"positions":";".join(map(str,pos)) if isinstance(pos,list) else "",
                      "sample_records_per_file":n,"reason":row.get("reason"),"validation_error":row.get("error")}
                if result:
                    data.update(result)
                    # Evaluator CSV fields are strings; preserve the proposal's typed k.
                    if int(result["character_count"])!=k:
                        raise ValueError("Cached character count mismatch: "+row["id"])
                    data["character_count"]=k
                    bloom=cache.get(cache_key("OptimizedBloom",w))
                    if bloom:data["delta_vs_bloom_pp"]=float(result["pruning_pct"])-float(bloom["pruning_pct"])
                candidates.append(data)
                fixed_k=int(condition.split("_k")[1]) if alias in ("A1","A2") else None
                groups[(alias,w,fixed_k)].append(data)
    # Preserve proposal weighting across calls, while explicitly reporting unique designs.
    per_call=[]
    for c in cfg["conditions"]:
        if c["group"]!="A3-96":continue
        for w in WORKLOADS:
            g=[r for r in candidates if r["source_condition"]==c["id"] and r["workload"]==w]
            v=[float(r["pruning_pct"]) for r in g if r["evaluation_status"]=="evaluated"]
            per_call.append({"condition":c["id"],"workload":w,"requested":12,
                             "valid":sum(r["candidate_status"]=="valid" for r in g),"evaluated":len(v),
                             "mean_pruning_pct":statistics.mean(v) if v else None,
                             "best_of_12_pruning_pct":max(v) if len(v)==12 else None})
    if any(c["group"]=="A3-96" for c in cfg["conditions"]):
        for w in WORKLOADS:groups.setdefault(("A3-96",w,None),[])
    summaries=[]
    for (group,w,k),g in sorted(groups.items(),key=lambda x:(x[0][0],x[0][1],x[0][2] or 0)):
        v=[float(x["pruning_pct"]) for x in g if x["evaluation_status"]=="evaluated"]
        s={"group":group,"workload":w,"fixed_k":k,"sample_records_per_file":g[0]["sample_records_per_file"] if g else 0,
           "requested":96 if group=="A3-96" else 12,"received_rows":len(g),"valid":sum(x["candidate_status"]=="valid" for x in g),
           "evaluated":len(v)}
        if group=="A3-96":
            valid=[r for r in g if r["candidate_status"]=="valid"]
            unique=len({r["positions"] for r in valid})
            s.update(expected_calls=8, completed_calls=sum(x["status"]=="complete" for x in statuses
                     if x["condition"].startswith("A3-96_")), unique_valid_designs=unique,
                     cross_call_duplicate_proposals=len(valid)-unique,
                     best_of_96_pruning_pct=max(v) if len(v)==96 and s["valid"]==96 else None)
        if v:
            s.update(mean_pruning_pct=statistics.mean(v),median_pruning_pct=statistics.median(v),
                     best_observed_pruning_pct=max(v),worst_pruning_pct=min(v),
                     stddev_pruning_pct=statistics.stdev(v) if len(v)>1 else None,
                     best_of_12_pruning_pct=max(v) if len(v)==12 and group!="A3-96" else None)
        summaries.append(s)
    matched=[];rng=random.Random(42)
    for (group,w,k),g in sorted(groups.items(),key=lambda x:(x[0][0],x[0][1],x[0][2] or 0)):
        if group not in ("A3","B1","B2","B3","C1","C3","C4"):continue
        valid=[x for x in g if x["evaluation_status"]=="evaluated"]
        counts=Counter(x["character_count"] for x in valid)
        pools={i:[float(x["pruning_pct"]) for x in groups.get(("A1",w,i),[])
                  if x["evaluation_status"]=="evaluated"] for i in counts}
        if not valid or any(len(pools[i])<counts[i] for i in counts):continue
        best=[];means=[]
        for _ in range(1000):
            draw=[v for i,n in counts.items() for v in rng.sample(pools[i],n)]
            best.append(max(draw));means.append(statistics.mean(draw))
        matched.append({"group":group,"workload":w,"candidate_count":len(valid),
                        "k_counts":str(dict(sorted(counts.items()))),"resamples":1000,
                        "ai_best_observed_pct":max(float(x["pruning_pct"]) for x in valid),
                        "matched_random_mean_best_pct":statistics.mean(best),
                        "matched_random_median_best_pct":statistics.median(best),
                        "matched_random_mean_pct":statistics.mean(means),
                        "note":"conditional on AI k counts; finite A1 pool; descriptive only"})
    # 96 draws frequently exceed the 12-per-k frozen random pool. Never switch to replacement.
    for w in WORKLOADS:
        if ("A3-96",w,None) in groups:
            matched.append({"group":"A3-96","workload":w,"resamples":0,
                            "note":"not computed: finite 12-per-k A1 pool; no replacement or new random controls"})
    effects=[]
    for w in WORKLOADS:
        by={s["group"]:s for s in summaries if s["workload"]==w and s["group"] in ("B0","B1","B2","B3")}
        if len(by)!=4 or any(s["evaluated"]!=12 for s in by.values()):continue
        for metric in ("mean_pruning_pct","best_of_12_pruning_pct"):
            b0,b1,b2,b3=(by[g][metric] for g in ("B0","B1","B2","B3"))
            effects.append({"workload":w,"metric":metric,"profile_without_raw_pp":b1-b0,
                "raw_without_profile_pp":b2-b0,"profile_with_raw_pp":b3-b2,"raw_with_profile_pp":b3-b1,
                "interaction_pp":(b3-b2)-(b1-b0)})
    overheads=[];failed_attempts=[]
    status_by={s["condition"]:s for s in statuses}
    for c in cfg["conditions"]:
        folder=out/"conditions"/c["id"];run=folder/"generation"
        for attempt in sorted((folder/"failed_attempts").glob("*/generation.json")):
            failed=load(attempt)
            failed_attempts.append({"condition":c["id"],"attempt":attempt.parent.name,
                                    "status":failed.get("status"),"elapsed_seconds":failed.get("elapsed_seconds"),
                                    "error":failed.get("error"),"cost_usd":None})
        count=load(folder/"token_count.json") if (folder/"token_count.json").exists() else {}
        meta=load(run/"generation.json") if (run/"generation.json").exists() else {}
        usage=meta.get("usage",{})
        overheads.append({"condition":c["id"],"group":c["group"],"workloads":";".join(c["workloads"]),
            "sample_records_per_file":c["sample_size"],"profile":c["profile"],
            "status":status_by.get(c["id"],{}).get("status"),"estimated_input_tokens":count.get("input_tokens"),
            "within_budget":count.get("within_budget"),"counting_seconds":count.get("elapsed_seconds"),
            "input_tokens":usage.get("input_tokens"),"output_tokens":usage.get("output_tokens"),
            **token_breakdown(usage),"max_output_tokens":cfg["max_output_tokens"],"stop_reason":meta.get("stop_reason"),
            "cache_creation_input_tokens":usage.get("cache_creation_input_tokens"),
            "cache_read_input_tokens":usage.get("cache_read_input_tokens"),
            "generation_seconds":meta.get("elapsed_seconds"),"validation_seconds":meta.get("validation_seconds"),"returned_model":meta.get("returned_model"),
            "estimated_cost_usd":usage_cost(usage,rates)})
    for name,data in (("candidate_results",candidates),("baseline_results",baselines),
                      ("condition_summary",summaries),("condition_status",statuses),
                      ("a3_96_call_summary",per_call),("matched_random",matched),("factorial_effects",effects),("ai_overheads",overheads),("failed_attempts",failed_attempts)):
        write_csv(report_dir/(name+".csv"),data)
    write_csv(report_dir/"sample_token_counts.csv",[
        {"condition":r["condition"],"workload":r["workloads"],
         "dataset_keys":r["sample_records_per_file"],"query_occurrences":r["sample_records_per_file"],
         "estimated_complete_input_tokens":r["estimated_input_tokens"],"actual_input_tokens":r["input_tokens"],
         "within_budget":r["within_budget"]}
        for r in overheads if r["sample_records_per_file"]])
    write_csv(report_dir/"preparation_overheads.csv",
              [{"operation":k,"seconds":v} for k,v in cfg["timing_seconds"].items()])
    prep=preparation_measurements(out,cfg)
    write_csv(report_dir/"preparation_benchmark.csv",preparation_rows(prep))
    condition_costs,workload_costs=design_overheads(cfg,rows,cache,overheads,prep,failed_attempts)
    write_csv(report_dir/"design_overheads_conditions.csv",condition_costs)
    write_csv(report_dir/"design_overheads_workloads.csv",workload_costs)
    save(report_dir/"report_metadata.json",{"cost_rates_usd_per_million":rates,
        "cache_rows":len(cache),"proposal_rows_with_aliases":len(candidates),
        "preparation_benchmark_available":prep is not None,
        "note":"aliases and shared construction times are not independent costs or evaluations"})
    if plots:make_plots(report_dir,candidates,summaries,baselines,overheads,sizes)
    print("Reports:",report_dir)

def make_plots(folder,rows,summaries,baselines,overheads,sizes):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    produced=set()
    managed={f"{stem}_{w}.png" for w in WORKLOADS for stem in (
        "A_fixed_k","A_information_loss","A_free_k","A3_96_free_k","A3_96_performance","B_performance","C_performance",
        "B_information_loss","B_interaction","B_input_tokens")}
    managed.update(("C_input_tokens.png","C_generation_time.png","C_generation_cost.png"))
    def savefig(fig,name,drawn=True):
        if drawn:
            fig.tight_layout();fig.savefig(folder/name,dpi=180);produced.add(name)
        plt.close(fig)
    def plot_baselines(ax,w):
        for r in baselines:
            if r["workload"]==w and r["algorithm"]=="OptimizedBloom":
                ax.axhline(float(r["pruning_pct"]),color="black",linestyle="--",label="Optimized Bloom")
    for w in WORKLOADS:
        fig,ax=plt.subplots(figsize=(8,4));drawn=False
        for group,offset,color in (("A1",-.12,"gray"),("A2",.12,"teal")):
            first=True
            for k in range(1,9):
                vals=[float(r["pruning_pct"]) for r in rows if r["group"]==group and r["workload"]==w
                      and r["character_count"]==k and r["evaluation_status"]=="evaluated"]
                if vals:
                    drawn=True
                    ax.scatter([k+offset]*len(vals),vals,s=17,alpha=.7,color=color,label=display_label(group,sizes) if first else None)
                    ax.plot([k+offset-.09,k+offset+.09],[statistics.median(vals)]*2,color=color,lw=2)
                    first=False
        plot_baselines(ax,w);ax.set(xlabel="Character count",ylabel="Pruning (%)",xticks=range(1,9),title=f"Fixed character count: candidate pruning — {w}")
        if ax.get_legend_handles_labels()[0]:ax.legend()
        savefig(fig,f"A_fixed_k_{w}.png",drawn)
        fig,axs=plt.subplots(1,2,figsize=(11,4),sharey=True);drawn=False
        for ax,group in zip(axs,("A1","A2")):
            first=True
            for k in range(1,9):
                valid=[r for r in rows if r["group"]==group and r["workload"]==w
                       and r["character_count"]==k and r["evaluation_status"]=="evaluated"]
                if not valid:continue
                drawn=True
                base=0
                for field,color,lab in (("pruning_pct","teal","Actual pruning"),("hashing_loss_pp","orange","Hashing loss"),("projection_loss_pp","gray","Projection loss")):
                    value=statistics.mean(float(r[field]) for r in valid)
                    ax.bar(k,value,bottom=base,color=color,label=lab if first else None);base+=value
                first=False
            ax.set(xlabel="Character count",xticks=range(1,9),title=display_label(group,sizes))
            if ax.get_legend_handles_labels()[0]:ax.legend(fontsize=8)
        axs[0].set_ylabel("Percentage points")
        fig.suptitle(f"Fixed character count: mean pruning and loss — {w}")
        savefig(fig,f"A_information_loss_{w}.png",drawn)
        fig,ax=plt.subplots(figsize=(7,4))
        free=[r for r in rows if r["group"]=="A3" and r["workload"]==w and r["candidate_status"]=="valid"]
        ax.bar(range(1,9),[sum(r["character_count"]==k for r in free) for k in range(1,9)])
        ax.set(xlabel="Selected character count",ylabel="Valid proposals",xticks=range(1,9),title=f"Basic AI: free character count ({len(free)}/12 valid proposals) — {w}")
        savefig(fig,f"A_free_k_{w}.png",bool(free))
        expanded=[r for r in rows if r["group"]=="A3-96" and r["workload"]==w and r["candidate_status"]=="valid"]
        fig,ax=plt.subplots(figsize=(8,4))
        ax.bar(range(1,9),[sum(r["character_count"]==k for r in expanded) for k in range(1,9)],color="teal")
        calls=len({r["source_condition"] for r in expanded})
        ax.set(xlabel="Selected character count",ylabel="Valid proposal slots (duplicates retained)",xticks=range(1,9),
               title=f"Basic AI: free character count — {w}\n{len(expanded)}/96 valid slots; {calls}/8 calls with valid proposals")
        savefig(fig,f"A3_96_free_k_{w}.png",bool(expanded))
        fig,ax=plt.subplots(figsize=(9,4));drawn=False
        compared=("A1","A2","A3-96");evaluated_counts=[]
        for i,g in enumerate(compared):
            vals=[float(r["pruning_pct"]) for r in rows if r["group"]==g and r["workload"]==w and r["evaluation_status"]=="evaluated"]
            evaluated_counts.append(len(vals))
            if vals:
                drawn|=g=="A3-96"
                ax.scatter([i]*len(vals),vals,s=17,alpha=.5,color="teal")
                ax.plot([i-.15,i+.15],[statistics.mean(vals)]*2,color="black",lw=2)
        plot_baselines(ax,w)
        ax.set(xticks=range(3),xticklabels=[f"{name}\n{n}/96 evaluated" for name,n in zip(("Uniform random: fixed counts", "Basic AI: fixed counts", "Basic AI: free counts"),evaluated_counts)],
               ylabel="Pruning (%)",title=f"Planned 96-slot budgets: candidate pruning — {w}")
        if ax.get_legend_handles_labels()[0]:ax.legend()
        savefig(fig,f"A3_96_performance_{w}.png",drawn)

        for label,groups in (("B",["B0","B1","B2","B3"]),("C",["C0","C1","C2","C3","C4"])):
            fig,ax=plt.subplots(figsize=(8,4));drawn=False
            for i,g in enumerate(groups):
                valid=[r for r in rows if r["group"]==g and r["workload"]==w and r["evaluation_status"]=="evaluated"]
                vals=[float(r["pruning_pct"]) for r in valid]
                if vals:
                    drawn|=i>0  # Do not publish B/C comparison with only reused A3.
                    ax.scatter([i]*len(vals),vals,alpha=.6,s=20,color="teal")
                    ax.plot([i-.15,i+.15],[statistics.mean(vals)]*2,color="black",lw=2)
            plot_baselines(ax,w)
            labels=[display_label(g,sizes) for g in groups] if label=="B" else ["0\nBasic only", *map(str,sizes)]
            labels=[name if any(r["group"]==g and r["workload"]==w and r["evaluation_status"]=="evaluated" for r in rows)
                    else name+"\n(no results)" for name,g in zip(labels,groups)]
            ax.set(xticks=range(len(groups)),xticklabels=labels,ylabel="Pruning (%)",
                   xlabel="Information source" if label=="B" else "Sample records per file",title=f"{'Information source' if label=='B' else 'Raw sample size'}: candidate pruning — {w}")
            if ax.get_legend_handles_labels()[0]:ax.legend()
            savefig(fig,f"{label}_performance_{w}.png",drawn)
        fig,ax=plt.subplots(figsize=(8,4))
        labels=["B0","B1","B2","B3"];drawn=False;first=True
        for i,g in enumerate(labels):
            valid=[r for r in rows if r["group"]==g and r["workload"]==w and r["evaluation_status"]=="evaluated"]
            if not valid:continue
            drawn|=i>0
            base=0
            for field,color,lab in (("pruning_pct","teal","Actual pruning"),("hashing_loss_pp","orange","Hashing loss"),("projection_loss_pp","gray","Projection loss")):
                value=statistics.mean(float(r[field]) for r in valid)
                ax.bar(i,value,bottom=base,color=color,label=lab if first else None);base+=value
            first=False
        ax.set(xticks=range(4),xticklabels=[display_label(g,sizes) for g in labels],ylabel="Percentage points",title=f"Mean information loss — {w}")
        if ax.get_legend_handles_labels()[0]:ax.legend()
        savefig(fig,f"B_information_loss_{w}.png",drawn)
        by={s["group"]:s for s in summaries if s["workload"]==w and s["group"] in ("B0","B1","B2","B3")
            and s["evaluated"]==12}
        if len(by)==4:
            fig,ax=plt.subplots(figsize=(6,4))
            for groups,label in ((("B0","B2"),"No profile"),(("B1","B3"),"Profile")):
                ax.plot([0,1],[by[g]["mean_pruning_pct"] for g in groups],marker="o",label=label)
            ax.set(xticks=[0,1],xticklabels=["No raw observations",f"{sizes[1]:,} raw records/file"],ylabel="Mean pruning (%)",title=f"Profile × raw observations: interaction — {w}")
            ax.legend();savefig(fig,f"B_interaction_{w}.png")
        fig,ax=plt.subplots(figsize=(8,4));drawn=False
        for i,g in enumerate(["B0","B1","B2","B3"]):
            sources={"B0":"A3"}.get(g,g)
            r=next((x for x in overheads if x["group"]==sources and w in x["workloads"].split(";")),None)
            if r and r["input_tokens"] is not None:
                ax.bar(i,r["input_tokens"],color="teal");drawn|=i>0
        ax.set(xticks=range(4),xticklabels=[display_label(g,sizes) for g in ("B0","B1","B2","B3")],ylabel="Actual input tokens",title=f"Information source: input token usage — {w}")
        savefig(fig,f"B_input_tokens_{w}.png",drawn)
    for metric,label,file in (("input_tokens","Actual input tokens","C_input_tokens.png"),
                              ("generation_seconds","Generation seconds","C_generation_time.png"),
                              ("estimated_cost_usd","Estimated cost (USD)","C_generation_cost.png")):
        fig,ax=plt.subplots(figsize=(8,4));drawn=False
        for w in WORKLOADS:
            by_size={r["sample_records_per_file"]:r[metric] for r in overheads
                     if r["group"] in ("A3","B2","C1","C3","C4") and w in r["workloads"].split(";")
                     and r[metric] is not None}
            drawn|=any(n>0 for n in by_size)
            if by_size:
                # Missing measurements are gaps, never zeros or interpolated values.
                ax.plot([0,*sizes],[by_size.get(n,float("nan")) for n in [0,*sizes]],marker="o",label=w)
        ax.set(xlabel="Sample records per file",ylabel=label,title="Raw sample size: "+label)
        if ax.get_legend_handles_labels()[0]:ax.legend()
        savefig(fig,file,drawn)
    # Remove obsolete generated figures only, after successful plotting.
    for name in managed-produced:
        (folder/name).unlink(missing_ok=True)


def display_label(group,sizes):
    return {"A1":"Uniform random", "A2":"Basic AI", "B0":"Basic only",
            "B1":"Basic + profile", "B2":f"Basic + raw\n({sizes[1]:,}/file)",
            "B3":f"Basic + profile + raw\n({sizes[1]:,}/file)"}.get(group,group)


def replot(out):
    """CSV-only path: no config, raw inputs, evaluation, API access or CSV rewrites."""
    folder=out/"report"
    def read(name):
        with (folder/(name+".csv")).open(newline="",encoding="utf-8") as f:
            return list(csv.DictReader(f))
    rows=read("candidate_results");summaries=read("condition_summary")
    baselines=read("baseline_results");overheads=read("ai_overheads")
    for r in rows:
        r["character_count"]=int(r["character_count"]) if r["character_count"] else None
    for r in summaries:
        r["evaluated"]=int(r["evaluated"])
        if r.get("mean_pruning_pct"):r["mean_pruning_pct"]=float(r["mean_pruning_pct"])
    for r in overheads:
        r["sample_records_per_file"]=int(r["sample_records_per_file"])
        for field in ("input_tokens","generation_seconds","estimated_cost_usd"):
            r[field]=float(r[field]) if r.get(field) else None
    # Recover actual frozen sample sizes from rows rather than assuming defaults.
    sizes=[]
    for group in ("C1","C2","C3","C4"):
        values={int(r["sample_records_per_file"]) for r in summaries if r["group"]==group}
        source="B2" if group=="C2" else group
        values.update(r["sample_records_per_file"] for r in overheads if r["group"]==source)
        if len(values)!=1:raise ValueError("Cannot infer frozen sample size for "+group+"; use report with a complete prepared run")
        sizes.append(values.pop())
    make_plots(folder,rows,summaries,baselines,overheads,sizes)
    print("Replotted existing CSVs only:",folder)
