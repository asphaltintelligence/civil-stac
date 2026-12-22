
"""Validate the overall Civil STAC catalog."""

import pystac


# Confirm the saved catalog can be loaded
def test_catalog_loads(catalog):

    assert isinstance(catalog, pystac.Catalog), (
        "Failed to load STAC catalog"
    )

    assert catalog.id == "civil-stac", (
        f"Unexpected catalog ID: {catalog.id}"
    )


# Confirm the catalog contains Items
def test_catalog_contains_items(catalog_items):

    assert catalog_items, (
        "The STAC catalog contains no Items"
    )


# Confirm every Item references an original source asset
def test_original_asset_references(catalog_items):

    for item in catalog_items:

        assert "data" in item.assets, (
            f"{item.id}: missing data asset"
        )

        assert item.assets["data"].href.startswith("s3://"), (
            f"{item.id}: invalid S3 asset reference"
        )

        assert "data" in (item.assets["data"].roles or []), (
            f"{item.id}: missing data asset role"
        )


# Confirm source assets are not cataloged more than once
def test_no_duplicate_asset_references(catalog_items):

    uris = [
        item.assets["data"].href
        for item in catalog_items
    ]

    assert len(uris) == len(set(uris)), (
        "Duplicate source asset references found"
    )


# Confirm every STAC Item has a unique ID
def test_no_duplicate_item_ids(catalog_items):

    ids = [
        item.id
        for item in catalog_items
    ]

    assert len(ids) == len(set(ids)), (
        "Duplicate STAC Item IDs found"
    )


# Confirm the catalog contains exactly the expected source assets
def test_catalog_contains_expected_assets(
    actual_items,
    geotiff_sources,
    ifc_sources,
):

    expected_uris = (
        set(geotiff_sources["valid"])
        | set(ifc_sources)
    )

    actual_uris = set(actual_items)

    assert actual_uris == expected_uris, (
        f"Missing Items: "
        f"{sorted(expected_uris - actual_uris)}\n"
        f"Unexpected Items: "
        f"{sorted(actual_uris - expected_uris)}"
    )
