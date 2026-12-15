"""Independent offline preparation timing and attributable design-cost estimates."""
import platform
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from abc_design import (WORKLOADS, verify_inputs, save, load, digest, prefix,
                        prefix_profile, profiles, render_prompt, random_candidates, design_id)
from abc_evaluation import cache_key

def measure_preparation(out,cfg,data):
    """Re-measure existing preparation without modifying frozen prompts, samples or API state."""
    data=data.resolve();verify_inputs(cfg,data)
    dest=out/"preparation_benchmark"
    dest.mkdir(exist_ok=True)
    folder=dest/f"run_{time.time_ns()}";folder.mkdir()
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        prof=profiles(data,tmp)
        for w in WORKLOADS:
            if load(tmp/"profiles"/f"{w}_prompt.json")!=load(out/"profiles"/f"{w}_prompt.json"):
                raise ValueError("Recomputed profile differs: "+w)
    samples={};sampling=[];diagnostics=[]
    for n in cfg["sample_sizes"]:
        for source,name in (("dataset","dataset.txt"),*((w,f"queries_{w}.txt") for w in WORKLOADS)):
            start=time.perf_counter();keys=prefix(data/name,n);seconds=time.perf_counter()-start
            path=out/"samples"/f"{source}_{n}.json"
            if keys!=load(path):raise ValueError("Recomputed sample differs: "+str(path))
            samples[(source,n)]=keys
            sampling.append({"source":source,"records":n,"seconds":seconds,
                             "sample_sha256":digest(path)})
            start=time.perf_counter();profile=prefix_profile(keys);elapsed=time.perf_counter()-start
            if profile!=load(out/"samples"/f"{source}_{n}_internal_profile.json"):
                raise ValueError("Recomputed sample diagnostic differs")
            diagnostics.append({"source":source,"records":n,"seconds":elapsed})
    prompt_times={}
    for c in cfg["conditions"]:
        n=c["sample_size"];w=c["workloads"][0]
        profile=load(out/"profiles"/f"{w}_prompt.json") if c["profile"] else None
        start=time.perf_counter()
        raw={"dataset_samples":samples[("dataset",n)],"query_samples":samples[(w,n)]} if n else None
        text=render_prompt(c,profile,raw)
        prompt_times[c["id"]]=time.perf_counter()-start
        if text!=(out/"conditions"/c["id"]/"prompt.txt").read_text(encoding="utf-8"):
            raise ValueError("Recomputed prompt differs: "+c["id"])
    random_times={}
    if random_candidates(random_times)!=load(out/"random_candidates.json"):
        raise ValueError("Recomputed random proposals differ")
    verify_inputs(cfg,data)
    result={"version":"preparation-v1","input_sha256":cfg["input_sha256"],
            "sample_sizes":cfg["sample_sizes"],"prompt_sha256":{c["id"]:c["prompt_sha256"] for c in cfg["conditions"]},
            "random_sha256":cfg["random_sha256"],"profiling_seconds":prof,"sampling":sampling,
            "sample_diagnostics":diagnostics,"prompt_seconds":prompt_times,"random_seconds":random_times,
            "platform":platform.platform(),"machine":platform.machine(),
            "python_version":platform.python_version(),
            "protocol":"single replay per operation, independent file prefix for each n; warm filesystem cache possible; no API calls"}
    save(folder/"measurements.json",result)
    # Atomic pointer: retain all earlier measurements for provenance.
    path=dest/"latest.json";tmp=dest/"latest.tmp";save(tmp,{"folder":folder.name});tmp.replace(path)
    print("Preparation timing:",folder)

def preparation_measurements(out,cfg):
    root=out/"preparation_benchmark"
    if not (root/"latest.json").exists():return None
    data=load(root/load(root/"latest.json")["folder"]/"measurements.json")
    prompts={c["id"]:c["prompt_sha256"] for c in cfg["conditions"]}
    if (data["input_sha256"]!=cfg["input_sha256"] or data["sample_sizes"]!=cfg["sample_sizes"] or
        any(data["prompt_sha256"].get(c["id"])!=c["prompt_sha256"]
            for c in cfg["conditions"] if c["group"]!="A3-96") or
        any(value!=prompts.get(key)
            for key,value in data["prompt_sha256"].items()) or
        data["random_sha256"]!=cfg["random_sha256"]):
        raise ValueError("Preparation timing provenance mismatch")
    return data

def preparation_rows(measurements):
    if measurements is None:return []
    rows=[]
    for key,value in measurements["profiling_seconds"].items():
        rows.append({"operation":"profiling","source":key,"records":"","seconds":value})
    for key,rows_in in (("sampling",measurements["sampling"]),("sample_diagnostics",measurements["sample_diagnostics"])):
        rows.extend({"operation":key,"source":r["source"],"records":r["records"],"seconds":r["seconds"]} for r in rows_in)
    for key,items in (("prompt_render",measurements["prompt_seconds"]),("random_selection",measurements["random_seconds"])):
        rows.extend({"operation":key,"source":name,"records":"","seconds":v} for name,v in items.items())
    return rows

def _sum(values):
    values=list(values)
    return sum(values) if all(x is not None for x in values) else None

def _num(row,key):
    v=row.get(key)
    return float(v) if v is not None and v!="" else None

def design_overheads(cfg,rows,cache,api_rows,measurements,failed_attempts=()):
    """Standalone design-cost estimates, not the summed wall clock of the cached experiment.

    Candidate selection includes one construction per unique candidate and one compressed
    pruning pass per candidate/workload. Excludes diagnostics, serialization, separate
    correctness pass and data-load/partition time. A/B/C aliases never create extra calls.
    """
    by=defaultdict(list)
    for r in rows:
        if r["status"]=="valid":by[r["condition"]].append(r)
    api={r["condition"]:r for r in api_rows}
    retry_counts=defaultdict(int); retry_times=defaultdict(list)
    for r in failed_attempts:
        retry_counts[r["condition"]]+=1
        retry_times[r["condition"]].append(_num(r,"elapsed_seconds"))
    prep=measurements or {}
    prof=prep.get("profiling_seconds",{})
    sampling={(r["source"],r["records"]):r["seconds"] for r in prep.get("sampling",[])}
    plan=[{"id":f"A1_k{k}","group":"A1","profile":False,"sample_size":0,"workloads":list(WORKLOADS)} for k in range(1,9)]+cfg["conditions"]
    conditions=[];per_workload=[]
    for c in plan:
        id=c["id"];is_random=c["group"]=="A1";n=c["sample_size"]
        usage=api.get(id,{})
        base={"source_condition":id,"group":c["group"],"sample_records_per_file":n,
              "profile":c["profile"],"valid_candidates":len(by[id]),
              "requested_candidates":12,"generation_status":"random" if is_random else usage.get("status"),
              "archived_failed_attempts":retry_counts[id],
              "archived_failed_attempt_seconds":_sum(retry_times[id]),
              "input_tokens":0 if is_random else usage.get("input_tokens"),
              "output_tokens":0 if is_random else usage.get("output_tokens"),
              "thinking_tokens":0 if is_random else usage.get("thinking_tokens"),
              "non_thinking_output_tokens":0 if is_random else usage.get("non_thinking_output_tokens"),
              "ai_cost_usd":0 if is_random else usage.get("estimated_cost_usd")}
        ids=sorted({design_id(r["positions"]) for r in by[id]})
        for workloads,view in [(c["workloads"],"condition")]+[([w],"workload") for w in c["workloads"]]:
            dataset_profile=_sum((prof.get("dataset_profiling_seconds"),prof.get("dataset_profile_finalize_seconds"))) if c["profile"] else 0
            workload_profile=_sum(prof.get(f"{w}_{phase}_seconds") for w in workloads for phase in ("profiling","profile_finalize")) if c["profile"] else 0
            dataset_sampling=sampling.get(("dataset",n)) if n else 0
            workload_sampling=_sum(sampling.get((w,n)) for w in workloads) if n else 0
            prompt=0 if is_random else prep.get("prompt_seconds",{}).get(id)
            random_time=prep.get("random_seconds",{}).get(id) if is_random else 0
            count_time=0 if is_random else usage.get("counting_seconds")
            gen_time=0 if is_random else usage.get("generation_seconds")
            validation_time=0 if is_random else usage.get("validation_seconds")
            wanted=[(d,w) for d in ids for w in workloads]
            found={(d,w):cache.get(cache_key(d,w)) for d,w in wanted}
            evaluated=sum(r is not None for r in found.values())
            all_evaluated=bool(wanted) and evaluated==len(wanted)
            construction=pruning=None
            if all_evaluated:
                # Take a single measured construction for each design, even if cached separately by workload.
                construction=_sum(_num(found[(d,workloads[0])],"construction_seconds") for d in ids)
                pruning=_sum(_num(r,"pruning_seconds") for r in found.values())
            winner_time=None;winners={}
            if all_evaluated:
                start=time.perf_counter()
                for w in workloads:winners[w]=min((found[(d,w)] for d in ids),key=lambda x:(int(x["retained"]),x["algorithm"]))
                winner_time=time.perf_counter()-start
            selection=_sum((construction,pruning,winner_time))
            prep_seconds=_sum((dataset_profile,workload_profile,dataset_sampling,workload_sampling,prompt,random_time))
            before_selection=_sum((prep_seconds,count_time,gen_time,validation_time))
            total=_sum((before_selection,selection))
            row={**base,"workloads":";".join(workloads),"evaluated_candidate_workloads":evaluated,
                 "expected_candidate_workloads":len(wanted),"dataset_profiling_seconds":dataset_profile,
                 "workload_profiling_seconds":workload_profile,"dataset_sampling_seconds":dataset_sampling,
                 "workload_sampling_seconds":workload_sampling,"prompt_render_seconds":prompt,
                 "random_generation_seconds":random_time,"preparation_seconds":prep_seconds,
                 "token_counting_seconds":count_time,"ai_generation_seconds":gen_time,
                 "candidate_validation_seconds":validation_time,"winner_ranking_seconds":winner_time,
                 "candidate_construction_seconds":construction,"candidate_pruning_seconds":pruning,
                 "candidate_selection_seconds":selection,"design_before_selection_seconds":before_selection,
                 "estimated_total_design_seconds":total,
                 "timing_scope":"standalone estimate; excludes archived failed attempts, offline diagnostics and shared infrastructure"}
            if view=="condition":
                conditions.append(row)
            else:
                w=workloads[0]
                best=winners.get(w)
                row.update(workload=w,best_pruning_pct=float(best["pruning_pct"]) if best else None,
                           selected_design_id=best["algorithm"] if best else None,
                           selected_metadata_bytes=int(best["metadata_total_bytes"]) if best else None,
                           shared_generation=len(c["workloads"])>1)
                per_workload.append(row)
                for alias in {"A3":("B0","C0"),"B2":("C2",)}.get(c["group"],()):
                    per_workload.append({**row,"group":alias})
    return conditions,per_workload
