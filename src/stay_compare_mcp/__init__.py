"""Compare fictional or user-supplied quotes locally. No network access."""
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

CURRENCIES = ["AUD", "CAD", "CHF", "CZK", "EUR", "GBP", "PLN", "USD"]
PRICE = {"type": "number", "minimum": 0, "maximum": 1000000000, "multipleOf": 0.01}
ITEM = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "basis", "amount", "all_fees_known"],
    "properties": {
        "name": {"type": "string", "minLength": 1, "maxLength": 80},
        "basis": {"enum": ["stay", "night"]},
        "amount": PRICE,
        "extra_for_stay": PRICE,
        "all_fees_known": {"type": "boolean"},
    },
}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["arrival", "departure", "currency", "offers"],
    "properties": {
        "arrival": {"type": "string", "format": "date"},
        "departure": {"type": "string", "format": "date"},
        "currency": {"enum": CURRENCIES},
        "offers": {"type": "array", "minItems": 1, "maxItems": 50, "items": ITEM},
    },
}
TOOL = {
    "name": "compare_stays",
    "description": (
        "Compare quotes for the same dates, guests and currency. Amount covers the "
        "whole group per night or stay. Add only known mandatory extras once. "
        "Mark all_fees_known false if unsure. Never convert or mix currencies."
    ),
    "inputSchema": SCHEMA,
    "annotations": {"readOnlyHint": True, "openWorldHint": False},
}


def require(ok):
    if not ok:
        raise ValueError("Invalid quote data")


def day(value):
    require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value))
    return date.fromisoformat(value)


def cents(value):
    require(type(value) in (int, float, Decimal))
    v = Decimal(str(value))
    require(v.is_finite() and 0 <= v <= 10**9 and v.as_tuple().exponent >= -2)
    return int(v * 100)


def money(n):
    return f"{n // 100}.{n % 100:02d}"


def compare_stays(data):
    require(type(data) is dict and data.keys() == set(SCHEMA["required"]))
    require(data["currency"] in CURRENCIES)
    nights = (day(data["departure"]) - day(data["arrival"])).days
    quotes = data["offers"]
    require(nights > 0 and type(quotes) is list and 1 <= len(quotes) <= 50)
    rows = []
    seen = set()
    for q in quotes:
        require(type(q) is dict and set(ITEM["required"]) <= q.keys() <= ITEM["properties"].keys())
        name = q["name"]
        require(type(name) is str and name.isprintable() and 1 <= len(name) <= 80)
        require(name.strip() == name and name not in seen)
        seen.add(name)
        require(q["basis"] in ("night", "stay") and type(q["all_fees_known"]) is bool)
        factor = nights if q["basis"] == "night" else 1
        total = cents(q["amount"]) * factor + cents(q.get("extra_for_stay", 0))
        mean = (2 * total + nights) // (2 * nights)
        rows.append((not q["all_fees_known"], total, {
            "name": name, "total": money(total), "night_mean": money(mean),
            "complete": q["all_fees_known"],
        }))
    rows.sort(key=lambda entry: entry[:2])
    return {"currency": data["currency"], "nights": nights, "offers": [r[2] for r in rows]}


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result))
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_float=Decimal)


def dispatch(req):
    reply = {"jsonrpc": "2.0", "id": None}

    def error(code, message):
        return {**reply, "error": {"code": code, "message": message}}

    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
        return error(-32600, "Invalid request")
    if "id" not in req:
        return None
    if type(req["id"]) not in (int, str):
        return error(-32600, "Invalid id")
    reply["id"] = req["id"]
    method, params = req["method"], req.get("params", {})
    if not isinstance(params, dict):
        return error(-32602, "Invalid params")
    if method == "initialize":
        requested = params.get("protocolVersion")
        supported = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
        result = {
            "protocolVersion": requested if requested in supported else supported[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "stay-compare-mcp", "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        if params.get("name") != TOOL["name"]:
            return error(-32602, "Unknown tool")
        try:
            text = json.dumps(compare_stays(params.get("arguments")))
            failed = False
        except (ValueError, ArithmeticError, TypeError):
            text = "Check dates, labels, fields, currency, fees and two-decimal precision."
            failed = True
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        return error(-32601, "Method not found")
    return {**reply, "result": result}


def main():
    if sys.argv[1:] == ["--stdio"]:
        for line in sys.stdin.buffer:
            try:
                reply = dispatch(decode(line))
            except (ValueError, ArithmeticError, RecursionError):
                reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            if reply is not None:
                print(json.dumps(reply), flush=True)
        return
    try:
        require(len(sys.argv) == 2)
        result = compare_stays(decode(Path(sys.argv[1]).read_bytes()))
    except (OSError, ValueError, TypeError, ArithmeticError, RecursionError):
        print("Usage: stay-compare quotes.json | --stdio. Check fields, dates and amounts.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.exit(main())
