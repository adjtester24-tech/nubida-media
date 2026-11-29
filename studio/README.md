# NUBIDA Studio — 콘텐츠 제작 시스템

원고(JSON) 하나 → 인스타 캐러셀 · PDF · 릴스 · 대표님 얼굴 영상 · 캡션을 브랜드 규칙대로 만든다.
만들기 전에 규칙 검사를 먼저 하고, 위반이 있으면 만들지 않는다.

## 쓰는 법
```
python3 studio.py new carousel 1215_특강      # 원고 양식 생성 → content/1215_특강.json
python3 studio.py check content/1215_특강.json
python3 studio.py build content/1215_특강.json # 결과: out/1215_특강/
python3 studio.py blur 사진.jpg [--box x,y,가로,세로]
```

## 종류
| type | 결과 | 쓰는 곳 |
|---|---|---|
| carousel | card_1.jpg~ (1080×1350), `"pdf": true`면 PDF | 인스타·스레드·페이스북, 무료 자료 |
| reel | <id>.mp4 (1080×1920, 사진 장면 + 느린 줌 + 자막 + 엔딩 카드), cover.jpg | 릴스·쇼츠 |
| talk | <id>.mp4 (대표님 세로 영상 + 상단 훅 + 원고 줄 자막 + 엔딩 카드), cover.jpg | 릴스·쇼츠 (주 1회) |

모든 종류는 caption.txt(대상별 해시태그 자동)를 함께 만든다.

## 슬라이드 종류 (carousel)
list(번호 목록) · check(체크리스트) · box(강조 상자) · photo(사진+설명) · poll(A/B/C 선택형) · text · cta(마지막 장, 대상별 상담 안내 자동)

## 원고 쓰는 규칙
- 첫 줄(title/hook)은 질문이나 통념 뒤집기, 25자 안쪽. `<em>강조</em>`, 줄바꿈은 `\n`.
- 캡션 끝은 행동 하나: 저장 / 댓글 키워드 / 카카오 상담.
- talk의 `lines`는 말하는 순서대로 한 줄씩. 시간을 정하려면 `["문장", 2.5]`.

## 자동 검사 항목
운영 수치 · 학교명 · 저작권 캐릭터 · 과장 표현 · DM 안내 · 협찬 표기 누락 · 훅 길이 · 캡션 CTA · 파일 존재

## 얼굴 블러
학생 사진은 작품만 나온 컷을 우선 쓴다. 사람이 나오면 blur로 가린 뒤 결과를 눈으로 확인한다.
자동 감지를 쓰려면 opencv 얼굴 모델(haarcascade_frontalface_default.xml)을 models/에 넣는다.

## 게시
결과물을 /lead 처럼 저장소에 올리고 schedule/daily_posts.txt에 날짜 항목을 추가하면 매일 게시 작업이 올린다.
