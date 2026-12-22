import json

import pystac
from pystac.extensions.projection import ProjectionExtension


def update_stac_item(
    s3,
    bucket: str,
    item_key: str,
    tileset_key: str,
    metadata: dict,
):
    """Enrich an existing STAC Item with tileset metadata."""

    # Read the existing STAC Item from S3.
    response = s3.get_object(
        Bucket=bucket,
        Key=item_key,
    )

    item = pystac.Item.from_dict(
        json.loads(response["Body"].read())
    )

    # Update geographic geometry and bounding box.
    item.geometry = metadata["geometry"]
    item.bbox = metadata["bbox"]

    # Update georeferencing metadata.
    item.properties.update({
        "civil_stac:georeferencing_status": "provisional",
        "civil_stac:footprint_method": metadata["footprint_method"],
    })

    # Add IFC-specific metadata.
    ifc = metadata.get("ifc", {})

    if ifc.get("project_name"):
        item.properties["title"] = ifc["project_name"]

    if ifc.get("facilities"):
        item.properties["civil_stac:facilities"] = ifc["facilities"]

    # Add the derived 3D Tiles asset.
    item.add_asset(
        "tileset",
        pystac.Asset(
            href=f"s3://{bucket}/{tileset_key}",
            media_type="application/json",
            title="3D Tiles representation",
            roles=["visual"],
            extra_fields={
                "civil_stac:tileset_version": metadata["tileset_version"],
                "civil_stac:generator": metadata["generator"],
                "civil_stac:generator_version": metadata["generator_version"],
                "civil_stac:tile_count": metadata["tile_count"],
                "civil_stac:content_tile_count": metadata["content_tile_count"],
                "civil_stac:created_date": metadata["created_date"],
            },
        ),
    )

    # Set the derived asset's CRS.
    ProjectionExtension.add_to(item)

    projection = ProjectionExtension.ext(
        item.assets["tileset"]
    )
    projection.code = metadata["crs"]

    # Validate the updated STAC Item before saving.
    item.validate()

    # Overwrite the existing STAC Item in S3.
    s3.put_object(
        Bucket=bucket,
        Key=item_key,
        Body=json.dumps(
            item.to_dict(),
            indent=2,
            allow_nan=False,
        ).encode("utf-8"),
        ContentType="application/geo+json",
    )

    print(f"UPDATED STAC ITEM: s3://{bucket}/{item_key}")