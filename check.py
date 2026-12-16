#!/usr/bin/env python3
"""You Will English 일일 점검 스크립트.

사용법:
  python3 check.py grid2json <구글시트 get_spreadsheet 결과.json> <출력 snapshot.json>
  python3 check.py run --old snapshot.json --new new.json --html <word-game/index.html>
                       [--roster roster.json] [--health health.json] [--out report.json]

  roster.json / health.json: 비공개 기록 시트의 '학생' / '점검' 탭을 get_values 한 결과 그대로.
  (학생 이름이 들어 있으니 저장소 밖 임시 폴더에 두고 커밋하지 말 것. 보고서에는 개수만 적힌다.)

grid 결과는 get_spreadsheet(includeGridData=true,
  fields=["sheets.properties.title","sheets.data.rowData.values.formattedValue"]) 의 출력.
"""
import json, re, sys, argparse, datetime, urllib.parse
from collections import Counter

HANGUL = re.compile(r'[가-힣]')
LATIN = re.compile(r'[A-Za-z]')

# ---------- 공통 ----------
def grid2json(src, dst):
    raw = json.load(open(src, encoding='utf-8'))
    if isinstance(raw, list):  # MCP 결과가 [{"type":"text","text":"..."}] 형태로 저장된 경우
        raw = json.loads(raw[0]['text'])
    if 'content' in raw: raw = raw['content']
    tabs = {}
    for sh in raw['sheets']:
        title = sh['properties']['title']
        rows = []
        for rd in (sh.get('data') or [{}])[0].get('rowData', []) or []:
            rows.append([(v.get('formattedValue') or '') for v in rd.get('values', []) or []])
        while rows and not any(c.strip() for c in rows[-1]): rows.pop()
        tabs[title] = rows
    json.dump({'tabs': tabs}, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'saved {dst}: {len(tabs)} tabs')

def class_list(tabs):
    rows = tabs.get('반목록') or []
    if not rows or (rows[0][0] if rows[0] else '').strip() != '반명': return None
    return [r[0].strip() for r in rows[1:] if r and r[0].strip()]

def load_rows(path):
    """get_values 결과(JSON) 또는 [[...]] → 행 목록. 없으면 None."""
    if not path: return None
    raw = json.load(open(path, encoding='utf-8'))
    if isinstance(raw, list) and raw and isinstance(raw[0], dict) and 'text' in raw[0]: raw = json.loads(raw[0]['text'])
    if isinstance(raw, dict): raw = raw.get('content', raw).get('values', [])
    return [[str(c) for c in r] for r in raw]

def roster_of(rows):
    """기록 시트 '학생' 탭 행 → {반: [이름...]} (중복 포함). 없으면 None."""
    if not rows: return None
    out = {}
    for j, h in enumerate(rows[0]):
        h = h.strip()
        if h: out[h] = [r[j].strip() for r in rows[1:] if j < len(r) and r[j].strip()]
    return out

def words_of(rows):
    """게임(index.html toWords)과 같은 규칙으로 단어 목록 생성."""
    if not rows: return [], {}
    h = [c.strip().lower() for c in rows[0]]
    def find(keys):
        for i, x in enumerate(h):
            if any(k in x for k in keys): return i
        return -1
    iD, iK, iE = find(['날짜','date']), find(['한글','뜻','korean','한국어']), find(['영어','english','정답','단어'])
    cols = {'date': iD, 'ko': iK, 'en': iE}
    out, last = [], ''
    for n, r in enumerate(rows[1:], start=2):
        g = lambda i: (r[i] if 0 <= i < len(r) else '').strip()
        if iD >= 0 and g(iD): last = g(iD)
        ko = [s.strip() for s in g(iK).split('/') if s.strip()] if iK >= 0 else []
        en = [s.strip() for s in g(iE).split('/') if s.strip()] if iE >= 0 else []
        out.append({'row': n, 'day': last, 'ko': ko, 'en': en, 'rawdate': g(iD) if iD >= 0 else ''})
    return out, cols

def parse_day(d):
    m = re.match(r'^(\d{4})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{1,2})\.?$', d or '')
    if m: return (int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r'^(\d{1,2})\s*[/.\-]\s*(\d{1,2})\.?$', d or '') or re.match(r'^(\d{1,2})\s*월\s*(\d{1,2})\s*일?$', d or '')
    if m: return (None, int(m[1]), int(m[2]))
    return None

MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
def day_label(d):
    p = parse_day(d)
    return f'{MON[p[1]-1]} {p[2]}' if p else (d or 'No date')

# ---------- 변경 사항 ----------
def diff(old, new):
    lines = []
    ot, nt = old.get('tabs', {}), new.get('tabs', {})
    oc, nc = class_list(ot) or [], class_list(nt) or []
    for c in nc:
        if c not in oc: lines.append(f'[반 추가] {c}')
    for c in oc:
        if c not in nc: lines.append(f'[반 삭제] {c}')
    if oc != nc and set(oc) == set(nc): lines.append('[반 순서 변경] ' + ' → '.join(nc))
    for t in sorted(set(nt) - set(ot)): lines.append(f'[탭 추가] {t}')
    for t in sorted(set(ot) - set(nt)): lines.append(f'[탭 삭제] {t}')
    for t in nc:
        if t not in nt: continue
        ow = Counter((w['day'], '/'.join(w['ko']), '/'.join(w['en'])) for w in words_of(ot.get(t, []))[0] if w['ko'] or w['en'])
        nw = Counter((w['day'], '/'.join(w['ko']), '/'.join(w['en'])) for w in words_of(nt.get(t, []))[0] if w['ko'] or w['en'])
        add, rem = nw - ow, ow - nw
        if not add and not rem: continue
        byday = {}
        for (d, k, e), n in add.items(): byday.setdefault(d, [[], []])[0].append(f'{k}={e}')
        for (d, k, e), n in rem.items(): byday.setdefault(d, [[], []])[1].append(f'{k}={e}')
        for d, (a, r) in byday.items():
            if a: lines.append(f'[{t}] {day_label(d)} 추가 {len(a)}개: ' + ', '.join(a))
            if r: lines.append(f'[{t}] {day_label(d)} 삭제/수정 전 {len(r)}개: ' + ', '.join(r))
    return lines

# ---------- 검증 1: 시트 데이터 규칙 ----------
def check_data(new, roster=None):
    errs, warns = [], []
    tabs = new['tabs']
    classes = class_list(tabs)
    if classes is None:
        errs.append("'반목록' 탭이 없거나 A1이 '반명'이 아님 → 반 버튼이 안 나옴"); return errs, warns, []
    dup = [c for c, n in Counter(classes).items() if n > 1]
    if dup: warns.append(f'반목록에 같은 반 이름 중복: {dup}')
    lower = {t.strip().lower(): t for t in tabs}
    for c in classes:
        if c not in tabs:
            near = lower.get(c.strip().lower())
            errs.append(f"반목록의 '{c}'와 똑같은 이름의 탭이 없음" + (f" (비슷한 탭: '{near}' → 대소문자/띄어쓰기 맞추기)" if near else '') + ' → 이 반은 "단어 없음"')
    for t in tabs:
        if t == '학생': errs.append("공개 단어 시트에 '학생' 탭이 있음 → 아이들 이름이 공개됨. 이 탭을 지우고 명단은 기록 시트 '학생' 탭에만 둘 것")
        elif t != '반목록' and t not in classes: warns.append(f"탭 '{t}'가 반목록에 없음 → 게임에 안 나옴")
    # 학생 명단 (비공개 기록 시트 '학생' 탭). 보고서는 공개 저장소에 올라가므로 이름은 적지 않는다.
    if roster is not None:
        for c in roster:
            if c not in classes: warns.append(f"기록 시트 '학생' 탭의 '{c}' 반이 반목록에 없음 → 이 반 학생은 게임에 안 나옴")
        for c in classes:
            if not roster.get(c): warns.append(f"[{c}] 기록 시트 '학생' 탭에 명단이 없음 → 이름 선택 없이 진행, 기록 안 남음")
        for c, names in roster.items():
            d = sum(1 for n, k in Counter(names).items() if k > 1)
            if d: warns.append(f"[{c}] 기록 시트 '학생' 탭에 같은 이름 중복 {d}건 → 기록이 섞임")
    for c in classes:
        rows = tabs.get(c)
        if rows is None: continue
        ws, cols = words_of(rows)
        if cols.get('ko', -1) < 0 or cols.get('en', -1) < 0:
            errs.append(f"[{c}] 1행에 '한글', '영어' 헤더가 없음 → 열 위치가 어긋날 수 있음"); continue
        if cols.get('date', -1) < 0: warns.append(f"[{c}] '날짜' 헤더 없음 → 날짜 선택 불가")
        real = [w for w in ws if w['ko'] or w['en']]
        if not real: warns.append(f'[{c}] 단어가 하나도 없음 → 버튼 비활성')
        for w in real:
            if not w['ko'] or not w['en']:
                errs.append(f"[{c}] {w['row']}행: {'한글' if not w['ko'] else '영어'} 칸이 비어서 게임에서 빠짐")
            if any(HANGUL.search(e) for e in w['en']): warns.append(f"[{c}] {w['row']}행: 영어 칸에 한글이 있음 ({'/'.join(w['en'])}) → 칸이 바뀐 것 같음")
            if any(LATIN.search(k) and not HANGUL.search(k) for k in w['ko']): warns.append(f"[{c}] {w['row']}행: 한글 칸이 영어로만 돼 있음 ({'/'.join(w['ko'])})")
            if not w['day'] and cols.get('date', -1) >= 0: warns.append(f"[{c}] {w['row']}행: 위쪽에 날짜가 없어 'No date'로 묶임")
            for e in w['en']:
                if not HANGUL.search(e) and re.search(r'[^A-Za-z \-\'’.!?]', e): warns.append(f"[{c}] {w['row']}행: 영어 정답에 특수문자/숫자 포함 '{e}' → 카드 모드/입력이 어려울 수 있음")
        # 날짜 형식/순서
        days = []
        for w in real:
            if w['day'] and w['day'] not in days: days.append(w['day'])
        styles = set()
        for d in days:
            p = parse_day(d)
            if not p: warns.append(f"[{c}] 날짜 '{d}' 형식을 못 읽음 → 'Other' 그룹에 원문 그대로 표시")
            if re.match(r'^\d{4}\.\s\d{1,2}\.\s\d{1,2}$', d): styles.add('auto-date')
            elif p: styles.add('text')
        if 'auto-date' in styles and 'text' in styles:
            errs.append(f"[{c}] 날짜 칸에 구글이 자동 변환한 날짜(예: 2026. 12. 9)와 텍스트 날짜(12/9)가 섞임 → 일부 날짜 단어가 게임에서 사라질 위험. 날짜 칸 서식을 '일반 텍스트'로")
        prev = None
        for d in days:
            p = parse_day(d)
            if p and prev and p[0] is None and prev[0] is None and p[1] == prev[1] and p[2] < prev[2]:
                warns.append(f"[{c}] 날짜 순서가 거꾸로: {day_label(d)}가 더 늦은 날짜 아래에 있음 → 버튼 순서가 섞임")
            if p and prev and p[1] < prev[1] and not (prev[1] >= 11 and p[1] <= 2):
                warns.append(f"[{c}] {day_label(d)}가 {MON[prev[1]-1]} 뒤에 있음 → 해가 바뀐 걸로 계산됨. 의도가 아니면 순서 확인")
            prev = p or prev
        seen = Counter((w['day'], tuple(w['ko'])) for w in real)
        for (d, k), n in seen.items():
            if n > 1: warns.append(f"[{c}] {day_label(d)}에 '{'/'.join(k)}' 중복 {n}번")
        prompts = Counter('/'.join(w['ko']) for w in real)
    return errs, warns, classes

# ---------- 검증 2~3: 실제 게임 화면에서 테스트 ----------
def gviz_body(rows):
    if not rows: rows = [[]]
    width = max(len(r) for r in rows) if rows else 0
    pad = lambda r: r + [''] * (width - len(r))
    return {'status': 'ok', 'table': {'cols': [{'label': c} for c in pad(rows[0])],
            'rows': [{'c': [({'v': v} if v != '' else None) for v in pad(r)]} for r in rows[1:]]}}

TEST_CODE = '0000-test'  # 가짜 기록 서버에서만 쓰는 코드 (진짜 서버에는 절대 안 보냄)

def ui_tests(new, html, classes, focus, roster=None):
    from playwright.sync_api import sync_playwright
    tabs = new['tabs']
    results = {'round2': [], 'round3': []}
    roster = roster or {}
    posts = []
    rec_url = (re.search(r'const RECORD_URL = "([^"]*)"', open(html, encoding='utf-8').read()) or [None, ''])[1]
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 900})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        def handler(route):
            u = route.request.url; q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
            cb = u.split('responseHandler:')[1].split('&')[0]
            sh = q.get('sheet', [''])[0]
            if sh and sh not in tabs:
                body = {'status': 'error', 'errors': [{'detailed_message': 'Invalid sheet'}]}
            else:
                body = gviz_body(tabs.get(sh) if sh else tabs.get('반목록'))
            route.fulfill(status=200, content_type='application/javascript', body=f'{cb}({json.dumps(body, ensure_ascii=False)});')
        def rec_handler(route):
            # 진짜 기록 서버 대신 응답 (점검 때마다 가짜 기록이 쌓이지 않게)
            req = route.request
            if req.method == 'POST':
                try: posts.append(json.loads(req.post_data or '{}'))
                except Exception: posts.append({})
                return route.fulfill(status=200, body='ok')
            q = urllib.parse.parse_qs(urllib.parse.urlparse(req.url).query)
            cb = q.get('callback', [''])[0]
            res = {'ok': True, 'roster': {c: list(dict.fromkeys(n)) for c, n in roster.items()}} if q.get('code', [''])[0] == TEST_CODE else {'ok': False, 'err': 'bad'}
            route.fulfill(status=200, content_type='application/javascript', body=f'{cb}({json.dumps(res, ensure_ascii=False)});')
        pg.route('https://docs.google.com/**', handler)
        pg.route('https://fonts.**', lambda r: r.abort())
        pg.route('https://script.google.com/**', rec_handler)
        pg.route('https://script.googleusercontent.com/**', lambda r: r.abort())
        R2 = results['round2']
        if rec_url:
            # 처음 여는 폰: 코드 칸이 나오고 시작 버튼이 잠겨야 함
            pg.goto('file://' + html); pg.wait_for_selector('#levels .lv', timeout=10000); pg.wait_for_timeout(500)
            okc = pg.is_visible('#codePanel') and pg.is_disabled('#start')
            R2.append(('ok' if okc else 'ERROR') + ': 처음 여는 폰에 학원 코드 칸 표시 + 시작 잠김')
            pg.evaluate(f"localStorage.setItem('ywe.code', {json.dumps(TEST_CODE)})")
        else:
            R2.append('ERROR: 게임에 RECORD_URL이 비어 있음 → 학생 기록이 안 남음')
        pg.goto('file://' + html); pg.wait_for_selector('#levels .lv', timeout=10000); pg.wait_for_timeout(800)
        if rec_url:
            R2.append(('ok' if not pg.is_visible('#codePanel') else 'ERROR') + ': 코드 저장된 폰은 코드 칸 없이 명단 받음')
        status_vis = pg.is_visible('#status')
        R2.append(('ok' if not status_vis else 'ERROR') + ': 시트 연결 ' + ('성공(상태문구 숨김)' if not status_vis else '실패 → ' + pg.inner_text('#status')))
        btns = pg.locator('#levels .lv')
        names = [btns.nth(i).inner_text().strip() for i in range(btns.count())]
        R2.append(('ok' if names == classes else 'ERROR') + f': 반 버튼 {len(names)}개' + ('' if names == classes else f' (기대 {classes})'))
        for ci, c in enumerate(classes):
            ws = [w for w in words_of(tabs.get(c, []))[0] if w['ko'] and w['en']]
            disabled = btns.nth(ci).is_disabled()
            if not ws:
                R2.append(('ok' if disabled else 'ERROR') + f': [{c}] 단어 없음 → 버튼 비활성' + ('' if disabled else ' 아님')); continue
            btns.nth(ci).click(); pg.wait_for_timeout(200)
            exp_days = []
            for w in ws:
                if w['day'] not in exp_days: exp_days.append(w['day'])
            mb = pg.locator('#months button'); total = 0; got_labels = []
            for mi in range(mb.count()):
                mb.nth(mi).click(); pg.wait_for_timeout(50)
                db = pg.locator('#days .lv'); total += db.count()
                got_labels += [db.nth(k).inner_text().strip() for k in range(db.count())]
            exp_labels = [day_label(d) for d in exp_days] if any(exp_days) else ['All']
            okd = got_labels == exp_labels
            R2.append(('ok' if okd else 'ERROR') + f': [{c}] 날짜 버튼 {", ".join(got_labels)}' + ('' if okd else f' (기대 {", ".join(exp_labels)})'))
            exp_names = list(dict.fromkeys(roster.get(c, [])))
            got_names = [x.strip() for x in pg.locator('#names .lv').all_inner_texts()] if pg.is_visible('#namePanel') else []
            if pg.locator('#namePanel').count() and (exp_names or got_names):  # 이름 기능이 있는 버전에서만
                okn = got_names == exp_names
                # 이름은 보고서(공개 저장소)에 적지 않고 개수만
                R2.append(('ok' if okn else 'ERROR') + f': [{c}] 이름 버튼 {len(got_names)}개' + ('' if okn else f' (명단은 {len(exp_names)}명, 순서나 철자 다름)'))
        # 3라운드: 변경된 날짜(없으면 각 반 최신 날짜)를 실제로 끝까지 풀어보기
        R3 = results['round3']
        for c, day, depth in focus:
            ci = classes.index(c)
            ws = [w for w in words_of(tabs.get(c, []))[0] if w['ko'] and w['en'] and (w['day'] == day)]
            if not ws: continue
            combos = [('ko2en','type'),('ko2en','tile'),('en2ko','type'),('en2ko','tile'),('ko2en','mole'),('ko2en','rain')] if depth == 'full' else [('ko2en','type')]
            for direction, mode in combos:
                if True:
                    pg.goto('file://' + html); pg.wait_for_selector('#levels .lv', timeout=10000); pg.wait_for_timeout(600)
                    pg.locator('#levels .lv').nth(ci).click()
                    lbl = day_label(day) if day else 'All'
                    found = False
                    mb = pg.locator('#months button')
                    for mi in range(mb.count()):
                        mb.nth(mi).click(); pg.wait_for_timeout(50)
                        cand = pg.locator('#days .lv', has_text=lbl)
                        for k in range(cand.count()):
                            if cand.nth(k).inner_text().strip() == lbl: cand.nth(k).click(); found = True; break
                        if found: break
                    if not found: R3.append(f'ERROR: [{c}] {lbl} 버튼을 못 찾음'); break
                    if pg.is_visible('#namePanel') and pg.locator('#names .lv').count():
                        pg.locator('#names .lv').first.click()
                    pg.click('#dirs button >> nth=' + ('0' if direction == 'ko2en' else '1'))
                    pg.click(f'#modes button[data-v="{mode}"]')
                    if pg.is_disabled('#start'):
                        R3.append(f'ERROR: [{c}] {lbl} 시작 버튼이 안 눌림 ("{pg.inner_text("#start")}")'); break
                    sent_before = len(posts)
                    pg.click('#start'); pg.wait_for_timeout(100)
                    amap = {}
                    for w in ws:
                        q = ', '.join(w['ko'] if direction == 'ko2en' else w['en'])
                        amap.setdefault(q, []).append(w['en'] if direction == 'ko2en' else w['ko'])
                    fails = []
                    if mode == 'rain':
                        # 단어비: 내려오는 단어를 보고 바로 입력 (Enter 없이 터져야 함)
                        for _ in range(len(ws) * 3):
                            if pg.is_visible('#done.on'): break
                            d = pg.locator('#rainField .drop:not(.pop)')
                            if not d.count(): pg.wait_for_timeout(300); continue
                            q = d.first.inner_text().strip(); cands = amap.get(q)
                            if not cands: fails.append(f'단어비 "{q}"를 시트에서 못 찾음'); break
                            pg.fill('#rainInp', cands[0][0]); pg.wait_for_timeout(150)
                            if 'Perfect' not in pg.inner_text('#fb'): fails.append(f'단어비 "{q}" 정답 "{cands[0][0]}" 입력했는데 안 터짐'); break
                        pg.wait_for_selector('#done.on', timeout=5000)
                    for _ in range(0 if mode == 'rain' else len(ws)):
                        q = pg.inner_text('#ko').strip()
                        cands = amap.get(q)
                        if not cands: fails.append(f'문제 "{q}"를 시트에서 못 찾음'); break
                        ans = cands[0][0]
                        if mode == 'type':
                            pg.fill('#inp', ans); pg.press('#inp', 'Enter')
                        elif mode == 'mole':
                            m = pg.locator('#moleArea .mole.up').filter(has_text=re.compile('^' + re.escape(ans) + '$'))
                            try: m.first.wait_for(timeout=8000); m.first.click()
                            except Exception: fails.append(f'두더지 "{q}" 정답 "{ans}"이 안 튀어나옴'); break
                        else:
                            target = re.sub(r'[.!?\'’]', '', ans.lower()).replace(' ', '')
                            for ch in target:
                                t = pg.locator('#tiles .tile:not([disabled])', has_text=ch)
                                hit = None
                                for k in range(t.count()):
                                    if t.nth(k).inner_text() == ch: hit = t.nth(k); break
                                if hit is None: fails.append(f'"{q}" 카드에 글자 "{ch}" 없음'); break
                                hit.click()
                        pg.wait_for_timeout(30)
                        fb = pg.inner_text('#fb')
                        if 'Perfect' not in fb: fails.append(f'"{q}" 정답 "{ans}" 입력했는데 "{fb.splitlines()[0] if fb else "반응 없음"}"'); break
                        pg.keyboard.press('Enter'); pg.wait_for_timeout(30)
                    if not fails:
                        st = pg.inner_text('#scoreT') if pg.is_visible('#scoreT') else ''
                        if 'All correct' not in st: fails.append(f'결과 화면 문구 이상: "{st}"')
                        named = pg.locator('#names .lv.sel').count() > 0 if rec_url else False
                        if named:
                            pg.wait_for_timeout(500)
                            new_posts = posts[sent_before:]
                            p0 = new_posts[0] if new_posts else {}
                            if len(new_posts) != 1: fails.append(f'기록 전송 {len(new_posts)}번 (1번이어야 함)')
                            elif not (p0.get('c') == c and p0.get('total') == len(ws) and p0.get('right') == len(ws) and p0.get('k') == TEST_CODE and p0.get('n')):
                                fails.append(f"기록 내용 이상 (반 {p0.get('c')}, 문제 {p0.get('total')}, 맞힘 {p0.get('right')})")
                    tag = {'ko2en': 'Korean→English', 'en2ko': 'English→Korean'}[direction] + ' / ' + {'type': 'Keyboard', 'tile': 'Card', 'mole': 'Mole', 'rain': 'Rain'}[mode]
                    R3.append(('ok' if not fails else 'ERROR') + f': [{c}] {lbl} {len(ws)}문제 {tag}' + (' + 기록 전송' if named and not fails else '') + ('' if not fails else ' → ' + '; '.join(fails)))
        if errs: results['round2'].append('ERROR: 자바스크립트 오류 ' + '; '.join(errs[:3]))
        b.close()
    return results

# ---------- 검증 4: 기록 시트 '점검' 탭 (Apps Script가 매일 8시에 라이브 확인) ----------
def health_lines(rows, now=None):
    if not rows: return ["ERROR: 기록 시트 '점검' 탭을 못 읽음 → Apps Script 자동 점검이 안 돌았거나 탭이 없음"]
    now = now or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).replace(tzinfo=None)
    out, newest = [], None
    for r in rows[1:]:
        if len(r) < 3 or r[1] not in ('ok', 'ERROR'): continue
        try:
            t = datetime.datetime.strptime(r[0][:16], '%Y-%m-%d %H:%M'); newest = max(newest or t, t)
        except Exception: pass
        out.append(f"{r[1]}: {r[2]}" + (f" ({r[3]})" if len(r) > 3 and r[3] else ''))
    if newest is None: return ["ERROR: '점검' 탭에 결과가 없음"] + out
    age = (now - newest).total_seconds() / 3600
    head = ('ok' if age <= 26 else 'ERROR') + f': Apps Script 자동 점검 시각 {newest:%m-%d %H:%M}' + ('' if age <= 26 else f' ({int(age)}시간 전 → 매일 8시 트리거가 멈춘 듯)')
    return [head] + out

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd')
    g = sub.add_parser('grid2json'); g.add_argument('src'); g.add_argument('dst')
    r = sub.add_parser('run'); r.add_argument('--old'); r.add_argument('--new', required=True); r.add_argument('--html', required=True); r.add_argument('--out')
    r.add_argument('--roster'); r.add_argument('--health')
    a = ap.parse_args()
    if a.cmd == 'grid2json': return grid2json(a.src, a.dst)
    new = json.load(open(a.new, encoding='utf-8'))
    old = json.load(open(a.old, encoding='utf-8')) if a.old else {'tabs': {}}
    changes = diff(old, new)
    roster = roster_of(load_rows(a.roster)) if a.roster else None
    e1, w1, classes = check_data(new, roster)
    # 테스트 대상: 변경된 (반, 날짜). 없으면 각 반의 최신 날짜
    focus = []
    ot = old.get('tabs', {})
    for c in classes or []:
        if c not in new['tabs']: continue
        nw = [w for w in words_of(new['tabs'][c])[0] if w['ko'] and w['en']]
        ow = Counter((w['day'], tuple(w['ko']), tuple(w['en'])) for w in words_of(ot.get(c, []))[0] if w['ko'] and w['en'])
        changed_days = []
        for w in nw:
            key = (w['day'], tuple(w['ko']), tuple(w['en']))
            if ow[key] > 0: ow[key] -= 1
            elif w['day'] not in changed_days: changed_days.append(w['day'])
        focus += [(c, d, 'full') for d in changed_days]
    if not focus:  # 변경이 없으면 각 반 최신 날짜를 한 가지 방식으로만 빠르게 확인
        for c in classes or []:
            nw = [w for w in words_of(new['tabs'].get(c, []))[0] if w['ko'] and w['en']]
            if nw: focus.append((c, nw[-1]['day'], 'quick'))
    ui = ui_tests(new, a.html, classes or [], focus, roster) if classes else {'round2': ['ERROR: 반목록 문제로 화면 테스트 생략'], 'round3': []}
    rep = {'changes': changes, 'round1_errors': e1, 'round1_warnings': w1, 'round2': ui['round2'], 'round3': ui['round3']}
    if a.health is not None: rep['round4'] = health_lines(load_rows(a.health))
    if roster is None: rep['round1_warnings'].append("기록 시트 '학생' 명단을 안 넘김(--roster) → 이름 버튼 검사 생략")
    out = json.dumps(rep, ensure_ascii=False, indent=1)
    if a.out: open(a.out, 'w', encoding='utf-8').write(out)
    print(out)

if __name__ == '__main__': main()
