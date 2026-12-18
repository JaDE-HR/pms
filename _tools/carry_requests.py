# -*- coding: utf-8 -*-
"""고객사 요청사항(주간업무 구분 '요청') 정리 도구

사용: python _tools/carry_requests.py <프로젝트키>

1) 이어 붙이기
   요청 칸 한 덩어리 = "<red><b>12/1(화)까지</b></red><br><b>▪ 제목</b>..."
   기한 날짜가 뒤 주차 기간에 들어가면, 그 사이 주차와 기한 주차의 '요청' 칸에도
   같은 기한 덩어리를 자동으로 넣는다. 이미 있으면 빠진 제목만 덧붙인다.
   지난 기록은 바꾸지 않도록, 오늘이 속한 주차부터만 넣는다.
   기존 칸 순서는 그대로 두고 새 덩어리만 기한 순서 자리에 끼운다.
2) 완료 맞추기
   어느 주차에서든 "<b>▪ 제목</b> <blue>- 완료</blue>" 처럼 상태가 붙은 제목은
   다른 주차의 같은 제목에도 같은 상태를 붙인다. (보류는 옮기지 않는다)

data.xlsx 만 고친다. 끝나면 pack → commit → push.
"""
import os
import re
import sys
import datetime as dt
import openpyxl

TODAY = dt.date.today()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEAD = re.compile(r'<red><b>(\d{1,2})/(\d{1,2})\([^)]*\)[^<]*까지</b></red>')
ITEM = re.compile(r'<b>▪\s*(.+?)</b>(\s*<blue>-\s*([^<]+?)</blue>)?')


def parse_period(s):
    # "2026.11.30 ~ 12.06" / "2026.12.28 ~ 01.03"
    m = re.match(r'(\d{4})\.(\d{2})\.(\d{2})\s*~\s*(\d{2})\.(\d{2})', s or '')
    if not m:
        return None
    y, m1, d1, m2, d2 = map(int, m.groups())
    a = dt.date(y, m1, d1)
    b = dt.date(y + (1 if m2 < m1 else 0), m2, d2)
    return a, b


def due_of(text):
    h = HEAD.search(text or '')
    return (int(h.group(1)), int(h.group(2))) if h else None


def segments(text):
    """덩어리 안의 항목별 원문 조각 [(제목, 상태, 조각)] — 조각은 다음 항목 앞까지(세부 설명 포함)"""
    ms = list(ITEM.finditer(text))
    out = []
    for k, m in enumerate(ms):
        end = ms[k + 1].start() if k + 1 < len(ms) else len(text)
        seg = text[m.start():end]
        if seg.endswith('<br>'):
            seg = seg[:-4]
        out.append((m.group(1).strip(), (m.group(3) or '').strip(), seg))
    return out


def set_status(text, status):
    """상태 없는 항목에 다른 주차에서 붙은 상태를 덧붙인다 (원문은 그대로)"""
    def rep(m):
        t = m.group(1).strip()
        if m.group(2) or t not in status:
            return m.group(0)
        return m.group(0) + f' <blue>- {status[t]}</blue>'
    return ITEM.sub(rep, text)


def main(proj):
    path = os.path.join(ROOT, proj, 'data.xlsx')
    wb = openpyxl.load_workbook(path)
    ws = wb['주간업무']
    hdr = [c.value for c in ws[1]]
    cW, cP, cK, cC = hdr.index('주차') + 1, hdr.index('기간') + 1, hdr.index('구분') + 1, hdr.index('내용') + 1

    # 주차별 기간 / 요청 행
    period, req_rows, order = {}, {}, []
    for r in range(2, ws.max_row + 1):
        w = ws.cell(r, cW).value
        if w is None:
            continue
        w = str(w).strip()
        if w not in order:
            order.append(w)
        p = parse_period(ws.cell(r, cP).value)
        if p:
            period[w] = p
        if ws.cell(r, cK).value == '요청':
            req_rows.setdefault(w, []).append(r)

    def week_of(day):
        for w in order:
            if w in period and period[w][0] <= day <= period[w][1]:
                return w
        return None

    texts = {w: [ws.cell(r, cC).value for r in req_rows.get(w, []) if ws.cell(r, cC).value] for w in order}

    # 2) 완료 상태 모으기 (보류 제외)
    status = {}
    for w in order:
        for t in texts[w]:
            for title, st, _ in segments(t):
                if st and '보류' not in st:
                    status[title] = st

    # 1) 이어 붙이기 (원문 덩어리를 그대로 복사, 같은 기한이 있으면 빠진 항목 조각만 덧붙임)
    added = []
    for i, w in enumerate(order):
        if w not in period:
            continue
        for src in list(texts[w]):
            due = due_of(src)
            if not due:
                continue
            y = period[w][0].year
            day = dt.date(y + (1 if due[0] < period[w][0].month - 6 else 0), due[0], due[1])
            # 기한이 이미 지난 덩어리는 다시 채우지 않는다 (지운 항목이 되살아나는 것 방지)
            if day < TODAY:
                continue
            tw = week_of(day)
            if not tw or order.index(tw) <= i:
                continue
            for w2 in order[i + 1: order.index(tw) + 1]:
                if w2 not in period or period[w2][1] < TODAY:
                    continue
                # 같은 제목이 더 늦은 기한 덩어리에 이미 있으면 기한이 미뤄진 것 — 옛 기한으로 다시 넣지 않는다
                later = {x[0] for t in texts[w2] if (due_of(t) or (0, 0)) > due for x in segments(t)}
                todo = [x for x in segments(src) if x[0] not in later]
                if segments(src) and not todo:
                    continue
                hit = [k for k, t in enumerate(texts[w2]) if due_of(t) == due]
                if hit:
                    k = hit[0]
                    have = {x[0] for x in segments(texts[w2][k])}
                    more = [x for x in todo if x[0] not in have]
                    if more:
                        texts[w2][k] += ''.join('<br>' + x[2] for x in more)
                        added.append((w2, due, [x[0] for x in more]))
                else:
                    # 기한 순서 자리에 끼우기 (기존 칸 순서 유지)
                    pos = len(texts[w2])
                    for k, t in enumerate(texts[w2]):
                        d2 = due_of(t)
                        if d2 and d2 > due:
                            pos = k
                            break
                    new = src
                    if len(todo) < len(segments(src)):
                        new = src[:ITEM.search(src).start()] + '<br>'.join(x[2] for x in todo)
                    texts[w2].insert(pos, new)
                    added.append((w2, due, [x[0] for x in todo]))

    # 상태 적용 + 기한 순 정렬(같은 기한은 원래 순서) + 쓰기
    changed = 0
    for w in order:
        tl = [set_status(t, status) for t in texts[w]]
        rows = req_rows.get(w, [])
        if not rows:
            continue
        while len(rows) < len(tl):
            at = rows[-1] + 1
            ws.insert_rows(at)
            ws.cell(at, cW).value = int(w) if w.isdigit() else w
            ws.cell(at, cK).value = '요청'
            for w3 in req_rows:
                req_rows[w3] = [x + 1 if x >= at else x for x in req_rows[w3]]
            rows = req_rows[w] = rows + [at]
        for k, r in enumerate(rows):
            new = tl[k] if k < len(tl) else None
            if ws.cell(r, cC).value != new:
                ws.cell(r, cC).value = new
                changed += 1
    wb.save(path)
    for w, due, ts in added:
        print(f'{w}주차 <- {due[0]}/{due[1]} 기한: {", ".join(ts)}')
    print(f'바뀐 칸 {changed}개')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1].strip('/\\'))
