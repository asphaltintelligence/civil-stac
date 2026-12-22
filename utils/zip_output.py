import shutil
from pathlib import Path


def zip_output(
    s3,
    bucket: str,
    output_dir: Path,
    output_prefix: str,
) -> None:
    """Package an output directory as a ZIP and upload it to S3."""

    output_dir = Path(output_dir)
    output_prefix = output_prefix.strip("/")

    archive_path = Path(
        shutil.make_archive(
            base_name=str(output_dir),
            format="zip",
            root_dir=output_dir,
        )
    )

    s3_key = f"{output_prefix}.zip"

    try:
        s3.upload_file(
            str(archive_path),
            bucket,
            s3_key,
            ExtraArgs={"ContentType": "application/zip"},
        )

        print(f"ZIP: s3://{bucket}/{s3_key}")

    finally:
        archive_path.unlink(missing_ok=True)