# -*- coding: utf-8 -*-
r"""APK 음성 받아쓰기(위스퍼 large-v3, VAD 끔, 구간 시각) → work/voice/apk_asr.tsv  (2026-11-29)
  C:\claude\utils\whisper-venv\Scripts\python.exe tools/asr_apk.py 0 24"""
import os, sys, wave, subprocess, tempfile
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from faster_whisper import WhisperModel


def load16k(p):
    w = wave.open(p); r = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; w.close()
    n = int(len(a) * 16000 / r); return np.interp(np.arange(n) * r / 16000, np.arange(len(a)), a).astype(np.float32)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a0, b0 = int(sys.argv[1]), int(sys.argv[2])
    m = WhisperModel('large-v3', device='cuda', compute_type='float16')
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, 'work', 'voice', 'apk_asr.tsv'); rows = []
    wdir = sys.argv[4] if len(sys.argv) > 4 else os.path.join(ROOT, 'work', 'voice', 'apk')   # [출력.tsv] [wav 폴더]
    inc = open(out + '.part', 'w', encoding='utf-8')                 # 중간 기록(전체 돌리기용)
    for i in range(a0, b0):
        p = os.path.join(wdir, 'v%04d.wav' % i)
        if not os.path.exists(p): continue
        segs, _ = m.transcribe(load16k(p), language='ja', beam_size=5, condition_on_previous_text=False, vad_filter=False)
        for s in segs:
            rows.append('%d\t%.2f\t%.2f\t%s' % (i, s.start, s.end, s.text.strip())); print(rows[-1], flush=True); inc.write(rows[-1] + chr(10)); inc.flush()
    with open(out, 'w', encoding='utf-8') as f: f.write('음성\t시작\t끝\t받아쓰기\n' + '\n'.join(rows) + '\n')
