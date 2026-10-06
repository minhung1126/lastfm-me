from __future__ import annotations

import hashlib
from typing import Any


ALBUM_LOOKUP_FAILURE_FIELDS = ("album_lookup_status", "album_lookup_error")


def positive_duration_ms(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return 0
    try:
        duration = int(value)
    except (ValueError, TypeError):
        return 0
    return duration if duration > 0 else 0


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def text_field(value: Any) -> str:
    if isinstance(value, dict):
        for key in ("#text", "name", "title"):
            text = str(value.get(key) or "").strip()
            if text:
                return text
        return ""
    if value is None:
        return ""
    return str(value).strip()


def mbid_field(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("mbid") or "").strip()
    return ""


def stable_id(record: dict[str, Any]) -> str:
    parts = [
        str(record.get("uts", "")),
        str(record.get("artist", "")).casefold(),
        str(record.get("track", "")).casefold(),
    ]
    digest = hashlib.sha1("\x1f".join(parts).encode("utf-8")).hexdigest()
    return digest[:20]


def image_items(value: Any) -> list[dict[str, str]]:
    items = []
    for image in as_list(value):
        if isinstance(image, dict):
            items.append(
                {
                    "size": str(image.get("size") or ""),
                    "url": str(image.get("#text") or ""),
                }
            )
    return items


def is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, list):
        return len(value) == 0
    if isinstance(value, dict):
        return len(value) == 0
    return False


def has_image_url(value: Any) -> bool:
    for image in as_list(value):
        if isinstance(image, dict) and str(image.get("url") or "").strip():
            return True
    return False


def clear_album_lookup_failure(record: dict[str, Any]) -> None:
    for key in ALBUM_LOOKUP_FAILURE_FIELDS:
        record.pop(key, None)


def merge_record(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """Merge a refetched scrobble without dropping enriched metadata."""
    merged = dict(existing)

    for key, value in incoming.items():
        if key == "duration_ms":
            if positive_duration_ms(value):
                merged[key] = positive_duration_ms(value)
            continue

        if key.startswith("duration_lookup_") and positive_duration_ms(existing.get("duration_ms")):
            continue

        if key == "image":
            if has_image_url(value) or not has_image_url(merged.get(key)):
                merged[key] = value
            continue

        if key == "album_source":
            if not is_blank(incoming.get("album")) and not is_blank(value):
                merged[key] = value
            elif is_blank(merged.get(key)) and not is_blank(value):
                merged[key] = value
            continue

        if key == "loved":
            merged[key] = value
            continue

        if not is_blank(value) or is_blank(merged.get(key)):
            merged[key] = value

    if not is_blank(merged.get("album")):
        clear_album_lookup_failure(merged)

    merged["id"] = stable_id(merged)
    return merged


def normalize_name(value: Any) -> str:
    return " ".join(str(value or "").split())


def artist_key(record: dict[str, Any]) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    return (artist.casefold(), artist) if artist else None


def album_key(record: dict[str, Any]) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    album = normalize_name(record.get("album"))
    if not artist or not album:
        return None
    return (f"{artist.casefold()}\x1f{album.casefold()}", f"{album} - {artist}")


def track_key(record: dict[str, Any]) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    track = normalize_name(record.get("track"))
    if not artist or not track:
        return None
    return (f"{artist.casefold()}\x1f{track.casefold()}", f"{track} - {artist}")


def entity_key(record: dict[str, Any], entity: str) -> tuple[str, str] | None:
    if entity == "artists":
        return artist_key(record)
    if entity == "albums":
        return album_key(record)
    if entity == "tracks":
        return track_key(record)
    raise ValueError(f"Unknown entity: {entity}")
