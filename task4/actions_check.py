"""Screen for non-cash corporate actions that can change quoted units."""
from sources import credentials,KEY,client,Request,urlencode,json
from reference_checks import funds,foreign

def actions():
    params=dict(symbols=','.join(sorted(funds+foreign)),start='2026-01-01',end='2026-12-15',limit=1000,
                types='reverse_split,forward_split,unit_split,stock_dividend,spin_off,cash_merger,stock_merger,stock_and_cash_merger,redemption,name_change,worthless_removal,rights_distribution')
    req=Request('https://data.alpaca.markets/v1/corporate-actions?'+urlencode(params),headers=credentials(KEY))
    with client().open(req,timeout=30) as response:
        packet=json.load(response)
    assert not packet.get('next_page_token')
    return packet['corporate_actions']

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true',required=True)
    p.parse_args()
    for k,v in actions().items():
        print(k,len(v),[(r.get('symbol'),r.get('ex_date')) for r in v])
