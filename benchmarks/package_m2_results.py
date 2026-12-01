#!/usr/bin/env python3
"""Package complete M1-M5 records into one CSV and produce M2/M3 PDF charts."""
import argparse, csv, json, math
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.utils import simpleSplit

ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / 'benchmarks/results/2026-11-30_quiet-inbox'
W = ('W1', 'W2', 'W3')
NS = (1000, 10000, 100000, 1000000)
IMPL = ('main', 'stl_topic_avl', 'trie_unordered_child', 'trie_sorted', 'trie_stl_price')
COLORS = {'main': '#2263A8', 'stl_topic_avl': '#DB781E', 'trie_unordered_child': '#DB781E',
          'trie_sorted': '#1A9568', 'trie_stl_price': '#DB781E'}
SECTIONS = [('DDR1: Topic trie', [('main', 'Custom trie'), ('stl_topic_avl', 'STL trie')]),
            ('DDR2: Price index', [('main', 'Custom AVL'), ('trie_stl_price', 'STL map'), ('trie_sorted', 'Sorted array')]),
            ('DDR3: Trie child index', [('main', 'Custom child hash'), ('trie_unordered_child', 'STL child hash')])]

def read(p):
    with p.open(newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)

def get(rows, **kw):
    found = [r for r in rows if all(r.get(k) == str(v) for k, v in kw.items())]
    if len(found) != 1: raise ValueError(f'expected one row for {kw}, found {len(found)}')
    return found[0]

def extra(row):
    return dict(x.split('=', 1) for x in row['extra'].split(';') if '=' in x)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('directory'); a = ap.parse_args()
    out = Path(a.directory).resolve()
    if json.loads((out/'manifest.json').read_text())['status'] != 'complete':
        raise SystemExit('refusing to package incomplete M2 run')
    _, new = read(out/'m2_raw.csv')
    _, previous = read(OLD/'results.csv')
    if len(new) != 60: raise ValueError('expected 60 M2 rows')
    for w in W:
        for n in NS:
            group = [get(new, workload=w, impl=i, subscriptions=n, operation='events') for i in IMPL]
            for key in ('candidates', 'price_returned', 'segment_lookups', 'subscriber_slots'):
                vals = [extra(row).get(key, '0') for row in group]
                if len(set(vals)) != 1: raise ValueError(f'{w} {n} {key}: {vals}')
    # Union of the distinct raw harness schemas. The record_kind column identifies
    # the meaning of each row; absent fields are blank, not measured zeros.
    sources = [('M2', 'new_m2', new),
               ('TIMING', 'prior_m3_m4', [r for r in previous if not (r['workload'] in W and r['operation'] == 'events')])]
    for name, kind in [('m1_operations.csv', 'M1'), ('m5_memory.csv', 'M5_STORE'), ('m5_child_index.csv', 'M5_CHILD')]:
        sources.append((kind, 'prior_m3_m4', read(OLD/name)[1]))
    fields = ['record_kind', 'source_run']
    for _, _, rows in sources:
        for row in rows:
            for k in row:
                if k not in fields: fields.append(k)
    with (out/'all_results.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for kind, run, rows in sources:
            for row in rows: writer.writerow(dict(record_kind=kind, source_run=run, **row))
    draw_pdf(out/'benchmark_charts.pdf', new, previous)
    print(f'Packaged {sum(len(x[2]) for x in sources)} rows and six PDF pages.')

def text(c, x, y, value, size=9, color='#263344', font='Helvetica'):
    c.setFillColor(HexColor(color)); c.setFont(font, size); c.drawString(x, y, value)

def frame(c, title, sub, page):
    c.setFillColor(HexColor('#10243A')); c.rect(0, 572, 842, 23, fill=1, stroke=0)
    text(c, 30, 579, 'CSEN 79   /   ALERT SERVICE BENCHMARK', 9, '#FFFFFF', 'Helvetica-Bold')
    text(c, 30, 540, title, 17, '#10243A', 'Helvetica-Bold')
    text(c, 30, 520, sub, 9, '#526477')
    c.setStrokeColor(HexColor('#DCE3EA')); c.line(30, 505, 812, 505)
    text(c, 30, 20, 'Release -O2 | seed 42 | one warmup, median of five | whole-service measurements', 8, '#526477')
    c.setFont('Helvetica', 8); c.drawRightString(812, 20, str(page))

def legends(c, entries, y=486):
    x=42
    for impl, label in entries:
        c.setFillColor(HexColor(COLORS[impl])); c.rect(x, y-2, 13, 7, fill=1, stroke=0)
        text(c, x+18, y-3, label, 9); x += 18 + len(label)*5.3 + 35

def ticklabel(value):
    if value >= 1000: return f'{value/1000:g}k'
    if value >= 1: return f'{value:g}'
    return f'{value:.3g}'

def draw_m2(c, rows, entries):
    legends(c, entries)
    series = {}
    for w in W:
        for impl, _ in entries:
            series[w, impl] = [(n, float(get(rows, workload=w, impl=impl, subscriptions=n, operation='events')['ns_per_op'])/1000) for n in NS]
    allvalues=[v for pts in series.values() for _,v in pts]
    if min(allvalues) <= 0: raise ValueError('log chart requires positive timings')
    lo=math.floor(math.log10(min(allvalues))); hi=max(lo+1, math.ceil(math.log10(max(allvalues))))
    # Three facets share the same logarithmic y scale, preserving comparability.
    y0,y1=150,435
    def Y(v): return y0+(math.log10(v)-lo)/(hi-lo)*(y1-y0)
    for j,w in enumerate(W):
        x0=74+j*255; x1=x0+202
        def X(n): return x0+(math.log10(n)-3)/3*(x1-x0)
        text(c,x0,y1+13,w,11,'#10243A','Helvetica-Bold')
        for k in range(lo,hi+1):
            y=Y(10**k); c.setStrokeColor(HexColor('#E2E8EF')); c.line(x0,y,x1,y)
            if j==0:
                c.setFont('Helvetica',7); c.setFillColor(HexColor('#526477'));c.drawRightString(x0-5,y-2,ticklabel(10**k))
        for n in NS:
            x=X(n);c.setStrokeColor(HexColor('#EFF2F5'));c.line(x,y0,x,y1)
            c.setFont('Helvetica',7);c.setFillColor(HexColor('#526477'));c.drawCentredString(x,y0-13,{1000:'1k',10000:'10k',100000:'100k',1000000:'1m'}[n])
        for impl,_ in entries:
            pts=series[w,impl]; c.setStrokeColor(HexColor(COLORS[impl])); c.setFillColor(HexColor(COLORS[impl])); c.setLineWidth(1.6)
            path=c.beginPath();path.moveTo(X(pts[0][0]),Y(pts[0][1]))
            for n,v in pts[1:]:path.lineTo(X(n),Y(v))
            c.drawPath(path)
            for n,v in pts:c.circle(X(n),Y(v),2.4,fill=1,stroke=0)
    c.saveState();c.translate(18,280);c.rotate(90);text(c,0,0,'Time per event (microseconds, log scale)',9);c.restoreState()
    c.setFont('Helvetica',9); c.setFillColor(HexColor('#263344'));c.drawCentredString(425,108,'Initial subscriptions N (log scale); 1,000 events timed after setup')
    text(c,42,72,'All implementations rerun in this M2 set; counters enabled under the common scope.',8,'#526477')

def draw_m3(c, rows, entries):
    legends(c,entries)
    y0,y1=155,425
    for j,w in enumerate(W):
        x0=72+j*255;x1=x0+202
        vals=[(impl,label,float(get(rows,workload=w,impl=impl,subscriptions=100000,operation='replay')['median_ns'])/1e6) for impl,label in entries]
        ymax=max(v for _,_,v in vals)*1.2
        text(c,x0,y1+16,w+' (independent scale)',10,'#10243A','Helvetica-Bold')
        for k in range(5):
            y=y0+(y1-y0)*k/4;c.setStrokeColor(HexColor('#E2E8EF'));c.line(x0,y,x1,y)
            c.setFont('Helvetica',7);c.setFillColor(HexColor('#526477'));c.drawRightString(x0-5,y-2,f'{ymax*k/4:,.0f}')
        width=145/len(vals)
        for i,(impl,label,v) in enumerate(vals):
            x=x0+20+i*width;h=(y1-y0)*v/ymax;c.setFillColor(HexColor(COLORS[impl]));c.rect(x,y0,width*.7,h,fill=1,stroke=0)
            text(c,x,y0+h+5,f'{v:,.1f}',8,'#263344')
    c.saveState();c.translate(15,275);c.rotate(90);text(c,0,0,'Replay time (milliseconds)',9);c.restoreState()
    text(c,42,105,'100,000 initial subscriptions + 10,000 events; replay includes setup.',9)
    text(c,42,73,'M3 is the prior quiet-INBOX fixed run; facet axes differ. Bars are not comparable across facets.',8,'#526477')

def draw_pdf(path, m2, m3):
    c=canvas.Canvas(str(path),pagesize=(842,595));c.setTitle('CSEN 79 M2 and M3 benchmark charts');page=0
    for title,entries in SECTIONS:
        page+=1;frame(c,title+' | M2 scaling','Event timing by workload and subscription count; both axes logarithmic.',page);draw_m2(c,m2,entries);c.showPage()
        page+=1;frame(c,title+' | M3 alternative comparison','Whole-service replay on each of the three fixed workloads.',page);draw_m3(c,m3,entries);c.showPage()
    c.save()

if __name__ == '__main__': main()
