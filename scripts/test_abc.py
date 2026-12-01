"""Offline ABC tests: no Anthropic credentials or full Shalla input required."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import os

from abc_design import (condition_plan, random_candidates, render_prompt, validate_candidates,
                        prepare, config, load, digest, WORKLOADS, save, upgrade_output_budget)
from abc_api import consume_sse, count_tokens, generate, token_breakdown
from abc_evaluation import read_candidates, cache_key
from abc_design import design_id
from abc_overheads import measure_preparation, preparation_measurements, design_overheads
from abc_runtime import runtime_targets

def event(obj):
    return ("data: "+json.dumps(obj)+"\n\n").encode()

def sse(text):
    return b"".join(event(e) for e in [
        {"type":"message_start","message":{"id":"fixture","model":"fixture","usage":{"input_tokens":123}}},
        {"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"not candidate"}},
        {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"ignore"}},
        {"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}},
        {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":text}},
        {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":30,"output_tokens_details":{"thinking_tokens":23}}},
        {"type":"message_stop"}])

class ABCDesignTest(unittest.TestCase):
    def test_plan_and_random(self):
        plan=condition_plan([2000,8000,16000,32000])
        self.assertEqual(len(plan),21)
        self.assertEqual(sum(c["sample_size"]==8000 for c in plan),4)
        random=random_candidates()
        self.assertEqual(random,random_candidates())
        self.assertEqual(len(random),96)
        self.assertEqual(len({tuple(r["positions"]) for r in random}),96)
        self.assertEqual(Counter(map(lambda r:len(r["positions"]),random)),{k:12 for k in range(1,9)})
        self.assertEqual(sum(len(c["workloads"])*12 for c in plan)+192,552)

    def test_validation(self):
        c=condition_plan([1,2,3,4])[0]
        doc={"candidates":[{"positions":[i],"reason":"test"} for i in range(12)]}
        self.assertEqual(validate_candidates(doc,c)["status"],"complete")
        doc["candidates"][1]["positions"]=[0]
        doc["candidates"][2]["positions"]=[0,1]
        doc["candidates"][3]["positions"]=[True]
        result=validate_candidates(doc,c)
        self.assertEqual(result["valid"],9)
        self.assertEqual(result["status"],"partial")
        free=condition_plan([1,2,3,4])[8]
        result=validate_candidates({"candidates":[{"positions":[-1,2,-3,0],"reason":"test"},
                                                  {"positions":[0,2,-3,-1],"reason":"same"}]},free)
        self.assertEqual(result["valid"],1)
        self.assertEqual(result["candidates"][0]["positions"],[0,2,-3,-1])
        self.assertEqual(len(result["candidates"]),12)

    def test_sse(self):
        log=io.BytesIO()
        text,meta=consume_sse(io.BytesIO(sse('{"candidates":[]}')),log)
        self.assertEqual(text,'{"candidates":[]}')
        self.assertEqual(meta["usage"],{"input_tokens":123,"output_tokens":30,"output_tokens_details":{"thinking_tokens":23}})
        self.assertEqual(meta["thinking_tokens"],23)
        self.assertEqual(meta["non_thinking_output_tokens"],7)
        self.assertEqual(token_breakdown({"output_tokens":30}),{"thinking_tokens":None,"non_thinking_output_tokens":None})
        self.assertEqual(meta["stop_reason"],"end_turn")
        with self.assertRaises(RuntimeError):consume_sse(io.BytesIO(b""),io.BytesIO())

    def test_offline_prepare_and_mock_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);data=root/"data";data.mkdir();out=root/"out"
            stored=["aa.com","bb.org","www.x.com","10.0.0.1","c.net","www.y.co.uk","d.eu","xy"]
            uniform=["aa.com","zz.org","aa.com","10.0.0.1","c.net","d.eu","xy","new.test"]
            zipf=["aa.com"]*6+["not.found","bb.org"]
            for name,keys in (("dataset.txt",stored),("queries_uniform.txt",uniform),("queries_zipf.txt",zipf)):
                (data/name).write_text("\n".join(keys)+"\n",encoding="ascii")
            prepare(data,out,[1,2,4,8],"fixture",True,800000)
            cfg=config(out);plan={c["id"]:c for c in cfg["conditions"]}
            self.assertEqual(len(plan),21)
            self.assertEqual(cfg["max_output_tokens"],128000)
            cfg["max_output_tokens"]=16000;save(out/"config.json",cfg)
            upgrade_output_budget(out);cfg=config(out)
            self.assertEqual(cfg["max_output_tokens"],128000)
            self.assertEqual(load(out/"config.before_output_16000.json")["max_output_tokens"],16000)
            for source,keys in (("dataset",stored),("uniform",uniform),("zipf",zipf)):
                for n in [1,2,4,8]:self.assertEqual(load(out/"samples"/f"{source}_{n}.json"),keys[:n])
            basic=(out/"conditions/A3/prompt.txt").read_text()
            for omitted in ("Shalla","Uniform","Zipfian","global_positive","aa.com","dataset_samples","Empirical profile"):
                self.assertNotIn(omitted,basic)
            sampled=(out/"conditions/B2_zipf/prompt.txt").read_text()
            combined=(out/"conditions/B3_zipf/prompt.txt").read_text()
            profiled=(out/"conditions/B1_zipf/prompt.txt").read_text()
            self.assertIn('"query_samples":["aa.com","aa.com"]',sampled)
            self.assertNotIn("Empirical profile",sampled)
            self.assertNotIn("dataset_samples",profiled)
            self.assertNotIn("global_positive",profiled)
            self.assertIn("positive_rate_by_category_pct",profiled)
            self.assertIn('"query_samples":["aa.com","aa.com"]',combined)
            self.assertEqual(len(load(out/"sample_representativeness.json")),12)
            before=digest(out/"config.json")
            measure_preparation(out,cfg,data)
            self.assertEqual(digest(out/"config.json"),before)
            prep=preparation_measurements(out,cfg)
            self.assertEqual(len(prep["sampling"]),12)
            self.assertEqual(len(prep["sample_diagnostics"]),12)
            self.assertEqual(len(prep["prompt_seconds"]),21)
            self.assertEqual(len(prep["random_seconds"]),8)
            candidates={"candidates":[{"positions":[i],"reason":"test"} for i in range(12)]}
            with patch.dict(os.environ,{"ANTHROPIC_API_KEY":"fixture"}):
                with patch("abc_api.urlopen",return_value=io.BytesIO(b'{"input_tokens":100}')):
                    result=count_tokens(out,cfg,plan["A3"])
                    self.assertTrue(result["within_budget"])
                with patch("abc_api.urlopen",side_effect=AssertionError("cached count should be reused")):
                    smaller={**cfg,"context_limit":128050}
                    self.assertFalse(count_tokens(out,smaller,plan["A3"])["within_budget"])
                    self.assertTrue(count_tokens(out,cfg,plan["A3"])["within_budget"])
                with patch("abc_api.urlopen",return_value=io.BytesIO(sse(json.dumps(candidates)))):
                    generate(out,cfg,plan["A3"])
                self.assertEqual(load(out/"conditions/A3/generation/validated.json")["valid"],12)
                with self.assertRaises(ValueError):generate(out,cfg,plan["A3"])
            rows,status=read_candidates(out,cfg,"A3",require=True)
            self.assertEqual(len(rows),12)
            self.assertEqual(status[0]["status"],"complete")
            self.assertEqual(rows[0]["workloads"],list(WORKLOADS))
            cache={}
            for r in rows:
                for w in WORKLOADS:
                    id=design_id(r["positions"])
                    cache[cache_key(id,w)]={"algorithm":id,"retained":"9","pruning_pct":"10",
                        "construction_seconds":"2","pruning_seconds":"3","metadata_total_bytes":"100"}
            condition_costs,workload_costs=design_overheads(cfg,rows,cache,[{"condition":"A3","status":"complete",
               "counting_seconds":1,"generation_seconds":10,"validation_seconds":0.1}],prep)
            a3=next(r for r in condition_costs if r["source_condition"]=="A3")
            self.assertEqual(a3["candidate_construction_seconds"],24)
            self.assertEqual(a3["candidate_pruning_seconds"],72)
            self.assertGreater(a3["estimated_total_design_seconds"],107)
            b1=next(r for r in condition_costs if r["source_condition"]=="B1_uniform")
            self.assertIsNone(b1["estimated_total_design_seconds"])
            self.assertGreater(b1["dataset_profiling_seconds"],0)
            b0=[r for r in workload_costs if r["group"]=="B0"]
            self.assertEqual(len(b0),2)
            self.assertEqual(b0[0]["candidate_construction_seconds"],24)
            self.assertEqual(b0[0]["candidate_pruning_seconds"],36)
            self.assertEqual(b0[0]["source_condition"],"A3")
            (out/"conditions/A3/prompt.txt").write_text("modified")
            with self.assertRaises(ValueError):config(out)

    def test_runtime_selection_dedup(self):
        rows=[{"condition":"A1_k1","positions":[0],"workloads":list(WORKLOADS),"status":"valid"},
              {"condition":"A3","positions":[0],"workloads":list(WORKLOADS),"status":"valid"}]
        cache={}
        for w in WORKLOADS:
            for id in ("OptimizedBloom",design_id([0])):
                cache[cache_key(id,w)]={"retained":"9","queries":"10","dataset_rows":"8","pruning_pct":"10"}
        targets,selected=runtime_targets(rows,cache,True)
        self.assertEqual(len(targets),6)
        self.assertEqual(len(selected),2)
        self.assertEqual(set(selected[design_id([0])]["workloads"]),set(WORKLOADS))
        with self.assertRaises(ValueError):runtime_targets(rows,cache,False)

if __name__=="__main__":unittest.main()
