"""Unit tests for SVG editor service and API."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import Alignment, ReplaceTextPayload, TransformPayload
from app.services import svg_editor

SAMPLE_SVG = b"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:xlink="http://www.w3.org/1999/xlink"
     width="200" height="200">
  <text id="title" x="10" y="30">Hello</text>
  <text x="10" y="60">Hello</text>
  <image href="old.png" xlink:href="old.png" width="50" height="50"/>
</svg>
"""


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestSVGEditorService:
    def test_replace_text_updates_all_matches(self) -> None:
        root = svg_editor.parse_svg(SAMPLE_SVG)
        count = svg_editor.replace_text(
            root,
            ReplaceTextPayload(
                old_text="Hello", new_text="Hi", font_size=18, font_color="blue"
            ),
        )
        assert count == 2
        out = svg_editor.serialize_svg(root).decode()
        assert "Hi" in out
        assert 'font-size="18"' in out
        assert 'fill="blue"' in out

    def test_replace_first_image(self) -> None:
        root = svg_editor.parse_svg(SAMPLE_SVG)
        svg_editor.replace_first_image(root, "https://example.com/new.png")
        out = svg_editor.serialize_svg(root).decode()
        assert "https://example.com/new.png" in out

    def test_set_alignment(self) -> None:
        root = svg_editor.parse_svg(SAMPLE_SVG)
        svg_editor.set_alignment(root, "title", Alignment.CENTER)
        title = svg_editor.find_element_by_id(root, "title")
        assert title.get("text-anchor") == "middle"

    def test_apply_transform_appends(self) -> None:
        root = svg_editor.parse_svg(SAMPLE_SVG)
        svg_editor.apply_transform(
            root,
            TransformPayload(element_id="title", translate=(5, 10), rotate=45),
        )
        title = svg_editor.find_element_by_id(root, "title")
        assert "translate(5,10)" in title.get("transform", "")
        assert "rotate(45)" in title.get("transform", "")


class TestSVGEditorAPI:
    def test_replace_text_endpoint(self, client: TestClient) -> None:
        payload = json.dumps({"old_text": "Hello", "new_text": "World"})
        response = client.post(
            "/svg/replace-text",
            files={"file": ("test.svg", SAMPLE_SVG, "image/svg+xml")},
            data={"payload": payload},
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/xml")
        assert b"World" in response.content
        assert b"Hello" not in response.content

    def test_replace_text_not_found(self, client: TestClient) -> None:
        payload = json.dumps({"old_text": "Missing", "new_text": "X"})
        response = client.post(
            "/svg/replace-text",
            files={"file": ("test.svg", SAMPLE_SVG, "image/svg+xml")},
            data={"payload": payload},
        )
        assert response.status_code == 404

    def test_replace_image_endpoint(self, client: TestClient) -> None:
        payload = json.dumps({"new_image_url": "https://cdn.example/logo.svg"})
        response = client.post(
            "/svg/replace-image",
            files={"file": ("test.svg", SAMPLE_SVG, "image/svg+xml")},
            data={"payload": payload},
        )
        assert response.status_code == 200
        assert b"https://cdn.example/logo.svg" in response.content

    def test_set_alignment_endpoint(self, client: TestClient) -> None:
        payload = json.dumps({"element_id": "title", "alignment": "right"})
        response = client.post(
            "/svg/set-alignment",
            files={"file": ("test.svg", SAMPLE_SVG, "image/svg+xml")},
            data={"payload": payload},
        )
        assert response.status_code == 200
        assert b'text-anchor="end"' in response.content

    def test_transform_endpoint(self, client: TestClient) -> None:
        payload = json.dumps(
            {"element_id": "title", "translate": [1, 2], "scale": 2, "rotate": 90}
        )
        response = client.post(
            "/svg/transform",
            files={"file": ("test.svg", SAMPLE_SVG, "image/svg+xml")},
            data={"payload": payload},
        )
        assert response.status_code == 200
        body = response.content.decode()
        assert "translate(1,2)" in body
        assert "scale(2)" in body
        assert "rotate(90)" in body

    def test_invalid_svg_returns_400(self, client: TestClient) -> None:
        payload = json.dumps({"old_text": "a", "new_text": "b"})
        response = client.post(
            "/svg/replace-text",
            files={"file": ("bad.svg", b"not xml", "image/svg+xml")},
            data={"payload": payload},
        )
        assert response.status_code == 400

    def test_invalid_payload_returns_422(self, client: TestClient) -> None:
        response = client.post(
            "/svg/replace-text",
            files={"file": ("test.svg", SAMPLE_SVG, "image/svg+xml")},
            data={"payload": "{not-json"},
        )
        assert response.status_code == 422
