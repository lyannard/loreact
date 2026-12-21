# Phase 2 · Supplier document import

## Preview workflow

Use fictional records in a recent Chromium browser. Create or activate a rule, then choose Jobs → New job or Process catalog on the active rule. The interview attachment stays separate from processing a supplier catalog.

1. Choose a file, drop it on the target or use the sample catalog. Select one worksheet if the workbook has several. Check the first three records. Enter a job name and supplier and select the active rule.
2. Check the suggested columns against the first data value. Each source column can be used once. SKU, component name and all required rule fields need mappings. Remaining columns can be skipped. Reset suggestions to undo manual choices.
3. Check records. Duplicate SKUs, absent identifiers and ambiguous numbers block submission. Fix the file or the mapping. Missing required values, invalid business values and possible matches are held for a person. Open the full mapped preview before committing.
4. Review the IDR reservation. Only accepted records incur a fee. Changing the demo rate or returning to mapping requires fresh authorization. Close before submission to discard the current import.
5. Open Sources for the recorded mapping, Agent activity for execution details, Exceptions for manual decisions and Results for accepted rows. Inspect visible results to trace individual values. The demo retains mapped data in browser storage, never the source binary. Its capacity depends on browser quotas. Use a single tab.

## Supported inputs

| Format | Preview boundaries |
| --- | --- |
| CSV | UTF-8, up to 1 MiB. Comma, semicolon or tab. Quoted cells may span lines. Source references count logical records including the header. |
| XLSX | Up to 10 MiB. Standard ZIP32 workbook, up to five sheets, one table per populated visible sheet, 10,000 cells, 50 MiB declared expanded size. All visible sheets must be valid. Uses stored cell values. Format SKU columns as text to preserve leading zeroes. Export formulas as values and remove merged cells. |
| PDF | Up to 10 MiB and 30 pages. Selectable horizontal text, aligned columns, one row per line and repeated headers. No title rows, footers, scans, passwords or complex layouts. Extraction is positional and may be inaccurate. Verify the preview or export as CSV. |

Use 1–200 data rows per table, 2–50 uniquely named columns, up to 10,000 cells and values up to 500 characters. Supply plain decimal numbers with a period and no thousands separators, millimeters and IDR. No currency or unit conversion is performed. The preview suggests header matches through known English and Indonesian aliases. It does not infer unknown quantities. The bundled PDF.js 5.6.205 module and worker are loaded locally only when needed. Its Apache 2.0 license is in assets/pdf-license.txt.

## UX checks

The workflow separates structural errors from business exceptions. The file stays in memory during back navigation. The review step shows the maximum hold before explicit consent. The compact layout puts sample values beneath each select, keeps navigation visible and stacks row issues. Wide source tables scroll independently. The dialog owns its own header height so workspace header styles cannot clip it.

Run node tests/documents.test.cjs and the other tests listed in README.md. For synthetic browser checks use python preview.py --test on the disposable test origin. This clears test-origin preview data. Try /?w=390&files&processPdf&dark or /?w=320&files&processXlsx. The optional stop parameter accepts upload, xlsx, pdf, blocked, source, mapping, quote, job or sources. Browser fixtures contain two worksheets, a formula workbook, a two-page table and duplicate source identifiers. Automated Chromium runs passed at 320, 390, 768, 1024 and 1440 CSS pixels. These are viewport tests, not coverage of every physical device.

## Backend handoff

The local demo parses in the browser, previews rule outcomes and processes the confirmed rows synchronously. Real server storage, asynchronous workers and payments are separate. Do not send sensitive documents to the preview. The identity server alone cannot run these routes.

* documents.js reads the local file and maps the headers. import-job.js coordinates the dialog. demo-service.js runs the same evaluator during preview and submission. dashboard.js renders source mappings, worker progress and results.
* POST /api/v1/jobs/quote accepts multipart name, supplier, ruleId, file or sourceSample=true, mapping as JSON from canonical field keys to exact source headers, and optional sheet. Empty header means skipped. The server must validate the original file independently, enforce access and pin its digest, worksheet, mapping, rule version, user and price to an expiring quote. It must reject parser differences and unsupported inputs. Use isolated parsing and storage as described in engineering/09_DOCUMENTS.md.
* Expected quote fields are quoteId, estimatedRows, price and maxReservation in integer IDR, and ordered checks containing sku, sourceRef and errors for each input row. The UI checks row count, order and price multiplication. The server controls pricing. No client-supplied rate or parsed rows are posted.
* POST /api/v1/jobs accepts only quoteId. The client reuses one Idempotency-Key on retries of a displayed quote. Enforce one atomic reservation per quote and durable replay on the backend. Return id. Reconcile uncertain outcomes across reloads before commercial launch.
* API mode polls the workspace while an open job is Queued or Processing, backing off on failures. Return jobDetails with stage, processedRows, totalRows, source, sourceType, sheet, mapping, rows, logs and the pinned rule. Row evidence uses sourceRef plus fieldEvidence keyed by canonical name with column and value. Restrict results and exports on the server. Cancel and retry must respect the original reservation.

The preview is for synthetic fixtures only. Mock requests verify payloads, not an operating worker, tenant isolation or secure file scanning.
