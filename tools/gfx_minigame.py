# -*- coding: utf-8 -*-
r"""미니게임 그림 글자(.BPC) 한글화 (2026-11-29)
BPC = u32 개수 + u32 위치 표 + Gage BPE 덩어리. 규약 = 풀린 블록 ≤2048 · 큰 덩어리 끝 종료 블록(fe7ffeff0000) — 원본 그대로 따라 함.
모듈(SUBGAME #3·#7·#4)에 파일 안 위치 상수 없음(머리 크기만) → 위치 표만 다시 씀. 새 파일은 원본 크기 이하 목표.
TAKARA(복권): 特等→특등, 等→등(×5), あと→남은, 回→회. 지운 자리 = 둘레 실제 화소에서 번지기, 글자 = 원본 글자색↔바탕 명암(판에 쓰인 색만).
  python tools/gfx_minigame.py → work/gfx/bpc/미리보기_TAKARA.png (원본 | 한글, 3배)"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bpe
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothicExtraBold.ttf'
TERM = bytes.fromhex('fe7ffeff0000')


def read_bpc(name, disc=1):
    b = open(os.path.join(ROOT, 'work', 'disc%d' % disc, name + '.BPC'), 'rb').read(); n = struct.unpack_from('>I', b, 0)[0]
    offs = [struct.unpack_from('>I', b, 4 + 4 * i)[0] for i in range(n)] + [len(b)]
    return b, [b[offs[i]:offs[i + 1]] for i in range(n)]


def write_bpc(parts):
    n = len(parts); head = 4 + 4 * n; out = bytearray(struct.pack('>I', n)); o = head
    for p in parts: out += struct.pack('>I', o); o += len(p)
    for p in parts: out += p
    return bytes(out)


def split_blocks(d):
    """BPE 스트림 → [(블록 바이트, 풀린 길이)] (종료 블록 포함)"""
    p = 0; out = []
    while p < len(d):
        st = p; left = list(range(256)); right = [0] * 256; c = 0; count = d[p]; p += 1
        while True:
            if count > 127: c += count - 127; count = 0
            if c >= 256: break
            for _ in range(count + 1):
                if c >= 256: break
                left[c] = d[p]; p += 1
                if c != left[c]: right[c] = d[p]; p += 1
                c += 1
            if c >= 256 or p >= len(d): break
            count = d[p]; p += 1
        size = (d[p] << 8) | d[p + 1]; p += 2
        n = 0
        for i in range(size):
            stk = [d[p + i]]
            while stk:
                x = stk.pop()
                if left[x] == x: n += 1
                else: stk += [right[x], left[x]]
        p += size; out.append((d[st:p], n))
    return out


def pack(raw, orig_comp):
    """원본 규약 그대로 + 바뀌지 않은 블록은 원본 압축 바이트 재사용(내 압축기가 원본보다 ~5% 덜 줄임 — FACE 0xaf87→0xb478)"""
    orig_raw = bpe.decompress(orig_comp); out = bytearray(); pos = 0
    for blk, n in split_blocks(orig_comp):
        if n == 0: out += blk; continue                              # 종료 블록
        if raw[pos:pos + n] == orig_raw[pos:pos + n]: out += blk
        else: out += bpe.compress(raw[pos:pos + n], 2048)
        pos += n
    assert pos == len(raw) and bpe.decompress(bytes(out)) == raw
    return bytes(out)


def pal_rgb(raw):
    p = np.frombuffer(raw, '>u2').astype(int); return np.stack([(p & 31) << 3, ((p >> 5) & 31) << 3, ((p >> 10) & 31) << 3], -1)


def compose(cells, mp, W=64, H=32):
    w = np.frombuffer(mp, '>u2').reshape(H, W, 2); img = np.zeros((H * 8, W * 8), np.uint8)
    for cy in range(H):
        for cx in range(W):
            img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8] = np.frombuffer(cells, np.uint8, 64, int(w[cy, cx, 1]) * 0x20).reshape(8, 8)
    return img, w


def _dil(m):
    o = m.copy(); o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; return o


def erase(img, rgb, box, thr=420):
    """box 안 어두운 글자 화소(+1 둘레) → 둘레 실제 화소에서 번지기"""
    x0, y0, x1, y1 = box
    f = rgb[img].astype(float); lum = f.sum(-1)
    hole = np.zeros(img.shape, bool); hole[y0:y1, x0:x1] = lum[y0:y1, x0:x1] < thr
    hole = _dil(hole); hole[:y0 - 1] = hole[y1 + 1:] = False; hole[:, :x0 - 1] = hole[:, x1 + 1:] = False
    ring = _dil(hole) & ~hole
    f[hole] = f[ring].mean(0)
    for _ in range(300):
        av = (np.roll(f, 1, 0) + np.roll(f, -1, 0) + np.roll(f, 1, 1) + np.roll(f, -1, 1)) / 4; f[hole] = av[hole]
    return f, hole


def draw_text(f, text, box, size, ink):
    x0, y0, x1, y1 = box; S = 4; W, H = (x1 - x0) * S, (y1 - y0) * S
    font = ImageFont.truetype(FONT, size * S); im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    bb = d.textbbox((0, 0), text, font=font)
    if bb[2] - bb[0] > W: raise SystemExit('넘침 %s' % text)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), text, font=font, fill=255)
    a = np.array(im.resize((x1 - x0, y1 - y0), Image.LANCZOS), np.float32)[..., None] / 255
    f[y0:y1, x0:x1] = f[y0:y1, x0:x1] * (1 - a) + np.array(ink, float) * a
    return f


def quant(f, pal, cols):
    P = pal[cols].astype(float); d = ((f[..., None, :] - P) ** 2).sum(-1)
    return np.array(cols)[d.argmin(-1)]


# TAKARA: (지울 상자, 쓸 상자, 한글)
TAKARA_JOBS = [((36, 15, 70, 33), (36, 15, 70, 33), '특등')] + \
              [((52, 15 + 24 * k, 70, 33 + 24 * k), (52, 15 + 24 * k, 70, 33 + 24 * k), '등') for k in range(1, 6)] + \
              [((232, 192, 262, 208), (230, 191, 266, 209), '남은'), ((288, 192, 306, 208), (287, 191, 307, 209), '회')]


def takara(size=16):
    b, parts = read_bpc('TAKARA'); cells = bpe.decompress(parts[0]); pal = pal_rgb(bpe.decompress(parts[1])); mp = bpe.decompress(parts[2])
    img, w = compose(cells, mp); f = pal[img].astype(float)
    region = np.zeros(img.shape, bool)
    ink = pal[img][17:31, 37:51].reshape(-1, 3); ink = ink[ink.sum(-1).argmin()]
    for eb, wb, ko in TAKARA_JOBS:
        f2, hole = erase(img, pal, eb); f[hole] = f2[hole]; region |= hole
        f = draw_text(f, ko, wb, size, ink); x0, y0, x1, y1 = wb; region[y0:y1, x0:x1] = True
    board = sorted(set(img[8:160, 8:120].ravel().tolist()) | set(img[184:216, 224:312].ravel().tolist()))
    q = quant(f, pal, board); new = img.copy(); new[region] = q[region]
    return b, parts, cells, mp, img, new, pal, w


def apply_cells(cells, img, new, w):
    """바뀐 화소를 조각에 되씀(조각 공유 없음 확인)"""
    c = bytearray(cells); owner = {}
    for cy in range(w.shape[0]):
        for cx in range(w.shape[1]):
            blk = new[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]
            if (blk == img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]).all(): continue
            k = int(w[cy, cx, 1]) * 0x20
            assert (w[:, :, 1] == w[cy, cx, 1]).sum() == 1, '조각 공유 %x' % w[cy, cx, 1]
            c[k:k + 64] = blk.astype(np.uint8).tobytes()
    return bytes(c)


def takara_file():
    b, parts, cells, mp, img, new, pal, w = takara()
    nc = apply_cells(cells, img, new, w)
    parts = list(parts); parts[0] = pack(nc, parts[0])
    nb = write_bpc(parts)
    return b, nb


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    b, parts, cells, mp, img, new, pal, w = takara()
    a = pal[img[0:224, 0:320]].astype(np.uint8); c = pal[new[0:224, 0:320]].astype(np.uint8)
    sh = np.concatenate([a, np.full((224, 6, 3), 255, np.uint8), c], 1)
    Image.fromarray(sh).resize((sh.shape[1] * 3, sh.shape[0] * 3), Image.NEAREST).save(os.path.join(ROOT, 'work', 'gfx', 'bpc', '미리보기_TAKARA.png'))
    b0, nb = takara_file(); print('TAKARA.BPC %#x → %#x' % (len(b0), len(nb)))


# ---------- FACE(이름·개그 입력): 안내 문구만(입력판은 일본어 그대로 — 하스피 11-29) ----------
GAL = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf'
FACE_TEXT = {5: ('개그를', '입력해 주세요.'), 6: ('이름을', '입력해 주세요.')}
FACE_BOX = (80, 16, 238, 47)          # 초록 판 안쪽
FACE_LINES = ((102, 18), (102, 32))   # 원문 두 줄 시작(왼쪽 위)


def face_edit(img, pal, lines):
    """판 안쪽을 줄마다 그 줄 바탕 초록(최빈값)으로 채움(그라데이션 — 단색으로 지우면 흐린 자국, 11-29) → 원문 줄 시작 x 에 흰 글자"""
    out = img.copy(); x0, y0, x1, y1 = FACE_BOX
    rgb = pal[out]; white = rgb.sum(-1) > 600
    starts = []
    for lx, ly in FACE_LINES:
        cols = np.nonzero(white[ly:ly + 13, x0:x1].any(0))[0]; starts.append(x0 + int(cols[0]) if len(cols) else lx)
    wv = int(np.bincount(out[y0:y1, x0:x1][white[y0:y1, x0:x1]]).argmax())
    for y in range(y0, y1):
        row = out[y, x0:x1]; g = row[(pal[row][:, 1] > pal[row][:, 0] + 40)]
        out[y, x0:x1] = np.bincount(g).argmax()
    f = ImageFont.truetype(GAL, 12)
    for (lx, ly), sx, t in zip(FACE_LINES, starts, lines):
        im = Image.new('1', (x1 - sx, 14), 0); ImageDraw.Draw(im).text((0, 0), t, font=f, fill=1)
        a = np.array(im, bool)
        if a[:, -2:].any(): raise SystemExit('넘침 %s' % t)
        reg = out[ly:ly + 14, sx:x1]; reg[a[:reg.shape[0], :reg.shape[1]]] = wv
    return out


def face_file():
    b, parts = read_bpc('FACE'); cells = bpe.decompress(parts[3]); pal = pal_rgb(bpe.decompress(parts[4]))
    c = bytearray(cells); owner = {}; prev = {}
    for k, lines in FACE_TEXT.items():
        img, w = compose(cells, bpe.decompress(parts[k])); new = board_edit(face_edit(img, pal, lines), pal); prev[k] = (img, new)
        for cy in range(32):
            for cx in range(64):
                blk = new[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]
                if (blk == img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]).all(): continue
                cid = int(w[cy, cx, 1]); bb = blk.astype(np.uint8).tobytes()
                if cid in owner and owner[cid] != bb: raise SystemExit('FACE 조각 %x 두 화면에서 다르게 바뀜' % cid)
                owner[cid] = bb; c[cid * 0x20:cid * 0x20 + 64] = bb
    # 두 화면 모두 다른 자리에서 그 조각을 쓰지 않는지
    for k in (5, 6):
        w = np.frombuffer(bpe.decompress(parts[k]), '>u2').reshape(32, 64, 2)
        img2, _ = compose(bytes(c), bpe.decompress(parts[k])); assert (img2 == prev[k][1]).all() if k in prev else True
    parts = list(parts); parts[3] = pack(bytes(c), parts[3])
    return b, write_bpc(parts), prev, pal


# ---------- FACE 입력판 한글(하스피 11-29 «가나다 아이우에오 순으로 대충») ----------
# 판 = 7줄 × 16칸(묶음 5·5·3·3), 줄 위 y=93 간격 16. 칸 표 = SUBGAME#4 0xA6DE 7바이트×112(줄 우선, 빌더가 같은 순서로 코드 씀)
CHO = 'ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ'; CHO_I = [0, 2, 3, 5, 6, 7, 9, 11, 12, 14, 15, 16, 17, 18]
V5 = [0, 20, 13, 5, 8]      # ㅏ ㅣ ㅜ ㅔ ㅗ (아이우에오)
V3 = [4, 18, 1]             # ㅓ ㅡ ㅐ
def syl(c, v): return chr(0xAC00 + (CHO_I[c] * 21 + v) * 28)
BOARD_X = ([20 + 12 * i for i in range(5)], [84 + 12 * i for i in range(5)], [152 + 24 * i for i in range(3)], [230 + 24 * i for i in range(3)])
BOARD_Y = [93 + 16 * r for r in range(7)]


def board_cells():
    """[(줄, 묶음, 칸, 글자)] 줄 우선 = 칸 표 순서"""
    out = []
    for r in range(7):
        for c in range(5): out.append((r, 0, c, syl(r, V5[c])))
        for c in range(5): out.append((r, 1, c, syl(r + 7, V5[c])))
        for c in range(3): out.append((r, 2, c, syl(r, V3[c])))   # 넓은 칸(원래 りゃ 꼴) — 입력 2칸 먹는 판정은 빌더가 코드에서 끔(build.WIDE_CELL_OFF)
        for c in range(3): out.append((r, 3, c, syl(r + 7, V3[c])))
    # ★105번 칸(6줄 둘째 묶음 다섯째) = 원래 빈칸(전각 공백 8140) — 입력 버퍼가 8140 으로 차 있고 표에서 찾아 칸으로 씀 → 한글 넣으면 빈 칸이 그 글자로 보임(11-29 «안 눌러도 호»)
    out[105] = (6, 1, 4, BLANK); out[6 * 16 + 14] = (6, 3, 1, '호')      # 호 → 흐 자리
    return out
BLANK = '　'


BOARD_FILL = 'left'      # 'mode' 는 +51 B, 'left' +10 B(11-29)


def board_edit(img, pal, fill=None):
    fill = fill or BOARD_FILL
    out = img.copy(); rgb = pal[out]; ink = rgb.sum(-1) < 150
    y0, y1, x0, x1 = 90, 204, 16, 302
    inkv = int(np.bincount(out[y0:y1, x0:x1][ink[y0:y1, x0:x1]]).argmax())
    m = ink.copy(); m[:y0] = False; m[y1:] = False; m[:, :x0] = False; m[:, x1:] = False
    if fill in ('left', 'up'):                            # 왼쪽/위 바탕 화소 이어 붙이기(압축 잘 됨)
        for y in range(y0, y1):
            for x in range(x0, x1):
                if m[y, x]: out[y, x] = out[y, x - 1] if fill == 'left' else out[y - 1, x]
        m[:] = False
    for _ in range(12):                                   # 둘레 바탕(잉크 아님)에서 안쪽으로 번지기 — 자리마다 이웃 최빈값
        ys, xs = np.nonzero(m)
        if not len(ys): break
        new = {}
        for y, x in zip(ys, xs):
            nb = [out[yy, xx] for yy, xx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1), (y-1, x-1), (y+1, x+1), (y-1, x+1), (y+1, x-1)) if not m[yy, xx]]
            if len(nb) >= 2: new[(y, x)] = np.bincount(nb).argmax()
        for (y, x), v in new.items(): out[y, x] = v; m[y, x] = False
    f = ImageFont.truetype(GAL, 12)
    for r, g, c, ch in board_cells():
        if ch == BLANK: continue
        x = BOARD_X[g][c] + (6 if g >= 2 else 0); y = BOARD_Y[r]
        im = Image.new('1', (16, 16), 0); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((0, -1), ch, font=f, fill=1)
        a = np.array(im, bool)[:12, :12]
        out[y:y + 12, x:x + 12][a] = inkv
    return out
