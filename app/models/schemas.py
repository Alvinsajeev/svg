"""Pydantic request/response models for SVG editor endpoints."""

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field, field_validator, model_validator


class Alignment(str, Enum):
    """Horizontal text alignment mapped to SVG text-anchor values."""

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class ReplaceTextPayload(BaseModel):
    """Payload for replacing text content inside SVG <text> / <tspan> nodes."""

    old_text: Annotated[str, Field(min_length=1, description="Text to search for")]
    new_text: str = Field(description="Replacement text")
    font_size: float | None = Field(
        default=None, gt=0, description="Optional font-size attribute value"
    )
    font_color: str | None = Field(
        default=None,
        min_length=1,
        description="Optional fill color (e.g. '#ff0000' or 'red')",
    )


class ReplaceImagePayload(BaseModel):
    """Payload for swapping the first <image> element source URL."""

    new_image_url: Annotated[str, Field(min_length=1, description="New image URL")]

    @field_validator("new_image_url")
    @classmethod
    def url_must_look_valid(cls, value: str) -> str:
        """Reject obviously invalid URLs while allowing relative paths."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("new_image_url cannot be empty")
        if stripped.startswith(("http://", "https://", "data:", "/")):
            return stripped
        # Allow bare filenames or relative paths like "images/logo.png"
        if " " in stripped:
            raise ValueError("new_image_url must not contain spaces")
        return stripped


class SetAlignmentPayload(BaseModel):
    """Payload for updating text-anchor on a specific element by id."""

    element_id: Annotated[str, Field(min_length=1)]
    alignment: Alignment


class TransformPayload(BaseModel):
    """Payload for applying SVG transform functions to an element."""

    element_id: Annotated[str, Field(min_length=1)]
    translate: tuple[float, float] | None = Field(
        default=None,
        description="(x, y) translation in user units",
    )
    scale: float | tuple[float, float] | None = Field(
        default=None,
        description="Uniform scale or (sx, sy)",
    )
    rotate: float | None = Field(
        default=None,
        description="Rotation angle in degrees",
    )

    @field_validator("translate", mode="before")
    @classmethod
    def coerce_translate(
        cls, value: tuple[float, float] | list[float] | None
    ) -> tuple[float, float] | None:
        if value is None:
            return None
        if isinstance(value, list):
            value = tuple(value)
        if len(value) != 2:
            raise ValueError("translate must be a (x, y) pair")
        return (float(value[0]), float(value[1]))

    @field_validator("scale", mode="before")
    @classmethod
    def coerce_and_validate_scale(
        cls, value: float | tuple[float, float] | list[float] | None
    ) -> float | tuple[float, float] | None:
        if value is None:
            return None
        if isinstance(value, list):
            value = tuple(value)
        if isinstance(value, (int, float)):
            if value <= 0:
                raise ValueError("scale must be positive")
            return float(value)
        if len(value) != 2 or value[0] <= 0 or value[1] <= 0:
            raise ValueError("scale tuple must be (sx, sy) with positive values")
        return (float(value[0]), float(value[1]))

    @model_validator(mode="after")
    def require_at_least_one_transform(self) -> "TransformPayload":
        if self.translate is None and self.scale is None and self.rotate is None:
            raise ValueError("At least one of translate, scale, or rotate must be provided")
        return self
