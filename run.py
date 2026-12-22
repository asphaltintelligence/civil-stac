#run.py

from inspect_s3 import build_catalog
from ifc_tiles import convert_ifc

if __name__ == "__main__":
    # build_catalog()

    convert_ifc(
        key="projects/test120326/demo-bridge-so201.ifc",
        output_prefix="tests/bridge-tiles-ecef",
        input_crs="EPSG:5514",
    )