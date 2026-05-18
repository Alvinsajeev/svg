"""Shared FastAPI dependencies for request parsing and validation."""

from __future__ import annotations

import json
from typing import Annotated, TypeVar

from fastapi import File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ValidationError

from app.models.schemas import (
    ReplaceImagePayload,
    ReplaceTextPayload,
    SetAlignmentPayload,
    TransformPayload,
)

T = TypeVar("T", bound=BaseModel)

# Maximum upload size (5 MiB) to avoid unbounded memory use.
MAX_SVG_BYTES = 5 * 1024 * 1024


async def read_svg_upload(
    file: Annotated[UploadFile, File(description="SVG file to edit")],
) -> bytes:
    """Read and validate an uploaded SVG file."""
    if file.content_type not in (
        None,
        "image/svg+xml",
        "application/xml",
        "text/xml",
        "text/plain",
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type: {file.content_type}",
        )

    data = await file.read()
    if len(data) > MAX_SVG_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"SVG file exceeds maximum size of {MAX_SVG_BYTES} bytes",
        )
    return data


def _parse_json_form(model: type[T], raw: str, field_name: str = "payload") -> T:
    """Deserialize a JSON form field into a Pydantic model."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={field_name: f"Invalid JSON: {exc.msg}"},
        ) from exc

    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc


async def parse_replace_text_payload(
    payload: Annotated[str, Form(description="JSON-encoded ReplaceTextPayload")],
) -> ReplaceTextPayload:
    return _parse_json_form(ReplaceTextPayload, payload)


async def parse_replace_image_payload(
    payload: Annotated[str, Form(description="JSON-encoded ReplaceImagePayload")],
) -> ReplaceImagePayload:
    return _parse_json_form(ReplaceImagePayload, payload)


async def parse_set_alignment_payload(
    payload: Annotated[str, Form(description="JSON-encoded SetAlignmentPayload")],
) -> SetAlignmentPayload:
    return _parse_json_form(SetAlignmentPayload, payload)


async def parse_transform_payload(
    payload: Annotated[str, Form(description="JSON-encoded TransformPayload")],
) -> TransformPayload:
    return _parse_json_form(TransformPayload, payload)
