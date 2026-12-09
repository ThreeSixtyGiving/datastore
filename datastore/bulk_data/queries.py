import datetime
import json
from typing import Any, Dict, List, TextIO, Tuple

from django.db import connection, transaction

from db.models import Latest

EXTRACT_GRANTS_SQL = """
    SELECT (
        g.data || jsonb_build_object(
            'additional_data', COALESCE(g.additional_data, '{}'::jsonb) || jsonb_build_object(
                'GNCanonicalRecipientOrgId', COALESCE(
                    g.additional_data->'recipientOrgInfos'->0->>'id',
                    g.data->'recipientOrganization'->0->>'id'
                ),
                'GNCanonicalRecipientOrgName', COALESCE(
                    g.additional_data->'recipientOrgInfos'->0->>'name',
                    g.data->'recipientOrganization'->0->>'name'
                )
            )
        )
    )::text
    FROM db_grant g
    JOIN db_grant_latest gl ON gl.grant_id = g.id
    JOIN db_latest l ON l.id = gl.latest_id
    WHERE l.series = %s
      AND (g.data->>'awardDate')::date >= %s
"""

AWARD_DATE_RANGE_SQL = """
    SELECT MIN((g.data->>'awardDate')::date), MAX((g.data->>'awardDate')::date)
    FROM db_grant g
    JOIN db_grant_latest gl ON gl.grant_id = g.id
    JOIN db_latest l ON l.id = gl.latest_id
    WHERE l.series = %s
"""


def get_award_date_range():
    """Optional min/max award date across the current latest grants"""
    with connection.cursor() as cursor:
        cursor.execute(AWARD_DATE_RANGE_SQL, [Latest.CURRENT])
        min_date, max_date = cursor.fetchone()
    return min_date, max_date


def _get_value(data: Dict[str, Any], path: str) -> Any:
    value = data
    for part in path.split("."):
        if isinstance(value, list):
            value = value[0] if value else {}
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value[0] if isinstance(value, list) and value else value


def _set_nested(target: Dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    for part in parts[:-1]:
        target = target.setdefault(part, {})
    target[parts[-1]] = value


def pick_curated_fields(
    data: Dict[str, Any], fields: List[Tuple[str, str, str]]
) -> Tuple[Dict[str, Any], List[Any]]:
    additional_data = data.get("additional_data") or {}
    sources = {"row": data, "additional_data": additional_data}

    curated: Dict[str, Any] = {}
    csv_row = []

    for _, root, path in fields:
        value = _get_value(sources[root], path)
        csv_row.append(value)

        if value is not None:
            target = (
                curated if root == "row" else curated.setdefault("additional_data", {})
            )
            _set_nested(target, path, value)

    return curated, csv_row


def stream_grants_to_files(
    min_date: datetime.date,
    last_5_years_cutoff: datetime.date,
    fields: List[Tuple[str, str, str]],
    all_time_jsonl: TextIO,
    all_time_csv: Any,
    last_5_years_jsonl: TextIO,
    last_5_years_csv: Any,
    itersize: int = 2000,
) -> Tuple[int, int]:
    all_time_count = 0
    last_5_years_count = 0

    header = [title for title, _, _ in fields]
    all_time_csv.writerow(header)
    last_5_years_csv.writerow(header)

    with transaction.atomic():
        with connection.connection.cursor(name="bulk_data_export") as cursor:
            cursor.itersize = itersize
            cursor.execute(EXTRACT_GRANTS_SQL, [Latest.CURRENT, min_date])

            for (row_json,) in cursor:
                data = json.loads(row_json)
                curated, csv_row = pick_curated_fields(data, fields)
                curated_json = json.dumps(curated)

                all_time_jsonl.write(curated_json)
                all_time_jsonl.write("\n")
                all_time_csv.writerow(csv_row)
                all_time_count += 1

                award_date = datetime.date.fromisoformat(data["awardDate"][:10])
                if award_date >= last_5_years_cutoff:
                    last_5_years_jsonl.write(curated_json)
                    last_5_years_jsonl.write("\n")
                    last_5_years_csv.writerow(csv_row)
                    last_5_years_count += 1

    return all_time_count, last_5_years_count
