"""Restore a consistent paper-data snapshot, never silently use stale seed files."""
from __future__ import annotations

import datetime as dt
import json
import os
import urllib.request
from pathlib import Path
from typing import Callable

NAMES = ("papers.json", "conference_papers.json")
PAGES_BASE = "https://benoni-t.github.io/paper-daily/data"


def validate_snapshot(reader: Callable[[str], bytes]) -> tuple[dt.datetime, dict[str, bytes]]:
    files = {}
    stamps = set()
    for name in NAMES:
        raw = reader(name)
        payload = json.loads(raw)
        if not isinstance(payload, dict) or not isinstance(payload.get("papers"), list):
            raise ValueError(f"Invalid paper snapshot: {name}")
        stamp = dt.datetime.fromisoformat(payload["generated_at_iso"].replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError(f"Missing timezone: {name}")
        if stamp > dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1):
            raise ValueError(f"Future snapshot: {name}")
        stamps.add(stamp)
        files[name] = raw
    if len(stamps) != 1:
        raise ValueError("Snapshot timestamps disagree")
    return stamps.pop(), files


def read_pages(name: str) -> bytes:
    request = urllib.request.Request(
        f"{PAGES_BASE}/{name}",
        headers={"User-Agent": "paper-daily-history-recovery/1.0", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def restore_history(
    cache: Path, output: Path, *, allow_missing: bool = False,
    pages_reader: Callable[[str], bytes] = read_pages,
) -> str | None:
    candidates = []
    for name, reader in (
        ("cache", lambda filename: (cache / filename).read_bytes()),
        ("pages", pages_reader),
    ):
        try:
            stamp, files = validate_snapshot(reader)
            candidates.append((stamp, name, files))
        except Exception as exc:
            print(f"Cannot restore {name}: {exc}", flush=True)
    if not candidates:
        if allow_missing:
            print("Explicit reset requested; no historical snapshot available.", flush=True)
            return None
        raise RuntimeError("No valid historical snapshot; refusing to overwrite with repository seed data.")
    stamp, source, files = max(candidates, key=lambda item: (item[0], item[1] == "cache"))
    output.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        temporary = output / (name + ".restore.tmp")
        temporary.write_bytes(raw)
        temporary.replace(output / name)
    print(f"Restored {source} snapshot: {stamp.isoformat()}", flush=True)
    return source


if __name__ == "__main__":
    restore_history(
        Path(".paper-cache"), Path("web/data"),
        allow_missing=os.getenv("ALLOW_MISSING_HISTORY", "").lower() == "true",
    )
