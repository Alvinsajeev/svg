"""Core SVG parsing and mutation logic."""

from __future__ import annotations

from typing import Iterable

from lxml import etree

from app.models.schemas import Alignment, ReplaceTextPayload, TransformPayload

# Standard SVG/XML namespaces used when parsing and querying documents.
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
NSMAP = {"svg": SVG_NS, "xlink": XLINK_NS}

# Map API alignment keywords to SVG text-anchor attribute values.
ALIGNMENT_TO_TEXT_ANCHOR = {
    Alignment.LEFT: "start",
    Alignment.CENTER: "middle",
    Alignment.RIGHT: "end",
}


class SVGEditorError(Exception):
    """Base class for domain-specific SVG editing failures."""


class InvalidSVGError(SVGEditorError):
    """Raised when uploaded bytes cannot be parsed as XML/SVG."""


class ElementNotFoundError(SVGEditorError):
    """Raised when a requested element id does not exist in the document."""


class ImageElementNotFoundError(SVGEditorError):
    """Raised when no <image> element exists to replace."""


def parse_svg(svg_bytes: bytes) -> etree._Element:
    """Parse raw SVG bytes into an lxml element tree root."""
    if not svg_bytes.strip():
        raise InvalidSVGError("SVG file is empty")
    try:
        root = etree.fromstring(svg_bytes)
    except etree.XMLSyntaxError as exc:
        raise InvalidSVGError(f"Invalid SVG/XML: {exc}") from exc

    # Accept both <svg> roots and documents wrapped in other containers.
    tag = etree.QName(root).localname
    if tag != "svg" and root.find(f".//{{{SVG_NS}}}svg") is None:
        raise InvalidSVGError("Document does not contain an SVG root element")
    return root


def serialize_svg(root: etree._Element) -> bytes:
    """Serialize the element tree back to UTF-8 XML bytes."""
    return etree.tostring(
        root,
        encoding="UTF-8",
        xml_declaration=True,
        pretty_print=True,
    )


def _local_tag(element: etree._Element) -> str:
    return etree.QName(element).localname


def _element_text_content(element: etree._Element) -> str:
    """Return the full visible text for a node, including nested tspans."""
    return "".join(element.itertext())


def _set_element_text(element: etree._Element, text: str) -> None:
    """
    Replace element text content.

    Clears child nodes first so replacements on <text> with <tspan> children
  produce predictable results.
    """
    element.clear()
    element.text = text


def _iter_text_nodes(root: etree._Element) -> Iterable[etree._Element]:
    """Yield all <text> and <tspan> elements in document order."""
    for tag in ("text", "tspan"):
        yield from root.iter(f"{{{SVG_NS}}}{tag}")


def replace_text(root: etree._Element, payload: ReplaceTextPayload) -> int:
    """
    Find and replace matching text nodes.

    Returns the number of elements updated.
    """
    replacements = 0
    for node in _iter_text_nodes(root):
        if _element_text_content(node) != payload.old_text:
            continue

        _set_element_text(node, payload.new_text)

        if payload.font_size is not None:
            # Use integer string when whole number for stable, readable output.
            size = payload.font_size
            node.set("font-size", str(int(size)) if size == int(size) else str(size))
        if payload.font_color is not None:
            # SVG text color is typically controlled via fill.
            node.set("fill", payload.font_color)

        replacements += 1

    return replacements


def replace_first_image(root: etree._Element, new_image_url: str) -> None:
    """Replace href on the first <image> element (SVG 1.1 and SVG 2)."""
    image = root.find(f".//{{{SVG_NS}}}image")
    if image is None:
        raise ImageElementNotFoundError("No <image> element found in SVG")

    # SVG 2 uses href; SVG 1.1 uses xlink:href — set both for compatibility.
    image.set("href", new_image_url)
    image.set(f"{{{XLINK_NS}}}href", new_image_url)


def find_element_by_id(root: etree._Element, element_id: str) -> etree._Element:
    """Locate an element anywhere in the tree by its id attribute."""
    # XPath 1.0 string literals: escape single quotes in id values.
    safe_id = element_id.replace("'", "\\'")
    xpath = f".//*[@id='{safe_id}']"
    matches = root.xpath(xpath, namespaces=NSMAP)
    if not matches:
        raise ElementNotFoundError(f"Element with id '{element_id}' not found")
    return matches[0]


def set_alignment(root: etree._Element, element_id: str, alignment: Alignment) -> None:
    """Set text-anchor on the target element."""
    element = find_element_by_id(root, element_id)
    element.set("text-anchor", ALIGNMENT_TO_TEXT_ANCHOR[alignment])


def _format_translate(values: tuple[float, float]) -> str:
    x, y = values
    return f"translate({x:g},{y:g})"


def _format_scale(value: float | tuple[float, float]) -> str:
    if isinstance(value, tuple):
        sx, sy = value
        return f"scale({sx:g},{sy:g})"
    return f"scale({value:g})"


def _format_rotate(angle: float) -> str:
    return f"rotate({angle:g})"


def _build_transform(payload: TransformPayload) -> str:
    """Build a single transform attribute string from optional operations."""
    parts: list[str] = []
    if payload.translate is not None:
        parts.append(_format_translate(payload.translate))
    if payload.scale is not None:
        parts.append(_format_scale(payload.scale))
    if payload.rotate is not None:
        parts.append(_format_rotate(payload.rotate))
    return " ".join(parts)


def apply_transform(root: etree._Element, payload: TransformPayload) -> None:
    """
    Apply transform operations to the target element.

    New transforms are appended to any existing transform attribute.
    """
    element = find_element_by_id(root, element_id=payload.element_id)
    new_transform = _build_transform(payload)

    existing = element.get("transform", "").strip()
    if existing:
        element.set("transform", f"{existing} {new_transform}")
    else:
        element.set("transform", new_transform)


def load_svg_from_bytes(svg_bytes: bytes) -> etree._Element:
    """Convenience wrapper used by the API layer."""
    return parse_svg(svg_bytes)


def dump_svg_to_bytes(root: etree._Element) -> bytes:
    """Convenience wrapper used by the API layer."""
    return serialize_svg(root)
