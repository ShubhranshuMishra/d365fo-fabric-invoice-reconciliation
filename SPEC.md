# Dynamics 365 F&O invoice reconciliation in Microsoft Fabric

## Objective
Give a finance analyst at a fictional automotive parts distributor a daily list of posted invoices whose net line amounts disagree with the posted header. Demonstrate how errors can cancel at group level. Use synthetic data throughout the portfolio demo.

## Interview demonstration
Two companies reuse invoice number INV-1042. Both invoices are in EUR. The test data excludes taxes, freight and header discounts. Variance equals signed line total minus header net amount.

| Legal entity | Header | Lines | Variance | Investigation |
| --- | ---: | ---: | ---: | --- |
| DE01 | 1,200 | 1,100 | −100 | Missing brake pad line |
| NL01 | 800 | 900 | +100 | Extra filter line with a distinct ID |
| Group | 2,000 | 2,000 | 0 | Two exceptions, €200 absolute variance |

Show each source line and its batch. The discrepancy alone cannot establish its cause. A corrected snapshot adds the missing line and removes the extra line. Both invoices then reconcile.

## Data flow
1. Read posted invoice headers and lines through public F&O OData collections. Use a configurable mapping checked against /data/$metadata. Confirm entity keys, company access and comparable signed amounts. Document Entra app authentication and read-only F&O permissions. Use paged JSON fixtures offline.
2. Keep raw pages in Fabric Lakehouse Files by run. Follow same-origin continuation links and fail incomplete runs. Use bounded full snapshots of the demonstration period. A partial response must never imply deletion.
3. In a PySpark notebook, normalize amounts to fixed-point decimals and write Delta tables. Preserve company plus the full configured source key. Remove exact duplicates and reject contradictory records. Publish results only after both inputs pass validation.
4. Compare matching headers and lines by company, invoice key and currency. Flag missing counterparts. Expose one row per invoice plus line detail for a Power BI exception report. Separate currencies and never add unlike amounts.

## Proposed repository
- demo.py and samples/ for a Python standard-library replay
- fabric/ for the OData ingestion and reconciliation notebooks
- report/ for measures, relationships and the drill-through layout
- tests/ for offline fixtures and assertions
- README.md for setup, field mapping, permissions and interview walkthrough

## Commands and conventions
Run from the repository root with Python 3.10 or later after implementation.

```sh
python3 demo.py
python3 -m unittest discover -s tests -v
git diff --check
```

Use snake_case names and explicit keys. For example, compute the exception metric before aggregating by company.

```sql
SELECT company, currency, SUM(ABS(variance)) AS absolute_variance
FROM invoice_reconciliation
GROUP BY company, currency;
```

## Acceptance tests
- The opening snapshot shows two exceptions, €0 signed variance and €200 absolute variance. The corrected snapshot shows none.
- Repeating a page or rerunning a completed batch leaves results unchanged. A failed second page preserves the last published results.
- Test identical invoice numbers across companies, credit notes, different currencies, orphan lines and missing headers. Never label an incomplete invoice as balanced.
- Document a separate Fabric smoke test comparing the same fixtures to the Python output. Record live validation separately from local checks.

## Boundaries
Always use fictional examples and keep credentials outside source control. Ask before public publication, creating paid resources or connecting to a tenant. Never publish customer exports or claim a client deployment. Direct Link to Fabric, incremental CSV transport and production-scale change tracking are outside this OData demonstration.

## References
- [F&O OData and cross-company access](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/data-entities/odata)
- [Fabric Lakehouse Delta tables](https://learn.microsoft.com/en-us/fabric/data-engineering/lakehouse-and-delta-tables)
