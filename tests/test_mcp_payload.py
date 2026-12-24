"""Verify MCP payloads from a minimal, offline Japan Post archive."""

import json
from io import BytesIO
from zipfile import ZipFile

import pytest
import respx
from mcp import Client
from mcp.types import TextContent

from jp_postal_code_mcp import create_server
from jp_postal_code_mcp.client import DATA_URL


@pytest.mark.asyncio
@respx.mock
async def test_lookup_tool_payload_and_errors(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("JP_POSTAL_CODE_CACHE_DIR", str(tmp_path))
    body = BytesIO()
    with ZipFile(body, "w") as archive:
        archive.writestr(
            "utf_ken_all.csv",
            "01101,060,0600000,a,b,c,prefecture,municipality,town,0,0,0,0,0,0\n",
        )
    route = respx.get(DATA_URL).respond(200, content=body.getvalue())
    async with Client(create_server()) as client:
        found = await client.call_tool("lookup_postal_code", {"postal_code": "060-0000"})
        missing = await client.call_tool("lookup_postal_code", {"postal_code": "060-0001"})
        failed = await client.call_tool("lookup_postal_code", {"postal_code": "invalid"})
    for result in (found, missing):
        assert not result.is_error
        assert isinstance(result.content[0], TextContent)
        payload = json.loads(result.content[0].text)
        assert payload == result.structured_content
    assert found.structured_content is not None
    assert found.structured_content["items"][0]["town_area"] == "town"
    assert missing.structured_content is not None
    assert missing.structured_content["items"] == []
    assert failed.is_error
    assert isinstance(failed.content[0], TextContent)
    assert route.call_count == 1
