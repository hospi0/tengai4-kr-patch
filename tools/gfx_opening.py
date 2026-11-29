# -*- coding: utf-8 -*-
r"""오프닝 지명 자막 그림(VDP1 스프라이트, ENGISPR.MDT d0220·d1010 + AREA_01/02 사본) 한글화 (2026-11-29)
.spr: +4 팔레트 위치, +8 압축 자료(nibrle 종류 4), 조각 16 B(pmod u32, colr, 문자 위치/8, 폭/8, 높이, x, y).
일본어 조각만 바꿈(빨간 영문은 원작 그대로). 글자 = 회색 단계 색 9~E(원본과 같은 램프), 원본 조각 상자 안.
  python tools/gfx_opening.py [글꼴키] → work/gfx/오프닝지명_미리보기_<키>.png (원본 | 한글, 실제 팔레트 4배)"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import nibrle
FD = r'C:\claude\utils\font'
FONTS = {'nanum': (FD + r'\nanum-gothic\NanumGothic.ttf', 12), 'nanum11': (FD + r'\nanum-gothic\NanumGothic.ttf', 11),
         'nanumb': (FD + r'\nanum-gothic\NanumGothicBold.ttf', 11)}
# (spr, 조각 문자 위치) → 한글
JOBS = {'d0220.spr': {0x100: '1893년', 0x140: '루이지애나주', 0x188: '뉴올리언스'},
        'd1010.spr': {0x68: '1899년', 0xa0: '알래스카'}}
RAMP = [9, 10, 11, 12, 13, 14]   # 어두움→밝음


def entries(e):
    out = {}; o = 0
    while True:
        nm = e[o:o + 16].split(b'\0')[0]; off, sz = struct.unpack_from('>II', e, o + 16)
        if not nm or off == 0: return out
        out[nm.decode()] = (off, sz); o += 24


def pieces(d):
    pal_o = struct.unpack_from('>I', d, 4)[0]; out = {}
    for r in range(0x10, pal_o - 15, 4):
        pm, colr, co, wb, hh = struct.unpack_from('>IHHBB', d, r)
        if pm >> 16 == 0 and pm & 0xFFFF and wb and hh: out.setdefault(co, (wb * 8, hh))
    return out


def render(text, w, h, key):
    path, size = FONTS[key]; f = ImageFont.truetype(path, size)
    big = Image.new('L', (w * 4, h * 4), 0); ImageDraw.Draw(big)
    im = Image.new('L', (w, h), 0); dr = ImageDraw.Draw(im)
    bb = dr.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]; x = (w - tw) // 2 - bb[0]; y = 1 + (12 - (bb[3] - bb[1])) // 2 - bb[1]
    dr.text((x, y), text, font=f, fill=255)
    a = np.array(im, np.float32) / 255
    out = np.zeros((h, w), np.uint8)
    m = a > 0.18
    out[m] = np.array(RAMP, np.uint8)[np.clip(((a[m] - 0.18) / 0.82 * len(RAMP)).astype(int), 0, len(RAMP) - 1)]
    if tw > w: raise SystemExit('넘침 %s %d>%d' % (text, tw, w))
    return out


def build_spr(d, key):
    pal_o, dat_o = struct.unpack_from('>II', d, 4)
    pix, end, kind = nibrle.decode(d, dat_o); pix = bytearray(pix); pcs = pieces(d)
    return pal_o, dat_o, end, kind, pix, pcs


def to_img(pix, co, w, h):
    a = np.frombuffer(bytes(pix[co * 8:co * 8 + w * h // 2]), np.uint8)
    return np.stack([a >> 4, a & 15], 1).reshape(h, w)


def put(pix, co, img):
    h, w = img.shape; fl = img.flatten()
    pix[co * 8:co * 8 + w * h // 2] = bytes((fl[0::2] << 4) | fl[1::2])


def new_spr(d, name, key):
    """한글 조각을 넣은 .spr 전체(압축 길이 바뀌면 뒤 꼬리 2 B 포함 다시 붙임)와 (원본 압축, 새 압축) 반환."""
    pal_o, dat_o, end, kind, pix, pcs = build_spr(d, key)
    for co, text in JOBS[name].items():
        w, h = pcs[co]; put(pix, co, render(text, w, h, key))
    comp = nibrle.encode(bytes(pix), kind)
    return d[dat_o:end], comp, bytes(pix)


def preview(key):
    e = open(os.path.join(ROOT, 'work', 'disc1', 'ENGISPR.MDT'), 'rb').read(); ents = entries(e)
    rows = []
    for name in JOBS:
        off, sz = ents[name]; d = e[off:off + sz]
        pal_o = struct.unpack_from('>I', d, 4)[0]
        pal = [struct.unpack_from('>H', d, pal_o + 2 * i)[0] for i in range(16)]
        rgb = np.array([((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8) for c in pal], np.uint8)
        _, _, _, _, pix, pcs = build_spr(d, key)
        oc, nc, npix = new_spr(d, name, key)
        print(name, '압축 원본 %#x → 새것 %#x' % (len(oc), len(nc)))
        for co in JOBS[name]:
            w, h = pcs[co]
            a = rgb[to_img(pix, co, w, h)]; b = rgb[to_img(npix, co, w, h)]
            gap = np.full((h, 8, 3), 60, np.uint8)
            rows.append(np.concatenate([a, gap, b], 1))
    W = max(r.shape[1] for r in rows)
    sheet = np.concatenate([np.pad(r, ((2, 2), (0, W - r.shape[1]), (0, 0))) for r in rows], 0)
    p = os.path.join(ROOT, 'work', 'gfx', '오프닝지명_미리보기_%s.png' % key)
    Image.fromarray(sheet).resize((sheet.shape[1] * 4, sheet.shape[0] * 4), Image.NEAREST).save(p)
    return p


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for k in (sys.argv[1:] or ['nanum']): print(preview(k))
