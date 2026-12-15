"""Offline regression tests for extension, provenance, reuse and CSV-only plotting."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from abc_design import (prepare, config, add_a3_96, select_conditions, save, load,
                        digest, aliases, WORKLOADS, design_id)
from abc_evaluation import evaluate, fingerprint, cache_path, cache_key, read_candidates
from abc_reporting import report, replot
from abc_overheads import measure_preparation, preparation_measurements


class A396Test(unittest.TestCase):
    def fixture(self,root):
        data=root/'data';data.mkdir();out=root/'run'
        for name in ('dataset.txt','queries_uniform.txt','queries_zipf.txt'):
            (data/name).write_text('aa.com\nbb.org\ncc.net\ndd.eu\n')
        prepare(data,out,[1,2,3,4],'fixture',True,800000)
        return data,out

    def response(self,out,c,duplicate=False):
        folder=out/'conditions'/c['id']/'generation';folder.mkdir()
        rows=[{'positions':[i], 'reason':'fixture'} for i in range(12)]
        if duplicate:rows[1]=rows[0]
        save(folder/'response.txt',{'candidates':rows})
        save(folder/'generation.json',{'stop_reason':'end_turn','status':'received'})

    def test_migration_provenance_and_selection(self):
        with tempfile.TemporaryDirectory() as tmp, patch('abc_api.urlopen',side_effect=AssertionError('offline')):
            data,out=self.fixture(Path(tmp));old=config(out)
            self.response(out,next(c for c in old['conditions'] if c['id']=='A3'))
            measure_preparation(out,old,data)
            files={p.relative_to(out):p.read_bytes() for p in out.rglob('*') if p.is_file()}
            old_fp=fingerprint(old)
            add_a3_96(out);cfg=config(out)
            self.assertEqual(len(cfg['conditions']),29)
            self.assertEqual(fingerprint(cfg),old_fp)
            self.assertEqual(cfg['conditions'][:21],old['conditions'])
            self.assertEqual(load(out/'config.before_a3_96.json'),old)
            for path,content in files.items():
                if path!=Path('config.json'):self.assertEqual((out/path).read_bytes(),content)
            self.assertIsNotNone(preparation_measurements(out,cfg))
            extra=select_conditions(cfg,'A3-96')
            self.assertEqual(len(extra),8)
            for c in extra:
                self.assertEqual((out/'conditions'/c['id']/'prompt.txt').read_bytes(),files[Path('conditions/A3/prompt.txt')])
                self.assertEqual(aliases(c['group']),('A3-96',))
                self.assertNotIn(c,select_conditions(cfg,'B'))
                self.assertNotIn(c,select_conditions(cfg,'C'))
                self.assertIn(c,select_conditions(cfg,'A'))
            before=digest(out/'config.json');add_a3_96(out)
            self.assertEqual(digest(out/'config.json'),before)
            # Migration must not permit regenerated completed A3.
            from abc_api import generate
            with self.assertRaises(ValueError):generate(out,cfg,cfg['conditions'][8])

    def test_pooled_slots_duplicates_partial_and_cached_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp, patch('abc_api.urlopen',side_effect=AssertionError('offline')):
            data,out=self.fixture(Path(tmp));add_a3_96(out);cfg=config(out)
            plan=select_conditions(cfg,'A3-96')
            for c in plan:self.response(out,c)
            rows,_=read_candidates(out,cfg,'A3-96',True)
            self.assertEqual(len(rows),96)
            cache={}
            for r in rows:
                for w in WORKLOADS:
                    id=design_id(r['positions'])
                    cache[cache_key(id,w)]={'algorithm':id,'workload':w,'character_count':'1',
                        'pruning_pct':'10','retained':'9','hashing_loss_pp':'5','projection_loss_pp':'85','metadata_total_bytes':'100'}
            for w in WORKLOADS:cache[cache_key('OptimizedBloom',w)]={'algorithm':'OptimizedBloom','workload':w,'pruning_pct':'8'}
            save(cache_path(out,cfg),cache)
            with patch('abc_evaluation.subprocess.run',side_effect=AssertionError('must reuse cached designs')):
                evaluate(out,cfg,'A3-96',data,'1g')
            report(out,cfg)
            def summary():
                with (out/'report/condition_summary.csv').open() as f:
                    return [r for r in csv.DictReader(f) if r['group']=='A3-96']
            for r in summary():
                self.assertEqual(r['requested'],'96');self.assertEqual(r['evaluated'],'96')
                self.assertEqual(r['unique_valid_designs'],'12')
                self.assertEqual(r['cross_call_duplicate_proposals'],'84')
                self.assertEqual(r['best_of_96_pruning_pct'],'10.0')
                self.assertEqual(r['best_of_12_pruning_pct'],'')
            with (out/'report/candidate_results.csv').open() as f:
                self.assertFalse(any(r['group'] in ('B0','C0') for r in csv.DictReader(f)))
            # A within-call duplicate is invalid; cross-call repeats are valid proposal slots.
            response=out/'conditions'/plan[0]['id']/'generation/response.txt'
            doc=load(response);doc['candidates'][1]=doc['candidates'][0];save(response,doc)
            report(out,cfg)
            for r in summary():
                self.assertEqual(r['valid'],'95');self.assertEqual(r['best_of_96_pruning_pct'],'')
            # One entirely failed call produces gaps, never best-of-96.
            response.unlink();save(response.parent/'generation.json',{'status':'failed'})
            report(out,cfg)
            for r in summary():
                self.assertEqual(r['valid'],'84');self.assertEqual(r['completed_calls'],'7')
                self.assertEqual(r['best_of_96_pruning_pct'],'')

    def test_evaluate_only_missing_extension_designs(self):
        with tempfile.TemporaryDirectory() as tmp:
            data,out=self.fixture(Path(tmp));add_a3_96(out);cfg=config(out)
            for c in select_conditions(cfg,'A3-96'):self.response(out,c)
            # One design/workload already evaluated by any prior arm must be reused.
            existing=design_id([0]);cache={}
            for w in WORKLOADS:
                cache[cache_key(existing,w)]={'retained':'9'}
                cache[cache_key('OptimizedBloom',w)]={'retained':'9'}
            save(cache_path(out,cfg),cache)
            def fake_evaluator(cmd,**kwargs):
                tsv=Path(next(x.split('=',1)[1] for x in cmd if x.startswith('-Pcandidates=')))
                designs=[line.split('\t') for line in tsv.read_text().splitlines()]
                self.assertEqual(len(designs),11)
                self.assertNotIn(existing,{r[0] for r in designs})
                folder=tsv.parent/'benchmark';folder.mkdir()
                with (folder/'results.csv').open('w',newline='') as f:
                    writer=csv.DictWriter(f,fieldnames=['algorithm','workload','retained','false_negatives','partition_size','budget_bytes'])
                    writer.writeheader()
                    for id in ['Oracle']+[r[0] for r in designs]:
                        for w in WORKLOADS:writer.writerow(dict(algorithm=id,workload=w,retained='9',false_negatives=0,partition_size=8000,budget_bytes=512))
            with patch('abc_evaluation.subprocess.run',side_effect=fake_evaluator) as run:
                evaluate(out,cfg,'A3-96',data,'1g');self.assertEqual(run.call_count,1)
            updated=load(cache_path(out,cfg))
            self.assertEqual(updated[cache_key(existing,'uniform')],cache[cache_key(existing,'uniform')])
            self.assertEqual(len(updated),28)

    def test_csv_only_replot_preserves_archived_data(self):
        root=Path(__file__).resolve().parents[1]/'runs/experiment_abc'
        if not (root/'report/candidate_results.csv').exists():self.skipTest('archived report unavailable')
        import shutil
        with tempfile.TemporaryDirectory() as tmp, patch('abc_api.urlopen',side_effect=AssertionError('offline')):
            out=Path(tmp)
            expected={p.name for p in (root/'report').glob('*.png')}
            extension={f'A3_96_{metric}_{w}.png' for w in WORKLOADS for metric in ('free_k','performance')}
            self.assertTrue(extension <= expected)
            self.assertEqual(len(expected - extension),18)
            shutil.copytree(root/'report',out/'report',ignore=shutil.ignore_patterns('*.png'))
            before={p.name:p.read_bytes() for p in (out/'report').glob('*.csv')}
            with patch('abc_reporting.read_cache',side_effect=AssertionError('CSV only')):
                replot(out)
            self.assertEqual(before,{p.name:p.read_bytes() for p in (out/'report').glob('*.csv')})
            self.assertEqual({p.name for p in (out/'report').glob('*.png')},expected)


if __name__=='__main__':unittest.main()
