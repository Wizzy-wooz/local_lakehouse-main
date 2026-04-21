from __future__ import annotations

import csv
import html
import json
import logging
import os
import re
import ssl
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.error import URLError
from urllib.request import Request, urlopen


LOGGER = logging.getLogger(__name__)

BASE_URL = os.getenv("TITANSDB_BASE_URL", "https://www.titansdb.com").rstrip("/")
DEFAULT_GUILD_IDS = "667c6ed6af0917e19b4093b0"
DEFAULT_RANK_FIELDS = "networth,investments,starpower"


def _env_list(env_name: str, fallback: str) -> list[str]:
    raw_value = os.getenv(env_name, fallback)
    return [value.strip() for value in raw_value.split(",") if value.strip()]


def _env_int(env_name: str, fallback: int) -> int:
    value = os.getenv(env_name, str(fallback)).strip()
    try:
        return max(1, int(value))
    except ValueError:
        return fallback


def _fetch_text(path: str, params: dict[str, Any] | None = None) -> str:
    url = f"{BASE_URL}{path}"
    if params:
        url = f"{url}?{urlencode(params)}"

    request = Request(
        url=url,
        headers={
            "User-Agent": "local-lakehouse-titansdb-fetcher/1.0",
            "Accept": "application/json,text/html,*/*",
        },
    )
    try:
        with urlopen(request, timeout=40) as response:
            return response.read().decode("utf-8", errors="replace")
    except URLError as error:
        allow_insecure_ssl = os.getenv("TITANSDB_ALLOW_INSECURE_SSL", "1") == "1"
        is_cert_error = isinstance(error.reason, ssl.SSLCertVerificationError)
        if not allow_insecure_ssl or not is_cert_error:
            raise

        LOGGER.warning("Retrying request with insecure SSL context: %s", url)
        insecure_context = ssl._create_unverified_context()
        with urlopen(request, timeout=40, context=insecure_context) as response:
            return response.read().decode("utf-8", errors="replace")


def _strip_tags(text: str) -> str:
    without_tags = re.sub(r"<[^>]+>", "", text, flags=re.S)
    normalized = re.sub(r"\s+", " ", html.unescape(without_tags))
    return normalized.strip()


def _parse_compact_number(value: str) -> float | None:
    cleaned = value.strip().replace(",", "").replace(" ", "")
    if not cleaned or cleaned == "-":
        return None

    suffix_map = {
        "K": 1_000,
        "M": 1_000_000,
        "G": 1_000_000_000,
        "T": 1_000_000_000_000,
        "P": 1_000_000_000_000_000,
    }
    suffix = cleaned[-1].upper()
    if suffix in suffix_map:
        try:
            return float(cleaned[:-1]) * suffix_map[suffix]
        except ValueError:
            return None

    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_int(value: str) -> int | None:
    cleaned = value.strip().replace(",", "").replace(" ", "")
    if not cleaned or cleaned == "-":
        return None
    try:
        return int(cleaned)
    except ValueError:
        try:
            return int(float(cleaned))
        except ValueError:
            return None


def _extract_rows_with_data_id(html_rows: str) -> list[tuple[str, str, list[str]]]:
    rows: list[tuple[str, str, list[str]]] = []
    for match in re.finditer(
        r'<tr[^>]*data-id="([^"]+)"[^>]*>(.*?)</tr>',
        html_rows,
        flags=re.S,
    ):
        row_id = match.group(1)
        row_html = match.group(2)
        cells = [_strip_tags(cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row_html, flags=re.S)]
        rows.append((row_id, row_html, cells))
    return rows


def _extract_rows_without_data_id(html_rows: str) -> list[tuple[str | None, str, list[str]]]:
    rows: list[tuple[str | None, str, list[str]]] = []
    for match in re.finditer(r"<tr[^>]*>(.*?)</tr>", html_rows, flags=re.S):
        row_outer_html = match.group(0)
        row_inner_html = match.group(1)
        player_match = re.search(r"(?:/players/|\\/players\\/)([0-9a-f]{24})", row_outer_html)
        player_id = player_match.group(1) if player_match else None
        cells = [_strip_tags(cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row_inner_html, flags=re.S)]
        if cells:
            rows.append((player_id, row_outer_html, cells))
    return rows


def _fetch_players_snapshot(snapshot_ts: str, page_limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for page in range(1, page_limit + 1):
        payload = _fetch_text(
            "/fetch-players",
            {
                "page": page,
                "q": "",
                "show_inactive": 0,
                "show_banned": 0,
            },
        )
        data = json.loads(payload)
        for player_id, _row_html, cells in _extract_rows_with_data_id(data.get("tbody", "")):
            if len(cells) < 11:
                continue
            rows.append(
                {
                    "snapshot_ts_utc": snapshot_ts,
                    "source_page": page,
                    "player_id": player_id,
                    "player_name": cells[0],
                    "player_level": _parse_int(cells[1]),
                    "guild_name": cells[2],
                    "networth_raw": cells[3],
                    "networth_value": _parse_compact_number(cells[3]),
                    "investments_raw": cells[4],
                    "investments_value": _parse_compact_number(cells[4]),
                    "help_count": _parse_int(cells[5]),
                    "bounty_count": _parse_int(cells[6]),
                    "collection_count": _parse_int(cells[7]),
                    "mastered_count": _parse_int(cells[8]),
                    "prestige_count": _parse_int(cells[9]),
                    "vip_status": cells[10],
                }
            )
    return rows


def _fetch_guilds_snapshot(snapshot_ts: str, page_limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for page in range(1, page_limit + 1):
        payload = _fetch_text(
            "/fetch-guilds",
            {
                "page": page,
                "q": "",
                "show_inactive": 0,
                "only_open_free": 0,
            },
        )
        data = json.loads(payload)
        for guild_id, _row_html, cells in _extract_rows_with_data_id(data.get("tbody", "")):
            if len(cells) < 8:
                continue
            population_current = None
            population_capacity = None
            population_match = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", cells[3])
            if population_match:
                population_current = int(population_match.group(1))
                population_capacity = int(population_match.group(2))

            rows.append(
                {
                    "snapshot_ts_utc": snapshot_ts,
                    "source_page": page,
                    "guild_id": guild_id,
                    "guild_name": cells[0],
                    "guild_level": _parse_int(cells[1]),
                    "networth_raw": cells[2],
                    "networth_value": _parse_compact_number(cells[2]),
                    "population_raw": cells[3],
                    "population_current": population_current,
                    "population_capacity": population_capacity,
                    "join_status": cells[4],
                    "join_min_level_raw": cells[5],
                    "join_min_level": _parse_int(cells[5]),
                    "join_min_invest_raw": cells[6],
                    "join_min_invest_value": _parse_compact_number(cells[6]),
                    "lb_banned_note": cells[7],
                }
            )
    return rows


def _fetch_items_snapshot(snapshot_ts: str) -> list[dict[str, Any]]:
    payload = _fetch_text(
        "/fetch_items.php",
        {
            "tierMin": 1,
            "tierMax": 15,
            "sort": "value",
            "order": "DESC",
        },
    )
    rows: list[dict[str, Any]] = []
    for match in re.finditer(r'data-item="([^"]+)"', payload):
        raw_attr = html.unescape(match.group(1))
        item = json.loads(raw_attr)
        rows.append(
            {
                "snapshot_ts_utc": snapshot_ts,
                "item_uid": item.get("uid"),
                "item_name": item.get("item_name"),
                "tier": item.get("tier"),
                "item_type_code": item.get("type"),
                "xp": item.get("xp"),
                "value": item.get("value"),
                "atk": item.get("atk"),
                "def": item.get("def"),
                "hp": item.get("hp"),
                "eva": _parse_compact_number(str(item.get("eva", ""))),
                "crit": _parse_compact_number(str(item.get("crit", ""))),
                "element_affinity": item.get("elementAffinity"),
                "resource1": item.get("resource1"),
                "resource2": item.get("resource2"),
                "resource3": item.get("resource3"),
            }
        )
    return rows


def _fetch_rankings_snapshot(snapshot_ts: str, rank_fields: list[str], page_limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for rank_field in rank_fields:
        for page in range(1, page_limit + 1):
            payload = _fetch_text(
                "/fetch-rank.php",
                {
                    "field": rank_field,
                    "page": page,
                    "player": "",
                    "city": "",
                },
            )
            data = json.loads(payload)
            for player_id, _row_html, cells in _extract_rows_without_data_id(data.get("tbody", "")):
                if len(cells) < 5:
                    continue
                rows.append(
                    {
                        "snapshot_ts_utc": snapshot_ts,
                        "metric_name": rank_field,
                        "source_page": page,
                        "rank_position": _parse_int(cells[0]),
                        "player_id": player_id,
                        "player_name": cells[1],
                        "player_level": _parse_int(cells[2]),
                        "guild_name": cells[3],
                        "metric_value_raw": cells[4],
                        "metric_value": _parse_compact_number(cells[4]),
                    }
                )
    return rows


def _parse_event_date_range(date_range_text: str) -> tuple[str | None, str | None]:
    match = re.search(
        r"([A-Za-z]{3})\s+(\d{1,2})\s*→\s*([A-Za-z]{3})\s+(\d{1,2}),\s*(\d{4})",
        date_range_text,
    )
    if not match:
        return None, None

    month_lookup = {
        "Jan": 1,
        "Feb": 2,
        "Mar": 3,
        "Apr": 4,
        "May": 5,
        "Jun": 6,
        "Jul": 7,
        "Aug": 8,
        "Sep": 9,
        "Oct": 10,
        "Nov": 11,
        "Dec": 12,
    }
    month_start = month_lookup.get(match.group(1).title())
    day_start = int(match.group(2))
    month_end = month_lookup.get(match.group(3).title())
    day_end = int(match.group(4))
    year_end = int(match.group(5))
    if not month_start or not month_end:
        return None, None

    year_start = year_end - 1 if month_start > month_end else year_end
    start_iso = f"{year_start:04d}-{month_start:02d}-{day_start:02d}"
    end_iso = f"{year_end:04d}-{month_end:02d}-{day_end:02d}"
    return start_iso, end_iso


def _fetch_events_catalog(snapshot_ts: str) -> list[dict[str, Any]]:
    payload = _fetch_text("/events")
    rows: list[dict[str, Any]] = []
    seen_event_slug: set[str] = set()
    for match in re.finditer(
        r'<a class="(?:event-score-item|event-list-item)[^"]*"[^>]*href="/events/([^"]+)"[^>]*>(.*?)</a>',
        payload,
        flags=re.S,
    ):
        event_slug = match.group(1)
        block = match.group(2)
        if event_slug in seen_event_slug:
            continue

        name_match = re.search(r'<div class="event-list-name">(.*?)</div>', block, flags=re.S)
        date_match = re.search(r'<div class="event-list-dates">(.*?)</div>', block, flags=re.S)
        if not name_match or not date_match:
            continue

        event_name = _strip_tags(name_match.group(1))
        date_range = _strip_tags(date_match.group(1))
        start_date, end_date = _parse_event_date_range(date_range)
        is_live = "event-live-badge" in block

        if event_slug.startswith("reward"):
            event_type = "lost_city_of_gold"
        elif event_slug.startswith("king"):
            event_type = "kings_caprice"
        elif event_slug.startswith("dragon"):
            event_type = "dragons_invasion"
        else:
            event_type = "other"

        rows.append(
            {
                "snapshot_ts_utc": snapshot_ts,
                "event_slug": event_slug,
                "event_type": event_type,
                "event_name": event_name,
                "date_range_raw": date_range,
                "start_date": start_date,
                "end_date": end_date,
                "is_live": is_live,
            }
        )
        seen_event_slug.add(event_slug)
    return rows


def _fetch_guild_membership_events(snapshot_ts: str, guild_ids: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for guild_hash_id in guild_ids:
        guild_page = _fetch_text(f"/guilds/{guild_hash_id}")
        guild_id_match = re.search(r'data-guild-id="(\d+)"', guild_page)
        guild_name_match = re.search(r'<div class="city-hero-name">\s*(.*?)\s*</div>', guild_page, flags=re.S)
        if not guild_id_match:
            LOGGER.warning("Skipping guild %s because data-guild-id was not found.", guild_hash_id)
            continue
        guild_numeric_id = guild_id_match.group(1)
        guild_name = _strip_tags(guild_name_match.group(1)) if guild_name_match else guild_hash_id

        history_payload = _fetch_text("/guild_history.php", {"guild_id": guild_numeric_id})
        for match in re.finditer(
            r'(\d{4}-\d{2}-\d{2})\s*:\s*<a[^>]*href="/players/([^"]+)"[^>]*>([^<]+)</a>(?:\s*<span[^>]*>\(([^<]+)\)</span>)?\s*(joined|left)\s+the guild',
            history_payload,
            flags=re.S,
        ):
            action = match.group(5).lower()
            rows.append(
                {
                    "snapshot_ts_utc": snapshot_ts,
                    "guild_id": guild_hash_id,
                    "guild_numeric_id": guild_numeric_id,
                    "guild_name": guild_name,
                    "event_date": match.group(1),
                    "player_id": match.group(2),
                    "player_name": _strip_tags(match.group(3)),
                    "player_previous_name": _strip_tags(match.group(4) or ""),
                    "membership_action": action,
                }
            )
    return rows


def _write_csv(output_file: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", newline="", encoding="utf-8") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def build_seed_files(output_dir: Path | None = None) -> dict[str, int]:
    if output_dir is None:
        output_dir = Path(__file__).resolve().parents[1] / "dbt_trino" / "seeds"
    output_dir.mkdir(parents=True, exist_ok=True)

    snapshot_ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    player_page_limit = _env_int("TITANSDB_PLAYERS_PAGE_LIMIT", 2)
    guild_page_limit = _env_int("TITANSDB_GUILDS_PAGE_LIMIT", 2)
    rank_page_limit = _env_int("TITANSDB_RANK_PAGE_LIMIT", 1)
    guild_ids = _env_list("TITANSDB_GUILD_IDS", DEFAULT_GUILD_IDS)
    rank_fields = _env_list("TITANSDB_RANK_FIELDS", DEFAULT_RANK_FIELDS)

    LOGGER.info("Fetching TitansDB snapshots from %s", BASE_URL)
    players = _fetch_players_snapshot(snapshot_ts, player_page_limit)
    guilds = _fetch_guilds_snapshot(snapshot_ts, guild_page_limit)
    items = _fetch_items_snapshot(snapshot_ts)
    rankings = _fetch_rankings_snapshot(snapshot_ts, rank_fields, rank_page_limit)
    events = _fetch_events_catalog(snapshot_ts)
    guild_membership_events = _fetch_guild_membership_events(snapshot_ts, guild_ids)

    _write_csv(
        output_dir / "titansdb_players.csv",
        players,
        [
            "snapshot_ts_utc",
            "source_page",
            "player_id",
            "player_name",
            "player_level",
            "guild_name",
            "networth_raw",
            "networth_value",
            "investments_raw",
            "investments_value",
            "help_count",
            "bounty_count",
            "collection_count",
            "mastered_count",
            "prestige_count",
            "vip_status",
        ],
    )
    _write_csv(
        output_dir / "titansdb_guilds.csv",
        guilds,
        [
            "snapshot_ts_utc",
            "source_page",
            "guild_id",
            "guild_name",
            "guild_level",
            "networth_raw",
            "networth_value",
            "population_raw",
            "population_current",
            "population_capacity",
            "join_status",
            "join_min_level_raw",
            "join_min_level",
            "join_min_invest_raw",
            "join_min_invest_value",
            "lb_banned_note",
        ],
    )
    _write_csv(
        output_dir / "titansdb_items.csv",
        items,
        [
            "snapshot_ts_utc",
            "item_uid",
            "item_name",
            "tier",
            "item_type_code",
            "xp",
            "value",
            "atk",
            "def",
            "hp",
            "eva",
            "crit",
            "element_affinity",
            "resource1",
            "resource2",
            "resource3",
        ],
    )
    _write_csv(
        output_dir / "titansdb_rankings.csv",
        rankings,
        [
            "snapshot_ts_utc",
            "metric_name",
            "source_page",
            "rank_position",
            "player_id",
            "player_name",
            "player_level",
            "guild_name",
            "metric_value_raw",
            "metric_value",
        ],
    )
    _write_csv(
        output_dir / "titansdb_events.csv",
        events,
        [
            "snapshot_ts_utc",
            "event_slug",
            "event_type",
            "event_name",
            "date_range_raw",
            "start_date",
            "end_date",
            "is_live",
        ],
    )
    _write_csv(
        output_dir / "titansdb_guild_membership_events.csv",
        guild_membership_events,
        [
            "snapshot_ts_utc",
            "guild_id",
            "guild_numeric_id",
            "guild_name",
            "event_date",
            "player_id",
            "player_name",
            "player_previous_name",
            "membership_action",
        ],
    )

    return {
        "titansdb_players": len(players),
        "titansdb_guilds": len(guilds),
        "titansdb_items": len(items),
        "titansdb_rankings": len(rankings),
        "titansdb_events": len(events),
        "titansdb_guild_membership_events": len(guild_membership_events),
    }


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    stats = build_seed_files()
    LOGGER.info("TitanDB seed generation complete: %s", stats)
    print(json.dumps(stats, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
