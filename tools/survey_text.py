# -*- coding: utf-8 -*-
"""초기 분량 조사 — 묶음 파일(첫 2048B = (LBA, 크기) 표) 안 PRG0 모듈에서 «포인터가 가리키는 SJIS 문자열» 세기
모듈은 0x06080000 에 적재(AREA_01 스테이트로 확인, 2026-11-29). 문자열 규칙(AREA_03 060B26A4 출력 루프):
  00 끝 · 01~06 한 바이트 · 0D 줄바꿈 · 1B+1바이트 · FF 한 바이트(쪽) · 81~9F/E0~EF 두 바이트 · 20~7E/A1~DF 한 바이트
python tools/survey_text.py [disc1 disc2] → work/survey/strings_discN.tsv + 요약"""
import os, struct, sys, collections
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 0x06080000


def modules(path):
    d = open(path, 'rb').read()
    for k in range(256):
        s, z = struct.unpack_from('>II', d, k * 8)
        if s == 0: break
        m = d[s * 2048:s * 2048 + z]
        if m[20:24] == b'PRG0': yield k, s * 2048, m


def decode(m, o):
    """o 에서 문자열 해독 → (끝 위치, 글자 수, 표시 문자열) 또는 None"""
    i = o; n = 0; out = []
    while i < len(m):
        b = m[i]
        if b == 0: return (i, n, ''.join(out)) if n else None
        if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF:
            if i + 1 >= len(m) or not (0x40 <= m[i + 1] <= 0xFC) or m[i + 1] == 0x7F: return None
            try: out.append(m[i:i + 2].decode('cp932'))
            except UnicodeDecodeError: return None
            n += 1; i += 2
        elif b == 0x0D: out.append('\\n'); i += 1
        elif b == 0x0A: out.append('{0A}'); i += 1
        elif b == 0xFF: out.append('{FF}'); i += 1
        elif 1 <= b <= 6: out.append('{%02X}' % b); i += 1
        elif b == 0x1B:
            if i + 1 >= len(m): return None
            out.append('{1B%02X}' % m[i + 1]); i += 2
        elif 0x20 <= b <= 0x7E or 0xA1 <= b <= 0xDF:
            out.append(m[i:i + 1].decode('cp932')); n += 1; i += 1
        else:
            return None
    return None


def scan(path):
    res = []
    for k, foff, m in modules(path):
        tg = set()
        for i in range(0, len(m) - 3, 2):
            v = struct.unpack_from('>I', m, i)[0]
            if BASE <= v < BASE + len(m): tg.add(v - BASE)
        for o in sorted(tg):
            r = decode(m, o)
            if not r: continue
            e, n, t = r
            if n < 2 or sum(1 for c in t if '぀' <= c <= 'ヿ' or '一' <= c <= '鿿') < 2: continue
            res.append((k, foff + o, e - o, n, t))
    return res


if __name__ == '__main__':
    discs = sys.argv[1:] or ['disc1', 'disc2']
    out = os.path.join(ROOT, 'work', 'survey'); os.makedirs(out, exist_ok=True)
    allu = {}
    for dn in discs:
        dd = os.path.join(ROOT, 'work', dn); rows = []
        for fn in sorted(os.listdir(dd)):
            p = os.path.join(dd, fn)
            if not fn.endswith('.BIN') or os.path.getsize(p) < 4096: continue
            for k, off, ln, n, t in scan(p):
                rows.append((fn, k, off, ln, n, t))
        with open(os.path.join(out, 'strings_%s.tsv' % dn), 'w', encoding='utf-8') as f:
            f.write('file\tmod\toffset\tbytes\tchars\ttext\n')
            for r in rows: f.write('%s\t%d\t%X\t%d\t%d\t%s\n' % r)
        per = collections.defaultdict(lambda: [0, 0])
        for fn, k, off, ln, n, t in rows: per[fn][0] += 1; per[fn][1] += n
        uniq = {r[5]: r[4] for r in rows}
        for t, n in uniq.items(): allu[t] = n
        print('==', dn, '문자열', len(rows), '글자', sum(r[4] for r in rows), '| 중복 제거', len(uniq), '글자', sum(uniq.values()))
        for fn, (c, n) in sorted(per.items(), key=lambda x: -x[1][1]): print('  %-14s %6d개 %8d자' % (fn, c, n))
    print('== 두 장 합쳐 중복 제거', len(allu), '문자열', sum(allu.values()), '글자')
