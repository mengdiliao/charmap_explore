"""Frozen proposal provenance and per-run, per-workload evaluation cache."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import time

from abc_design import (ROOT, WORKLOADS, aliases, config, design_id, digest,
                        load, save, select_conditions, verify_inputs, validate_candidates)

def read_candidates(out,cfg,selection="all",require=False):
    if selection.startswith("A1") and selection not in {"A1",*(f"A1_k{k}" for k in range(1,9))}:
        raise ValueError("Unknown random condition: "+selection)
    selected=select_conditions(cfg,selection) if not selection.startswith("A1") else []
    random=load(out/"random_candidates.json")
    rows=[r for r in random if selection in ("all","A","A1") or selection==r["condition"]]
    statuses=[]
    for c in selected:
        run=out/"conditions"/c["id"]/"generation"
        if not (run/"generation.json").exists():
            statuses.append({"condition":c["id"],"status":"not_generated","expected":12,"received":0,"valid":0})
            if require:raise ValueError("Generate required condition first: "+c["id"])
            continue
        meta=load(run/"generation.json")
        if not (run/"response.txt").exists():
            statuses.append({"condition":c["id"],"status":"failed","expected":12,"received":0,"valid":0})
            continue
        try:
            doc=json.loads((run/"response.txt").read_text(encoding="utf-8"))
            result=validate_candidates(doc,c) if meta.get("stop_reason")=="end_turn" else None
        except ValueError:result=None
        if result is None:
            result={"status":"invalid_response","expected":12,"received":0,"valid":0,"candidates":[]}
        result["response_sha256"]=digest(run/"response.txt")
        if (run/"validated.json").exists():
            prior=load(run/"validated.json")
            if prior["response_sha256"]!=result["response_sha256"]:
                raise ValueError("Generation response changed: "+c["id"])
        rows.extend(result["candidates"])
        statuses.append({"condition":c["id"],**{k:result[k] for k in ("status","expected","received","valid")}})
    return rows,statuses

def fingerprint(cfg):
    files=sorted((ROOT/"src/main/java").rglob("*.java"))+[ROOT/"build.gradle"]
    h=hashlib.sha256()
    for path in files:
        h.update(str(path.relative_to(ROOT)).encode());h.update(digest(path).encode())
    for name in ("input_sha256","partition_size","budget","partition_seed","hash_version"):
        h.update(json.dumps(cfg[name],sort_keys=True).encode())
    return h.hexdigest()

def cache_path(out,cfg):
    return out/"evaluation"/fingerprint(cfg)/"cache.json"

def read_cache(out,cfg):
    path=cache_path(out,cfg)
    return load(path) if path.exists() else {}

def cache_key(design,w):
    return design+"|"+w

def evaluate(out,cfg,selection,data,heap):
    data=data.resolve();verify_inputs(cfg,data)
    rows,_=read_candidates(out,cfg,selection,require=True)
    desired={"OptimizedBloom":{"positions":[],"workloads":set(WORKLOADS)}}
    for r in rows:
        if r["status"]!="valid":continue
        pos=r["positions"];id=design_id(pos)
        existing=desired.setdefault(id,{"positions":pos,"workloads":set()})
        if existing["positions"]!=pos:raise ValueError("Design ID collision")
        existing["workloads"].update(r["workloads"])
    path=cache_path(out,cfg);path.parent.mkdir(parents=True,exist_ok=True)
    lock=path.parent/"evaluate.lock"
    lock.mkdir()  # No concurrent writers in the same fingerprint.
    try:
        cache=read_cache(out,cfg);missing=[]
        for id,design in sorted(desired.items()):
            w=[w for w in WORKLOADS if w in design["workloads"] and cache_key(id,w) not in cache]
            if w:
                mask=sum(1<<WORKLOADS.index(x) for x in w)
                missing.append((id,mask,design["positions"]))
        if not missing:
            print("All requested candidate-workload evaluations already cached.")
            return
        batch=path.parent/f"batch_{time.time_ns()}";batch.mkdir()
        tsv=batch/"designs.tsv"
        tsv.write_text("".join(f"{id}\t{mask}\t"+ ";".join(map(str,pos))+"\n" for id,mask,pos in missing),encoding="ascii")
        cmd=[str(ROOT/"gradlew"),"--console=plain","abcEvaluator",
             "-PdataDir="+str(data),"-PoutputDir="+str(batch/"benchmark"),
             "-Pcandidates="+str(tsv),"-PpartitionSize="+str(cfg["partition_size"]),
             "-Pbudget="+str(cfg["budget"]),"-Pseed="+str(cfg["partition_seed"]),"-Pheap="+heap]
        save(batch/"request.json",{"command":cmd,"evaluation_fingerprint":fingerprint(cfg),
                                   "design_count":len(missing),"selection":selection})
        start=time.perf_counter()
        subprocess.run(cmd,cwd=ROOT,check=True)
        elapsed=time.perf_counter()-start
        result=batch/"benchmark"/"results.csv"
        expected={cache_key("Oracle",w) for w in WORKLOADS}
        for id,mask,_ in missing:
            expected.update(cache_key(id,w) for i,w in enumerate(WORKLOADS) if mask&(1<<i))
        actual={}
        with result.open(newline="",encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if None in r or any(v is None for v in r.values()):
                    raise ValueError("Malformed evaluator CSV")
                key=cache_key(r["algorithm"],r["workload"])
                if key in actual or key not in expected:raise ValueError("Unexpected/duplicate evaluation row "+key)
                if int(r["false_negatives"])!=0:raise ValueError("False negative "+key)
                if int(r["partition_size"])!=cfg["partition_size"] or int(r["budget_bytes"])!=cfg["budget"]:
                    raise ValueError("Evaluator configuration mismatch")
                r["evaluation_batch"]=str(batch.relative_to(out))
                actual[key]=r
        if set(actual)!=expected:raise ValueError("Missing evaluator rows")
        for key,row in actual.items():
            if key in cache and cache[key]["retained"]!=row["retained"]:
                raise ValueError("Non-reproducible cached counts: "+key)
            if key not in cache:cache[key]=row
        save(batch/"runtime.json",{"wall_seconds":elapsed,"results_sha256":digest(result)})
        tmp=path.with_suffix(".tmp");save(tmp,cache);tmp.replace(path)
        print(f"Cached {len(actual)} result rows in {path}")
    finally:
        lock.rmdir()
