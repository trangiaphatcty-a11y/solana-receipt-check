"""Offline net-token-receipt prototype; not Solana Pay validateTransfer."""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
U64_MAX = (1 << 64) - 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def base58(value, length):
    require(isinstance(value, str) and 1 <= len(value) <= 100, "invalid base58 value")
    number = 0
    for char in value:
        require(char in BASE58, "invalid base58 character")
        number = number * 58 + BASE58.index(char)
    size = (number.bit_length() + 7) // 8
    require(len(value) - len(value.lstrip("1")) + size == length,
            "invalid base58 decoded length")
    return value


def units(amount, decimals):
    require(type(decimals) is int and 0 <= decimals <= 18, "invalid declared decimals")
    require(isinstance(amount, str) and len(amount) <= 80
            and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", amount),
            "amount_decimal must be a positive plain decimal string")
    whole, _, fraction = amount.partition(".")
    require(len(fraction) <= decimals, "amount exceeds declared precision")
    value = int(whole) * 10 ** decimals + int(fraction.ljust(decimals, "0") or "0")
    require(0 < value <= U64_MAX, "amount outside positive u64 range")
    return value


def validate_invoice(invoice):
    require(isinstance(invoice, dict), "invoice must be an object")
    require(isinstance(invoice.get("invoice_id"), str)
            and 0 < len(invoice["invoice_id"]) <= 200, "invalid invoice_id")
    for name in ("recipient", "mint"):
        base58(invoice.get(name), 32)
    base58(invoice.get("signature"), 64)
    if invoice.get("reference") is not None:
        base58(invoice["reference"], 32)
    return units(invoice.get("amount_decimal"), invoice.get("decimals"))


def balances(entries, keys):
    require(isinstance(entries, list), "token balance metadata required")
    result = {}
    for row in entries:
        require(isinstance(row, dict), "invalid token balance row")
        index = row.get("accountIndex")
        require(type(index) is int and 0 <= index < len(keys)
                and index not in result, "invalid or duplicate accountIndex")
        owner, mint = base58(row.get("owner"), 32), base58(row.get("mint"), 32)
        require(row.get("programId") == TOKEN_PROGRAM, "unsupported token program")
        ui = row.get("uiTokenAmount")
        require(isinstance(ui, dict), "uiTokenAmount required")
        raw, decimals = ui.get("amount"), ui.get("decimals")
        require(isinstance(raw, str) and re.fullmatch(r"0|[1-9][0-9]*", raw)
                and len(raw) <= 20 and int(raw) <= U64_MAX, "invalid raw amount")
        require(type(decimals) is int and 0 <= decimals <= 18, "invalid decimals")
        result[index] = (owner, mint, decimals, int(raw))
    return result


def _verify_receipt(invoice, capture, ledger=None):
    """Check supplied evidence only; no RPC authenticity/finality proof is possible offline."""
    output = {"status": "invalid", "invoice_id": None,
              "reason": "invalid input", "validation": "offline_net_receipt_prototype"}
    try:
        expected = validate_invoice(invoice)
        output.update(invoice_id=invoice["invoice_id"], signature=invoice["signature"])
        require(isinstance(ledger, list), "complete ledger required (empty list for demo)")
        seen_ids, seen_signatures = set(), set()
        for record in ledger:
            require(isinstance(record, dict) and isinstance(record.get("invoice_id"), str),
                    "malformed ledger")
            signature = base58(record.get("signature"), 64)
            require(record["invoice_id"] not in seen_ids and signature not in seen_signatures,
                    "duplicate ledger records")
            seen_ids.add(record["invoice_id"])
            seen_signatures.add(signature)
        require(invoice["invoice_id"] not in seen_ids and invoice["signature"] not in seen_signatures,
                "invoice or signature already used")
        require(isinstance(capture, dict), "capture must be an object")
        request, response = capture.get("request"), capture.get("response")
        require(isinstance(request, dict) and isinstance(response, dict), "request/response required")
        require(request.get("jsonrpc") == response.get("jsonrpc") == "2.0"
                and "id" in request and request["id"] == response.get("id")
                and "error" not in response, "invalid JSON-RPC envelope")
        params = request.get("params")
        require(request.get("method") == "getTransaction" and isinstance(params, list)
                and len(params) == 2 and params[0] == invoice["signature"], "wrong RPC request")
        config = params[1]
        require(isinstance(config, dict) and config.get("commitment") == "finalized"
                and config.get("encoding") == "jsonParsed"
                and type(config.get("maxSupportedTransactionVersion")) is int
                and config["maxSupportedTransactionVersion"] == 0, "unsupported request configuration")
        require("result" in response, "missing RPC result")
        if response["result"] is None:
            output.update(status="not_paid", reason="transaction unavailable at requested commitment")
            return output
        result = response["result"]
        require(isinstance(result, dict) and (result.get("version") == "legacy"
                or type(result.get("version")) is int and result["version"] == 0),
                "unsupported transaction version")
        require(type(result.get("slot")) is int and result["slot"] >= 0, "invalid slot")
        transaction = result.get("transaction")
        require(isinstance(transaction, dict), "transaction required")
        signatures = transaction.get("signatures")
        require(isinstance(signatures, list) and signatures
                and signatures[0] == invoice["signature"]
                and all(isinstance(s, str) for s in signatures)
                and len(signatures) == len(set(signatures)), "transaction signature mismatch")
        for signature in signatures:
            base58(signature, 64)
        message = transaction.get("message")
        require(isinstance(message, dict), "parsed message required")
        keys = message.get("accountKeys")
        require(isinstance(keys, list) and keys, "parsed accountKeys required")
        addresses = []
        for key in keys:
            require(isinstance(key, dict) and type(key.get("signer")) is bool
                    and type(key.get("writable")) is bool, "parsed key flags required")
            addresses.append(base58(key.get("pubkey"), 32))
        require(len(addresses) == len(set(addresses)), "duplicate account keys")
        reference = invoice.get("reference")
        if reference is not None:
            require(reference in addresses, "reference missing from account keys")
            key = keys[addresses.index(reference)]
            require(key["signer"] is False and key["writable"] is False,
                    "reference must be readonly and nonsigner")
        meta = result.get("meta")
        require(isinstance(meta, dict) and "err" in meta, "explicit meta.err required")
        if meta["err"] is not None:
            output.update(status="not_paid", reason="transaction failed")
            return output
        pre, post = balances(meta.get("preTokenBalances"), keys), balances(meta.get("postTokenBalances"), keys)
        require(pre.keys() == post.keys(), "created/closed token accounts unsupported")
        delta = 0
        for index, before in pre.items():
            after = post[index]
            require(before[:3] == after[:3], "token metadata changed")
            if before[:2] == (invoice["recipient"], invoice["mint"]):
                require(before[2] == invoice["decimals"], "declared decimals mismatch")
                delta += after[3] - before[3]
        output.update(expected_base_units=str(expected), received_base_units=str(delta),
                      decimals=invoice["decimals"], slot=result["slot"],
                      status="verified" if delta >= expected else "not_paid",
                      reason="net receipt meets invoice" if delta >= expected else "insufficient net receipt")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        output.update(status="invalid", reason=str(error))
    return output


def verify_receipt(invoice, capture, ledger=None):
    output = _verify_receipt(invoice, capture, ledger)
    output["status"] = {"verified": "MATCH", "not_paid": "NO_MATCH", "invalid": "INVALID"}[output["status"]]
    return output


def reconcile_batch(rows, ledger):
    require(isinstance(rows, list) and all(isinstance(r, dict)
            and isinstance(r.get("invoice"), dict) for r in rows), "malformed batch")
    for row in rows:
        validate_invoice(row["invoice"])
    ids = Counter(r["invoice"]["invoice_id"] for r in rows)
    sigs = Counter(r["invoice"]["signature"] for r in rows)
    outputs = []
    for row in rows:
        invoice = row["invoice"]
        if ids[invoice["invoice_id"]] > 1 or sigs[invoice["signature"]] > 1:
            outputs.append({"status": "INVALID", "invoice_id": invoice["invoice_id"],
                            "reason": "duplicate invoice or reused signature in batch"})
        else:
            outputs.append(verify_receipt(invoice, row.get("capture"), ledger))
    return outputs


def load_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                      parse_float=Decimal, parse_constant=lambda value: require(False, "nonfinite JSON number"),
                      object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--invoice", help="invoice JSON; requires --capture")
    group.add_argument("--batch", help="JSON list of {invoice,capture} objects")
    parser.add_argument("--capture", help="saved {request,response} JSON")
    parser.add_argument("--ledger", required=True, help="read-only complete prior receipt ledger JSON")
    args = parser.parse_args()
    try:
        ledger = load_json(args.ledger)
        if args.batch:
            outputs = reconcile_batch(load_json(args.batch), ledger)
        else:
            require(args.capture is not None, "--capture required")
            outputs = [verify_receipt(load_json(args.invoice), load_json(args.capture), ledger)]
        print(json.dumps(outputs, ensure_ascii=True))
        return 0 if outputs and all(r["status"] == "MATCH" for r in outputs) else 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(json.dumps({"status": "INVALID", "reason": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
