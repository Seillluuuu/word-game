# ops 브랜치 (You Will English 운영용)

공개 사이트(main 브랜치)와 분리된 운영 파일. GitHub Pages에는 올라가지 않음.

- `snapshot.json` : 마지막 점검 때의 구글 시트 내용 (다음 점검의 비교 기준)
- `check.py` : 변경 사항 비교 + 시트 규칙 검사 + 실제 게임 화면 자동 테스트
- `reports/` : 날짜별 점검 결과
- `HANDOFF.md` : 인수인계 문서 (Claude Code에서 이어서 작업할 때 먼저 읽기)
- `DAILY_CHECK.md` : 평일 아침 점검 절차 (예약 작업이 이 파일을 읽고 따른다)
- `apps-script/` : 기록 시트에 붙은 Apps Script (clasp). 기록 저장, 명단 제공, 요약 탭, 매일 08시 라이브 점검('점검' 탭)
- 학생 명단은 이 저장소에 두지 않는다 (공개 저장소). 비공개 기록 시트 '학생' 탭에만.
