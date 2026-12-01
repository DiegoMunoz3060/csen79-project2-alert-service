#!/usr/bin/env python3
"""Run the three-DDR whole-service matrix into a new, reproducible directory."""
import argparse, datetime, hashlib, json, os, pathlib, platform, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent

def run(cmd, **kwargs):
    print(' '.join(map(str, cmd)), flush=True)
    subprocess.run([str(x) for x in cmd], cwd=ROOT, check=True, **kwargs)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output', required=True)
    ap.add_argument('--build-dir', default='build')
    ap.add_argument('--runs', type=int, default=5)
    ap.add_argument('--scales', default='1k,10k,100k,1m')
    ap.add_argument('--workloads', default='W1,W2,W3')
    args=ap.parse_args()
    out=pathlib.Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out/'inputs').mkdir()
    build=(ROOT/args.build_dir).resolve()
    suffix='.exe' if os.name=='nt' else ''
    harness=build/('benchmark_harness'+suffix); generator=build/('benchmark_generator'+suffix)
    if not harness.exists() or not generator.exists(): raise RuntimeError('Build benchmark_harness and benchmark_generator first')
    cache=(build/'CMakeCache.txt').read_text(encoding='utf-8',errors='replace')
    if 'FAIR_PRICE_COUNTERS:BOOL=ON' not in cache or 'COUNTERS:BOOL=ON' not in cache:
        raise RuntimeError('Benchmark build must have FAIR_PRICE_COUNTERS=ON and COUNTERS=ON')
    allcsv=out/'results.csv'; input_hashes={}
    def remember(path):
        path=path.resolve()
        if str(path) not in input_hashes:
            input_hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        return path
    def bench(workload,impl,path,op,subs,events,detail=False):
        remember(path)
        cmd=[harness,'--input',path,'--csv',allcsv,'--workload',workload,'--impl',impl,
             '--op',op,'--runs',args.runs,'--seed','42','--subscriptions',subs,'--events',events,
             '--quiet','--counter-scope','topic']
        if not detail: cmd+=['--timing-only']
        run(cmd)
    def generate(name,subs,events):
        path=out/'inputs'/f'{name.lower()}.txt'
        run([generator,'--workload',name,'--subs',subs,'--events',events,'--seed',42,'--output',path])
        return path
    try:
        workloads=args.workloads.split(','); sizes={'1k':1000,'10k':10000,'100k':100000,'1m':1000000}
        # Most report-critical comparisons first; no prior results are overwritten.
        for workload in workloads:
            path=ROOT/'workloads'/f'm3_{workload.lower()}_100k.txt'
            for impl in ['main','stl_topic_avl','trie_unordered_child','trie_sorted','trie_stl_price']:
                bench(workload,impl,path,'replay',100000,10000,True)
        for name,impls in [('M4_TOPIC',['main','stl_topic_avl','trie_unordered_child']),
                           ('M4_PRICE',['main','trie_sorted','trie_stl_price'])]:
            path=generate(name,100000,10000)
            for impl in impls: bench(name,impl,path,'events',100000,10000,True)
        hash_path=out/'inputs'/'m4_hash.txt'
        run([sys.executable, ROOT/'benchmarks/gen_ddr_hash_workload.py', '--output', hash_path,
             '--subs', 100000, '--events', 10000])
        for impl in ['main','trie_unordered_child']:
            bench('M4_HASH',impl,hash_path,'events',100000,10000,True)
        if 'W3' in workloads:
            path=ROOT/'workloads'/'m3_w3_100k.txt'
            for impl in ['main','trie_sorted','trie_stl_price']:
                bench('W3_EVENTS',impl,path,'events',100000,10000)
        path=out/'inputs'/'m4_price_build.txt'
        run([generator,'--workload','M4_PRICE','--subs',100000,'--events',0,'--seed',42,'--output',path])
        for impl in ['main','trie_sorted','trie_stl_price']:
            bench('M4_PRICE_BUILD',impl,path,'replay',100000,0)
        for workload in workloads:
            for scale in args.scales.split(','):
                path=ROOT/'workloads'/f'm2_fixed_{workload.lower()}_{scale}.txt'
                bench(workload,'main',path,'events',sizes[scale],1000)
        status='complete'
    except Exception as e:
        status='failed: '+repr(e)
        raise
    finally:
        (out/'input-sha256.json').write_text(json.dumps(input_hashes,indent=2),encoding='utf-8')
        sources=['CMakeLists.txt','benchmarks/harness.cpp','benchmarks/generator.cpp','include/team/trie.cpp',
                 'include/team/trie.h','include/team/stl_topic_store.h','include/team/trie_topic_store.h',
                 'include/team/hashtable.cpp','include/team/unordered_segment_index.h','include/team/alert_service.h',
                 'include/team/price_threshold_avl.h','include/team/stl_price_threshold.h','include/team/sorted_threshold_array.h']
        hashes={s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in sources}
        (out/'manifest.json').write_text(json.dumps({'status':status,'created':datetime.datetime.now().astimezone().isoformat(),
          'platform':platform.platform(),'processor':platform.processor(),'runs':args.runs,'scales':args.scales,
          'workloads':args.workloads,'counter_scope':'topic + price_returned','source_sha256':hashes},indent=2),encoding='utf-8')
        shutil.copy2(ROOT/'benchmarks/DDR_PREDICTIONS_2026-11-30.md',out/'predictions.md')
        print('SUITE STATUS:',status,flush=True)
if __name__=='__main__': main()
