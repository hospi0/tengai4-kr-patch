# -*- coding: utf-8 -*-
r"""전투 음성 188~190(문자열 없음) 자막 훅 — 전투 메시지 창에 띄움 (2026-11-29, docs §27)
BATTLE#0 0x06083100 = 전투 음성 차례 재생(표 0x060B9A60 = 188,189,190,0xFF · 차례 0x060B9A5C). 표[차례] 를
리터럴 0x060831F4(→ 0x060838D8 음성 재생, 이 함수만 씀)로 부름. 0x060838D8 = 디버그 printf → 0x0608394C(번호 준비)
→ 0x0608399A(재생 요청) → JMP 0x060A6978(음성 끝까지 프레임 대기). 작업(태스크) 문맥이라 대기 함수 불러도 됨.
스텁: 번호 188~190 이면 0x0608394C·0x0608399A 로 음성부터 틀고, 전투 메시지와 같은 길(창 없으면 0x0608B6F2 로 열고
0x0608B9AE 문자열 찍기)로 자막 → JMP 0x060A6978. 그 밖의 번호는 원래 함수로 바로.
스텁·문장 = 커널 글꼴 «안 쓰는 한자 칸» 여분 풀(상주, 빌더 XPOOL)에."""
import struct
from sh2asm import A

LIT = 0x060831F4                 # 음성 재생 함수 리터럴(원래 0x060838D8)
PLAY = 0x060838D8
F_PREP, F_REQ, F_WAITEND = 0x0608394C, 0x0608399A, 0x060A6978
F_OPEN, F_PRINT, WINVAR = 0x0608B6F2, 0x0608B9AE, 0x060BB7B0
TABLE = 0x060B9A60
FIRST = 188
SUBS = ['검으로 쓰러뜨릴 수 없는 적마저\n없애는 힘\n그것은 성스러운 기도의 힘{FF}',
        '잘 들으세요. 몸의 힘이 아니라\n마음의 힘으로 적을 꿰뚫는 겁니다.{FF}',
        '당신이라면 할 수 있습니다.\n자, 덤벼 보세요.{FF}']


def stub(base, tab_addr):
    a = A(base); w = a.w; a.lab['tab'] = tab_addr
    def call(fn): a.ld(0, fn); w(0x400B, 0x0009)            # jsr @r0 ; nop
    w(0x6043, 0x709C, 0x70A8)                                # mov r4,r0 ; add #-100 ; add #-88  → r0 = 번호-188
    w(0xE103 | 0, 0x3012)                                    # mov #3,r1 ; cmp/hs r1,r0 (r0 ≥ 3 부호 없음 → 대상 아님)
    a.br('bf', 'main')
    a.ld(0, PLAY); w(0x402B, 0x0009)                         # jmp 원래 함수
    a.L('main')
    w(0x4F22, 0x2F86, 0x2F96)                                # sts.l pr,@-r15 ; mov.l r8,@-r15 ; mov.l r9,@-r15
    w(0x6843, 0x6903)                                        # r8 = 번호 ; r9 = 번호-188
    w(0x6483); call(F_PREP)                                  # 음성 준비(r4 = 번호)
    call(F_REQ)                                              # 재생 요청
    a.ld(1, WINVAR); w(0x6012, 0x2008)                       # mov.l @r1,r0 ; tst r0,r0
    a.br('bf', 'opened')
    call(F_OPEN)                                             # 전투 메시지 창 열기(0x0608B968 과 같음)
    a.L('opened')
    a.ld(1, 'tab'); w(0x6093, 0x4008, 0x041E)                # r0 = r9*4 ; mov.l @(r0,r1),r4
    call(F_PRINT)                                            # 자막 찍기
    w(0x69F6, 0x68F6, 0x4F26)                                # mov.l @r15+,r9 ; r8 ; lds.l @r15+,pr
    a.ld(0, F_WAITEND); w(0x402B, 0x0009)                    # 원래처럼 음성 끝까지 대기 후 호출자로
    return a.build()


def make(base, enc):
    """base(4 정렬) → (블록 바이트, 스텁 주소). enc(문장) → 바이트(0 끝 없음)"""
    assert base % 4 == 0
    strs = [enc(t) + b'\0' for t in SUBS]
    # 1) 스텁 길이 재기(가짜 주소), 2) 진짜 배치: [스텁+리터럴][표 3×4][문장들]
    code = stub(base, 0)
    tab = base + ((len(code) + 3) & ~3)
    code = stub(base, tab)
    blob = bytearray(code); blob += bytes((-len(blob)) % 4)
    assert base + len(blob) == tab
    sa = tab + 4 * len(strs); ptrs = []
    for s in strs: ptrs.append(sa); sa += len(s)
    blob += b''.join(struct.pack('>I', p) for p in ptrs) + b''.join(strs)
    return bytes(blob), base


def patch(m, stub_addr):
    """BATTLE#0 모듈 바이트 → 리터럴만 스텁으로. 자리 검사."""
    m = bytearray(m); B = 0x06080000
    assert m[20:24] == b'PRG0'
    if struct.unpack_from('>I', m, LIT - B)[0] != PLAY: raise ValueError('BATTLE 음성 리터럴 %#x 다름' % LIT)
    if list(struct.unpack_from('>4I', m, TABLE - B)) != [188, 189, 190, 0xFFFFFFFF]: raise ValueError('BATTLE 음성 표 다름')
    struct.pack_into('>I', m, LIT - B, stub_addr)
    return bytes(m)


# ---------- 전투 메시지 이름: 버튼용 압축 이름(SQUEEZE) → 보통 이름 (2026-11-29, docs §29) ----------
# 버튼과 메시지가 같은 캐릭터 기록 이름(압축 글자 2칸)을 읽음 → 테두리 고친 뒤 메시지에서 이음매가 보임.
# 메시지 매크로({1B..})는 모두 0x0608BC02(창에 sprintf 덧붙이기: [sp]=서식, [sp+4]=값)를 BSR 로 부름(17곳).
# 0x0608BC02 머리를 스텁으로 점프 → 값이 RAM 포인터이고 첫 두 바이트가 압축 이름 첫 글자 코드면 [sp+4] 를 보통 이름으로 바꾼 뒤
# 원래 일(창 = [0x060BB7B0], 커널 0x060102B8(창, 서식, &값))을 그대로.
APPEND = 0x0608BC02
APPEND_ORIG = bytes.fromhex('4f2255f166f3d3117604d2117604420b64324f26000b0009')
APPEND_WIN, APPEND_VPRINTF = 0x060BB7B0, 0x060102B8


def namefix_stub(base, pairs):
    """pairs = [(압축 첫 글자 코드, 보통 이름 주소)]"""
    a = A(base); w = a.w
    w(0x51F1, 0x6013, 0x4029, 0x4009, 0x4009)            # mov.l @(4,r15),r1 ; mov r1,r0 ; shlr16 ; shlr2 ; shlr2 → r0 = 값>>20
    w(0xE260, 0x3020)                                     # mov #0x60,r2 ; cmp/eq r2,r0  (0x060xxxxx 만)
    a.br('bf', 'orig')
    w(0x6210, 0x622C, 0x4218, 0x8411, 0x600C, 0x220B)     # mov.b @r1,r2 ; extu.b ; shll8 ; mov.b @(1,r1),r0 ; extu.b r0 ; or r0,r2
    for k, (code, _) in enumerate(pairs):
        a.ld(3, code); w(0x3230); a.br('bt', 'hit%d' % k)  # cmp/eq r3,r2
    a.br('bra', 'orig'); w(0x0009)
    for k, (_, addr) in enumerate(pairs):
        a.L('hit%d' % k); a.ld(3, addr); a.br('bra', 'orig'); w(0x1F31)   # (지연) mov.l r3,@(4,r15)
    a.L('orig')                                           # 원래 0x0608BC02 와 같음
    w(0x4F22, 0x55F1, 0x66F3, 0x7604, 0x7604)             # sts.l pr ; mov.l @(4,r15),r5 ; mov r15,r6 ; add #4 ×2
    a.ld(3, APPEND_WIN); w(0x6432)                        # r4 = [창]
    a.ld(2, APPEND_VPRINTF); w(0x420B, 0x0009)            # jsr
    w(0x4F26, 0x000B, 0x0009)
    return a.build()


def make_namefix(base, enc, squeeze, km):
    """squeeze = {보통 이름: 압축 문자열} → (블록, 스텁 주소)"""
    assert base % 4 == 0
    names = [enc(n) + b'\0' for n in squeeze]
    codes = [km[s[0]] for s in squeeze.values()]
    def lay(addrs): return namefix_stub(base, list(zip(codes, addrs)))
    code = lay([0x7F000000 + 4 * k for k in range(len(names))]); sa = base + ((len(code) + 3) & ~3); addrs = []
    for n in names: addrs.append(sa); sa += len(n)
    code = lay(addrs); blob = bytearray(code); blob += bytes((-len(blob)) % 4)
    assert base + len(blob) == addrs[0]
    return bytes(blob + b''.join(names)), base


def patch_namefix(m, stub_addr):
    m = bytearray(m); B = 0x06080000; o = APPEND - B
    if bytes(m[o:o + len(APPEND_ORIG)]) != APPEND_ORIG: raise ValueError('BATTLE 0x0608BC02 자리 다름')
    m[o:o + 8] = bytes.fromhex('d001402b0009') + b'\0\0'          # mov.l @(4,pc)→0x0608BC08 ; jmp @r0 ; nop
    struct.pack_into('>I', m, 0x0608BC08 - B, stub_addr)
    return bytes(m)
