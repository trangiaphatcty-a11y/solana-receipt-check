import copy
import json
from pathlib import Path
import tempfile
import unittest

from receipt_check import load_json, reconcile_batch, units, verify_receipt

ROOT = Path(__file__).parent


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.invoice = load_json(ROOT / "fixtures/invoice.json")
        self.capture = load_json(ROOT / "fixtures/paid.json")
        self.meta = self.capture["response"]["result"]["meta"]

    def check(self, status="invalid"):
        result = verify_receipt(self.invoice, self.capture, [])
        self.assertEqual(result["status"], {"verified":"MATCH", "not_paid":"NO_MATCH", "invalid":"INVALID"}[status], result)
        return result

    def test_valid_exact_receipt(self):
        self.assertEqual(self.check("verified")["received_base_units"], "1250000")

    def test_overpayment(self):
        self.invoice["amount_decimal"] = "1"
        self.check("verified")

    def test_underpayment(self):
        self.invoice["amount_decimal"] = "1.250001"
        self.check("not_paid")

    def test_wrong_mint(self):
        self.invoice["mint"] = "11111111111111111111111111111111"
        self.check("not_paid")

    def test_wrong_owner(self):
        self.invoice["recipient"] = "11111111111111111111111111111111"
        self.check("not_paid")

    def test_invalid_amounts(self):
        for amount in ("-1", "0", "1e2", "NaN", "Infinity", "-Infinity", " 1", "01", 1.25, "1.0000001"):
            with self.subTest(amount=amount):
                self.invoice["amount_decimal"] = amount
                self.check()

    def test_exact_large_amount_uses_integers(self):
        self.assertEqual(units("18446744073709.551615", 6), 18446744073709551615)
        with self.assertRaises(ValueError):
            units("18446744073709.551616", 6)

    def test_malformed_metadata(self):
        for field in ("owner", "mint", "programId", "uiTokenAmount"):
            with self.subTest(field=field):
                capture = copy.deepcopy(self.capture)
                del capture["response"]["result"]["meta"]["postTokenBalances"][0][field]
                self.assertEqual(verify_receipt(self.invoice, capture, [])["status"], "INVALID")

    def test_invalid_base_units(self):
        for value in ("-1", "1.0", "01", 123, "18446744073709551616"):
            with self.subTest(value=value):
                self.meta["postTokenBalances"][0]["uiTokenAmount"]["amount"] = value
                self.check()

    def test_decimals_mismatch(self):
        self.invoice["decimals"] = 5
        self.check()

    def test_metadata_changed(self):
        self.meta["postTokenBalances"][0]["owner"] = "11111111111111111111111111111111"
        self.check()

    def test_failed_transaction(self):
        self.meta["err"] = {"InstructionError": [0, "InvalidArgument"]}
        self.check("not_paid")

    def test_missing_err_is_invalid(self):
        del self.meta["err"]
        self.check()

    def test_wrong_transaction_signature(self):
        self.capture["response"]["result"]["transaction"]["signatures"] = ["1" * 64]
        self.check()

    def test_missing_transaction(self):
        self.capture["response"]["result"] = None
        self.check("not_paid")

    def test_missing_result(self):
        del self.capture["response"]["result"]
        self.check()

    def test_finalized_required(self):
        self.capture["request"]["params"][1]["commitment"] = "confirmed"
        self.check()

    def test_reference_flags_and_presence(self):
        key = self.capture["response"]["result"]["transaction"]["message"]["accountKeys"][2]
        for field in ("signer", "writable"):
            key[field] = True
            self.check()
            key[field] = False
        self.invoice["reference"] = "11111111111111111111111111111111"
        self.check()

    def test_negative_net_receipt(self):
        self.meta["postTokenBalances"][0]["uiTokenAmount"]["amount"] = "0"
        self.check("not_paid")

    def test_duplicate_balance_index(self):
        self.meta["preTokenBalances"].append(copy.deepcopy(self.meta["preTokenBalances"][0]))
        self.check()

    def test_closed_or_created_account_unsupported(self):
        self.meta["preTokenBalances"] = []
        self.check()

    def test_ledger_reuse_rejected(self):
        ledger = [{"invoice_id": "older", "signature": self.invoice["signature"]}]
        self.assertEqual(verify_receipt(self.invoice, self.capture, ledger)["status"], "INVALID")
        self.assertEqual(verify_receipt(self.invoice, self.capture)["status"], "INVALID")

    def test_duplicate_batch_rejects_both(self):
        row = {"invoice": self.invoice, "capture": self.capture}
        other = copy.deepcopy(row)
        other["invoice"]["invoice_id"] = "another-invoice"
        self.assertEqual([r["status"] for r in reconcile_batch([row, other], [])],
                         ["INVALID", "INVALID"])

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text('{"amount":"1","amount":"2"}')
            with self.assertRaises(ValueError):
                load_json(path)

    def test_unparsed_key_is_invalid(self):
        self.capture["response"]["result"]["transaction"]["message"]["accountKeys"] = ["1" * 32]
        self.check()

    def test_nonfinite_json_constants_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            for value in ("NaN", "Infinity", "-Infinity"):
                path.write_text('{"unused":' + value + '}')
                with self.assertRaises(ValueError):
                    load_json(path)


if __name__ == "__main__":
    unittest.main()
