import json
from itertools import product
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer
from shapely.geometry import box, mapping


def iter_tiles(tile: dict):
    """Recursively iterate through the tileset hierarchy."""

    yield tile

    for child in tile.get("children", []):
        yield from iter_tiles(child)


def get_geographic_bounds(root: dict, source_crs):
    """Calculate geographic bounds from the root bounding box."""

    bounding_box = root["boundingVolume"].get("box")

    if bounding_box is None:
        raise ValueError("Root bounding volume is not a box.")

    values = np.asarray(bounding_box, dtype=np.float64)

    if values.shape != (12,) or not np.isfinite(values).all():
        raise ValueError("Invalid root bounding box.")

    center = values[:3]
    half_axes = values[3:].reshape(3, 3)

    # Calculate the eight corners of the bounding volume.
    corners = np.array([
        center + np.asarray(signs) @ half_axes
        for signs in product([-1, 1], repeat=3)
    ])

    # 3D Tiles transformation matrices use column-major order.
    transform = np.asarray(
        root.get("transform", np.eye(4).flatten(order="F")),
        dtype=np.float64,
    ).reshape(4, 4, order="F")

    homogeneous = np.column_stack([
        corners,
        np.ones(len(corners)),
    ])

    world_corners = (transform @ homogeneous.T).T[:, :3]

    # Transform world coordinates to geographic coordinates.
    transformer = Transformer.from_crs(
        source_crs,
        CRS.from_epsg(4979),
        always_xy=True,
    )

    lon, lat, height = transformer.transform(
        world_corners[:, 0],
        world_corners[:, 1],
        world_corners[:, 2],
        errcheck=True,
    )

    bbox = [
        float(np.min(lon)),
        float(np.min(lat)),
        float(np.max(lon)),
        float(np.max(lat)),
    ]

    geometry = mapping(box(*bbox))

    return {
        "geometry": geometry,
        "bbox": bbox,
        "height_range": [
            float(np.min(height)),
            float(np.max(height)),
        ],
    }


def inspect_tileset(tileset_path: Path, source_crs) -> dict:
    """Extract geographic bounds and metadata from a 3D Tiles dataset."""

    tileset_path = Path(tileset_path)
    source_crs = CRS.from_user_input(source_crs)

    with tileset_path.open("r", encoding="utf-8") as file:
        tileset = json.load(file)

    root = tileset["root"]
    asset = tileset["asset"]
    extras = asset.get("extras", {})
    generator = extras.get("generator", {})

    bounds = get_geographic_bounds(root, source_crs)

    tiles = list(iter_tiles(root))

    metadata = {
        "geometry": bounds["geometry"],
        "bbox": bounds["bbox"],
        "height_range": bounds["height_range"],
        "crs": source_crs.to_string(),
        "footprint_method": "tileset_root_bbox",
        "tileset_version": asset.get("version"),
        "generator": generator.get("name"),
        "generator_version": generator.get("version"),
        "created_date": extras.get("created_date"),
        "tile_count": len(tiles),
        "content_tile_count": sum(
            1 for tile in tiles
            if "content" in tile or "contents" in tile
        ),
        "ifc": {},
    }

    # Extract optional IFC-specific metadata.
    for tile in tiles:
        structure = (
            tile.get("extras", {})
            .get("properties", {})
            .get("spatialStructure", {})
        )

        ifc_class = structure.get("class")

        if ifc_class == "IfcProject":
            metadata["ifc"]["project_name"] = structure.get("name")

        elif ifc_class == "IfcSite":
            metadata["ifc"]["site_name"] = structure.get("name")
            metadata["ifc"]["site_latitude"] = structure.get("latitude")
            metadata["ifc"]["site_longitude"] = structure.get("longitude")
            metadata["ifc"]["site_elevation"] = structure.get("elevation")

        elif ifc_class in {
            "IfcBridge",
            "IfcRoad",
            "IfcRailway",
            "IfcBuilding",
            "IfcMarineFacility",
            "IfcFacility",
        }:
            metadata["ifc"].setdefault("facilities", []).append({
                "class": ifc_class,
                "name": structure.get("name"),
                "id": structure.get("id"),
            })

    return metadata