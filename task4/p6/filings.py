"""Narrow EDGAR cover parser. Decline unrecognized contexts and units."""
from collections import defaultdict
from html import unescape
import re

from estimate import REVIEWED, TRUSTS, RATIOS, choose, fresh, symbol


def plain(raw):
    return " ".join(unescape(re.sub("<[^>]*>", "", raw)).split())


def tags(text, tag):
    for attrs, body in re.findall(r"<" + tag + r"\b([^>]*)>(.*?)</" + tag + ">",
                                  text, re.I | re.S):
        yield dict((k.lower(), v) for k, _, v in re.findall(
            r"""([\w:-]+)\s*=\s*(["'])(.*?)\2""", attrs)), body


def cover(text, s, cik, filed, acc, day):
    contexts = {a.get("id"): b for a, b in tags(text, "xbrli:context")}
    units = {a.get("id") for a, b in tags(text, "xbrli:unit")
             if plain(b).lower() == "xbrli:shares"}
    titles = defaultdict(lambda: defaultdict(set))
    for a, body in tags(text, "ix:nonnumeric"):
        key = a.get("name", "").lower()
        if key in ("dei:tradingsymbol", "dei:security12btitle"):
            titles[a.get("contextref")][key].add(plain(body).upper())
    linked = [t for t in titles.values() if s in {symbol(v.rstrip("®")) for v in t["dei:tradingsymbol"]}]
    if len(linked) != 1 or len(linked[0]["dei:tradingsymbol"]) != 1 or len(
            linked[0]["dei:security12btitle"]) != 1:
        return {"reason": "symbol_unverified"}
    title, = linked[0]["dei:security12btitle"]
    trust = s in TRUSTS
    if not trust and (not re.search(r"\b(COMMON|ORDINARY|CAPITAL STOCK)\b", title)
                      or re.search(r"DEPOSIT[AO]RY|PREFERRED|WARRANT|RIGHTS|\bADR\b|\bADS\b", title)):
        return {"reason": "security_title"}
    cls = re.search(r"\bCLASS\s+([A-Z])\b", title)
    if "." in s and (not cls or cls[1] != s[-1]):
        return {"reason": "class_mismatch"}
    facts, dimensional = [], False
    for a, body in tags(text, "ix:nonfraction"):
        if a.get("name", "").lower() != "dei:entitycommonstocksharesoutstanding":
            continue
        ctx = contexts.get(a.get("contextref"), "")
        ids = [plain(v) for _, v in tags(ctx, "xbrli:identifier")]
        periods = [plain(v) for _, v in tags(ctx, "xbrli:instant")]
        if len(ids) != 1 or int(ids[0]) != cik or len(periods) != 1:
            return {"reason": "issuer_context"}
        members = [plain(v) for _, v in tags(ctx, "xbrldi:explicitmember")]
        if "typedmember" in ctx.lower() or len(members) > 1:
            return {"reason": "ambiguous_dimension"}
        if members:
            dimensional = True
            if not (s == "GLDM" and members == ["gldm:SPDRGoldMiniSharesTrustMember"] or
                    cls and members[0].endswith(("CommonClass"+cls[1]+"Member",
                                                  "CapitalClass"+cls[1]+"Member")) or
                    title == "COMMON STOCK" and members == ["us-gaap:CommonStockMember"]):
                continue
        raw = plain(body).replace(",", "")
        scale = int(a.get("scale", 0))
        if (a.get("unitref") not in units or not raw.isdigit() or a.get("sign")
                or not 0 <= scale <= 9 or int(raw) <= 0):
            return {"reason": "unsupported_units"}
        basis = "trust" if trust else "class" if members or cls else "common"
        facts.append(dict(period=periods[0], filed=filed, accession=acc, units=int(raw)*10**scale,
                          ratio=1, basis=basis, title=title, dimensional=bool(members)))
    if dimensional:
        facts = [f for f in facts if f["dimensional"]]
    return choose(facts, day)


def lookup(r, directory, manual, sec, day):
    s = r["symbol"]
    ids = directory.get(s, set())
    if len(ids) != 1 or (s in REVIEWED and REVIEWED[s] not in ids):
        return {"reason": "issuer_unresolved"}
    cik, = ids
    sub = sec(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if not sub or int(sub["cik"]) != cik:
        return {"reason": "issuer_unverified"}
    recent = sub["filings"]["recent"]
    filings = {acc.replace("-", ""): (d, form, path)
               for acc, d, form, path in zip(recent["accessionNumber"], recent["filingDate"],
                                              recent["form"], recent["primaryDocument"], strict=True)
               if d < day.isoformat()}

    def document(acc, path):
        if not re.fullmatch(r"[0-9]{18}", acc) or not re.fullmatch(r"[\w.-]+", path):
            raise ValueError("unexpected SEC document path")
        return sec(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{path}", html=True)

    facts = []
    if s in ("ARM", "BABA"):
        url = f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/CommonStockSharesOutstanding.json"
        for f in (sec(url) or {}).get("units", {}).get("shares", []):
            acc = f["accn"].replace("-", "")
            if (f["form"] in ("20-F", "6-K") and f["val"] > 0 and
                    filings.get(acc, ())[:2] == (f["filed"], f["form"])):
                facts.append(dict(accession=acc, period=f["end"], filed=f["filed"],
                                  units=f["val"], ratio=RATIOS[s], basis="foreign"))
    elif s in ("B", "GFI", "KGC", "NBIS", "PHYS", "PSLV"):
        for f in manual:
            acc = f["accession"]
            if f["symbol"] != s or acc not in filings:
                continue
            filed, form, _ = filings[acc]
            if form != "6-K" or not fresh(f["period"], filed, day):
                continue
            basis = {"outstanding": "foreign", "net_treasury": "foreign",
                     "class_A_outstanding": "class", "in_issue": "in_issue",
                     "trust": "trust"}.get(f["basis"])
            if basis and f"{int(f['units']):,}" in plain(document(acc, f["file"]) or ""):
                facts.append(dict(accession=acc, period=f["period"], filed=filed,
                                  units=int(f["units"])*int(f["scale"]), ratio=int(f["ratio"]),
                                  basis=basis))
    else:
        options = [(d, acc, path) for acc, (d, form, path) in filings.items()
                   if form in ("10-Q", "10-K", "10-Q/A", "10-K/A")]
        if not options:
            return {"reason": "no_domestic_cover", "cik": cik}
        filed, acc, path = max(options)
        if sum(d == filed for d, _, _ in options) != 1:
            return {"reason": "ambiguous_cover", "cik": cik}
        if not fresh(filed, filed, day):
            return {"reason": "stale_cover", "cik": cik}
        text = document(acc, path)
        try:
            result = cover(text or "", s, cik, filed, acc, day)
        except (ValueError, OverflowError):
            result = {"reason": "unsupported_filing"}
        listing_class = re.search(r"\bCLASS\s+([A-Z])\b", r["name"].upper())
        if "title" in result and listing_class and not re.search(
                rf"\bCLASS\s+{listing_class[1]}\b", result["title"]):
            return {"reason": "class_mismatch", "cik": cik}
        if "period" in result and result["period"] < r["ipo"]:
            return {"reason": "fact_before_listing", "cik": cik}
        return result | {"cik": cik, "accession": acc, "filed": filed}
    return choose([f for f in facts if f["period"] >= r["ipo"]], day) | {"cik": cik}
