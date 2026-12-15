#!/usr/bin/env python3
"""ABC: prepare offline, count tokens, generate one condition, evaluate, report."""
import argparse
from pathlib import Path
from abc_design import (ROOT, DEFAULT_SIZES, MODEL, MAX_INPUT, prepare, config, select_conditions, upgrade_output_budget, add_a3_96)
from abc_api import count_tokens, generate, validate_saved
from abc_evaluation import evaluate
from abc_reporting import report, replot
from abc_overheads import measure_preparation
from abc_runtime import runtime

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("prepare",help="Offline preparation of all conditions and prefix samples")
    p.add_argument("--data",type=Path,default=ROOT/"data/shalla")
    p.add_argument("--sample-sizes",type=int,nargs=4,default=DEFAULT_SIZES)
    p.add_argument("--model",default=MODEL)
    p.add_argument("--max-input-tokens",type=int,default=MAX_INPUT)
    p.add_argument("--allow-unpinned",action="store_true",help="Synthetic/local fixture only")
    for name in ("count-tokens","generate","validate","evaluate","report","list","upgrade-output-budget","measure-preparation","runtime","add-a3-96","replot"):
        a=sub.add_parser(name)
        if name in ("count-tokens","generate","validate","evaluate"):
            a.add_argument("--condition",required=name in ("generate","validate"),default="all",
                           help="Exact ID from list; A/B/C/all for count/evaluate, A1 or A1_kN for evaluate")
        if name=="generate":
            a.add_argument("--retry-failed",action="store_true",help="Archive a failed transport attempt and explicitly make another paid request")
        if name in ("evaluate","measure-preparation","runtime"):
            a.add_argument("--data",type=Path,help="Relocated input directory; hashes must match")
            if name in ("evaluate","runtime"):a.add_argument("--heap",default="8g")
        if name=="runtime":
            a.add_argument("--forks",type=int,default=2)
            a.add_argument("--warmup",type=int,default=3)
            a.add_argument("--iterations",type=int,default=5)
            a.add_argument("--allow-partial",action="store_true",help="Smoke/debug only; benchmark available fully evaluated groups")
        if name=="report":
            a.add_argument("--plots",action="store_true")
            a.add_argument("--input-usd-per-mtok",type=float)
            a.add_argument("--output-usd-per-mtok",type=float)
            a.add_argument("--cache-write-usd-per-mtok",type=float)
            a.add_argument("--cache-read-usd-per-mtok",type=float)
    for a in sub.choices.values():a.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();out=args.out.resolve()
    if args.command=="prepare":
        prepare(args.data,out,args.sample_sizes,args.model,args.allow_unpinned,args.max_input_tokens);return
    if args.command=="upgrade-output-budget":
        upgrade_output_budget(out);return
    if args.command=="replot":
        replot(out);return
    if args.command=="add-a3-96":
        add_a3_96(out);return
    cfg=config(out)
    if args.command=="list":
        for c in cfg["conditions"]:print(c["id"],"k="+str(c["k"]),"samples/file="+str(c["sample_size"]),
                                         "profile="+str(c["profile"]),";".join(c["workloads"]))
    elif args.command=="count-tokens":
        results=[count_tokens(out,cfg,c) for c in select_conditions(cfg,args.condition)]
        if not all(r["within_budget"] for r in results):raise SystemExit("Some prompts exceed budget; revise sample sizes in a fresh run.")
    elif args.command in ("generate","validate"):
        selected=select_conditions(cfg,args.condition)
        if len(selected)!=1 or selected[0]["id"]!=args.condition:parser.error("Provide one exact condition ID")
        if args.command=="generate":generate(out,cfg,selected[0],args.retry_failed)
        else:print(validate_saved(out,selected[0])["status"])
    elif args.command=="evaluate":
        evaluate(out,cfg,args.condition,args.data or Path(cfg["data_dir"]),args.heap)
    elif args.command=="measure-preparation":
        measure_preparation(out,cfg,args.data or Path(cfg["data_dir"]))
    elif args.command=="runtime":
        runtime(out,cfg,args.data or Path(cfg["data_dir"]),args.heap,args.forks,args.warmup,args.iterations,args.allow_partial)
    elif args.command=="report":
        rates=None
        if args.input_usd_per_mtok is not None or args.output_usd_per_mtok is not None:
            if args.input_usd_per_mtok is None or args.output_usd_per_mtok is None:
                parser.error("Provide both input/output rates")
            rates=[args.input_usd_per_mtok,args.output_usd_per_mtok,args.cache_write_usd_per_mtok,args.cache_read_usd_per_mtok]
            if any(x is not None and x<0 for x in rates):parser.error("Rates must be nonnegative")
        report(out,cfg,args.plots,rates)

if __name__=="__main__":main()
