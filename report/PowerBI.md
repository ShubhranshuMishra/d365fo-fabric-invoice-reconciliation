# Power BI exception report

Connect Power BI Desktop to the Lakehouse SQL analytics endpoint in Import mode. Load dbo.invoice_reconciliation as **Invoices**. Keep invoice_key as text and amounts as fixed decimal. Disable implicit sums on money columns to avoid misleading cross-currency totals.

## Line detail

Create a blank Power Query named **Lines** and paste this M query in Advanced Editor.

```powerquery
let
    Source = Table.SelectColumns(Invoices, {"invoice_key","batch","details_json"}),
    Present = Table.SelectRows(Source, each [details_json] <> null),
    Parsed = Table.TransformColumns(Present, {{"details_json", Json.Document}}),
    Rows = Table.ExpandListColumn(Parsed, "details_json"),
    Items = Table.ExpandRecordColumn(Rows, "details_json", {"line","item","amount"}),
    Typed = Table.TransformColumnTypes(Items, {{"amount", Currency.Type}})
in
    Typed
```

Connect Invoices[invoice_key] on the one side to Lines[invoice_key] on the many side. Use single-direction filtering. Only one snapshot is published at a time. Refresh after the notebook finishes and before the next overwrite.

## Measures

Create each measure separately in Invoices.

```dax
Exceptions =
COALESCE(COUNTROWS(FILTER(Invoices, Invoices[status] <> "balanced")), 0)

Incomplete =
COALESCE(COUNTROWS(FILTER(Invoices, ISBLANK(Invoices[variance]))), 0)

Signed Variance =
IF(HASONEVALUE(Invoices[currency]), SUM(Invoices[variance]))

Absolute Variance =
IF(HASONEVALUE(Invoices[currency]), SUMX(Invoices, ABS(Invoices[variance])))
```

## Two-page layout

1. **Daily controls** — Add a single-select currency slicer, company slicer, four measure cards and a matrix by company and invoice. Include status, invoice_key and the two variance measures. Highlight missing records separately. Monetary measures exclude incomplete pairs and remain blank across multiple currencies.
2. **Trace invoice** — Add Invoices[invoice_key] as the drill-through field. Show company, invoice, currency, batch, status and a table of Lines[line], Lines[item] and Lines[amount]. For missing lines the detail table is empty. Keep the header and status visible.

With opening data and EUR selected, expect 2 exceptions, 0 incomplete, 0 signed and 200 absolute. Select NL01 to see +100 and drill through to the alternator and filter. Repeat after correction and refresh. Both variances should be zero. Confirm the results with [the SQL checks](reconciliation.sql).
