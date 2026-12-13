"""Spark transformations shared by Fabric and the local integration check."""
from pyspark.sql import functions as F
from demo import KEY, clean


def build(spark, batch, headers, lines):
    schema = 'company string, invoice string, currency string, amount decimal(18,2)'
    h = spark.createDataFrame(clean(headers), schema)
    l = spark.createDataFrame(clean(lines, True), schema + ', line string, item string')
    grouped = l.groupBy(*KEY).agg(
        F.sum('amount').alias('line_net'),
        F.sort_array(F.collect_list(F.struct('line', 'item', 'amount'))).alias('details'))
    report = (h.withColumnRenamed('amount', 'header_net')
              .join(grouped, list(KEY), 'full')
              .withColumn('variance', F.col('line_net') - F.col('header_net'))
              .withColumn('status', F.when(F.col('header_net').isNull(), 'missing_header')
                          .when(F.col('line_net').isNull(), 'missing_lines')
                          .when(F.col('variance') != 0, 'mismatch').otherwise('balanced'))
              .withColumn('batch', F.lit(batch)))
    return h.withColumn('batch', F.lit(batch)), l.withColumn('batch', F.lit(batch)), report
