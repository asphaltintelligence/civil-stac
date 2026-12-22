
"""Validate GeoTIFF cataloging and geographic metadata."""

from math import isclose

from shapely.geometry import shape


# Confirm the test bucket contains valid GeoTIFFs
def test_valid_geotiff_sources_exist(geotiff_sources):

    assert geotiff_sources["valid"], (
        "The test prefix needs at least one TIFF with a CRS"
    )


# Confirm the test bucket contains GeoTIFFs without a CRS
def test_missing_crs_sources_exist(geotiff_sources):

    assert geotiff_sources["missing_crs"], (
        "The test prefix needs at least one TIFF without a CRS"
    )


# Confirm GeoTIFFs with a CRS are cataloged
def test_valid_geotiffs_cataloged(
    actual_items,
    geotiff_sources,
):

    for uri in geotiff_sources["valid"]:

        assert uri in actual_items, (
            f"{uri}: valid GeoTIFF missing from catalog"
        )


# Confirm GeoTIFFs without a CRS are excluded
def test_geotiffs_without_crs_excluded(
    actual_items,
    geotiff_sources,
):

    for uri in geotiff_sources["missing_crs"]:

        assert uri not in actual_items, (
            f"{uri}: TIFF without CRS was incorrectly cataloged"
        )


# Confirm geographic bounding boxes match source GeoTIFFs
def test_geotiff_geographic_bounds(
    actual_items,
    geotiff_sources,
):

    for uri, metadata in geotiff_sources["valid"].items():

        item = actual_items[uri]

        expected_bounds = metadata["bounds"]

        assert item.bbox and len(item.bbox) == 4, (
            f"{uri}: missing or invalid bbox"
        )

        assert all(
            isclose(
                saved,
                expected,
                rel_tol=0,
                abs_tol=1e-7,
            )
            for saved, expected in zip(
                item.bbox,
                expected_bounds,
            )
        ), (
            f"{uri}: expected bounds {expected_bounds}, "
            f"got {item.bbox}"
        )


# Confirm GeoTIFF Items have valid geographic geometry
def test_geotiff_geometry(
    actual_items,
    geotiff_sources,
):

    for uri in geotiff_sources["valid"]:

        item = actual_items[uri]

        assert item.geometry is not None, (
            f"{uri}: missing geographic geometry"
        )

        geometry = shape(item.geometry)

        assert not geometry.is_empty, (
            f"{uri}: empty geographic geometry"
        )

        assert geometry.is_valid, (
            f"{uri}: invalid geographic geometry"
        )

        assert geometry.geom_type in (
            "Polygon",
            "MultiPolygon",
        ), (
            f"{uri}: unexpected geometry type "
            f"{geometry.geom_type}"
        )


# Confirm GeoTIFF geometry agrees with its bounding box
def test_geotiff_geometry_matches_bbox(
    actual_items,
    geotiff_sources,
):

    for uri in geotiff_sources["valid"]:

        item = actual_items[uri]

        geometry = shape(item.geometry)

        assert item.bbox and len(item.bbox) == 4, (
            f"{uri}: missing or invalid bbox"
        )

        assert all(
            isclose(
                geometry_bound,
                bbox_bound,
                rel_tol=0,
                abs_tol=1e-7,
            )
            for geometry_bound, bbox_bound in zip(
                geometry.bounds,
                item.bbox,
            )
        ), (
            f"{uri}: geometry and bounding box disagree"
        )


# Confirm source projection metadata is preserved
def test_geotiff_projection_metadata(
    actual_items,
    geotiff_sources,
):

    for uri, metadata in geotiff_sources["valid"].items():

        item = actual_items[uri]

        expected_epsg = metadata["crs"].to_epsg()

        # Support both older and newer Projection Extension versions
        projection_code = item.properties.get("proj:code")
        projection_epsg = item.properties.get("proj:epsg")

        if expected_epsg is not None:

            assert (
                projection_code == f"EPSG:{expected_epsg}"
                or projection_epsg == expected_epsg
            ), (
                f"{uri}: incorrect or missing projection metadata"
            )

        else:

            assert any(
                item.properties.get(field) is not None
                for field in (
                    "proj:code",
                    "proj:wkt2",
                    "proj:projjson",
                )
            ), (
                f"{uri}: missing projection metadata"
            )


# Confirm source timestamps are preserved
def test_geotiff_timestamp(
    actual_items,
    geotiff_sources,
):

    for uri, metadata in geotiff_sources["valid"].items():

        item = actual_items[uri]

        assert item.datetime == metadata["modified_at"], (
            f"{uri}: incorrect timestamp"
        )
