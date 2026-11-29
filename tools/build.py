# -*- coding: utf-8 -*-
r"""천외마경 4 한글 빌더 (2026-11-29)
입력: work/tsv/tengai4_*.tsv (id·원문·번역·메모) — 번역 빈칸 = 원문 그대로. 추출 결과 work/extract/strings.tsv·occurrences.tsv.
글 → 바이트:
  한글 = 1수준 한자 칸(0x889F~0x987E 중 글꼴 표 있는 칸)에 갈무리11 12px 를 구워 그 SJIS 코드로(가나·한자 칸 덮기).
         번역문에 남긴 비한글 글자·번역 안 한 문장의 글자가 쓰는 칸은 예약(덮지 않음).
  토큰 {01}..{06}·{0A}·{FF}·{1Bnn}·{XX}·<XXXX> = 그 바이트. \n = 일반 대사 0D / 음성 대사(원문 줄바꿈이 0A 뿐) 0A.
  반각 공백 = 0x20(2단위). 문장부호 = 전각 칸(갈무리 그림, PUNCT_FULL — 2026-11-30 하스피: 원본처럼 전각).
  문장부호 뒤 공백은 지움(원문에도 같은 꼴이면 둠).
모듈 재배치(모듈 = 0x06080000 적재, 문장 = 포인터 u32 BE):
  ① 제 자리에 들어가면 제자리(남는 바이트 0) ② 넘치면 같은 모듈의 «다른 문장 자리 남는 꼬리»로 옮기고 그 문장을 가리키는 포인터만 고침
  ③ 그래도 넘치면 총크기(파일+BSS) 끝 뒤 풀(PoC 2 확인) — 파일에 BSS 만큼 0 을 채워야 하므로 최후 수단, 0x06100000 넘으면 중단.
  포인터 없는 «제자리» 문장·하위 참조 있는 문장은 제 자리만(넘치면 빌드 중단).
묶음 파일: 모듈을 차례로 섹터 정렬해 다시 쌓고 (LBA,크기) 표 고침. 원래 크기보다 커진 묶음만 트랙 1 끝 자리로 옮김(디렉터리·DUMMY.DA·PVD 밀기).
0KRNL: 글꼴 칸만 제자리.
  python tools/build.py                → 검사·통계만(디스크 안 씀). 번역 0줄이면 «결과 = 원본» 되돌림 검산
  python tools/build.py --stress       → 가짜 번역(원문 글자 수 ×1.2 한글)으로 자리·풀 통계만
  python tools/build.py --write [--install]   ⛔하스피 허락 받고"""
import collections, glob, hashlib, os, re, shutil, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import iso, gfx_minigame
from iso import Disc, ROMS
from cdrom_ecc import recalc_sector
from layout import layout, width
sys.stdout.reconfigure(encoding='utf-8')
BASE = 0x06080000; LIMIT = 0x06100000
FONT = 0x123BC; TAB = 0x3A000
# 문장부호 = 원본처럼 전각 칸 + 갈무리11 그림(하스피 11-30 «전각칸에 전각으로 ... 문장부호 전부»). 반각 → 전각 코드, 칸 그림은 갈무리.
#   뒤에 붙는 부호는 앞 글자 쪽(왼쪽 1px), 여는 부호는 뒤 글자 쪽(오른쪽), - 는 가운데, … 는 마침표 높이(하스피 «...은 밑으로»).
#   반각 ' " 는 IBM 확장 ＇＂(글꼴 표 밖) 대신 ‘’“” — 번갈아 열고 닫음.
PUNCT_FULL = {',': '，', '.': '．', '?': '？', '!': '！', '…': '…', '~': '～', ':': '：', ';': '；', '(': '（', ')': '）', '-': '－',
              '‘': '‘', '’': '’', '“': '“', '”': '”'}
PUNCT_OPEN = set('(‘“'); PUNCT_MID = set('-'); PUNCT_DY = {'…': 5}


def punct_glyphs():
    """전각 코드 → (갈무리 글자, dx, dy)"""
    out = {}
    for h, f in PUNCT_FULL.items():
        im = Image.new('L', (16, 16), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'; dr.text((0, 0), h, font=GAL, fill=255)
        xs = np.nonzero((np.array(im) > 0).any(0))[0]; x0, w = int(xs.min()), int(xs.max() - xs.min() + 1)
        L = 11 - w if h in PUNCT_OPEN else (12 - w) // 2 if h in PUNCT_MID else 1
        out[int.from_bytes(f.encode('cp932'), 'big')] = (h, L - x0, PUNCT_DY.get(h, 0))
    return out


CHAR_MAP = {'·': '・', '—': 'ー', '–': 'ー'}                   # SJIS 에 없는 꼴 → 원문 글자(하스피 번역 2026-11-30)


def is_han(ch): return '가' <= ch <= '힣' or 'ㄱ' <= ch <= 'ㅣ'   # 낱자모도 한자 칸에 구움(«ㅅ자 소드»)


def to_full_punct(t):
    t = t.replace('...', '…')
    for a, b in CHAR_MAP.items(): t = t.replace(a, b)
    o = []; dq = sq = False
    for ch in t:
        if ch == '"': ch = '”' if dq else '“'; dq = not dq
        elif ch == "'": ch = '’' if sq else '‘'; sq = not sq
        o.append(PUNCT_FULL.get(ch, ch))
    return ''.join(o)
POSTGAP = 150
F_DIR = r'F:\hospi\roms\ss roms\Tengai Makyou - Daiyon no Mokushiroku - The Apocalypse IV (Japan) (Disc %d)'
GAL = ImageFont.truetype(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf', 12)
TOK = re.compile(r'\{1B([0-9A-F]{2})\}|\{([0-9A-F]{2})\}|<([0-9A-F]{4})>|\\n')
PUNCT_SP = re.compile(r'([,.!?…~，．！？、。～：；）’”])((?:\{FF\})*)[ 　]+(?=[^ 　])')   # ★무조건(하스피 11-29 «부호 뒤 띄어쓰기 있으면 안 돼») — {FF} 사이도, 끝 채움 공백만 둠


class BuildError(Exception): pass


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''): h.update(c)
    return h.hexdigest()


# ---------- 입력 ----------
GL_EXCEPT = {'雷神': r'雷神波', '夢見': r'夢見[たてるれずま]', 'ボブ': r'ボブスレー', 'ペア': r'[ンワツスー]ペア|数字のペア'}    # 이름 아닌 낱말(꿈꾸다·봅슬레이·원 페어·스페어), 기술명 雷神波=뇌신파(하스피 11-30)


def gl_hit(src, jp):
    """원문에 용어 jp 가 «이름으로» 있는가(GL_EXCEPT 꼴 빼고)"""
    n = src.count(jp)
    if n and jp in GL_EXCEPT: n -= len(re.findall(GL_EXCEPT[jp], src))
    return n > 0


def load():
    S = {}
    for l in open(os.path.join(ROOT, 'work', 'extract', 'strings.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if not l: continue
        p = l.split('\t'); S[int(p[0])] = {'kind': p[1], 'nl': p[4], 't': p[6]}
    occ = collections.defaultdict(list)          # (장, 파일, 모듈) → [(id, 위치, 바이트, 포인터수, 하위참조)]
    for l in open(os.path.join(ROOT, 'work', 'extract', 'occurrences.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if not l: continue
        p = l.split('\t')
        occ[(p[1], p[2], int(p[3]))].append((int(p[0]), int(p[4], 16), int(p[5]), int(p[6]), p[7]))
    tr = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'work', 'tsv', 'tengai4_[0-9]*.tsv'))):
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            if not l: continue
            p = l.split('\t') + ['', '']
            i = int(p[0])
            if S[i]['t'] != p[1]: raise BuildError('%s id %d 원문이 추출과 다름' % (os.path.basename(f), i))
            if p[2].strip(): tr[i] = p[2]
    only = [a.split('=', 1)[1] for a in sys.argv if a.startswith('--tr-ids=')]          # 시험: 이 id 만 번역(나누어 찾기)
    if only:
        keep = {int(x) for x in only[0].split(',') if x}; tr = {i: t for i, t in tr.items() if i in keep}
        print('  ★시험: 번역 id %s 만' % sorted(tr))
    # 이름 표기 강제(work/glossary.tsv, 하스피 확정 2026-11-29): 원문에 이름이 있으면 번역에 그 한글 표기가 있어야 함
    gl = [l.split('\t')[:2] for l in open(os.path.join(ROOT, 'work', 'glossary.tsv'), encoding='utf-8').read().split('\n')[1:] if l.strip()]
    bad = ['id %d: 원문 «%s» → 번역에 «%s» 없음' % (i, jp, ko) for i, t in tr.items() for jp, ko in gl if t != '{00}' and gl_hit(S[i]['t'], jp) and ko not in t]   # {00} = 일부러 비운 줄
    if bad: raise BuildError('이름 표기 위반 %d줄 (work/glossary.tsv):\n' % len(bad) + '\n'.join(bad[:30]))
    return S, occ, tr


# ---------- 글꼴 ----------
def font_ok(krnl, code):
    return 0x8100 <= code <= 0x987E and struct.unpack_from('>H', krnl, TAB + 2 * (code - 0x8100))[0] >= 0x100


GLYPH_PIX = {'쓰': [(5, 1), (6, 1)]}     # han_inset 이 열을 빼며 지운 획 채움 — 쓰 ㅆ 왼쪽 아래(하스피 11-29, 미리보기 work/gfx/쓰_지금왼쪽_고침오른쪽.png)


def han_inset(a):
    """한글 잉크를 1~10열 안으로(세로 그대로)(하스피 11-29 «글자 테두리 좌우가 잘림» → «이젠 위아래가 잘림») — 전투 글씨 테두리가 12px 칸 밖으로 못 나가서
    가장자리에 닿은 획은 테두리가 잘리고 옆 글자와 붙음. 폭이 10 넘으면 지워도 모양이 덜 변하는 열 하나 빼고 1열에 놓음."""
    g = a[1:13, :12]; xs = np.nonzero(g.any(0))[0]; ys = np.nonzero(g.any(1))[0]
    if not len(xs): return a
    b = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    def cut(b):   # 지울 줄(행) 고르기: 지워도 안 변하는 줄(앞 줄과 같음) 우선 · 획이 사라지는 칸(위아래에 없는 잉크)·획이 붙는 칸(빈 줄 사이 위아래 잉크) 벌점
        def pen(r):
            p, c, n = b[r - 1], b[r], b[r + 1]
            return int((c & ~p & ~n).sum()) * 3 + int((~c & p & n).sum()) * 3 + int((c != p).sum())
        return min(range(1, b.shape[0] - 1), key=pen)
    while b.shape[1] > 10: b = np.delete(b, cut(b.T), 1)
    # 세로는 그대로 — 실기 화면에서 위아래 테두리는 칸 밖(줄 간격)까지 그려짐(11-29 확대 확인), 줄이면 «를·물» 뭉개짐
    out = np.zeros_like(a); y0 = 1 + ys.min(); out[y0:y0 + b.shape[0], 1:1 + b.shape[1]] = b
    return out


def glyph18(ch, dx=0, dy=0):
    im = Image.new('L', (16, 16), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'; dr.text((dx, dy), ch, font=GAL, fill=255)
    a = np.array(im) > 0
    if a[:, 12:].any() or a[0].any() or a[13:].any(): raise BuildError('갈무리11 «%s» 가 12×12 밖으로 나감' % ch)
    if is_han(ch): a = han_inset(a)
    for y, x in GLYPH_PIX.get(ch, ()): a[1 + y, x] = True          # 글자별 화소 손질(글자 안 행·열)
    return int(''.join('1' if a[y, x] else '0' for y in range(1, 13) for x in range(12)), 2).to_bytes(18, 'big')


def codes_of(t):
    out = set()
    for ch in TOK.sub('', t):
        if is_han(ch): continue
        try: b = ch.encode('cp932')
        except UnicodeEncodeError: continue
        if len(b) == 2: out.add(int.from_bytes(b, 'big'))
    return out


# 전투 명령 버튼(두 칸)의 이름 — 세 글자를 Galmuri11 Condensed 로 24px 에 그려 왼/오 반쪽 글자 2개(하스피 11-29 «이름 넘침 해결»)
# ★실제 버튼 = 전투 캐릭터 기록 +0 이름 포인터(0x0608CAD2) ← 파티 이름 표 0x34584(ids 67~77, 0x44D70·0x44D7C·0x44DA0 이 가리킴). 0x30A68 은 개발용 메뉴 사본이었음(11-29 실기 «적용 안 됨») — 이 표는 전투 메시지 이름에도 쓰일 수 있어 그땐 좁은 글자로 보임
SQUEEZE = {'라이진': '\ue000\ue001', '유메미': '\ue002\ue003', '세이야': '\ue004\ue005', '에이스': '\ue006\ue007'}
BTN_COPY = {('BATTLE.BIN', 0, 0x302FC): '라이진', ('BATTLE.BIN', 0, 0x30304): '유메미', ('BATTLE.BIN', 0, 0x3032C): '세이야',   # ★캐릭터 기록 이름 = 0x3B6C4 표 → 0x302FC 묶음(11-29 스테이트 확인)
            ('BATTLE.BIN', 0, 0x34584): '라이진', ('BATTLE.BIN', 0, 0x3459C): '유메미', ('BATTLE.BIN', 0, 0x345B4): '세이야', ('BATTLE.BIN', 0, 0x345A4): '에이스'}
GAL_COND = ImageFont.truetype(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Condensed.ttf', 12)


def squeeze_glyphs():
    out = {}
    for name, pua in SQUEEZE.items():
        im = Image.new('L', (40, 16), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'; dr.text((0, 0), name, font=GAL_COND, fill=255)
        a = np.array(im) > 0; w = int(np.nonzero(a.any(0))[0].max()) + 1
        if w > 24 or a[0].any() or a[13:].any(): raise BuildError('버튼 이름 «%s» 24×12 밖' % name)
        c = np.zeros((12, 24), bool); off = (24 - w) // 2; c[:, off:off + w] = a[1:13, :w]
        for h, ch in enumerate(pua):
            half = c[:, h * 12:h * 12 + 12]
            out[ch] = int(''.join('1' if half[y, x] else '0' for y in range(12) for x in range(12)), 2).to_bytes(18, 'big')
    return out


def assign(S, tr, krnl):
    han = sorted({c for t in tr.values() for c in to_full_punct(t) if is_han(c)} | {ch for _, _, _, ch in gfx_minigame.board_cells() if is_han(ch)}
                 | set(''.join(SQUEEZE.values())))
    keep = set()
    for i, t in tr.items(): keep |= codes_of(t)
    for i, s in S.items():
        if i not in tr and s['kind'] in ('포인터', '제자리'): keep |= codes_of(s['t'])      # 번역 안 한 문장 글자 칸 예약
    cand = [c for c in range(0x889F, 0x987F) if (c & 0xFF) >= 0x40 and (c & 0xFF) != 0x7F and (c & 0xFF) <= 0xFC and font_ok(krnl, c) and c not in keep]
    if len(cand) < len(han):
        raise BuildError('한글 %d자 > 쓸 수 있는 한자 칸 %d (예약 %d) — 번역 안 한 문장이 칸을 막음' % (len(han), len(cand), len(keep)))
    return {ch: cand[i] for i, ch in enumerate(han)}, len(cand), len(keep)


def patch_font(krnl, km):
    k = bytearray(krnl)
    for code, (ch, dx, dy) in punct_glyphs().items():                  # 원본 전각 ？！… 도 같은 칸을 쓰므로 번역 안 한 일본어 문장의 부호도 이 모양
        gi = struct.unpack_from('>H', k, TAB + 2 * (code - 0x8100))[0] - 0x100
        k[FONT + gi * 18:FONT + gi * 18 + 18] = glyph18(ch, dx, dy)
    sq = squeeze_glyphs()
    for ch, code in km.items():
        gi = struct.unpack_from('>H', k, TAB + 2 * (code - 0x8100))[0] - 0x100
        k[FONT + gi * 18:FONT + gi * 18 + 18] = sq[ch] if ch in sq else glyph18(ch)
    return bytes(k)


# 소지품 목록에 나오는 이름(장비·소모·중요 표) — work/review/item_name_ids.txt (2026-11-29)
ITEM_NAMES = {int(l.split('\t')[0]) for l in open(os.path.join(ROOT, 'work', 'review', 'item_name_ids.txt'), encoding='utf-8') if l[:1].isdigit()}


# ---------- 인코딩 ----------
def encode(t, km, voice, src):
    t = to_full_punct(t)                                         # 문장부호 전부 전각 칸(갈무리 그림)
    t = PUNCT_SP.sub(r'\1\2', t)
    out = bytearray(); i = 0
    while i < len(t):
        m = TOK.match(t, i)
        if m:
            if m.group(1): out += bytes([0x1B, int(m.group(1), 16)])
            elif m.group(2): out.append(int(m.group(2), 16))
            elif m.group(3): out += int(m.group(3), 16).to_bytes(2, 'big')
            else: out.append(0x0A if voice else 0x0D)
            i = m.end(); continue
        ch = t[i]; i += 1
        if ch in km: out += km[ch].to_bytes(2, 'big'); continue
        if ch == ' ': out.append(0x20); continue
        try: b = ch.encode('cp932')
        except UnicodeEncodeError: raise BuildError('인코딩 안 되는 글자 «%s»' % ch)
        out += b
    return bytes(out)


# ---------- 묶음·모듈 ----------
def read_pack(dn, fn):
    return open(os.path.join(ROOT, 'work', dn, fn), 'rb').read()


def pack_entries(b):
    ents = []
    for k in range(256):
        s, z = struct.unpack_from('>II', b, k * 8)
        if s == 0: break
        ents.append((s, z))
    return ents


def ptr_index(m):
    idx = collections.defaultdict(list)
    for a in (0, 2):
        k = (len(m) - a) // 4
        v = np.frombuffer(m[a:a + 4 * k], dtype='>u4').astype(np.int64)
        for j in np.nonzero((v >= BASE) & (v < BASE + len(m)))[0].tolist(): idx[int(v[j]) - BASE].append(a + 4 * j)
    pos = {p for ps in idx.values() for p in ps}            # 2바이트 간격으로 겹치는 후보 = 자료(06 0D 06 0D…) — 고치면 자료가 깨짐(AREA_04#14, 11-29)
    return {o: [p for p in ps if p - 2 not in pos and p + 2 not in pos] for o, ps in idx.items()}


def rebuild_module(m, items, newb, stat, where):
    """items = [(id, 위치, 바이트, 포인터수, 하위참조)], newb = id → 새 바이트(00 포함) | None(원문 그대로)"""
    m0 = bytes(m); m = bytearray(m); total = struct.unpack_from('>I', m, 16)[0]
    work = [(i, o, n, pc, sub) for i, o, n, pc, sub in items if newb.get(i) is not None]
    if not work: return bytes(m)
    over = []; tail = []                        # tail = (시작, 남는 길이)
    for i, o, n, pc, sub in items:              # 디버그 메뉴 이름(EVP·abdd123·? FLAG_) 자리 = 빈 공간(플레이어에게 안 보임)
        if i in DONOR and '--use-donor' in sys.argv: tail.append([o, n])   # ★기본 끔(11-29 프롤로그 건너뜀 의심: EVP 이벤트 이름이 실제로 쓰일 수 있음)
    gmove = any(i < 0 and len(newb[i]) > n for i, o, n, pc, sub in work) and all(pc for i, o, n, pc, sub in work if i < 0)
    for i, o, n, pc, sub in work:
        b = newb[i]
        if len(b) <= n and not (gmove and i < 0):        # 그림 덩어리 하나라도 넘치면 그림 전부 비우고 한 구역에 다시 담음
            m[o:o + n] = b + bytes(n - len(b)); stat['제자리'] += 1
            if n - len(b) > 0 and pc: tail.append([o + len(b), n - len(b)])
        else:
            if pc == 0: raise BuildError('%s 포인터 없는 문장 id %d 넘침 %d > %d' % (where, i, len(b), n))
            if sub: stat['하위참조 옮김'] += 1
            m[o:o + n] = bytes(n); over.append((i, o, b)); tail.append([o, n])
    if not over: return bytes(m)
    idx = ptr_index(m0)                          # ★원본 모듈 기준(덮어쓴 뒤 찾으면 겹침 판정이 달라짐, 11-30)
    regions = sorted((o, o + n) for i, o, n, pc, sub in items)

    def in_region(p):
        return any(a0 <= p < a1 or a0 < p + 4 <= a1 for a0, a1 in regions)

    def exact_ptrs(o):                           # 겹침 판정에 걸린 자기닮은 주소(0x060C060C 꼴) — 그 문장 시작 주소와 정확히 같은 값, 문장 영역 밖
        v = struct.pack('>I', BASE + o); out = []; k = m0.find(v)
        while k >= 0:
            if k % 2 == 0 and not in_region(k): out.append(k)
            k = m0.find(v, k + 1)
        return out
    tail.sort(); merged = []                    # 붙어 있는 빈 조각 합치기(이름판 덩어리 연속 — 쪼개지면 큰 판이 못 들어감, 11-29)
    for t in tail:
        if merged and merged[-1][0] + merged[-1][1] == t[0]: merged[-1][1] += t[1]
        else: merged.append(list(t))
    tail = merged
    pool = bytearray(); moves = []; placed = {}
    tail.sort(key=lambda x: x[1])
    for i, o, b in sorted(over, key=lambda x: -len(x[2])):
        if b in placed: moves.append((o, placed[b])); stat['같은 번역 공유'] += 1; continue   # 같은 바이트는 한 번만(풀 절약, 11-30)
        dst = None
        for tl in tail:
            if tl[1] >= len(b): dst = tl[0]; tl[0] += len(b); tl[1] -= len(b); break
        if dst is None:
            dst = ('P', len(pool)); pool += b; stat['풀'] += 1
        else:
            m[dst:dst + len(b)] = b; stat['꼬리'] += 1
        moves.append((o, dst)); placed[b] = dst
        tail.sort(key=lambda x: x[1])
    # ★풀 문장은 먼저 커널 글꼴의 «안 쓰는 한자 칸»(상주 RAM)에 — 같은 바이트는 모든 모듈이 한 자리 공유(11-30).
    #   모듈 뒤 풀은 BSS 만큼 0 을 파일에 채워야 해서 디스크가 100MB 넘게 커지고 0x06100000 을 넘는 모듈도 생김.
    xp = {}; rest = bytearray(); remap = {}
    if pool and XPOOL['runs'] is not None:
        seen = set()
        for i, o, b in over:
            d = placed.get(b)
            if not isinstance(d, tuple) or d[1] in seen: continue
            seen.add(d[1])
            a = XPOOL['index'].get(b)
            if a is None:
                run = min((r for r in XPOOL['runs'] if r[1] >= len(b)), key=lambda r: r[1], default=None)
                if run is not None:
                    a = run[0]; XPOOL['data'].append((a, b)); XPOOL['index'][b] = a; run[0] += len(b); run[1] -= len(b)
            if a is not None: xp[d[1]] = a; stat['커널 여분 풀 문장'] += 1
            else: remap[d[1]] = len(rest); rest += b
        pool = rest
    else: remap = None
    def addr(d):
        if isinstance(d, tuple):
            if d[1] in xp: return xp[d[1]]
            return BASE + total + (remap[d[1]] if remap is not None else d[1])
        return BASE + d
    old_ptr = {o: list(idx.get(o, [])) or exact_ptrs(o) for o, d in moves}
    for o, dst in moves:
        if not old_ptr[o]: raise BuildError('%s 위치 %X 를 가리키는 포인터가 없어짐' % (where, o))
        for p in old_ptr[o]: struct.pack_into('>I', m, p, addr(dst))
    if pool:
        stat['풀 모듈'] += 1
        fsz = len(m); m = m + bytes(total - fsz) + pool
        nt = (len(m) + 15) & ~15
        if BASE + nt > LIMIT: raise BuildError('%s 모듈이 0x06100000 넘침(%X)' % (where, BASE + nt))
        struct.pack_into('>I', m, 0, len(m)); struct.pack_into('>I', m, 16, nt)
        stat['풀 늘어난 바이트'] += total - fsz + len(pool)
    return bytes(m)


WIDE_CELL_OFF = ()   # 입력판 넓은 칸 판정 끄기 자리 (0x06081D0E, 0x0608208E, 0x06082108, 0x0608221A, 0x06082262, 0x060822F6, 0x06082402, 0x06082666) — 실기 판정 못 해 되돌림, 넓은 칸은 비움(11-29)
FIXCOPY_GROW = {987: 10}   # «真実の書» 세이브 화면: 스택 버퍼 +0x98 9바이트 뒤 +0xA1~A3 정렬 빈칸(다음 버퍼 +0xA4) → 10 까지 안전(11-29 확인)


def grow_fixcopy(m, nm, o, n, newn, stat):
    """원본 m 에서 문자열(o, 길이 n) 주소를 읽는 MOV.L @(d,PC) 뒤 JSR 지연 슬롯 MOV #n,R0 → #newn"""
    nm = bytearray(nm); a = 0x06080000 + o; hit = 0
    for pc in range(0, len(m) - 1, 2):
        w = struct.unpack_from('>H', m, pc)[0]
        if w >> 12 != 0xD: continue
        ea = ((pc + 4) & ~3) + (w & 0xFF) * 4
        if ea + 4 > len(m) or struct.unpack_from('>I', m, ea)[0] != a: continue
        for q in range(pc + 2, pc + 14, 2):
            if struct.unpack_from('>H', m, q)[0] & 0xF0FF == 0x400B:
                if struct.unpack_from('>H', m, q + 2)[0] == 0xE000 | n:
                    struct.pack_into('>H', nm, q + 2, 0xE000 | newn); hit += 1
                break
    stat['고정 복사 늘림'] += hit
    return bytes(nm)


def rebuild_pack(b, newmods):
    """원본 배치를 그대로 두고 바뀐 모듈만 고친다(2026-11-30 프롤로그 건너뜀 원인).
    예전 방식(앞에서부터 다시 깔기)은 표에 없는 섹터(PROGRAM 28·29 사이 1섹터)·파일 꼬리 섹터·모듈 뒤 채움 바이트를 지워
    한 줄만 번역해도 새 게임 프롤로그(검은 화면 음성·숨바꼭질)가 건너뛰어졌다.
    원래 섹터 안에 들어가면 제자리(남는 채움 바이트는 원본 유지), 넘치면 파일 끝에 붙이고 표의 (LBA, 크기)만 고친다."""
    ents = pack_entries(b)
    if not newmods: return b
    out = bytearray(b); out += bytes((-len(out)) % 2048)
    for k in sorted(newmods):
        d = newmods[k]; s, z = ents[k]
        if sum(1 for e in ents if e[0] == s) > 1: raise BuildError('묶음 %d번 모듈이 다른 표 칸과 섹터를 공유 — 제자리 쓰기 불가' % k)
        cap = (z + 2047) // 2048 * 2048
        if len(d) <= cap:
            o = s * 2048
            out[o:o + len(d)] = d
            if len(d) < z: out[o + len(d):o + z] = bytes(z - len(d))      # 줄어든 만큼 옛 모듈 바이트만 지움(채움 자리는 원본)
            struct.pack_into('>II', out, k * 8, s, len(d))
        else:
            s2 = len(out) // 2048
            out[s * 2048:s * 2048 + z] = bytes(z)        # 옛 자리 모듈 바이트만 지움(옛 원본 그림이 «사본»으로 잡히지 않게) — 채움 자리는 원본
            out += d + bytes((-len(d)) % 2048)
            struct.pack_into('>II', out, k * 8, s2, len(d))
    return bytes(out)


DONOR = set()
XPOOL = {'runs': None, 'data': [], 'index': {}}           # 커널 글꼴 빈 한자 칸 여분 풀: runs = [[RAM 주소, 남은 바이트]], data = [(RAM 주소, 바이트)]


def xpool_runs(S, tr, krnl, km):
    """한글 배정 뒤 «어떤 문장도 안 쓰는» 1수준 한자 칸 중 그림 번호가 이어진 구간 → [[RAM 주소, 바이트]]"""
    keep = set()
    for i, t in tr.items(): keep |= codes_of(t)
    for i, s in S.items():
        if i not in tr and s['kind'] in ('포인터', '제자리'): keep |= codes_of(s['t'])
    used = set(km.values()) | set(punct_glyphs())
    free = [c for c in range(0x889F, 0x987F) if (c & 0xFF) >= 0x40 and (c & 0xFF) != 0x7F and (c & 0xFF) <= 0xFC
            and font_ok(krnl, c) and c not in keep and c not in used]
    gis = sorted(struct.unpack_from('>H', krnl, TAB + 2 * (c - 0x8100))[0] - 0x100 for c in free)
    runs = []; s0 = None; prev = None
    for g in gis + [None]:
        if g is not None and prev is not None and g == prev + 1: prev = g; continue
        if s0 is not None and prev - s0 + 1 >= 3: runs.append([0x06010000 + FONT + s0 * 18, (prev - s0 + 1) * 18])
        s0 = prev = g
    return runs

GFX = {}
BSUB = {}
OWNER_PAT = bytes.fromhex('d071e30fd1712e39'); OWNER_SQ = {}
OWNER_IDX = {0: '라이진', 1: '유메미', 6: '세이야'}                  # 이름표 칸 번호 → 압축 이름
OWNER_JP = {0: '雷神'.encode('cp932') + b'\0', 1: '夢見'.encode('cp932') + b'\0', 6: '星夜'.encode('cp932') + b'\0'}
# 커널 테두리 루틴 0x0601E7E8 가로 번짐 반복문(16 명령, 같은 길이): v = out[r]|g[r] 로 번지게, out[r] = (v|v<<1|v>>1) & ~g[r]
OUTLINE_FIX = (0x0601E7E8, '61616DDD62D3420063D34321223B212B261135E26371633762612239 8FEA2621'.replace(' ', ''),
               '61712D1B6DDD61D362D3420063D34321223B212B637163372139 35E28FEA2611'.replace(' ', ''))
NO_GFX = '--no-gfx' in sys.argv
DONOR_RE = re.compile(r'^(EVP |[a-z]{3,4}[0-9]{3} |\? )')


def build(stress=False):
    S, occ, tr = load()
    DONOR.clear(); DONOR.update(i for i, s in S.items() if s['kind'] == '디버그' and DONOR_RE.match(s['t']))
    krnl = open(os.path.join(ROOT, 'work', 'disc1', '0KRNL.BIN'), 'rb').read()
    if stress:
        tr = {}
        for i, s in S.items():
            if s['kind'] not in ('포인터', '제자리'): continue
            u = TOK.sub('', s['t'])
            body = ''.join(chr(0xAC00 + (ord(c) * 7) % 2350) for c in u) + '가' * int(len(u) * float(os.environ.get('STRESS', '0.2')))
            toks = ''.join(m.group(0) for m in TOK.finditer(s['t']))
            tr[i] = (body + toks) if s['kind'] == '포인터' else body[:max(1, len(u))]
    km, ncand, nkeep = assign(S, tr, krnl)
    XPOOL['runs'] = xpool_runs(S, tr, krnl, km); XPOOL['data'] = []; XPOOL['index'] = {}
    BSUB.clear()
    if not stress and '--no-battlesub' not in sys.argv:                    # 전투 음성 188~190 자막 훅(tools/battlesub.py) — 스텁·문장은 커널 여분 풀 맨 큰 구간 앞(4 정렬)
        import battlesub
        run = max(XPOOL['runs'], key=lambda r: r[1]); a0 = (run[0] + 3) & ~3
        blob, sa = battlesub.make(a0, lambda x: encode(x, km, True, ''))
        if a0 + len(blob) > run[0] + run[1]: raise BuildError('전투 자막 훅 %d B 가 여분 풀 구간에 안 들어감' % len(blob))
        XPOOL['data'].append((a0, blob)); run[1] -= a0 + len(blob) - run[0]; run[0] = a0 + len(blob)
        BSUB['stub'] = sa; print('  전투 음성 자막 훅: 스텁 @%#x (%d B)' % (sa, len(blob)))
        run = max(XPOOL['runs'], key=lambda r: r[1]); a0 = (run[0] + 3) & ~3          # 전투 메시지 이름: 압축(버튼용) → 보통 이름(docs §29)
        blob, sa = battlesub.make_namefix(a0, lambda x: encode(x, km, False, ''), SQUEEZE, km)
        if a0 + len(blob) > run[0] + run[1]: raise BuildError('전투 이름 훅 %d B 가 여분 풀 구간에 안 들어감' % len(blob))
        XPOOL['data'].append((a0, blob)); run[1] -= a0 + len(blob) - run[0]; run[0] = a0 + len(blob)
        BSUB['namefix'] = sa; print('  전투 메시지 이름 훅: 스텁 @%#x (%d B)' % (sa, len(blob)))
    if not stress:                                                         # 장비 목록 «아이템+장비한 사람» 이름표(원작 2칸) — 3칸 이름은 압축 글자 2칸으로(하스피 11-29 «넘쳐», 택 1)
        run = max(XPOOL['runs'], key=lambda r: r[1]); a0 = run[0]; blob = b''; OWNER_SQ.clear()
        for q, nm_ in OWNER_IDX.items():
            OWNER_SQ[q] = a0 + len(blob); blob += encode(SQUEEZE[nm_], km, False, '') + b'\0'
        XPOOL['data'].append((a0, blob)); run[0] += len(blob); run[1] -= len(blob)
    print('번역 %d줄 · 한글 %d자 · 쓸 수 있는 한자 칸 %d (예약 %d)' % (len(tr), len(km), ncand, nkeep))
    newb = {}; errs = []; lay = []
    for i, t in tr.items():
        s = S[i]
        try:
            t = layout(t, s['t'], s['nl'] == '0A', lay, errs, i)
            if i in ITEM_NAMES and "--no-itemname" not in sys.argv:                  # 소지품 목록 0x060BA45C: 이름을 2바이트씩 6칸(12B) 복사·모자란 칸 8140(12px) 채움 + x%02d, 지우개 = 8140×8(96px).
                # 반각(0x20·영숫자 8px)이 섞이면 칸 수가 어긋나 x01 이 지우개 밖으로 → 이름은 전각만(띄어쓰기 8140, 영숫자 전각)·6칸 이하 (빌드 25, 하스피 «반칸남음»)
                t = ''.join('　' if c == ' ' else chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else c for c in t)
                if len(t) > 6: raise BuildError('소지품 이름 %d칸 > 6칸 — 목록에서 잘림' % len(t))
            if 528 <= i <= 681 and '\n' not in s['t'] and '{' not in s['t']:   # 마법·오의·합체기 설명 칸 = 원문 16칸 192px(전각·한글 12, 반각 8) — 하스피 «넘침» 11-29
                def wpx(x): x = TOK.sub('', PUNCT_SP.sub(r'\1\2', to_full_punct(x))); return sum(8 if ord(c) < 0x80 or 0xFF61 <= ord(c) <= 0xFF9F else 12 for c in x)
                if wpx(s['t']) <= 192 < wpx(t): raise BuildError('설명 칸 %dpx > 192px' % wpx(t))
            e_ = encode(t, km, s['nl'] == '0A', s['t'])
            if i in ITEM_NAMES and "--no-itemname" not in sys.argv and len(e_) != 2 * len(t): raise BuildError('소지품 이름에 반각 바이트 %r' % e_)
            newb[i] = e_ + b'\0'
        except BuildError as e: errs.append('id %d: %s' % (i, e))
    cdir = os.path.join(ROOT, 'work', 'check'); os.makedirs(cdir, exist_ok=True)
    with open(os.path.join(cdir, '자동줄바꿈.tsv'), 'w', encoding='utf-8') as f:
        f.write('id\t종류\t내용\t결과\n')
        for r in lay: f.write('%d\t%s\t%s\t%s\n' % r)
    if lay: print('줄 배치: 자동 줄바꿈 %d · 경고 %d → work/check/자동줄바꿈.tsv' % (sum(1 for r in lay if r[1] == '자동 줄바꿈'), sum(1 for r in lay if r[1] != '자동 줄바꿈')))
    if errs and stress: print('줄 폭 오류 %d (가짜 번역 — 띄어쓰기 없음)' % len(errs)); errs = []
    if errs: raise BuildError('\n'.join(errs[:30]) + ('\n… 외 %d' % (len(errs) - 30) if len(errs) > 30 else ''))
    if '--font-only' in sys.argv: newb = {}; print('  ★시험: 글꼴만(문장 안 씀)')
    GFX.clear()
    if not NO_GFX:
        import gfx_build
        for n, (orig, new, tag) in enumerate(gfx_build.blobs()):
            GFX[-1 - n] = (orig, new, tag); newb[-1 - n] = new
        print('그림 글자 %d개(이름판·공방속)' % len(GFX))
    stat = collections.Counter(); outfiles = {1: {}, 2: {}}; merr = []
    groups = collections.defaultdict(dict)
    for (dn, fn, k), items in occ.items(): groups[(dn, fn)][k] = items
    for (dn, fn), mods in sorted(groups.items()):
        b = read_pack(dn, fn); ents = pack_entries(b); newmods = {}
        for k in range(len(ents)):
            items = list(mods.get(k, []))
            for n_, (i, o, n, pc, sub) in enumerate(items):             # 전투 버튼 이름 사본만 압축 글자(BTN_COPY)
                nm_ = BTN_COPY.get((fn, k, o))
                if nm_:
                    bid = 900000 + o; newb[bid] = encode(SQUEEZE[nm_], km, False, '') + b'\0'
                    if len(newb[bid]) > n: raise BuildError('버튼 이름 %s 넘침' % nm_)
                    items[n_] = (bid, o, n, pc, sub); stat['버튼 이름 압축'] += 1
            s, z = ents[k]; m = b[s * 2048:s * 2048 + z]
            if m[20:24] != b'PRG0': continue
            if GFX:                                                   # 그림 글자 RLE 덩어리(모든 사본)
                pidx = None
                for gid, (orig, new, tag) in GFX.items():
                    i = m.find(orig)
                    while i >= 0:
                        if pidx is None: pidx = ptr_index(m)
                        if pidx.get(i): items.append((gid, i, len(orig), len(pidx[i]), '')); stat['그림 사본'] += 1
                        else: stat['그림 사본(포인터 없음, 둠)'] += 1
                        i = m.find(orig, i + 1)
            if not items: continue
            try: nm = rebuild_module(m, items, newb, stat, '%s %s#%d' % (dn, fn, k))
            except BuildError as e:
                merr.append(str(e)); continue
            for i, o, n, pc, sub in items:                               # 고정 길이 복사(MOV #n,R0) 늘리기 — tools/fixcopy_check.py
                if i in FIXCOPY_GROW: nm = grow_fixcopy(m, nm, o, n, FIXCOPY_GROW[i], stat)
            if (dn, fn, k) == ('disc1', 'AREA_01.BIN', 0) and not NO_GFX and '--no-voicesub' not in sys.argv:     # 오프닝 0번 음성 자막 훅(tools/voicesub.py)
                import voicesub
                nm, sa, ca, ls, lc = voicesub.patch(nm)
                print('  오프닝 자막 훅: .spr @%#x (%d B) · 스텁 @%#x (%d B)' % (sa, ls, ca, lc))
            if fn == 'BATTLE.BIN' and k == 0 and BSUB:                     # 전투 음성 188~190 자막 훅 리터럴
                import battlesub
                try: nm = battlesub.patch_namefix(battlesub.patch(nm, BSUB['stub']), BSUB['namefix']); stat['전투 음성 자막 훅'] += 1
                except ValueError as e: raise BuildError('%s %s' % (dn, e))
            if OWNER_SQ and m.count(OWNER_PAT) == 1:                       # 장비 목록 이름표 포인터(표 = 코드 0x…D071 리터럴)
                nm = bytearray(nm); a = 0x06080000 + nm.find(OWNER_PAT); tab = struct.unpack_from('>I', nm, (a & ~3) + 4 + 0x71 * 4 - 0x06080000)[0]
                for q, ad in OWNER_SQ.items():
                    op = struct.unpack_from('>I', m, tab - 0x06080000 + 4 * q)[0]
                    if m[op - 0x06080000:op - 0x06080000 + 5] != OWNER_JP[q]: raise BuildError('%s %s#%d 이름표 %d 원문 다름' % (dn, fn, k, q))
                    struct.pack_into('>I', nm, tab - 0x06080000 + 4 * q, ad)
                nm = bytes(nm); stat['장비 목록 이름표'] += 1
            if fn == 'SUBGAME.BIN' and k == 4 and not NO_GFX:              # 입력판 칸 표 112×7B → 한글 코드(gfx_minigame.board_cells 순서)
                nm = bytearray(nm); T = 0xA6DE
                if nm[T + 7:T + 9] != bytes.fromhex('82a2') or nm[T + 784:T + 786] != bytes.fromhex('ffff'): raise BuildError('%s SUBGAME#4 입력판 표 자리 다름' % dn)
                for j, (_, _, _, ch) in enumerate(gfx_minigame.board_cells()):
                    nm[T + 7 * j:T + 7 * j + 7] = struct.pack('>H', 0x8140 if ch == gfx_minigame.BLANK else km[ch]) + bytes(5)
                for a in WIDE_CELL_OFF:                                    # 넓은 칸(두 글자 입력) 판정 «열 ≥ 10» → «열 ≥ 112»(없음) — 커서 그리기 0x060810DA 는 둠
                    o = a - 0x06080000
                    if nm[o:o + 2] != bytes.fromhex('e20a'): raise BuildError('%s SUBGAME#4 넓은 칸 판정 자리 %#x 다름' % (dn, a))
                    nm[o:o + 2] = bytes.fromhex('e270'); stat['넓은 칸 판정 끔'] += 1
                nm = bytes(nm); stat['입력판 표'] += 1
            if nm != m: newmods[k] = nm
        nb = rebuild_pack(b, newmods)
        if nb != b: outfiles[int(dn[-1])][fn] = nb
    if merr:
        print('모듈 오류 %d:' % len(merr)); [print('  ' + e) for e in merr[:20]]
        if not stress: raise BuildError('모듈 오류 %d건' % len(merr))
    if not NO_GFX:                                                # 모듈 RLE 밖 그림(오프닝 지명·都来) — 같은 길이 제자리, 사본 수 검산
        import gfx_extra
        for orig, new, tag, want in gfx_extra.blobs():
            assert len(orig) == len(new)
            got = 0
            for n in (1, 2):
                dn = 'disc%d' % n
                for fn in sorted(os.listdir(os.path.join(ROOT, 'work', dn))):
                    if not (fn.startswith('AREA_') or fn == 'ENGISPR.MDT'): continue
                    b = outfiles[n].get(fn) or read_pack(dn, fn); i = b.find(orig)
                    if i < 0: continue
                    b = bytearray(b)
                    while i >= 0:
                        b[i:i + len(orig)] = new; got += 1; i = b.find(orig, i + len(orig))
                    outfiles[n][fn] = bytes(b)
            if got != want: raise BuildError('그림 %s: 사본 %d곳 (기대 %d) — 원본 바이트가 문장 쓰기에 깨졌거나 사본이 바뀜' % (tag, got, want))
            stat['추가 그림'] += got
        print('  추가 그림(오프닝 지명·都来) %d곳 제자리' % stat['추가 그림'])
        import gfx_vplate                                         # 프로필 세로 이름판(STATKAO.BIN, 자리 길이 그대로 제자리)
        sk, nk = gfx_vplate.new_file()
        for n in (1, 2):
            assert read_pack('disc%d' % n, 'STATKAO.BIN') == sk
            outfiles[n]['STATKAO.BIN'] = nk
        print('  세로 이름판 10곳(STATKAO.BIN, 크기 그대로)')
        pass                                                      # gfx_minigame 은 맨 위에서 가져옴
        for fn, fnc in (('TAKARA.BPC', gfx_minigame.takara_file), ('FACE.BPC', lambda: gfx_minigame.face_file()[:2])):
            ob, nb = fnc()
            for n in (1, 2):
                assert read_pack('disc%d' % n, fn) == ob, '%d장 %s 다름' % (n, fn)
                outfiles[n][fn] = nb
            print('  %s %#x → %#x' % (fn, len(ob), len(nb)))
        if '--no-title' not in sys.argv:                          # 타이틀 로고(하스피 그림, TITLEFNT.BIN 두 장 같음)
            import gfx_title
            t, nf, ncell, _ = gfx_title.make()
            for n in (1, 2):
                assert read_pack('disc%d' % n, 'TITLEFNT.BIN') == t
                outfiles[n]['TITLEFNT.BIN'] = nf
            for n in (1, 2):                                      # 그림 조각 seek 위치 상수(모듈 안) 고치기
                pb = bytearray(outfiles[n].get('PROGRAM.BIN') or read_pack('disc%d' % n, 'PROGRAM.BIN'))
                for k, off in gfx_title.SEEK_SITES:
                    s_, z_ = struct.unpack_from('>II', pb, k * 8); a = s_ * 2048 + off
                    assert pb[s_ * 2048 + 20:s_ * 2048 + 24] == b'PRG0' and b'TITLEFNT.BIN' in pb[s_ * 2048:s_ * 2048 + z_]
                    if struct.unpack_from('>I', pb, a)[0] != 0xB6A: raise BuildError('%d장 PROGRAM #%d seek 상수가 0xB6A 아님' % (n, k))
                    struct.pack_into('>I', pb, a, gfx_title.CELLS_OFF)
                outfiles[n]['PROGRAM.BIN'] = bytes(pb)
            print('  타이틀 로고: 칸 %d · TITLEFNT %#x → %#x · 칸 seek 0xB6A → %#x (PROGRAM #39·#47)' % (ncell, len(t), len(nf), gfx_title.CELLS_OFF))
    if km:
        kp = bytearray(patch_font(krnl, km))
        for a, b in XPOOL['data']: kp[a - 0x06010000:a - 0x06010000 + len(b)] = b      # 여분 풀 문장(빈 한자 칸 그림 자리)
        if XPOOL['data']: print('  커널 여분 풀(빈 한자 칸): 문장 %d · %d B' % (len(XPOOL['data']), sum(len(b) for a, b in XPOOL['data'])))
        if '--no-outline-fix' not in sys.argv:          # 테두리 글씨: 원래는 (윗줄|아랫줄)만 좌우로 번지게 해 가로획 끝 좌우 테두리가 빠짐 → 글자 줄도 넣음(docs §28, 하스피 11-29)
            o = OUTLINE_FIX[0] - 0x06010000; old, new = (bytes.fromhex(x) for x in OUTLINE_FIX[1:])
            if kp[o:o + len(old)] != old: raise BuildError('0KRNL 테두리 루틴 %#x 자리 다름' % OUTLINE_FIX[0])
            kp[o:o + len(new)] = new; print('  테두리 글씨 루틴 고침 @%#x (%d B)' % (OUTLINE_FIX[0], len(new)))
        kp = bytes(kp)
        outfiles[1]['0KRNL.BIN'] = kp; outfiles[2]['0KRNL.BIN'] = kp
        assert open(os.path.join(ROOT, 'work', 'disc2', '0KRNL.BIN'), 'rb').read() == krnl, '2장 0KRNL 이 1장과 다름'
    print('문장 쓰기: 제자리 %d · 꼬리로 옮김 %d · 풀 %d (풀 쓴 모듈 %d, 늘어난 %d B) · 하위참조 문장 옮김 %d'
          % (stat['제자리'], stat['꼬리'], stat['풀'], stat['풀 모듈'], stat['풀 늘어난 바이트'], stat['하위참조 옮김']))
    for n in (1, 2):
        grow = sum(max(0, len(v) - len(read_pack('disc%d' % n, f))) for f, v in outfiles[n].items())
        print('  %d장: 바뀐 파일 %d · 커진 바이트 %d' % (n, len(outfiles[n]), grow))
    print('  그림 사본 %d곳 (포인터 없어 둔 곳 %d)' % (stat['그림 사본'], stat['그림 사본(포인터 없음, 둠)']))
    print('  고정 길이 복사 늘림 %d곳 (FIXCOPY_GROW) · 입력판 표 %d곳 · 버튼 이름 압축 %d곳 · 넓은 칸 판정 끔 %d곳 · 전투 음성 자막 훅 %d곳 · 장비 목록 이름표 %d곳' % (stat['고정 복사 늘림'], stat['입력판 표'], stat['버튼 이름 압축'], stat['넓은 칸 판정 끔'], stat['전투 음성 자막 훅'], stat['장비 목록 이름표']))
    if not tr and NO_GFX:
        assert not any(outfiles.values()), '번역 0줄인데 바뀐 파일이 있음'
        print('  되돌림 검산: 번역 0줄 → 결과 = 원본 ✅')
    return outfiles


# ---------- 디스크 ----------
def bcd(x): return (x // 10) << 4 | (x % 10)


def mode1_sector(lba, data):
    mm = lba + 150; hdr = bytes([bcd(mm // 4500), bcd(mm // 75 % 60), bcd(mm % 75), 1])
    return recalc_sector(b'\x00' + b'\xff' * 10 + b'\x00' + hdr + data + bytes(288))


def write_disc(n, newfiles):
    D = Disc(n); out_dir = os.path.join(ROOT, 'dist', 'build', 'disc%d' % n); os.makedirs(out_dir, exist_ok=True)
    src_dir = os.path.dirname(ROMS[n]); t1 = os.path.join(out_dir, os.path.basename(ROMS[n]))
    for f in os.listdir(src_dir):
        if f != os.path.basename(ROMS[n]): shutil.copyfile(os.path.join(src_dir, f), os.path.join(out_dir, f))
    files = {p.strip('/'): (l, s) for p, l, s in D.files}
    nsec = os.path.getsize(ROMS[n]) // 2352
    base = max(l + (s + 2047) // 2048 for l, s in files.values() if l < nsec)
    assert nsec - base == POSTGAP and D.sec(base, POSTGAP) == bytes(POSTGAP * 2048)
    move = sorted(f for f, nb in newfiles.items() if (len(nb) + 2047) // 2048 > (files[f][1] + 2047) // 2048)
    slot = {}; at = base
    for nm in move:
        k = ((len(newfiles[nm]) + 2047) // 2048 + 255) & ~255; slot[nm] = (at, k); at += k   # 256섹터 단위(작은 변화엔 같은 LBA)
    total = at - base
    with open(ROMS[n], 'rb') as src, open(t1, 'wb') as fh:
        left = base * 2352
        while left:
            c = src.read(min(left, 1 << 24)); fh.write(c); left -= len(c)
        for lba in range(base, base + total + POSTGAP): fh.write(mode1_sector(lba, bytes(2048)))
    dirty = set()

    def put(fh, lba, data):
        for i in range(0, len(data), 2048):
            fh.seek((lba + i // 2048) * 2352); sec = bytearray(fh.read(2352)); assert sec[15] == 1
            new = data[i:i + 2048].ljust(2048, b'\0')
            if sec[16:2064] == new: continue
            sec[16:2064] = new; fh.seek((lba + i // 2048) * 2352); fh.write(recalc_sector(bytes(sec))); dirty.add(lba + i // 2048)

    def dirrec(fh, name, lba=None, size=None):
        rl, ro = D.record(name); fh.seek(rl * 2352); sec = bytearray(fh.read(2352))
        if lba is not None: struct.pack_into('<I', sec, 16 + ro + 2, lba); struct.pack_into('>I', sec, 16 + ro + 6, lba)
        if size is not None: struct.pack_into('<I', sec, 16 + ro + 10, size); struct.pack_into('>I', sec, 16 + ro + 14, size)
        fh.seek(rl * 2352); fh.write(recalc_sector(bytes(sec))); dirty.add(rl)
    with open(t1, 'r+b') as fh:
        for name, nb in newfiles.items():
            lba, size = files[name]
            if name in slot:
                put(fh, slot[name][0], nb); dirrec(fh, name, slot[name][0], len(nb))
            else:
                cap = (size + 2047) // 2048 * 2048; old = D.sec(lba, cap // 2048); full = nb + bytes(cap - len(nb))
                for i in range(0, cap, 2048):
                    if full[i:i + 2048] != old[i:i + 2048]: put(fh, lba + i // 2048, full[i:i + 2048])
                if len(nb) != size: dirrec(fh, name, None, len(nb))
        if total:
            cl, cs = files['DUMMY.DA']; dirrec(fh, 'DUMMY.DA', cl + total, None)
            fh.seek(16 * 2352); pvd = bytearray(fh.read(2352)); vs = struct.unpack_from('<I', pvd, 16 + 80)[0]
            struct.pack_into('<I', pvd, 16 + 80, vs + total); struct.pack_into('>I', pvd, 16 + 84, vs + total)
            fh.seek(16 * 2352); fh.write(recalc_sector(bytes(pvd))); dirty.add(16)
    keep = iso.ROMS[n]; iso.ROMS[n] = t1
    try:
        D2 = Disc(n)
        for nm, nb in newfiles.items():
            if D2.read('/' + nm) != nb: raise BuildError('%d장 %s 다시 읽기 검산 실패' % (n, nm))
    finally: iso.ROMS[n] = keep
    print('  %d장: 옮긴 파일 %d(+%d 섹터) · 바뀐 섹터 %d · 트랙 01 md5 %s' % (n, len(move), total, len(dirty), md5(t1)))
    return t1


if __name__ == '__main__':
    try:
        out = build(stress='--stress' in sys.argv)
        if '--write' in sys.argv and '--stress' not in sys.argv:
            for n in (1, 2):
                if not out[n]: continue
                t1 = write_disc(n, out[n])
                if '--install' in sys.argv:
                    dst = os.path.join(F_DIR % n, os.path.basename(t1)); assert os.path.exists(dst), dst
                    shutil.copyfile(t1, dst); print('  설치 %d장: %s' % (n, md5(dst)))
    except BuildError as e:
        print('빌드 중단:\n' + str(e)); sys.exit(1)
