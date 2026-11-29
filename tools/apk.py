# -*- coding: utf-8 -*-
r"""APK.BIN 음성 꺼내기 (2026-11-29)
APK = u32 표(섹터 단위 시작, 최상위 비트 = 표시) × N + AIFF(FORM/AIFF·COMM 모노 4비트 18,900 Hz·APCM = 허드슨 CD-XA 식 ADPCM) 들.
오프닝은 0번부터 차례로 재생(오프닝자막훅넣을곳 스테이트: CD 재생 시작 = APK 섹터 8 = 0번, 읽는 곳 = 12번).
  python tools/apk.py [처음 끝] → work/voice/apk/vNNNN.wav"""
import os, struct, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import acm2wav


def table(d):
    first = struct.unpack_from('>I', d, 0)[0] & 0x7FFFFFFF; n = first * 2048 // 4
    return [struct.unpack_from('>I', d, 4 * i)[0] for i in range(n)]


def entry(d, t, i):
    s = (t[i] & 0x7FFFFFFF) * 2048
    nxt = [v & 0x7FFFFFFF for v in t[i + 1:] if (v & 0x7FFFFFFF) * 2048 > s]
    e = nxt[0] * 2048 if nxt else len(d)
    return d[s:e]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    dn = os.environ.get('APK_DISC', 'disc1')                               # 2장 = APK_DISC=disc2 → work/voice/apk2/
    d = open(os.path.join(ROOT, 'work', dn, 'APK.BIN'), 'rb').read(); t = table(d)
    od = os.path.join(ROOT, 'work', 'voice', 'apk' if dn == 'disc1' else 'apk2'); os.makedirs(od, exist_ok=True)
    a, b = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 30)
    print('표 항목', len(t))
    for i in range(a, b):
        blob = entry(d, t, i)
        if b'APCM' not in blob[:0x200]: print(i, hex(t[i]), 'AIFF 아님'); continue
        rate, s = acm2wav.decode(blob)
        p = os.path.join(od, 'v%04d.wav' % i)
        w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(struct.pack('<%dh' % len(s), *s)); w.close()
        print(i, hex(t[i]), '%.2f초' % (len(s) / rate))
