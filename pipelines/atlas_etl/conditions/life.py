"""Source-specific life expectancy and three explicitly scoped ancient reconstructions."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from ..core import artifact_record
from .common import ROOT, astronomical, country_supports, dataset, finish, observation, pinned, source


def derive(output: Path) -> list[dict]:
    lock = json.loads(Path('data/registry/owid-life-expectancy-lock.json').read_text())
    artifact = next(r for r in lock['artifacts'] if r['id'] == 'owid_life_expectancy_csv')
    path = Path(artifact['path'])
    if artifact_record(path) != {k: artifact[k] for k in ('bytes', 'sha256')}:
        raise ValueError('Pinned OWID life input changed')
    lineage_path, lineage_artifact = pinned('owid_life_lineage')
    lineage = {(r['country'], int(r['year'])): r for r in csv.DictReader(lineage_path.open())}
    sources = [{
        'id': artifact['id'], 'registry_id': 'owid_life_expectancy', 'label': 'OWID long-run life expectancy',
        'citation': 'Riley (2005); Zijdeman et al. (2015); HMD (2025); UN WPP (2024), processed by Our World in Data.',
        'license': 'OWID CC BY 4.0; HMD CC BY 4.0; Zijdeman CC0; UN CC BY 3.0 IGO; Riley original publication terms retained.',
        'url': 'https://ourworldindata.org/grapher/life-expectancy',
        'artifact': {k: artifact[k] for k in ('bytes', 'sha256')}, 'retrieved_at': artifact['retrieved_on'],
    }, source('eshed_2004_metadata', 'ancient_life_reconstructions', 'Eshed et al. (2004), southern Levant',
              'Eshed, Gopher, Gage & Hershkovitz (2004), American Journal of Physical Anthropology 124:315–329. DOI 10.1002/ajpa.10332.',
              'Published numerical findings with attribution; original article rights retained.', 'https://doi.org/10.1002/ajpa.10332'),
       source('bocquet_1997_metadata', 'ancient_life_reconstructions', 'Bocquet-Appel & Bacro (1997), Loisy-en-Brie',
              'Bocquet-Appel & Bacro (1997), American Journal of Physical Anthropology 102:569–575. PMID 9140546.',
              'Published numerical findings with attribution; original article rights retained.', 'https://pubmed.ncbi.nlm.nih.gov/9140546/')]
    data = dataset('historical_life', 'Life expectancy · historical evidence', 'years at birth', 'health',
        'Period life expectancy at birth. Compiler series, regional estimates and archaeological sample reconstructions remain separate supports; no global or cross-era average is constructed.',
        sources, display_domain=[0, 100], default_window=0)
    country = country_supports()
    supports = {}
    rows = list(csv.DictReader(path.open()))
    field = 'Life expectancy'
    if len(rows) != 21565 or len(lineage) != len(rows):
        raise ValueError('OWID source/lineage row count mismatch')
    for row_number, row in enumerate(rows, 2):
        year, value = int(row['Year']), float(row[field])
        original = lineage[(row['Entity'], year)]
        lineage_matches = math.isclose(value, float(original['life_expectancy_at_birth']), abs_tol=0.00501)
        code = row['Code']
        support_id = f'owid:{code or row["Entity"]}'
        marker = country.get(code)
        supports[support_id] = {'id': support_id, 'label': row['Entity'],
            'kind': 'statistical_unit' if marker else 'aggregate',
            'point': marker['point'] if marker else None,
            'placement_note': (marker['placement_note'] if marker else 'World/region or unresolved source support; not spatially allocated.')}
        data['observations'].append(observation(f'owid-life:{row_number}', support_id, year, value, artifact['id'], f'life-expectancy.csv::row-{row_number}',
            attributes={'source_component': original['source'] if lineage_matches else 'Compiler attribution differs in value; component unresolved',
                        'attribution_match': lineage_matches, 'lineage_reported_value': original['life_expectancy_at_birth'], 'candidate_component': original['source'], 'source_component_url': original['source_url'],
                        'compiler_code': code, 'lineage_artifact_sha256': lineage_artifact['sha256'],
                        'geography_note': 'Compiler country label; historical statistical boundaries are not reconstructed.'}))
    # These are compact factual extractions, not reproduced article text.
    eshed = json.loads((ROOT / 'eshed-2004.json').read_text())['resultList']['result'][0]
    if eshed['doi'] != '10.1002/ajpa.10332' or '24.6 vs. 25.5' not in eshed['abstractText']:
        raise ValueError('Ancient life evidence no longer matches the reviewed source')
    for slug, label, first, last, count, value in [
        ('natufian', 'Southern Levant · Natufian sample', -10500, -8300, 217, 24.6),
        ('neolithic', 'Southern Levant · Neolithic sample', -8300, -5500, 262, 25.5),
    ]:
        id = f'eshed-2004:{slug}'
        supports[id] = {'id': id, 'label': label, 'kind': 'regional_sample', 'point': [35.2, 32.0],
            'placement_note': 'Atlas approximate southern-Levant reference marker; not an excavation coordinate, territorial outline or sampled-population boundary.'}
        data['observations'].append(observation(id, id, astronomical(first), value, 'eshed_2004_metadata', f'PMID15252860::abstract::{slug}',
            end_year_exclusive=astronomical(last) + 1, temporal_basis='period_summary', evidence_kind='source_model',
            attributes={'sample_skeletons': count, 'source_date_label': f'{abs(first)}–{abs(last)} BC',
                'assumption': 'Source Siler life-table reconstruction assuming stationary populations. Period-wide archaeological sample; not an annual estimate or all residents.',
                'uncertainty': 'Not quantified in the reported finding; no Atlas confidence interval.',
                'chronology': 'Authors’ BC chronology retained; calibration basis is not reinterpreted.'}))
    bocquet = json.loads((ROOT / 'bocquet-1997.json').read_text())['resultList']['result'][0]
    if '25-28 years' not in bocquet['abstractText']:
        raise ValueError('Loisy-en-Brie reported range changed')
    id = 'bocquet-1997:loisy'
    supports[id] = {'id': id, 'label': 'Loisy-en-Brie · chamber sample', 'kind': 'site_sample', 'point': None,
                    'placement_note': 'Source names Loisy-en-Brie, France; exact excavation coordinate not verified.'}
    data['observations'].append(observation(id, id, astronomical(-2000), None, 'bocquet_1997_metadata', 'PMID9140546::abstract::life-expectancy',
        lower=25, upper=28, status='known', temporal_basis='approximate_date', evidence_kind='source_model',
        attributes={'sample_skeletons_approximate': 170, 'bounds_semantics': 'Reported reconstruction range, not a statistical confidence interval.',
                    'assumption': 'Source demographic reconstruction; date approximately 2000 BC. Not a national or world mean.'}))
    data['supports'] = list(supports.values())
    data['transform']['parameters'] = {'source_lineage_join': 'exact compiler entity, year and value matching within compiler lineage rounding to two decimals; one-to-one assertion',
        'ancient_date_rule': 'authors BC dates converted to astronomical years; period summaries remain period summaries',
        'interpolation': 'none: no reviewed constant-support model across the historical compiler source switches'}
    return [finish(data, output)]
