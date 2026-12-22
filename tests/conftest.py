
"""Shared fixtures for Civil STAC integration tests."""

from pathlib import Path
import sys

import boto3
import pystac
import pytest
import rasterio

from pystac.stac_io import DefaultStacIO
from rasterio.session import AWSSession
from rasterio.warp import transform_bounds

# Allow tests to use the scanner's configuration.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inspect_s3 import BUCKET, OUTPUT, PREFIX, REGION


class S3CatalogReader(DefaultStacIO):
    """Read the catalog and its linked Item JSON files from S3."""

    def __init__(self, s3):
        super().__init__()
        self.s3 = s3

    def read_text_from_href(self, href):
        if not href.startswith("s3://"):
            return super().read_text_from_href(href)

        bucket, key = href.removeprefix("s3://").split("/", 1)

        response = self.s3.get_object(
            Bucket=bucket,
            Key=key,
        )

        with response["Body"] as body:
            return body.read().decode("utf-8")


# Establish a shared AWS session
@pytest.fixture(scope="session")
def aws_session():
    return boto3.Session(region_name=REGION)


# Establish a shared S3 client
@pytest.fixture(scope="session")
def s3_client(aws_session):
    return aws_session.client("s3")


# Load the saved STAC catalog from S3
@pytest.fixture(scope="session")
def catalog(s3_client):

    catalog_uri = f"{OUTPUT.rstrip('/')}/catalog.json"

    return pystac.Catalog.from_file(
        catalog_uri,
        stac_io=S3CatalogReader(s3_client),
    )


# Load all saved STAC Items
@pytest.fixture(scope="session")
def catalog_items(catalog):
    return list(catalog.get_items(recursive=True))


# Index STAC Items by their original S3 asset URI
@pytest.fixture(scope="session")
def actual_items(catalog_items):

    actual = {}

    for item in catalog_items:

        assert "data" in item.assets, (
            f"{item.id}: missing data asset"
        )

        uri = item.assets["data"].href

        assert uri not in actual, (
            f"Multiple Items point to {uri}"
        )

        actual[uri] = item

    return actual


# Scan the S3 source prefix independently
@pytest.fixture(scope="session")
def source_objects(s3_client):

    paginator = s3_client.get_paginator("list_objects_v2")

    pages = paginator.paginate(
        Bucket=BUCKET,
        Prefix=PREFIX,
    )

    return [
        obj
        for page in pages
        for obj in page.get("Contents", [])
    ]


# Inspect source GeoTIFFs independently of production code
@pytest.fixture(scope="session")
def geotiff_sources(aws_session, source_objects):

    valid = {}
    missing_crs = []

    with rasterio.Env(AWSSession(aws_session)):

        for obj in source_objects:

            key = obj["Key"]

            if not key.lower().endswith((".tif", ".tiff")):
                continue

            uri = f"s3://{BUCKET}/{key}"

            with rasterio.open(uri) as dataset:

                if dataset.crs is None:
                    missing_crs.append(uri)
                    continue

                valid[uri] = {
                    "bounds": transform_bounds(
                        dataset.crs,
                        "EPSG:4326",
                        *dataset.bounds,
                    ),
                    "crs": dataset.crs,
                    "modified_at": obj["LastModified"],
                }

    return {
        "valid": valid,
        "missing_crs": missing_crs,
    }


# Identify source IFC files without parsing their geometry
@pytest.fixture(scope="session")
def ifc_sources(source_objects):

    expected = {}

    for obj in source_objects:

        key = obj["Key"]

        if not key.lower().endswith(".ifc"):
            continue

        uri = f"s3://{BUCKET}/{key}"

        expected[uri] = {
            "modified_at": obj["LastModified"],
        }

    return expected
