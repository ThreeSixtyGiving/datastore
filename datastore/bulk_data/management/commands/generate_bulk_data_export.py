import csv
import datetime
import os
from typing import Any, List, Tuple

from django.core.management.base import BaseCommand, CommandError

from bulk_data.queries import get_award_date_range, stream_grants_to_files
from bulk_data.schema import field_title, load_schemas

GRANT_FIELDS = [
    "id",
    "title",
    "description",
    "currency",
    "amountAwarded",
    "awardDate",
    "plannedDates.startDate",
    "plannedDates.endDate",
    "plannedDates.duration",
    "recipientOrganization.id",
    "recipientOrganization.name",
    "recipientOrganization.charityNumber",
    "recipientOrganization.companyNumber",
    "recipientOrganization.postalCode",
    "recipientOrganization.location.geoCodeType",
    "recipientOrganization.location.geoCode",
    "recipientOrganization.location.name",
    "recipientIndividual.id",
    "recipientIndividual.name",
    "fundingOrganization.id",
    "fundingOrganization.name",
    "grantProgramme.code",
    "grantProgramme.title",
    "grantProgramme.url",
    "fundingType.title",
    "beneficiaryLocation.name",
    "beneficiaryLocation.geoCodeType",
    "beneficiaryLocation.geoCode",
    "dateModified",
]

ADDITIONAL_DATA_FIELDS = [
    "GNCanonicalRecipientOrgId",
    "GNCanonicalRecipientOrgName",
    "TSGRecipientType",
    "recipientOrgInfos.organisationTypePrimary",
    "TSGFundingOrgType",
    "recipientRegionName",
    "recipientDistrictName",
]

ALL_TIME_NAME = "360g-grants-all-time"
LAST_5_YEARS_NAME = "360g-grants-last-5-years"


def build_curated_fields() -> List[Tuple[str, str, str]]:
    """Returns grant and additional data fields as (title, root, path)"""
    grant_properties, definitions, additional_data_properties = load_schemas()
    grant_fields = [
        (field_title(grant_properties, definitions, path), "row", path)
        for path in GRANT_FIELDS
    ]
    additional_fields = [
        (field_title(additional_data_properties, {}, path), "additional_data", path)
        for path in ADDITIONAL_DATA_FIELDS
    ]
    return grant_fields + additional_fields


def last_5_years_cutoff(today: datetime.date) -> datetime.date:
    return datetime.date(today.year - 5, 1, 1)


class Command(BaseCommand):
    help = (
        "Extract curated grants from the CURRENT Latest series into JSONL and "
        "CSV files: one covering all time, one covering a rolling last 5 years"
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--output-dir",
            action="store",
            dest="output_dir",
            type=str,
            help="Destination of the generated bulk data files",
            default="bulk_data_export",
        )

    def handle(self, **options: Any) -> None:
        output_dir = options["output_dir"]
        os.makedirs(output_dir, exist_ok=True)

        min_date, _ = get_award_date_range()
        if min_date is None:
            raise CommandError(
                "No grants with an awardDate found in the CURRENT Latest series"
            )

        fields = build_curated_fields()

        with open(
            os.path.join(output_dir, f"{ALL_TIME_NAME}.jsonl"), "w"
        ) as all_time_jsonl_fp, open(
            os.path.join(output_dir, f"{ALL_TIME_NAME}.csv"), "w", newline=""
        ) as all_time_csv_fp, open(
            os.path.join(output_dir, f"{LAST_5_YEARS_NAME}.jsonl"), "w"
        ) as last_5_years_jsonl_fp, open(
            os.path.join(output_dir, f"{LAST_5_YEARS_NAME}.csv"), "w", newline=""
        ) as last_5_years_csv_fp:
            all_time_count, last_5_years_count = stream_grants_to_files(
                min_date,
                last_5_years_cutoff(datetime.date.today()),
                fields,
                all_time_jsonl_fp,
                csv.writer(all_time_csv_fp),
                last_5_years_jsonl_fp,
                csv.writer(last_5_years_csv_fp),
            )

        self.stdout.write(f"{ALL_TIME_NAME}: {all_time_count} grants")
        self.stdout.write(f"{LAST_5_YEARS_NAME}: {last_5_years_count} grants")
