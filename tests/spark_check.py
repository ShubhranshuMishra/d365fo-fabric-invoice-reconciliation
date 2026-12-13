"""Run from the repository root with PySpark on PYTHONPATH."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyspark.sql import SparkSession
from demo import fixtures, snapshot, reconcile
from fabric.transform import build

spark = SparkSession.builder.master('local[2]').appName('invoice-check').config(
    'spark.sql.shuffle.partitions', '2').config('spark.ui.enabled', 'false').getOrCreate()
try:
    cases = {name: snapshot(data) for name, data in fixtures().items()}
    headers, lines = cases['opening']
    cases['missing'] = (headers[:1], lines[1:])
    cases['credit'] = ([dict(headers[0], amount='-2.51')], [dict(lines[0], amount='-2.51')])
    for name, (h, l) in cases.items():
        expected = reconcile(h, l)
        _, _, frame = build(spark, name, h, l + l)
        actual = frame.orderBy('company', 'invoice', 'currency').collect()
        assert len(actual) == len(expected)
        for ref, row in zip(expected, actual):
            for field in set(ref) - {'details'}:
                assert row[field] == ref[field], (field, row, ref)
            assert row.batch == name and len(row.details or []) == len(ref['details'])
        print('PASS', name)
finally:
    spark.stop()
