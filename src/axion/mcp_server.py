"""Zero-extra-dependency read-only JSON-RPC 2.0 MCP server exposing store analytics over stdio."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from axion import __version__
from axion.pipeline.analytics import build_analytics_snapshot

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_kpi_summary",
        "description": "Return read-only store KPIs including revenue, gross margin, orders, AOV, funnel rates, and stock alerts.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "query_products",
        "description": "Filter and sort Axion Store hardware products with sales, conversion, and inventory cover metrics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "Optional category slug (gpus, cpus, memory, storage, motherboards, peripherals)."},
                "stock_status": {"type": "string", "enum": ["critical", "low", "healthy"], "description": "Optional inventory risk filter."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_customer_segments",
        "description": "Return customer RFM segment aggregates and optionally matching customer records.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "segment": {"type": "string", "enum": ["vip", "active", "new", "inactive"]},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_ingestion_audit",
        "description": "Return recent CSV/XLSX ingestion audit runs with accepted, deduplicated, and rejected counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10},
            },
            "additionalProperties": False,
        },
    },
]

def _execute_tool(db_path: Path, name: str, args: dict[str, Any]) -> dict[str, Any]:
    snap = build_analytics_snapshot(db_path)

    if name == "get_kpi_summary":
        return {"metadata": snap.metadata.model_dump(), "kpis": snap.kpis.model_dump()}

    if name == "query_products":
        items = snap.products
        category = str(args.get("category", "")).strip().lower()
        stock_status = str(args.get("stock_status", "")).strip().lower()
        limit = max(1, min(50, int(args.get("limit", 10))))
        if category:
            items = [p for p in items if p.category_slug == category]
        if stock_status:
            items = [p for p in items if p.stock_status == stock_status]
        return {"count": len(items), "items": [p.model_dump() for p in items[:limit]]}

    if name == "get_customer_segments":
        segment = str(args.get("segment", "")).strip().lower()
        limit = max(1, min(100, int(args.get("limit", 20))))
        customers = snap.customers
        if segment:
            customers = [c for c in customers if c.segment == segment]
        return {
            "segments": [s.model_dump() for s in snap.segments],
            "count": len(customers),
            "customers": [c.model_dump() for c in customers[:limit]],
        }

    if name == "get_ingestion_audit":
        limit = max(1, min(25, int(args.get("limit", 10))))
        return {"runs": [r.model_dump() for r in snap.ingestion_runs[:limit]]}

    raise KeyError(f"Unknown tool: {name}")

def handle_rpc_request(db_path: Path, message: dict[str, Any]) -> dict[str, Any] | None:
    msg_id = message.get("id")
    method = message.get("method", "")
    params = message.get("params") or {}

    # JSON-RPC notifications must not emit a response payload.
    if method.startswith("notifications/"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "axion-store-mcp", "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            payload = _execute_tool(db_path, str(tool_name), dict(arguments))
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        except Exception as exc:
            error_payload = {
                "operation": "tools/call",
                "tool": str(tool_name),
                "error": f"{type(exc).__name__}: {exc}",
            }
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(error_payload)}],
                    "isError": True,
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                "isError": False,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }

def serve_stdio(db_path: Path) -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue
        response = handle_rpc_request(db_path, msg)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
