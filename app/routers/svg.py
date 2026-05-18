"""SVG editor REST endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import Response as FastAPIResponse

from app.dependencies import (
    parse_replace_image_payload,
    parse_replace_text_payload,
    parse_set_alignment_payload,
    parse_transform_payload,
    read_svg_upload,
)
from app.models.schemas import (
    ReplaceImagePayload,
    ReplaceTextPayload,
    SetAlignmentPayload,
    TransformPayload,
)
from app.services import svg_editor

router = APIRouter(prefix="/svg", tags=["svg"])

ParseReplaceText = Annotated[ReplaceTextPayload, Depends(parse_replace_text_payload)]
ParseReplaceImage = Annotated[ReplaceImagePayload, Depends(parse_replace_image_payload)]
ParseSetAlignment = Annotated[SetAlignmentPayload, Depends(parse_set_alignment_payload)]
ParseTransform = Annotated[TransformPayload, Depends(parse_transform_payload)]


def _xml_response(svg_bytes: bytes) -> Response:
    """Return modified SVG with the required application/xml media type."""
    return FastAPIResponse(
        content=svg_bytes,
        media_type="application/xml",
    )


def _handle_domain_errors(exc: svg_editor.SVGEditorError) -> HTTPException:
    """Map service-layer exceptions to HTTP status codes."""
    if isinstance(exc, svg_editor.InvalidSVGError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, (svg_editor.ElementNotFoundError, svg_editor.ImageElementNotFoundError)):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post(
    "/replace-text",
    summary="Replace matching text in an SVG",
    response_class=Response,
    responses={200: {"content": {"application/xml": {}}}},
)
async def replace_text(
    svg_bytes: Annotated[bytes, Depends(read_svg_upload)],
    payload: ParseReplaceText,
) -> Response:
    """
    Upload an SVG and replace all <text>/<tspan> nodes whose content equals
    ``old_text``. Optionally update ``font-size`` and ``fill`` (font color).
    """
    try:
        root = svg_editor.load_svg_from_bytes(svg_bytes)
        count = svg_editor.replace_text(root, payload)
        if count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No text elements matching '{payload.old_text}' were found",
            )
        return _xml_response(svg_editor.dump_svg_to_bytes(root))
    except svg_editor.SVGEditorError as exc:
        raise _handle_domain_errors(exc) from exc


@router.post(
    "/replace-image",
    summary="Replace the first image URL in an SVG",
    response_class=Response,
    responses={200: {"content": {"application/xml": {}}}},
)
async def replace_image(
    svg_bytes: Annotated[bytes, Depends(read_svg_upload)],
    payload: ParseReplaceImage,
) -> Response:
    """Upload an SVG and set the first <image> element href to ``new_image_url``."""
    try:
        root = svg_editor.load_svg_from_bytes(svg_bytes)
        svg_editor.replace_first_image(root, payload.new_image_url)
        return _xml_response(svg_editor.dump_svg_to_bytes(root))
    except svg_editor.SVGEditorError as exc:
        raise _handle_domain_errors(exc) from exc


@router.post(
    "/set-alignment",
    summary="Set text-anchor alignment for an element",
    response_class=Response,
    responses={200: {"content": {"application/xml": {}}}},
)
async def set_alignment(
    svg_bytes: Annotated[bytes, Depends(read_svg_upload)],
    payload: ParseSetAlignment,
) -> Response:
    """Update ``text-anchor`` on the element identified by ``element_id``."""
    try:
        root = svg_editor.load_svg_from_bytes(svg_bytes)
        svg_editor.set_alignment(root, payload.element_id, payload.alignment)
        return _xml_response(svg_editor.dump_svg_to_bytes(root))
    except svg_editor.SVGEditorError as exc:
        raise _handle_domain_errors(exc) from exc


@router.post(
    "/transform",
    summary="Apply transform operations to an element",
    response_class=Response,
    responses={200: {"content": {"application/xml": {}}}},
)
async def transform(
    svg_bytes: Annotated[bytes, Depends(read_svg_upload)],
    payload: ParseTransform,
) -> Response:
    """Append translate/scale/rotate transforms to the target element."""
    try:
        root = svg_editor.load_svg_from_bytes(svg_bytes)
        svg_editor.apply_transform(root, payload)
        return _xml_response(svg_editor.dump_svg_to_bytes(root))
    except svg_editor.SVGEditorError as exc:
        raise _handle_domain_errors(exc) from exc
