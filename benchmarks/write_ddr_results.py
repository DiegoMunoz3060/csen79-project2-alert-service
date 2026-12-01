#!/usr/bin/env python3
"""Update the three existing short DDRs from a completed unified-counter run."""
import argparse,csv,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args();D=Path(a.directory).resolve()
manifest=json.loads((D/'manifest.json').read_text(encoding='utf-8'))
if manifest['status']!='complete':raise SystemExit('Refusing to write DDRs from incomplete run')
def read(name):
 with (D/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
r=read('results.csv');m=read('m5_memory.csv');h=read('m5_child_index.csv');q=read('m1_operations.csv')
def one(rows,**criteria):
 found=[x for x in rows if all(x.get(k)==str(v) for k,v in criteria.items())]
 if len(found)!=1:raise ValueError(f'Expected one row for {criteria}, found {len(found)}')
 return found[0]
def time(w,i,op='replay',subs=100000):return float(one(r,workload=w,impl=i,operation=op,subscriptions=subs)['median_ns'])/1e6
def m5(w,i,field):return float(one(m,workload=w,impl=i)[field])
def child(w,i):return float(one(h,workload=w,impl=i)['bytes_per_entry'])
def command(w,i,c):return one(q,workload=w,impl=i,command=c)
def extra(row,name,which='extra_avg'):
 parts=dict(x.split('=',1) for x in row[which].split(';') if '=' in x)
 return float(parts.get(name,0))
def factor(a,b):return a/b if b else float('nan')
def assessment(v,lo,hi): return "within" if lo <= v <= hi else "outside"
def table_rows(impls,measure):
 return ''.join(' & '.join([name]+[f'{measure(w,i):.3f}' for w in ('W1','W2','W3')])+r' \\'+'\n' for name,i in impls)
def m2_rows():
 out=[]
 for w in ('W1','W2','W3'):
  vals=[]
  for n in (1000,10000,100000,1000000):
   row=one(r,workload=w,impl='main',operation='events',subscriptions=n)
   vals.append(float(row['ns_per_op'])/1000)
  out.append(w+' & '+' & '.join(f'{x:.3f}' for x in vals)+r' \\')
 return '\n'.join(out)
def update(filename,body):
 path=ROOT/'docs'/filename;s=path.read_text(encoding='utf-8-sig')
 s=re.sub(r'\\href\{\.\./benchmarks/results/[^}]+/#1\}',r'\\href{../benchmarks/results/'+D.name+r'/#1}',s)
 i=s.index(r'\textbf{5. Measurements.}');j=s.index(r'\end{document}',i)
 path.write_text(s[:i]+body+'\n'+s[j:],encoding='utf-8')
setup=r'''Windows x86-64, Intel Core Ultra 9 185H, GCC 15.2.0, C++17 Release \texttt{-O2}, counters enabled in fair-price mode, seed 42, quiet mode, parsing excluded. Median of five runs after one warm-up. M3 replays 100,000 subscriptions and 10,000 events; times include all service work. The two M4 event phases exclude setup. Counters describe topic operations and price subscribers returned; incomparable hash probes and price-index internal operations are not collected. One set of sequential medians does not establish small timing differences.'''
m2=r'''\begin{center}\small
\begin{tabular}{@{}lrrrr@{}}\toprule
M2 $\mu$s/event & 1k & 10k & 100k & 1m \\\midrule
'''+m2_rows()+r'''
\bottomrule\end{tabular}\end{center}
M2 has 1,000 timed events per scale after untimed setup. \src{plots/m2_extra_candidates.svg}{Candidate counts}; \src{plots/m2_extra_segment_lookups.svg}{segment lookups}; \src{plots/m2_extra_price_returned.svg}{price returns}; \src{plots/m2_ns_per_op.svg}{Time scaling}; \src{plots/m2_visits.svg}{visits}; \src{plots/m2_comparisons.svg}{comparisons}; \src{plots/m2_moves.svg}{moves}; \src{plots/m2_allocations.svg}{allocations}. Zeros on logarithmic plots are omitted. Internal price-index counters are unavailable under the common scope.
'''
w1main=command('W1','main','PUB');w1stl=command('W1','stl_topic_avl','PUB');unsub=command('M4_TOPIC','main','UNSUB')
rows=table_rows([('Custom trie','main'),('STL trie','stl_topic_avl')],lambda w,i:time(w,i))
mem=table_rows([('Custom bytes/sub','main'),('STL bytes/sub','stl_topic_avl')],lambda w,i:m5(w,i,'topic_bytes_per_element'))
ratios=[factor(time(w,'main'),time(w,'stl_topic_avl')) for w in ('W1','W2','W3')]
m4a=time('M4_TOPIC','main','events');m4b=time('M4_TOPIC','stl_topic_avl','events')
body1=r'\textbf{5. Measurements.} '+setup+'\n'+r'''\begin{center}\small\begin{tabular}{@{}lrrr@{}}\toprule
& W1 & W2 & W3 \\\midrule
'''+rows+mem+r'''\bottomrule\end{tabular}\end{center}
M3 rows are ms/replay; M5 rows estimate topic-store bytes per reported topic subscription, excluding allocator metadata. \src{plots/m3_topic.svg}{M3 plot}; \src{plots/m5_topic.svg}{M5 plot}.
'''+m2+f'''M1 W1 PUB topic visits avg/max: custom {float(w1main['visits_avg']):.2f}/{w1main['visits_max']}, STL {float(w1stl['visits_avg']):.2f}/{w1stl['visits_max']}; candidates avg/max {extra(w1main,'candidates'):.2f}/{extra(w1main,'candidates','extra_max'):.0f}. M4\\_TOPIC: custom {m4a:.3f} ms, STL {m4b:.3f} ms; custom UNSUB subscriber slots avg/max {extra(unsub,'subscriber_slots'):.1f}/{extra(unsub,'subscriber_slots','extra_max'):.0f}. \\src{{m1_operations.csv}}{{M1}}; \\src{{plots/m4_worst.svg}}{{M4}}; \\src{{m5_memory.csv}}{{M5}}.\n\n'''+f'''\\textbf{{6. Verdict and limitations.}} Custom/STL M3 ratios W1/W2/W3 were {ratios[0]:.3f}/{ratios[1]:.3f}/{ratios[2]:.3f}; M4 was {factor(m4a,m4b):.3f}. The W1/W2/W3 ratios were {assessment(ratios[0],0.8,1.2)}/{assessment(ratios[1],0.8,1.2)}/{assessment(ratios[2],0.8,1.2)} the post-informed 0.8--1.2 range. W2 candidate counts rise with subscription scale while path lookups remain about the same in this input, consistent with fan-out contributing to scaling; this does not isolate its time. Position-indexed removal examines one subscriber slot per successful M4 removal. These are whole-service timings with non-paired runs; allocator metadata and hash internals remain unmeasured.\n'''
update('ddr_structure_1_short.tex',body1)
rows=table_rows([('AVL','main'),('Sorted array','trie_sorted'),('STL map','trie_stl_price')],lambda w,i:time(w,i))
mem=table_rows([('AVL bytes/sub','main'),('Array bytes/sub','trie_sorted'),('STL bytes/sub','trie_stl_price')],lambda w,i:m5(w,i,'price_bytes_per_element'))
ra=factor(time('W3','trie_sorted'),time('W3','main'));rs=factor(time('W3','trie_stl_price'),time('W3','main'))
price=command('W3','main','PRICE');ev=factor(time('W3_EVENTS','trie_sorted','events'),time('W3_EVENTS','main','events'));build=factor(time('M4_PRICE_BUILD','trie_sorted'),time('M4_PRICE_BUILD','main'))
body2=r'\textbf{5. Measurements.} '+setup+' The topic trie is fixed across price configurations.\n'+r'''\begin{center}\small\begin{tabular}{@{}lrrr@{}}\toprule
& W1 & W2 & W3 \\\midrule
'''+rows+mem+r'''\bottomrule\end{tabular}\end{center}
M3 rows are ms/replay; M5 rows estimate price-index bytes per reported price subscription, excluding allocator metadata. \src{plots/m3_price.svg}{M3 plot}; \src{plots/m5_price.svg}{M5 plot}.
'''+m2+f'''M1 W3 PRICE returned subscriptions avg/max {extra(price,'price_returned'):.2f}/{extra(price,'price_returned','extra_max'):.0f}. Price-index internal comparisons, visits, shifts and rotations are deliberately unavailable across alternatives under the common scope. M4\\_PRICE event medians: AVL {time('M4_PRICE','main','events'):.3f} ms, array {time('M4_PRICE','trie_sorted','events'):.3f} ms, STL {time('M4_PRICE','trie_stl_price','events'):.3f} ms. The subscription-only M4\\_PRICE\\_BUILD replay gives array/AVL {build:.3f}; it includes service setup work. W3 event-only array/AVL is {ev:.3f}. \\src{{m1_operations.csv}}{{M1}}; \\src{{plots/m4_worst.svg}}{{M4}}.\n\n'''+f'''\\textbf{{6. Verdict and limitations.}} W3 replay array/AVL was {ra:.3f} and STL/AVL {rs:.3f}; the array result is {assessment(ra,15,50)} the original 15--50 prediction and {assessment(ra,5,15)} the post-informed 5--15 range; STL/AVL is {assessment(rs,0.8,1.3)} its original 0.8--1.3 range. Event-only and descending-build ratios are {ev:.3f} and {build:.3f}, both below the original 2--10 and $>100$ predictions respectively. The larger array penalty in full replay than in events alone is consistent with costly setup, but whole-service measurements do not prove the cause. The sorted array uses less estimated price-index memory on W3. Build replay is not an isolated index timer. No claim is made about unavailable internal work.\n'''
update('ddr_structure_2_short.tex',body2)
rows=table_rows([('Custom child hash','main'),('STL child hash','trie_unordered_child')],lambda w,i:time(w,i))
mem=table_rows([('Custom structural bytes/edge','main'),('STL structural bytes/edge','trie_unordered_child')],child)
ratios=[factor(time(w,'main'),time(w,'trie_unordered_child')) for w in ('W1','W2','W3')]
hashmain=time('M4_HASH','main','events');hashstl=time('M4_HASH','trie_unordered_child','events')
hash_pub=command('W1','main','PUB'); hash_stl_pub=command('W1','trie_unordered_child','PUB')
body3=r'\textbf{5. Measurements.} '+setup+' Only the trie child index changes between M3 configurations.\n'+r'''\begin{center}\small\begin{tabular}{@{}lrrr@{}}\toprule
& W1 & W2 & W3 \\\midrule
'''+rows+mem+r'''\bottomrule\end{tabular}\end{center}
M3 rows are ms/replay. M5 estimates child-index object, bucket and modeled entry bytes per stored edge across all trie nodes; dynamically allocated key bytes and allocator metadata are excluded in both, and STL node overhead is approximate. STL inline string storage is part of its entry object. \src{plots/m3_hash.svg}{M3}; \src{plots/m5_child_structural.svg}{M5}.
'''+m2+f'''M1 W1 PUB topic visits avg/max: custom {float(hash_pub['visits_avg']):.2f}/{hash_pub['visits_max']}; STL child {float(hash_stl_pub['visits_avg']):.2f}/{hash_stl_pub['visits_max']}. These are topic-level visits, not isolated hash probes. M2 above uses only the custom child index; STL-child scaling was not measured. Internal hash probes, key comparisons, resizes and their allocations are unavailable under the common scope. M4\\_HASH registers 100,000 sibling segments and times 10,000 publications: custom {hashmain:.3f} ms; STL child index {hashstl:.3f} ms. This is wide-fanout stress, not a verified collision worst case. \\src{{m1_operations.csv}}{{M1}}; \\src{{plots/m4_worst.svg}}{{M4}}; \\src{{m5_child_index.csv}}{{M5}}.\n\n'''+f'''\\textbf{{6. Verdict and limitations.}} Custom/STL replay ratios W1/W2/W3 were {ratios[0]:.3f}/{ratios[1]:.3f}/{ratios[2]:.3f}; wide-fanout M4 was {factor(hashmain,hashstl):.3f}. The replay ratios are {assessment(ratios[0],0.8,1.2)}/{assessment(ratios[1],0.8,1.2)}/{assessment(ratios[2],0.8,1.2)} the post-informed 0.8--1.2 range. The wide-fanout workload returns one candidate per publication and is less dominated by fan-out than W2, but does not guarantee collisions. Whole-service work can mask index differences; internal collision costs and complete allocator memory were not measured.\n'''
update('ddr_structure_3_short.tex',body3)
print('Updated DDR short documents from',D)
