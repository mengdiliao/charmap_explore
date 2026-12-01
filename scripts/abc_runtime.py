"""Select observed winners without new AI calls; run full-occurrence JMH passes."""
import csv
import platform
import statistics
import subprocess
import time
from pathlib import Path
from abc_design import ROOT, WORKLOADS, design_id, verify_inputs, save, load, digest
from abc_evaluation import read_candidates, read_cache, cache_key, fingerprint

GROUPS=("A1","A3","B1","B2","B3","C4")

def runtime_targets(rows,cache,allow_partial=False):
    """Choose best evaluated valid proposal by pruning rate, then canonical design ID."""
    targets=[];selected={}
    def add(group,w,id,pos,result):
        targets.append({"group":group,"workload":w,"design_id":id,"positions":pos,
                        "pruning_pct":float(result["pruning_pct"]),"retained":int(result["retained"]),
                        "queries":int(result["queries"]),"dataset_rows":int(result["dataset_rows"])})
        obj=selected.setdefault(id,{"positions":pos,"workloads":{}})
        if obj["positions"]!=pos:raise ValueError("Design ID collision")
        obj["workloads"][w]=result
    for w in WORKLOADS:
        bloom=cache.get(cache_key("OptimizedBloom",w))
        if not bloom:raise ValueError("Evaluate Bloom before runtime benchmark")
        add("OptimizedBloom",w,"OptimizedBloom",[],bloom)
        for group in GROUPS:
            pool=[r for r in rows if r["condition"].split("_")[0]==group and w in r["workloads"] and r["status"]=="valid"]
            scored=[]
            for r in pool:
                id=design_id(r["positions"]);result=cache.get(cache_key(id,w))
                if result:scored.append((id,r["positions"],result))
            if not scored or len(scored)!=len(pool):
                if allow_partial:continue
                raise ValueError(f"Finish candidate evaluation for {group}/{w} before runtime")
            id,pos,result=min(scored,key=lambda x:(int(x[2]["retained"]),x[0]))
            add("B0" if group=="A3" else group,w,id,pos,result)
    return targets,selected

def runtime(out,cfg,data,heap,forks,warmup,iterations,allow_partial=False):
    if min(forks,warmup,iterations)<1:raise ValueError("Positive iteration counts required")
    data=data.resolve();verify_inputs(cfg,data)
    rows,statuses=read_candidates(out,cfg)
    if not allow_partial:
        wanted={c["id"] for c in cfg["conditions"] if c["group"] in GROUPS}
        done={s["condition"] for s in statuses if s["status"] in ("complete","partial") and s["valid"]>0}
        if wanted-done:raise ValueError("Missing usable generation: "+", ".join(sorted(wanted-done)))
    targets,selected=runtime_targets(rows,read_cache(out,cfg),allow_partial)
    # Construction is unique per design, pruning unique per design/workload.
    folder=out/"runtime"/f"jmh_{time.time_ns()}";folder.mkdir(parents=True)
    save(folder/"targets.json",targets)
    plan=[]
    for id,obj in sorted(selected.items()):
        spec=";".join(map(str,obj["positions"])) or "Bloom"
        first=next(iter(obj["workloads"].values()))
        plan.append({"id":id,"operation":"construction","spec":spec,"workload":"",
                     "expected_retained":"","operations":int(first["dataset_rows"])})
        for w,result in sorted(obj["workloads"].items()):
            plan.append({"id":id,"operation":"pruning","spec":spec,"workload":w,
                         "expected_retained":int(result["retained"]),"operations":int(result["queries"])})
    manifest=folder/"designs.tsv"
    manifest.write_text("".join("\t".join(str(r[k]) for k in ("id","operation","spec","workload","expected_retained"))+"\n" for r in plan),encoding="ascii")
    cmd=[str(ROOT/"gradlew"),"--console=plain","abcRuntime","-PdataDir="+str(data),
         "-PruntimeDesigns="+str(manifest),"-PruntimeOutput="+str(folder/"raw"),
         "-PpartitionSize="+str(cfg["partition_size"]),"-Pbudget="+str(cfg["budget"]),
         "-Pseed="+str(cfg["partition_seed"]),"-Pheap="+heap,
         "-PruntimeForks="+str(forks),"-PruntimeWarmup="+str(warmup),"-PruntimeIterations="+str(iterations)]
    save(folder/"request.json",{"command":cmd,"plan":plan,"fingerprint":fingerprint(cfg),
         "input_sha256":cfg["input_sha256"],"forks":forks,"warmup_iterations":warmup,"measurement_iterations":iterations,
         "allow_partial":allow_partial,"platform":platform.platform(),"machine":platform.machine(),
         "processor":platform.processor(),"python":platform.python_version(),"heap":heap})
    subprocess.run(cmd,cwd=ROOT,check=True)
    verify_inputs(cfg,data)
    result=[];samples=[];by={}
    for r in plan:
        name=r["id"]+"_"+r["operation"]+("_"+r["workload"] if r["workload"] else "")+".json"
        raw=load(folder/"raw"/name)
        if len(raw)!=1:raise ValueError("Expected one JMH result: "+name)
        metric=raw[0]["primaryMetric"]
        if metric["scoreUnit"]!="s/op":raise ValueError("Unexpected unit: "+name)
        data_rows=metric["rawData"]
        if len(data_rows)!=forks or any(len(f)!=iterations for f in data_rows):
            raise ValueError("Incomplete JMH measurements: "+name)
        values=[float(v) for f in data_rows for v in f]
        if not all(v>0 for v in values):raise ValueError("Nonpositive timing")
        for fi,measurements in enumerate(data_rows,1):
            for it,value in enumerate(measurements,1):
                samples.append({"design_id":r["id"],"operation":r["operation"],"workload":r["workload"],
                    "fork":fi,"iteration":it,"seconds":value})
        mean=statistics.mean(values);median=statistics.median(values)
        row={"design_id":r["id"],"operation":r["operation"],"workload":r["workload"],
             "positions":r["spec"],"operations_per_pass":r["operations"],"samples":len(values),
             "mean_seconds":mean,"median_seconds":median,"stddev_seconds":statistics.stdev(values) if len(values)>1 else None,
             "mean_ns_per_record":mean*1e9/r["operations"],"records_per_second":r["operations"]/mean,
             "jmh_version":raw[0].get("jmhVersion"),"jdk_version":raw[0].get("jdkVersion"),
             "vm_name":raw[0].get("vmName"),"vm_version":raw[0].get("vmVersion"),
             "raw_file":name,"raw_sha256":digest(folder/"raw"/name)}
        by[(r["id"],r["operation"],r["workload"])]=row;result.append(row)
    for row in result:
        base=by[("OptimizedBloom",row["operation"],row["workload"])]
        row["mean_time_ratio_vs_bloom"]=row["mean_seconds"]/base["mean_seconds"]
    comparisons=[]
    for t in targets:
        build=by[(t["design_id"],"construction","")];prune=by[(t["design_id"],"pruning",t["workload"])]
        comparisons.append({**t,"positions":";".join(map(str,t["positions"])),
            "construction_mean_seconds":build["mean_seconds"],"construction_median_seconds":build["median_seconds"],
            "construction_stddev_seconds":build["stddev_seconds"],"construction_keys_per_second":build["records_per_second"],
            "construction_ratio_vs_bloom":build["mean_time_ratio_vs_bloom"],
            "pruning_mean_seconds":prune["mean_seconds"],"pruning_median_seconds":prune["median_seconds"],
            "pruning_stddev_seconds":prune["stddev_seconds"],"pruning_ns_per_query":prune["mean_ns_per_record"],
            "pruning_queries_per_second":prune["records_per_second"],"pruning_ratio_vs_bloom":prune["mean_time_ratio_vs_bloom"]})
    for name,data_rows in (("runtime_summary",result),("runtime_iterations",samples),("runtime_comparison",comparisons)):
        with (folder/(name+".csv")).open("w",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(data_rows[0]));writer.writeheader();writer.writerows(data_rows)
    save(folder/"complete.json",{"fingerprint":fingerprint(cfg),"targets":len(targets),"unique_measurements":len(result),
         "allow_partial":allow_partial,"finished":True})
    print("Runtime reports:",folder)
