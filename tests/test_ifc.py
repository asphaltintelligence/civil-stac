
"""Validate IFC discovery and catalog metadata."""


# Confirm the test bucket contains IFC source files
def test_ifc_sources_exist(ifc_sources):

    assert ifc_sources, (
        "The test prefix needs at least one IFC file"
    )


# Confirm all original IFC files are cataloged
def test_all_ifcs_cataloged(
    actual_items,
    ifc_sources,
):

    for uri in ifc_sources:

        assert uri in actual_items, (
            f"{uri}: IFC missing from catalog"
        )


# Confirm IFC asset type is recorded
def test_ifc_asset_type(
    actual_items,
    ifc_sources,
):

    for uri in ifc_sources:

        item = actual_items[uri]

        assert (
            item.properties.get("civil_stac:asset_type")
            == "ifc"
        ), (
            f"{uri}: incorrect or missing asset type"
        )


# Confirm IFC source media type is correct
def test_ifc_media_type(
    actual_items,
    ifc_sources,
):

    for uri in ifc_sources:

        item = actual_items[uri]

        assert (
            item.assets["data"].media_type
            == "application/x-step"
        ), (
            f"{uri}: incorrect IFC media type"
        )


# Confirm IFC source timestamps are preserved
def test_ifc_timestamp(
    actual_items,
    ifc_sources,
):

    for uri, metadata in ifc_sources.items():

        item = actual_items[uri]

        assert item.datetime == metadata["modified_at"], (
            f"{uri}: incorrect timestamp"
        )


# Confirm IFC georeferencing is marked as pending
def test_ifc_georeferencing_status(
    actual_items,
    ifc_sources,
):

    for uri in ifc_sources:

        item = actual_items[uri]

        assert (
            item.properties.get(
                "civil_stac:georeferencing_status"
            )
            == "pending"
        ), (
            f"{uri}: incorrect georeferencing status"
        )


# Confirm unverified IFC geometry is not published
def test_pending_ifc_geometry(
    actual_items,
    ifc_sources,
):

    for uri in ifc_sources:

        item = actual_items[uri]

        assert item.geometry is None, (
            f"{uri}: unexpected geographic geometry"
        )

        assert item.bbox is None, (
            f"{uri}: unexpected bounding box"
        )
