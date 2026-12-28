import json
from pathlib import Path
from time import perf_counter

import pytest

from clinic_platform.catalog.search import Catalog, Query, SearchError


FIXTURE = Path(__file__).resolve().parents[2] / "specs/007-discover-providers/review-fixtures.json"


def fixture_projection():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cards = []
    aliases = {}
    for row in fixture["listings"]:
        ref = row["doctor"]
        cards.append({
            "id": ref, "doctor_id": ref, "doctor": row["names"],
            "clinic_id": row["clinic"], "clinic": row["clinic_names"],
            "branch_id": row["clinic"], "branch": row["clinic_names"],
            "specialties": [{"code": row["specialty"], "ar": row["specialty_ar"], "en": row["specialty"]}],
            "governorate": {"code": row["governorate"]}, "area": {"code": row["area"]},
            "service_type": row["visit_type"], "service": {}, "currency": row["currency"],
            "amount_minor": row["amount_minor"], "tz": "Africa/Cairo", "gender": "female",
        })
        aliases[ref] = tuple(row["aliases"].values())
    return fixture, {"cards": cards, "clinics": []}, aliases


def test_bilingual_relevance_fixtures_rank_in_top_five():
    fixture, data, aliases = fixture_projection()
    catalog = Catalog(lambda: data, approved_aliases=aliases)
    elapsed = []
    for row in fixture["relevance_labels"]:
        start = perf_counter()
        result = catalog.list_doctors(Query(q=row["q"], **row["filters"]), row["locale"])
        elapsed.append(perf_counter() - start)
        assert any(
            item["doctor_id"] == row["expected_doctor"] and item["clinic_id"] == row["expected_clinic"]
            for item in result["items"][:5]
        ), row["case"]
    assert len(elapsed) == 50
    assert sorted(elapsed)[47] <= 0.5  # In-process fixture check. Pilot traffic remains a separate benchmark.


def test_cursor_is_bound_to_verified_snapshot_and_filters():
    _, data, _ = fixture_projection()
    catalog = Catalog(lambda: data)
    query = Query(limit=1)
    page = catalog.list_doctors(query, "en-EG")
    cursor = page["next_cursor"]
    second = catalog.list_doctors(Query(cursor=cursor, limit=1), "en-EG")
    assert second["items"][0]["id"] != page["items"][0]["id"]
    for altered, locale in ((Query(cursor=cursor, limit=1, q="sara"), "en-EG"), (Query(cursor=cursor, limit=1), "ar-EG")):
        with pytest.raises(SearchError, match="stale_cursor"):
            catalog.list_doctors(altered, locale)
    data["cards"].pop()
    with pytest.raises(SearchError, match="stale_cursor"):
        catalog.list_doctors(Query(cursor=cursor, limit=1), "en-EG")


def test_date_requires_live_availability_and_price_sort_excludes_unknown_amounts():
    _, data, _ = fixture_projection()
    catalog = Catalog(lambda: data)
    with pytest.raises(SearchError, match="availability_unavailable"):
        catalog.list_doctors(Query(date="2030-01-01"), "ar-EG")
    results = catalog.list_doctors(Query(max_fee="٤٥٠٠٠", gender="female", sort="price"), "en-EG")
    amounts = [item["amount_minor"] for item in results["items"]]
    assert amounts == sorted(amounts) and all(0 < value <= 45000 for value in amounts)


def test_comparison_rechecks_the_source_and_omits_unknown_fees():
    _, data, _ = fixture_projection()
    catalog = Catalog(lambda: data)
    refs = ["cd-doc-01", "cd-doc-02"]
    result = catalog.comparison(refs)
    assert result["items"][0]["doctor"] == result["items"][1]["doctor"]
    assert result["items"][0]["clinic_id"] != result["items"][1]["clinic_id"]
    assert not result["comparable"] and result["items"][1]["amount_minor"] is None
    data["cards"].pop(1)
    updated = catalog.comparison(refs)
    assert updated["omitted"] == 1 and len(updated["items"]) == 1
