# -*- coding: utf-8 -*-
"""
마감판이 모아 둔 지원 공고(접수 중 + 마감 보관)를 직접 세어 만드는 통계 가이드.

원문을 옮긴 글이 아니라 이 사이트에서만 나오는 집계라서, 애드센스 '가치가 별로 없는
콘텐츠' 지적(2026-11)에 대한 보강으로 넣었다. 숫자는 빌드 때마다 다시 센다.
- 입찰(나라장터)은 세지 않는다. 지원 공고만 센다.
- 없는 값은 추정하지 않는다. 표기를 못 읽은 공고는 '못 읽음'으로 둔다.
- 공고가 MIN_ROWS 건이 안 되면(테스트·목업) 페이지를 만들지 않는다.
"""
import html
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta

MIN_ROWS = 300
GROUP_MIN = 40          # 표에 넣을 분야·지역의 최소 공고 수
MAX_WINDOW = 365        # 접수기간이 1년을 넘는 상시형 표기는 기간 통계에서 뺀다
WEEKDAYS = "월화수목금토일"

METHODS = [
    ("온라인 접수", re.compile(r"온라인|홈페이지|시스템|www|http", re.I)),
    ("이메일", re.compile(r"이메일|e-?mail|@", re.I)),
    ("방문", re.compile(r"방문")),
    ("우편", re.compile(r"우편|등기")),
    ("팩스", re.compile(r"팩스|fax", re.I)),
]
RENOTICE = [
    ("추가 모집", re.compile(r"추가\s*모집")),
    ("연장", re.compile(r"연장")),
    ("재공고", re.compile(r"재\s*공고")),
    ("변경·정정", re.compile(r"변경|정정")),
]
CONDITIONS = [
    ("업력(창업 후 몇 년)", re.compile(r"업력|창업\s*후|(?:창업|설립|개업)\s*(?:후\s*)?(?:만\s*)?\d+\s*년")),
    ("본사·본점 소재지", re.compile(r"본사|본점")),
    ("사업자등록", re.compile(r"사업자\s*등록")),
    ("융자·보증·이차보전", re.compile(r"융자|보증|이차보전")),
    ("우대·가점", re.compile(r"우대|가점")),
    ("체납", re.compile(r"체납")),
    ("고용보험", re.compile(r"고용보험")),
    ("발표평가", re.compile(r"발표\s*(?:평가|심사)|대면\s*평가")),
    ("자부담", re.compile(r"자부담|자기\s*부담|기업\s*부담")),
]
AGE = re.compile(r"(?:업력|창업(?:\s*후)?|설립(?:\s*후)?|개업(?:\s*후)?)\s*(?:만\s*)?(\d{1,2})\s*년\s*(?:이내|미만|이하)")


def merge(archive, rows):
    """보관 공고와 지금 공고를 id 로 합친다. 같은 id 는 지금 공고를 쓴다."""
    out = {str(k): v for k, v in (archive or {}).items() if isinstance(v, dict)}
    for a in rows or ():
        if a.get("id"):
            out[str(a["id"])] = a
    return list(out.values())


def _text(a):
    return " ".join([a.get("overview") or "", " ".join(a.get("points") or []), a.get("target") or ""])


def _pct(n, total):
    return round(100 * n / total) if total else 0


def windows(items):
    """(공고, 접수일수, 마감일). 시작·마감이 모두 날짜인 공고만."""
    out = []
    for a in items:
        if a.get("period_type") != "dated":
            continue
        try:
            s = date.fromisoformat(a.get("apply_start") or "")
            e = date.fromisoformat(a.get("apply_end") or "")
        except ValueError:
            continue
        days = (e - s).days + 1
        if 1 <= days <= MAX_WINDOW:
            out.append((a, days, e))
    return out


def _by(win, key):
    g = defaultdict(list)
    for a, d, _ in win:
        if a.get(key):
            g[a[key]].append(d)
    rows = [(k, len(v), int(statistics.median(v)), _pct(sum(x <= 14 for x in v), len(v)))
            for k, v in g.items() if len(v) >= GROUP_MIN]
    return sorted(rows, key=lambda r: (-r[3], r[2], r[0]))


def compute(archive, rows):
    items = merge(archive, rows)
    win = windows(items)
    if len(win) < MIN_ROWS:
        return None
    days = [d for _, d, _ in win]
    wd = Counter(e.weekday() for *_, e in win)
    method = [(n, sum(bool(p.search(a.get("method") or "")) for a in items)) for n, p in METHODS]
    hits = [sum(bool(p.search(a.get("method") or "")) for _, p in METHODS) for a in items]
    offline = sum(
        bool(METHODS[2][1].search(m) or METHODS[3][1].search(m))
        and not (METHODS[0][1].search(m) or METHODS[1][1].search(m))
        for m in (a.get("method") or "" for a in items))
    titles = [a.get("title") or "" for a in items]
    ages = Counter()
    for a in items:
        for y in {int(x) for x in AGE.findall(_text(a))}:
            ages[y] += 1
    open_rows = [a for a in rows if a.get("is_open", True)]
    return {
        "n": len(items), "dated": len(win),
        "first": min(e for *_, e in win),
        "median": int(statistics.median(days)),
        "buckets": [
            ("7일 이하", sum(d <= 7 for d in days)),
            ("8~14일", sum(8 <= d <= 14 for d in days)),
            ("15~21일", sum(15 <= d <= 21 for d in days)),
            ("22~30일", sum(22 <= d <= 30 for d in days)),
            ("31일 이상", sum(d >= 31 for d in days)),
        ],
        "weekday": wd,
        "month_end": sum((e + timedelta(days=3)).month != e.month for *_, e in win),
        "by_cat": _by(win, "category"), "by_reg": _by(win, "region"),
        "method": method, "method_none": sum(h == 0 for h in hits),
        "method_multi": sum(h >= 2 for h in hits), "offline_only": offline,
        "renotice": [(n, sum(bool(p.search(t)) for t in titles)) for n, p in RENOTICE],
        "renotice_any": sum(any(p.search(t) for _, p in RENOTICE) for t in titles),
        "cond": sorted(((n, sum(bool(p.search(_text(a))) for a in items)) for n, p in CONDITIONS),
                       key=lambda x: -x[1]),
        "ages": ages,
        "open": len(open_rows),
        "always": sum(a.get("period_type") == "always" for a in open_rows),
    }


def hub_sentence(stats, path, name):
    """분야·시도 허브에 붙이는 한 문단. 표본이 적으면 빈 문자열."""
    if not stats:
        return ""
    rows = stats["by_cat"] if path.startswith("/category/") else stats["by_reg"]
    for k, n, med, short in rows:
        if k == name:
            return (f"마감판이 모은 {html.escape(name)} 공고 {n:,}건(마감된 공고 포함)을 세어 보면 접수기간은 "
                    f"중앙값 {med}일이고, 2주 안에 닫힌 공고가 {short}%입니다. 전체 공고는 중앙값 "
                    f"{stats['median']}일입니다. 다른 분야·지역과 비교한 표는 "
                    f'<a href="/guide/deadline-stats/">접수기간 통계</a>에 있습니다.')
    return ""


def _table(head, rows):
    h = "".join(f"<th>{html.escape(x)}</th>" for x in head)
    b = "".join("<tr>" + "".join(
        (f"<th>{html.escape(str(c))}</th>" if i == 0 else f"<td>{html.escape(str(c))}</td>")
        for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="tbl-wrap"><table class="tbl"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def _basis(s):
    f = s["first"]
    return (f"{f.year}년 {f.month}월 {f.day}일 이후 마감분부터 마감판이 보관한 지원 공고와 지금 목록에 있는 공고, "
            f"모두 {s['n']:,}건")


def _deadline(s):
    n = s["dated"]
    wd = s["weekday"]
    top = max(range(7), key=lambda i: wd[i])
    b = s["buckets"]
    two = b[0][1] + b[1][1]
    cat, reg = s["by_cat"], s["by_reg"]
    body = f"""
<p>"공고를 보고 나서 준비해도 될까?" 이 질문에 답하려고 마감판에 쌓인 공고의 접수 시작일과 마감일을 직접 세어 봤습니다.
대상은 {_basis(s)}이고, 그중 시작일과 마감일이 모두 날짜로 적힌 {n:,}건으로 계산했습니다.</p>
<h2>접수기간은 중앙값 {s['median']}일</h2>
<p>공고를 기간 순으로 줄 세웠을 때 한가운데 공고가 {s['median']}일 동안 접수를 받았습니다. 2주 안에 닫힌 공고는
{two:,}건으로 전체의 {_pct(two, n)}%, 일주일 안에 닫힌 공고도 {_pct(b[0][1], n)}%입니다.</p>
{_table(["접수기간", "공고 수", "비율"], [(k, f"{v:,}건", f"{_pct(v, n)}%") for k, v in b])}
<p>이 기간은 공고가 올라온 날부터 세는 값입니다. 공고를 사흘 늦게 발견하고, 완납증명서를 떼고, 신청서를 쓰는 데 일주일이 걸린다면
중앙값 공고에서도 남는 날은 며칠뿐입니다. 그래서 공고를 찾은 다음 서류를 모으는 순서보다,
<a href="/guide/docs-checklist/">자주 쓰는 서류</a>를 먼저 갖춰 두고 공고를 기다리는 순서가 유리합니다.</p>
<h2>마감은 {WEEKDAYS[top]}요일에 몰립니다</h2>
{_table(["마감 요일", "공고 수", "비율"], [(WEEKDAYS[i] + "요일", f"{wd[i]:,}건", f"{_pct(wd[i], n)}%") for i in range(7)])}
<p>{WEEKDAYS[top]}요일 마감이 {_pct(wd[top], n)}%로 가장 많습니다. 토·일요일에 닫히는 공고도 {wd[5] + wd[6]:,}건 있었습니다.
주말 마감 공고는 접수 시스템은 열려 있어도 담당 부서 전화가 닿지 않는 날에 끝납니다. 물어볼 것이 있으면 그 주 평일에 끝내야 합니다.
월말도 붐빕니다. 매달 마지막 사흘에 닫힌 공고가 {s['month_end']:,}건, 전체의 {_pct(s['month_end'], n)}%였습니다.</p>
<h2>분야별로 얼마나 다른가</h2>
{_table(["분야", "공고 수", "접수기간 중앙값", "2주 이하"], [(k, f"{c:,}건", f"{m}일", f"{p}%") for k, c, m, p in cat])}
<p>2주 이하로 짧게 받는 비율은 {cat[0][0]} 분야가 {cat[0][3]}%로 가장 높고, {cat[-1][0]} 분야가 {cat[-1][3]}%로 가장 낮습니다.
관심 분야가 표 위쪽에 있다면 일주일에 한 번 훑어서는 놓치는 공고가 생깁니다.
<a href="/calendar/">분야별 캘린더</a>를 구독하거나 <a href="/alerts/">키워드 알림</a>을 걸어 두세요.</p>
<h2>지역별 접수기간</h2>
{_table(["지역", "공고 수", "접수기간 중앙값", "2주 이하"], [(k, f"{c:,}건", f"{m}일", f"{p}%") for k, c, m, p in reg])}
<p>'전국'은 사업장 소재지 제한이 없는 공고입니다. 지역 이름은 공고의 지역 표기를 그대로 따랐고,
공고가 {GROUP_MIN}건이 안 되는 지역은 우연에 흔들리기 쉬워 표에서 뺐습니다.</p>
<h2>이 숫자를 쓰는 법</h2>
<ul>
<li><b>매주 같은 요일에 봅니다.</b> {WEEKDAYS[top]}요일 마감이 많으니 월요일에 <a href="/urgent/">이번 주 마감</a>을 열면 나흘을 법니다.</li>
<li><b>증명서는 미리, 다만 너무 이르지 않게.</b> 국세·지방세 완납증명서에는 유효기간이 있습니다. <a href="/guide/tax-insurance-check/">체납·보험 확인</a>에 순서를 적어 두었습니다.</li>
<li><b>짧은 공고는 넘기지 말고 문의합니다.</b> 추가 모집이나 다음 회차가 있는지는 담당 부서가 압니다. 회차 공고가 얼마나 흔한지는 <a href="/guide/apply-method-stats/">접수 방법·재공고 통계</a>에서 볼 수 있습니다.</li>
</ul>
<h2>집계 방법과 한계</h2>
<p>기업마당 등에서 받은 공고의 접수 시작일·마감일을 그대로 썼고, 시작일과 마감일을 모두 포함해 날수를 셌습니다.
'예산 소진 시까지'처럼 날짜가 없는 공고와 접수기간이 1년을 넘는 공고는 뺐습니다. 마감이 앞당겨지거나 연장된 경우는
마지막으로 수집한 날짜가 기준입니다. 모든 정부 공고가 아니라 마감판이 모은 공고의 통계이며, 숫자는 매일 다시 계산합니다.</p>"""
    return ("deadline-stats", f"지원사업 접수기간 통계 · 공고 {n // 100 * 100:,}여 건을 세어 봤습니다",
            f"정부지원사업 접수기간은 중앙값 {s['median']}일, 마감은 {WEEKDAYS[top]}요일이 가장 많았습니다. 분야·지역별 접수기간 표와 신청 준비에 쓰는 법.",
            body)


def _method(s):
    n = s["n"]
    m = dict(s["method"])
    top = max(s["method"], key=lambda x: x[1])
    body = f"""
<p>신청 버튼 하나로 끝나는 공고가 있고, 도장 찍은 서류를 들고 가야 하는 공고가 있습니다. 어느 쪽이 얼마나 되는지,
한 번 닫힌 공고가 다시 열리는 일은 얼마나 흔한지 세어 봤습니다. 대상은 {_basis(s)}입니다.</p>
<h2>어디로 내나</h2>
{_table(["접수 방법", "공고 수", "비율"], [(k, f"{v:,}건", f"{_pct(v, n)}%") for k, v in s["method"]])}
<p>한 공고가 두 가지 이상을 받기도 해서 비율의 합은 100%를 넘습니다. 가장 많은 것은 {top[0]}이고({_pct(top[1], n)}%),
두 가지 이상을 함께 적은 공고가 {s['method_multi']:,}건입니다. 온라인도 이메일도 없이 방문이나 우편만 적힌 공고는
{s['offline_only']:,}건({_pct(s['offline_only'], n)}%)이었습니다.</p>
<h2>방법마다 막히는 자리가 다릅니다</h2>
<h3>온라인 접수</h3>
<p>마감 당일에 회원가입부터 시작하면 늦습니다. 기업 회원은 사업자 인증이나 공동인증서 등록이 필요한 곳이 많고,
법인은 대표자 인증이 따로 걸리기도 합니다. 공고를 고른 날 로그인까지만 미리 해 두세요.
준비물은 <a href="/guide/apply-login/">신청 사이트 로그인 준비</a>에 정리했습니다. '임시저장'과 '제출 완료'는 다른 상태이니 접수번호가 나왔는지까지 확인합니다.</p>
<h3>이메일</h3>
<p>보낸 시각이 아니라 도착한 시각을 기준으로 적은 공고가 있습니다. 첨부 용량 때문에 반송되면 접수가 안 된 것이므로,
보낸 뒤 담당자에게 전화해 받았는지 확인하세요. 제목과 파일명 형식을 정해 둔 공고라면 그대로 맞춥니다.
파일을 합치거나 줄이는 방법은 <a href="/guide/apply-files/">신청 파일 준비</a>를 보세요.</p>
<h3>방문·우편</h3>
<p>방문은 업무 시간 안에 도착해야 하고, 점심시간에 창구를 닫는 곳도 있습니다. 우편은 '마감일 도착분까지'인지
'마감일 소인까지'인지에 따라 부쳐야 하는 날이 달라집니다. 문구가 없으면 도착 기준으로 잡는 편이 안전합니다.</p>
<h2>다시 열리는 공고</h2>
<p>제목에 추가 모집·연장·재공고·변경 가운데 하나라도 들어간 공고는 {s['renotice_any']:,}건, 전체의 {_pct(s['renotice_any'], n)}%입니다.</p>
{_table(["제목 표기", "공고 수", "비율"], [(k, f"{v:,}건", f"{v / n * 100:.1f}%") for k, v in s["renotice"]])}
<ul>
<li><b>추가 모집</b>은 처음 뽑은 인원이 차지 않았거나 예산이 남았을 때 나옵니다. 조건이 완화됐는지 이전 공고와 비교해 볼 만합니다.</li>
<li><b>연장</b>은 같은 공고의 마감일만 뒤로 간 경우입니다. 이미 냈다면 다시 낼 필요가 있는지 확인하세요.</li>
<li><b>재공고</b>는 처음부터 다시 받는 것이라 예전에 낸 서류가 자동으로 넘어가지 않을 수 있습니다.</li>
<li><b>변경·정정</b>은 날짜나 양식이 바뀌었다는 신호입니다. 먼저 받아 둔 신청서 양식은 버리고 새 파일로 씁니다.</li>
</ul>
<p>놓친 공고라도 끝난 것으로 단정하지 말고 <a href="/alerts/">키워드 알림</a>에 사업 이름을 걸어 두세요.
떨어진 뒤 다시 준비하는 순서는 <a href="/guide/rejected-retry/">탈락 후 재도전</a>에 있습니다.</p>
<h2>날짜 없이 받는 공고</h2>
<p>지금 접수 중인 공고 {s['open']:,}건 가운데 {s['always']:,}건({_pct(s['always'], s['open'])}%)은 마감일 대신 '예산 소진 시까지',
'상시 접수' 같은 말이 적혀 있습니다. 비율이 높아 보이는 것은 날짜가 있는 공고가 매일 닫혀 목록에서 빠지는 동안 이 공고들은 계속 남기 때문입니다.
접수가 실제로 열려 있는지는 전화 한 통이 가장 빠릅니다. 이유는 <a href="/guide/always-deadline/">상시 접수 공고</a>에 적었습니다.</p>
<h2>집계 방법과 한계</h2>
<p>공고의 신청방법 칸에서 온라인·홈페이지·이메일·방문·우편·팩스 같은 낱말을 찾아 셌습니다. 낱말을 하나도 찾지 못한 공고
{s['method_none']:,}건은 어느 방법에도 넣지 않았습니다. 재공고 여부는 제목 표기만 봤기 때문에, 제목에 적지 않고 다시 올린 공고는 빠져 있습니다.
숫자는 매일 다시 계산합니다.</p>"""
    return ("apply-method-stats", "지원사업 신청은 어디로 내나 · 접수 방법과 재공고 통계",
            f"지원 공고 {n:,}건의 접수 방법을 세어 보니 {top[0]}가 {_pct(top[1], n)}%로 가장 많았습니다. 이메일·방문·우편에서 막히는 자리와 추가 모집·재공고 비율.",
            body)


def _cond(s):
    n = s["n"]
    c = dict(s["cond"])
    ages = s["ages"].most_common(6)
    total_age = sum(s["ages"].values())
    ages = sorted(ages)
    a_top = s["ages"].most_common(1)[0]
    body = f"""
<p>공고마다 자격 조건이 다르다고 하지만, 요약문에 되풀이해 나오는 말은 정해져 있습니다. {_basis(s)}의
지원대상과 요약문에서 조건을 가리키는 낱말을 세었습니다. 신청 전에 무엇부터 확인할지 순서를 정하는 데 쓰세요.</p>
<h2>요약문에 자주 나오는 조건</h2>
{_table(["조건", "나온 공고", "비율"], [(k, f"{v:,}건", f"{v / n * 100:.1f}%") for k, v in s["cond"]])}
<p>가장 자주 나온 것은 {s['cond'][0][0]}입니다. 비율이 낮은 조건이 덜 중요하다는 뜻은 아닙니다. 예를 들어 체납은 요약문에는
{_pct(c['체납'], n)}%만 나오지만, 첨부 공고문의 '지원 제외 대상'에 따로 적혀 있는 일이 많습니다. 요약문에서 안 보이면
첨부 파일을 열어야 하는 항목이라고 읽으면 됩니다.</p>
<h2>업력은 몇 년에서 끊기나</h2>
{_table(["업력 상한 표기", "나온 공고"], [(f"{y}년", f"{v:,}건") for y, v in ages])}
<p>'창업 7년 이내', '업력 3년 미만'처럼 햇수가 숫자로 적힌 경우만 모으면 {total_age:,}번 나왔고, 가장 흔한 상한은
{a_top[0]}년({a_top[1]:,}건)입니다. 한 공고가 트랙을 나눠 두 가지 상한을 함께 적으면 각각 셌습니다.</p>
<p>상한 근처라면 하루 차이로 갈립니다. 사업자등록일이 2023년 3월 2일인 개인사업자가 '공고일 기준 창업 3년 이내' 공고를 본다고 해 보겠습니다.
공고일이 2026년 2월 20일이면 아직 3년이 지나지 않았지만, 같은 사업이 3월 중순에 재공고되면 3년을 넘깁니다.
'이내'와 '미만', 공고일과 접수 마감일 가운데 무엇이 기준인지 확인해야 하는 이유입니다. 법인 전환이나 폐업 후 재창업은
계산이 달라지므로 <a href="/guide/biz-age/">창업 업력 계산법</a>을 함께 보세요.</p>
<h2>확인하는 순서</h2>
<ol>
<li><b>소재지.</b> 바꾸기 가장 어려운 조건입니다. 본사만 보는지, 지점이나 공장도 되는지 문구를 확인합니다. <a href="/guide/workplace-region/">사업장 소재지로 보는 법</a></li>
<li><b>업력과 사업자등록.</b> 등록증의 개업연월일로 셉니다. 등록 전이라면 '예비창업자'가 대상에 있는지 봅니다.</li>
<li><b>돈의 성격.</b> 융자·보증·이차보전이라는 말이 있으면 갚는 돈과 관련된 공고입니다. <a href="/guide/grant-vs-loan/">지원금과 융자의 차이</a></li>
<li><b>제외 대상.</b> 체납, 휴·폐업, 중복 수혜는 첨부 공고문에서 찾습니다. <a href="/guide/reject-reasons/">자주 걸리는 탈락 사유</a></li>
<li><b>내가 내야 할 돈.</b> 자부담 문구가 있으면 선정돼도 현금이 필요합니다. 부가가치세를 누가 내는지도 같이 봅니다.</li>
<li><b>가점.</b> 앞의 다섯 가지를 통과한 다음에 챙깁니다. 확인서 발급에 시간이 걸리면 이번 회차에는 못 쓸 수 있습니다. <a href="/guide/cert-guide/">확인서 안내</a></li>
</ol>
<p>앞에서 걸리면 뒤는 볼 필요가 없도록 순서를 잡았습니다. 사업계획서를 쓰기 전에 1~4번만 확인해도 헛수고를 크게 줄일 수 있습니다.</p>
<h2>집계 방법과 한계</h2>
<p>첨부된 공고문 전체가 아니라 공개 데이터로 받는 요약문과 지원대상 칸만 셌습니다. 그래서 실제 조건으로 걸려 있는 공고는
표의 숫자보다 많습니다. 낱말이 나왔는지만 봤으므로 '업력 제한 없음'처럼 반대 뜻으로 쓰인 경우도 일부 들어 있습니다.
개별 공고의 자격은 원문이 기준이며, 숫자는 매일 다시 계산합니다.</p>"""
    return ("eligibility-stats", "지원사업 자격 조건 통계 · 공고에 자주 나오는 조건과 업력 상한",
            f"지원 공고 {n:,}건의 요약문에서 업력·소재지·체납·자부담 같은 조건이 얼마나 나오는지 세었습니다. 가장 흔한 업력 상한은 {a_top[0]}년. 확인 순서까지.",
            body)


def guide_pages(stats):
    """guides.build() 와 같은 (slug, h1, desc, content) 목록. 표본이 부족하면 빈 목록."""
    if not stats or not stats["ages"] or not stats["by_cat"] or not stats["by_reg"]:
        return []
    return [_deadline(stats), _method(stats), _cond(stats)]
