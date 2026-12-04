"""Keep the optional multipart contract stable across UploadFile schema hints."""
import io
import json
from pathlib import Path

import pytest
from fastapi import FastAPI, UploadFile
from pydantic import TypeAdapter, ValidationError
from starlette.datastructures import UploadFile as StarletteUploadFile

from apps.api.main import app
from apps.api.routers.sources import SourceUpload, router

EXPECTED = {
    "type": "string", "contentMediaType": "application/octet-stream", "format": "binary",
}


def upload_body(spec):
    operation = spec["paths"]["/api/projects/{project_id}/sources"]["post"]
    ref = operation["requestBody"]["content"]["multipart/form-data"]["schema"]["$ref"]
    return spec["components"]["schemas"][ref.rsplit("/", 1)[-1]]


@pytest.mark.parametrize("framework_hint", [
    {"type": "string", "contentMediaType": "application/octet-stream"},
    {"type": "string", "format": "binary"},
    EXPECTED,
])
def test_upload_contract_does_not_depend_on_framework_hints(monkeypatch, framework_hint):
    monkeypatch.setattr(UploadFile, "__get_pydantic_json_schema__",
                        classmethod(lambda cls, core_schema, handler: dict(framework_hint)))
    assert TypeAdapter(UploadFile).json_schema() == framework_hint
    fresh = FastAPI()
    fresh.include_router(router)
    body = upload_body(fresh.openapi())
    assert body["properties"]["file"]["anyOf"] == [EXPECTED, {"type": "null"}]
    assert "file" not in body.get("required", [])
    assert body["properties"]["text"]["default"] == ""
    assert body["properties"]["filename"]["default"] == "pasted.txt"


def test_schema_override_preserves_upload_validation():
    upload = StarletteUploadFile(io.BytesIO(b"source"), filename="sample.txt")
    assert TypeAdapter(SourceUpload).validate_python(upload) is upload
    assert TypeAdapter(SourceUpload | None).validate_python(None) is None
    with pytest.raises(ValidationError):
        TypeAdapter(SourceUpload).validate_python("not a multipart file")


def test_runtime_openapi_matches_committed_snapshot():
    root = Path(__file__).resolve().parents[1]
    saved = json.loads((root / "apps/web/openapi.json").read_text(encoding="utf-8"))
    assert app.openapi() == saved
    assert upload_body(saved)["properties"]["file"]["anyOf"][0] == EXPECTED
