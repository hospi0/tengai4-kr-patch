# -*- coding: utf-8 -*-
r"""명사 일관성 검사(2026-11-30, 2차 검수) — 이름표(짧은 이름 문자열: 아이템·기술·장소·인물)의 번역이
그 이름이 나오는 다른 줄 번역에도 그대로 있는지. python tools/noun_check.py → work/review/명사.tsv"""
import collections, difflib, glob, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')
TOK = re.compile(r'\{[^}]*\}|<[0-9A-F]{4}>|\n')
S = {}
for l in open(os.path.join(ROOT, 'work', 'extract', 'strings.tsv'), encoding='utf-8').read().split('\n')[1:]:
    if l: p = l.split('\t'); S[int(p[0])] = (p[1], p[6])
R = {}
for f in glob.glob(os.path.join(ROOT, 'work', 'tsv', '*.tsv')):
    for l in open(f, encoding='utf-8').read().split('\n')[1:]:
        p = l.split('\t')
        if len(p) >= 3 and p[0].isdigit() and p[2].strip(): R[int(p[0])] = (p[1], p[2])
NAME = re.compile(r'^[\u3040-\u30FF\u4E00-\u9FFFー・＝０-９Ａ-Ｚａ-ｚ]{2,10}$')
names = {}
for i, (j, k) in R.items():
    if S[i][0] == '디버그' or not NAME.match(j) or re.search(r'[をはがにでのへと]', j[1:]) and len(j) > 4: continue
    kk = TOK.sub('', k).strip()
    if kk and re.search('[가-힣]', kk): names.setdefault(j, collections.Counter())[kk] += 1
out = []
for j, kc in names.items():
    ko = kc.most_common(1)[0][0]
    lines = [i for i, (a, b) in R.items() if j in a and a != j and S[i][0] != '디버그']
    if len(lines) < 1: continue
    var = collections.Counter(); bad = []
    for i in lines:
        t = TOK.sub(' ', R[i][1])
        if ko in t: var[ko] += 1; continue
        best = None
        for w in re.findall(r'[가-힣A-Za-z0-9・ ]+', t):
            w = w.strip()
            for n in range(1, len(w) + 1):
                for s in range(0, max(1, len(w) - n + 1)):
                    y = w[s:s + n]; r = difflib.SequenceMatcher(None, y, ko).ratio()
                    if best is None or r > best[0]: best = (r, y)
        var[best[1] if best and best[0] >= 0.5 else '(없음)'] += 1; bad.append(i)
    if bad and (len(kc) > 1 or sum(var.values()) - var[ko] > 0):
        out.append((j, ko, dict(kc), len(lines), var.most_common(5), bad[:6]))
out.sort(key=lambda x: -(x[3] - x[4][0][1] if x[4] else 0))
with open(os.path.join(ROOT, 'work', 'review', '명사.tsv'), 'w', encoding='utf-8') as f:
    f.write('원문\t이름표 번역\t이름표 변형\t나오는 줄\t대사 변형\t어긋난 id\n')
    for r in out: f.write('\t'.join(map(str, r)) + '\n')
print('이름표', len(names), '· 어긋남 있는 이름', len(out))
for r in out[:70]: print(r[0], '→', r[1], r[2] if len(r[2]) > 1 else '', '| 줄', r[3], r[4], r[5][:3])
