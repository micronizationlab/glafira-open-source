from __future__ import annotations

import asyncio

from experiments.python_plugin_testbed.smoke import run_smoke


def test_signed_plugin_is_discovered_and_invoked_over_mcp_stdio():
    result = asyncio.run(run_smoke())
    assert result["transport"] == "stdio"
    assert result["discovered_tool"] == "test-echo.echo"
    assert result["mother_core_connected"] is False
