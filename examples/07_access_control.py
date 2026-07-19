import os
import sys
from pathlib import Path
from typing import Callable, Optional
from uuid import uuid4

from dotenv import load_dotenv
from minio import Minio
from minio.commonconfig import ENABLED
from minio.error import S3Error
from urllib3.exceptions import HTTPError


ALLOWED_BUCKET = "mediavault-documents"
FORBIDDEN_BUCKET = "mediavault-images"

ALLOWED_PREFIX = "users/demo-user-001/access-control/"
FORBIDDEN_PREFIX = "users/demo-user-002/access-control/"

SOURCE_FILE = Path("data/samples/hello-minio.txt")
DOWNLOAD_DIRECTORY = Path("data/downloads/access-control")


def read_required_environment(name: str) -> str:
    value = os.getenv(name)

    if not value:
        raise RuntimeError(f"Required environment variable is missing: {name}")

    return value


def create_client(
    access_key_variable: str,
    secret_key_variable: str,
) -> Minio:
    endpoint = read_required_environment("MINIO_ENDPOINT")
    access_key = read_required_environment(access_key_variable)
    secret_key = read_required_environment(secret_key_variable)
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"

    return Minio(
        endpoint=endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
    )


def create_restricted_client() -> Minio:
    return create_client(
        access_key_variable="MINIO_APP_ACCESS_KEY",
        secret_key_variable="MINIO_APP_SECRET_KEY",
    )


def create_admin_client() -> Minio:
    return create_client(
        access_key_variable="MINIO_ROOT_USER",
        secret_key_variable="MINIO_ROOT_PASSWORD",
    )


def expect_access_denied(
    description: str,
    operation: Callable[[], None],
) -> None:
    try:
        operation()
    except S3Error as error:
        if error.code != "AccessDenied":
            raise RuntimeError(
                f"{description} returned unexpected error code: "
                f"{error.code}"
            ) from error

        print(f"Access denied as expected: {description}")
        return

    raise RuntimeError(
        f"Operation unexpectedly succeeded: {description}"
    )


def attempt_delete(
    client: Minio,
    object_name: str,
) -> None:
    client.remove_object(
        bucket_name=ALLOWED_BUCKET,
        object_name=object_name,
    )


def attempt_forbidden_upload(
    client: Minio,
    object_name: str,
) -> None:
    client.fput_object(
        bucket_name=ALLOWED_BUCKET,
        object_name=object_name,
        file_path=str(SOURCE_FILE),
        content_type="text/plain",
    )


def attempt_forbidden_prefix_listing(client: Minio) -> None:
    objects = client.list_objects(
        bucket_name=ALLOWED_BUCKET,
        prefix=FORBIDDEN_PREFIX,
        recursive=True,
    )

    # list_objects() is lazy. Iteration sends the actual request.
    list(objects)


def attempt_forbidden_bucket_listing(client: Minio) -> None:
    objects = client.list_objects(
        bucket_name=FORBIDDEN_BUCKET,
        recursive=True,
    )

    # Force evaluation of the lazy iterator.
    list(objects)


def verify_allowed_listing(
    client: Minio,
    expected_object_name: str,
) -> None:
    objects = client.list_objects(
        bucket_name=ALLOWED_BUCKET,
        prefix=ALLOWED_PREFIX,
        recursive=True,
    )

    object_names = {
        object_info.object_name
        for object_info in objects
    }

    if expected_object_name not in object_names:
        raise RuntimeError(
            "Uploaded object was not found in the allowed prefix."
        )

    print("Allowed-prefix listing succeeded.")


def verify_download(
    client: Minio,
    object_name: str,
    destination: Path,
) -> None:
    client.fget_object(
        bucket_name=ALLOWED_BUCKET,
        object_name=object_name,
        file_path=str(destination),
    )

    source_content = SOURCE_FILE.read_bytes()
    downloaded_content = destination.read_bytes()

    if source_content != downloaded_content:
        raise RuntimeError("Downloaded content verification failed.")

    print(f"Download succeeded: {destination}")
    print("Downloaded content verification succeeded.")


def cleanup_uploaded_version(
    admin_client: Minio,
    object_name: str,
    version_id: Optional[str],
) -> None:
    if not version_id:
        print(
            "Cleanup skipped because no version ID was returned.",
            file=sys.stderr,
        )
        return

    admin_client.remove_object(
        bucket_name=ALLOWED_BUCKET,
        object_name=object_name,
        version_id=version_id,
    )

    print(f"Administrative cleanup removed version: {version_id}")


def main() -> None:
    load_dotenv(override=True)

    if not SOURCE_FILE.is_file():
        raise RuntimeError(f"Source file does not exist: {SOURCE_FILE}")

    DOWNLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)

    restricted_client = create_restricted_client()
    admin_client = create_admin_client()

    versioning = admin_client.get_bucket_versioning(ALLOWED_BUCKET)

    if versioning.status != ENABLED:
        raise RuntimeError(
            f"Bucket versioning must be enabled: {ALLOWED_BUCKET}"
        )

    run_id = uuid4().hex[:12]

    allowed_object = (
        f"{ALLOWED_PREFIX}"
        f"python-sdk-allowed-{run_id}.txt"
    )

    forbidden_object = (
        f"{FORBIDDEN_PREFIX}"
        f"python-sdk-forbidden-{run_id}.txt"
    )

    download_file = (
        DOWNLOAD_DIRECTORY
        / f"python-sdk-allowed-{run_id}.txt"
    )

    uploaded_version_id: Optional[str] = None

    try:
        upload_result = restricted_client.fput_object(
            bucket_name=ALLOWED_BUCKET,
            object_name=allowed_object,
            file_path=str(SOURCE_FILE),
            content_type="text/plain",
            metadata={
                "application": "mediavault",
                "exercise": "access-control",
                "principal": "mediavault-app",
            },
        )

        uploaded_version_id = upload_result.version_id

        if not uploaded_version_id:
            raise RuntimeError(
                "Upload succeeded but no version ID was returned."
            )

        print("Allowed upload succeeded:")
        print(f"  Bucket: {ALLOWED_BUCKET}")
        print(f"  Object: {allowed_object}")
        print(f"  Version ID: {uploaded_version_id}")
        print(f"  ETag: {upload_result.etag}")

        object_stat = restricted_client.stat_object(
            bucket_name=ALLOWED_BUCKET,
            object_name=allowed_object,
        )

        if object_stat.size != SOURCE_FILE.stat().st_size:
            raise RuntimeError("Uploaded object size verification failed.")

        print("Allowed object stat succeeded.")

        verify_allowed_listing(
            client=restricted_client,
            expected_object_name=allowed_object,
        )

        verify_download(
            client=restricted_client,
            object_name=allowed_object,
            destination=download_file,
        )

        expect_access_denied(
            description="deleting an object from the allowed prefix",
            operation=lambda: attempt_delete(
                client=restricted_client,
                object_name=allowed_object,
            ),
        )

        expect_access_denied(
            description="uploading to another user's prefix",
            operation=lambda: attempt_forbidden_upload(
                client=restricted_client,
                object_name=forbidden_object,
            ),
        )

        expect_access_denied(
            description="listing another user's prefix",
            operation=lambda: attempt_forbidden_prefix_listing(
                restricted_client
            ),
        )

        expect_access_denied(
            description="listing an unauthorized bucket",
            operation=lambda: attempt_forbidden_bucket_listing(
                restricted_client
            ),
        )

        # Confirm the denied delete did not remove the object.
        restricted_client.stat_object(
            bucket_name=ALLOWED_BUCKET,
            object_name=allowed_object,
        )

        print("Denied delete left the object unchanged.")
        print("Access-control exercise completed successfully.")

    finally:
        if download_file.exists():
            download_file.unlink()

        if uploaded_version_id:
            cleanup_uploaded_version(
                admin_client=admin_client,
                object_name=allowed_object,
                version_id=uploaded_version_id,
            )


if __name__ == "__main__":
    try:
        main()
    except (S3Error, HTTPError, OSError, RuntimeError) as error:
        print(
            f"Access-control exercise failed: {error}",
            file=sys.stderr,
        )
        sys.exit(1)
