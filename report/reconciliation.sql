-- Run in the Lakehouse SQL analytics endpoint after the table appears.
SELECT batch, currency, COUNT(*) AS invoice_groups,
       SUM(CASE WHEN status <> 'balanced' THEN 1 ELSE 0 END) AS exceptions,
       SUM(CASE WHEN variance IS NULL THEN 1 ELSE 0 END) AS incomplete,
       SUM(variance) AS signed_variance,
       SUM(ABS(variance)) AS absolute_variance
FROM dbo.invoice_reconciliation
GROUP BY batch, currency;

SELECT company, invoice, currency, header_net, line_net, variance, status, details_json
FROM dbo.invoice_reconciliation
WHERE status <> 'balanced'
ORDER BY company, invoice, currency;
