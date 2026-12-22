#ifc_tiles.py

import os
import json
import tempfile
import mimetypes
from pathlib import Path

import boto3
from dotenv import load_dotenv
from pyproj import CRS
from py3dtiles.convert import convert

from inspect_s3 import BUCKET, REGION, OUTPUT
from utils.zip_output import zip_output
from utils.inspect_tileset import inspect_tileset
from utils.update_stac_item import update_stac_item

load_dotenv()

WORK_DIR = Path(os.environ["WORK_DIR"])
WORK_DIR.mkdir(parents=True, exist_ok=True)


def convert_ifc(key: str, output_prefix: str, input_crs: str):
    """Convert an IFC from S3 to 3D Tiles and upload the results."""

    s3 = boto3.client("s3", region_name=REGION)
    output_prefix = output_prefix.strip("/")

    # Determine the existing STAC Item key.
    item_id = Path(key).stem
    catalog_prefix = OUTPUT.removeprefix(f"s3://{BUCKET}/").rstrip("/")
    item_key = f"{catalog_prefix}/{item_id}/{item_id}.json"

    with tempfile.TemporaryDirectory(dir=WORK_DIR) as temp_dir:
        local_ifc = Path(temp_dir) / Path(key).name
        local_output = Path(temp_dir) / "tiles"

        # Download the source IFC.
        s3.download_file(BUCKET, key, str(local_ifc))
        print(f"Downloaded: {key}")

        # Convert geometry and reproject to ECEF.
        convert(
            files=local_ifc,
            outfolder=local_output,
            jobs=1,
            cache_size=128,
            verbose=1,
            crs_in=CRS.from_user_input(input_crs),
            crs_out=CRS.from_epsg(4978),
            pyproj_always_xy=True,
        )

        # Inspect the georeferenced tileset.
        metadata = inspect_tileset(
            tileset_path=local_output / "tileset.json",
            source_crs="EPSG:4978",
        )

        print("\nTILESET METADATA:")
        print(json.dumps(metadata, indent=2))

        # Upload generated files to S3.
        for file in local_output.rglob("*"):
            if file.is_file():
                relative_path = file.relative_to(local_output)
                s3_key = f"{output_prefix}/{relative_path.as_posix()}"

                content_type = (
                    mimetypes.guess_type(file.name)[0]
                    or "application/octet-stream"
                )

                s3.upload_file(
                    str(file),
                    BUCKET,
                    s3_key,
                    ExtraArgs={"ContentType": content_type},
                )

                print(f"UPLOADED: {s3_key}")

        # Create and upload a ZIP archive.
        zip_output(
            s3=s3,
            bucket=BUCKET,
            output_dir=local_output,
            output_prefix=output_prefix,
        )

        # Update the existing STAC Item.
        update_stac_item(
            s3=s3,
            bucket=BUCKET,
            item_key=item_key,
            tileset_key=f"{output_prefix}/tileset.json",
            metadata=metadata,
        )

    # Temporary processing files are automatically removed.
    print(f"Tileset: s3://{BUCKET}/{output_prefix}/tileset.json")