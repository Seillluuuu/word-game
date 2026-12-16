# You Will English — 인수인계 문서

마지막 정리: 2026-12-16 (claude.ai 채팅 세션에서 Claude Code로 넘기기 위해 작성)
이 문서는 `ops` 브랜치에만 있다. `ops`는 GitHub Pages에 올라가지 않는다.

---

## 1. 한 줄 요약

세일(사용자)이 친구의 초등 영어학원(초1~6)용으로 만든 **영어 단어 복습 웹 게임**.
단어는 친구가 구글 시트에 입력하고, 아이들은 링크 하나로 폰에서 연다.
지금은 **학생 로그인(이름 고르기) + 학습 기록 + 관리자 통계**를 붙이는 중이다.

## 2. 사람과 역할

- **세일**: 개발·운영 담당. 시트, GitHub, 기록 저장을 전부 세일 계정으로 관리한다.
  캐주얼한 한국어 반말을 쓴다. 인사말 없이 결론부터, 약점은 숨기지 말고 직접 말해주는 걸 좋아한다.
- **친구**: 학원 원장. 컴퓨터를 잘 못 다룬다. 시트에 단어를 넣는 일만 한다.
- **선생님 1명**: 원장의 사촌. 관리자 통계는 원장과 선생님 둘 다 **모든 반**을 봐도 된다 (비밀번호 하나를 같이 써도 됨).
- **학생**: 아이들은 **각자 폰**으로 접속한다.

## 3. 링크와 위치

| 항목 | 위치 |
|---|---|
| 게임 (공개) | https://seillluuuu.github.io/word-game/ |
| 저장소 | https://github.com/Seillluuuu/word-game (계정 이름은 l 세 개: `Seillluuuu`) |
| 단어 시트 | https://docs.google.com/spreadsheets/d/1bocZuP_ZQhVWdxCxXgoLdwCK1-ke9NYYSxk48hwQMMk/edit (세일 소유, "링크 있는 모든 사용자: 뷰어") |
| 기록용 시트 | https://docs.google.com/spreadsheets/d/1KG61u46M4-9GkIpWUxSEhps7QWOvXvcEAucyKY5AxAw/edit (세일 소유, 비공개. 탭: 설정·학생·기록·학생별·주별. 학원 코드는 '설정' B1, 문서에 적지 말 것) |
| 기록 스크립트 | https://script.google.com/d/1qwhg79bbIEkmTHH4_dVyhUOZRKTcCMEiFcf4Zc1GRJtDT2w6j99iMhyj/edit (clasp: `ops/apps-script`, `.clasp.json`) |
| 웹 앱 (/exec) | 배포 ID `AKfycbx0-npsuR1xSwh50pBIe-swQijHaLqGs9INoNJ5yJouEDMx3P8Xdp0P9ypAjV4X3_Np`. 코드 고친 뒤 `clasp push` → `clasp update-deployment <배포ID>` (URL 그대로 유지) |

### 브랜치

- `main`: 공개 사이트. push 하면 1~2분 뒤 Pages에 반영된다. `index.html` 한 파일 + `logo.png`.
- `student-records`: 학생 이름 고르기 + 기록 전송이 들어간 게임 (2026-12-11 작업). **아직 main에 안 합침.** `RECORD_URL`이 비어 있으면 기록 기능은 꺼진다.
- `ops`: 운영 파일. `check.py`(점검 스크립트), `snapshot.json`(지난 점검 때 시트 내용), `reports/`(날짜별 점검 결과), `apps-script/Code.gs`(기록 저장 서버), 이 문서. (학생 명단은 git에 두지 않는다. 세일 맥의 `~/word-game-private/학생명단.tsv`에 백업, 실제 명단은 비공개 기록 시트 '학생' 탭)

## 4. 단어 시트 구조 (게임이 읽는 형식)

- `반목록` 탭: A1 = `반명`, 아래로 반 이름. 이 순서대로 반 버튼이 나온다.
  현재 12개 반: Awesome, Amazing, Brilliant, Cool, Brave, Dreamy, Excellent, Fantastic, Wise, Diligent, Clever, Bright
- 반마다 **같은 이름의 탭**: `날짜 | 한글 | 영어`
  - 날짜는 그날 첫 줄에만 적고, 아래 빈칸은 위 날짜를 이어받는다.
  - 날짜 칸 서식은 "일반 텍스트"로 고정해뒀다. (구글 자동 날짜 변환과 텍스트가 섞이면 gviz가 한쪽을 빈칸으로 내보내서 단어가 사라진다.) 새 반은 **기존 탭을 복사해서** 만들게 안내했다.
  - 날짜는 시트에 **적힌 순서**를 시간 순서로 본다 (항상 아래에 추가). 연도가 없으면 맨 아래 날짜를 오늘과 가장 가까운 해로 보고, 위로 갈수록 월이 커지면 한 해 전으로 계산한다.
  - 정답이 여러 개면 `/`로 구분 (`big/large`, `크다/큰`). 띄어쓰기 있는 단어 OK (`at least`). 채점할 때 대소문자, 공백, 마침표는 무시한다.
- 현재 단어는 전부 **샘플**이다 (반마다 12/8에 4개, 12/9에 4개). 12/9 이후로 친구가 단어를 하나도 안 넣었다.
- 게임은 gviz JSONP(`/gviz/tq?tqx=out:json;responseHandler:...&sheet=탭이름`)로 읽는다. 카톡에서 파일로 열거나 다른 주소에서 열어도 CORS 문제가 없게 하려고 fetch 대신 이 방식을 쓴다.

## 5. 게임 화면 흐름 (main 기준)

로고(You Will) → `Choose your class` → 월 버튼(`Dec 2026`) + 날짜 버튼(`Dec 9`, 최근 날짜가 기본 선택)
→ `Step 1`: Korean → English / English → Korean → `Step 2`: Keyboard / Card / Mole(두더지: 뜻 보고 맞는 단어 두더지 탭) / Rain(단어비: 떨어지는 뜻을 바닥 닿기 전에 입력, 기록엔 '단어비') → `Game Start!`
→ 문제마다 기회 2번 (Hint: 1번 = 글자 수, 2번 = 첫 글자; Listen = 브라우저 TTS)
→ 결과: 별점, `Review these words`, `Retry wrong words`, `Home`

- 화면 문구는 **전부 영어**로 하기로 결정했다. 단, 시트 연결 오류 메시지는 친구가 읽어야 해서 **한글**로 남겼고, 평소에는 상태 문구를 숨긴다.
- 문제 수 선택과 "전체" 날짜 버튼은 친구 요청으로 없앴다. 고른 날짜의 단어가 전부 출제된다.
- 폰(390px) 기준으로 화면을 맞췄다. 변경하면 꼭 좁은 화면에서 확인할 것.

## 6. 평일 아침 자동 점검

- claude.ai 예약 작업 **"You Will English 일일 점검"** (id `trig_01KCd5opwrpXjt9UdC5Ptqqs`), 평일 09:37 KST, 푸시 알림.
- 하는 일: 시트 읽기 → `check.py run`으로 snapshot과 비교 → 검증 1(시트 규칙), 2(화면 버튼 구성), 3(바뀐 날짜를 4가지 방식으로 끝까지 풀기), 4(라이브 사이트와 시트 공개 상태 확인) → `reports/YYYY-MM-DD.json` 저장, snapshot 갱신 → 세일에게 보고.
- **시트와 게임은 절대 고치지 않고 보고만** 한다.
- 알려진 문제: **검증 4가 매일 "확인 못 함"**이다 (WebFetch 캐시나 차단 때문으로 보임). 사실상 안 돌아가는 상태라 고쳐야 한다.

## 7. 학생 기록 기능 (진행 중)

### 결정된 것
- 아이들은 이름을 직접 입력하지 않고 **반별 명단에서 자기 이름을 고른다** (오타, 중복, 장난 방지). userID = 반 + 이름. 한 번 고르면 그 폰이 기억한다.
- 기록 저장은 **Google Apps Script 웹 앱 + 비공개 기록 시트**. 일단 **세일 계정**으로 시작하고, 규모가 커지면 전용 계정이나 학원 계정으로 옮긴다. 옮기기 쉽게 설정을 한곳에 모아둘 것 (게임의 `RECORD_URL`, Code.gs의 `WORD_SHEET_ID`).
- 기록 시트 **수정 권한은 원장만**. 선생님은 관리자 화면이나 보기 권한으로 본다.

### 이미 만든 것
- `student-records` 브랜치 index.html: 반을 고르면 `Who are you?` 이름 버튼이 나온다. 게임이 끝나면 기록을 POST(`no-cors`)로 보내고, 실패하면 localStorage에 쌓아뒀다가 다시 보낸다 (최대 50개). 기록 항목: 반, 이름, 날짜, 방향, 방식, 종류(본게임/오답 재도전), 중단 여부, 문제 수, 맞힌 수, 한 번에 맞힌 수, 틀린 단어.
- `ops/apps-script/Code.gs`: `setup()`을 실행하면 `기록`, `학생별`, `주별` 탭을 만들고 1시간마다 요약을 새로 고치는 트리거를 건다. `doPost`가 기록을 받는다. 설치 방법은 파일 맨 위 주석에 있다.
- `ops/apps-script/학생명단.tsv`: 1행 = 반 이름, 아래로 영어 이름. **13개 반**이다.
- `check.py`: '학생' 탭 검사(명단의 반이 반목록에 없음, 같은 반 이름 중복)와 화면 이름 버튼 검사가 추가돼 있다.

### 남은 일 (순서대로)
1. ~~명단 위치~~ **결정 (2026-12-16): 비공개 기록 시트 '학생' 탭 + Apps Script `doGet`(JSONP) + 학원 코드.** 코드는 기록 시트 '설정' 탭 B1 (setup이 4자리를 만들어 넣음). 아이들은 폰에서 처음 한 번 입력. 코드가 10분에 30번 틀리면 10분 잠김(전체 기준이라 장난으로 잠글 수는 있음). `doPost`도 코드를 확인한다. 서버 연결이 안 되면 기록 없이 플레이. 공개 단어 시트의 '학생' 탭은 더 이상 읽지 않는다. (참고: 명단 tsv가 공개 저장소 ops 히스토리 커밋 dac6d5e에 남아 있다. 실명 아닌 학원 영어 이름이라 히스토리 재작성은 안 하기로 함)
2. **[친구 확인 필요] `Great` 반.** 명단에는 있는데 반목록과 단어 탭에는 없다.
3. ~~(2026-12-16 완료: clasp로 생성·push·setup·배포, RECORD_URL 연결)~~ 기록용 스프레드시트 생성 → Code.gs 설치 → `setup` 실행 → 웹 앱 배포(실행: 나 / 액세스: 모든 사용자) → `/exec` URL을 `student-records`의 `RECORD_URL`에 넣는다.
   - Claude Code에서는 `clasp`(`npm i -g @google/clasp`)로 생성, push, 배포를 터미널에서 할 수 있다. 세일이 할 일은 `clasp login`(브라우저 로그인)과 https://script.google.com/home/usersettings 에서 "Google Apps Script API" 켜기뿐이다.
   - 권한 승인 화면이나 로그인은 세일이 직접 눌러야 한다. 대신 누르지 말 것.
4. ~~(2026-12-16 완료: 실제 폰으로 이름 선택·기록·비행기 모드 재전송 확인)~~ 명단 반영(1번 결정에 따라 '학생' 탭 또는 기록 시트) → 실제 폰에서 처음부터 끝까지 테스트(이름 선택 → 게임 → 기록 시트에 줄이 생기는지 → 비행기 모드에서 끝낸 뒤 재접속하면 다시 전송되는지).
5. ~~(2026-12-16 완료: main 4930b02, 라이브 390px 확인)~~ `student-records`를 `main`에 합치고 배포. 이제 공개 게임은 학원 코드를 넣어야 시작된다. 기록 시트는 원장(편집자)·사촌 선생님(뷰어)에게만 이메일로 공유하고 링크 공유는 "제한됨" 유지.
6. **관리자 화면.** 친구가 원하는 것: 접속 여부, 날짜별 시험 결과, 많이 틀린 단어, 상승률. 지금은 기록 시트의 `학생별`, `주별` 탭이 전부다. 별도 `admin.html`(비밀번호 → Apps Script가 통계 반환)이 필요하다. "상승률"은 일단 **주별 평균 정답률 추이**로 가정했고, 친구 확인이 아직 안 됐다.
7. ~~(2026-12-16 완료)~~ 아침 점검 개편. 검증 4가 안 되던 이유: 무인 실행이라 WebFetch 승인이 안 나고, 클라우드 샌드박스는 외부 접속이 막혀 있다. 그래서 라이브 확인은 Apps Script `healthCheck`(매일 08시 트리거)가 하고 기록 시트 '점검' 탭에 적는다. 예약 작업은 `DAILY_CHECK.md` 절차대로 '학생'·'점검' 탭을 커넥터로 읽어 `check.py --roster --health`에 넘긴다. 화면 테스트는 가짜 기록 서버로 돌려서 진짜 기록이 안 쌓인다. 보고서에는 학생 이름 대신 개수만.

## 8. 작업 규칙

- 커밋 작성자: `git -c user.name=Seillluuuu -c user.email=Seillluuuu@users.noreply.github.com commit ...`
- 배포 전에 Playwright로 390px 화면에서 실제로 눌러보고 확인한다. 시트 데이터는 `check.py`의 gviz 목업 방식처럼 가짜로 넣어서 테스트하면 된다 (`python3 check.py run --old snapshot.json --new snapshot.json --html <index.html>`).
- **단어 시트는 세일이 시킬 때만 수정한다.** 친구가 쓰는 시트다.
- 학생 개인정보(실명, 연락처 등)는 받지 않는다. 영어 이름만.
- 친구한테 전달할 내용은 세일이 카톡에 복붙하기 쉽게 **코드블록 안의 일반 텍스트**로 정리한다 (표나 마크다운 금지).
- 카톡 등에서 받은 파일로 열린 경우를 위해, 다운로드용 단일 HTML은 logo를 base64로 넣어서 만든다 (Pages 버전은 `logo.png`를 따로 둔다).
