# -*- coding: utf-8 -*-
r"""모듈 RLE 밖 그림 → 빌더 입력 (2026-11-29)
같은 길이 제자리 바꾸기만: [(원본 바이트, 새 바이트, 이름, 기대 사본 수)]. 빌더가 결과 파일(AREA_*·ENGISPR)에서 원본을 찾아 바꾸고 사본 수를 검산.
  오프닝 지명 d0220·d1010(.spr 압축 자료, 나눔고딕 굵게 — 하스피 11-29) : 사본 3곳씩(디스크1 AREA_01/02 + 디스크1·2 ENGISPR)
  都来 판(AREA_02 #46 모듈 안 512폭 비트맵, 하스피 그림 글자만 합침 — 11-29 «완벽해») : 1곳
  타이틀(TITLEFNT.BIN)은 그림 확정 전이라 아직 없음."""
import os, struct, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import nibrle, gfx_opening as GO, gfx_title_torai as GT

OPEN_FONT = 'nanumb'


def blobs():
    out = []
    e = open(os.path.join(ROOT, 'work', 'disc1', 'ENGISPR.MDT'), 'rb').read(); ents = GO.entries(e)
    for name in GO.JOBS:
        off, sz = ents[name]; d = e[off:off + sz]
        oc, nc, npix = GO.new_spr(d, name, OPEN_FONT)
        assert len(nc) <= len(oc), '%s 압축이 원본보다 큼' % name
        assert nibrle.decode(nc, 0)[0] == npix, '%s 왕복 실패' % name
        out.append((oc, nc + bytes(len(oc) - len(nc)), '오프닝 지명 %s' % name, 3))
    m = open(os.path.join(ROOT, 'work', 'a02_m46.bin'), 'rb').read()
    _, new, _, _ = GT.torai()
    full = np.frombuffer(m[0x4a84:0x4a84 + 512 * 224], np.uint8).reshape(224, 512).copy()
    full[:, :320] = new
    out.append((m[0x4a84:0x4a84 + 512 * 224], full.tobytes(), '都来 판', 1))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for a, b, t, n in blobs(): print('%-22s %6d B · 바뀐 바이트 %d · 기대 사본 %d' % (t, len(a), sum(x != y for x, y in zip(a, b)), n))
