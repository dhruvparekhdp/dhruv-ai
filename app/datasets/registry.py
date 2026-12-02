"""Only named datasets may be fetched. An unknown id is not downloaded."""

from __future__ import annotations

ALLOWED = {
    "wikipedia-en",
    "wikipedia-hi",
    "wikipedia-gu",
    "wikipedia-mr",
    "wikipedia-ja",
}


class DatasetRefusedError(ValueError):
    """The dataset is not on the allowlist."""


def require_dataset(dataset_id: str) -> str:
    if dataset_id not in ALLOWED:
        raise DatasetRefusedError(f"{dataset_id} is not an allowed dataset")
    return dataset_id
