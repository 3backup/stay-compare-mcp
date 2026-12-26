# Stay Compare MCP

Which quote costs less for the same stay? Two nights at 310.45 plus a one-time fee of 60 cost 680.90. A flat 690 costs more. A quote of 625 with missing taxes is listed separately at the end.

## Run locally

Use Python 3.10+ and a source checkout. No runtime dependencies. The program does not contact booking sites, collect offers or make reservations.

```sh
python3 src/stay_compare_mcp/__init__.py examples/stay.json
PYTHONPATH=src python3 -m unittest -v
```

Install the [wheel](https://github.com/3backup/stay-compare-mcp/releases/download/v0.1.0/stay_compare_mcp-0.1.0-py3-none-any.whl) in a virtual environment with pip. Run `stay-compare examples/stay.json`. Invalid input exits with code 2.

## Connect an MCP client

Use the installed command with stdio transport. Point to the full executable path if it is outside your client's PATH.

```json
{"mcpServers":{"stay-compare":{"command":"stay-compare","args":["--stdio"]}}}
```

The single tool is `compare_stays`. The client or model may retain input and output. Use anonymous labels.

## Quote rules

- Supply one currency per request, identical dates and the same party for every offer. Supported currencies are AUD, CAD, CHF, CZK, EUR, GBP, PLN and USD. Enter amounts in major units with up to two decimal places. Use unique, short offer names.
- Use `night` for one night for the entire party and `stay` for the whole trip. Include known mandatory extras once in `extra_for_stay` only if excluded from the base price. The average rounds half up.
- Set `all_fees_known` to false if details are missing. That total is partial. Verify final checkout prices and cancellation terms independently.
- There is no currency conversion. Per-offer currency fields are rejected, including the deliberate error in [stay-conflict.json](examples/stay-conflict.json). The program cannot detect incorrect labels or undisclosed charges.

[Sample request](examples/stay.json) · MIT
