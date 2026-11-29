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
    full[:, :320] = GT.add_sub(new)                      # 정지 화면에만 음성 자막(깃발 텍스처는 아래에서 자막 없이)
    out.append((m[0x4a84:0x4a84 + 512 * 224], full.tobytes(), '都来 판', 1))
    # 같은 그림의 «깃발» 텍스처 사본(하스피 11-29 «동영상보다는 폴리곤 텍스쳐») — 모듈 +0x24A84 = u16 가로 320·세로 224 + 8bpp 32×16 칸 140개(가로 10칸, 줄 우선)
    #   0x06080528 이 칸마다 팔레트(+0x4884)로 RGB 바꿔 VDP1 변형 스프라이트 텍스처로 올림 → 첫 비트맵만 바꾸면 깃발은 원본 都来
    T = 0x24A88; tiles = np.ascontiguousarray(new.reshape(14, 16, 10, 32).transpose(0, 2, 1, 3)).tobytes()
    assert m[0x24A84:0x24A88] == bytes.fromhex('014000e0') and len(tiles) == 140 * 512
    orig_t = np.frombuffer(m[T:T + 140 * 512], np.uint8).reshape(14, 10, 16, 32).transpose(0, 2, 1, 3).reshape(224, 320)
    assert (orig_t == np.frombuffer(m[0x4a84:0x4a84 + 512 * 224], np.uint8).reshape(224, 512)[:, :320]).all(), '깃발 칸 사본 ≠ 첫 비트맵'
    out.append((m[T:T + 140 * 512], tiles, '都来 깃발 텍스처(칸 순서)', 1))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for a, b, t, n in blobs(): print('%-22s %6d B · 바뀐 바이트 %d · 기대 사본 %d' % (t, len(a), sum(x != y for x, y in zip(a, b)), n))
