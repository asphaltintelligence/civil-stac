from math import isclose
from pathlib import Path
import sys

import boto3
import pystac
import rasterio
from pystac.stac_io import DefaultStacIO
from rasterio.session import AWSSession
from rasterio.warp import transform_bounds

# Allow direct execution from tests/ while using the scanner's configuration.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inspect_s3 import BUCKET, OUTPUT, PREFIX, REGION


class S3CatalogReader(DefaultStacIO):
    """Read the catalog and its linked Item JSON files from S3."""

    # Set up reader with S3 connection
    def __init__(self, s3):
        super().__init__()
        self.s3 = s3

    # Download and decode JSON text whenever PySTAC reads S3 link
    def read_text_from_href(self, href):
        if not href.startswith("s3://"):
            return super().read_text_from_href(href)

        bucket, key = href.removeprefix("s3://").split("/", 1)
        response = self.s3.get_object(Bucket=bucket, Key=key)
        with response["Body"] as body:
            return body.read().decode("utf-8")


def test_saved_catalog_matches_s3():

     # Connect to S3 and load catalog.json
    session = boto3.Session(region_name=REGION)
    s3 = session.client("s3")

    catalog_uri = f"{OUTPUT.rstrip('/')}/catalog.json"
    catalog = pystac.Catalog.from_file(
        catalog_uri,
        stac_io=S3CatalogReader(s3),
    )

     # Map every saved STAC item by the original S3 TIFF URI
    actual = {}
    for item in catalog.get_items():
        assert "data" in item.assets, f"{item.id}: missing data asset"
        uri = item.assets["data"].href
        assert uri not in actual, f"Multiple Items point to {uri}"
        actual[uri] = item

    # Scan the S3 source folder directly to find what should be in catalog.json
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=BUCKET,
        Prefix=PREFIX,
    )
    expected = {}
    missing_crs = []

    # Check each source TIFF's CRS and convert bounds to GPS lat/lon
    with rasterio.Env(AWSSession(session)):
        for page in pages:
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if not key.lower().endswith((".tif", ".tiff")):
                    continue

                uri = f"s3://{BUCKET}/{key}"
                with rasterio.open(uri) as dataset:
                    if dataset.crs is None:
                        missing_crs.append(uri)
                        continue

                    expected[uri] = transform_bounds(
                        dataset.crs, "EPSG:4326", *dataset.bounds
                    )

     # Confirm the test bucket has both valid and skipped TIFFs and the catalog matches
    assert expected, "The test prefix needs at least one TIFF with a CRS."
    assert missing_crs, "The test prefix needs at least one TIFF without a CRS."
    assert actual.keys() == expected.keys(), (
        f"Missing Items: {sorted(expected.keys() - actual.keys())}\n"
        f"Unexpected Items: {sorted(actual.keys() - expected.keys())}"
    )

     # Check that each STAC item bounds and geometry match the source TIFF
    for uri, expected_bounds in expected.items():
        item = actual[uri]
        assert item.geometry, f"{uri}: missing footprint"
        assert item.bbox and len(item.bbox) == 4, f"{uri}: missing or invalid bbox"
        assert all(
            isclose(saved, expected_bound, rel_tol=0, abs_tol=1e-7)
            for saved, expected_bound in zip(item.bbox, expected_bounds)
        ), f"{uri}: expected bounds {expected_bounds}, got {item.bbox}"


if __name__ == "__main__":
    test_saved_catalog_matches_s3()
    print("Catalog matches the S3 TIFFs and their geographic bounds.")