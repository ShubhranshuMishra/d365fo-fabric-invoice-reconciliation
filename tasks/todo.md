# Verification checklist

1. Capture the two snapshots in samples/ and assert monetary and failure outcomes in tests/test_demo.py. Run unittest discovery.
2. Implement the demo and validate next links, metadata and boundaries in the connector. Re-run the suite including injected page failure.
3. Build the Fabric notebook and SQL transformation after the contract stabilizes. Compare Spark and Python results for both snapshots.
4. Add report measures and deployment notes. Check links, secrets and git diff. Verify the public main tree against the tested copy.
