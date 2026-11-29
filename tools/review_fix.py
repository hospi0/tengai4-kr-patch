# -*- coding: utf-8 -*-
r"""하스피 번역 TSV 자동 수정·병합 (2026-11-30) — my files/번역 (읽기만) → work/tsv (백업 후), 바뀐 줄 전부 work/review/changes.tsv.
규칙(결정 필요 없는 것만):
  ①원문 칸 = 추출 원문(번역자 파일 원문이 다르면 되돌림) ②'…'·"…" → 원문 『』「」 ③단독 전각 공백 → 반각(2개 이상 이어진 건 둠)
  ④이름(용어표+하스피 확정): 뇌신→라이진(雷神 줄, 雷神波 줄 제외) · 화문/가몬→카몬 · 도래/도라이→토라이 · 벨라도나→벨라돈나 · 러키→럭키 · 와하카→오악사카
  ⑤번역 = 원문(추출 찌꺼기)이면 비움 ⑥음성 대사 {FF} 를 원문 위치 비율대로 복원 ⑦이전 work/tsv 번역 보존(새 번역 빈칸·바이트 초과 칸)
  ⑧손 수정 work/review/manual.tsv (id → 번역, 원문 기준 — 다시 돌려도 같은 결과)
  python tools/review_fix.py [--write]   (--write 없으면 통계·기록만)"""
import collections, glob, os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
WRITE = '--write' in sys.argv
sys.argv = sys.argv[:1]
import review as RV
sys.stdout.reconfigure(encoding='utf-8')
SRC = os.path.join(ROOT, 'my files', '번역'); DST = os.path.join(ROOT, 'work', 'tsv'); OUTR = os.path.join(ROOT, 'work', 'review')
FFRUN = re.compile(r'(?:\{FF\}|　)*\{FF\}(?:\{FF\}|　)*')
NAME_FIX = [('洋館', '양관', '양옥집', None), ('マグー', '마구', '마그', None),   # 하스피 11-29 «언덕 위의 양옥집»
            ('狩人のナイフ', '사냥꾼의 나이프', '사냥꾼 나이프', None), ('狩人のスーツ', '사냥꾼의 슈트', '사냥꾼 슈트', None), ('月影の剣', '달그림자의 검', '달그림자 검', None), ('月影の', '월영의 ', '달그림자 ', None), ('月影の胴', '달그림자 갑옷', '달그림자 흉갑', None), ('プラチナの杖', '플래티넘 지팡이', '백금 지팡이', None), ('馬鹿の腹巻', '바보의 배두렁이', '바보 배두렁이', None), ('月影の胴', '달그림자의 흉갑', '달그림자 흉갑', None), ('カツオブシ鎧', '가쓰오부시 갑옷', '가쓰오부시갑옷', None), ('紺屋の白袴', '염색집의 흰 바지', '염색집 흰 바지', None), ('喜劇の高靴', '희극의 굽 높은 신', '희극 굽 높은 신', None), ('孤高の岩靴', '고고한 바위 신발', '고고한 바위신', None), ('十六針ブーツ', '열여섯 바늘 부츠', '열여섯침 부츠', None), ('腰振る腕輪', '허리 흔드는 팔찌', '허리 흔들 팔찌', None),   # 장비 이름 한글 7자(이름 칸 94px — 하스피 11-29)
            ('雷神', '뇌신', '라이진', '雷神波'), ('火門', '화문', '카몬', None), ('火門', '가몬', '카몬', None),
            ('都来', '도래', '토라이', None), ('都来', '도라이', '토라이', None), ('都来', '트라이', '토라이', None),
            ('カルベ', '카르베', '카루베', None), ('カルベ', '칼베', '카루베', None), ('ドラクロア', '드라크루아', '드라크로아', None), ('ベラドンナ', '벨라도나', '벨라돈나', None),
            ('ラッキー', '러키', '럭키', None), ('オアハカ', '와하카', '오악사카', None),
            # 2차 검수(11-30): 이름표(메뉴·아이템) 또는 다수 표기로 통일
            ('奥義', '비기', '오의', None), ('真実の書', '진실의 책', '진실의 서', None), ('炎の石版', '불꽃 석판', '불꽃의 석판', None),
            ('グット丸', '굿토환', '굿환', None), ('グット丸', '굿마루', '굿환', None), ('中華爆裂丸', '중화폭렬환', '중화 폭렬환', None), ('ダークドック', '다크 독', '다크 도그', None), ('ビックな銃', '빅한 총', '커다란 총', None), ('ベットの終了', '베트 종료', '베팅 종료', None), ('幸運クッキー', '행운의 쿠키', '행운 쿠키', None), ('玉すだれ', '구슬발', '구슬 주렴', None),
            ('ベア', '베이어', '베어', None), ('ネコ耳', '고양이귀', '고양이 귀', None), ('ダメージ', '데미지', '대미지', None),
            ('ミナヒーラ', '미나힐러', '미나힐라', None), ('雪割り桜', '설할앵', '설할 벚꽃', None)]
NAME_RE = [('タマゴ', r'(?<![가-힣])알(?=[을이은도의만과와로 ,.!?…\\{]|$)', '달걀')]   # 알 = 낱말일 때만(알다 제외)


def has_batchim(ch): return '가' <= ch <= '힣' and (ord(ch) - 0xAC00) % 28 != 0
def batchim_l(ch): return '가' <= ch <= '힣' and (ord(ch) - 0xAC00) % 28 == 8


def fix_josa_after(t, word):
    """word 바로 뒤 조사를 word 끝 받침에 맞춤"""
    b = has_batchim(word[-1]); l = batchim_l(word[-1])
    pairs = [('을', '를'), ('이', '가'), ('은', '는'), ('과', '와'), ('이라', '라'), ('이야', '야'), ('아', '야')]
    def rep(m):
        j = m.group(1)
        if j in ('으로', '로'): return word + ('로' if (not b or l) else '으로')
        for a, c in pairs:
            if j in (a, c): return word + (a if b else c)
        return m.group(0)
    return re.sub(re.escape(word) + r'(으로|로|이라|라|이야|야|을|를|이|가|은|는|과|와|아)(?![가-힣])', rep, t)
CREDIT = set(range(12379, 12413))
import desc_noun
COMMONLIB = set()                                                   # 공용 라이브러리(2장 AREA_07#23 에 있는 문장) — 설명 끝맺음 명사형 대상(하스피 11-30)
for _l in open(os.path.join(ROOT, 'work', 'extract', 'occurrences.tsv'), encoding='utf-8').read().split(chr(10))[1:]:
    _p = _l.split(chr(9))
    if len(_p) > 3 and _p[1] == 'disc2' and _p[2] == 'AREA_07.BIN' and _p[3] == '23': COMMONLIB.add(int(_p[0]))
DEVDESC = set(map(int, open(os.path.join(ROOT, 'work', 'review', 'battle_dev_desc_ids.txt')).read().split()))   # BATTLE 적 특수공격 개발용 설명 5021~5134(화면에 안 나옴) — 전투 모듈 0x06100000 넘침 해소(11-30)
ENDCREDIT = set()                                                   # 엔딩 크레디트(PROGRAM.BIN#45) = 번역 안 함(하스피 11-30)
for _l in open(os.path.join(ROOT, 'work', 'extract', 'strings.tsv'), encoding='utf-8').read().split(chr(10))[1:]:
    _p = _l.split(chr(9))
    if len(_p) > 5 and ' PROGRAM.BIN#45 ' in ' ' + _p[5] + ' ': ENDCREDIT.add(int(_p[0]))


def restore_brackets(src, t):
    for o, c in (('『', '』'), ('「', '」')):
        need = src.count(o) - t.count(o)
        while need > 0:
            m = re.search(r"'([^'\n]*?)'", t) or re.search(r'"([^"\n]*?)"', t) or re.search(r'‘([^’]*?)’', t) or re.search(r'“([^”]*?)”', t)
            if not m: break
            t = t[:m.start()] + o + m.group(1) + c + t[m.end():]; need -= 1
    return t


SLOT = r'(\{1B[0-9A-F]{2}\}|%[a-z]{1,2}|[A-Za-z0-9])'


def no_paren_josa(t):
    """실행 중 끼우는 이름 뒤 괄호 조사 없애기(하스피 11-30 «문장을 조사 없게»): 주어 → «이름,» · 목적어 → 조사 뺌"""
    t = re.sub(r'^(\{0[1-6]\})?(은\(는\)|이\(가\)) ', r'\1, ', t)            # 문자열이 조사로 시작(이름은 코드가 앞에 붙임)
    t = re.sub(SLOT + r' ?(은\(는\)|이\(가\))', r'\1,', t)
    t = re.sub(SLOT + r' ?을\(를\)', r'\1', t)
    return t


def fix_spaces(i, t):
    if i in CREDIT: return t
    return re.sub(r'(?<=.)(?<!\\n)(?<!　)　(?!　)', ' ', t)       # 줄 첫머리 들여쓰기 「　」 는 둠


def ff_restore(src, t):
    """음성 대사: 원문 {0A} 구간마다 {FF} 묶음을 글자 위치 비율대로 번역에 다시 넣음. 구간 수가 다르면 None"""
    ss = src.split('{0A}'); ts = t.split('{0A}')
    if len(ss) != len(ts): return None
    out = []
    for s, x in zip(ss, ts):
        runs = []; plain = ''; pos = 0
        for m in FFRUN.finditer(s):
            plain += RV.TOK_ALL.sub('', s[pos:m.start()]); runs.append((len(plain), m.group(0))); pos = m.end()
        plain += RV.TOK_ALL.sub('', s[pos:]); L = max(1, len(plain))
        y = FFRUN.sub(lambda m: ' ' if '　' in m.group(0) else '', x)
        y = re.sub(r' {2,}', ' ', y)
        if not runs: out.append(y); continue
        brk = [0] + [k + 1 for k, ch in enumerate(y) if ch in ' ,.!?…~，．！？' and k + 1 < len(y)] + [len(y)]
        ins = []
        for p, r in runs:
            if p == 0: ins.append((0, r)); continue
            if p >= len(plain): ins.append((len(y), r)); continue
            want = p / L * len(y); b = min(brk, key=lambda q: abs(q - want)); ins.append((b, r))
        res = ''; last = 0                                         # 왼쪽부터 이어 붙임(같은 자리 묶음 여럿이어도 토큰 안 깨짐)
        for b, r in sorted(ins, key=lambda z: z[0]):
            seg = y[last:b]
            if '　' in r and seg.endswith(' '): seg = seg[:-1]       # 묶음 안 전각 공백이 띄어쓰기 몫
            res += seg + r; last = b
        out.append(res + y[last:])
    return '{0A}'.join(out)


def font_bad(t):
    import build
    k = open(os.path.join(ROOT, 'work', 'disc1', '0KRNL.BIN'), 'rb').read()
    bad = []
    for ch in set(RV.TOK_ALL.sub('', build.to_full_punct(t))):      # 빌더와 같은 변환(·→・, —→ー, 문장부호 전각) 뒤 검사
        if build.is_han(ch) or ch < '\x80': continue
        try: b = ch.encode('cp932')
        except UnicodeEncodeError: bad.append(ch); continue
        if len(b) == 2 and not build.font_ok(k, int.from_bytes(b, 'big')): bad.append(ch)
    return bad


def main():
    S, nmin, ptrless = RV.load_strings()
    old = {}
    for f in glob.glob(os.path.join(ROOT, 'work', 'tsv_병합전_원본', 'tengai4_[0-9]*.tsv')):   # 병합 전(내 메뉴 45줄) — 다시 돌려도 같은 결과
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) >= 3 and p[0].isdigit() and p[2].strip(): old[int(p[0])] = p[2]
    manual = {}
    mp = os.path.join(OUTR, 'manual_ko.tsv')                     # id · 번역 · 사유 (Write 도구로 직접 씀)
    if os.path.exists(mp):
        for l in open(mp, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) >= 2 and p[0].isdigit(): manual[int(p[0])] = (S[int(p[0])]['t'], p[1])
    FFSP = collections.defaultdict(list); fp = os.path.join(OUTR, 'ff_space.tsv')
    if os.path.exists(fp):
        for l in open(fp, encoding='utf-8').read().split(chr(10))[1:]:
            p = l.split(chr(9))
            if len(p) >= 3: FFSP[int(p[0])].append((p[1], int(p[2])))
    NOSPACE = {int(x) for x in open(os.path.join(OUTR, 'item_nospace.txt'), encoding='utf-8').read().split() if x.isdigit()}
    ch = []; files = collections.OrderedDict(); stat = collections.Counter(); bad = []
    for f in sorted(glob.glob(os.path.join(SRC, '*.tsv'))):
        name = re.sub(r'_번역(?=\.tsv$)', '', os.path.basename(f)); rows = []
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) < 3 or not p[0].isdigit(): continue
            i = int(p[0]); src = S[i]['t']; t0 = t = p[2]; memo = p[3] if len(p) > 3 else ''
            def rec(why, a, b):
                if a != b: ch.append((name, i, why, src, a, b)); stat[why] += 1
            if p[1] != src: rec('원문 칸 되돌림', p[1], src)
            if t.strip() and RV.TOK_ALL.sub('', t) == RV.TOK_ALL.sub('', src): rec('찌꺼기·원문 그대로 → 비움', t, ''); t = ''
            if i in ENDCREDIT and t: rec('엔딩 크레디트 번역 안 함', t, ''); t = ''
            if i in DEVDESC and t != '{00}': rec('전투 개발용 설명 → 빈 문자열(풀 자리)', t, '{00}'); t = '{00}'
            if t:
                a = t; t = restore_brackets(src, t); rec('괄호 복원', a, t)
                a = t; t = fix_spaces(i, t); rec('전각 공백 → 반각', a, t)
                for j, w, r, skip in NAME_FIX:
                    if j in src and w in t and not (skip and skip in src):
                        a = t; t = fix_josa_after(t.replace(w, r), r); rec('이름 %s→%s' % (w, r), a, t)
                for j, pat, r in NAME_RE:
                    if j in src and re.search(pat, t):
                        a = t; t = fix_josa_after(re.sub(pat, r, t), r); rec('이름 →%s' % r, a, t)
                a = t; t = no_paren_josa(t); rec('괄호 조사 없앰', a, t)
                if i in COMMONLIB and desc_noun.is_desc(src, S[i]['kind']):
                    a = t; t = desc_noun.noun_end(t); rec('설명 끝맺음 명사형', a, t)
                if S[i]['nl'] == '0A' and src.count('{FF}') != t.count('{FF}'):
                    y = ff_restore(src, t)
                    if y is None: stat['FF 복원 못함(줄 수 다름)'] += 1; bad.append((i, 'FF 복원 못함(줄 수 다름)', t))
                    else: rec('음성 {FF} 복원', t, y); t = y
            if i in manual:
                ms, mt = manual[i]
                if ms != src: bad.append((i, 'manual 원문 다름', ms))
                else: rec('손 수정(manual.tsv)', t, mt); t = mt
            if i in old and i not in ENDCREDIT and (not t.strip() or (i in nmin and (S[i]['kind'] in ('제자리', '확인') or i in ptrless) and RV.enc_len(t) + 1 > nmin[i])):
                if i not in manual: rec('이전 번역 유지', t, old[i]); t = old[i]
            for g, k in FFSP.get(i, []):                                   # {FF} 사이 빠진 띄어쓰기(tools/ff_space.py, Kiwi) — 첫 {FF} 뒤 공백
                pos = -1
                for _ in range(k): pos = t.find(g, pos + 1)
                if pos >= 0:
                    a = t; t = t[:pos] + g.replace('{FF}', '{FF} ', 1) + t[pos + len(g):]; rec('{FF} 사이 띄어쓰기', a, t)
            if i in NOSPACE and t: a = t; t = t.replace(' ', ''); rec('목록 이름 띄어쓰기 뺌', a, t)
            fb = font_bad(t) if t else []
            if fb: bad.append((i, '글꼴 밖 글자 %s' % ''.join(fb), t))
            rows.append((i, src, t, memo))
        files[name] = rows
    os.makedirs(OUTR, exist_ok=True)
    with open(os.path.join(OUTR, 'changes.tsv'), 'w', encoding='utf-8') as f:
        f.write('파일\tid\t사유\t원문\t전\t후\n')
        for r in ch: f.write('\t'.join(str(x) for x in r) + '\n')
    with open(os.path.join(OUTR, 'fix_남은문제.tsv'), 'w', encoding='utf-8') as f:
        f.write('id\t문제\t번역\n')
        for r in bad: f.write('\t'.join(str(x) for x in r) + '\n')
    print('바뀐 칸 %d' % len(ch)); [print('  %s %d' % kv) for kv in stat.most_common()]
    print('남은 문제 %d → work/review/fix_남은문제.tsv' % len(bad))
    if WRITE:
        bk = os.path.join(ROOT, 'work', 'tsv_backup_' + time.strftime('%m%d_%H%M%S')); shutil.copytree(DST, bk)
        for f in glob.glob(os.path.join(DST, 'tengai4_[0-9]*.tsv')): os.remove(f)
        for name, rows in files.items():
            with open(os.path.join(DST, name), 'w', encoding='utf-8') as fh:
                fh.write('id\t원문\t번역\t메모\n')
                for i, src, t, memo in rows: fh.write('%d\t%s\t%s\t%s\n' % (i, src, t, memo))
        print('work/tsv 씀 (백업 %s)' % bk)


if __name__ == '__main__':
    main()
