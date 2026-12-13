import unittest
from fabric.source import validate, project, query, extract

ENTITY = dict(collection='Invoices', date='Posted', invoice=['Number'],
              fields={'company':'Company','currency':'Currency','amount':'Net'})
XML = """<Schema><EntityContainer><EntitySet Name="Invoices" EntityType="Model.Invoice"/>
</EntityContainer><EntityType Name="Invoice"><Key><PropertyRef Name="Company"/>
<PropertyRef Name="Number"/></Key><Property Name="Company"/><Property Name="Number"/>
<Property Name="Currency"/><Property Name="Net"/><Property Name="Posted" Type="Edm.Date"/>
</EntityType></Schema>"""


class SourceTests(unittest.TestCase):
    def test_metadata(self):
        validate(XML, ENTITY)
        for bad in [dict(ENTITY, invoice=['Currency']), dict(ENTITY, date='Unknown')]:
            with self.assertRaises(ValueError):
                validate(XML, bad)

    def test_bounded_query(self):
        from urllib.parse import unquote_plus
        url = unquote_plus(query('https://erp.invalid', ENTITY, '2026-04-01', '2026-05-01'))
        self.assertIn('Posted ge 2026-04-01 and Posted lt 2026-05-01', url)
        self.assertIn('cross-company=true', url)
        with self.assertRaises(ValueError):
            query('https://erp.invalid', ENTITY, '2026-05-01', '2026-04-01')

    def test_mapping(self):
        record = dict(Company='DE01', Number='I1', Currency='EUR', Net=54)
        self.assertEqual(project(record, ENTITY)['invoice'], 'I1')
        with self.assertRaises(ValueError):
            project(dict(record, Number=None), ENTITY)

    def test_extract_archives_pages_and_rejects_failed_reads(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        import json
        config = dict(base='https://demo.operations.dynamics.com', tenant='0'*36,
                      client='example', start='2026-04-01', end='2026-05-01')
        record = dict(Company='DE01', Number='I1', Currency='EUR', Net=54)
        mapping = dict(headers=ENTITY, lines=dict(ENTITY, line=['Number']))
        failed = False

        def request(method, url, **kwargs):
            self.assertFalse(kwargs['allow_redirects'])
            if method == 'POST':
                return SimpleNamespace(status_code=200, json=lambda: {'access_token':'fixture'})
            if url.endswith('$metadata'):
                return SimpleNamespace(status_code=200, content=XML.encode())
            if url.endswith('/next'):
                return SimpleNamespace(status_code=503 if failed else 200, content=b'{"value":[]}')
            body = {'value':[record], '@odata.nextLink':'/data/next'}
            return SimpleNamespace(status_code=200, content=json.dumps(body).encode())

        with TemporaryDirectory() as folder:
            headers, lines = extract(config, '', mapping, Path(folder), request)
            self.assertEqual(headers[0]['invoice'], lines[0]['line'])
            self.assertEqual(len(list(Path(folder).glob('*/*.json'))), 4)
            failed = True
            with self.assertRaises(RuntimeError):
                extract(config, '', mapping, Path(folder)/'retry', request)
