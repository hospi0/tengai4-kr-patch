# -*- coding: utf-8 -*-
r"""프로필 화면 세로 이름판(STATKAO.BIN, 32×64 RLE 0x060B28CA 형식, 팔레트 기준 0x90) 한글화 (2026-11-29)
자리 = 모듈마다 있는 12 B 표(팔레트, 전신, 이름판) 상수 → 표는 그대로, 새 RLE 를 원래 자리 길이 안에 제자리(뒤 0 채움, 해독기는 화소 수 차면 멈춤).
판 테두리 원본 그대로, 안쪽(x3~28, y3~60) 바탕 0x92 로 비우고 검은 글자(0x92→0x9F 명암 단계). 글꼴 = 가로 이름판과 같은 고운바탕 Bold, 한 크기.
  python tools/gfx_vplate.py → work/gfx/세로이름판_미리보기.png (원본 | 한글, 실제 팔레트 4배)"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gfx_names as G
FONT = r'C:\claude\utils\font\gowunbatang\GowunBatang-Bold.ttf'
# 표 순서(STATKAO 자리): 雷神 夢見 エース 夕能 火門 禅剛 星夜 ボブ ペア 雷神(사본)
NAMES = [('雷神', '라이진'), ('夢見', '유메미'), ('エース', '에이스'), ('夕能', '유노'), ('火門', '카몬'),
         ('禅剛', '젠고'), ('星夜', '세이야'), ('ボブ', '밥'), ('ペア', '베어'), ('雷神', '라이진')]
OFFS = [0x2c11, 0x44ac, 0x6b33, 0x89d9, 0xac29, 0xd0bf, 0xe782, 0x10885, 0x12cd7, 0x143d6]
NEXT = [0x2f50, 0x47b7, 0x6d87, 0x8ca5, 0xaf11, 0xd423, 0xea6d, 0x10b02, 0x12ef2, None]   # 다음 인물 팔레트(=자리 끝), 끝은 파일 끝
X0, X1, Y0, Y1 = 3, 28, 3, 60
LEVEL = [0x92, 0x96, 0x9f]   # 바탕·중간·검정 3단계 — 촘촘하면 RLE 가 자리 넘침(에이스 668>596, 11-29)


STROKE = 0.5    # 하스피 11-29 «3»(굵기 비교 3번) · 획 덧대기(px, 4배 캔버스에서 STROKE*4)
XSCALE = 1.0    # 가로 늘림


def render(text, size):
    W, H = X1 - X0 + 1, Y1 - Y0 + 1; S = 4
    f = ImageFont.truetype(FONT, size * S)
    big = Image.new('L', (W * S, H * S), 0); d = ImageDraw.Draw(big)
    n = len(text); step = H * S / max(n, 1) if n > 1 else 0
    cell = H * S / n
    for k, ch in enumerate(text):
        bb = d.textbbox((0, 0), ch, font=f)
        x = (W * S - (bb[2] - bb[0])) / 2 - bb[0]; y = cell * k + (cell - (bb[3] - bb[1])) / 2 - bb[1]
        d.text((x, y), ch, font=f, fill=255, stroke_width=round(STROKE * S), stroke_fill=255)
    if XSCALE != 1.0:
        ink = np.array(big); cols = np.nonzero(ink.max(0))[0]
        if len(cols):
            c0, c1 = cols[0], cols[-1] + 1; part = big.crop((c0, 0, c1, H * S))
            nw = min(W * S, round((c1 - c0) * XSCALE)); part = part.resize((nw, H * S), Image.LANCZOS)
            big = Image.new('L', (W * S, H * S), 0); big.paste(part, ((W * S - nw) // 2, 0))
    a = np.array(big.resize((W, H), Image.LANCZOS), np.float32) / 255
    return a


def plate(orig, text, size):
    img = orig.copy()
    img[Y0:Y1 + 1, X0:X1 + 1] = 0x92 - 0x90
    a = render(text, size)
    lv = np.clip((a * (len(LEVEL) - 1) + 0.5).astype(int), 0, len(LEVEL) - 1)
    sub = img[Y0:Y1 + 1, X0:X1 + 1]; m = a > 0.06
    sub[m] = np.array(LEVEL)[lv[m]] - 0x90
    return img


def fit_size():
    """세 글자 이름이 안쪽 높이·폭에 들어가는 가장 큰 크기(무리 하나에 한 크기)"""
    for s in range(26, 8, -1):
        f = ImageFont.truetype(FONT, s); d = ImageDraw.Draw(Image.new('L', (1, 1)))
        w = max(d.textbbox((0, 0), c, font=f)[2] - d.textbbox((0, 0), c, font=f)[0] for c in '라이진유메미에스세야젠고카몬베어밥노')
        h = max(d.textbbox((0, 0), c, font=f)[3] - d.textbbox((0, 0), c, font=f)[1] for c in '라이진유메미에스세야젠고카몬베어밥노')
        if w <= X1 - X0 - 1 and h * 3 + 4 <= Y1 - Y0 + 1: return s
    return 9


SIZE = 18   # 하스피 3번 판 = 고운바탕 Bold 18px · 획 +0.5 · 폭 그대로 · 3단계


def blobs(size=None):
    b = open(os.path.join(ROOT, 'work', 'disc1', 'STATKAO.BIN'), 'rb').read()
    size = size or SIZE; out = []
    for (jp, ko), o, nx in zip(NAMES, OFFS, NEXT):
        img, e = G.rle_dec(b, o); slot = (nx or len(b)) - o
        new = plate(img, ko, size); nb = G.rle_enc(new)
        assert (G.rle_dec(nb, 0)[0] == new).all()
        if len(nb) > slot: raise SystemExit('%s 새 RLE %d > 자리 %d' % (ko, len(nb), slot))
        out.append((o, slot, img, new, nb, '%s→%s' % (jp, ko)))
    return b, out, size


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    b, out, size = blobs()
    c = open(os.path.join(ROOT, 'work', 'mem', '프로필이름', 'CRAM.bin'), 'rb').read()
    cs = bytes(x for i in range(0, len(c), 2) for x in (c[i + 1], c[i]))
    pal = np.frombuffer(cs, '>u2').astype(int); rgb = np.stack([(pal & 31) << 3, ((pal >> 5) & 31) << 3, ((pal >> 10) & 31) << 3], -1).astype(np.uint8)
    cols = []
    for o, slot, img, new, nb, tag in out[:9]:
        print('%-12s 자리 %4d B · 새 %4d B' % (tag, slot, len(nb)))
        col = np.concatenate([rgb[np.where(img > 0, img + 0x90, 0)], np.full((4, 32, 3), 255, np.uint8), rgb[np.where(new > 0, new + 0x90, 0)]], 0)
        cols += [col, np.full((col.shape[0], 4, 3), 255, np.uint8)]
    sh = np.concatenate(cols, 1)
    p = os.path.join(ROOT, 'work', 'gfx', '세로이름판_미리보기.png')
    Image.fromarray(sh).resize((sh.shape[1] * 4, sh.shape[0] * 4), Image.NEAREST).save(p); print('글자 크기', size, p)


def new_file():
    """STATKAO.BIN 새 바이트(자리마다 새 RLE + 0 채움, 길이 그대로)"""
    b, out, size = blobs(); nb_ = bytearray(b)
    for o, slot, img, new, nb, tag in out:
        nb_[o:o + slot] = nb + bytes(slot - len(nb))
    assert len(nb_) == len(b)
    for o, slot, img, new, nb, tag in out: assert (G.rle_dec(bytes(nb_), o)[0] == new).all()
    return b, bytes(nb_)
