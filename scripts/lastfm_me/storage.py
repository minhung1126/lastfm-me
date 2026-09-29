from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .scrobbles import stable_id


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_number} is not valid JSONL") from exc
    return records


def read_existing(path: Path) -> list[dict[str, Any]]:
    records = _read_jsonl(path)
    for record in records:
        record["id"] = stable_id(record)
    return records


def read_scrobbles(path: Path) -> list[dict[str, Any]]:
    return [record for record in _read_jsonl(path) if "uts" in record]


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    records = sorted(
        records,
        key=lambda item: (
            int(item.get("uts") or 0),
            str(item.get("artist") or "").casefold(),
            str(item.get("track") or "").casefold(),
            str(item.get("album") or "").casefold(),
        ),
    )
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True))
            handle.write("\n")
    tmp_path.replace(path)
