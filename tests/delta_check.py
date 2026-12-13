"""Execute the notebook in an isolated local Spark warehouse with Delta jars."""
from pathlib import Path
import tempfile
import json
import os
from pyspark.sql import SparkSession

root = Path(__file__).resolve().parents[1]
jars = os.environ['DELTA_JARS']
notebook = json.loads((root / 'fabric/reconcile.ipynb').read_text())
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    spark = (SparkSession.builder.master('local[2]').config('spark.jars', jars)
             .config('spark.sql.extensions', 'io.delta.sql.DeltaSparkSessionExtension')
             .config('spark.sql.catalog.spark_catalog', 'org.apache.spark.sql.delta.catalog.DeltaCatalog')
             .config('spark.sql.shuffle.partitions', '2')
             .config('spark.databricks.delta.snapshotPartitions', '2')
             .config('spark.ui.enabled', 'false').getOrCreate())
    try:
        for mode, expected in [('opening', 2), ('invalid', 2), ('corrected', 0)]:
            ns = dict(spark=spark)
            for cell in notebook['cells']:
                if cell['cell_type'] != 'code':
                    continue
                try:
                    exec(''.join(cell['source']), ns)
                except KeyError as error:
                    if mode != 'invalid' or error.args != ('invalid',):
                        raise
                    break
                ns.update(MODE=mode, ROOT=root, LAKE=Path(tmp))
            else:
                assert mode != 'invalid'
            table = spark.table('invoice_reconciliation')
            assert table.filter("status <> 'balanced'").count() == expected
            assert table.count() == 2
            print('PASS Delta', mode)
    finally:
        spark.stop()
        os.chdir(root)
