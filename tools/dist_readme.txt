{title}
{line}

2장으로 이루어진 Tengai Makyou - Daiyon no Mokushiroku - The Apocalypse IV (Japan) 의
디스크마다 트랙 1번에 패치하시면 됩니다(트랙 2와 cue 는 원본 그대로).

디스크 1  원본md5 : {o1}
          패치md5 : {d1}
디스크 2  원본md5 : {o2}
          패치md5 : {d2}


[ 적용 방법 ]

  1) 원본 디스크 1·2 의 트랙 1 파일을 이 폴더에 복사
       "Tengai Makyou - Daiyon no Mokushiroku - The Apocalypse IV (Japan) (Disc 1) (Track 1).bin"
       "Tengai Makyou - Daiyon no Mokushiroku - The Apocalypse IV (Japan) (Disc 2) (Track 1).bin"
  2) 한글패치_적용.bat 실행 → 이름 끝에 [KR] 이 붙은 파일이 만들어집니다
  3) 만든 파일 이름을 원본 트랙 1 이름으로 바꿔 넣고, 트랙 2와 cue 는 원본 그대로 쓰세요

  직접 적용:
    xdelta.exe -d -s "원본 트랙 1" "{name}_DiscN_Track1.xdelta" "결과 파일"
  (Delta Patcher 같은 xdelta3 GUI 도구로 적용해도 됩니다. 원본이 다르면 xdelta 가 적용을 거부합니다.)


[ 바뀌는 것 ]

  - 스토리 대사(음성 대사 자막 포함), 선택지, 마을 사람·상점 대화
  - 아이템·장비·기술 이름과 설명, 메뉴·상점·세이브 화면
  - 전투 메시지, 전투 명령 버튼
  - 오프닝 자막, 타이틀 로고, 오프닝 지명, 이름판 등 그림 글자
  - 미니게임 글자(복권 등수표), 개그·이름 입력판(한글 입력)


[ 알려진 점 ]

  - 시험 단계 패치입니다. 전체 플레이 검증을 마치지 않았습니다. 잘못된 곳을 알려 주시면 고치겠습니다.
  - 음성과 동영상은 원본 일본어 그대로입니다.
  - 엔딩 스태프 롤은 원문 그대로 두었습니다.
  - 일부 미니게임 그림 글자(로봇 대전 제목 등)는 아직 일본어입니다.
  - 개그·이름 입력판은 받침 없는 글자 위주입니다.
  - 예전 버전의 세이브스테이트는 쓰지 말고 게임 안 세이브로 이어 하세요.
