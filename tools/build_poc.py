# -*- coding: utf-8 -*-
r"""PoC 1·2 (2026-11-29, 하스피 «poc ㄱ») — 1장만
  PoC1 글꼴·대사: 0KRNL 12×12 글꼴의 드문 한자 칸에 한글(갈무리11 12px) 덮기 + AREA_01 모듈0 `もういいかい！` 두 곳(0x451E4·0x4524C)을
       같은 자리에 짧은 한글로.
  PoC2 공간: 위 두 문장을 가리키는 u32 포인터만 «모듈 총크기 끝 뒤 풀»(0x06080000+총크기)의 긴 한글로 돌림 → 화면에 (가)/(나) 긴 문장이
       나오면 풀이 살아 있다는 뜻. 모듈 파일 = 원본 + 0(BSS 자리) + 풀, 머리 +0 크기·+16 총크기 갱신.
       모듈이 커져 원래 자리를 넘으므로 AREA_01.BIN 끝에 덧붙이고 묶음 표 0번 LBA 를 고침.
  디스크: 커진 AREA_01.BIN 은 트랙 1 끝 고정 자리(마지막 파일 TEN4_BIB 뒤)로 옮기고 DUMMY.DA LBA·PVD 볼륨 크기 밀기
       (소울 해커즈 build.py write_disc 방식). 0KRNL 은 제자리.
  python tools/build_poc.py           → 검사만
  python tools/build_poc.py --write [--install]   ⛔하스피 허락 받고"""
import hashlib, os, shutil, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from iso import Disc, ROMS
from cdrom_ecc import recalc_sector
sys.stdout.reconfigure(encoding='utf-8')
F_DIR = r'F:\hospi\roms\ss roms\Tengai Makyou - Daiyon no Mokushiroku - The Apocalypse IV (Japan) (Disc 1)'
POSTGAP = 150
BASE = 0x06080000
KR_BASE = 0x06010000; FONT = 0x123BC; TAB = 0x3A000          # 0KRNL 파일 안 자리
GAL = ImageFont.truetype(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf', 12)

# 한글 → 덮을 한자 칸(1수준 끝쪽, 원문 대사에 안 쓰이는 것을 survey 로 확인한 뒤 고름)
SHORT = '다 숨었니！'
# v2(하스피 실기 11-29: 0D 뒤 줄이 앞줄 위에 겹침 — 음성 대사 경로는 0D=CR 만, 원문 음성 대사는 줄을 0A 로) →
#    줄바꿈 (가) 0A · (나) FF 0A, 띄어쓰기 반각 0x20(전각 공백은 3단위라 넓음)
LONG_A = '（가）다 숨었니? 이제 찾으러 간다!\n다 셀 때까지 꼼짝 말고 있어!'
LONG_B = '（나）다 숨었니? 이제 찾으러 간다!\f\n다 셀 때까지 꼼짝 말고 있어!'


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''): h.update(c)
    return h.hexdigest()


def glyph18(ch):
    im = Image.new('L', (16, 16), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'; dr.text((0, 0), ch, font=GAL, fill=255)
    a = np.array(im) > 0
    assert not a[:, 12:].any() and not a[0].any() and not a[13:].any(), ('12×12 밖 잉크', ch)
    bits = ''.join('1' if a[y, x] else '0' for y in range(1, 13) for x in range(12))
    return int(bits, 2).to_bytes(18, 'big')


def used_codes():
    """원문 대사(두 장 고유 조각)에 쓰인 SJIS 2바이트 코드"""
    s = set()
    for l in open(os.path.join(ROOT, 'work', 'survey', 'all_runs_unique.txt'), encoding='utf-8'):
        for c in l:
            try: b = c.encode('cp932')
            except UnicodeEncodeError: continue
            if len(b) == 2: s.add(int.from_bytes(b, 'big'))
    return s


def kmap_for(chars, krnl):
    used = used_codes(); cand = []
    for code in range(0x987E, 0x889F, -1):
        lo = code & 0xFF
        if lo < 0x40 or lo == 0x7F or lo > 0xFC or code in used: continue
        t = struct.unpack_from('>H', krnl, TAB + 2 * (code - 0x8100))[0]
        if t < 0x100: continue
        cand.append((code, t - 0x100))
    ks = sorted({c for c in chars if '가' <= c <= '힣'})
    assert len(cand) >= len(ks)
    return {ch: cand[i] for i, ch in enumerate(ks)}


def enc(t, km):
    out = b''
    for ch in t:
        if ch in km: out += km[ch][0].to_bytes(2, 'big')
        elif ch == '\r': out += b'\x0d'
        elif ch == '\n': out += b'\x0a'
        elif ch == '\f': out += b'\xff'
        elif ch == ' ': out += '　'.encode('cp932') if t is SHORT else b' '
        else: out += ch.encode('cp932')
    return out


def build():
    D = Disc(1)
    krnl = bytearray(D.read('/0KRNL.BIN')); area = bytearray(D.read('/AREA_01.BIN'))
    km = kmap_for(SHORT + LONG_A + LONG_B, krnl)
    for ch, (code, gi) in km.items():
        krnl[FONT + gi * 18:FONT + gi * 18 + 18] = glyph18(ch)
    # 모듈 0
    lba0, sz0 = struct.unpack_from('>II', area, 0); m = bytearray(area[lba0 * 2048:lba0 * 2048 + sz0])
    assert m[20:24] == b'PRG0' and struct.unpack_from('>I', m, 0)[0] == sz0
    total = struct.unpack_from('>I', m, 16)[0]
    jp = 'もういいかい！'.encode('cp932') + b'\xff\x0a\x00'
    spots = [0x451E4, 0x4524C]
    for o in spots: assert m[o:o + len(jp)] == jp, ('원문 다름', hex(o), m[o:o + len(jp)].hex())
    short = enc(SHORT, km) + b'\xff\x0a\x00'; assert len(short) <= len(jp)
    for o in spots: m[o:o + len(jp)] = short.ljust(len(jp), b'\0')
    # 풀
    pool = b''; pa = {}
    for o, t in zip(spots, (LONG_A, LONG_B)):
        pa[o] = BASE + total + len(pool); pool += enc(t, km) + b'\xff\x0a\x00'; pool += bytes((-len(pool)) % 4)
    refs = {}
    for o in spots:
        v = struct.pack('>I', BASE + o); hits = [i for i in range(0, len(m) - 3, 2) if m[i:i + 4] == v]
        assert hits, ('포인터 없음', hex(o)); refs[o] = hits
        for i in hits: struct.pack_into('>I', m, i, pa[o])
    nm = bytes(m) + bytes(total - len(m)) + pool
    new_total = (len(nm) + 15) & ~15
    assert BASE + new_total < 0x06100000
    nm = bytearray(nm); struct.pack_into('>I', nm, 0, len(nm)); struct.pack_into('>I', nm, 16, new_total)
    # 묶음: 모듈 0 을 끝에 덧붙이고 표 0번 LBA 갱신
    end_lba = (len(area) + 2047) // 2048
    area = area + bytes(end_lba * 2048 - len(area)) + bytes(nm)
    struct.pack_into('>II', area, 0, end_lba, len(nm))
    print('한글 칸', {k: (hex(v[0]), v[1]) for k, v in km.items()})
    print('포인터', {hex(k): [hex(BASE + i) for i in v] for k, v in refs.items()}, '풀', {hex(k): hex(v) for k, v in pa.items()})
    print('모듈0 파일 %X → %X · 총크기 %X → %X (끝 %08X) · AREA_01 %d → %d B' % (sz0, len(nm), total, new_total, BASE + new_total, len(D.read('/AREA_01.BIN')), len(area)))
    return {'0KRNL.BIN': bytes(krnl), 'AREA_01.BIN': bytes(area)}


def bcd(x): return (x // 10) << 4 | (x % 10)


def mode1_sector(lba, data):
    mm = lba + 150; hdr = bytes([bcd(mm // 4500), bcd(mm // 75 % 60), bcd(mm % 75), 1])
    return recalc_sector(b'\x00' + b'\xff' * 10 + b'\x00' + hdr + data + bytes(288))


def write_disc(newfiles, move):
    n = 1; D = Disc(n); out_dir = os.path.join(ROOT, 'dist', 'build', 'disc1'); os.makedirs(out_dir, exist_ok=True)
    src_dir = os.path.dirname(ROMS[n]); t1 = os.path.join(out_dir, os.path.basename(ROMS[n]))
    for f in os.listdir(src_dir):
        if f != os.path.basename(ROMS[n]): shutil.copyfile(os.path.join(src_dir, f), os.path.join(out_dir, f))
    files = {p.strip('/'): (l, s) for p, l, s in D.files}
    nsec = os.path.getsize(ROMS[n]) // 2352
    base = max(l + (s + 2047) // 2048 for l, s in files.values() if l < nsec)
    assert nsec - base == POSTGAP and D.sec(base, POSTGAP) == bytes(POSTGAP * 2048)
    slot = {}; at = base
    for nm in move: k = (len(newfiles[nm]) + 2047) // 2048; slot[nm] = (at, k); at += k
    total = at - base
    with open(ROMS[n], 'rb') as src, open(t1, 'wb') as fh:
        left = base * 2352
        while left:
            c = src.read(min(left, 1 << 24)); fh.write(c); left -= len(c)
        for lba in range(base, base + total + POSTGAP): fh.write(mode1_sector(lba, bytes(2048)))
    dirty = set()

    def put(fh, lba, data):
        for i in range(0, len(data), 2048):
            fh.seek((lba + i // 2048) * 2352); sec = bytearray(fh.read(2352)); assert sec[15] == 1
            new = data[i:i + 2048].ljust(2048, b'\0')
            if sec[16:2064] == new: continue
            sec[16:2064] = new; fh.seek((lba + i // 2048) * 2352); fh.write(recalc_sector(bytes(sec))); dirty.add(lba + i // 2048)

    def dirrec(fh, name, lba=None, size=None):
        rl, ro = D.record(name); fh.seek(rl * 2352); sec = bytearray(fh.read(2352))
        if lba is not None: struct.pack_into('<I', sec, 16 + ro + 2, lba); struct.pack_into('>I', sec, 16 + ro + 6, lba)
        if size is not None: struct.pack_into('<I', sec, 16 + ro + 10, size); struct.pack_into('>I', sec, 16 + ro + 14, size)
        fh.seek(rl * 2352); fh.write(recalc_sector(bytes(sec))); dirty.add(rl)
    with open(t1, 'r+b') as fh:
        for name, nb in newfiles.items():
            lba, size = files[name]
            if name in slot:
                sl, k = slot[name]; put(fh, sl, nb); dirrec(fh, name, sl, len(nb))
            else:
                assert len(nb) == size, name
                old = D.sec(lba, (size + 2047) // 2048); full = nb + bytes(len(old) - len(nb))
                for i in range(0, len(full), 2048):
                    if full[i:i + 2048] != old[i:i + 2048]: put(fh, lba + i // 2048, full[i:i + 2048])
        cl, cs = files['DUMMY.DA']; dirrec(fh, 'DUMMY.DA', cl + total, None)
        fh.seek(16 * 2352); pvd = bytearray(fh.read(2352)); vs = struct.unpack_from('<I', pvd, 16 + 80)[0]
        struct.pack_into('<I', pvd, 16 + 80, vs + total); struct.pack_into('>I', pvd, 16 + 84, vs + total)
        fh.seek(16 * 2352); fh.write(recalc_sector(bytes(pvd))); dirty.add(16)
    print('  자리 LBA %d~%d(+%d) · 바뀐 섹터 %d · 트랙 01 md5 %s' % (base, base + total - 1, total, len(dirty), md5(t1)))
    # 검산
    import iso
    keep = iso.ROMS[1]; iso.ROMS[1] = t1
    try:
        D2 = Disc(1)
        for nm, nb in newfiles.items(): assert D2.read('/' + nm) == nb, ('검산 실패', nm)
        for p, l, s in D.files:
            if p.strip('/') not in newfiles and p != '/DUMMY.DA' and s < (1 << 22): assert D2.read(p) == D.read(p), ('바뀐 파일', p)
    finally: iso.ROMS[1] = keep
    print('  검산 통과(바뀐 2개 = 의도, 나머지 4MB 미만 파일 = 원본)')
    return out_dir, t1


if __name__ == '__main__':
    nf = build()
    if '--write' in sys.argv:
        out_dir, t1 = write_disc(nf, ['AREA_01.BIN'])
        if '--install' in sys.argv:
            dst = os.path.join(F_DIR, os.path.basename(t1))
            assert os.path.exists(dst), dst
            shutil.copyfile(t1, dst); print('  설치:', dst, md5(dst))
