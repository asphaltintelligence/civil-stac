
"""Create STAC Items from S3 geospatial assets."""

from pathlib import PurePosixPath

import rasterio
import pystac
from rio_stac import create_stac_item


# Open the TIFF header and build a STAC Item if it has CRS
def item_from_geotiff(uri, key, modified_at):
    """Return None if the TIFF has no CRS."""

    with rasterio.open(uri) as dataset:

        if dataset.crs is None:
            return None

        return create_stac_item(
            dataset,
            id=PurePosixPath(key).stem,
            input_datetime=modified_at,
            asset_name="data",
            asset_href=uri,
            asset_roles=["data"],
            with_proj=True,
        )


# Create a STAC Item referencing the original IFC
def item_from_ifc(s3, bucket, key, modified_at):
    """Catalog an IFC independently of geometry processing."""

    item = pystac.Item(
        id=PurePosixPath(key).stem,
        geometry=None,
        bbox=None,
        datetime=modified_at,
        properties={
            "civil_stac:asset_type": "ifc",
            "civil_stac:georeferencing_status": "pending",
        },
    )

    item.add_asset(
        "data",
        pystac.Asset(
            href=f"s3://{bucket}/{key}",
            media_type="application/x-step",
            roles=["data"],
        ),
    )

    return item
