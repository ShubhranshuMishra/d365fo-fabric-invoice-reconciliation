# Dynamics 365 F&O invoice reconciliation in Microsoft Fabric

**Can a €2,000 invoice total be right while both companies are wrong?** A fictional automotive parts distributor posts invoice INV-1042 in two legal entities. A missing brake pad line and an extra oil filter cancel out at group level.

| Opening snapshot | Header net | Line net | Lines minus header |
| --- | ---: | ---: | ---: |
| DE01 · INV-1042 | €1,200 | €1,100 | −€100 |
| NL01 · INV-1042 | €800 | €900 | +€100 |
| **Total** | **€2,000** | **€2,000** | **€0** |

The control flags **two exceptions and €200 in absolute variance**. A second snapshot adds the missing line and removes the extra line. Both invoices then balance. All examples use synthetic data.

## Run the demo in a minute

Use Python 3.9 or later. The offline demo needs no packages, tenant or credentials.

```sh
git clone https://github.com/ShubhranshuMishra/d365fo-fabric-invoice-reconciliation.git
cd d365fo-fabric-invoice-reconciliation
python3 demo.py
python3 -m unittest discover -s tests -v
```

Look for these summary lines among the invoice details.

```text
EUR | exceptions 2 | signed 0.00 | absolute 200.00
EUR | exceptions 0 | signed 0.00 | absolute 0.00
```

## From posted invoices to a finance report

```mermaid
flowchart LR
  A[F&O OData] --> B[Fabric notebook]
  S[Synthetic pages] --> B
  B --> C[Bronze JSON by run]
  C --> D[Silver Delta headers and lines]
  D --> E[Gold invoice reconciliation]
  E --> F[SQL endpoint and Power BI]
```

- **Extract** — [The connector](fabric/source.py) authenticates via Microsoft Entra, checks entity keys and fields, applies a posting date range and follows same-origin continuation links. It archives each page. An HTTP failure stops the run before publication.
- **Reconcile** — [PySpark](fabric/transform.py) groups signed net lines by company, full invoice identity and currency. A full outer join preserves missing headers and missing lines. The variance is null for incomplete pairs. Credit notes keep their sign. Exact duplicates collapse and conflicting keys fail validation.
- **Publish** — [The notebook](fabric/reconcile.ipynb) writes run-specific silver tables and replaces one Delta report table in a single transaction. Line detail travels with its invoice as JSON. Repeating an extract changes its audit ID without doubling reported amounts. Use a single writer.
- **Investigate** — Use [SQL control queries](report/reconciliation.sql) and the [Power BI guide](report/PowerBI.md) for measures and drill-through. The guide includes M and DAX. There is no binary Power BI file.

## Fabric walkthrough

1. In a separate test workspace, attach a default Lakehouse to a PySpark notebook. Copy demo.py, samples/ and fabric/ under Files/invoice_demo in that Lakehouse. Import [reconcile.ipynb](fabric/reconcile.ipynb) into the workspace and select the attached Lakehouse. The notebook uses the default Lakehouse mount.
2. Run all cells with MODE set to opening. Inspect Files/invoice_runs under the unique batch ID. Query invoice_reconciliation after the SQL endpoint synchronizes. Expect the two opening rows above.
3. Set MODE to an unknown fixture name. Confirm the read fails and the published batch stays unchanged. Use corrected for the next run. Both rows should now be balanced. Repeating corrected must still produce only two rows.
4. To orchestrate, configure a Fabric pipeline Notebook activity for this notebook with the proper workspace identity and Lakehouse. Keep overlapping runs disabled. Schedule only after verifying the data scope. Refresh the Power BI semantic model after success.

## Connect an authorized F&O sandbox

The supplied [mapping](fabric/mapping.json) uses **fictional entity and field names**. Prepare a private working copy. A live run overwrites the full reporting table for the configured scope. Use a separate Lakehouse for each environment.

1. With the F&O administrator, identify public posted invoice header and line collections under /data/$metadata. Select comparable net amounts excluding tax, freight and discounts in the same currency. Validate date cutoffs and the handling of credit notes with finance.
2. Register an Entra application and associate its client ID with a dedicated F&O user under System administration → Setup → Microsoft Entra applications. Grant read access only to required entities and legal entities. Cross-company reads use that user's authorized scope.
3. Store the client secret in Azure Key Vault. Grant the notebook execution identity secret read access. Configure the notebook's base HTTPS environment origin, tenant GUID, client ID, vault URL, secret name, inclusive start and exclusive end. The connector targets public-cloud operations.dynamics.com hosts. Never paste secrets into notebook cells.
4. Replace both mappings using metadata. Map every source key. Put shared invoice components in the same order on both sides and line-specific components in line. The adapter expects direct properties, Edm.Date posting dates, string company, currency and item codes, and amounts fitting decimal(18,2). Adapt other types explicitly before running. Validate the business meaning of each field separately.
5. Set MODE to live only after validating the mapping. Check the first short, closed period against independent F&O totals per company and currency. Restrict access to raw pages, apply a retention policy and keep customer data outside Git.

### Operational limits

This is a bounded full snapshot of one reporting period. Both extracts must fit driver memory and each collection has a 1,000-page guard. A live OData read across two collections does not guarantee a common point in time. Use a stable posting window and independent completeness checks. An HTTP 200 response with silently missing records cannot be detected from pagination alone. Treat an absent line as an exception until verified. A failed run may leave partial audit files. Retry with a new run ID after resolving the error. For large historical loads use a bulk export approach.

## Verification

The standard library suite covers both snapshots, duplicate handling, credit notes, mixed currencies, incomplete pairs, metadata, pagination and simulated request failures. Two optional checks require Java 17 and PySpark 3.5.5. The Delta check also needs local paths to Delta Spark 3.3.2 for Scala 2.12 and delta-storage 3.3.2.

```sh
python3 tests/spark_check.py
export DELTA_JARS="/absolute/path/delta-spark_2.12-3.3.2.jar,/absolute/path/delta-storage-3.3.2.jar"
python3 tests/delta_check.py
```

The Spark check compares the transformation to the Python reference. The Delta check runs notebook cells in a temporary local warehouse. Live F&O, OneLake permissions and Power BI refresh require separate tenant testing.

## Interview walkthrough

Start with the apparently balanced total. Show why joining on invoice number alone mixes companies. Open the line detail for NL01 and explain how a distinct line ID survives deduplication. Reconcile the corrected snapshot, then explain why a failed page must never trigger deletion. A variance identifies what to investigate. The source documents establish the cause.

The companion [Dataverse Synapse project](https://github.com/ShubhranshuMishra/dataverse-synapse-incremental) demonstrates incremental CSV changes and versioned deletes.

## Microsoft references

[OData entity discovery and cross-company queries](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/data-entities/odata) · [F&O service authentication](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/data-entities/services-home-page) · [Fabric credentials](https://learn.microsoft.com/en-us/fabric/data-engineering/notebookutils/notebookutils-credentials) · [Lakehouse and Delta tables](https://learn.microsoft.com/en-us/fabric/data-engineering/lakehouse-and-delta-tables)
