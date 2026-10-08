from io import BytesIO

import fitz
from PIL import Image
from fastapi.testclient import TestClient

from docvault.agent.api.main import app


def test_api_health_and_auth():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"X-API-Token": "dev-local-token"}).status_code == 200


def test_api_search_and_review():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}
    assert client.get("/api/search?q=passport", headers=headers).status_code == 200
    assert client.get("/api/review", headers=headers).status_code == 200
    assert client.get("/api/reminders", headers=headers).status_code == 200
    assert client.get("/api/export/documents.csv", headers=headers).status_code == 200


def test_document_preview_renders_uploaded_image_and_pdf():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}

    image = BytesIO()
    Image.new("RGB", (120, 80), color="white").save(image, format="PNG")
    image_response = client.post(
        "/api/documents/preview",
        headers=headers,
        files={"file": ("sample.png", image.getvalue(), "image/png")},
    )
    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(image_response.content)).size == (120, 80)

    pdf = fitz.open()
    pdf.new_page(width=120, height=80)
    pdf_response = client.post(
        "/api/documents/preview",
        headers=headers,
        files={"file": ("sample.pdf", pdf.tobytes(), "application/pdf")},
    )
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(pdf_response.content)).width > 120
