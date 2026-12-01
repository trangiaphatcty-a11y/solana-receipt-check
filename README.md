# Solana Receipt Check — offline net receipt prototype

Original dependency-free Python prototype by **trangiaphatcty-a11y**. MIT licensed.
No RPC calls, wallet connection, signing, transfers, keys, or network access. Python 3.10+.
This is portfolio preparation, not a deployed payment service or awarded grant.

## Tiếng Việt

Công cụ đối soát hóa đơn USDC/SPL-token từ **bản JSON lưu sẵn**. Chỉ tính chênh lệch
số dư token theo đúng `owner` và `mint`, bằng số nguyên đơn vị nhỏ nhất. Không dùng
`uiAmount` hay phép tính float. `amount_decimal` bắt buộc là chuỗi, `decimals` là
số nguyên khai báo độc lập; prototype không tự xác nhận mint là USDC thật.

Đây là **prototype net receipt**, cần kiểm toán độc lập trước khi dùng thật.
`MATCH` chỉ có nghĩa dữ liệu đầu vào thỏa kiểm tra cục bộ: không chứng minh dữ
liệu RPC thật, giao dịch hợp lệ theo chữ ký mật mã, hay trạng thái finalized thật.
Metadata request phải ghi `finalized`; phản hồi `getTransaction` không tự cung cấp
bằng chứng commitment. Không dùng kết quả này để tự giao hàng/ghi có tài khoản.

Chạy ví dụ hoàn toàn offline trong PowerShell:

```powershell
Set-Location 'G:\Codex\Com\bounty-work\solana-receipt-check'
python -m unittest -v
python receipt_check.py --invoice fixtures/invoice.json --capture fixtures/paid.json --ledger fixtures/empty-ledger.json
python receipt_check.py --batch fixtures/duplicate-batch.json --ledger fixtures/empty-ledger.json
```

Lệnh cuối cố ý trả `INVALID` cho cả hai hóa đơn và exit code 1 vì dùng lại signature.
Tất cả địa chỉ/signature trong fixtures là **dữ liệu tổng hợp**, không phải ví riêng
hay giao dịch đã xảy ra. Không gửi tiền đến các địa chỉ này.

## English: input and output

Invoice fields: `invoice_id`, `recipient` (token owner, not token-account address),
`amount_decimal` string, `mint`, `decimals`, `signature`, optional `reference`.
`--capture` consumes `{ "request": <saved getTransaction request>, "response":
<saved JSON-RPC response> }`. Request must specify `encoding: jsonParsed`,
`commitment: finalized`, and `maxSupportedTransactionVersion: 0`.

`--ledger` is mandatory, read-only JSON list of previously allocated
`{"invoice_id":"...","signature":"..."}` records. Any reuse is rejected, including
rechecking the same invoice. An empty ledger is suitable only for isolated demos.
`--batch` accepts a list of `{invoice,capture}` objects and rejects **all** records
sharing an invoice ID or signature before allocating anything. The program never
updates the ledger. An integrating application must atomically enforce uniqueness
and preserve a complete, trusted ledger across runs; omission/tampering can defeat
cross-run duplicate detection. Do not run concurrent production allocation with it.

Output is JSON: `MATCH`, `NO_MATCH`, or `INVALID`, with a reason. Expected and
received base-unit amounts are JSON strings. Overpayments are accepted; a zero,
negative, or insufficient net increase is `NO_MATCH`. Exit 0: all MATCH; exit 1:
not paid/invalid receipt; exit 2: invalid CLI file/envelope. Argparse usage errors
use its standard text error/exit 2. No files are modified by the CLI.

## Conservative scope and limitations

- Supports parsed legacy/v0 transaction shapes and classic SPL Token balances only.
  Token-2022, missing owner/program metadata, newly created/closed token accounts,
  changed account owner/mint/decimals, malformed or duplicate JSON keys are rejected.
- Validates signature **identifier equality and base58 length**, not cryptography.
- Requires explicit `meta.err: null`, matching pre/post balance-index sets, and
  sums the recipient owner's net increase across token accounts for that mint.
- Optional reference must occur as a readonly, nonsigner message account key.
  It is **not** checked for inclusion in a payment instruction.
- This does **not** implement Solana Pay `validateTransfer` semantics, ATA checks,
  sender identity, instruction/program execution validation, time windows, invoice
  authenticity, trusted mint decimals, RPC authentication, fork/finality proof, or
  persistent/concurrent ledger integrity. Net receipt may arise from unrelated
  instructions; reference presence does not prove invoice causation.
- Future work: fresh reference uniqueness, invoice time bounds, independently reviewed Solana Pay SDK validation, authenticated
  finalized RPC collection with saved provenance, real devnet integration tests,
  atomic storage, and explicit Token-2022/account-lifecycle handling.

## References

- [Official getTransaction RPC documentation](https://solana.com/developers/docs/rpc/http/gettransaction)
- [Official RPC JSON structures](https://solana.com/developers/docs/rpc/json-structures)

Consulted 2026-12-01. No third-party source code was copied or executed.
