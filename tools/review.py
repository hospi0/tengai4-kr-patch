# -*- coding: utf-8 -*-
r"""하스피 번역 TSV 검수 1단계 (2026-11-30) — 보고만, TSV 는 안 건드림.
  python tools/review.py [번역 폴더]   (기본 = my files/번역) → work/review/*.tsv + 요약
검사: ①형식(id·원문 = 추출) ②토큰({FF}{1Bnn}{01~06}<XXXX>·「」『』 개수) ③일본어 잔존(가나·한자·ー)
      ④용어표(work/glossary.tsv) ⑤넘침 = 빌더 layout() 과 같은 규칙(못 나누는 줄·한 줄 칸 폭·음성 3줄)·포인터 없는 칸 바이트
      ⑥같은 원문 다른 번역(일관성)"""
import collections, glob, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
sys.argv = sys.argv[:1] + [a for a in sys.argv[1:]]
import layout as L
sys.stdout.reconfigure(encoding='utf-8')

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'review'); os.makedirs(OUT, exist_ok=True)
TOKS = re.compile(r'\{1B[0-9A-F]{2}\}|\{0[1-6]\}|\{FF\}|<[0-9A-F]{4}>')
TOK_ALL = re.compile(r'\{1B([0-9A-F]{2})\}|\{([0-9A-F]{2})\}|<([0-9A-F]{4})>|\\n')
JP = re.compile(r'[぀-ヿ一-鿿ｦ-ﾟ]')
BRK = '「」『』'


def load_strings():
    S = {}
    for l in open(os.path.join(ROOT, 'work', 'extract', 'strings.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if l: p = l.split('\t'); S[int(p[0])] = {'kind': p[1], 'nl': p[4], 't': p[6]}
    nmin = {}; ptrless = set()
    for l in open(os.path.join(ROOT, 'work', 'extract', 'occurrences.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if not l: continue
        p = l.split('\t'); i = int(p[0]); n = int(p[5])
        nmin[i] = min(nmin.get(i, 1 << 30), n)
        if int(p[6]) == 0: ptrless.add(i)
    return S, nmin, ptrless


def enc_len(t):
    """빌더 encode 와 같은 바이트 수(문장부호 전각화 뒤), 끝 0 제외"""
    sys.path.insert(0, HERE)
    import build
    t = build.to_full_punct(t)
    n = 0; i = 0
    while i < len(t):
        m = TOK_ALL.match(t, i)
        if m:
            g = m.group(0)
            n += 2 if g.startswith('{1B') or g.startswith('<') else 1; i = m.end(); continue
        ch = t[i]
        if '가' <= ch <= '힣' or 'ㄱ' <= ch <= 'ㅣ': n += 2
        else:
            try: n += len(ch.encode('cp932'))
            except UnicodeEncodeError: n += 2
        i += 1
    return n


def main():
    S, nmin, ptrless = load_strings()
    gl = [l.split('\t')[:2] for l in open(os.path.join(ROOT, 'work', 'glossary.tsv'), encoding='utf-8').read().split('\n')[1:] if l.strip()]
    rep = collections.defaultdict(list); rows = {}; files = {}
    for f in sorted(glob.glob(os.path.join(SRC, '*.tsv'))):
        lines = open(f, encoding='utf-8').read().split('\n')
        if lines[0].split('\t')[:3] != ['id', '원문', '번역']: rep['형식'].append((os.path.basename(f), 0, '머리줄', lines[0], '')); continue
        for k, l in enumerate(lines[1:], 2):
            if not l: continue
            p = l.split('\t')
            if len(p) < 3: rep['형식'].append((os.path.basename(f), k, '열 수 %d' % len(p), l, '')); continue
            try: i = int(p[0])
            except ValueError: rep['형식'].append((os.path.basename(f), k, 'id', l, '')); continue
            if i not in S: rep['형식'].append((os.path.basename(f), k, '없는 id', p[1], p[2])); continue
            if S[i]['t'] != p[1]: rep['형식'].append((os.path.basename(f), k, '원문 다름', p[1], S[i]['t'])); continue
            if i in rows: rep['형식'].append((os.path.basename(f), k, '중복 id %d' % i, p[1], p[2]))
            rows[i] = p[2]; files[i] = os.path.basename(f)
    tr = {i: t for i, t in rows.items() if t.strip()}
    nontr = [i for i, s in S.items() if s['kind'] != '디버그' and i not in tr]
    for i, t in sorted(tr.items()):
        src = S[i]['t']; fn = files[i]
        a = collections.Counter(TOKS.findall(src)); b = collections.Counter(TOKS.findall(t))
        if a != b: rep['토큰'].append((fn, i, '원문 %s / 번역 %s' % (dict(a - b) or '', dict(b - a) or ''), src, t))
        for ch in BRK:
            if src.count(ch) != t.count(ch): rep['토큰'].append((fn, i, '괄호 %s %d→%d' % (ch, src.count(ch), t.count(ch)), src, t))
        if src.count('\\n') + src.count('{0A}') == 0 and (t.count('\\n') + t.count('{0A}')):
            rep['토큰'].append((fn, i, '원문 한 줄인데 줄바꿈 넣음', src, t))
        body = TOK_ALL.sub('', t)
        jp = JP.findall(body)
        if jp: rep['일본어'].append((fn, i, ''.join(sorted(set(jp))), src, t))
        import build
        for j, ko in gl:
            if t != '{00}' and build.gl_hit(src, j) and ko not in t: rep['용어'].append((fn, i, '%s → %s 없음' % (j, ko), src, t))
        log = []; errs = []
        try: nt = L.layout(t, src, S[i]['nl'] == '0A', log, errs, i)
        except Exception as e: errs.append('layout 오류 %s' % e); nt = t
        for e in errs: rep['넘침'].append((fn, i, e.split(':', 1)[1].strip() if ':' in e else e, src, t))
        for r in log:
            if r[1] != '자동 줄바꿈': rep['넘침'].append((fn, i, '%s %s' % (r[1], r[2]), src, t))
        if (S[i]['kind'] in ('제자리', '확인') or i in ptrless):
            need = enc_len(t) + 1
            if need > nmin.get(i, need): rep['넘침'].append((fn, i, '포인터 없는 칸 바이트 %d > %d' % (need, nmin[i]), src, t))
    by_src = collections.defaultdict(set)
    for i, t in tr.items(): by_src[S[i]['t']].add(t)
    for src, ts in by_src.items():
        if len(ts) > 1 and len(src) <= 40:
            ids = [i for i in tr if S[i]['t'] == src]
            rep['일관성'].append((files[ids[0]], ids[0], '%d가지' % len(ts), src, ' ‖ '.join(sorted(ts))))
    for k, v in rep.items():
        with open(os.path.join(OUT, k + '.tsv'), 'w', encoding='utf-8') as f:
            f.write('파일\tid\t문제\t원문\t번역\n')
            for r in v: f.write('\t'.join(str(x) for x in r) + '\n')
    print('번역 줄 %d / 추출 %d (디버그 빼고 번역 빈 줄 %d)' % (len(tr), len(S), len(nontr)))
    for k in ('형식', '토큰', '일본어', '용어', '넘침', '일관성'): print('  %s %d' % (k, len(rep.get(k, []))))
    return rep, tr, S


if __name__ == '__main__':
    main()
