"""Benchmark: Element/Elements descriptor access vs. direct slot access.

Run:  python bench_access.py
"""
import sys, timeit
sys.path.insert(0, '.')
from AutoMAT import *

LoadFile('test_html_tooltip.xml')
swc = autosar.TestPkg.TestSwc
print(f'type: {type(swc).__name__}\n')

N = 2_000_000

t_elem      = timeit.timeit(lambda: swc.desc,                  number=N)
t_slot      = timeit.timeit(lambda: swc._desc_child,           number=N)
t_pl_desc   = timeit.timeit(lambda: swc.annotation,            number=N)
t_pl_slot   = timeit.timeit(lambda: swc._annotation_children,  number=N)

print(f'{"Access":<42}{"Total":>10}{"Per access":>14}')
print('-' * 66)
print(f'{"Element descriptor  (swc.desc)":<42}{t_elem:>9.3f}s{t_elem/N*1e9:>12.1f} ns')
print(f'{"Slot access         (swc._desc_child)":<42}{t_slot:>9.3f}s{t_slot/N*1e9:>12.1f} ns')
print(f'{"Elements descriptor (swc.annotation)":<42}{t_pl_desc:>9.3f}s{t_pl_desc/N*1e9:>12.1f} ns')
print(f'{"Slot access         (_annotation_children)":<42}{t_pl_slot:>9.3f}s{t_pl_slot/N*1e9:>12.1f} ns')
print()
print(f'Element overhead vs slot : {(t_elem-t_slot)/N*1e9:5.1f} ns  ({t_elem/t_slot:.2f}x)')
print(f'Elements overhead vs slot: {(t_pl_desc-t_pl_slot)/N*1e9:5.1f} ns  ({t_pl_desc/t_pl_slot:.2f}x)')
