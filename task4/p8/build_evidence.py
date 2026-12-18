"""Extract dated ETF share-count, class-identity, split, and manifest evidence.

Reads only from cached SEC EDGAR filings under ``p8/data/sec_probe/``, cached
sponsor files under ``p8/data/``, and read-only ``task4/data/sec/`` N-PORT XMLs.
Never writes outside ``prob_model/task4/p8/`` and never inspects scanner
``market_cap``.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET

import pandas as pd

TASK4_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = TASK4_DIR.parents[1]
P8_DIR = Path(__file__).resolve().parent
DATA_DIR = P8_DIR / "data"
SEC_DIR = DATA_DIR / "sec_probe"

if str(TASK4_DIR) not in sys.path:
    sys.path.insert(0, str(TASK4_DIR))

import coverage45  # noqa: E402
import fund_series  # noqa: E402


# Verified filing extraction rules binding cached local HTML documents to EDGAR
# submission accessions. Every numeric extraction is verified dynamically against
# the HTML Statement of Assets and Liabilities with ``shares * nav == net_assets``
# tolerance <= 1%.
NCSR_SPECS = [
    {
        "symbol": "BAI",
        "file": "ncsr_BAI_000119312526293862.htm",
        "cik": 1761055,
        "accession": "0001193125-26-293862",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities April 30, 2026",
        "end_marker": r"Shares authorized",
        "columns": [
            "iShares A.I. Innovation and Tech Active ETF",
            "iShares Defense Industrials Active ETF",
            "iShares Enhanced International Active ETF",
            "iShares Enhanced Large Cap Core Active ETF",
        ],
        "target_col": 0,
        "shares_label": r"Shares outstanding",
        "nav_label": r"Net asset value",
        "net_assets_label": r"NET ASSETS\s+(?=\$)",
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "EEM",
        "file": "ncsr_EEM_000093066726000011.htm",
        "cik": 930667,
        "accession": "0000930667-26-000011",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities August 31, 2026 See notes to financial statements\. iShares Currency Hedged MSCI Emerging Markets ETF",
        "end_marker": r"Shares authorized",
        "columns": [
            "iShares Currency Hedged MSCI Emerging Markets ETF",
            "iShares MSCI Emerging Markets ETF",
        ],
        "target_col": 1,
        "shares_label": r"Shares outstanding(?:\s|\.)+",
        "nav_label": r"Net asset value(?:\s|\.)+",
        "net_assets_label": r"NET ASSET VALUE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "EWZ",
        "file": "ncsr_EWZ_20260228.htm",
        "cik": 930667,
        "accession": "0001193125-26-205600",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities \(unaudited\) February 28, 2026 iShares MSCI Brazil ETF",
        "end_marker": r"Shares authorized",
        "columns": [
            "iShares MSCI Brazil ETF",
            "iShares MSCI Chile ETF",
            "iShares MSCI South Africa ETF",
        ],
        "target_col": 0,
        "shares_label": r"Shares outstanding",
        "nav_label": r"Net asset value",
        "net_assets_label": r"NET ASSET VALUE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "GDX",
        "file": "ncsr_GDX_20251231.htm",
        "cik": 1137360,
        "accession": "0000930413-26-000713",
        "layout": "columns",
        "start_marker": r"VANECK ETF TRUST STATEMENTS OF ASSETS AND LIABILITIES December 31, 2025 CMCI Commodity Strategy",
        "end_marker": r"Net Assets consist of:",
        "columns": [
            "CMCI Commodity Strategy ETF (a)",
            "Copper and Green Metals ETF",
            "Digital India ETF",
            "Gold Miners ETF",
        ],
        "target_col": 3,
        "shares_label": r"Shares outstanding",
        "nav_label": r"Net asset value, per share",
        "net_assets_label": r"NET ASSETS\s+(?=\$)",
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "GDX",
        "file": "ncsr_GDX_20260630.htm",
        "cik": 1137360,
        "accession": "0000930413-26-002842",
        "layout": "columns",
        "start_marker": r"VANECK ETF TRUST STATEMENTS OF ASSETS AND LIABILITIES June 30, 2026 \(unaudited\) Gold Miners ETF",
        "end_marker": r"Net Assets consist of:",
        "columns": [
            "Gold Miners ETF",
            "India Growth Leaders ETF (a)",
            "Indonesia Index ETF",
            "Israel ETF",
        ],
        "target_col": 0,
        "shares_label": r"Shares outstanding",
        "nav_label": r"Net asset value, per share",
        "net_assets_label": r"NET ASSETS\s+(?=\$)",
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "QLD",
        "file": "ncsr_QLD_000139834426013617.htm",
        "cik": 1174610,
        "accession": "0001398344-26-013617",
        "layout": "columns",
        "start_marker": r"STATEMENTS OF ASSETS AND LIABILITIES :: MAY 31, 2026 :: 249",
        "end_marker": r"\(a\) Includes unaffiliated",
        "columns": [
            "Ultra Nasdaq Cloud Computing",
            "Ultra Nasdaq Cybersecurity",
            "Ultra Palladium K-1 Free ETF",
            "Ultra Platinum K-1 Free ETF",
            "Ultra QQQ",
        ],
        "target_col": 4,
        "shares_label": r"Shares \(unlimited number of shares authorized, no par value\)",
        "nav_label": r"Net Asset Value",
        "net_assets_label": r"NET ASSETS CONSIST OF:",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "QQQM",
        "file": "ncsr_QQQM_20260228.htm",
        "cik": 1378872,
        "accession": "0001193125-26-203110",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities February 28, 2026 \(Unaudited\) Invesco ESG NASDAQ 100 ETF \(QQMG\)",
        "end_marker": r"Market price",
        "columns": [
            "Invesco ESG NASDAQ 100 ETF (QQMG)",
            "Invesco NASDAQ 100 ETF (QQQM)",
            "Invesco NASDAQ Future Gen 200 ETF (QQQS)",
            "Invesco NASDAQ Next Gen 100 ETF (QQQJ)",
            "Invesco QQQ Low Volatility ETF (QQLV)",
        ],
        "target_col": 1,
        "shares_label": r"Shares outstanding \(unlimited amount authorized, \$0\.01 par value\)",
        "nav_label": r"Net asset value",
        "net_assets_label": r"Net assets consist of:",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "QQQM",
        "file": "ncsr_QQQM_20260831.htm",
        "cik": 1378872,
        "accession": "0001193125-26-450665",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities August 31, 2026 Invesco ESG NASDAQ 100 ETF \(QQMG\)",
        "end_marker": r"Market price",
        "columns": [
            "Invesco ESG NASDAQ 100 ETF (QQMG)",
            "Invesco NASDAQ 100 ETF (QQQM)",
            "Invesco NASDAQ Future Gen 200 ETF (QQQS)",
            "Invesco NASDAQ Next Gen 100 ETF (QQQJ)",
            "Invesco QQQ Equal Weight ETF (QEW)",
        ],
        "target_col": 1,
        "shares_label": r"Shares outstanding \(unlimited amount authorized, \$0\.01 par value\)",
        "nav_label": r"Net asset value",
        "net_assets_label": r"Net assets consist of:",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "SMH",
        "file": "ncsr_SMH_20260331.htm",
        "cik": 1137360,
        "accession": "0000930413-26-001812",
        "layout": "columns",
        "start_marker": r"VANECK ETF TRUST STATEMENTS OF ASSETS AND LIABILITIES March 31, 2026 \(unaudited\)\s+Robotics ETF",
        "end_marker": r"Net Assets consist of:",
        "columns": [
            "Robotics ETF",
            "Semiconductor ETF",
            "Social Sentiment ETF",
            "Technology TruSector ETF",
        ],
        "target_col": 1,
        "shares_label": r"Shares outstanding",
        "nav_label": r"Net asset value, per share",
        "net_assets_label": r"NET ASSETS\s+(?=\$)",
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "SOXL",
        "file": "ncsr_SOXL_000113322826010092.htm",
        "cik": 1424958,
        "accession": "0001133228-26-010092",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities April 30, 2026 \(Unaudited\) \(Continued\) Direxion Daily Semiconductor Bear 3X ETF",
        "end_marker": r"Cost of Investments",
        "columns": [
            "Direxion Daily Semiconductor Bear 3X ETF",
            "Direxion Daily Semiconductor Bull 3X ETF",
            "Direxion Daily Small Cap Bear 3X ETF",
            "Direxion Daily Small Cap Bull 3X ETF",
        ],
        "target_col": 1,
        "shares_label": r"Shares outstanding \(unlimited shares of beneficial interest authorized, par value\)",
        "nav_label": r"Net assets value, redemption price and offering price per share",
        "net_assets_label": r"CALCULATION OF NET ASSET VALUE PER SHARE:",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "SOXX",
        "file": "ncsr_SOXX_20260331.htm",
        "cik": 1100663,
        "accession": "0001100663-26-000037",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities \(continued\) March 31, 2026 2026 iShares Annual Financial Statements and Additional Information 26 See notes to financial statements\. iShares Semiconductor ETF",
        "end_marker": r"Shares authorized",
        "columns": [
            "iShares Semiconductor ETF",
            "iShares U.S. Digital Infrastructure and Real Estate ETF",
        ],
        "target_col": 0,
        "shares_label": r"Shares outstanding(?:\s|\.)+",
        "nav_label": r"Net asset value(?:\s|\.)+",
        "net_assets_label": r"NET ASSET VALUE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "TLH",
        "file": "ncsr_TLH_TLT_20260228.htm",
        "cik": 1100663,
        "accession": "0001100663-26-000031",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities \(continued\) February 28, 2026 2026 iShares Annual Financial Statements and Additional Information 16 See notes to financial statements\. iShares 7-10 Year Treasury Bond ETF",
        "end_marker": r"Shares authorized",
        "columns": [
            "iShares 7-10 Year Treasury Bond ETF",
            "iShares 10-20 Year Treasury Bond ETF",
            "iShares 20+ Year Treasury Bond ETF",
            "iShares 25+ Year Treasury STRIPS Bond ETF",
        ],
        "target_col": 1,
        "shares_label": r"Shares outstanding(?:\s|\.)+",
        "nav_label": r"Net asset value(?:\s|\.)+",
        "net_assets_label": r"NET ASSET VALUE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "TLT",
        "file": "ncsr_TLH_TLT_20260228.htm",
        "cik": 1100663,
        "accession": "0001100663-26-000031",
        "layout": "columns",
        "start_marker": r"Statements of Assets and Liabilities \(continued\) February 28, 2026 2026 iShares Annual Financial Statements and Additional Information 16 See notes to financial statements\. iShares 7-10 Year Treasury Bond ETF",
        "end_marker": r"Shares authorized",
        "columns": [
            "iShares 7-10 Year Treasury Bond ETF",
            "iShares 10-20 Year Treasury Bond ETF",
            "iShares 20+ Year Treasury Bond ETF",
            "iShares 25+ Year Treasury STRIPS Bond ETF",
        ],
        "target_col": 2,
        "shares_label": r"Shares outstanding(?:\s|\.)+",
        "nav_label": r"Net asset value(?:\s|\.)+",
        "net_assets_label": r"NET ASSET VALUE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "VGT",
        "file": "ncsr_VGT_20260831.htm",
        "cik": 52848,
        "accession": "0001104659-26-121066",
        "layout": "vanguard_etf_class",
        "start_marker": r"Information Technology Index Fund Statement of Assets and Liabilities As of August 31, 2026",
        "end_marker": r"Admiral\s*Shares",
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "XBI",
        "file": "ncsr_XBI_20251231.htm",
        "cik": 1064642,
        "accession": "0001193125-26-095572",
        "layout": "columns",
        "start_marker": r"SPDR SERIES TRUST STATEMENTS OF ASSETS AND LIABILITIES \(continued\) December 31, 2025 \(Unaudited\) State Street SPDR S&P Aerospace & Defense ETF",
        "end_marker": r"COST OF INVESTMENTS:",
        "columns": [
            "State Street SPDR S&P Aerospace & Defense ETF",
            "State Street SPDR S&P Bank ETF",
            "State Street SPDR S&P Biotech ETF",
        ],
        "target_col": 2,
        "shares_label": r"Shares outstanding \(unlimited amount authorized, \$0\.01 par value\)",
        "nav_label": r"Net asset value per share",
        "net_assets_label": r"NET ASSET VALUE PER SHARE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "XBI",
        "file": "ncsr_XBI_20260630.htm",
        "cik": 1064642,
        "accession": "0001193125-26-383187",
        "layout": "spdr_css_split",
        "anchor_text": r"90 State Street SPDR S&P Biotech ETF State Street SPDR S&P Dividend ETF",
        "end_marker": r"91 SPDR SERIES TRUST",
        "columns": [
            "State Street SPDR S&P Biotech ETF",
            "State Street SPDR S&P Dividend ETF",
            "State Street SPDR S&P Homebuilders ETF",
            "State Street SPDR S&P Oil & Gas Exploration & Production ETF",
            "State Street SPDR S&P Regional Banking ETF",
        ],
        "target_col": 0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "XLP",
        "file": "ncsr_XLK_20260331.htm",
        "cik": 1064641,
        "accession": "0001193125-26-256847",
        "layout": "columns",
        "start_marker": r"THE SELECT SECTOR SPDR TRUST STATEMENTS OF ASSETS AND LIABILITIES March 31, 2026 \(Unaudited\)",
        "end_marker": r"COST OF INVESTMENTS:",
        "columns": [
            "State Street Communication Services Select Sector SPDR ETF",
            "State Street Consumer Discretionary Select Sector SPDR ETF",
            "State Street Consumer Staples Select Sector SPDR ETF",
        ],
        "target_col": 2,
        "shares_label": r"Shares outstanding \(unlimited amount authorized, \$0\.01 par value\)",
        "nav_label": r"Net asset value per share",
        "net_assets_label": r"NET ASSET VALUE PER SHARE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    {
        "symbol": "XLP",
        "file": "ncsr_XLE_20260930.htm",
        "cik": 1064641,
        "accession": "0001193125-26-486045",
        "layout": "columns",
        "start_marker": r"THE SELECT SECTOR SPDR TRUST STATEMENTS OF ASSETS AND LIABILITIES September 30, 2026",
        "end_marker": r"COST OF INVESTMENTS:",
        "columns": [
            "State Street Communication Services Select Sector SPDR ETF",
            "State Street Consumer Discretionary Select Sector SPDR ETF",
            "State Street Consumer Staples Select Sector SPDR ETF",
        ],
        "target_col": 2,
        "shares_label": r"Shares outstanding \(unlimited amount authorized, \$0\.01 par value\)",
        "nav_label": r"Net asset value per share",
        "net_assets_label": r"NET ASSET VALUE PER SHARE",
        "net_assets_before": True,
        "scale": 1.0,
        "split_basis": "as_of_measurement",
    },
    *[
        {
            "symbol": sym,
            "file": "ncsr_XLK_20260331.htm",
            "cik": 1064641,
            "accession": "0001193125-26-256847",
            "layout": "spdr_css_split",
            "anchor_text": r"25 State Street Energy Select Sector SPDR ETF State Street Financial Select Sector SPDR ETF",
            "end_marker": r"26 THE SELECT SECTOR",
            "columns": [
                "State Street Energy Select Sector SPDR ETF",
                "State Street Financial Select Sector SPDR ETF",
                "State Street Health Care Select Sector SPDR ETF",
                "State Street Industrial Select Sector SPDR ETF",
                "State Street Materials Select Sector SPDR ETF",
                "State Street Real Estate Select Sector SPDR ETF",
                "State Street Technology Select Sector SPDR ETF",
            ],
            "target_col": idx,
            "split_basis": "as_of_measurement",
        }
        for sym, idx in [("XLE", 0), ("XLF", 1), ("XLK", 6)]
    ],
    *[
        {
            "symbol": sym,
            "file": "ncsr_XLE_20260930.htm",
            "cik": 1064641,
            "accession": "0001193125-26-486045",
            "layout": "spdr_css_split",
            "anchor_text": r"25 State Street Energy Select Sector SPDR ETF State Street Financial Select Sector SPDR ETF",
            "end_marker": r"26 THE SELECT SECTOR",
            "columns": [
                "State Street Energy Select Sector SPDR ETF",
                "State Street Financial Select Sector SPDR ETF",
                "State Street Health Care Select Sector SPDR ETF",
                "State Street Industrial Select Sector SPDR ETF",
                "State Street Materials Select Sector SPDR ETF",
                "State Street Real Estate Select Sector SPDR ETF",
                "State Street Technology Select Sector SPDR ETF",
            ],
            "target_col": idx,
            "split_basis": "as_of_measurement",
        }
        for sym, idx in [("XLE", 0), ("XLF", 1), ("XLK", 6)]
    ],
]

# Known upstream URLs & observed retrieval metadata for p8/data/* fixtures
FIXTURE_METADATA = {
    "probe_ssga_xbi.xlsx": {
        "source_url": "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xbi.xlsx",
        "kind": "sponsor_daily_shares",
        "ticker": "XBI",
        "notes": "Last-Modified header Thu, 17 Dec 2026 06:31:29 GMT; xlsx docProps/core.xml inspected dynamically.",
    },
    "probe_ssga_xle.xlsx": {
        "source_url": "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xle.xlsx",
        "kind": "sponsor_daily_shares",
        "ticker": "XLE",
    },
    "probe_ssga_xlf.xlsx": {
        "source_url": "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xlf.xlsx",
        "kind": "sponsor_daily_shares",
        "ticker": "XLF",
    },
    "probe_ssga_xlk.xlsx": {
        "source_url": "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xlk.xlsx",
        "kind": "sponsor_daily_shares",
        "ticker": "XLK",
    },
    "probe_ssga_xlp.xlsx": {
        "source_url": "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xlp.xlsx",
        "kind": "sponsor_daily_shares",
        "ticker": "XLP",
    },
    "probe_proshares_qld_nav.csv": {
        "source_url": "https://accounts.profunds.com/etfdata/ByFund/QLD-historical_nav.csv",
        "kind": "sponsor_daily_shares",
        "ticker": "QLD",
    },
    "invesco_navs_cache.txt": {
        "source_url": "https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46138G649/navs?idType=cusip&productType=ETF",
        "kind": "sponsor_historical_nav",
        "ticker": "QQQM",
    },
    "ishares_latest_csv.txt": {
        "source_url": "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf/1467271812596.ajax?fileType=csv",
        "kind": "sponsor_snapshot_probe",
        "ticker": "SOXX",
    },
    "ishares_soxx_holdings_20261007.json": {
        "source_url": "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf/1521942788811.ajax?fileType=json&asOfDate=20261007",
        "kind": "sponsor_snapshot_probe",
        "ticker": "SOXX",
    },
    "ve_gdx_dataset.bin": {
        "source_url": "https://www.vaneck.com/Main/FundDatasetBlock/Get?ticker=GDX",
        "kind": "sponsor_snapshot_probe",
        "ticker": "GDX",
    },
    "ve_gdx_holdings.bin": {
        "source_url": "https://www.vaneck.com/us/en/investments/gold-miners-etf-gdx/holdings/gdx.xlsx",
        "kind": "sponsor_snapshot_probe",
        "ticker": "GDX",
    },
    "ve_smh_holdings.bin": {
        "source_url": "https://www.vaneck.com/us/en/investments/semiconductor-etf-smh/holdings/smh.xlsx",
        "kind": "sponsor_snapshot_probe",
        "ticker": "SMH",
    },
    "inv_holdings.json": {
        "source_url": "https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46138G649/holdings/fund?idType=cusip&productType=ETF&asOfDate=20261104",
        "kind": "sponsor_snapshot_probe",
        "ticker": "QQQM",
    },
    "probe_vanguard_vgt.html": {
        "source_url": "https://investor.vanguard.com/investment-products/etfs/profile/vgt",
        "kind": "sponsor_snapshot_probe",
        "ticker": "VGT",
    },
}

PINNED_REPO_FILES = [
    "config/default.yaml",
    "src/orb_scanner/mcal.py",
    "src/orb_scanner/providers/schwab.py",
    "prob_model/task4/boards.py",
    "prob_model/task4/fund_series.py",
    "prob_model/task4/coverage45.py",
    "prob_model/task4/coverage72.py",
    "prob_model/task4/filing_sources.csv",
    "prob_model/task4/incremental_coverage.csv",
    "prob_model/task4/unit_evidence.csv",
    "prob_model/task4/p6_capacity.py",
    "prob_model/task4/p6/data/rehearsal/universe_schwab_c76989a6.parquet",
    "prob_model/task4/p6/data/rehearsal/scan_20261211_0852.csv",
]

CONVENTIONAL_SYMBOLS = [
    "BAI", "EEM", "EWZ", "GDX", "QLD", "QQQM", "SMH", "SOXL",
    "SOXX", "TLH", "TLT", "VGT", "XBI", "XLE", "XLF", "XLK", "XLP",
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _plain_text(raw_html: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", raw_html)
    cleaned = html.unescape(cleaned).replace("\u200c", "").replace("®", "").replace("™", "")
    return " ".join(cleaned.split())


def _extract_numeric_tokens(snippet: str) -> list[float]:
    """Parse dollar/integer/decimal tokens left-to-right, handling parenthetical negatives."""
    vals: list[float] = []
    pat = r"\(\s*\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*\)|(?<![A-Za-z0-9_.])\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?"
    for tok in re.findall(pat, snippet):
        t = tok.strip().replace("$", "").replace(",", "").replace(" ", "")
        if t.startswith("(") and t.endswith(")"):
            t = "-" + t[1:-1]
        vals.append(float(t))
    return vals


def _extract_ncsr_row(spec: dict, text_cache: dict[str, str], sub_index: dict) -> dict:
    """Extract (shares, nav, net_assets) and filing metadata from one cached N-CSR spec."""
    txt = text_cache[spec["file"]]
    sub_meta = sub_index[(spec["cik"], spec["accession"])]
    layout = spec["layout"]

    if layout == "columns":
        m_start = re.search(spec["start_marker"], txt)
        if not m_start:
            raise ValueError(f"{spec['symbol']} {spec['file']}: start_marker not found")
        tail = txt[m_start.start() : m_start.start() + 30000]
        m_end = re.search(spec["end_marker"], tail)
        if not m_end:
            raise ValueError(f"{spec['symbol']} {spec['file']}: end_marker not found")
        block = tail[: m_end.end()]
        ncols = len(spec["columns"])
        idx = spec["target_col"]

        # Verify column order appears sequentially in block header
        pos = 0
        for col_name in spec["columns"]:
            c_plain = col_name.replace("®", "").replace("™", "")
            found_at = block.find(c_plain, pos)
            if found_at == -1:
                raise ValueError(f"{spec['symbol']}: column header {c_plain!r} missing in {spec['file']}")
            pos = found_at + len(c_plain)

        # Extract Shares outstanding
        m_sh = re.search(spec["shares_label"], block)
        if not m_sh:
            raise ValueError(f"{spec['symbol']}: shares_label missing")
        sh_nums = _extract_numeric_tokens(block[m_sh.end() : m_sh.end() + 400])[:ncols]
        shares = sh_nums[idx]

        # Extract NAV
        m_nav = re.search(spec["nav_label"], block[m_sh.start() - 400 :] if spec.get("net_assets_before") else block)
        nav_base = (m_sh.start() - 400) if spec.get("net_assets_before") else 0
        if not m_nav:
            raise ValueError(f"{spec['symbol']}: nav_label missing")
        nav_nums = _extract_numeric_tokens(block[nav_base + m_nav.end() : nav_base + m_nav.end() + 300])[:ncols]
        nav = nav_nums[idx]

        # Extract Net Assets immediately preceding NAV/Shares block or explicitly labeled
        if spec.get("net_assets_before"):
            m_na = re.search(spec["net_assets_label"], block)
            if not m_na:
                raise ValueError(f"{spec['symbol']}: net_assets_label missing")
            na_window = block[max(0, m_na.start() - 350) : m_na.start()]
            na_nums = _extract_numeric_tokens(na_window)[-ncols:]
        else:
            m_na = re.search(spec["net_assets_label"], block)
            if not m_na:
                raise ValueError(f"{spec['symbol']}: net_assets_label missing")
            na_nums = _extract_numeric_tokens(block[m_na.end() : m_na.end() + 400])[:ncols]
        net_assets = na_nums[idx] * spec["scale"]

    elif layout == "spdr_css_split":
        m_start = re.search(spec["anchor_text"], txt)
        if not m_start:
            raise ValueError(f"{spec['symbol']} {spec['file']}: anchor_text missing")
        tail = txt[m_start.start() : m_start.start() + 30000]
        m_end = re.search(spec["end_marker"], tail)
        block = tail[: m_end.start()] if m_end else tail
        ncols = len(spec["columns"])
        idx = spec["target_col"]

        pos = 0
        for col_name in spec["columns"]:
            found_at = block.find(col_name, pos)
            if found_at == -1:
                raise ValueError(f"{spec['symbol']}: missing column {col_name!r}")
            pos = found_at + len(col_name)

        # In CSS-positioned SPDR block, the bottom three fund rows are:
        # NET ASSETS (ncols), NAV per share (ncols), Shares outstanding (ncols)
        # followed by Total cost / unaffiliated investments.
        tail_nums = block[-2200:]
        # Find exact NAV row pattern: ncols consecutive `$ XX.XX` values followed by ncols integer shares
        nav_group_pat = r"(?:\$\s*\d+\.\d{2}\s*){" + str(ncols) + r"}"
        m_nav_grp = re.search(nav_group_pat, tail_nums)
        if not m_nav_grp:
            raise ValueError(f"{spec['symbol']}: NAV row pattern not found in {spec['file']}")
        net_assets_vals = _extract_numeric_tokens(tail_nums[: m_nav_grp.start()])[-ncols:]
        nav_vals = _extract_numeric_tokens(m_nav_grp.group(0))
        shares_vals = _extract_numeric_tokens(tail_nums[m_nav_grp.end() : m_nav_grp.end() + 450])[:ncols]
        net_assets = net_assets_vals[idx]
        nav = nav_vals[idx]
        shares = shares_vals[idx]

    elif layout == "vanguard_etf_class":
        m_start = re.search(spec["start_marker"], txt)
        if not m_start:
            raise ValueError("VGT Statement of Assets and Liabilities not found")
        tail = txt[m_start.start() : m_start.start() + 10000]
        m_end = re.search(spec["end_marker"], tail)
        block = tail[: m_end.start()]
        if "($000s, except shares and per-share amounts)" not in block:
            raise ValueError("Expected Vanguard ($000s) scale banner")
        m_etf = re.search(
            r"ETF Shares[-—–]Net Assets\s*2?\s*Applicable to\s*([\d,]+)\s+outstanding.*?\(unlimited authorization\)\s*([\d,]+)\s+Net Asset Value Per Share[-—–]ETF Shares\s*\$\s*([\d.]+)",
            block,
        )
        if not m_etf:
            raise ValueError("Could not parse VGT ETF Shares row cleanly")
        shares = float(m_etf.group(1).replace(",", ""))
        net_assets = float(m_etf.group(2).replace(",", "")) * 1000.0
        nav = float(m_etf.group(3))

    else:
        raise ValueError(f"Unknown layout: {layout}")

    ratio = (shares * nav) / net_assets
    if abs(ratio - 1.0) > 0.01:
        raise AssertionError(
            f"Accounting check failed for {spec['symbol']} ({spec['file']}): "
            f"shares={shares}, nav={nav}, net_assets={net_assets}, ratio={ratio:.6f}"
        )

    accd = spec["accession"].replace("-", "")
    return {
        "symbol": spec["symbol"],
        "report_date": sub_meta["reportDate"],
        "filing_date": sub_meta["filingDate"],
        "acceptance_datetime": sub_meta["acceptanceDateTime"],
        "form": sub_meta["form"],
        "accession": spec["accession"],
        "cik": int(spec["cik"]),
        "shares": int(round(shares)),
        "nav": round(float(nav), 4),
        "net_assets": round(float(net_assets), 2),
        "implied_ratio": round(ratio, 6),
        "class_verified": True,
        "split_basis": spec["split_basis"],
        "file_relpath": f"prob_model/task4/p8/data/sec_probe/{spec['file']}",
        "source_url": f"https://www.sec.gov/Archives/edgar/data/{int(spec['cik'])}/{accd}/{sub_meta['primaryDocument']}",
    }


def _load_submissions_index(ciks: set[int]) -> dict[tuple[int, str], dict]:
    index: dict[tuple[int, str], dict] = {}
    for cik in sorted(ciks):
        sub_path = SEC_DIR / f"sub_{cik}.json"
        payload = json.loads(sub_path.read_text("utf-8"))
        rec = payload["filings"]["recent"]
        for i, acc in enumerate(rec["accessionNumber"]):
            index[(cik, acc)] = {
                "form": rec["form"][i],
                "reportDate": rec["reportDate"][i],
                "filingDate": rec["filingDate"][i],
                "acceptanceDateTime": rec["acceptanceDateTime"][i],
                "primaryDocument": rec["primaryDocument"][i],
                "size": int(rec["size"][i]),
            }
    return index


def build_nport_metadata() -> tuple[pd.DataFrame, list[dict]]:
    """Verify seriesId, classIds, single-class status, and netAssets from cached N-PORT XMLs."""
    sec_cache = list((TASK4_DIR / "data" / "sec").iterdir())
    panel = coverage45.panel()
    etf_rows = panel[panel["route"] == "net_assets"][["symbol", "period", "filed", "value", "url"]].drop_duplicates()
    series_map = fund_series.series()

    rows = []
    used_xml_manifest = []
    for _, r in etf_rows.sort_values(["symbol", "period"]).iterrows():
        sym = str(r["symbol"])
        url = str(r["url"])
        m = re.search(r"/edgar/data/(\d+)/(\d+)/(.+)$", url)
        assert m, f"Unexpected SEC URL: {url}"
        cik, acc, _ = m.groups()
        matches = [p for p in sec_cache if acc in p.name]
        if not matches:
            raise FileNotFoundError(f"Missing cached N-PORT XML in task4/data/sec for {sym} {acc}")
        xml_path = matches[0]
        raw = xml_path.read_text("utf-8", errors="replace")
        cids = re.findall(r"<(?:\w+:)?classId>(.*?)</(?:\w+:)?classId>", raw)
        sids = re.findall(r"<(?:\w+:)?seriesId>(.*?)</(?:\w+:)?seriesId>", raw)
        neta = re.findall(r"<(?:\w+:)?netAssets>(.*?)</(?:\w+:)?netAssets>", raw)
        reppd = re.findall(r"<(?:\w+:)?repPdDate>(.*?)</(?:\w+:)?repPdDate>", raw)
        assert sids and cids and neta and reppd
        assert sids[0] == series_map[sym][1], f"Series mismatch for {sym}: {sids[0]} != {series_map[sym][1]}"
        assert reppd[0] == str(r["period"])

        rows.append(
            {
                "symbol": sym,
                "cik": int(cik),
                "series_id": sids[0],
                "class_ids": "|".join(cids),
                "class_count": len(cids),
                "is_single_class": len(cids) == 1,
                "rep_pd_date": reppd[0],
                "filing_date": str(r["filed"]),
                "net_assets": float(neta[0]),
                "accession": acc,
                "source_url": url,
                "cached_file": f"prob_model/task4/data/sec/{xml_path.name}",
            }
        )
        used_xml_manifest.append(
            {
                "path": f"prob_model/task4/data/sec/{xml_path.name}",
                "symbol": sym,
                "source_url": url,
                "size_bytes": xml_path.stat().st_size,
                "sha256": _sha256_file(xml_path),
            }
        )
    return pd.DataFrame(rows), used_xml_manifest


def build_split_events() -> pd.DataFrame:
    """Compile verified 2025-2026 forward splits anchored to SEC filings."""
    # Verify SOXX 497 text directly
    soxx_497 = _plain_text((SEC_DIR / "soxx_497_split.htm").read_text("utf-8", errors="replace"))
    assert "three-for-one forward stock split" in soxx_497 and "November 5, 2026" in soxx_497

    # Verify VGT 8-for-1 note inside cached N-CSR
    vgt_txt = _plain_text((SEC_DIR / "ncsr_VGT_20260831.htm").read_text("utf-8", errors="replace"))
    assert "8-for-1" in vgt_txt

    # Verify QLD 2-for-1 Nov 20, 2025 note inside cached N-CSR
    qld_txt = _plain_text((SEC_DIR / "ncsr_QLD_000139834426013617.htm").read_text("utf-8", errors="replace"))
    assert "November 20, 2025" in qld_txt and "2-for-1 forward share split" in qld_txt

    # Verify XLE Dec 4, 2025 2-for-1 note inside cached N-CSR
    xle_txt = _plain_text((SEC_DIR / "ncsr_XLE_20260930.htm").read_text("utf-8", errors="replace"))
    assert "December 4, 2025" in xle_txt and "2-for-1 share split" in xle_txt

    return pd.DataFrame(
        [
            {
                "symbol": "QLD",
                "ex_date": "2025-11-20",
                "ratio": 2.0,
                "verified": True,
                "source": "SEC N-CSR Note (0001398344-26-013617)",
                "source_url": "https://www.sec.gov/Archives/edgar/data/1174610/000139834426013617/primary-document.htm",
            },
            {
                "symbol": "XLE",
                "ex_date": "2025-12-04",
                "ratio": 2.0,
                "verified": True,
                "source": "SEC N-CSR Note 14 (0001193125-26-486045)",
                "source_url": "https://www.sec.gov/Archives/edgar/data/1064641/000119312526486045/d148413dncsr.htm",
            },
            {
                "symbol": "XLK",
                "ex_date": "2025-12-04",
                "ratio": 2.0,
                "verified": True,
                "source": "SEC N-CSR Note 14 (0001193125-26-486045)",
                "source_url": "https://www.sec.gov/Archives/edgar/data/1064641/000119312526486045/d148413dncsr.htm",
            },
            {
                "symbol": "VGT",
                "ex_date": "2026-04-21",
                "ratio": 8.0,
                "verified": True,
                "source": "SEC N-CSR Note 2 & Financial Highlights (0001104659-26-121066)",
                "source_url": "https://www.sec.gov/Archives/edgar/data/52848/000110465926121066/tm2624997d7_ncsr.htm",
            },
            {
                "symbol": "SOXX",
                "ex_date": "2026-11-05",
                "ratio": 3.0,
                "verified": True,
                "source": "SEC Form 497 (0001193125-26-430480, filed 2026-10-23)",
                "source_url": "https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm",
            },
        ]
    )


def _xlsx_core_modified(path: Path) -> str | None:
    try:
        with zipfile.ZipFile(path) as zf:
            if "docProps/core.xml" in zf.namelist():
                root = ET.fromstring(zf.read("docProps/core.xml"))
                el = root.find(".//{http://purl.org/dc/terms/}modified")
                return el.text if el is not None else None
    except Exception:
        return None
    return None


def build_manifest(ncsr_df: pd.DataFrame, nport_manifest: list[dict]) -> dict:
    """Assemble full cryptographic manifest of pinned files, raw fixtures, and caches."""
    commit = (
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_DIR)
        .decode("utf-8")
        .strip()
    )

    pinned_inputs = []
    for rel in PINNED_REPO_FILES:
        p = REPO_DIR / rel
        pinned_inputs.append(
            {
                "path": rel,
                "size_bytes": p.stat().st_size,
                "sha256": _sha256_file(p),
            }
        )

    data_fixtures = []
    for p in sorted(DATA_DIR.iterdir()):
        if not p.is_file():
            continue
        meta = dict(FIXTURE_METADATA.get(p.name, {}))
        rec = {
            "path": f"prob_model/task4/p8/data/{p.name}",
            "size_bytes": p.stat().st_size,
            "sha256": _sha256_file(p),
            "retrieved_utc": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            **meta,
        }
        if p.suffix == ".xlsx":
            core_mod = _xlsx_core_modified(p)
            if core_mod:
                rec["xlsx_core_modified"] = core_mod
        data_fixtures.append(rec)

    ncsr_url_map = {Path(r["file_relpath"]).name: r["source_url"] for _, r in ncsr_df.iterrows()}
    sec_fixtures = []
    for p in sorted(SEC_DIR.iterdir()):
        if not p.is_file():
            continue
        entry = {
            "path": f"prob_model/task4/p8/data/sec_probe/{p.name}",
            "size_bytes": p.stat().st_size,
            "sha256": _sha256_file(p),
            "retrieved_utc": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if p.name in ncsr_url_map:
            entry["source_url"] = ncsr_url_map[p.name]
        elif p.name == "soxx_497_split.htm":
            entry["source_url"] = "https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm"
        elif p.name.startswith("sub_") and p.name.endswith(".json"):
            cik = int(p.stem.split("_")[1])
            entry["source_url"] = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
        sec_fixtures.append(entry)

    price_caches = []
    for sym in CONVENTIONAL_SYMBOLS:
        p = REPO_DIR / "data" / "cache" / "schwab" / "daily_bars" / f"{sym}.parquet"
        df = pd.read_parquet(p)
        dates = pd.to_datetime(df["ts"]).dt.date
        price_caches.append(
            {
                "symbol": sym,
                "path": f"data/cache/schwab/daily_bars/{sym}.parquet",
                "size_bytes": p.stat().st_size,
                "sha256": _sha256_file(p),
                "rows": int(len(df)),
                "min_date": str(dates.min()),
                "max_date": str(dates.max()),
            }
        )

    return {
        "generated_utc": datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo_commit": commit,
        "retrieval_dates": ["2026-12-16", "2026-12-17"],
        "pinned_inputs": pinned_inputs,
        "sponsor_and_terms_fixtures": data_fixtures,
        "sec_probe_fixtures": sec_fixtures,
        "cached_nport_xmls": nport_manifest,
        "cached_schwab_daily_bars": price_caches,
    }


def main() -> None:
    sub_index = _load_submissions_index({int(s["cik"]) for s in NCSR_SPECS})
    nport_df, nport_manifest = build_nport_metadata()
    class_count_by_sym = nport_df.groupby("symbol")["class_count"].first().to_dict()

    text_cache: dict[str, str] = {}
    for spec in NCSR_SPECS:
        fn = spec["file"]
        if fn not in text_cache:
            text_cache[fn] = _plain_text((SEC_DIR / fn).read_text("utf-8", errors="replace"))

    ncsr_rows = []
    for spec in NCSR_SPECS:
        row = _extract_ncsr_row(spec, text_cache, sub_index)
        row["class_count"] = int(class_count_by_sym[spec["symbol"]])
        ncsr_rows.append(row)

    ncsr_df = pd.DataFrame(ncsr_rows).sort_values(["symbol", "report_date", "filing_date"]).reset_index(drop=True)
    split_df = build_split_events()
    manifest = build_manifest(ncsr_df, nport_manifest)

    ncsr_df.to_csv(P8_DIR / "ncsr_evidence.csv", index=False)
    nport_df.to_csv(P8_DIR / "nport_class_metadata.csv", index=False)
    split_df.to_csv(P8_DIR / "split_events.csv", index=False)
    (P8_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {len(ncsr_df)} N-CSR rows across {ncsr_df['symbol'].nunique()} tickers -> p8/ncsr_evidence.csv")
    print(ncsr_df[["symbol", "form", "report_date", "filing_date", "shares", "nav", "implied_ratio", "class_count"]].to_string(index=False))
    print(f"\nWrote {len(nport_df)} N-PORT class rows -> p8/nport_class_metadata.csv")
    print(f"Wrote {len(split_df)} split events -> p8/split_events.csv")
    print(f"Wrote p8/manifest.json ({len(manifest['sec_probe_fixtures'])} SEC fixtures, {len(manifest['sponsor_and_terms_fixtures'])} sponsor/terms fixtures)")


if __name__ == "__main__":
    main()
