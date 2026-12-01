#!/usr/bin/env python3
"""Generate a full-service wide-fanout workload; does not assert hash collisions."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--output',required=True)
p.add_argument('--subs',type=int,default=100000)
p.add_argument('--events',type=int,default=10000)
a=p.parse_args()
if a.subs < 1 or a.events < 0: p.error('subs must be positive and events nonnegative')
path=Path(a.output)
with path.open('x',encoding='utf-8',newline='\n') as f:
    for i in range(a.subs): f.write(f'SUB u{i} news/key{i:06d}\n')
    for i in range(a.events): f.write(f'PUB news/key{(i*7919)%a.subs:06d} message{i}\n')
