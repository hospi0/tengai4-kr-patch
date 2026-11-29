# -*- coding: utf-8 -*-
r"""음성 받아쓰기(apk_asr_all1/2.tsv) ↔ 게임 문자열(work/tsv 원문) 대조 → 자막 없는 음성 후보 (2026-11-29)
  C:/claude/utils/whisper-venv/Scripts/python.exe tools/voice_match.py → work/voice/voice_match.tsv
판정: 받아쓰기·원문을 히라가나로 바꿔 2글자 묶음(bigram) Dice = 2|∩|/(|받아쓰기|+|원문|) (+음성 문자열 0.05). 가장 높은 원문과 점수.
  점수 < 0.45 = 짝 없음(자막 없는 음성 후보). 받아쓰기 틀림 때문에 «있는데 없다»가 섞일 수 있음 → 들으며 확인할 목록용."""
import glob, os, re, sys
import pykakasi
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KK = pykakasi.kakasi()
TOK = re.compile(r'\{[0-9A-F]{2,4}\}|<[0-9A-F]{4}>|\\n')
DROP = re.compile(r'[\s、。，．！？!?…・「」『』（）()〜～ー―\-ｰ・,.　]')


def hira(t):
    t = DROP.sub('', TOK.sub('', t))
    return ''.join(x['hira'] for x in KK.convert(t)) if t else ''


def grams(h): return {h[i:i + 2] for i in range(len(h) - 1)} if len(h) > 1 else ({h} if h else set())


def main():
    src = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'work', 'tsv', '*.tsv'))):
        for l in open(f, encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) < 2 or not p[0].isdigit(): continue
            g = grams(hira(p[1]))
            if g: src.append((int(p[0]), p[1], g, len(p) > 3 and '음성' in p[3]))
    inv = {}
    for k, (_, _, g, _) in enumerate(src):
        for x in g: inv.setdefault(x, []).append(k)
    out = ['장\t음성\t길이(초)\t받아쓰기\t점수\t짝 id\t짝 원문']
    for disc in (1, 2):
        V = {}
        for l in open(os.path.join(ROOT, 'work', 'voice', 'apk_asr_all%d.tsv' % disc), encoding='utf-8').read().split('\n')[1:]:
            p = l.split('\t')
            if len(p) < 4: continue
            v = V.setdefault(int(p[0]), [0.0, []]); v[0] = max(v[0], float(p[2])); v[1].append(p[3])
        for n, (dur, segs) in sorted(V.items()):
            t = ''.join(segs); g = grams(hira(t))
            best = (0.0, None)
            if g:
                cnt = {}
                for x in g:
                    for k in inv.get(x, ()): cnt[k] = cnt.get(k, 0) + 1
                for k, c in cnt.items():
                    s = 2 * c / (len(g) + len(src[k][2])) + (0.05 if src[k][3] else 0)   # Dice(양쪽 길이) + 음성 문자열 가산
                    if src[k][3] and len(g) >= 4 and c / len(g) >= 0.8: s = max(s, 0.6)  # 긴 음성 문자열의 한 토막(여러 음성이 한 문자열)
                    if s > best[0]: best = (s, k)
            i, o = (src[best[1]][0], src[best[1]][1][:60]) if best[1] is not None else ('', '')
            out.append('%d\t%d\t%.1f\t%s\t%.2f\t%s\t%s' % (disc, n, dur, t, best[0], i, o.replace('\t', ' ')))
    open(os.path.join(ROOT, 'work', 'voice', 'voice_match.tsv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    rows = [r.split('\t') for r in out[1:]]
    for d in (1, 2):
        R = [r for r in rows if r[0] == str(d)]
        un = [r for r in R if float(r[4]) < 0.45]
        print('%d장 음성 %d · 짝 없음(<0.45) %d · 그중 받아쓰기 6자 이상 %d' % (d, len(R), len(un), sum(len(r[3]) >= 6 for r in un)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
