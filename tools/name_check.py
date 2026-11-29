# -*- coding: utf-8 -*-
r"""고유명사 표기 검사(용어표 밖, 2026-11-30) — 진설 samsp tools/name_check.py 방식.
원문 가타카나 낱말(3자 이상, 2줄 이상)마다 번역 줄에서 규칙 음역(か행 ㅋ·た행 ㅌ·つ 츠)과 가장 비슷한 한글 낱말을 모아
«여러 표기»만 보고.  python tools/name_check.py [번역 폴더] → work/review/이름.tsv"""
import collections, difflib, glob, importlib.util, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.stdout.reconfigure(encoding='utf-8')
_spec = importlib.util.spec_from_file_location('samsp_nc', r'C:\claude\project\samsp-rpg-kr-patch\tools\name_check.py')
_m = importlib.util.module_from_spec(_spec); sys.modules['extract'] = type(sys)('extract'); _spec.loader.exec_module(_m)
translit = _m.translit
TOK = re.compile(r'\{[^}]*\}|<[0-9A-F]{4}>|\\n')


def rows(src):
    R = {}
    for f in sorted(glob.glob(os.path.join(src, '*.tsv'))):
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) >= 3 and p[0].isdigit() and p[2].strip(): R[int(p[0])] = (TOK.sub(' ', p[1]), TOK.sub(' ', p[2]))
    return R


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'my files', '번역')
    R = rows(src)
    names = collections.defaultdict(set)
    for i, (j, k) in R.items():
        for w in re.findall(r'[ァ-ヶー]{3,}', j): names[w].add(i)
    out = []
    for w, ids in names.items():
        if len(ids) < 2: continue
        exp = translit(w)
        if len(exp) < 2: continue
        var = collections.Counter(); where = collections.defaultdict(list)
        for i in ids:
            best = None
            for x in re.findall(r'[가-힣]+', R[i][1]):
                for n in range(max(1, len(exp) - 1), len(exp) + 2):
                    y = x[:n]; r = difflib.SequenceMatcher(None, y, exp).ratio()
                    if best is None or r > best[0]: best = (r, y)
            if best and best[0] >= 0.5: var[best[1]] += 1; where[best[1]].append(i)
        if len(var) > 1:
            out.append((w, exp, len(ids), var.most_common(8), {v: where[v][:4] for v, _ in var.most_common(8)}))
    out.sort(key=lambda x: -x[2])
    os.makedirs(os.path.join(ROOT, 'work', 'review'), exist_ok=True)
    with open(os.path.join(ROOT, 'work', 'review', '이름.tsv'), 'w', encoding='utf-8') as f:
        f.write('원문\t규칙 음역\t줄\t번역 변형\t예시 id\n')
        for r in out: f.write('\t'.join(map(str, r)) + '\n')
    print('검사 낱말', sum(1 for w in names if len(names[w]) >= 2), '· 변형 있는 낱말', len(out))
    for r in out[:80]: print(r[0], '→', r[1], r[2], r[3])


if __name__ == '__main__':
    main()
