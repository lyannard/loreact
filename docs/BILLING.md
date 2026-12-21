# Phase 5 billing

The local preview uses synthetic rupiah credits. No real payment, refund, email or tax document is issued. Use fictional details and a single browser tab.

## Walkthrough

1. As an administrator or finance reviewer, open **Billing**. Update **Billing details** with a sample recipient, email and address. Existing documents retain their original details. Older jobs without a saved recipient use the workspace name when first loaded.
2. Select **Add credits**, choose QRIS or bank transfer, enter Rp1.000 to Rp10.000.000 and review. This range and the 15-minute expiry are demonstration settings. No bank account, payment QR code or credentials are needed.
3. Select **Finish later** to leave the checkout pending. Return to **Payments** to resume. Failure, expiry and cancellation add nothing. Retry carries over the amount and method. Only **Simulate payment** posts credits and creates a receipt. The opening balance is a demo allocation.
4. Start processing a catalog. The full quote is reserved. **Reservations** links each hold to its job. An administrator can add credits from the import review without losing the mapping. Reconfirm the reservation after returning.
5. In **Results**, check the verified count and approve the charge. Unresolved and excluded records incur no fee. Open disputes prevent settlement. Unused credits return to the available balance. **View invoice** opens the charge breakdown.
6. Request a correction from the job results. An administrator or finance reviewer can resolve it with zero or more credits, capped by the remaining settled charge. Positive adjustments issue credit notes linked to the original invoice. Refunds return demo credits to the workspace.
7. Open any receipt, invoice or credit note to download an image-based A4 PDF. The corresponding HTML view exposes the document text. **Export activity** downloads a CSV of posted balance changes. Reservations reduce availability without changing the total balance.

## Worked example

Starting with Rp2.000.000, a successful Rp150.000 top-up gives Rp2.150.000. Reserving six records at Rp1.250 holds Rp7.500. Accepting five records costs Rp6.250 and frees Rp1.250. A Rp100 credit note leaves Rp6.150 net spend and Rp2.143.850 available if there are no other holds.

## Implementation boundary

The workspace preview persists the payment status, ledger entry and audit event in a single local command. Failed storage writes roll back. The local role filter is a UI behavior and cannot protect browser storage from someone with device access. Use synthetic data only.

The separate Phase 1 identity server does not supply billing services. The API adapter is tested with mock transport. Before live use, implement server-side role and tenant checks, server-owned pricing, checkout and status verification, event deduplication, transaction locking, balance reconciliation, invoice numbering and document retention. Replace simulation controls with provider checkout and server-confirmed status. Validate tax treatment and invoice requirements before issuing commercial documents. Keep payment authorization outside the model.
