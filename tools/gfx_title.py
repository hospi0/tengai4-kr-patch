# -*- coding: utf-8 -*-
r"""타이틀(TITLEFNT.BIN = 팔레트 0x200 + Gage BPE(배치표 64×28 2워드 0x1C00 + 8bpp 칸 0x18000)) 한글 로고 넣기 (2026-11-29)
원래 번호 화면(풀린 자료) 위에 gfx_title_torai.title() 의 로고 영역만 새 번호로 → 칸 다시 묶기(같은 칸 공유, 뒤집기 안 씀) → BPE 원본 크기 안.
  python tools/gfx_title.py → 크기·왕복 검산"""
import os, struct, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bpe, gfx_title_torai as GT


TERM = bytes.fromhex('fe7ffeff0000')
CELLS_OFF = None
SEEK_SITES = ((39, 0x9BE4), (47, 0x2B4C))   # PROGRAM.BIN (묶음 항목, 모듈 안 위치) — 원래 값 0xB6A


def blocks(d):
    """BPE 블록마다 (사전 길이, 자료 길이, 풀린 길이)"""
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
        size = (d[p] << 8) | d[p + 1]; p += 2; dl = p - st; n = 0
        for i in range(size):
            st_ = [d[p + i]]
            while st_:
                x = st_.pop()
                if left[x] == x: n += 1
                else: st_ += [right[x], left[x]]
        p += size; out.append((dl, size, n))
    return out


def orig():
    t = open(os.path.join(ROOT, 'work', 'disc1', 'TITLEFNT.BIN'), 'rb').read()
    raw = bpe.decompress(t[0x200:]); img = np.zeros((224, 320), np.uint8)
    for cy in range(28):
        for cx in range(40):
            w0, w1 = struct.unpack_from('>HH', raw, (cy * 64 + cx) * 4)
            px = np.frombuffer(raw, np.uint8, 64, 0x1C00 + w1 * 0x20).reshape(8, 8)
            if (w0 >> 14) & 1: px = px[:, ::-1]
            if (w0 >> 15) & 1: px = px[::-1]
            img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8] = px
    return t, raw, img


def make():
    t, raw, img = orig()
    _, new, _, logo = GT.title()
    # ★받은 그림의 자잘한 질감(확대 잡음)이 팔레트로 줄면 화소마다 튀어 지저분+압축 커짐(0xd3d9 → 실기 타이틀 크래시, 11-29)
    #   → 원본 해상도에서 중간값 9 로 질감만 지우고(가장자리 유지) 넓이 평균(BOX)으로 줄인 뒤 팔레트에 맞춤. (다수결 방식은 «지저분한 쓰레기» 반려)
    from PIL import Image, ImageFilter
    big = Image.open(os.path.join(GT.G, '받음_타이틀_한글.png')).convert('RGB').filter(ImageFilter.MedianFilter(9))
    q = GT.quant(np.array(big.resize((320, 224), Image.BOX)).astype(int), GT.pal_rgb(t[:0x200]), list(range(1, 256)))
    out = img.copy(); out[logo] = q[logo]
    # 국소 손질(하스피 11-29 «y 위쪽 점만 없애줘» → «지운 점 주위색이 너무 티난다»):
    #   점(분홍) + 그 바로 둘레의 어두운 그림자만 지울 범위 → 바깥 둘레 실제 화소에서 안으로 번지게 채우고, 둘레에 쓰인 팔레트 색으로만 맞춤
    pal = GT.pal_rgb(t[:0x200]); rgb = pal[out].astype(float)
    box = np.zeros(out.shape, bool); box[142:149, 180:187] = True
    pink = box & (rgb[..., 2] > rgb[..., 1])
    near = np.zeros_like(pink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): near |= np.roll(np.roll(pink, dy, 0), dx, 1)
    hole = pink | (near & box & (rgb.sum(-1) < 330))
    ring = np.zeros_like(hole)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): ring |= np.roll(np.roll(hole, dy, 0), dx, 1)
    ring &= ~hole
    f = rgb.copy(); f[hole] = rgb[ring].mean(0)
    for _ in range(200):                                   # 번지기(라플라스 채움)
        av = (np.roll(f, 1, 0) + np.roll(f, -1, 0) + np.roll(f, 1, 1) + np.roll(f, -1, 1)) / 4
        f[hole] = av[hole]
    cols = sorted(set(out[ring].tolist()))
    P = pal[cols].astype(float)
    for y, x in zip(*np.nonzero(hole)):
        out[y, x] = cols[int(((P - f[y, x]) ** 2).sum(1).argmin())]
    # ★원본 조각 번호 보존(11-29 빌드 6: PRESS START 깜빡임 = 모듈 표 0x06089BE8/0x06089C88 가 원본 조각 번호로 배치표 행 23~24 를 덮어씀,
    #   #47 모듈은 조각만 풀어 따로 씀) → 바뀌지 않은 칸은 원래 배치 그대로, 바뀐 칸만 «아무도 안 쓰는 번호» 에 새 조각(모자라면 로고 칸 전용이던 번호)
    mp = bytearray(raw[:0x1C00]); cells = bytearray(raw[0x1C00:])
    mod = open(os.path.join(ROOT, 'work', 'prog_title.bin'), 'rb').read()
    table = {struct.unpack_from('>HH', mod, o + i * 4)[1] // 2 for o in (0x9BE8, 0x9C88) for i in range(40)}
    used_keep, used_logo, changed = set(), set(), []
    for cy in range(28):
        for cx in range(40):
            w0, w1 = struct.unpack_from('>HH', raw, (cy * 64 + cx) * 4)
            if (out[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8] == img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]).all(): used_keep.add(w1 // 2)
            else: used_logo.add(w1 // 2); changed.append((cy, cx))
    nslot = len(cells) // 64
    free = sorted(k for k in used_logo if k not in used_keep and k not in table)          # 로고 칸 전용이던 원본 번호 먼저(압축 크기)
    free += [k for k in range(1, nslot) if k not in used_keep and k not in table and k not in used_logo and not any(raw[0x1C00 + k * 64:0x1C00 + k * 64 + 64])]   # 다음은 비어 있던 번호
    seen = {}
    for cy, cx in changed:
        c = out[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8].tobytes()
        if c not in seen:
            if not free: raise SystemExit('빈 조각 번호 부족')
            k = free.pop(0); seen[c] = k; cells[k * 64:(k + 1) * 64] = c
        struct.pack_into('>HH', mp, (cy * 64 + cx) * 4, 0x0010, seen[c] * 2)
    k = len(seen)
    nraw = bytes(mp) + bytes(cells)
    # ★게임 규약(원본 실측, 11-29 첫 실기 화면 깨짐): 블록은 풀려서 2,048 B 이하 · 배치표와 칸을 따로 끊음 · 끝에 빈 종료 블록(fe 7f fe ff 00 00)
    cm = bpe.compress(nraw[:0x1C00], 2048)
    c = cm + bpe.compress(nraw[0x1C00:], 2048) + TERM
    global CELLS_OFF
    CELLS_OFF = 0x200 + len(cm)        # ★게임은 배치표 다 푼 뒤 이 파일 위치로 seek(모듈 상수, 원본 0xB6A) — 빌더가 PROGRAM #39 +0x9BE4 · #47 +0x2B4C 를 고침(11-29 빌드 5 검은 화면)
    # 원본 크기 이하로 둠(안전). ※빌드 4·5 크래시의 진짜 원인은 크기가 아니라 칸 seek 상수(CELLS_OFF) — 파일은 CD 에서 조금씩 읽음(0x0601045C), RAM 통째 적재 아님.
    if len(c) > (len(t) - 0x200) + 0x800: raise SystemExit('TITLEFNT 압축이 원본+0x800 초과 (%#x) — 확인 필요' % len(c))   # 스트림 읽기라 RAM 제약은 없음(11-29 확인), 크게 불어나면 멈춰서 봄
    assert t.endswith(TERM) and bpe.decompress(c) == nraw
    assert max(n for _, _, n in blocks(c)) <= 2048, '풀린 블록이 2048 초과'
    new_file = t[:0x200] + c
    return t, new_file, k, out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    t, nf, n, out = make()
    print('칸 %d개 · 원본 파일 %#x → 새 %#x' % (n, len(t), len(nf)))
