#stac_items.py
"""Create a STAC Item from an S3 GeoTIFF."""

from pathlib import PurePosixPath

import rasterio
from rio_stac import create_stac_item

# Open the TIFF header and build a STAC item if it has CRS
def item_from_geotiff(uri, key, modified_at):
    """Return None if the TIFF has no CRS."""
    with rasterio.open(uri) as dataset:
        # Stop and return nothing if the file has no CRS
        if dataset.crs is None:
            return None

        # Build the STAC item with filename, timestamp, S3 link, CRS, bounds, resolution
        return create_stac_item(
            dataset,
            id=PurePosixPath(key).stem,
            input_datetime=modified_at,
            asset_name="data",
            asset_href=uri,
            asset_roles=["data"],
            with_proj=True,
        )