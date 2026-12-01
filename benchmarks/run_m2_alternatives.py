#!/usr/bin/env python3
"""Rerun whole-service M2 for every DDR alternative using identical inputs."""
import argparse, csv, datetime, hashlib, json, os, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMPLEMENTATIONS = ('main', 'stl_topic_avl', 'trie_unordered_child', 'trie_sorted', 'trie_stl_price')
SCALES = (('1k', 1000), ('10k', 10000), ('100k', 100000), ('1m', 1000000))

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True)
    p.add_argument('--build-dir', required=True)
    p.add_argument('--runs', type=int, default=5)
    a = p.parse_args()
    out = pathlib.Path(a.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    build = pathlib.Path(a.build_dir).resolve()
    exe = build / ('benchmark_harness.exe' if os.name == 'nt' else 'benchmark_harness')
    cache = (build / 'CMakeCache.txt').read_text(encoding='utf-8', errors='replace')
    if 'FAIR_PRICE_COUNTERS:BOOL=ON' not in cache or 'COUNTERS:BOOL=ON' not in cache:
        raise RuntimeError('requires FAIR_PRICE_COUNTERS=ON and COUNTERS=ON')
    original = ROOT / 'benchmarks/results/2026-11-30_quiet-inbox'
    expected = json.loads((original / 'input-sha256.json').read_text())
    original_manifest = json.loads((original / 'manifest.json').read_text())
    if sha(exe) != original_manifest['benchmark_harness_sha256']:
        raise RuntimeError('harness binary differs from prior M3 run')
    expected_by_name = {path.replace('\\', '/').split('/')[-1]: digest for path, digest in expected.items()}
    hashes = {}
    for w in ('W1', 'W2', 'W3'):
        for suffix, _ in SCALES:
            path = ROOT / 'workloads' / f'm2_fixed_{w.lower()}_{suffix}.txt'
            hashes[path.name] = sha(path)
            if hashes[path.name] != expected_by_name[path.name]:
                raise RuntimeError(f'input hash mismatch: {path.name}')
    manifest = {'status': 'running', 'created': datetime.datetime.now().astimezone().isoformat(),
                'harness_sha256': sha(exe), 'input_sha256': hashes, 'runs': a.runs,
                'implementations': IMPLEMENTATIONS, 'protocol': 'one warmup, median of five, quiet, parsed outside timing; event-only after untimed setup; fair topic + price_returned counters',
                'baseline_m3': '2026-11-30_quiet-inbox; separate prior sequential run'}
    def save(): (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    save()
    try:
        for w in ('W1', 'W2', 'W3'):
            for suffix, n in SCALES:
                path = ROOT / 'workloads' / f'm2_fixed_{w.lower()}_{suffix}.txt'
                for impl in IMPLEMENTATIONS:
                    cmd = [str(exe), '--input', str(path), '--csv', str(out / 'm2_raw.csv'),
                           '--workload', w, '--impl', impl, '--op', 'events', '--runs', str(a.runs),
                           '--seed', '42', '--subscriptions', str(n), '--events', '1000',
                           '--quiet', '--counter-scope', 'topic', '--timing-only']
                    print(f'START {w} {n} {impl}', flush=True)
                    subprocess.run(cmd, cwd=ROOT, check=True)
        with (out / 'm2_raw.csv').open(newline='', encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))
        if len(rows) != 60:
            raise RuntimeError(f'expected 60 M2 rows, got {len(rows)}')
        manifest['status'] = 'complete'
    except BaseException as exc:
        manifest['status'] = 'failed: ' + repr(exc)
        raise
    finally:
        manifest['finished'] = datetime.datetime.now().astimezone().isoformat()
        save()

if __name__ == '__main__':
    main()
