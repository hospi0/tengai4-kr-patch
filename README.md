# 천외마경 제4의 묵시록 (세가 새턴 일본판 2장) 한글 패치

시험 단계(v0.9) 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Tengai Makyou - Daiyon no Mokushiroku - The Apocalypse IV (Japan) Disc 1·2 의 트랙 1
- 원본 md5: 디스크 1 `585A154F9D2025F16D4690A587B9BE8C` · 디스크 2 `F96DA06E0D47CCF71A967FD5384779AC`

## 폴더

- `tools/` — 추출·빌드·그림 글자·검수·배포 스크립트 (`build.py` 빌더, `review_fix.py` 번역 정리, `review.py` 검사, `make_dist.py` 배포 묶음)
- `work/tsv/` — 번역(id·원문·번역), `work/glossary.tsv` 용어표
- `work/review/manual_ko.tsv` — 손 수정, `ff_space.tsv` — 박자 코드 사이 띄어쓰기
- `docs/` — 조사·작업 기록

원본 게임 데이터(ROM·그림·음성)는 들어 있지 않습니다.
