# -*- coding: utf-8 -*-
r"""VDP1 스프라이트 압축(니블 RLE, 해제 0x0609C726 / 크기 0x0609C6E6) (2026-11-29)
머리 u16 BE 종류(0,3 → 단위 0x80 B / 1,2,4 → 0x20 B), u16 BE 단위 수. 뒤는 16비트 BE 워드 MSB 우선 비트열:
  니블 값 4비트 → 반복 길이: 1비트≠0 →1 / 2비트≠0 →n+1 / 4비트≠0 →n+4 / 8비트≠0 →n+0x13 / 12비트≠0 →n+0x112 / 16비트 →n+0x1111(추정)
  풀린 니블은 상위부터 u32 에 채워 순서대로 씀(= 바이트 순서 그대로)."""
import struct


class Bits:
    def __init__(s, d, o): s.d = d; s.o = o; s.n = 0; s.v = 0

    def get(s, k):
        while s.n < k:
            s.v = (s.v << 16) | (s.d[s.o] << 8) | s.d[s.o + 1]; s.o += 2; s.n += 16
        s.n -= k; r = (s.v >> s.n) & ((1 << k) - 1); s.v &= (1 << s.n) - 1
        return r


def runlen(b):
    if b.get(1): return 1
    for k, add in ((2, 1), (4, 4), (8, 0x13), (12, 0x112)):
        n = b.get(k)
        if n: return n + add
    return b.get(16) + 0x1111


def decode(d, o):
    kind, cnt = struct.unpack_from('>HH', d, o)
    if kind not in (0, 1, 2, 3, 4): raise ValueError('kind')
    unit = 0x80 if kind in (0, 3) else 0x20
    total = cnt * unit * 2; b = Bits(d, o + 4); nib = []; 
    while len(nib) < total:
        v = b.get(4); r = runlen(b)
        nib += [v] * r
    nib = nib[:total]
    out = bytes((nib[i] << 4) | nib[i + 1] for i in range(0, total, 2))
    return out, b.o, kind


def encode(data, kind=1):
    """data → 압축(머리 포함). 반복 길이는 해제기 규칙대로, 워드 단위로 끝을 채움."""
    unit = 0x80 if kind in (0, 3) else 0x20
    assert len(data) % unit == 0
    nib = []
    for x in data: nib += [x >> 4, x & 15]
    bits = []

    def put(v, k): bits.extend((v >> (k - 1 - i)) & 1 for i in range(k))
    i = 0
    while i < len(nib):
        v = nib[i]; r = 1
        while i + r < len(nib) and nib[i + r] == v and r < 0x1111: r += 1   # 16비트 갈래(덧셈값 미확인)는 안 씀
        put(v, 4)
        if r == 1: put(1, 1)
        elif r <= 4: put(0, 1); put(r - 1, 2)
        elif r <= 19: put(0, 3); put(r - 4, 4)
        elif r <= 0x112: put(0, 7); put(r - 0x13, 8)
        else: put(0, 15); put(r - 0x112, 12)
        i += r
    while len(bits) % 16: bits.append(0)
    out = bytearray(struct.pack('>HH', kind, len(data) // unit))
    for j in range(0, len(bits), 8): out.append(int(''.join(map(str, bits[j:j + 8])), 2))
    return bytes(out)
