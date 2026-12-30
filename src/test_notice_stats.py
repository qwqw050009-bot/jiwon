# -*- coding: utf-8 -*-
"""통계 가이드와 가이드 보강분."""
import os
import re
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))

import config
import guides
import guides_more
import notice_stats as ns


def _row(i, days, **kw):
    e = date(2026, 9, 4) + timedelta(days=7 * (i % 10))   # 금요일
    r = {"id": str(i), "title": "공고", "category": "창업", "region": "서울", "period_type": "dated",
         "apply_start": (e - timedelta(days=days - 1)).isoformat(), "apply_end": e.isoformat(),
         "method": "이메일 접수 (a@b.kr)", "overview": "창업 7년 이내 기업", "points": [], "is_open": True}
    r.update(kw)
    return r


def test_counts_are_exact():
    rows = [_row(i, 10) for i in range(200)] + [_row(i, 20, method="방문 접수") for i in range(200, 400)]
    rows.append(_row(999, 5, period_type="always", title="추가모집"))
    s = ns.compute({}, rows)
    assert s["n"] == 401 and s["dated"] == 400 and s["always"] == 1
    assert dict(s["buckets"])["8~14일"] == 200 and dict(s["buckets"])["15~21일"] == 200
    assert s["weekday"][4] == 400
    assert s["by_cat"] == [("창업", 400, 15, 50)]
    assert dict(s["method"])["방문"] == 200 and s["offline_only"] == 200
    assert s["renotice_any"] == 1
    assert s["ages"][7] == 401
    pages = ns.guide_pages(s)
    assert [p[0] for p in pages] == ["deadline-stats", "apply-method-stats", "eligibility-stats"]
    for slug, _, desc, body in pages:
        assert slug in guides.TAGS and len(desc) < 160
        assert len(re.sub(r"<[^>]+>|\s+", "", body)) > 1000, slug
        assert body.count("<table") == body.count("</table>")
    assert "중앙값 15일" in ns.hub_sentence(s, "/category/startup/", "창업")
    assert ns.hub_sentence(s, "/region/jeju/", "제주") == ""


def test_archive_and_rows_merge_by_id():
    assert len(ns.merge({"1": {"id": "1"}}, [{"id": "1"}, {"id": "2"}])) == 2


def test_small_sample_makes_no_page():
    assert ns.compute({}, [_row(1, 10)]) is None
    assert ns.guide_pages(None) == [] and ns.hub_sentence(None, "/region/seoul/", "서울") == ""


def test_expanded_guides_are_wired_and_longer():
    rows = {g[0]: g[3] for g in guides.build()}
    for slug, extra in guides_more.MORE.items():
        assert slug in rows, slug
        assert extra.strip()[:60] in rows[slug], slug
        assert len(" ".join(re.sub(r"<[^>]+>", "", rows[slug]).split())) >= 1300, slug
        for t in ("ul", "ol", "table", "p", "li"):
            assert len(re.findall(rf"<{t}[ >]", extra)) == extra.count(f"</{t}>"), (slug, t)
        assert guides.updated_of(slug) == guides_more.MORE_UPDATED


def test_no_manual_ad_units_before_approval():
    assert bool(config.SITE["adsense_slots"]) == config.ADSENSE_APPROVED
    assert config.SITE["adsense_client"]


def test_tables_do_not_share_button_class():
    """.cmp 는 비교 버튼(글자 숨김)이다. 표에 쓰면 표 글자가 안 보인다(2026-12-31)."""
    root = os.path.join(os.path.dirname(__file__), "..")
    for d in ("templates", "src"):
        for f in os.listdir(os.path.join(root, d)):
            if f.endswith((".html", ".py")) and not f.startswith("test_"):
                assert '<table class="cmp"' not in open(os.path.join(root, d, f), encoding="utf-8").read(), f


if __name__ == "__main__":
    test_counts_are_exact()
    test_archive_and_rows_merge_by_id()
    test_small_sample_makes_no_page()
    test_expanded_guides_are_wired_and_longer()
    test_no_manual_ad_units_before_approval()
    test_tables_do_not_share_button_class()
    print("notice stats tests ok")
