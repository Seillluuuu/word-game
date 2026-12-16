# ops 브랜치 (You Will English 운영용)

공개 사이트(main 브랜치)와 분리된 운영 파일. GitHub Pages에는 올라가지 않음.

- `snapshot.json` : 마지막 점검 때의 구글 시트 내용 (다음 점검의 비교 기준)
- `check.py` : 변경 사항 비교 + 시트 규칙 검사 + 실제 게임 화면 자동 테스트
- `reports/` : 날짜별 점검 결과
- `HANDOFF.md` : 인수인계 문서 (Claude Code에서 이어서 작업할 때 먼저 읽기)
- `apps-script/Code.gs` : 학생 기록 저장용 Apps Script (설치 방법은 파일 맨 위 주석). 기록용 스프레드시트는 단어 시트와 별개, 비공개
- `apps-script/학생명단.tsv` : 단어 시트 '학생' 탭에 붙여넣을 명단 (1행 = 반 이름, 아래로 영어 이름)
