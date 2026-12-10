"""La procedencia conserva el año conocido de un calendario calculado localmente."""

import pytest
from mcp import Client

from mcp_uruguay.servidor import servidor

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("arguments", "expected_period"),
    [
        ({"anio": 2026}, "2026"),
        ({"desde": "2026-03-30", "hasta": "2026-04-05"}, "2026-03-30/2026-04-05"),
        ({"desde": "2026-07-18", "hasta": "2026-07-18"}, "2026-07-18"),
        ({"desde": "2026-12-31", "hasta": "2027-01-01"}, "2026-12-31/2027-01-01"),
    ],
)
async def test_holiday_period_matches_the_requested_calendar(arguments, expected_period):
    async with Client(servidor) as client:
        result = await client.call_tool("feriados", arguments)
    assert not result.is_error
    data = result.structured_content
    assert data["feriados"] is not None
    assert data["anio"] == arguments.get("anio")
    (origin,) = data["procedencia"]
    assert origin["periodo"] == expected_period
    assert "periodo" not in origin["faltantes"]
    assert origin["descargado"] is None
    assert origin["faltantes"]["descargado"]
    assert origin["fuente"]
    if "desde" in arguments:
        assert data["desde"] == arguments["desde"]
        assert data["hasta"] == arguments["hasta"]
