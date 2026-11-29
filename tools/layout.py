# -*- coding: utf-8 -*-
r"""줄 배치·폭 검사 (2026-11-29)
창 폭 = 커널 창 표(0x06078288, 0x5C B × 10) +0x4E 최대 가로 단위 — 받은 스테이트 실측:
  필드 대사 60 · 전투 메시지 72 · 메뉴 목록 76 · 메뉴·상점 설명 80 · 상점 목록 56 · 세이브 메뉴 58. 줄 = +0x4F/2(2배 높이) = 3.
글자 폭: 2바이트(한글·전각) 3단위 · 반각 2단위 · {1Bnn}(이름·숫자 끼움) 12단위(대략).
문장 창 폭 = 원문 가장 긴 줄보다 넓은 창 폭 중 가장 작은 값(원문이 그 창을 채웠다고 봄).
일반 대사: 새 쪽 = 줄바꿈 뒤 {FF}(원문 1,275/1,279), 쪽당 3줄."""
import re
WINDOWS = (56, 58, 60, 72, 76, 80)
LINES = 3
UNIT = re.compile(r'\{1B[0-9A-F]{2}\}|\{[0-9A-F]{2}\}|<[0-9A-F]{4}>|\\n|.')
BRK = re.compile(r'\\n|\{0A\}')
NL_N = '\\n'


def width(line):
    u = 0
    for m in UNIT.finditer(line):
        g = m.group(0)
        if g.startswith('{1B'): u += 12
        elif g.startswith('{') or g == NL_N: pass
        elif g.startswith('<') or '가' <= g <= '힣' or 'ㄱ' <= g <= 'ㅣ' or g in ',.?!~:;()-\'"': u += 3   # 문장부호는 빌더가 전각 칸으로 바꿈(build.PUNCT_FULL)
        else:
            try: u += 3 if len(g.encode('cp932')) == 2 else 2
            except UnicodeEncodeError: u += 3
    return u


PSP = re.compile(r'([,.!?…~，．！？、。～：；）’”])((?:\{FF\})*)[ 　]+(?=[^ 　])')   # 빌더 PUNCT_SP 와 같음 — 부호 뒤 공백은 빌더가 지우므로 폭도 지운 뒤로 잼(11-29)


def budget(src):
    w = max(width(l) for l in BRK.split(src.replace('{FF}', '')))
    if BRK.search(src): w = max(w, 60)        # ★여러 줄 문장 = 대사 창(필드 60) 이상 — 원문이 짧다고 56 고르면 안 됨(11-29)
    for W in WINDOWS:
        if W >= w: return W
    return w


def ew(line):
    """화면 폭 = 부호 뒤 공백 지운 뒤(빌더 encode 와 같음)"""
    return width(PSP.sub(r'\1\2', line))


def wrap_line(line, W):
    """띄어쓰기 자리에서 나눔(부호 뒤 공백 자리도 나눌 수 있게 지우기 전 문자열로 자름 — 폭은 지운 뒤로)"""
    out = []
    while ew(line) > W:
        cut = None
        for m in re.finditer(' ', line):
            if ew(line[:m.start()]) <= W: cut = m.start()
        if cut is None: break
        out.append(line[:cut]); line = line[cut + 1:]
    out.append(line)
    return out


def layout(t, src, voice, log, errs, i):
    """줄 넘치면 띄어쓰기에서 나누고, 일반 대사는 3줄 넘는 쪽을 {FF} 로 쪽 추가(내용 안 깎음).
    음성 대사는 쪽 없음 — 넘치는 줄이 있으면 줄 전체를 이어 붙여 창 폭으로 다시 나눔(게임이 넘친 줄을 스스로 접어 4줄 되면 첫 줄이 밀려 사라짐, 11-29)"""
    multi = bool(BRK.search(src))
    W = budget(src)
    if not multi:
        if ew(t.replace('{FF}', '')) > W: log.append((i, '경고 한 줄 폭', '%d > %d' % (ew(t), W), t))
        return t
    nl = '{0A}' if voice else NL_N
    newp = []; changed = False
    # ★쪽 = 줄바꿈 바로 뒤 {FF} 에서만(일반 대사). 줄 안 {FF} 는 박자 코드 — 예전엔 모든 {FF} 에서 잘라 조각마다 폭을 재서 긴 음성 줄을 놓침(11-29 «지켜 줘 / !»)
    pages = [t] if voice else re.split(r'(?<=\\n)\{FF\}', t)
    for pg in pages:
        lines = BRK.split(pg); trail = pg.endswith(NL_N) or pg.endswith('{0A}')
        if trail: lines = lines[:-1]
        n0 = len(lines)
        if voice and any(ew(l) > W for l in lines):
            out = wrap_line(' '.join(lines), W); changed = True
        else:
            out = []
            for l in lines:
                w = wrap_line(l, W)
                if len(w) > 1: changed = True
                out += w
        if not voice and len(out) > LINES:
            chunks = [out[k:k + LINES] for k in range(0, len(out), LINES)]; changed = True
            newp.append('{FF}'.join(nl.join(c) + nl for c in chunks[:-1]) + '{FF}' + nl.join(chunks[-1]) + (nl if trail else ''))
        else:
            newp.append(nl.join(out) + (nl if trail else ''))
        for l in out:
            if ew(l) > W: errs.append('id %d: 줄 폭 %d > %d (띄어쓰기 없어 못 나눔) «%s»' % (i, ew(l), W, l))
        if voice and len(out) > max(LINES, n0): log.append((i, '경고 음성 줄 수', '%d줄' % len(out), pg))
    nt = '{FF}'.join(newp)
    if changed: log.append((i, '자동 줄바꿈', 'W=%d' % W, nt))
    return nt
