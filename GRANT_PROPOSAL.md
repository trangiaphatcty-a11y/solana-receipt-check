# Draft: Solana Receipt Check

Status: technical application draft, not submitted, approved or funded.

Applicant account: https://github.com/trangiaphatcty-a11y

Proposed route: Solana Foundation Vietnam Grants, subject to the applicant personally confirming the program's regional and individual eligibility. The draft makes no claim about citizenship, residence, legal name, company registration or prior employment. Contact and eligibility attestations must be supplied by the account owner through the official application.

## Request

Request **2,000 USDG** for four weeks of work starting only after written approval and agreed milestones. The program currently advertises a 25% initial tranche after approval; final contracting and payment terms control. No grant has been awarded. Do not submit the same costs to another funder without disclosure and agreement.

Official program: https://superteam.fun/earn/grants/solana-foundation-vietnam-grants

## Problem and public benefit

Small merchants and independent service providers often reconcile invoices in CSV files. They need an explainable way to check a purported USDC receipt against the intended recipient, token and amount, and to flag missing data, duplicate signatures and ambiguous records. A transaction link or a displayed UI amount alone is not sufficient evidence for invoice reconciliation.

Solana Pay already provides the payment-request standard and validation tools. This proposal adds a small merchant workflow around those existing tools: batch reconciliation, an explicit evidence trail, replay protection and Vietnamese documentation. It does not propose a new payment protocol or replace the official Solana Pay validator.

The intended public-good output is free, open-source software without custody, transaction signing, mandatory paid APIs, a subscription or a proprietary dataset. The first release targets developer-assisted merchant workflows, not unsupervised payment authorization.

## Current baseline

An original dependency-free Python prototype has been implemented in this repository and passed 26 local unit tests plus positive and duplicate-receipt CLI checks. It reads saved JSON-RPC evidence and compares integer token balance changes against an invoice. Its fixtures are synthetic. It is not a deployed payment service, has no claimed customers or measured adoption, and has not received an independent security audit.

The offline result means only that supplied evidence is consistent or inconsistent with the supplied invoice. Saved JSON does not prove RPC authenticity or chain finality. Reference-account presence alone is not full Solana Pay transfer-instruction validation. Those limitations are explicit rather than presented as completed functionality.

Pre-application prototype work is a self-funded readiness baseline; it is not represented as a reimbursable or completed grant milestone.

## Proposed delivery

1. A versioned invoice/evidence schema with explicit token mint, integer base units, recipient, signature, reference and time boundaries.
2. A read-only RPC adapter that requests finalized transactions, handles unavailable/pruned data and rate limits, and records the data source. It must never accept a private key or send a transaction.
3. An integration using the official Solana Pay validation implementation for supported transfer requests. Unsupported transaction formats fail closed instead of being guessed.
4. CSV import/export and a local SQLite reconciliation ledger that prevents the same receipt from being credited twice, including across separate runs.
5. Synthetic and public-consented fixtures, deterministic regression tests, a CI workflow, English/Vietnamese usage guides and an honest limitations document.

## Milestones and proposed budget

| Milestone | Timing after approval | Acceptance evidence | USDG |
|---|---|---|---:|
| 1. Specification and threat-model agreement | Week 1 | Published schemas; state machine; comparison with existing Solana Pay tooling; review of baseline and unsupported cases | 500 |
| 2. Read-only chain adapter and validation | Week 2 | RPC transport tests; official transfer-validator integration; wrong network/token/recipient/amount, failure, missing data and reference-binding cases rejected | 600 |
| 3. Merchant reconciliation workflow | Week 3 | CSV round trip; persistent duplicate protection across runs; deterministic machine-readable output; Vietnamese and English walkthroughs | 500 |
| 4. Independent reproduction and release | Week 4 | Public reproducible release, two external technical review invitations and a factual outcomes report; defects addressed; maintenance/hand-over notes | 400 |
| **Total requested** | | | **2,000** |

The fourth milestone measures actual review outcomes, including no response if that occurs; it does not claim reviewers or customers have already agreed to participate. Any requirement for completed external review before payment should be settled with the grant team before contracting.

The budget is a proposed engineering budget, not an invoice or a promise of personal income. No paid RPC, mainnet payment, wallet balance or user capital is required to produce the initial fixtures and software. Any later infrastructure expense requires an agreed grant budget and separate authorization.

## Verification and measures

- Every supported fixture must yield the same integer reconciliation result across repeated runs.
- Wrong mint, wrong owner, failed transactions, malformed amounts, mismatched signatures, absent required metadata and reused receipts must never yield a successful match.
- Batch replay across process restarts must not double-credit a receipt after the persistent-ledger milestone.
- The release must distinguish chain-observed evidence, synthetic fixtures and independent reproduction; no fabricated transaction volume or user numbers.
- No production-readiness claim until the documented trust model, transfer binding and security review requirements have actually been met.

## Maintenance and disclosure

Code is intended for release under MIT. AI assistance is used and disclosed; responsibility for review, submission and maintenance remains with the applicant. The applicant should confirm this working arrangement with the program because its public page does not publish an explicit AI-code policy.

Proposed maintenance: four weeks of bug fixes after the funded release, with any longer commitment agreed before acceptance. Credentials, wallet secrets and personal customer records must never enter the repository. Applications to alternative Solana public-goods funding routes must disclose this proposal and avoid duplicate funding.

## Technical references

- Solana RPC getTransaction: https://solana.com/developers/docs/rpc/http/gettransaction
- Token balance structures: https://solana.com/developers/docs/rpc/json-structures
- Solana Pay specification: https://docs.solanapay.com/spec
- Solana Pay merchant integration: https://docs.solanapay.com/core/transfer-request/merchant-integration
