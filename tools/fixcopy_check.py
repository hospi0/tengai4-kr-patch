# -*- coding: utf-8 -*-
r"""고정 길이 복사(memcpy, 지연 슬롯 MOV #n,R0) 로 옮겨지는 문자열 찾기 — 번역이 n-1 바이트 넘으면 끝 0 잘림(세이브 «진실의 서» 깨짐 11-29).
  python tools/fixcopy_check.py  → 문제 줄 출력 + work/review/고정복사.tsv"""
import os, sys, struct, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8')
import extract, review
BASE = 0x06080000
occ = collections.defaultdict(dict)
for l in open(os.path.join(ROOT, 'work', 'extract', 'occurrences.tsv'), encoding='utf-8').read().split('\n')[1:]:
    if not l: continue
    p = l.split('\t'); occ[(p[1], p[2], int(p[3]))][BASE + int(p[4], 16)] = (int(p[0]), int(p[5]))
tr = {}
for f in sorted(os.listdir(os.path.join(ROOT, 'work', 'tsv'))):
    if f.endswith('.tsv'):
        for l in open(os.path.join(ROOT, 'work', 'tsv', f), encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) >= 3 and p[2].strip(): tr[int(p[0])] = p[2]
hits = {}
for dn in ('disc1', 'disc2'):
    for fn, k, m in extract.packs(dn):
        A = occ.get((dn, fn, k), {})
        if not A: continue
        for pc in range(0, len(m) - 1, 2):
            w = struct.unpack_from('>H', m, pc)[0]
            if w >> 12 != 0xD: continue
            ea = ((pc + 4) & ~3) + (w & 0xFF) * 4
            if ea + 4 > len(m): continue
            v = struct.unpack_from('>I', m, ea)[0]
            if v not in A: continue
            for q in range(pc + 2, min(pc + 14, len(m) - 3), 2):
                x = struct.unpack_from('>H', m, q)[0]
                if x & 0xF0FF == 0x400B:
                    y = struct.unpack_from('>H', m, q + 2)[0]
                    if y >> 8 == 0xE0:
                        i, ln = A[v]; n = y & 0xFF
                        hits.setdefault(i, set()).add((n, ln, '%s %s#%d' % (dn, fn, k)))
                    break
bad = []
with open(os.path.join(ROOT, 'work', 'review', '고정복사.tsv'), 'w', encoding='utf-8') as f:
    f.write('id\t복사\t원문바이트\t번역바이트\t번역\n')
    for i in sorted(hits):
        ns = {h[0] for h in hits[i]}; n = max(min(ns), __import__('build').FIXCOPY_GROW.get(i, 0))
        t = tr.get(i, ''); need = review.enc_len(t) + 1 if t else 0
        f.write('%d\t%s\t%d\t%d\t%s\n' % (i, ','.join(map(str, sorted(ns))), min(h[1] for h in hits[i]), need, t))
        if need > n: bad.append((i, n, need, t))
print('고정 복사 문자열 %d 개, 넘침 %d' % (len(hits), len(bad)))
for b in bad: print('  %d 복사 %d < 필요 %d  %s' % b)
