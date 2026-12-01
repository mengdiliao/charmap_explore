"""Anthropic preflight and one explicitly requested generation per condition."""
import json
import os
import time
from urllib.request import Request, urlopen
from abc_design import digest, save, load, validate_candidates

BASE_URL="https://api.anthropic.com/v1/"

def request(endpoint,body):
    key=os.environ.get("ANTHROPIC_API_KEY")
    if not key:raise ValueError("Set ANTHROPIC_API_KEY")
    return Request(BASE_URL+endpoint,data=json.dumps(body).encode("utf-8"),
        headers={"x-api-key":key,"anthropic-version":"2023-06-01","content-type":"application/json"},
        method="POST")

def body(cfg,prompt):
    return {"model":cfg["model"],"messages":[{"role":"user","content":prompt}],
            "output_config":{"effort":cfg["effort"]}}

def count_tokens(out,cfg,c):
    folder=out/"conditions"/c["id"]
    path=folder/"token_count.json"
    if path.exists():
        r=load(path)
        if r["prompt_sha256"]!=c["prompt_sha256"] or r["model"]!=cfg["model"]:
            raise ValueError("Stale token count")
        # Re-evaluate the cached input count against the current output ceiling.
        count=r["input_tokens"]
        r.update(within_budget=count<=cfg["max_input_tokens"] and count+cfg["max_output_tokens"]<=cfg["context_limit"],
                 max_output_tokens=cfg["max_output_tokens"],max_input_tokens=cfg["max_input_tokens"],
                 context_limit=cfg["context_limit"])
        save(path,r)
        print(c["id"],count,"OK" if r["within_budget"] else "EXCEEDS BUDGET","(cached)")
        return r
    payload=body(cfg,(folder/"prompt.txt").read_text(encoding="utf-8"))
    start=time.perf_counter()
    payload.pop("output_config",None)  # Count the complete textual request; effort is a generation option.
    with urlopen(request("messages/count_tokens",payload),timeout=300) as response:
        raw=json.load(response)
    count=int(raw["input_tokens"])
    ok=count<=cfg["max_input_tokens"] and count+cfg["max_output_tokens"]<=cfg["context_limit"]
    r={"condition":c["id"],"prompt_sha256":c["prompt_sha256"],"model":cfg["model"],
       "input_tokens":count,"within_budget":ok,"elapsed_seconds":time.perf_counter()-start,
       "max_output_tokens":cfg["max_output_tokens"],"max_input_tokens":cfg["max_input_tokens"],"context_limit":cfg["context_limit"],
       "api_response":raw}
    save(path,r)
    print(c["id"],count,"OK" if ok else "EXCEEDS BUDGET")
    return r

def token_breakdown(usage):
    """Use provider-reported internal reasoning counts; never estimate absent fields."""
    total=usage.get("output_tokens")
    details=usage.get("output_tokens_details")
    thinking=details.get("thinking_tokens") if isinstance(details,dict) else None
    if type(thinking) is not int or type(total) is not int or not 0<=thinking<=total:
        thinking=None
    return {"thinking_tokens":thinking,
            "non_thinking_output_tokens":total-thinking if thinking is not None else None}

def consume_sse(response,log):
    """Keep raw events; accumulate text only, not thinking or reasoning blocks."""
    texts={};usage={};model=None;stop=None;message_id=None;ended=False
    for line in response:
        log.write(line);log.flush()
        if not line.startswith(b"data:"):continue
        raw=line[5:].strip()
        if not raw or raw==b"[DONE]":continue
        e=json.loads(raw);typ=e.get("type")
        if typ=="error":raise RuntimeError("API stream error: "+str(e.get("error")))
        if typ=="message_start":
            m=e["message"];model=m.get("model");message_id=m.get("id");usage.update(m.get("usage",{}))
        elif typ=="content_block_start":
            block=e["content_block"]
            if block["type"]=="text": texts[e["index"]]=block.get("text","")
        elif typ=="content_block_delta" and e["delta"]["type"]=="text_delta":
            i=e["index"];texts[i]=texts.get(i,"")+e["delta"]["text"]
        elif typ=="message_delta":
            stop=e["delta"].get("stop_reason",stop);usage.update(e.get("usage",{}))
        elif typ=="message_stop":ended=True
    if not ended:raise RuntimeError("Stream ended before message_stop")
    return "".join(texts[i] for i in sorted(texts)),{"returned_model":model,"usage":usage,
        "stop_reason":stop,"message_id":message_id,**token_breakdown(usage)}

def validate_saved(out,c):
    folder=out/"conditions"/c["id"];run=folder/"generation"
    if not (run/"response.txt").exists():raise ValueError("No complete response: "+c["id"])
    status=load(run/"generation.json")
    if status.get("stop_reason")!="end_turn":
        result={"status":"invalid_response","expected":12,"received":0,"valid":0,"candidates":[],
                "error":"Non-end_turn response"}
    else:
        try:doc=json.loads((run/"response.txt").read_text(encoding="utf-8"))
        except (ValueError,TypeError):
            result={"status":"invalid_response","expected":12,"received":0,"valid":0,"candidates":[],
                    "error":"Response not JSON"}
        else:result=validate_candidates(doc,c)
    result["response_sha256"]=digest(run/"response.txt")
    save(run/"validated.json",result)
    return result

def generate(out,cfg,c,retry_failed=False):
    folder=out/"conditions"/c["id"]; previous=folder/"generation"
    if previous.exists():
        meta=load(previous/"generation.json") if (previous/"generation.json").exists() else {}
        if not retry_failed or meta.get("status")!="failed" or (previous/"response.txt").exists():
            raise ValueError("Generation attempt already exists; only failed transport attempts can be explicitly retried")
    elif retry_failed:
        raise ValueError("No previous failed attempt")
    counted=count_tokens(out,cfg,c)
    if not counted["within_budget"]:raise ValueError("Input exceeds configured context budget; prepare a new run with revised sizes")
    # Check credentials before reserving an attempt.
    payload=body(cfg,(folder/"prompt.txt").read_text(encoding="utf-8"))
    payload.update(max_tokens=cfg["max_output_tokens"],stream=True)
    req=request("messages",payload)
    if previous.exists():
        archive=folder/"failed_attempts"/str(time.time_ns());archive.parent.mkdir(exist_ok=True)
        previous.rename(archive)
    run=folder/"generation";run.mkdir()
    save(run/"request.json",{"condition":c["id"],"model":cfg["model"],"effort":cfg["effort"],
        "max_tokens":cfg["max_output_tokens"],"prompt_sha256":c["prompt_sha256"],
        "estimated_input_tokens":counted["input_tokens"]})
    start=time.perf_counter()
    try:
        with urlopen(req,timeout=600) as response, (run/"api_raw.sse").open("wb") as log:
            text,meta=consume_sse(response,log)
        (run/"response.txt").write_text(text,encoding="utf-8")
        save(run/"generation.json",{**meta,"status":"received","elapsed_seconds":time.perf_counter()-start})
        validation_start=time.perf_counter()
        r=validate_saved(out,c)
        generation=load(run/"generation.json")
        generation["validation_seconds"]=time.perf_counter()-validation_start
        save(run/"generation.json",generation)
        print(c["id"],r["status"],r["valid"],"valid candidates")
    except Exception as e:
        if not (run/"generation.json").exists():
            save(run/"generation.json",{"status":"failed","error":str(e),"elapsed_seconds":time.perf_counter()-start})
        raise
