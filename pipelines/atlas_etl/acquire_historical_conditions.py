"""Explicit acquisition of bounded primary-source candidates for historical conditions."""
from __future__ import annotations

import argparse
import datetime
import json
import urllib.request
from pathlib import Path

from .core import artifact_record, write_json

ROOT = Path('data/raw/historical-conditions/2026-11-28')
LOCK = Path('data/registry/historical-conditions-lock.json')
SPECS = {
    'seshat_datatypes': ('seshat-datatypes.html', 'https://www.seshat-db.com/core/all_datatypes/'),
    'polaris_builder': ('polaris-builder.ipynb', 'https://raw.githubusercontent.com/Seshat-Global-History-Databank/build_polaris_dataset/main/build_polaris2025.ipynb'),
    'clio_life_dataverse': ('clio-life-dataverse.json', 'https://dataverse.nl/api/datasets/:persistentId/?persistentId=doi:10.34894/RFRR6D'),
    'seshat_capitals': ('seshat-capitals.html', 'https://seshat-db.com/core/capitals/'),
    'seshat_ngas': ('seshat-ngas.html', 'https://seshat-db.com/core/ngas/'),
    'owid_life_full_metadata': ('owid-life-full-metadata.json', 'https://api.ourworldindata.org/v1/indicators/1118466.metadata.json'),
    'seshat_terms': ('seshat-terms.html', 'https://seshat-db.com/terms/current/'),
    'eshed_2004_metadata': ('eshed-2004.json', 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:15252860&format=json&resultType=core'),
    'bocquet_1997_metadata': ('bocquet-1997.json', 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:9140546&format=json&resultType=core'),
    'jme_2026_survey': ('jme-database-march2026-edition.xlsx', 'https://cdn.who.int/media/docs/default-source/child-growth/child-growth-standards/jme-database-march2026-edition.xlsx?sfvrsn=19e265c4_3'),
    'jme_2026_model': ('jme-country-estimates-march2026.xlsx', 'https://cdn.who.int/media/docs/default-source/child-growth/child-growth-standards/jme-country-estimates-march2026.xlsx?sfvrsn=65301f6b_3'),
    'who_jme_page': ('who-jme.html', 'https://www.who.int/teams/nutrition-and-food-safety/monitoring-nutritional-status-and-food-safety-and-events/joint-child-malnutrition-estimates/latest-estimates'),
    'fao_undernourishment_wdi': ('fao-undernourishment-wdi.json', 'https://api.worldbank.org/v2/country/all/indicator/SN.ITK.DEFC.ZS?format=json&per_page=30000'),
    'fao_undernourishment_metadata': ('fao-undernourishment-metadata.json', 'https://api.worldbank.org/v2/indicator/SN.ITK.DEFC.ZS?format=json'),
    'fao_food_insecurity_wdi': ('fao-food-insecurity-wdi.json', 'https://api.worldbank.org/v2/country/all/indicator/SN.ITK.MSFI.ZS?format=json&per_page=30000'),
    'fao_food_insecurity_metadata': ('fao-food-insecurity-metadata.json', 'https://api.worldbank.org/v2/indicator/SN.ITK.MSFI.ZS?format=json'),
    'parkinson_metadata': ('parkinson-metadata.json', 'https://zenodo.org/api/records/18999959'),
    'parkinson_data': ('Parkinson_2026.zip', 'https://zenodo.org/records/18999959/files/Parkinson_2026.zip?download=1'),
    'polaris_readme': ('polaris-readme.md', 'https://raw.githubusercontent.com/Seshat-Global-History-Databank/build_polaris_dataset/main/README.md'),
    'polaris_data': ('Polaris2026.xlsx', 'https://raw.githubusercontent.com/Seshat-Global-History-Databank/build_polaris_dataset/main/Polaris2026.xlsx'),
    'polaris_license': ('polaris-LICENSE', 'https://raw.githubusercontent.com/Seshat-Global-History-Databank/build_polaris_dataset/main/LICENSE'),
    'seshat_codebook': ('seshat-codebook.html', 'https://seshat-db.com/codebook'),
    'unicef_download_page': ('unicef-download.html', 'https://data.unicef.org/resources/dataset/malnutrition-data/'),
    'jme_country_model': ('jme_database_country_model_2025.xlsx', 'https://data.unicef.org/wp-content/uploads/2019/04/jme_database_country_model_2025.xlsx'),
    'hmd_terms': ('hmd-terms.html', 'https://www.mortality.org/Data/UserAgreement'),
    'owid_life_lineage': ('owid-life-lineage.csv', 'https://docs.google.com/spreadsheets/d/1LnrU1V3p2wq7sAPY4AHRdH1urol3cKev7prEvlLfSU4/export?format=csv&gid=0'),
    'clio_life_page': ('clio-life.html', 'https://clio-infra.eu/Indicators/LifeExpectancyatBirthTotal.html'),
}


def acquire(keys: list[str], root: Path = ROOT, lock_path: Path = LOCK) -> dict:
    lock = json.loads(lock_path.read_text()) if lock_path.exists() else {'schema_version': '0.1.0', 'artifacts': [], 'attempts': []}
    indexed = {item['id']: item for item in lock['artifacts']}
    root.mkdir(parents=True, exist_ok=True)
    for key in keys:
        filename, url = SPECS[key]
        path = root / filename
        if key in indexed:
            if artifact_record(path) != {field: indexed[key][field] for field in ('bytes', 'sha256')}:
                raise ValueError(f'Pinned input changed: {key}')
            print(f'{key}: pinned, unchanged', flush=True)
            continue
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'AtlasOfHumanity-research/0.1'})
            with urllib.request.urlopen(request, timeout=45) as response:
                content = response.read(40_000_001)
                if len(content) > 40_000_000:
                    raise ValueError('Candidate exceeds 40 MB bounded acquisition limit')
                content_type = response.headers.get('Content-Type', '')
                if filename.endswith(('.zip', '.xlsx')) and not content.startswith(b'PK'):
                    raise ValueError(f'Expected ZIP container, received {content_type}')
                if filename.endswith('.json'):
                    json.loads(content)
                path.write_bytes(content)
                item = {'id': key, 'path': str(path), 'url': url, 'resolved_url': response.url,
                        'retrieved_at': now, 'content_type': content_type, **artifact_record(path)}
                lock['artifacts'].append(item)
                indexed[key] = item
                print(f'{key}: acquired {len(content)} bytes', flush=True)
        except Exception as error:
            lock['attempts'].append({'id': key, 'url': url, 'attempted_at': now, 'error': str(error)})
            print(f'{key}: unresolved {error}', flush=True)
        write_json(lock_path, lock)
    return {'acquired': len(lock['artifacts']), 'attempts': len(lock['attempts'])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keys', nargs='*', choices=list(SPECS))
    args = parser.parse_args()
    print(json.dumps(acquire(args.keys or list(SPECS))))


if __name__ == '__main__':
    main()
