# -*- coding: utf-8 -*-
"""포인터와 상관없이 PRG0 모듈 안 SJIS 문자열 조각 전부(고유) 세기 — 대본 안 문자열(포인터 없음)까지
python tools/survey_runs.py → work/survey/all_runs_unique.txt"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import survey_text as S
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tot = {}
for dn in ('disc1', 'disc2'):
    dd = os.path.join(ROOT, 'work', dn); uniq = {}; n_all = 0
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if not fn.endswith('.BIN') or os.path.getsize(p) < 4096: continue
        for k, foff, m in S.modules(p):
            i = 0
            while i < len(m) - 1:
                b = m[i]
                if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF:
                    r = S.decode(m, i)
                    if r and sum(1 for c in r[2] if '぀' <= c <= 'ヿ' or '一' <= c <= '鿿') >= 2:
                        uniq[r[2]] = r[1]; n_all += 1; i = r[0] + 1; continue
                i += 1
    print(dn, '전체 조각', n_all, '고유', len(uniq), '글자', sum(uniq.values()))
    tot.update(uniq)
print('합계 고유', len(tot), '글자', sum(tot.values()))
open(os.path.join(ROOT, 'work', 'survey', 'all_runs_unique.txt'), 'w', encoding='utf-8').write('\n'.join(sorted(tot)))
