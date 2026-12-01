import importlib.util
from pathlib import Path

import pytest

from surakshit.activation import Quake, is_aftershock, manual_event
from surakshit.store import LocalStore
from surakshit.writer import event_for

# 2026-12-01 04:12:30 UTC
NOW = 1_796_098_350_000


def _script():
    path = Path(__file__).resolve().parent.parent / "scripts" / "open_event.py"
    spec = importlib.util.spec_from_file_location("open_event", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_id_is_built_from_the_start_time():
    e = manual_event("drill", 0, "Kathmandu drill", NOW)
    assert e["event_id"] == "2026-12-01T0412Z-drill"
    assert e["event_id"][:16] == Quake("x", ("x",), NOW, 0, 0, 0, 0, "").event_id[:16]  # same format
    assert e["started_at"] == NOW


def test_a_later_manual_event_sorts_after_an_earlier_automatic_one():
    store = LocalStore()
    earlier = Quake("us1", ("us1",), NOW - 3_600_000, 28.2, 84.7, 10, 5.8, "Gorkha")
    store.create_event({"event_id": earlier.event_id, "started_at": earlier.time_ms, "mag": 5.8})
    drill = manual_event("drill", 0, "Drill", NOW)
    store.create_event(drill)
    assert store.list_events()[0]["event_id"] == drill["event_id"]
    assert event_for(NOW + 1000, store.list_events()) == drill["event_id"]


@pytest.mark.parametrize("mag,severity", [(0, "watch"), (5.4, "watch"), (5.5, "major"), (6.5, "major")])
def test_severity_follows_the_activator_threshold(mag, severity):
    assert manual_event("manual", mag, "Gorkha", NOW)["severity"] == severity


@pytest.mark.parametrize("label", ["", "Drill", "drill event", "-drill", "drill-", "x" * 41, "ड्रिल"])
def test_bad_labels_are_rejected(label):
    with pytest.raises(ValueError):
        manual_event(label, 0, "Drill", NOW)


@pytest.mark.parametrize("mag", [-1, 10.5])
def test_bad_magnitudes_are_rejected(mag):
    with pytest.raises(ValueError):
        manual_event("drill", mag, "Drill", NOW)


def test_empty_place_is_rejected():
    with pytest.raises(ValueError):
        manual_event("drill", 0, "  ", NOW)


def test_usgs_id_lets_the_activator_recognise_the_same_quake_later():
    event = manual_event("gorkha", 6.4, "Gorkha", NOW, usgs_id="us7000abcd")
    late = Quake("us7000abcd", ("us7000abcd",), NOW - 120_000, 28.2, 84.7, 10, 6.5, "Gorkha")
    assert is_aftershock(late, [event]) is event
    without = manual_event("gorkha", 6.4, "Gorkha", NOW)
    assert is_aftershock(late, [without]) is None  # would have opened a duplicate event


def test_script_opens_the_event_and_reports_an_existing_one(capsys):
    script, store = _script(), LocalStore()
    argv = ["--label", "drill", "--mag", "0", "--place", "Drill"]
    assert script.main(argv, store=store, now_ms=NOW) == 0
    assert "opened" in capsys.readouterr().out
    assert len(store.list_events()) == 1
    assert script.main(argv, store=store, now_ms=NOW) == 1
    assert "already exists" in capsys.readouterr().err


def test_script_rejects_a_bad_label_with_a_usage_error():
    with pytest.raises(SystemExit) as exc:
        _script().main(["--label", "My Drill", "--mag", "0", "--place", "Drill"], store=LocalStore(), now_ms=NOW)
    assert exc.value.code == 2
