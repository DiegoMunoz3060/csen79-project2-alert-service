#!/usr/bin/env python3
"""Draw standalone SVG summaries from run_ddr_suite.py outputs without dependencies."""
import argparse,csv,html,math
from pathlib import Path

def read(p):
    if not p.exists(): return []
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def esc(s):return html.escape(str(s))
def svg(path,title,body,w=1000,h=620):
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="100%" height="100%" fill="white"/><text x="{w/2}" y="32" text-anchor="middle" font-family="sans-serif" font-size="21">{esc(title)}</text>'+''.join(body)+'</svg>',encoding='utf-8')
def bars(path,title,groups,labels,ylabel="milliseconds per workload; independent axes"):
    # Faceted vertical bars use per-workload scales and label all values.
    w=1100; h=600; body=[]; width=960/max(1,len(groups)); colors=['#2468a2','#d87326','#379862','#a64d79','#6655aa']
    for gi,(group,items) in enumerate(groups):
        x0=100+gi*width; maximum=max([v for _,v in items] or [1])*1.16
        body.append(f'<text x="{x0+width/2}" y="65" text-anchor="middle" font-family="sans-serif" font-size="15">{esc(group)}</text>')
        for tick in range(5):
            y=480-tick*90; val=maximum*tick/4
            body.append(f'<line x1="{x0}" x2="{x0+width-20}" y1="{y}" y2="{y}" stroke="#ddd"/><text x="{x0-4}" y="{y+4}" text-anchor="end" font-size="10" font-family="sans-serif">{val:.2f}</text>')
        n=max(1,len(items)); bw=(width-30)/n
        for j,(name,v) in enumerate(items):
            xx=x0+j*bw+5; bh=360*v/maximum; yy=480-bh
            body.append(f'<rect x="{xx}" y="{yy}" width="{bw*0.7}" height="{bh}" fill="{colors[j%len(colors)]}"/><text x="{xx+bw*.35}" y="{yy-5}" text-anchor="middle" font-family="sans-serif" font-size="10">{v:.2f}</text><text transform="translate({xx+bw*.35},493) rotate(45)" font-family="sans-serif" font-size="10">{esc(labels.get(name,name))}</text>')
    body.append(f'<text x="20" y="275" transform="rotate(-90 20 275)" font-family="sans-serif" font-size="12">{esc(ylabel)}</text>')
    svg(path,title,body,w,h)
def scaling(path,rows,metric):
    body=[]; colors={'W1':'#2468a2','W2':'#d87326','W3':'#379862'}; xs=[1000,10000,100000,1000000]
    vals=[]
    for r in rows:
        try:
            if metric.startswith('extra.'):
                ex=dict(x.split('=',1) for x in r['extra'].split(';') if '=' in x)
                val=float(ex.get(metric[6:],0))
            else:
                val=float(r[metric])
            n=float(r['n']); subs=int(r['subscriptions'])
            if r['impl']=='main' and r['operation']=='events' and subs in xs and r['workload'] in colors and n and val>0: vals.append((r['workload'],subs,val/n if metric!='ns_per_op' else val))
        except (ValueError,KeyError):pass
    if not vals:return
    low=math.floor(math.log10(min(v for _,_,v in vals))); high=math.ceil(math.log10(max(v for _,_,v in vals))); high=max(high,low+1)
    def X(n):return 140+(math.log10(n)-3)*240
    def Y(v):return 500-(math.log10(v)-low)/(high-low)*400
    for n in xs: body.append(f'<line x1="{X(n)}" x2="{X(n)}" y1="100" y2="500" stroke="#eee"/><text x="{X(n)}" y="520" text-anchor="middle" font-family="sans-serif">{n:,}</text>')
    for k in range(low,high+1):
        y=Y(10**k);body.append(f'<line x1="140" x2="860" y1="{y}" y2="{y}" stroke="#ddd"/><text x="130" y="{y+4}" text-anchor="end" font-family="sans-serif">10^{k}</text>')
    for name,color in colors.items():
        pts=sorted([(n,v) for w,n,v in vals if w==name]); points=' '.join(f'{X(n)},{Y(v)}' for n,v in pts)
        if not pts:continue
        body.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{points}"/>')
        for n,v in pts:body.append(f'<circle cx="{X(n)}" cy="{Y(v)}" r="4" fill="{color}"/>')
        body.append(f'<text x="{875}" y="{120+list(colors).index(name)*25}" fill="{color}" font-family="sans-serif">{name}</text>')
    body.append('<text x="500" y="570" text-anchor="middle" font-family="sans-serif">subscriptions (log scale), setup excluded</text>')
    svg(path,'M2 scaling: '+metric+' per event (log scales)',body)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('directory');a=ap.parse_args();p=Path(a.directory); rows=read(p/'results.csv'); out=p/'plots';out.mkdir(exist_ok=True)
    labels={'main':'custom','stl_topic_avl':'STL topic','trie_unordered_child':'STL child','trie_sorted':'array','trie_stl_price':'STL map'}
    for name,impls in [('topic',['main','stl_topic_avl']),('hash',['main','trie_unordered_child']),('price',['main','trie_sorted','trie_stl_price'])]:
        groups=[]
        for w in ('W1','W2','W3'):
            v={r['impl']:float(r['median_ns'])/1e6 for r in rows if r['workload']==w and r['operation']=='replay' and r['impl'] in impls}
            if v:groups.append((w,[(i,v[i]) for i in impls if i in v]))
        if groups:bars(out/f'm3_{name}.svg','M3 '+name+': replay time (ms)',groups,labels)
    groups=[]
    for w,impls in [('M4_TOPIC',['main','stl_topic_avl','trie_unordered_child']),('M4_PRICE',['main','trie_sorted','trie_stl_price']),('M4_PRICE_BUILD',['main','trie_sorted','trie_stl_price']),('M4_HASH',['main','trie_unordered_child'])]:
        v={r['impl']:float(r['median_ns'])/1e6 for r in rows if r['workload']==w and r['impl'] in impls}
        if v:groups.append((w,[(i,v[i]) for i in impls if i in v]))
    if groups:bars(out/'m4_worst.svg','M4: topic and price workloads (ms)',groups,labels)
    for metric in ['ns_per_op','visits','comparisons','moves','allocations','extra.candidates','extra.segment_lookups','extra.price_returned']:
        scaling(out/('m2_'+metric.replace('.','_')+'.svg'),rows,metric)
    data=read(p/'m1_operations.csv'); groups=[]
    for work,cmd in [('W1','PUB'),('W2','PUB'),('M4_TOPIC','UNSUB')]:
        found={r['impl']:float(r['visits_avg']) for r in data if r.get('workload')==work and r.get('command')==cmd and r.get('impl') in ('main','stl_topic_avl')}
        if found: groups.append((work+' '+cmd,[(k,found[k]) for k in ('main','stl_topic_avl') if k in found]))
    if groups: bars(out/'m1_topic_visits.svg','M1 topic visits per command (mean)',groups,labels,'topic visits per command; independent axes')
    for fname,field,target in [('m5_memory.csv','topic_bytes_per_element','m5_topic'),('m5_memory.csv','price_bytes_per_element','m5_price'),('m5_child_index.csv','bytes_per_entry','m5_child_structural')]:
        data=read(p/fname); groups=[]
        impls=['main','stl_topic_avl','trie_unordered_child'] if target!='m5_price' else ['main','trie_sorted','trie_stl_price']
        for work in ['W1','W2','W3']:
            found={r['impl']:float(r[field]) for r in data if r.get('workload')==work and r.get('impl') in impls and r.get(field)}
            if found: groups.append((work,[(i,found[i]) for i in impls if i in found]))
        if groups: bars(out/(target+'.svg'),target+': estimated bytes per element',groups,labels,'estimated bytes per element; independent axes')

    print('Plots saved to',out)
if __name__=='__main__':main()
