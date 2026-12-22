"""Scan the Civil STAC test bucket and save a STAC catalog to S3."""
#inspect_s3.py

from os import environ, fspath
from pathlib import Path

import boto3
import pystac
import rasterio
from pystac.stac_io import DefaultStacIO
from rasterio.session import AWSSession
from dotenv import load_dotenv

from stac_items import item_from_geotiff, item_from_ifc

# Load settings from the local .env file
load_dotenv(Path(__file__).resolve().with_name(".env"))

BUCKET = environ["BUCKET"]
OUTPUT = environ["OUTPUT"]
PREFIX = environ["PREFIX"]
REGION = environ["REGION"]


class S3CatalogWriter(DefaultStacIO):
    """Write PySTAC JSON directly to the configured S3 prefix."""

    # Set up the writer with S3 connection
    def __init__(self, s3):
        super().__init__()
        self.s3 = s3

    # Check the target path and upload JSON to S3
    def write_text(self, dest, txt, *args, **kwargs):
        href = fspath(dest)
        if not href.startswith(OUTPUT):
            raise ValueError(f"Catalog destination is outside {OUTPUT}: {href}")

        self.s3.put_object(
            Bucket=BUCKET,
            Key=href.removeprefix(f"s3://{BUCKET}/"),
            Body=txt.encode("utf-8"),
            ContentType="application/json",
        )

# Find and yield all TIFFs in S3 projects folder
def iter_tiffs(s3, bucket, prefix):
    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(Bucket=bucket, Prefix=prefix)

    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].lower().endswith((".tif", ".tiff")):
                yield obj

# Find and yield all IFCs in S3 projects folder
def iter_ifcs(s3, bucket, prefix):
    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(Bucket=bucket, Prefix=prefix)

    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].lower().endswith(".ifc"):
                yield obj


def build_catalog():
    # Connect to S3 and start an empty STAC catalog
    session = boto3.Session(region_name=REGION)
    s3 = session.client("s3")

    catalog = pystac.Catalog(
        id="civil-stac",
        description="STAC catalog for civil infrastructure assets.",
    )

    tiffs_found = 0
    ifcs_found = 0
    created = 0
    skipped = 0

    # Read each TIFF from S3 and turn it into a STAC Item
    with rasterio.Env(AWSSession(session)):
        for obj in iter_tiffs(s3, BUCKET, PREFIX):
            tiffs_found += 1

            key = obj["Key"]
            uri = f"s3://{BUCKET}/{key}"

            item = item_from_geotiff(
                uri, key, obj["LastModified"]
            )

            # Skip files missing CRS
            if item is None:
                skipped += 1
                print(f"SKIPPED {key}: missing CRS")
                continue

            # Add valid TIFF Items to the catalog
            catalog.add_item(item)
            created += 1

            print(f"CATALOGED {key}")
            print(f"  Bounds (longitude/latitude): {item.bbox}")
            print(f"  Original file: {item.assets['data'].href}")


    # Catalog original IFC assets
    for obj in iter_ifcs(s3, BUCKET, PREFIX):
        ifcs_found += 1

        key = obj["Key"]

        item = item_from_ifc(
            s3, BUCKET, key, obj["LastModified"]
        )

        catalog.add_item(item)
        created += 1

        print(f"CATALOGED {key}")
        print(f"  Original file: {item.assets['data'].href}")
        print("  Georeferencing: pending")


    # Save the finished catalog and Items to S3
    catalog.normalize_and_save(
        OUTPUT,
        catalog_type=pystac.CatalogType.SELF_CONTAINED,
        stac_io=S3CatalogWriter(s3),
    )

    print(
        f"\n{tiffs_found} TIFFs found, "
        f"{ifcs_found} IFCs found, "
        f"{created} Items saved, "
        f"{skipped} skipped."
    )

    print(f"Catalog: {OUTPUT}catalog.json")