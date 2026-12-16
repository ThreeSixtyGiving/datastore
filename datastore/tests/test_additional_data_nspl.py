import json
from pathlib import PurePath

import requests_mock
from django.test import TestCase

from additional_data.models import NSPL
from additional_data.sources.geocode_names import GeoCodeNamesSource
from additional_data.sources.nspl import NSPLSource
from db.models import Grant

TEST_FILES_DIR = PurePath(__file__).parent.joinpath("files")


class TestAdditionalDataNSPL(TestCase):
    fixtures = ["test_data.json"]
    EXITING_POSTCODE = "EX364AJ"

    def test_import_nspl_with_data(self):
        nspl = NSPLSource()

        with requests_mock.Mocker() as m:
            # Import NSPL data.
            with open(TEST_FILES_DIR.joinpath("nspl_with_data.zip"), "rb") as infile:
                # NSPL url returns a zipfile. We are replacing the zipfile by mocking it.
                m.get("{}".format(nspl.NSPL_URL), body=infile)
                nspl.import_nspl()

                self.assertEqual(len(NSPL.objects.all()), 6)

                # check one example
                nspl_object = NSPL.objects.filter(postcode=self.EXITING_POSTCODE)
                self.assertTrue(len(nspl_object), 1)
                self.assertEqual(
                    nspl_object[0].data,
                    {
                        "lat": 51.013966,
                        "hash": "406d4d87706c78d0cb4018521c82d56b",
                        "long": -3.834188,
                        "pcd7": "EX364AJ",
                        "pcd8": "EX36 4AJ",
                        "pcds": "EX36 4AJ",
                        "dointr": "1980-01-01 00:00:00",
                        "doterm": None,
                        "east1m": 271433,
                        "oa21cd": "E00101959",
                        "wd26cd": "E05012435",
                        "wz11cd": "E33049068",
                        "bua24cd": "E63013275",
                        "ced25cd": "E58000298",
                        "cty26cd": "E10000008",
                        "gridind": 1,
                        "icb26cd": "E54000037",
                        "itl25cd": "E07000043",
                        "lad26cd": "E07000043",
                        "north1m": 125445,
                        "pfa23cd": "E23000035",
                        "rgn26cd": "E12000009",
                        "ctry26cd": "E92000001",
                        "imd25ind": 10187,
                        "lep21cd1": "E37000016",
                        "lep21cd2": None,
                        "location": {"lat": 51.013966, "lon": -3.834188},
                        "lsoa21cd": "E01020135",
                        "msoa21cd": "E02004187",
                        "oac21ind": "7b2",
                        "pcon24cd": "E14001387",
                        "ruc21ind": "RLF1",
                        "ttwa15cd": "E30000162",
                        "nhser24cd": "E40000006",
                        "npark16cd": "E65000001",
                        "sicbl26cd": "E38000230",
                        "usrtypind": 0
                    }
                )

    def test_import_nspl_without_data(self):
        nspl = NSPLSource()

        with requests_mock.Mocker() as m:
            with open(TEST_FILES_DIR.joinpath("nspl_with_no_data.zip"), "rb") as infile:
                # NSPL url returns a zipfile. We are replacing the zipfile by mocking it.
                m.get("{}".format(nspl.NSPL_URL), body=infile)
                nspl.import_nspl()

                self.assertEqual(len(NSPL.objects.all()), 0)

    def test_import_nspl_deletes_previous_records(self):
        # When import_nspl is run, should delete NSPL model data.
        nspl = NSPLSource()

        with requests_mock.Mocker() as m:
            with open(TEST_FILES_DIR.joinpath("nspl_with_data.zip"), "rb") as infile:
                # NSPL url returns a zipfile. We are replacing the zipfile by mocking it.
                m.get("{}".format(nspl.NSPL_URL), body=infile)
                nspl.import_nspl()

                self.assertTrue(
                    NSPL.objects.filter(postcode=self.EXITING_POSTCODE).first()
                )

                with open(
                    TEST_FILES_DIR.joinpath("nspl_with_data_bis.zip"), "rb"
                ) as infile:
                    # NSPL url returns a zipfile. We are replacing the zipfile by mocking it.
                    m.get("{}".format(nspl.NSPL_URL), body=infile)
                    nspl.import_nspl()

                    self.assertEqual(len(NSPL.objects.all()), 2)
                    self.assertFalse(
                        NSPL.objects.filter(postcode=self.EXITING_POSTCODE).first()
                    )
                    self.assertTrue(NSPL.objects.filter(postcode="CT11AA").first())

    def save_nspl_mock_data(self):
        with open(TEST_FILES_DIR.joinpath("nspl_postcode.json")) as infile:
            json_object = json.load(infile)
            for record in json_object:
                postcode = "".join(record["pcd7"].split()).upper()
                NSPL.objects.create(postcode=postcode, data=record)

    def test_save_mock_data(self):
        self.save_nspl_mock_data()
        record = NSPL.objects.filter(postcode=self.EXITING_POSTCODE)
        self.assertEqual(len(record), 1)
        records = NSPL.objects.all()
        self.assertEqual(len(records), 15)

    def test_nspl_update_additional_data_with_existing_postcode_no_code_names(self):
        self.save_nspl_mock_data()

        grant = Grant.objects.first()
        # Add an existing postcode.
        grant.data["recipientOrganization"][0]["postalCode"] = self.EXITING_POSTCODE

        additional_data = {}
        nspl = NSPLSource()
        nspl.update_additional_data(grant.data, grant.source_file.data, additional_data)

        self.assertIn("recipientOrganizationLocation", additional_data)
        self.assertEqual(
            additional_data["recipientOrganizationLocation"],
            NSPL.objects.get(postcode=self.EXITING_POSTCODE).data,
        )

    def test_nspl_update_additional_data_with_existing_postcode_with_code_names(self):
        # Import Code Names data.
        code_names = GeoCodeNamesSource()
        with requests_mock.Mocker() as m:
            with open(
                TEST_FILES_DIR.joinpath("code_names_with_data.zip"), "rb"
            ) as infile:
                # Change History Data url returns a zipfile. We are replacing the zipfile by mocking it.
                m.get("{}".format(code_names.CHD_URL), body=infile)
                code_names.import_code_names()

                self.save_nspl_mock_data()

                grant = Grant.objects.first()
                # Add an existing postcode.
                grant.data["recipientOrganization"][0][
                    "postalCode"
                ] = self.EXITING_POSTCODE

                additional_data = {}
                nspl = NSPLSource()
                nspl.update_additional_data(
                    grant.data, grant.source_file.data, additional_data
                )

                self.assertIn("recipientOrganizationLocation", additional_data)
                self.assertNotEqual(
                    additional_data["recipientOrganizationLocation"],
                    NSPL.objects.get(postcode=self.EXITING_POSTCODE).data,
                )
                self.assertEqual(
                    additional_data["recipientOrganizationLocation"]["cty26cd"], "E10000008"
                )
                self.assertEqual(
                    additional_data["recipientOrganizationLocation"]["cty_name"],
                    "Devon",
                )

    def test_nspl_update_additional_data_with_not_existing_postcode(self):
        self.save_nspl_mock_data()

        grant = Grant.objects.first()
        # Add a non existing postcode.
        grant.data["recipientOrganization"][0]["postalCode"] = "AB10AA"

        additional_data = {}
        nspl = NSPLSource()
        nspl.update_additional_data(grant.data, grant.source_file.data, additional_data)

        self.assertNotIn("recipientOrganizationLocation", additional_data)
        self.assertEqual(len(additional_data), 0)

    def test_nspl_update_additional_data_without_postcode(self):
        self.save_nspl_mock_data()

        grant = Grant.objects.first()
        # Delete the postcode key.
        grant.data["recipientOrganization"][0].pop("postalCode")

        additional_data = {}
        nspl = NSPLSource()
        nspl.update_additional_data(grant.data, grant.source_file.data, additional_data)

        self.assertNotIn("recipientOrganizationLocation", additional_data)
        self.assertEqual(len(additional_data), 0)

    def test_nspl_update_additional_data_breaks_after_updating(self):
        # Once we have one recipient org location, the loop should break.
        self.save_nspl_mock_data()

        grant = Grant.objects.first()
        # Add an existing postcode.
        grant.data["recipientOrganization"][0]["postalCode"] = self.EXITING_POSTCODE

        additional_data = {"recipientOrgInfos": [{"postalCode": "EX364DE"}]}
        nspl = NSPLSource()
        nspl.update_additional_data(grant.data, grant.source_file.data, additional_data)

        self.assertEqual(
            additional_data["recipientOrganizationLocation"],
            NSPL.objects.get(postcode=self.EXITING_POSTCODE).data,
        )
