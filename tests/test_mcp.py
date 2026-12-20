from __future__ import annotations

import json

from axion.config import Settings
from axion.mcp_server import handle_rpc_request


def test_mcp_lifecycle_and_tools(seeded_env: Settings) -> None:
    init_resp = handle_rpc_request(seeded_env.db_path, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "axion-store-mcp"

    listed = handle_rpc_request(seeded_env.db_path, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert names == {"get_kpi_summary", "query_products", "get_customer_segments", "get_ingestion_audit"}

    kpi_resp = handle_rpc_request(
        seeded_env.db_path,
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_kpi_summary", "arguments": {}}},
    )
    payload = json.loads(kpi_resp["result"]["content"][0]["text"])
    assert payload["kpis"]["total_orders"] > 0

    prod_resp = handle_rpc_request(
        seeded_env.db_path,
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "query_products", "arguments": {"category": "gpus", "limit": 5}},
        },
    )
    prod_payload = json.loads(prod_resp["result"]["content"][0]["text"])
    assert prod_payload["count"] == 3

    seg_resp = handle_rpc_request(
        seeded_env.db_path,
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "get_customer_segments", "arguments": {"segment": "vip"}},
        },
    )
    seg_payload = json.loads(seg_resp["result"]["content"][0]["text"])
    assert seg_payload["count"] > 0

    audit_resp = handle_rpc_request(
        seeded_env.db_path,
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "get_ingestion_audit", "arguments": {}}},
    )
    audit_payload = json.loads(audit_resp["result"]["content"][0]["text"])
    assert len(audit_payload["runs"]) >= 1

    unknown_resp = handle_rpc_request(
        seeded_env.db_path,
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "nonexistent_tool", "arguments": {}}},
    )
    assert "error" in unknown_resp
