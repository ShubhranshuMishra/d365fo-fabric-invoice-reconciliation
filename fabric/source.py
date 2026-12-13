"""Small, bounded OData v4 snapshots from an authorized F&O environment."""
import json
import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
from demo import pages


def columns(spec):
    return set(spec['fields'].values()) | set(spec['invoice']) | set(spec.get('line', [])) | {spec['date']}


def validate(xml, spec):
    root = ET.fromstring(xml)
    sets = {
        s.get('Name'): s.get('EntityType').split('.')[-1] for s in root.findall('.//{*}EntitySet')}
    entity = next((e for e in root.findall('.//{*}EntityType')
                   if e.get('Name') == sets.get(spec['collection'])), None)
    if entity is None:
        raise ValueError('Collection absent from metadata')
    fields = {p.get('Name'): p.get('Type') for p in entity.findall('{*}Property')}
    keys = {p.get('Name') for p in entity.findall('{*}Key/{*}PropertyRef')}
    mapped = {spec['fields']['company'], spec['fields']['currency'], *spec['invoice'], *spec.get('line', [])}
    if not keys or not keys <= mapped or not columns(spec) <= fields.keys():
        raise ValueError('Missing field or unmapped source key')
    if fields[spec['date']] != 'Edm.Date':
        raise ValueError('Expected a posting date of type Edm.Date')


def query(base, spec, start, end):
    if date.fromisoformat(start) >= date.fromisoformat(end):
        raise ValueError('Empty or reversed range')
    field = spec['date']
    return base + '/data/' + spec['collection'] + '?' + urlencode({
        'cross-company': 'true', '$select': ','.join(sorted(columns(spec))),
        '$filter': f'{field} ge {start} and {field} lt {end}'})


def project(record, spec):
    def identity(fields):
        parts = [record[k] for k in fields]
        if not parts or any(x is None or not str(x).strip() for x in parts):
            raise ValueError('Empty source key')
        return str(parts[0]) if len(parts) == 1 else json.dumps(list(map(str, parts)))
    row = {k: record[v] for k,v in spec['fields'].items()}
    row['invoice'] = identity(spec['invoice'])
    if 'line' in spec:
        row['line'] = identity(spec['line'])
    return row


def extract(config, secret, mapping, raw, request=None):
    base = config['base'].rstrip('/')
    if not re.fullmatch(r'https://[a-zA-Z0-9.-]+[.]operations[.]dynamics[.]com', base):
        raise ValueError('Expected a public-cloud F&O environment URL')
    if not re.fullmatch('[a-fA-F0-9-]{36}', config['tenant']):
        raise ValueError('Expected an Entra tenant GUID')
    if request is None:
        from requests import request

    def send(method, url, **kwargs):
        response = request(method, url, timeout=60, allow_redirects=False, **kwargs)
        if response.status_code != 200:
            raise RuntimeError(f'HTTP {response.status_code}. Check permissions or retry the full run.')
        return response

    token = send('POST', 'https://login.microsoftonline.com/' + config['tenant'] + '/oauth2/v2.0/token',
                 data=dict(client_id=config['client'], client_secret=secret,
                           scope=base+'/.default', grant_type='client_credentials')).json()['access_token']
    auth = {'Authorization': 'Bearer ' + token}
    metadata = send('GET', base+'/data/$metadata', headers=auth).content
    result = []
    for name in ('headers','lines'):
        spec = mapping[name]
        validate(metadata, spec)
        folder = raw / name
        folder.mkdir(parents=True, exist_ok=False)
        counter = 0

        def fetch(url):
            nonlocal counter
            payload = send('GET', url, headers=auth).content
            counter += 1
            (folder / f'{counter:05}.json').write_bytes(payload)
            return json.loads(payload, parse_float=Decimal)

        url = query(base, spec, config['start'], config['end'])
        result.append([project(row, spec) for row in pages(url, fetch)])
    return result
