# -*- coding: utf-8 -*-
r"""천외마경 4 전체 추출기 (2026-11-29, PoC 통과 뒤 하스피 «ㄱㄱ»)
대상: 두 장의 묶음 파일(첫 2048B = (LBA,크기) u32 BE 표) 안 PRG0 모듈 — 0x06080000 적재.
문장 = 모듈 안 u32 BE 포인터(2바이트 정렬)가 가리키는 SJIS 문자열(00 끝). 문법은 출력 루프 060B26A4·커널 0601F3AE 기준:
  01~06 = {01}..{06} · 0D = \n(일반 대사 줄바꿈) · 0A = {0A}(음성 대사 줄바꿈, 커널 LF) · 1B nn = {1Bnn} · FF = {FF}
  20~7E·A1~DF 반각 · 81~9F/E0~EF 2바이트 → 글꼴 표(0KRNL 0x3A000, 0x8100~0x987E) 밖이면 <XXXX> 로 남김(버리지 않음).
조건: 2바이트 글자 1자 이상(한 글자 이름 포함). 다른 문장 «중간»을 가리키는 포인터는 그 문장의 하위 참조로 기록.
산출:
  work/extract/strings.tsv      id · 사본 · 하위참조 · 줄바꿈(0D/0A/-) · 원문
  work/extract/occurrences.tsv  id · 장 · 파일 · 모듈 · 모듈 안 위치 · 바이트 · 포인터 수 · 하위참조 위치
  work/extract/missing.tsv      포인터로 안 닿는 일본어 조각(가나 2자↑) — 누락 후보
  work/tsv/tengai4_NN.tsv       번역용(id · 원문 · 번역 · 메모), UTF-8 18KB 단위
python tools/extract.py"""
import collections, hashlib, os, struct, sys
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 0x06080000
KRNL = open(os.path.join(ROOT, 'work', 'disc1', '0KRNL.BIN'), 'rb').read()
TAB = 0x3A000
SPLIT = 18 * 1024


def font_ok(code):
    if not 0x8100 <= code <= 0x987E: return False
    return struct.unpack_from('>H', KRNL, TAB + 2 * (code - 0x8100))[0] >= 0x100


def packs(dn):
    d = os.path.join(ROOT, 'work', dn)
    for fn in sorted(os.listdir(d)):
        p = os.path.join(d, fn)
        if not fn.endswith('.BIN') or os.path.getsize(p) < 4096: continue
        b = open(p, 'rb').read(); ok = False
        for k in range(256):
            s, z = struct.unpack_from('>II', b, k * 8)
            if s == 0: break
            m = b[s * 2048:s * 2048 + z]
            if m[20:24] == b'PRG0': ok = True; yield fn, k, m


def decode(m, o):
    """→ (끝, 표시문, 2바이트 수, 모르는 코드 수, 줄바꿈 종류 집합) 또는 None"""
    i = o; out = []; n2 = 0; bad = 0; nl = set()
    while i < len(m):
        b = m[i]
        if b == 0:
            return (i, ''.join(out), n2, bad, nl) if n2 else None
        if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF:
            if i + 1 >= len(m): return None
            c = m[i] << 8 | m[i + 1]
            if not (0x40 <= m[i + 1] <= 0xFC) or m[i + 1] == 0x7F: return None
            if font_ok(c):
                try: out.append(m[i:i + 2].decode('cp932'))
                except UnicodeDecodeError: out.append('<%04X>' % c)          # 게임 전용 기호(글꼴엔 있음) — 그대로 보존
            else:
                out.append('<%04X>' % c); bad += 1
            n2 += 1; i += 2
        elif b == 0x0D: out.append('\\n'); nl.add('0D'); i += 1
        elif b == 0x0A: out.append('{0A}'); nl.add('0A'); i += 1
        elif b == 0xFF: out.append('{FF}'); i += 1
        elif 1 <= b <= 6: out.append('{%02X}' % b); i += 1
        elif b == 0x1B:
            if i + 1 >= len(m) or m[i + 1] == 0: return None
            out.append('{1B%02X}' % m[i + 1]); i += 2
        elif 0x20 <= b <= 0x7E: out.append(chr(b) if b not in (0x7B, 0x7D, 0x3C, 0x3E, 0x5C) else '{%02X}' % b); i += 1
        elif 0xA1 <= b <= 0xDF: out.append(m[i:i + 1].decode('cp932')); i += 1
        else: return None
    return None


def targets(m):
    n = len(m); out = collections.Counter()
    for a in (0, 2):
        k = (n - a) // 4
        v = np.frombuffer(m[a:a + 4 * k], dtype='>u4').astype(np.int64)
        sel = (v >= BASE) & (v < BASE + n)
        for t in (v[sel] - BASE).tolist(): out[t] += 1
    return out


def kana2(t): return sum('ぁ' <= c <= 'ヾ' for c in t) >= 2


_TOK = __import__('re').compile(r'\{[0-9A-F]{2,4}\}|<[0-9A-F]{4}>|\n')


def textlike(t, strict):
    """쓰레기(그림·표 바이트를 글자로 읽은 것) 거르기: 반각 가나·ASCII 기호 비율, 엄격하면 가나 비율도"""
    u = _TOK.sub('', t)
    if not u: return False
    junk = sum(1 for c in u if '｡' <= c <= 'ﾟ' or (c < '' and not c.isalnum() and c not in ' %!?.,:/-()'))
    jp = sum(1 for c in u if 'ぁ' <= c <= 'ヾ' or '一' <= c <= '鿿' or '！' <= c <= '～' or '　' <= c <= '〿' or c in '…・')
    if junk * 3 > len(u) or jp == 0: return False
    if strict:
        if junk or sum(1 for c in u if c < '' and c.isalpha()) * 3 > len(u): return False
        if sum(1 for c in u if 'ぁ' <= c <= 'ヾ') * 4 < len(u): return False
    return True


def trim(m, o, e):
    """[o,e) 안의 4바이트 정렬 워드가 모듈 주소(0x0608xxxx~)면 포인터 표 — 마지막 그런 워드 뒤를 시작으로.
    («{06}{0A}…»·«{06}\\n…» 로 읽히던 것 = 0x060Axxxx·0x060Dxxxx 포인터, 2026-11-29)"""
    a = (o + 3) & ~3; start = o
    while a + 4 <= e:
        v = struct.unpack_from('>I', m, a)[0]
        if BASE <= v < BASE + len(m): start = a + 4
        a += 4
    return start


DEBUG = __import__('re').compile(r'^(EVP |[a-z]{3,4}[0-9]{3} |\? )|[A-Za-z]+_|_[A-Za-z0-9]|!=|==|\.MDT|\.BIN|INI_|FLAG')
KANA_PAIR = __import__('re').compile(r'^[ぁ-ん]　[ゃゅょぁぃぇぉ]$')


def kind(r):
    if DEBUG.search(r['t']): return '디버그'
    u = _TOK.sub('', r['t'])
    if not r.get('fixed') and (not textlike(r['t'], True) and (len(u) <= 1 and r['p0'] * 2 < r['pn'] or not textlike(r['t'], False) or sum('｡' <= c <= 'ﾟ' for c in u) * 4 > len(u))): return '확인'
    return '제자리' if r.get('fixed') else '포인터'


def main():
    strings = {}            # 원문 → id
    rows = []               # id 순 원문 정보
    occ = []; missing = []; seen_mod = {}; cuts = []
    for dn in ('disc1', 'disc2'):
        for fn, k, m in packs(dn):
            h = hashlib.md5(m).hexdigest()
            if h in seen_mod:                                        # 같은 모듈 바이트 = 결과 복사
                for r in seen_mod[h]: occ.append((r[0], dn, fn, k) + r[4:])
                continue
            tg = targets(m); found = []; fseen = set()
            for o in sorted(tg):
                r = decode(m, o)
                if not r: continue
                o2 = trim(m, o, r[0])
                if o2 != o:                                          # 앞부분이 포인터 표 → 표 뒤부터 다시
                    cuts.append((dn, fn, k, o, o2))
                    if o2 >= r[0]: continue
                    r = decode(m, o2)
                    if not r: continue
                    o = o2
                if r[3] or o in fseen or not textlike(r[1], False): continue   # 글꼴 밖 코드·쓰레기 비율 = 자료 오인
                fseen.add(o); found.append((o, r))
            # 다른 문장 안을 가리키는 것 = 하위 참조
            found.sort(); top = []; ends = []
            for o, r in found:
                if top and o < top[-1][1][0]: top[-1][2].append(o); continue
                top.append((o, r, []))
            mine = []
            for o, (e, t, n2, bad, nl), subs in top:
                if t not in strings:
                    strings[t] = len(rows) + 1
                    rows.append({'id': strings[t], 't': t, 'nl': nl, 'bad': bad, 'n': 0, 'subs': 0, 'first': '%s %s#%d %X' % (dn, fn, k, o), 'p0': 0, 'pn': 0})
                row0 = rows[strings[t] - 1]; row0['pn'] += 1
                if o == 0 or m[o - 1] == 0 or (o % 4 == 0 and BASE <= struct.unpack_from('>I', m, o - 4)[0] < BASE + len(m)): row0['p0'] += 1
                sid = strings[t]; row = rows[sid - 1]; row['n'] += 1; row['subs'] = max(row['subs'], len(subs)); row['nl'] |= nl
                rec = (sid, dn, fn, k, o, e - o + 1, tg[o], ','.join('%X' % s for s in subs))
                occ.append(rec); mine.append(rec)
            seen_mod[h] = mine
            # 누락 후보: 포인터 밖 일본어 조각
            cover = np.zeros(len(m) + 1, bool)
            for o, (e, *_), _s in top: cover[o:e + 1] = True
            i = 1
            while i < len(m) - 1:
                okstart = m[i - 1] == 0 or (i % 4 == 0 and i >= 4 and BASE <= struct.unpack_from('>I', m, i - 4)[0] < BASE + len(m))
                if not cover[i] and okstart and (0x81 <= m[i] <= 0x9F or 0xE0 <= m[i] <= 0xEF):
                    r = decode(m, i)
                    if r:
                        o2 = trim(m, i, r[0])
                        if o2 != i: r = decode(m, o2) if o2 < r[0] else None
                        if r and not cover[o2] and kana2(r[1]) and r[3] == 0 and not KANA_PAIR.match(r[1]) and textlike(r[1], True):
                            missing.append((dn, fn, k, o2, r[1]))
                            t = r[1]
                            if t not in strings:
                                strings[t] = len(rows) + 1
                                rows.append({'id': strings[t], 't': t, 'nl': set(r[4]), 'bad': 0, 'n': 0, 'subs': 0, 'first': '%s %s#%d %X' % (dn, fn, k, o2), 'fixed': True})
                            row = rows[strings[t] - 1]; row['n'] += 1
                            rec = (strings[t], dn, fn, k, o2, r[0] - o2 + 1, 0, '')
                            occ.append(rec); mine.append(rec); cover[o2:r[0] + 1] = True
                            i = r[0] + 1; continue
                i += 1
        print(dn, '모듈 처리, 누적 문장', len(rows), '사본', len(occ), flush=True)
    out = os.path.join(ROOT, 'work', 'extract'); os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'strings.tsv'), 'w', encoding='utf-8') as f:
        f.write('id\t종류\t사본\t하위참조\t줄바꿈\t첫위치\t원문\n')
        for r in rows: f.write('%d\t%s\t%d\t%d\t%s\t%s\t%s\n' % (r['id'], kind(r), r['n'], r['subs'], '/'.join(sorted(r['nl'])) or '-', r['first'], r['t']))
    with open(os.path.join(out, 'cuts.tsv'), 'w', encoding='utf-8') as f:
        f.write('장\t파일\t모듈\t포인터 자리\t자른 시작\n')
        for c in cuts: f.write('%s\t%s\t%d\t%X\t%X\n' % c)
    with open(os.path.join(out, 'occurrences.tsv'), 'w', encoding='utf-8') as f:
        f.write('id\t장\t파일\t모듈\t위치\t바이트\t포인터수\t하위참조\n')
        for r in occ: f.write('%d\t%s\t%s\t%d\t%X\t%d\t%d\t%s\n' % r)
    mu = {}
    for dn, fn, k, i, t in missing: mu.setdefault(t, (dn, fn, k, i, 0)); mu[t] = mu[t][:4] + (mu[t][4] + 1,)
    with open(os.path.join(out, 'missing.tsv'), 'w', encoding='utf-8') as f:
        f.write('사본\t첫위치\t원문\n')
        for t, (dn, fn, k, i, n) in sorted(mu.items(), key=lambda x: -x[1][4]): f.write('%d\t%s %s#%d %X\t%s\n' % (n, dn, fn, k, i, t))
    # 번역 TSV
    tdir = os.path.join(ROOT, 'work', 'tsv'); os.makedirs(tdir, exist_ok=True)
    for f in os.listdir(tdir):
        if f.startswith('tengai4_'): os.remove(os.path.join(tdir, f))
    head = 'id\t원문\t번역\t메모\n'; buf = head; part = 1
    dbg = [r for r in rows if kind(r) == '디버그']
    with open(os.path.join(tdir, 'tengai4_debug.tsv'), 'w', encoding='utf-8') as f:
        f.write(head)
        for r in dbg: f.write('%d\t%s\t\t디버그(번역 안 해도 됨)\n' % (r['id'], r['t']))
    for r in rows:
        if kind(r) in ('디버그', '확인'): continue
        memo = ('제자리 ' if r.get('fixed') else '') + ('음성(줄=0A)' if '0A' in r['nl'] and '0D' not in r['nl'] else '') + ('' if r['n'] == 1 else ' 사본%d' % r['n'])
        line = '%d\t%s\t\t%s\n' % (r['id'], r['t'], memo.strip())
        if len((buf + line).encode('utf-8')) > SPLIT:
            open(os.path.join(tdir, 'tengai4_%02d.tsv' % part), 'w', encoding='utf-8').write(buf); part += 1; buf = head
        buf += line
    open(os.path.join(tdir, 'tengai4_%02d.tsv' % part), 'w', encoding='utf-8').write(buf)
    chars = sum(len(r['t']) for r in rows if kind(r) not in ('디버그', '확인'))
    with open(os.path.join(out, 'review.tsv'), 'w', encoding='utf-8') as f:
        f.write('id\t사본\t앞00\t포인터사본\t첫위치\t원문\n')
        for r in rows:
            if kind(r) == '확인': f.write('%d\t%d\t%d\t%d\t%s\t%s\n' % (r['id'], r['n'], r['p0'], r['pn'], r['first'], r['t']))
    print('확인 필요(번역 TSV 제외) %d' % sum(1 for r in rows if kind(r) == '확인'))
    print('디버그 %d · 제자리(포인터 없음) %d · 포인터 표 잘라냄 %d건' % (len(dbg), sum(1 for r in rows if r.get('fixed')), len(cuts)))
    print('문장 %d (글자 표시 %d) · 사본 %d · 모르는 코드 든 문장 %d · 하위참조 있는 문장 %d · 누락 후보 %d(고유) · 번역 TSV %d개'
          % (len(rows), chars, len(occ), sum(1 for r in rows if r['bad']), sum(1 for r in rows if r['subs']), len(mu), part))


if __name__ == '__main__':
    main()
