"""T030 (US1): occurrence resolver on a fixture calendar (not the shipped data)."""

from __future__ import annotations

from datetime import date

from app.planner import occurrences
from app.planner.calendar import parse_calendar

FIXTURE = {
    "schemaVersion": 1,
    "version": "2026.1.1",
    "publishedAt": "2026-01-01",
    "moments": [
        {
            "id": "payday",
            "nameKey": "moments.payday.name",
            "kind": "payday",
            "rule": "monthly_window",
            "startDay": 25,
            "endDay": 1,
            "endMonthOffset": 1,
            "windowDaysBefore": 0,
            "windowDaysAfter": 0,
            "leadDays": 5,
            "occasion": "payday",
            "suggestedGoal": "promo",
            "sourceNote": "fixture",
        },
        {
            "id": "natal",
            "nameKey": "moments.natal.name",
            "kind": "religious",
            "rule": "fixed",
            "month": 12,
            "day": 25,
            "windowDaysBefore": 7,
            "windowDaysAfter": 1,
            "leadDays": 14,
            "occasion": "natal",
            "suggestedGoal": "occasion",
            "sourceNote": "fixture",
        },
        {
            "id": "imlek",
            "nameKey": "moments.imlek.name",
            "kind": "religious",
            "rule": "configured",
            "dates": [
                {"year": 2027, "date": "2027-02-06", "verified": False, "source": "fixture"},
            ],
            "windowDaysBefore": 7,
            "windowDaysAfter": 0,
            "leadDays": 14,
            "occasion": "imlek",
            "suggestedGoal": "occasion",
            "sourceNote": "fixture",
        },
        {
            "id": "nyepi",
            "nameKey": "moments.nyepi.name",
            "kind": "regional",
            "rule": "configured",
            "provinces": ["ID-BA"],
            "dates": [{"year": 2027, "date": "2027-03-08", "verified": True, "source": "fixture"}],
            "windowDaysBefore": 3,
            "windowDaysAfter": 0,
            "leadDays": 10,
            "occasion": "local_event",
            "suggestedGoal": "occasion",
            "sourceNote": "fixture",
        },
    ],
}
CAL = parse_calendar(FIXTURE)


def _ids(found):
    return [o.occurrence_id for o in found]


def test_fixed_and_payday_across_quarter_and_year_boundary():
    found = occurrences.resolve(CAL, "2026-12", 3)
    ids = _ids(found)
    assert "natal:2026-12-25" in ids
    assert {"payday:2026-12-25", "payday:2027-01-25", "payday:2027-02-25"} <= set(ids)
    payday = next(o for o in found if o.occurrence_id == "payday:2026-12-25")
    assert payday.end_date == date(2027, 1, 1)
    assert payday.lead_start == date(2026, 12, 20)
    assert payday.latest_start == date(2026, 12, 23)


def test_configured_unverified_and_missing_year():
    found = occurrences.resolve(CAL, "2027-02", 1)
    imlek = next(o for o in found if o.moment_id == "imlek")
    assert imlek.date_status == "unverified"
    assert imlek.date == date(2027, 2, 6)
    unset = [o for o in occurrences.resolve(CAL, "2026-02", 1) if o.moment_id == "imlek"]
    assert unset and unset[0].date_status == "unset" and unset[0].date is None


def test_regional_only_for_province():
    assert "nyepi:2027-03-08" not in _ids(occurrences.resolve(CAL, "2027-03", 1))
    bali = occurrences.resolve(CAL, "2027-03", 1, province="ID-BA")
    assert "nyepi:2027-03-08" in _ids(bali)
    assert next(o for o in bali if o.moment_id == "nyepi").occasion == "local_event"


def test_time_zones_change_local_today():
    from datetime import UTC, datetime

    now = datetime(2026, 12, 31, 16, 30, tzinfo=UTC)
    assert occurrences.today_in("Asia/Jakarta", now) == date(2026, 12, 31)
    assert occurrences.today_in("Asia/Makassar", now) == date(2027, 1, 1)
    assert occurrences.today_in("Asia/Jayapura", now) == date(2027, 1, 1)


def test_find_and_custom_moment():
    custom = [{"id": "cm-01ABCDEFGHJK", "name": "Ulang tahun toko", "date": "2027-01-10"}]
    occ = occurrences.find(CAL, "cm-01ABCDEFGHJK:2027-01-10", custom_moments=custom)
    assert occ is not None and occ.occasion == "local_event" and occ.custom_name
    assert occurrences.find(CAL, "natal:2026-12-24") is None
    missing = occurrences.find(CAL, "imlek:2030-01-01")
    assert missing is not None and missing.date_status == "unset"
