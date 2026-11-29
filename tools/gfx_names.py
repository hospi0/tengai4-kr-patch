# -*- coding: utf-8 -*-
r"""상태창 이름판·攻防早 표지 한글 그림 (2026-11-29)
원본 = 모듈 안 RLE(0x060B28CA 풀개: 머리 u16 LE 가로·세로, 바이트 (반복<<5)|색, 반복 0 → 다음 바이트, 색 0 투명):
  큰 이름판 40×24 ×10 @AREA_01#0 0x060CA089~ · 작은 이름판 32×16 ×10 @0x060C96CE~ · 攻防早 8×8×3 세로 @0x060C933B(32×26)
  이름 순서: エース AUTO ボブ 火門 雷神 ペア 星夜 夢見 夕能 禅剛 / 팔레트 기준 0x90(화면 0x91·0x9B~0x9F)
한글 = 판 색 f(가장 밝음) 단색 + 바깥 1px 테두리 색 1, 원본 상자 밖 화소 0, 무리마다 글자 크기 하나(메모리 규칙).
  python tools/gfx_names.py [글꼴키…]  → work/gfx/이름판_미리보기_<글꼴>.png (원본 | 한글, 4배)"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 0x06080000
NAMES_JP = ['エース', 'AUTO', 'ボブ', '火門', '雷神', 'ペア', '星夜', '夢見', '夕能', '禅剛']
NAMES_KO = ['에이스', None, '밥', '카몬', '라이진', '베어', '세이야', '유메미', '유노', '젠고']   # 하스피: ペア=베어, ボブ=밥(11-29)
FD = r'C:\claude\utils\font'
FONTS = {   # 키: (큰 판 글꼴, 작은 판 글꼴)
    'blackhan': (FD + r'\blackhansans\BlackHanSans-Regular.ttf', FD + r'\Galmuri-v2.40.3\Galmuri11-Bold.ttf'),
    'galmuri': (FD + r'\Galmuri-v2.40.3\Galmuri14.ttf', FD + r'\Galmuri-v2.40.3\Galmuri11-Bold.ttf'),
    'brush': (FD + r'\nanumbrushscript\NanumBrushScript-Regular.ttf', FD + r'\Galmuri-v2.40.3\Galmuri11-Bold.ttf'),
}
G8 = FD + r'\Galmuri-v2.40.3\Galmuri7.ttf'


def rle_dec(m, o):
    w, h = struct.unpack_from('<HH', m, o); i = o + 4; px = []; run = 0; col = 0
    while len(px) < w * h:
        if run == 0:
            b = m[i]; i += 1; col = b & 31; run = b >> 5
            if run == 0: run = m[i]; i += 1
        px.append(col); run -= 1
    return np.array(px, np.uint8).reshape(h, w), i


def rle_enc(img):
    h, w = img.shape; out = bytearray(struct.pack('<HH', w, h)); px = img.flatten().tolist(); i = 0
    while i < len(px):
        c = px[i]; n = 1
        while i + n < len(px) and px[i + n] == c and n < 255: n += 1
        if n <= 7: out.append((n << 5) | c)
        else: out += bytes([c, n])
        i += n
    return bytes(out)


def mod0():
    d = open(os.path.join(ROOT, 'work', 'disc1', 'AREA_01.BIN'), 'rb').read()
    s, z = struct.unpack_from('>II', d, 0)
    return d[s * 2048:s * 2048 + z]


def originals(m):
    big = []; o = 0x060CA089 - BASE
    for k in range(10): img, o = rle_dec(m, o); big.append(img)
    small = []; o = 0x060C96CE - BASE
    for k in range(10): img, o = rle_dec(m, o); small.append(img)
    kof, _ = rle_dec(m, 0x060C933B - BASE)
    return big, small, kof


def render(text, fontpath, size):
    f = ImageFont.truetype(fontpath, size)
    im = Image.new('L', (size * len(text) * 2 + 20, size * 3), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'
    dr.text((10, size), text, font=f, fill=255)
    a = np.array(im) > 0; ys, xs = np.nonzero(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def place(g, w, h, fill=15, edge=1):
    if g.shape[0] > h - 2 or g.shape[1] > w - 2: raise ValueError('%dx%d > %dx%d' % (g.shape[1], g.shape[0], w - 2, h - 2))
    m = np.zeros((h, w), bool); oy = (h - g.shape[0]) // 2; ox = (w - g.shape[1]) // 2
    m[oy:oy + g.shape[0], ox:ox + g.shape[1]] = g
    ring = np.zeros_like(m)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): ring |= np.roll(np.roll(m, dy, 0), dx, 1)
    out = np.zeros((h, w), np.uint8); out[ring & ~m] = edge; out[m] = fill
    return out


def group_size(names, w, h, fontpath):
    for size in range(h * 2, 6, -1):
        if all(render(n, fontpath, size).shape[0] <= h - 2 and render(n, fontpath, size).shape[1] <= w - 2 for n in names): return size
    raise ValueError('맞는 크기 없음')


def glyph8(ch):
    g0 = render(ch, G8, 8)[:8, :8]
    g = np.zeros((8, 8), bool); g[(8 - g0.shape[0]) // 2:(8 - g0.shape[0]) // 2 + g0.shape[0], :g0.shape[1]] = g0
    return g


def kof_ko(kof):
    """攻防早 32×26: 왼쪽 8×8 세 칸(행 0~7·9~16·17~24)에 공·방·속 — 원본처럼 글자 f + 오른·아래 1px 그림자 1"""
    out = kof.copy()
    for y0, ch in ((0, '공'), (9, '방'), (17, '속')):
        g = glyph8(ch); blk = np.zeros((9, 9), np.uint8)
        sh = np.zeros((9, 9), bool); sh[:8, 1:] |= g; sh[1:, :8] |= g; sh[1:, 1:] |= g
        blk[sh] = 1; blk[:8, :8][g] = 15
        out[y0:y0 + 8, 0:9] = blk[:8]
    return out


def make(key):
    m = mod0(); big, small, kof = originals(m)
    bf, sf = FONTS[key]; names = [n for n in NAMES_KO if n]
    bs = group_size(names, 40, 24, bf); ss = group_size(names, 32, 15, sf)
    nb = [None if n is None else place(render(n, bf, bs), *big[k].shape[::-1]) for k, n in enumerate(NAMES_KO)]
    ns = [None if n is None else place(render(n, sf, ss), *small[k].shape[::-1]) for k, n in enumerate(NAMES_KO)]
    return big, small, kof, nb, ns, kof_ko(kof), bs, ss


def cram_rgb(state='메뉴', base=0x90):
    c = open(os.path.join(ROOT, 'work', 'mem', state, 'CRAM.bin'), 'rb').read()
    pal = []
    for i in range(32):
        v = struct.unpack_from('<H', c, (base + i) * 2)[0]          # 스테이트 CRAM = 리틀 엔디언(화면 대조 11-29)
        pal.append(((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3))
    pal[0] = (40, 40, 60)
    return np.array(pal, np.uint8)


def preview(key):
    big, small, kof, nb, ns, kk, bs, ss = make(key); pal = cram_rgb()
    rows = [k for k in range(10) if NAMES_KO[k]]
    W = 40 + 4 + 40 + 12 + 32 + 4 + 32; H = len(rows) * 26 + 30
    sheet = np.zeros((H, W), np.uint8)
    for r, k in enumerate(rows):
        y = r * 26
        for x0, a in ((0, big[k]), (44, nb[k]), (96, small[k]), (132, ns[k])): sheet[y:y + a.shape[0], x0:x0 + a.shape[1]] = a
    y = len(rows) * 26; sheet[y:y + 26, 0:32] = kof; sheet[y:y + 26, 44:76] = kk
    out = os.path.join(ROOT, 'work', 'gfx'); os.makedirs(out, exist_ok=True)
    p = os.path.join(out, '이름판_미리보기_%s.png' % key)
    Image.fromarray(pal[sheet]).resize((W * 4, H * 4), Image.NEAREST).save(p)
    return p, bs, ss


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for key in (sys.argv[1:] or list(FONTS)):
        p, bs, ss = preview(key); print(key, '큰 판 %dpx · 작은 판 %dpx' % (bs, ss), p)
