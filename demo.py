"""Bounded snapshot reader and exact-decimal reference calculation."""
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parent
KEY = ('company', 'invoice', 'currency')


def fixtures():
    return json.loads((ROOT / 'samples/pages.json').read_text())


def pages(start, fetch):
    origin = urlsplit(start)
    url, visited = start, set()
    while url:
        target = urlsplit(url)
        if (target.scheme != 'https' or target.netloc != origin.netloc
                or target.username or not target.path.startswith('/data/')
                or url in visited or len(visited) >= 1000):
            raise ValueError('Unsafe, cyclic or oversized page chain')
        visited.add(url)
        page = fetch(url)
        if 'error' in page or not isinstance(page.get('value'), list):
            raise ValueError('Invalid OData page')
        yield from page['value']
        if '@odata.nextLink' not in page:
            break
        link = page['@odata.nextLink']
        if not isinstance(link, str) or not link.strip():
            raise ValueError('Malformed next link')
        url = urljoin(url, link)


def clean(records, lines=False):
    unique = {}
    for raw in records:
        row = dict(raw)
        fields = KEY + (('line', 'item') if lines else ())
        for name in fields:
            if not isinstance(row[name], str) or not row[name].strip():
                raise ValueError(f'Invalid {name}')
        try:
            amount = Decimal(str(row['amount']))
            if not amount.is_finite() or abs(amount) >= 10**16 or amount != amount.quantize(Decimal('.01')):
                raise ValueError('Expected decimal(18,2)')
        except InvalidOperation as exc:
            raise ValueError('Invalid money') from exc
        row['amount'] = amount.quantize(Decimal('.01'))
        key = tuple(row[k] for k in KEY) + ((row['line'],) if lines else ())
        if unique.setdefault(key, row) != row:
            raise ValueError('Contradictory records for the same key')
    return list(unique.values())


def reconcile(headers, lines):
    def key(row):
        return tuple(row[k] for k in KEY)
    amounts = {key(h): h['amount'] for h in clean(headers)}
    details = defaultdict(list)
    for line in clean(lines, True):
        details[key(line)].append(line)
    rows = []
    for k in sorted(amounts.keys() | details.keys()):
        header = amounts.get(k)
        items = details[k]
        total = sum(i['amount'] for i in items) if items else None
        variance = None
        if header is None:
            status = 'missing_header'
        elif total is None:
            status = 'missing_lines'
        else:
            variance = total - header
            status = 'mismatch' if variance else 'balanced'
        rows.append(dict(zip(KEY, k), header_net=header, line_net=total,
                         variance=variance, status=status, details=items))
    return rows


def totals(rows):
    result = {}
    for row in rows:
        currency = row['currency']
        count, signed, absolute = result.get(currency, (0, 0, 0))
        diff = row['variance'] or Decimal('0.00')
        result[currency] = (count + (row['status'] != 'balanced'), signed + diff, absolute + abs(diff))
    return result


def snapshot(data):
    def read(name):
        return list(pages('https://demo.invalid/data/' + name,
                          lambda url: data[urlsplit(url).path.split('/')[-1]]))
    return read('Headers'), read('Lines')


def replay(state, batch, data):
    if batch in state.get('completed', set()):
        return
    rows = reconcile(*snapshot(data))
    state.update(batch=batch, rows=rows, completed=state.get('completed', set()) | {batch})


if __name__ == '__main__':
    state = {}
    for name, data in fixtures().items():
        replay(state, name, data)
        print(f'\n{name.upper()}')
        for r in state['rows']:
            print(r['company'], r['invoice'], r['currency'], r['header_net'],
                  r['line_net'], r['variance'], r['status'])
            for item in r['details']:
                print('  ', item['line'], item['item'], item['amount'])
        for currency, (count, signed, absolute) in totals(state['rows']).items():
            print(f'{currency} | exceptions {count} | signed {signed} | absolute {absolute}')
