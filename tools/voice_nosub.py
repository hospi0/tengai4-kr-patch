# -*- coding: utf-8 -*-
r"""자막 없는 음성 후보 정리 (2026-11-29) — voice_match.tsv 의 짝 없음(<0.45) → 모듈·종류별
  python tools/voice_nosub.py → work/voice/voice_nosub.tsv
모듈 찾기: 맵 모듈 미리 읽기 목록 «0100 번호»(u16 쌍, 2바이트 정렬) · 전투 음성 표(u32 번호 연속). 여러 곳이면 모두.
종류: 기술명·외침 = 받아쓰기가 기술/마법 이름(원문 528~681·전투 표의 이름)과 비슷하거나 12자 미만에 문장 끝맺음(です·ます·だ·よ·ね·か·の·ぞ·ぜ·わ) 없음.
      대사 = 그 밖(문장). ※ 받아쓰기 틀림이 섞여 있어 들으며 확인 필요."""
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = sys.argv[:1]
import build as B
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
END = re.compile(r'(です|ます|だ|よ|ね|か|の|ぞ|ぜ|わ|な|さ|ろ|い|た|る|て)[!?！？。、…\s]*$')


def modules(dn):
    for f in sorted(os.listdir(os.path.join(ROOT, 'work', dn))):
        if not f.endswith('.BIN'): continue
        b = B.read_pack(dn, f)
        try: ents = B.pack_entries(b)
        except Exception: continue
        for k, (s, z) in enumerate(ents):
            m = b[s * 2048:s * 2048 + z]
            if m[20:24] == b'PRG0': yield f, k, m


def main():
    S, occ, tr = B.load()
    skills = [S[i]['t'] for i in range(528, 682, 2) if i in S] + [S[i]['t'] for i in S if S[i]['t'].endswith('！') and len(S[i]['t']) <= 10]
    global SKN; SKN = {re.sub(r'[\s　、。!?！？…・]', '', x) for x in skills}
    rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, 'work', 'voice', 'voice_match.tsv'), encoding='utf-8')][1:]
    un = [r for r in rows if float(r[4]) < 0.45]
    where = {}
    for d in (1, 2):
        want = {int(r[1]) for r in un if r[0] == str(d)}
        for f, k, m in modules('disc%d' % d):
            for i in range(4, len(m) - 7, 2):                     # «0100 번호» 쌍이 앞뒤로 이어진 목록 안에서만(앞 쌍·뒤 쌍도 01 00)
                if m[i] == 1 and m[i + 1] == 0 and m[i - 4] == 1 and m[i - 3] == 0 and m[i + 4] == 1 and m[i + 5] == 0:
                    v = struct.unpack_from('>H', m, i + 2)[0]
                    if v in want and struct.unpack_from('>H', m, i - 2)[0] < 4200 and struct.unpack_from('>H', m, i + 6)[0] < 4200:
                        where.setdefault((d, v), set()).add('%s#%d' % (f.replace('.BIN', ''), k))
            if f == 'BATTLE.BIN':
                for i in range(0, len(m) - 11, 4):
                    a, b2, c = struct.unpack_from('>III', m, i)
                    for v in (a,):
                        if v in want and (b2 == v + 1 or c == 0xFFFFFFFF or b2 == 0xFFFFFFFF): where.setdefault((d, v), set()).add('BATTLE#%d(표)' % k)
    out = ['장\t음성\t길이\t종류\t모듈\t받아쓰기']
    seen = set(); cnt = {}
    for r in un:
        d, v, dur, t = int(r[0]), int(r[1]), r[2], r[3]
        tt = re.sub(r'[\s、。!?！？…]', '', t)
        sk = any(len(n) >= 3 and (tt == n or (len(tt) <= len(n) + 3 and n in tt)) for n in SKN)
        kana_only = not re.search(r'[一-龥]', tt)
        shout = len(tt) < 6 or (kana_only and len(tt) <= 10 and len(set(tt)) <= max(3, len(tt) // 2))   # 짧은 소리·웃음·반복
        kind = '기술명' if sk else '외침' if shout else '대사'
        dup = t in seen; seen.add(t)
        mods = ','.join(sorted(where.get((d, v), []))) or '?'
        out.append('%d\t%d\t%s\t%s%s\t%s\t%s' % (d, v, dur, kind, '(중복)' if dup else '', mods, t))
        if not dup: cnt[kind] = cnt.get(kind, 0) + 1
    open(os.path.join(ROOT, 'work', 'voice', 'voice_nosub.tsv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('짝 없음 %d (중복 빼고 %d) · %s' % (len(un), len(seen), cnt))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
