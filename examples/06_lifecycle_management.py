import os
import sys

from dotenv import load_dotenv
from minio import Minio
from minio.commonconfig import ENABLED, Filter
from minio.error import S3Error
from minio.lifecycleconfig import (
    Expiration,
    LifecycleConfig,
    NoncurrentVersionExpiration,
    Rule,
)
from urllib3.exceptions import HTTPError


BUCKET_NAME = "mediavault-lifecycle-lab"
OBJECT_PREFIX = "temporary/"
RULE_ID = "mediavault-temporary-retention"

CURRENT_EXPIRATION_DAYS = 30
NONCURRENT_EXPIRATION_DAYS = 7
NEWER_NONCURRENT_VERSIONS = 2


def create_client() -> Minio:
    load_dotenv(override=True)

    endpoint = os.getenv("MINIO_ENDPOINT")
    access_key = os.getenv("MINIO_ROOT_USER")
    secret_key = os.getenv("MINIO_ROOT_PASSWORD")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"

    if not endpoint or not access_key or not secret_key:
        raise RuntimeError(
            "MINIO_ENDPOINT, MINIO_ROOT_USER and "
            "MINIO_ROOT_PASSWORD must be defined."
        )

    return Minio(
        endpoint=endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
    )


def build_lifecycle_config() -> LifecycleConfig:
    rule = Rule(
        status=ENABLED,
        rule_filter=Filter(prefix=OBJECT_PREFIX),
        rule_id=RULE_ID,
        expiration=Expiration(
            days=CURRENT_EXPIRATION_DAYS,
        ),
        noncurrent_version_expiration=(
            NoncurrentVersionExpiration(
                noncurrent_days=NONCURRENT_EXPIRATION_DAYS,
                newer_noncurrent_versions=(
                    NEWER_NONCURRENT_VERSIONS
                ),
            )
        ),
    )

    return LifecycleConfig(rules=[rule])


def verify_bucket_versioning(client: Minio) -> None:
    versioning = client.get_bucket_versioning(BUCKET_NAME)

    if versioning.status != ENABLED:
        raise RuntimeError(
            f"Bucket versioning is not enabled: {BUCKET_NAME}"
        )

    print(f"Bucket versioning is enabled: {BUCKET_NAME}")


def find_rule(config: LifecycleConfig) -> Rule:
    for rule in config.rules:
        if rule.rule_id == RULE_ID:
            return rule

    raise RuntimeError(
        f"Lifecycle rule was not found after configuration: {RULE_ID}"
    )


def verify_rule(rule: Rule) -> None:
    if rule.status != ENABLED:
        raise RuntimeError("Lifecycle rule is not enabled.")

    if rule.rule_filter is None:
        raise RuntimeError("Lifecycle rule filter is missing.")

    if rule.rule_filter.prefix != OBJECT_PREFIX:
        raise RuntimeError(
            "Lifecycle rule prefix verification failed."
        )

    if rule.expiration is None:
        raise RuntimeError(
            "Current-version expiration configuration is missing."
        )

    if rule.expiration.days != CURRENT_EXPIRATION_DAYS:
        raise RuntimeError(
            "Current-version expiration verification failed."
        )

    noncurrent_expiration = rule.noncurrent_version_expiration

    if noncurrent_expiration is None:
        raise RuntimeError(
            "Noncurrent-version expiration configuration is missing."
        )

    if (
        noncurrent_expiration.noncurrent_days
        != NONCURRENT_EXPIRATION_DAYS
    ):
        raise RuntimeError(
            "Noncurrent-version expiration days verification failed."
        )

    if (
        noncurrent_expiration.newer_noncurrent_versions
        != NEWER_NONCURRENT_VERSIONS
    ):
        raise RuntimeError(
            "Noncurrent-version retention count verification failed."
        )


def print_rule(rule: Rule) -> None:
    expiration = rule.expiration
    noncurrent_expiration = rule.noncurrent_version_expiration

    if (
        rule.rule_filter is None
        or expiration is None
        or noncurrent_expiration is None
    ):
        raise RuntimeError(
            "Lifecycle rule is incomplete and cannot be displayed."
        )

    print("Stored lifecycle rule:")
    print(f"  Rule ID: {rule.rule_id}")
    print(f"  Status: {rule.status}")
    print(f"  Prefix: {rule.rule_filter.prefix}")
    print(
        "  Current version expiration: "
        f"{expiration.days} days"
    )
    print(
        "  Noncurrent version expiration: "
        f"{noncurrent_expiration.noncurrent_days} days"
    )
    print(
        "  Newer noncurrent versions to keep: "
        f"{noncurrent_expiration.newer_noncurrent_versions}"
    )


def main() -> None:
    client = create_client()

    if not client.bucket_exists(BUCKET_NAME):
        raise RuntimeError(
            f"Bucket does not exist: {BUCKET_NAME}"
        )

    verify_bucket_versioning(client)

    lifecycle_config = build_lifecycle_config()

    client.set_bucket_lifecycle(
        bucket_name=BUCKET_NAME,
        config=lifecycle_config,
    )

    print(f"Lifecycle configuration applied to: {BUCKET_NAME}")

    stored_config = client.get_bucket_lifecycle(BUCKET_NAME)
    stored_rule = find_rule(stored_config)

    verify_rule(stored_rule)
    print_rule(stored_rule)

    print("Lifecycle rule verification succeeded.")
    print("Lifecycle management exercise completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except (S3Error, HTTPError, OSError, RuntimeError) as error:
        print(
            f"Lifecycle exercise failed: {error}",
            file=sys.stderr,
        )
        sys.exit(1)
