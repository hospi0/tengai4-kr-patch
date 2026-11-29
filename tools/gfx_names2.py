# -*- coding: utf-8 -*-
r"""이름판 한글 — 큰 판·작은 판 «같은 글꼴», 크게 그려 칸에 맞춰 줄인 뒤 문턱(2026-11-29 하스피 «둘다 같은 폰트로·지금 폰트 전부 쓰레기»)
글자 칸: 세 글자 이름 기준 한 글자 폭 = (판 폭-2)/3, 높이 = 판 높이-2 — 두 글자 이름도 같은 칸 크기(무리 내 크기 통일).
  python tools/gfx_names2.py → work/gfx/이름판_글꼴비교.png (글꼴마다 한 줄: 원본 큰|한글 큰 … 원본 작은|한글 작은)"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx_names as G
FD = r'C:\claude\utils\font'
CANDS = [('연성(붓)', FD + r'\yeonsung\YeonSung-Regular.ttf'), ('송명', FD + r'\songmyung\SongMyung-Regular.ttf'),
         ('나눔명조XB', FD + r'\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'), ('고운바탕B', FD + r'\gowunbatang\GowunBatang-Bold.ttf'),
         ('도현', FD + r'\dohyeon\DoHyeon-Regular.ttf'), ('주아', FD + r'\jua\Jua-Regular.ttf'), ('가석원', FD + r'\logo\GasoekOne-Regular.ttf'),
         ('구기', FD + r'\logo\Gugi.ttf'), ('블랙한산스', FD + r'\blackhansans\BlackHanSans-Regular.ttf'), ('나눔고딕XB', FD + r'\nanum-gothic\NanumGothicExtraBold.ttf'),
         ('물마루', FD + r'\Mulmaru\Mulmaru.ttf')]


def syl(ch, fontpath, cw, chh, thr=None):
    """thr=None → 0~1 회색(부드럽게), 숫자 → 1비트"""
    f = ImageFont.truetype(fontpath, 192)
    im = Image.new('L', (320, 320), 0); ImageDraw.Draw(im).text((40, 20), ch, font=f, fill=255)
    a = np.array(im); ys, xs = np.nonzero(a > 40)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    s = np.array(Image.fromarray(a).resize((cw, chh), Image.LANCZOS)).astype(float) / 255
    return s if thr is None else s > thr


LEVELS = [(0.80, 15), (0.60, 14), (0.42, 13), (0.28, 12), (0.16, 11)]    # 원본 판 그라데이션 b→f(0x9B 어두움 … 0x9F 흰색)


def smooth_place(gray, W, H, edge=1):
    """회색 글자 → 원본처럼 b~f 단계 + 바깥 1px 어두운 테두리(색 1), 상자 밖 0"""
    if gray.shape[0] > H - 2 or gray.shape[1] > W - 2: raise ValueError('넘침')
    g = np.zeros((H, W)); oy = (H - gray.shape[0]) // 2; ox = (W - gray.shape[1]) // 2
    g[oy:oy + gray.shape[0], ox:ox + gray.shape[1]] = np.clip(gray, 0, 1)
    out = np.zeros((H, W), np.uint8); ink = g >= LEVELS[-1][0]
    for t, c in reversed(LEVELS): out[g >= t] = c
    ring = np.zeros_like(ink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): ring |= np.roll(np.roll(ink, dy, 0), dx, 1)
    out[ring & ~ink] = edge
    return out


def name_img(text, fontpath, W, H, gap=0, aspect=1.5):
    cw = (W - 2 - 2 * gap) // 3; chh = min(H - 2, int(cw * aspect + 0.5))
    parts = [syl(c, fontpath, cw, chh) for c in text]
    g = np.zeros((chh, len(parts) * cw + (len(parts) - 1) * gap))
    for k, p in enumerate(parts): g[:, k * (cw + gap):k * (cw + gap) + cw] = p
    return smooth_place(g, W, H)


def main():
    m = G.mod0(); big, small, kof = G.originals(m); pal = G.cram_rgb()
    rows = [k for k in range(10) if G.NAMES_KO[k]]
    cellw = 44 + 44 + 8 + 36 + 36
    W = cellw * len(rows); H = len(CANDS) * 28
    sheet = np.zeros((H, W), np.uint8); labels = []
    for r, (lab, fp) in enumerate(CANDS):
        y = r * 28
        for j, k in enumerate(rows):
            x = j * cellw
            nb = name_img(G.NAMES_KO[k], fp, 40, 24); ns = name_img(G.NAMES_KO[k], fp, small[k].shape[1], small[k].shape[0])
            for x0, a in ((0, big[k]), (44, nb), (96, small[k]), (132, ns)): sheet[y:y + a.shape[0], x + x0:x + x0 + a.shape[1]] = a
    img = Image.fromarray(pal[sheet]).resize((W * 3, H * 3), Image.NEAREST)
    canvas = Image.new('RGB', (W * 3 + 230, H * 3), (20, 20, 30)); canvas.paste(img, (230, 0))
    d = ImageDraw.Draw(canvas); f = ImageFont.truetype(FD + r'\nanum-gothic\NanumGothicBold.ttf', 28)
    for r, (lab, fp) in enumerate(CANDS): d.text((8, r * 84 + 22), lab, font=f, fill=(255, 255, 255))
    out = os.path.join(G.ROOT, 'work', 'gfx', '이름판_글꼴비교.png'); canvas.save(out); print(out)


if __name__ == '__main__':
    main()
