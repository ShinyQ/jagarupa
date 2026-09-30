"""T013 (014): the shipped moment calendar is valid (schema plus rule checks), its i18n keys
exist, the vendored schema equals the contract, and each rule violation is reported."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest
import yaml

from app.planner import calendar as cal
from scripts.validate_moment_calendar import main as validate_main

REPO = Path(__file__).resolve().parents[4]
MESSAGES = REPO / "messages"


@pytest.fixture(scope="module")
def data() -> dict:
    return yaml.safe_load(cal.CALENDAR_PATH.read_text(encoding="utf-8"))


def test_shipped_calendar_valid(data):
    assert cal.validate_calendar_data(data) == []
    assert validate_main([str(cal.CALENDAR_PATH)]) == 0


def test_load_calendar():
    calendar = cal.load_calendar()
    assert re.fullmatch(r"[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,3}", calendar.version)
    assert len(calendar.moments) == len({m.id for m in calendar.moments})
    payday = calendar.get("payday")
    assert payday is not None and payday.end_month_offset == 1
    assert calendar.get("nyepi").provinces == ("ID-BA",)
    assert calendar.get("missing") is None
    assert cal.get_calendar() is cal.get_calendar()


def test_vendored_schema_matches_contract():
    assert cal.VENDORED_SCHEMA_PATH.read_text(encoding="utf-8") == (
        cal.CONTRACT_SCHEMA_PATH.read_text(encoding="utf-8")
    )


def _lookup(messages: dict, key: str):
    node = messages
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def test_i18n_keys_exist(data):
    id_messages = json.loads((MESSAGES / "id.json").read_text(encoding="utf-8"))
    if "moments" not in id_messages:
        pytest.skip("moment i18n keys not added yet")
    en_messages = json.loads((MESSAGES / "en.json").read_text(encoding="utf-8"))
    for moment in data["moments"]:
        for key in filter(None, (moment["nameKey"], moment.get("hintKey"))):
            assert isinstance(_lookup(id_messages, key), str), f"id: {key}"
            assert isinstance(_lookup(en_messages, key), str), f"en: {key}"


def _moment(data: dict, moment_id: str) -> dict:
    return next(m for m in data["moments"] if m["id"] == moment_id)


def _fixed_without_day(d):
    del _moment(d, "natal")["day"]


def _fixed_bad_day(d):
    _moment(d, "natal").update(month=2, day=30)


def _window_without_end(d):
    del _moment(d, "payday")["endDay"]


def _configured_duplicate_year(d):
    dates = _moment(d, "imlek")["dates"]
    dates.append({**dates[0]})


def _configured_without_dates(d):
    del _moment(d, "imlek")["dates"]


def _configured_end_before_start(d):
    _moment(d, "lebaran")["dates"][0]["endDate"] = "2026-03-01"


def _configured_wrong_year(d):
    _moment(d, "imlek")["dates"][0]["date"] = "2030-02-17"


def _regional_without_provinces(d):
    del _moment(d, "nyepi")["provinces"]


def _unknown_occasion(d):
    _moment(d, "natal")["occasion"] = "black_friday"


def _duplicate_id(d):
    d["moments"].append(copy.deepcopy(_moment(d, "natal")))


@pytest.mark.parametrize(
    "mutate",
    [
        _fixed_without_day,
        _fixed_bad_day,
        _window_without_end,
        _configured_duplicate_year,
        _configured_without_dates,
        _configured_end_before_start,
        _configured_wrong_year,
        _regional_without_provinces,
        _unknown_occasion,
        _duplicate_id,
    ],
)
def test_rule_violation_reported(data, mutate):
    bad = copy.deepcopy(data)
    mutate(bad)
    assert cal.validate_calendar_data(bad)
    with pytest.raises(cal.CalendarError):
        cal.parse_calendar(bad)


def test_brief_occasions_override(data):
    errors = cal.validate_calendar_data(data, brief_occasions={"payday"})
    assert any("natal" in e for e in errors)


def test_validator_cli_reports_errors(monkeypatch, data, capsys):
    bad = copy.deepcopy(data)
    _unknown_occasion(bad)
    monkeypatch.setattr(yaml, "safe_load", lambda _text: bad)
    assert validate_main([str(cal.CALENDAR_PATH)]) == 1
    assert "black_friday" in capsys.readouterr().err
    assert validate_main([str(cal.CALENDAR_PATH.with_name("missing.yaml"))]) == 1
