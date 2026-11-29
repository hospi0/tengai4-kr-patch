# -*- coding: utf-8 -*-
r"""고유명사 표기 전수 검사 (2026-11-29, 하스피 «고유명사 병합할 때 보라고 했잖아»)
  원문의 가타카나 낱말(3자 이상, ・ 로 이어진 것 포함)마다: 가나 → 한글 소리 근사값을 만들고,
  그 낱말이 나오는 번역 줄마다 «자모 단위로 가장 닮은 한글 묶음»(공백 무시)을 골라 모음.
  한 이름에 서로 다른 표기가 둘 이상(각각 닮음 0.6 이상) → 표기 갈림으로 보고.
  → work/check/이름전수.tsv (이름, 줄 수, 표기별 줄 수와 id)    python tools/name_survey.py"""
import collections, difflib, glob, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KATA = re.compile(r'[ァ-ヶ][ァ-ヶー・＝]{2,}')
TOK = re.compile(r'\{[^}]*\}|<[0-9A-F]{4}>|\\n')
K2H = dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ',
               '아이우에오카키쿠케코사시스세소타치츠테토나니누네노하히후헤호마미무메모야유요라리루레로와오가기구게고자지즈제조다지즈데도바비부베보파피푸페포부'))
SMALL = {'ャ': 'ㅑ', 'ュ': 'ㅠ', 'ョ': 'ㅛ', 'ァ': 'ㅏ', 'ィ': 'ㅣ', 'ゥ': 'ㅜ', 'ェ': 'ㅔ', 'ォ': 'ㅗ'}
CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'; JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'; JONG = ' ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'


def jamo(s):
    o = []
    for c in s:
        n = ord(c) - 0xAC00
        if 0 <= n < 11172: o += [CHO[n // 588], JUNG[n % 588 // 28]] + ([JONG[n % 28]] if n % 28 else [])
        else: o.append(c)
    return ''.join(o)


def approx(k):
    """가나 → 한글 자모열(대충)"""
    o = []
    for c in k:
        if c in K2H: o.append(jamo(K2H[c]))
        elif c in SMALL and o: o[-1] = o[-1][:-1] + SMALL[c]
        elif c == 'ン': o.append('ㄴ')
        elif c == 'ッ': o.append('ㅅ')
    return ''.join(o)


def rows():
    R = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'work', 'tsv', '*.tsv'))):
        if 'debug' in f: continue
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) > 2 and p[0].isdigit() and p[2] and not p[2].startswith('{00}'): R[int(p[0])] = (p[1], p[2])
    return R


def grams(t):
    out = set()
    for seg in re.findall(r'[가-힣A-Za-z]+(?: [가-힣A-Za-z]+){0,2}', TOK.sub(' ', t)):
        w = seg.split(' ')
        for a in range(len(w)):
            for b in range(a + 1, len(w) + 1):
                s = ' '.join(w[a:b])
                if len(s.replace(' ', '')) >= 2: out.add(s)
                # 낱말 끝 조사 떼기
                if b == a + 1 and len(w[a]) > 2: out.add(w[a][:-1])
                if b == a + 1 and len(w[a]) > 3: out.add(w[a][:-2])
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R = rows()
    occ = collections.defaultdict(list)
    for i, (jp, ko) in R.items():
        for k in set(KATA.findall(TOK.sub('', jp))):
            k = k.strip('・＝')
            if len(k.replace('ー', '').replace('・', '')) >= 3: occ[k].append(i)
    out = ['이름\t줄 수\t표기별(줄 수: id…)']; bad = 0
    for k, ids in sorted(occ.items(), key=lambda x: -len(x[1])):
        if len(ids) < 2: continue
        ap = approx(k.replace('・', '').replace('＝', ''))
        if len(ap) < 3: continue
        pick = collections.defaultdict(list)
        for i in ids:
            best = (0, None)
            for g in grams(R[i][1]):
                r = difflib.SequenceMatcher(None, jamo(g.replace(' ', '')), ap).ratio()
                if r > best[0]: best = (r, g)
            if best[0] >= 0.6: pick[best[1].replace(' ', '')].append(i)
        order = sorted(pick, key=lambda v: -len(pick[v]))                # 앞부분이 같은 표기(조사 붙음·잘림) 합치기
        for v in order[1:]:
            for u in order:
                if u != v and u in pick and v in pick and len(pick[u]) >= len(pick[v]) and (v.startswith(u) or u.startswith(v)):
                    pick[u] += pick.pop(v); break
        pick = {v: x for v, x in pick.items() if len(x) >= 1}
        if len(pick) >= 2:
            bad += 1
            out.append('%s\t%d\t%s' % (k, len(ids), ' · '.join('%s(%d: %s)' % (v, len(x), ','.join(map(str, x[:6]))) for v, x in sorted(pick.items(), key=lambda y: -len(y[1])))))
    p = os.path.join(ROOT, 'work', 'check', '이름전수.tsv'); open(p, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('가타카나 이름 %d개(2줄 이상 %d) · 표기 갈린 이름 %d → %s' % (len(occ), sum(len(v) >= 2 for v in occ.values()), bad, p))


if __name__ == '__main__':
    main()
