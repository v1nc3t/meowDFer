"""Build a volume interval file from the MangaDex API (https://api.mangadex.org/docs/)."""
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from rich.markup import escape
from urllib3.util.retry import Retry

API = "https://api.mangadex.org"
TIMEOUT = (10, 30)
PAGE_SIZE = 500
MAX_ENTRIES = 10_000  # the API rejects offset + limit above this
DOUJINSHI_TAG = "b13b2a48-c720-44a9-9c77-39c9979373fb"
UUID_RX = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)


@dataclass
class Intervals:
    volumes: list[tuple[int, int]] = field(default_factory=list)  # (first, last) chapter of volume 1, 2, ...
    warnings: list[str] = field(default_factory=list)


def _make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=0.6, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def _get(session: requests.Session, path: str, **params) -> dict:
    response = session.get(f"{API}{path}", params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def _main_title(manga: dict) -> str:
    return next(iter(manga["attributes"]["title"].values()), manga["id"])


def _all_titles(manga: dict) -> set[str]:
    attrs = manga["attributes"]
    return {t.casefold() for names in [attrs["title"], *attrs["altTitles"]] for t in names.values()}


def find_manga(session: requests.Session, query: str) -> tuple[dict, list[dict]]:
    """Resolve a title, MangaDex URL or MangaDex ID to (best match, other matches)."""
    query = query.strip()
    is_url = "://" in query
    match = UUID_RX.search(query)
    if match and (match.group() == query or (is_url and "mangadex.org/" in query)):
        return _get(session, f"/manga/{match.group()}", **{"includes[]": "author"})["data"], []
    if is_url:
        raise ValueError("only MangaDex title URLs are supported; pass the manga title instead")

    found = _get(session, "/manga", **{
        "title": query, "limit": 20, "order[followedCount]": "desc",
        "excludedTags[]": DOUJINSHI_TAG, "includes[]": "author",
    })["data"]
    if not found:
        raise ValueError(f"no manga found for '{query}'")
    # Stable sort: exact title matches first, most followed first within each group.
    found.sort(key=lambda m: query.casefold() not in _all_titles(m))
    return found[0], found[1:]


def fetch_chapters(session: requests.Session, manga_id: str, language: str | None) -> list[dict]:
    # includeUnavailable keeps chapters whose pages were taken down; their numbering is still valid.
    params: dict = {"limit": PAGE_SIZE, "includeUnavailable": "1", "order[chapter]": "asc"}
    if language:
        params["translatedLanguage[]"] = language

    chapters: list[dict] = []
    for offset in range(0, MAX_ENTRIES, PAGE_SIZE):
        page = _get(session, f"/manga/{manga_id}/feed", offset=offset, **params)
        chapters.extend(entry["attributes"] for entry in page["data"])
        if offset + PAGE_SIZE >= page["total"]:
            break
    return chapters


def assign_volumes(chapters: list[dict]) -> dict[int, int]:
    """Map whole chapter numbers to volumes.

    Entries are user submitted, so some carry a wrong volume. Every entry is a vote,
    and the best-voted assignment where volumes never go backwards wins.
    """
    votes: dict[int, Counter] = defaultdict(Counter)
    for entry in chapters:
        chapter, volume = entry.get("chapter") or "", entry.get("volume") or ""
        if re.fullmatch(r"[0-9]+", chapter) and re.fullmatch(r"[0-9]+", volume) and int(chapter) and int(volume):
            votes[int(chapter)][int(volume)] += 1

    # best[v] = (score, path) of the best assignment ending in volume v.
    best: dict[int, tuple[int, Any]] = {}
    for chapter in sorted(votes):
        updates = {}
        for volume, count in votes[chapter].items():
            score, path = max(
                (b for v, b in best.items() if v <= volume), key=lambda b: b[0], default=(0, None)
            )
            updates[volume] = (score + count, (chapter, volume, path))
        for volume, candidate in updates.items():
            if volume not in best or candidate[0] > best[volume][0]:
                best[volume] = candidate

    assigned = {}
    path = max(best.values(), key=lambda b: b[0])[1] if best else None
    while path:
        chapter, volume, path = path
        assigned[chapter] = volume
    return assigned


def build_intervals(chapters: list[dict], last_volume: str | None, last_chapter: str | None) -> Intervals:
    by_volume: dict[int, list[int]] = defaultdict(list)
    for chapter, volume in assign_volumes(chapters).items():
        by_volume[volume].append(chapter)

    result = Intervals()
    if not by_volume:
        return result

    # The interval file is positional, so it can only hold volumes 1..N without holes.
    count = 0
    while count + 1 in by_volume:
        count += 1
    if count < max(by_volume):
        result.warnings.append(f"no usable chapter data for volume {count + 1}; later volumes were left out")

    previous_end = 0
    for volume in range(1, count + 1):
        numbers = sorted(by_volume[volume])
        first, last = numbers[0], numbers[-1]

        if first > previous_end + 1:
            result.warnings.append(
                f"chapters {previous_end + 1}-{first - 1} have no known volume; "
                f"check where volume {volume} starts"
            )

        if volume == count:
            if str(volume) == last_volume and (last_chapter or "").isdecimal() and int(last_chapter) >= first:
                last = int(last_chapter)
            else:
                # Nothing after this volume confirms its end: stop at the first gap.
                last = first
                while last + 1 in numbers:
                    last += 1
                result.warnings.append(f"volume {volume} is the latest one known and may be incomplete")

        result.volumes.append((first, last))
        previous_end = last
    return result


def format_output(manga: dict, intervals: Intervals, verbose: bool) -> str:
    """Comma separated last chapters; details go in '#' lines, which the merge step ignores."""
    lines = []
    if verbose:
        attrs = manga["attributes"]
        authors = [
            r["attributes"]["name"] for r in manga.get("relationships", [])
            if r["type"] == "author" and r.get("attributes")
        ]
        info = {
            "Title": _main_title(manga),
            "Author": ", ".join(authors),
            "Year": attrs.get("year"),
            "Status": attrs.get("status"),
            "Source": f"https://mangadex.org/title/{manga['id']}",
        }
        lines += [f"# {key}: {value}" for key, value in info.items() if value]
        lines += [
            f"# volume {n}: {first}-{last} ({last - first + 1} chapters)"
            for n, (first, last) in enumerate(intervals.volumes, 1)
        ]
        lines += [f"# WARNING: {warning}" for warning in intervals.warnings]
    lines.append(", ".join(str(last) for _, last in intervals.volumes))
    return "\n".join(lines) + "\n"


def run(query: str, dest_path: str, verbose: bool = False, console: Any = None) -> bool:
    try:
        with _make_session() as session:
            manga, others = find_manga(session, query)
            attrs = manga["attributes"]
            console.print(f"[blue]Matched:[/blue] {escape(_main_title(manga))} (https://mangadex.org/title/{manga['id']})")
            if others:
                console.print("Not the right one? Pass a MangaDex URL instead. Other matches:")
                for other in others[:4]:
                    console.print(f"  {escape(_main_title(other))}: https://mangadex.org/title/{other['id']}")

            # Languages can number chapters differently, so only mix them when English falls short.
            last = attrs.get("lastVolume"), attrs.get("lastChapter")
            intervals = build_intervals(fetch_chapters(session, manga["id"], "en"), *last)
            if intervals.warnings or not intervals.volumes:
                mixed = build_intervals(fetch_chapters(session, manga["id"], None), *last)
                intervals = max(intervals, mixed, key=lambda i: (len(i.volumes), -len(i.warnings)))
    except (requests.RequestException, ValueError) as e:
        console.print(f"[bold red]MangaDex Error:[/bold red] {escape(str(e))}")
        return False

    for warning in intervals.warnings:
        console.print(f"[bold yellow]Warning:[/bold yellow] {warning}")
    if not intervals.volumes:
        console.print("[bold red]Data Error:[/bold red] MangaDex has no usable volume data for this manga.")
        return False

    text = format_output(manga, intervals, verbose)
    if verbose:
        console.print(text, markup=False, highlight=False)
    try:
        os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
        with open(dest_path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        console.print(f"[bold red]Write Error:[/bold red] {escape(str(e))}")
        return False

    console.print(f"[blue]Wrote:[/blue] {len(intervals.volumes)} volumes to {escape(str(dest_path))}")
    return True
