# -*- coding: utf-8 -*-
r"""그림 글자 → 빌더 입력 (2026-11-29)
이름판(큰 40×24·작은 32×16, AUTO 제외)·攻防早 표지를 한글로 그려 RLE(0x060B28CA 형식)로 압축 → [(원본 RLE 바이트, 새 RLE 바이트, 이름)].
빌더가 모든 모듈에서 원본 바이트를 그대로 찾아 바꾼다(제자리·넘치면 포인터 고쳐 옮김).
글꼴 = 고운바탕 Bold, 큰 판·작은 판 같은 글꼴, 회색 단계 b~f + 바깥 1px 테두리(하스피 11-29 «원본처럼 부드럽게 고해상도»)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx_names as G, gfx_names2 as G2
FONT = G2.FD + r'\gowunbatang\GowunBatang-Bold.ttf'


def blobs():
    m = G.mod0(); out = []
    for start, W, H, tag in ((0x060CA089, 40, 24, '큰 이름판'), (0x060C96CE, 32, 16, '작은 이름판')):
        o = start - G.BASE
        for k in range(10):
            img, e = G.rle_dec(m, o)
            if G.NAMES_KO[k]:
                new = G2.name_img(G.NAMES_KO[k], FONT, img.shape[1], img.shape[0])
                nb = G.rle_enc(new)
                assert (G.rle_dec(nb, 0)[0] == new).all(), '왕복 실패'
                out.append((m[o:e], nb, '%s %s→%s' % (tag, G.NAMES_JP[k], G.NAMES_KO[k])))
            o = e
    o = 0x060C933B - G.BASE; kof, e = G.rle_dec(m, o)
    nb = G.rle_enc(G.kof_ko(kof)); out.append((m[o:e], nb, '攻防早→공방속'))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for a, b, t in blobs(): print('%-24s 원본 %4d B → 새 %4d B' % (t, len(a), len(b)))
