# -*- coding: utf-8 -*-
r"""박자 코드 {FF} 사이 빠진 띄어쓰기 찾기(하스피 11-29 «그렇게{FF}{FF}뚱뚱한» 붙음) — Kiwi(venv) 로 돌림:
  C:/claude/utils/kiwi-venv/Scripts/python tools/ff_space.py → work/review/ff_space.tsv (id, 접합, 몇 번째) → review_fix 가 «첫 {FF} 뒤 공백» 넣음
판정 = 한글{FF}+한글 접합에서 Kiwi.space() 가 그 자리에 공백 넣음 · 제외: 반복 더듬기(앞 끝 글자 = 뒤 첫 글자) · EXCLUDE 짝"""
import glob, os, re, sys
from kiwipiepy import Kiwi
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDE = {('트', '랩')}
J = re.compile(r'([가-힣])((?:\{FF\})+)([가-힣])')
TOK = re.compile(r'\{[0-9A-F]{2,4}\}|<[0-9A-F]{4}>|\n')


def main():
    kw = Kiwi()
    for n in ['라이진', '유메미', '유노', '젠고', '세이야', '카몬', '카루베', '토라이', '에이스']: kw.add_user_word(n, 'NNP')
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'work', 'tsv', '*.tsv'))):
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) < 3: continue
            t = p[2]; cnt = {}
            for m in J.finditer(t):
                g = m.group(0); cnt[g] = cnt.get(g, 0) + 1
                a = TOK.sub('', t[:m.start() + 1]); b = TOK.sub('', t[m.end() - 1:])
                la = re.split(r'\s', a)[-1]; rb = re.split(r'\s', b)[0]
                if la[-1] == rb[0] or (la[-1:], rb[:1]) in EXCLUDE: continue
                sp = kw.space(la + rb); k = 0; cut = False
                for ch in sp:
                    if ch == ' ':
                        if k == len(la): cut = True
                    else: k += 1
                if cut: rows.append((p[0], g, cnt[g], la + '|' + rb))
    fp = os.path.join(ROOT, 'work', 'review', 'ff_space.tsv'); have = set()       # ★합치기 — review_fix 가 넣은 뒤엔 다시 안 잡히므로 옛 줄 유지
    if os.path.exists(fp):
        for l in open(fp, encoding='utf-8').read().split(chr(10))[1:]:
            q = l.split(chr(9))
            if len(q) >= 4: have.add((q[0], q[1], int(q[2]))); rows.append((q[0], q[1], int(q[2]), q[3]))
    rows = list({(r[0], r[1], r[2]): r for r in rows}.values())
    with open(fp, 'w', encoding='utf-8') as f:
        f.write('id\t접합\t번째\t문맥\n')
        for r in rows: f.write('%s\t%s\t%d\t%s\n' % r)
    print('띄어쓰기 넣을 {FF} 접합 %d' % len(rows))


if __name__ == '__main__':
    main()
