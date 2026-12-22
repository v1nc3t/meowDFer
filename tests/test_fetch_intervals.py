import pytest
import requests
from rich.console import Console

from meowdfer.commands.intervals import fetch_intervals as fi
from meowdfer.utils.file_utils import get_volumes_file

MANGA_ID = "00000000-0000-0000-0000-000000000001"


def entries(*ranges):
    return [{"chapter": str(c), "volume": str(v)} for v, a, b in ranges for c in range(a, b + 1)]


def manga(title="X", manga_id=MANGA_ID, last=(None, None)):
    return {
        "id": manga_id,
        "attributes": {"title": {"en": title}, "altTitles": [], "year": 2003, "status": "completed",
                       "lastVolume": last[0], "lastChapter": last[1]},
        "relationships": [{"type": "author", "attributes": {"name": "Someone"}}],
    }


def test_complete_series_has_no_warnings():
    result = fi.build_intervals(entries((1, 1, 7), (2, 8, 16)), "2", "16")
    assert result.volumes == [(1, 7), (8, 16)]
    assert result.warnings == []


def test_mislabelled_chapters_are_outvoted():
    data = entries((1, 1, 7), (2, 8, 16)) + [{"chapter": "232", "volume": "1"}, {"chapter": "3", "volume": "2"}]
    assert fi.build_intervals(data * 2, "2", "16").volumes == [(1, 7), (8, 16)]


def test_ignores_decimals_and_missing_numbers():
    data = entries((1, 1, 3)) + [
        {"chapter": "3.5", "volume": "1"}, {"chapter": None, "volume": "1"},
        {"chapter": "4", "volume": None}, {"chapter": "0", "volume": "0"},
    ]
    assert fi.build_intervals(data, "1", "3").volumes == [(1, 3)]


def test_missing_volume_stops_output_with_warning():
    result = fi.build_intervals(entries((1, 1, 5), (3, 11, 15)), "3", "15")
    assert result.volumes == [(1, 5)]
    assert "volume 2" in result.warnings[0]


def test_unconfirmed_last_volume_stops_at_gap():
    result = fi.build_intervals(entries((1, 1, 5), (1, 20, 20)), None, None)
    assert result.volumes == [(1, 5)]
    assert result.warnings


def test_gap_between_volumes_warns():
    result = fi.build_intervals(entries((1, 1, 5), (2, 8, 10)), "2", "10")
    assert "chapters 6-7" in result.warnings[0]


def test_no_volume_data():
    assert fi.build_intervals([{"chapter": "1", "volume": None}], None, None).volumes == []


def test_find_manga_prefers_exact_title(monkeypatch):
    found = [manga("Naruto Gaiden", "a"), manga("Naruto", "b")]
    monkeypatch.setattr(fi, "_get", lambda *a, **k: {"data": found})
    assert fi.find_manga(None, "naruto")[0]["id"] == "b"


def test_find_manga_rejects_other_urls():
    with pytest.raises(ValueError, match="MangaDex"):
        fi.find_manga(None, "https://en.wikipedia.org/wiki/Gyo")


def test_fetch_chapters_reads_every_page(monkeypatch):
    offsets = []

    def fake_get(session, path, offset, **params):
        offsets.append(offset)
        return {"data": [{"attributes": {"chapter": str(offset)}}], "total": 1200}

    monkeypatch.setattr(fi, "_get", fake_get)
    assert len(fi.fetch_chapters(None, MANGA_ID, "en")) == 3
    assert offsets == [0, 500, 1000]


@pytest.mark.parametrize("verbose", [False, True])
def test_run_output_is_readable_by_merge(tmp_path, monkeypatch, verbose):
    monkeypatch.setattr(fi, "find_manga", lambda s, q: (manga(last=("2", "16")), []))
    monkeypatch.setattr(fi, "fetch_chapters", lambda *a: entries((1, 1, 7), (2, 8, 16)))
    dest = tmp_path / "vols.txt"
    assert fi.run("X", str(dest), verbose, Console(quiet=True))
    assert get_volumes_file(str(dest)) == [7, 16]
    assert ("# Author: Someone" in dest.read_text()) is verbose


def test_run_network_error_keeps_existing_file(tmp_path, monkeypatch):
    def fail(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(fi, "_get", fail)
    dest = tmp_path / "vols.txt"
    dest.write_text("1, 2")
    assert not fi.run("X", str(dest), console=Console(quiet=True))
    assert dest.read_text() == "1, 2"
