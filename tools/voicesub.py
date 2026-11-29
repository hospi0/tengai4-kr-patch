# -*- coding: utf-8 -*-
r"""오프닝 0번 음성(검은 화면, 문자열 없음) 자막 훅 (2026-11-29)
흐름(AREA_01 #0 함수 0x06096D04): 지명 스프라이트(d0220) 띄움 → 음성 0xA8D(지명 낭독) → 240프레임 → 지명 지움 → **음성 0** → 대기 → 정리.
음성 호출 = JSR 0x060A93E2(문맥, 번호, r6, r7, 스택 1) — 리터럴 0x06096E78 은 이 두 호출만 씀 → 리터럴을 스텁 주소로.
스텁: 번호 ≠ 0 이면 원래 함수로 바로 넘김. 0 이면 지명과 같은 API 로 자막 스프라이트(.spr) 띄움 → 원래 음성 0 → 0x060A9144(음성 끝 대기, 변수 0x060C51C8 ≠ 0xFF 동안)
      → 서서히 지움 → 대기 → 물체 삭제(0x06098D88)·VDP1 자리 해제(0x0609AFD6)·묶음 해제(0x0609B23C).
스텁·.spr 은 모듈 0 의 BSS 끝(0x060DCC80) 뒤에 붙임(오프닝 스테이트 2장에서 0x060DCC80~0x06100000 전부 0).
.spr = d0220 꼴(머리 0x28 + 조각 16 B + 끝 0x80000000 + 애니 8 B + 팔레트 0x20 + nibrle 종류 4).
  python tools/voicesub.py → work/gfx/오프닝자막_미리보기.png"""
import os, struct, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import nibrle, gfx_opening as GO
from sh2asm import A

BASE = 0x06080000
LIT_VOICE = 0x06096E78                  # 음성 함수 리터럴(원래 0x060A93E2)
VOICE = 0x060A93E2
F_SLOT, F_GRP, F_OBJ = 0x0609B3B4, 0x0609B4AC, 0x06098D34
F_SPR, F_SLOTSET, F_GRPSET, F_POS = 0x060A667C, 0x060A66A4, 0x060A66D4, 0x060A67FE
F_6572, F_6704, F_673E, F_SHOW = 0x060A6572, 0x060A6704, 0x060A673E, 0x06098E8E
F_FADE, F_WAIT = 0x060A043C, 0x060A9144
F_DEL, F_SLOTFREE, F_GRPFREE = 0x06098D88, 0x0609AFD6, 0x0609B23C
LINES = ['잘 들어라, 라이진. 여기가 예언의 마을이다.', '조심해라. 아이들을 울타리 밖으로 내보내선 안 된다.']
FONT = 'nanumb'                         # 오프닝 지명과 같은 글꼴(하스피 11-29)
OX, OY = 128, 96                        # 물체 원점(지명 조각 좌표로 역산: 화면 = 원점 + 조각 x,y)
Y0 = 82                                 # 첫 줄 조각 y(화면 178) — 둘째 줄 +18. ★화면 160~176 은 페이드로 검게 된 지명 조각(정리 전까지 살아 있고 자막보다 뒤에 그려짐)이 덮음(11-30 스테이트 확인)


def d0220():
    e = open(os.path.join(ROOT, 'work', 'disc1', 'ENGISPR.MDT'), 'rb').read(); off, sz = GO.entries(e)['d0220.spr']
    return e[off:off + sz]


def make_spr():
    src = d0220(); pal = src[0x94:0xB4]; anim = src[0x8C:0x94]; rec0 = src[0x28:0x38]
    imgs = []
    for t in LINES:
        w = 8
        while True:
            try: img = GO.render(t, w, 16, FONT); break
            except SystemExit: w += 8
            if w > 312: raise SystemExit('자막 줄이 너무 김: %s' % t)
        imgs.append(img)
    pix = bytearray(); recs = b''
    for k, img in enumerate(imgs):
        h, w = img.shape; co = len(pix) // 8
        fl = img.flatten(); pix += bytes((fl[0::2] << 4) | fl[1::2])
        x = 160 - OX - w // 2; y = Y0 + 18 * k
        recs += rec0[:4] + rec0[4:6] + struct.pack('>HBBhh', co, w // 8, h, x, y) + rec0[14:16]
    while len(pix) % 0x20: pix.append(0)
    comp = nibrle.encode(bytes(pix), 4)
    assert nibrle.decode(comp, 0)[0] == bytes(pix)
    n = len(imgs); hdr_end = 0x28; rec_end = hdr_end + 16 * n
    anim_o = rec_end + 4; pal_o = anim_o + 8; dat_o = pal_o + 0x20
    total = dat_o + len(comp); total += (-total) % 4
    h = bytearray(src[:0x28])
    struct.pack_into('>IIII', h, 0, 0x10, pal_o, dat_o, total)
    struct.pack_into('>IIIIII', h, 0x10, 0x18, 0x20, 0x28, 0, anim_o, 0)
    spr = bytes(h) + recs + struct.pack('>I', 0x80000000) + anim + pal + comp
    spr += bytes(total - len(spr))
    return spr, imgs, pal


def stub(base, spr_addr):
    a = A(base)
    w = a.w
    def call(fn): a.ld(0, fn); w(0x400B, 0x0009)          # jsr @r0 ; nop
    # 번호 ≠ 0 → 원래 함수로 꼬리 점프(호출자가 쌓은 스택 인자 그대로)
    n = [0]
    def far_if_eq(target):                                # T=1 이면 먼 라벨로: bf 건너뜀 + bra
        n[0] += 1; k = 'sk%d' % n[0]; a.br('bf', k); a.br('bra', target); w(0x0009); a.L(k)
    w(0x6053)                                             # mov r5,r0
    w(0x8800)                                             # cmp/eq #0,r0
    a.br('bt', 'main')
    a.ld(0, VOICE); w(0x402B, 0x0009)                     # 번호 ≠ 0: jmp 원래 함수
    a.L('main')
    w(0x4F22)                                             # sts.l pr,@-r15
    for rn in (8, 9, 10, 11, 12, 13, 14): w(0x2F06 | (rn << 4))   # mov.l rn,@-r15
    w(0x6843, 0x6963, 0x6A73)                             # r8=r4 문맥 · r9=r6 · r10=r7
    w(0x5EF8)                                             # mov.l @(32,r15),r14  (호출자 스택 인자)
    # slot = F_SLOT(spr)
    a.ld(4, spr_addr); call(F_SLOT); w(0x6B03)            # mov r0,r11
    w(0x60B3, 0x88FF); far_if_eq('plain')         # mov r11,r0 (자리 번호)                # slot == 0xFF → 자막 없이
    a.ld(4, spr_addr); w(0xE5FF, 0xE6FF, 0xE700); call(F_GRP); w(0x6C03)   # r12 = grp
    w(0x60C3, 0x88FF); far_if_eq('freeslot')
    call(F_OBJ); w(0x6D03)                                # r13 = obj
    w(0x60D3, 0x88FF); far_if_eq('freegrp')
    w(0x64D3); a.ld(5, spr_addr); call(F_SPR)
    w(0x64D3, 0x65B3); call(F_SLOTSET)
    w(0x64D3, 0x65C3); call(F_GRPSET)
    w(0x64D3); a.ld(5, 0x80); a.ld(6, 0xC0); call(F_POS)   # 지명과 같은 원점 (0x80, 0xC0)
    w(0x64D3, 0xE500); call(F_6572)
    w(0x64D3, 0xE501); call(F_6704)
    w(0x64D3, 0xE503); call(F_673E)
    w(0x64D3); call(F_SHOW)
    # 서서히 띄움: F_FADE(grp, 0, 2, 32) 스택 [@r15=32, @4=0]  (지명과 같은 인자)
    w(0xE300, 0x2F36, 0xE320, 0x2F36, 0x64C3, 0xE500, 0xE602, 0xE720); call(F_FADE); w(0x7F08)
    # 원래 음성 0
    w(0x2FE6, 0x6483, 0xE500, 0x6693, 0x67A3); call(VOICE); w(0x7F04)
    call(F_WAIT)                                          # 음성 끝까지
    # 서서히 지움: F_FADE(grp, 0, 8, 32) 스택 [@r15=0, @4=32]
    w(0xE320, 0x2F36, 0xE300, 0x2F36, 0x64C3, 0xE500, 0xE608, 0xE720); call(F_FADE); w(0x7F08)
    call(F_WAIT)
    w(0x64D3); call(F_DEL)
    w(0x64B3); call(F_SLOTFREE)                           # 원래 함수와 같은 순서: 물체 → 자리 → 묶음
    w(0x64C3); call(F_GRPFREE)
    a.br('bra', 'out'); w(0x0009)
    a.L('freegrp'); w(0x64C3); call(F_GRPFREE)            # 준비 실패: 해제 뒤 음성만
    a.L('freeslot'); w(0x64B3); call(F_SLOTFREE)
    a.L('plain')                                          # 자막 못 띄우면 음성만
    w(0x2FE6, 0x6483, 0xE500, 0x6693, 0x67A3); call(VOICE); w(0x7F04)
    a.L('out')
    for rn in (14, 13, 12, 11, 10, 9, 8): w(0x60F6 | (rn << 8))   # mov.l @r15+,rn
    w(0x4F26, 0x000B, 0x0009)                             # lds.l @r15+,pr ; rts ; nop
    return a.build()


def patch(m):
    """AREA_01 #0 모듈 바이트(빌더 결과) → 자막 훅을 넣은 모듈"""
    m = bytearray(m)
    assert m[20:24] == b'PRG0' and struct.unpack_from('>I', m, LIT_VOICE - BASE)[0] == VOICE, '음성 리터럴이 원본과 다름'
    total = struct.unpack_from('>I', m, 16)[0]
    if len(m) < total: m += bytes(total - len(m))
    m += bytes((-len(m)) % 4)
    spr, _, _ = make_spr()
    spr_addr = BASE + len(m); m += spr
    code_addr = BASE + len(m); code = stub(code_addr, spr_addr); m += code
    nt = (len(m) + 15) & ~15
    assert BASE + nt <= 0x06100000
    struct.pack_into('>I', m, 0, len(m)); struct.pack_into('>I', m, 16, nt)
    struct.pack_into('>I', m, LIT_VOICE - BASE, code_addr)
    return bytes(m), spr_addr, code_addr, len(spr), len(code)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    spr, imgs, pal = make_spr()
    p = [struct.unpack_from('>H', pal, 2 * i)[0] for i in range(16)]
    rgb = np.array([((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8) for c in p], np.uint8)
    scr = np.zeros((224, 320, 3), np.uint8)
    for k, img in enumerate(imgs):
        h, w = img.shape; x = 160 - w // 2; y = OY + Y0 + 18 * k
        sub = rgb[img]; mask = img > 0; scr[y:y + h, x:x + w][mask] = sub[mask]
    Image.fromarray(scr).resize((960, 672), Image.NEAREST).save(os.path.join(ROOT, 'work', 'gfx', '오프닝자막_미리보기.png'))
    print('.spr %d B, 줄 폭' % len(spr), [i.shape[1] for i in imgs])
    b = open(os.path.join(ROOT, 'work', 'disc1', 'AREA_01.BIN'), 'rb').read(); s, z = struct.unpack_from('>II', b, 0)
    nm, sa, ca, ls, lc = patch(b[s * 2048:s * 2048 + z]); print('spr @%#x · 스텁 @%#x (%d B) · 모듈 %#x → %#x' % (sa, ca, lc, z, len(nm)))
