"""Explicit, bounded acquisition for the r20 integration closure (never on app startup)."""
from __future__ import annotations

import argparse
from pathlib import Path
from . import acquire_historical_conditions as acquire

ROOT = Path('data/raw/integration-closure/2026-11-28')
LOCK = Path('data/registry/integration-closure-lock.json')
INDICATORS = {
    'child_mortality': 'SH.DYN.MORT',
    'maternal_mortality': 'SH.STA.MMRT',
    'basic_water': 'SH.H2O.BASW.ZS',
    'safe_water': 'SH.H2O.SMDW.ZS',
    'basic_sanitation': 'SH.STA.BASS.ZS',
    'safe_sanitation': 'SH.STA.SMSS.ZS',
}
SPECS = {
    'nok_source_page': ('nok-615.html', 'https://www.seshat-db.com/core/polity/615'),
    'owid_life_etl': ('owid-life-etl.py.txt', 'https://raw.githubusercontent.com/owid/etl/master/etl/steps/data/garden/demography/2025-10-22/life_expectancy.py'),
    'clio_life_compact': ('clio-life-compact.xlsx', 'https://clio-infra.eu/data/LifeExpectancyatBirth%28Total%29_Compact.xlsx'),
    'clio_life_broad': ('clio-life-broad.xlsx', 'https://clio-infra.eu/data/LifeExpectancyatBirth%28Total%29_Broad.xlsx'),
    'clio_life_dataverse': ('clio-life-dataverse.json', 'https://dataverse.nl/api/datasets/:persistentId/?persistentId=doi:10.34894/RFRR6D'),
    'ccp_download_page': ('ccp-download.html', 'https://comparativeconstitutionsproject.org/download-data/'),
    'cow_terms': ('cow-terms.html', 'https://correlatesofwar.org/data-sets/'),
    'cshapes_page': ('cshapes.html', 'https://icr.ethz.ch/data/cshapes/'),
    'cshapes_csv': ('cshapes.csv', 'https://icr.ethz.ch/data/cshapes/CShapes-2.0.csv'),
    'cshapes_shapes': ('cshapes.zip', 'https://icr.ethz.ch/data/cshapes/CShapes-2.0.zip'),
    'cshapes_codebook': ('cshapes-codebook.pdf', 'https://icr.ethz.ch/data/cshapes/CShapes-2.0_Codebook.pdf'),
    'polity4_codebook': ('polity4-codebook.pdf', 'https://www.systemicpeace.org/inscr/p4manualv2016.pdf'),
    'clio_gdp_methodology': ('clio-oecd-methodology.pdf', 'https://www.oecd.org/content/dam/oecd/en/publications/reports/2021/03/how-was-life-volume-ii_9c2bfeb9/3d96efc5-en.pdf'),
    'clio_life_original': ('clio-life-original.xlsx', 'https://dataverse.nl/api/access/datafile/576044'),
    'clio_life_documentation': ('clio-life-documentation.docx', 'https://dataverse.nl/api/access/datafile/576043'),
    'clio_gdp_original': ('clio-gdp-original.xlsx', 'https://dataverse.nl/api/access/datafile/575916'),
}
for slug, doi in [('population','HW27BU'),('gdp','I7YZIV'),('internal_conflict','ZWKAH6'),('international_conflict','KEBYOQ'),('recruitment','PE0ZPK')]:
    SPECS[f'clio_{slug}_metadata'] = (f'clio-{slug}-metadata.json', f'https://dataverse.nl/api/datasets/:persistentId/?persistentId=doi:10.34894/{doi}')
for slug, file_id in [('population',576061),('gdp',575915),('gdp_older',575913),('internal_conflict',575839),('international_conflict',575842),('recruitment',576088)]:
    SPECS[f'clio_{slug}_documentation'] = (f'clio-{slug}-documentation.docx', f'https://dataverse.nl/api/access/datafile/{file_id}')
for slug, code in INDICATORS.items():
    SPECS[f'wdi_{slug}'] = (f'{slug}.json', f'https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=30000')
    SPECS[f'wdi_{slug}_metadata'] = (f'{slug}-metadata.json', f'https://api.worldbank.org/v2/indicator/{code}?format=json')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keys', nargs='*')
    args = parser.parse_args()
    # Reuse the small bounded acquisition implementation, with a separate immutable-input lock.
    acquire.SPECS = SPECS
    print(acquire.acquire(args.keys or list(SPECS), ROOT, LOCK))

if __name__ == '__main__':
    main()
