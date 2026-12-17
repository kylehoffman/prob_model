"""Bounded Alpha Vantage reference queries. Never persist keys, URLs or error bodies."""
import csv
import io
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError
import sys

from pilot import ROOT
sys.path.insert(0,str(ROOT / 'prob_model'))
from probe_alpaca import client, credentials, Request

KEY = ROOT/'prob_model/key.txt'
DIR = Path(__file__).resolve().parent/'data/av'
def alpha(params,fetch=False):
    path=DIR/('-'.join(params.values())+'.txt')
    if path.exists():
        return path.read_text()
    if not fetch:
        raise FileNotFoundError(path.name)
    name, _, secret=KEY.read_text().splitlines()[2].partition(':')
    if name.strip()!='ALPHA' or not secret.strip():
        raise SystemExit('Invalid Alpha Vantage credential format')
    secret=secret.strip()
    try:
        time.sleep(1.5)
        with client().open('https://www.alphavantage.co/query?'+urlencode(dict(params,apikey=secret)),timeout=40) as r:
            raw=r.read().decode('utf-8-sig')
    except Exception as e:
        raise SystemExit(f'AV request failed: {type(e).__name__} {getattr(e,"code","")}') from None
    if secret in raw:
        raise SystemExit('Unexpected credential echo')
    if raw.lstrip().startswith('{'):
        fields=json.loads(raw)
        if not fields or any(k in fields for k in ['Information','Note','Error Message']):
            reason=next((x for x in ('premium','limit','invalid','frequency') if x in raw.lower()),'unknown')
            raise SystemExit(f'AV returned no usable data ({reason})')
    if params['function']=='LISTING_STATUS' and not raw.startswith('symbol,name,exchange,assetType,ipoDate,delistingDate,status'):
        raise SystemExit('Invalid listing response')
    DIR.mkdir(parents=True,exist_ok=True)
    path.write_text(raw)
    return raw

def roster(day,fetch=False,state='active'):
    return list(csv.DictReader(io.StringIO(alpha(dict(function='LISTING_STATUS',date=day,state=state),fetch))))

def daily(syms,start,end,asof):
    params=dict(symbols=','.join(syms),timeframe='1Day',feed='sip',adjustment='raw',asof=asof,start=start,end=end,limit=10000)
    time.sleep(.4)
    req=Request('https://data.alpaca.markets/v2/stocks/bars?'+urlencode(params),headers=credentials(KEY))
    with client().open(req,timeout=30) as response:
        packet=json.load(response)
    if packet.get('next_page_token'):
        raise RuntimeError('Unexpected pagination')
    return packet['bars'] or {}
