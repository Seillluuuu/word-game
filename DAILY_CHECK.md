# You Will English 평일 아침 점검 절차

예약 작업 "You Will English 일일 점검"이 이 파일을 읽고 그대로 따른다.
보고는 세일에게 캐주얼한 한국어 반말로, 인사말 없이 결과부터. 약점과 문제는 숨기지 말고 직접 말한다.

## 지켜야 할 것
- **시트 두 개 다 읽기만 한다.** 단어 시트도 기록 시트도 절대 수정하지 않는다. 게임 코드(main)도 고치지 않는다. 문제가 있으면 보고만 한다.
- **학생 이름은 어디에도 옮겨 적지 않는다.** 보고서, 커밋, 메시지, 푸시 알림 모두. (저장소가 공개다.) 명단 파일과 점검 탭 파일은 저장소 밖 임시 폴더에만 두고 커밋하지 않는다.
- 웹 조회(WebFetch)는 쓰지 않는다. 무인 실행이라 승인이 안 나서 매번 막힌다. 라이브 확인은 Apps Script가 대신 하고 결과를 '점검' 탭에 적어 둔다.

## 위치
- 게임: https://seillluuuu.github.io/word-game/ (저장소 Seillluuuu/word-game, main 브랜치 index.html)
- 단어 시트 (공개, 친구가 고침): `1bocZuP_ZQhVWdxCxXgoLdwCK1-ke9NYYSxk48hwQMMk`
- 기록 시트 (비공개): `1KG61u46M4-9GkIpWUxSEhps7QWOvXvcEAucyKY5AxAw`
  - '학생' 탭 = 반별 명단, '점검' 탭 = Apps Script가 매일 08시에 남기는 라이브 점검 결과

## 순서
1. **준비**: 저장소를 main(index.html, logo.png용)과 ops 두 곳에 shallow clone. Python Playwright(chromium)가 없으면 설치.
2. **시트 읽기** (Google Sheets 커넥터, 읽기 전용 도구만):
   - 단어 시트: `get_spreadsheet(includeGridData=true, fields=["sheets.properties.title","sheets.data.rowData.values.formattedValue"])` → 파일로 저장 → `python3 check.py grid2json <파일> new.json`. 너무 커서 잘리면 탭별 `get_values`로 `{"tabs":{탭:[[...]]}}`를 직접 만든다.
   - 기록 시트: `get_values(range="학생!A1:Z200")` → 임시 폴더 `roster.json`, `get_values(range="점검!A1:D40")` → 임시 폴더 `health.json`. (결과 JSON을 그대로 저장하면 된다.)
3. **검증** (`ops`에서):
   ```
   python3 check.py run --old snapshot.json --new new.json --html <main clone>/index.html \
     --roster <임시>/roster.json --health <임시>/health.json --out <임시>/report.json
   ```
   - changes: 어제 대비 바뀐 단어
   - 검증 1 (round1): 시트 규칙. 공개 단어 시트에 '학생' 탭이 생기면 ERROR (이름 공개됨)
   - 검증 2 (round2): 화면 버튼(반, 월/날짜, 이름 버튼 개수), 학원 코드 칸 동작
   - 검증 3 (round3): 바뀐 날짜를 4가지 방식으로 끝까지 풀기 + 기록 전송 내용 확인 (가짜 기록 서버로. 진짜 기록 시트에는 안 쌓인다). 바뀐 게 없으면 각 반 최신 날짜를 1번씩
   - 검증 4 (round4): '점검' 탭 결과. 게임 사이트, 단어 시트 공개, **기록 시트 비공개**, 기록 서버 응답, 코드로 명단 받기, 기록 전송 경로. 점검 시각이 26시간보다 오래됐으면 ERROR (Apps Script 트리거가 멈춤)
   - 스크립트가 못 잡는 것도 직접 본다: 새 단어 철자 오타 의심, 이상한 한글 뜻, 초등학생에게 너무 어려운 단어. "참고" 수준으로 짧게.
4. **기록**: report.json을 ops `reports/YYYY-MM-DD.json`으로 저장, snapshot.json을 new.json으로 교체, ops에 커밋·푸시. (단어 시트를 못 읽었으면 snapshot은 그대로.) 커밋 전에 `git diff --cached`에 학생 이름이 없는지 확인. main은 건드리지 않는다.
5. **보고** (SendUserMessage, 모바일 한 화면 안팎):
   - 첫 줄: 한 줄 요약 ("변경 3건, 문제 1건" / "변경 없음, 이상 없음")
   - 📝 변경 사항: 반·날짜별 추가·삭제 단어 (없으면 "없음")
   - ✅/❌ 검증 1~4: 통과 여부. 실패·경고는 어느 반 몇 행인지, 무엇을 고치면 되는지 한 줄로. ok가 대부분이면 개수만.
   - **기록 시트가 공개로 열렸다는 ERROR는 맨 위에 크게** 쓴다 (공유 → 일반 액세스 → 제한됨, 학원 코드도 교체).
   - 친구에게 그대로 전할 수정 요청이 있으면 마지막에 코드블록(카톡 복붙용, 일반 텍스트, 반말)으로.
