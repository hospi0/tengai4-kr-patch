# -*- coding: utf-8 -*-
"""받은 스테이트 화면 글자가 0KRNL 12x12 글꼴로 그려졌는지 — VDP2 VRAM 8bpp 비트맵(폭 512/1024)에서 글자 모양 찾기
SJIS→글꼴 번호 = 0KRNL 0x0604A000 u16 표[code-0x8100] - 0x100 (0x8100~0x987E 만, 커널 060205D4), 글꼴 0x123BC 부터 18B
python tools/screen_font_check.py <work/mem/이름> 글자들"""
import sys, struct, numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv
sys.stdout.reconfigure(encoding='utf-8')
K = open('work/disc1/0KRNL.BIN', 'rb').read(); TAB = 0x0604A000 - 0x06010000; FST = 0x123BC


def gidx(ch):
    c = int.from_bytes(ch.encode('cp932'), 'big')
    return struct.unpack_from('>H', K, TAB + 2 * (c - 0x8100))[0] - 0x100


def bits(ch):
    i = gidx(ch); return np.unpackbits(np.frombuffer(K[FST + i * 18:FST + i * 18 + 18], np.uint8)).reshape(12, 12).astype(bool)


v = open(sys.argv[1] + '/VDP2_VRAM.bin', 'rb').read()
for ch in sys.argv[2]:
    g = bits(ch); found = []
    raw = np.frombuffer(v, np.uint8)
    for W in (512, 1024):
        a = raw.reshape(-1, W); win = swv(a, (12, 12))
        c0 = win[:, :, g]                      # 글자 화소 값들
        same = (c0 == c0[:, :, :1]).all(axis=2) & (c0[:, :, 0] != 0)
        off = win[:, :, ~g]
        ok = same & ~(off == c0[:, :, :1]).any(axis=2)
        for y, x in np.argwhere(ok)[:3]: found.append('W%d @%05X (y%d x%d) 색%02X' % (W, y * W + x, y, x, a[y, x:x+12][g[0]].tolist()[0] if g[0].any() else 0))
    print(ch, found or '없음')
