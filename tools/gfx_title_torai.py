# -*- coding: utf-8 -*-
r"""타이틀 로고·都来 판 — 하스피 제작 한글 그림(1500×1049)을 320×224·원본 팔레트로 줄여 «글자 부분만» 원본에 합침 (2026-11-29)
  토라이: 노란 판 안쪽(판 색 화소)만 교체 · 타이틀: 로고 영역에서 배경(붉은 계열)이 아닌 화소 ∪ 원본 로고 화소만 교체
  python tools/gfx_title_torai.py → work/gfx/title_torai/미리보기_{토라이,타이틀}.png (원본 | 한글, 3배)"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _dil(m):
    o = m.copy(); o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; return o


class ndimage:
    @staticmethod
    def binary_dilation(m, iterations=1):
        for _ in range(iterations): m = _dil(m)
        return m

    @staticmethod
    def binary_erosion(m, iterations=1):
        for _ in range(iterations): m = ~_dil(~m)
        return m

    @staticmethod
    def binary_fill_holes(m):
        out = np.zeros_like(m); out[0, :] = ~m[0, :]; out[-1, :] = ~m[-1, :]; out[:, 0] |= ~m[:, 0]; out[:, -1] |= ~m[:, -1]
        while True:
            n = _dil(out) & ~m
            if (n == out).all(): return ~out
            out = n
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
G = os.path.join(ROOT, 'work', 'gfx', 'title_torai')


def pal_rgb(raw):
    p = np.frombuffer(raw, '>u2').astype(int)
    return np.stack([(p & 31) << 3, ((p >> 5) & 31) << 3, ((p >> 10) & 31) << 3], -1)


def quant(img, pal, allowed):
    """img (H,W,3) → 팔레트 번호(allowed 중 가장 가까운 색)"""
    P = pal[allowed].astype(np.int64); f = img.reshape(-1, 3).astype(np.int64)
    d = ((f[:, None, :] - P[None]) ** 2).sum(2)
    return np.array(allowed)[d.argmin(1)].reshape(img.shape[:2])


def small(name):
    return np.array(Image.open(os.path.join(G, name)).convert('RGB').resize((320, 224), Image.LANCZOS)).astype(int)


def torai():
    m = open(os.path.join(ROOT, 'work', 'a02_m46.bin'), 'rb').read()
    pal = pal_rgb(m[0x4884:0x4a84])
    idx = np.frombuffer(m[0x4a84:0x4a84 + 512 * 224], np.uint8).reshape(224, 512)[:, :320].copy()
    new = small('받음_토라이_한글.png')
    # 노란 판 안쪽 = 판 상자 안에서 원본 또는 새 그림이 «노랑 또는 검은 글자»인 영역의 채운 덩어리
    box = np.zeros((224, 320), bool); box[24:200, 22:118] = True
    rgb0 = pal[idx]
    yel = lambda c: (c[..., 0] > 180) & (c[..., 1] > 150) & (c[..., 2] < 120)
    panel = ndimage.binary_fill_holes(yel(rgb0) & box)
    panel = ndimage.binary_erosion(panel, iterations=1) & box
    used = sorted(set(np.unique(idx[panel]).tolist()) | set(np.unique(idx[:, :320]).tolist()) - {0})
    # 받은 그림의 노란 판(세로가 원본보다 김)을 통째로 잘라 원본 판 높이에 맞춤 — 비율 유지, 남는 좌우는 가장자리 색(11-29 «이» 아래 잘림 지적)
    big = np.array(Image.open(os.path.join(G, '받음_토라이_한글.png')).convert('RGB')).astype(int)
    by = yel(big)[:, :700]; cols = np.where(by.sum(0) > 300)[0]; rows = np.where(by.sum(1) > 150)[0]
    k = 10   # 판 가장자리 테두리 화소 빼기(늘리면 갈색 줄)
    crop = Image.fromarray(big[rows.min() + k:rows.max() + 1 - k, cols.min() + k:cols.max() + 1 - k].astype(np.uint8))
    ys, xs = np.where(panel); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    H = y1 - y0 + 1; W = x1 - x0 + 1; w = min(W, round(crop.width * H / crop.height))
    c = np.array(crop.resize((w, H), Image.LANCZOS)).astype(int)
    pl = (W - w) // 2; c = np.pad(c, ((0, 0), (pl, W - w - pl), (0, 0)), mode='edge')
    new = new.copy(); new[y0:y1 + 1, x0:x1 + 1] = c
    # 바탕 = 원본 노랑(받은 그림의 판 음영은 팔레트 단계로 얼룩이 됨, 11-29 지적) · 글자·테두리만 받은 그림에서
    yb = yel(new) & (new[..., 1] >= 150)                       # 받은 그림에서 바탕(노랑)인 화소
    rgb0 = pal[idx]; oy = yel(rgb0) & panel                    # 원본에서 노랑 바탕인 화소
    ink_cols = sorted(set(np.unique(idx[panel & ~oy]).tolist()) - {0}) + [8]   # 원본 판의 글자·가장자리 색 + 기본 노랑
    q = quant(new, pal, ink_cols)
    out = idx.copy()
    bgv = np.where(np.isin(idx, (3, 6, 8)), idx, 8)           # 원본 밝은 노랑만 그대로(한자 가장자리 중간색은 유령 선이 됨), 나머지 기본 노랑(8)
    out[panel] = np.where(yb, bgv, q)[panel]
    return idx, out, pal, panel


def title():
    t = open(os.path.join(ROOT, 'work', 'disc1', 'TITLEFNT.BIN'), 'rb').read()
    pal = pal_rgb(t[:0x200])
    old = np.array(Image.open(os.path.join(G, '타이틀_NBG0_원본.png')).convert('RGB'))[..., :3].astype(int)
    new = small('받음_타이틀_한글.png')
    bg = lambda c: (c[..., 0] > c[..., 1] * 1.7 + 8) | (c.sum(-1) < 60)     # 붉은·어두운 바탕
    box = np.zeros((224, 320), bool); box[22:192, 8:312] = True
    logo = (~bg(new) | ~bg(old)) & box
    logo = ndimage.binary_dilation(logo, iterations=1) & box
    q = quant(new, pal, list(range(1, 256)))
    oq = quant(old, pal, list(range(1, 256)))      # 원본 화면 → 번호(검산용, 원래 번호와 같아야)
    out = oq.copy(); out[logo] = q[logo]
    return oq, out, pal, logo


def sheet(a, b, pal, path):
    gap = np.full((a.shape[0], 6, 3), 255, np.uint8)
    im = np.concatenate([pal[a].astype(np.uint8), gap, pal[b].astype(np.uint8)], 1)
    Image.fromarray(im).resize((im.shape[1] * 3, im.shape[0] * 3), Image.NEAREST).save(path)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a, b, pal, m = torai(); sheet(a, b, pal, os.path.join(G, '미리보기_토라이_4.png')); print('토라이 교체 화소', int(m.sum()))
    a, b, pal, m = title(); sheet(a, b, pal, os.path.join(G, '미리보기_타이틀_4.png')); print('타이틀 교체 화소', int(m.sum()))


# ---------- 토라이 첫 등장 음성(APK 143 «また！また！タイムストッピング！», 문자열 없음) 자막 — 정지 화면 그림에만(하스피 11-29 «첫번째 그림만») ----------
SUB_TEXT = '또! 또! 타임 스토핑!'
SUB_FONT = (r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf', 11)   # 오프닝 자막과 같은 글꼴
SUB_Y, SUB_WHITE, SUB_BLACK = 204, 127, 125                               # 팔레트 가장 밝은 색·어두운 색(원본 그림에 쓰인 색)


def add_sub(idx):
    f = ImageFont.truetype(*SUB_FONT)
    im = Image.new('1', (320, 20), 0); d = ImageDraw.Draw(im); d.fontmode = '1'
    w = d.textlength(SUB_TEXT, font=f); d.text(((320 - w) // 2, 2), SUB_TEXT, font=f, fill=1)
    a = np.array(im, bool); o = np.zeros_like(a)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): o |= np.roll(np.roll(a, dy, 0), dx, 1)
    out = idx.copy(); reg = out[SUB_Y:SUB_Y + 20]; reg[o] = SUB_BLACK; reg[a] = SUB_WHITE
    return out
