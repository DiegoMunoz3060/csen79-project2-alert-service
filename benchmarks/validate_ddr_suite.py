#!/usr/bin/env python3
"""Check matrix completeness and comparable semantic counters."""
import argparse,csv,json,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args();d=Path(a.directory)
def rows(name):
 with (d/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def one(data,**kw):
 x=[r for r in data if all(r.get(k)==str(v) for k,v in kw.items())]
 if len(x)!=1:raise ValueError(f'{kw}: found {len(x)} rows')
 return x[0]
def extras(r):return dict(x.split('=',1) for x in r['extra'].split(';') if '=' in x)
r=rows('results.csv');m=rows('m1_operations.csv');h=rows('m5_child_index.csv')
for w in ('W1','W2','W3'):
 impls=['main','stl_topic_avl','trie_unordered_child','trie_sorted','trie_stl_price']
 rr=[one(r,workload=w,impl=i,operation='replay',subscriptions=100000) for i in impls]
 for key in ('candidates','price_returned','segment_lookups','subscriber_slots'):
  vals=[extras(x).get(key,'0') for x in rr]
  if len(set(vals))!=1:raise ValueError(f'{w} {key} inconsistent: {vals}')
 for i in impls:
  one(h,workload=w,impl=i);one(m,workload=w,impl=i,command='SUB')
 for n in (1000,10000,100000,1000000):
  one(r,workload=w,impl='main',operation='events',subscriptions=n)
for w,impls in [('M4_TOPIC',['main','stl_topic_avl','trie_unordered_child']),('M4_PRICE',['main','trie_sorted','trie_stl_price']),('M4_PRICE_BUILD',['main','trie_sorted','trie_stl_price']),('M4_HASH',['main','trie_unordered_child']),('W3_EVENTS',['main','trie_sorted','trie_stl_price'])]:
 for i in impls:one(r,workload=w,impl=i)
for i in ('main','stl_topic_avl','trie_unordered_child'):
 row=one(m,workload='M4_TOPIC',impl=i,command='UNSUB')
 vals=dict(x.split('=',1) for x in row['extra_avg'].split(';') if '=' in x)
 if float(vals['subscriber_slots'])!=1:raise ValueError(f'M4 slot count unexpected for {i}')
for name in ('m1_operations.csv','m5_memory.csv','m5_child_index.csv'):
 lines=(d/name).read_text(encoding='utf-8-sig').splitlines()
 if sum(x==lines[0] for x in lines)!=1:raise ValueError(f'duplicate header: {name}')
manifest=json.loads((d/'manifest.json').read_text(encoding='utf-8'))
if manifest['status']!='complete':raise ValueError('incomplete run')
print('Matrix complete; comparable W1/W2/W3 outputs and M4 deletion counts agree; CSV headers valid.')
