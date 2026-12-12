"""Объектное хранилище обложек (ДЗ 3).

Файл лежит в бакете под ключом, например covers/1.png. В базе остаётся только ключ
(столбец book.cover_key). Хранилище S3-совместимое: в проекте это MinIO из docker-compose.yml.
"""
from botocore.client import Config
from botocore.exceptions import ClientError

import boto3

from app import config


class ObjectNotFound(Exception):
    """Объекта с таким ключом в бакете нет."""


_client = None
_bucket_ready = False


def client():
    """Один клиент на весь процесс: boto3 безопасен для потоков."""
    global _client
    if _client is None:
        _client = boto3.client(
            "s3",
            endpoint_url=config.S3_ENDPOINT,
            aws_access_key_id=config.S3_ACCESS_KEY,
            aws_secret_access_key=config.S3_SECRET_KEY,
            region_name="us-east-1",
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=3,
                read_timeout=15,
                retries={"max_attempts": 2},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )
    return _client


def ensure_bucket() -> None:
    """Создаёт бакет, если его ещё нет."""
    global _bucket_ready
    if _bucket_ready:
        return
    try:
        client().head_bucket(Bucket=config.S3_BUCKET)
    except ClientError:
        client().create_bucket(Bucket=config.S3_BUCKET)
    _bucket_ready = True


def put(key: str, data: bytes, content_type: str) -> None:
    ensure_bucket()
    client().put_object(Bucket=config.S3_BUCKET, Key=key, Body=data, ContentType=content_type)


def get(key: str) -> bytes:
    try:
        return client().get_object(Bucket=config.S3_BUCKET, Key=key)["Body"].read()
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            raise ObjectNotFound(key) from error
        raise


def usage() -> tuple[int, int]:
    """Сколько объектов в бакете и сколько байт они занимают."""
    count = size = 0
    paginator = client().get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=config.S3_BUCKET):
        for item in page.get("Contents", []):
            count += 1
            size += item["Size"]
    return count, size
