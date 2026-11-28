"""Keep nutritional prevalence, survey samples and archaeological proxies distinct."""
from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from pathlib import Path

import openpyxl

from .common import country_supports, dataset, finish, number, observation, pinned, source


def jme(output: Path) -> list[dict]:
    countries = country_supports()
    source_info = source('jme_2026_model', 'unicef_who_wb_jme', 'UNICEF–WHO–World Bank JME, March 2026',
        'UNICEF, WHO and World Bank: Joint Child Malnutrition Estimates, March 2026 country estimates workbook.',
        'CC BY 3.0 IGO; joint source attribution retained.', 'https://www.who.int/teams/nutrition-and-food-safety/monitoring-nutritional-status-and-food-safety-and-events/joint-child-malnutrition-estimates/latest-estimates')
    data = dataset('child_stunting', 'Child stunting', '% of children under five', 'health',
        'JME model-based prevalence of height-for-age below −2 SD of the WHO Child Growth Standards. Both-sex estimates, published bounds and sex breakdowns are retained; no all-age population weighting.',
        [source_info], display_domain=[0, 70])
    workbook = openpyxl.load_workbook(pinned('jme_2026_model')[0], read_only=True, data_only=True)
    supports = {}
    try:
        sheet = workbook['Stunting Prevalence']
        rows = iter(sheet.values)
        columns = list(next(rows))
        if columns[2:8] != ['ISO Code', 'Country or Area', 'Year', 'Both Sexes - Point Estimates', 'Both Sexes - Lower Limit', 'Both Sexes - Upper Limit']:
            raise ValueError('JME model columns changed')
        for locator, cells in enumerate(rows, 2):
            if not cells[2]:
                continue
            code, name, year = str(cells[2]), cells[3], int(cells[4])
            supports[code] = countries.get(code, {'id': code, 'label': name, 'kind': 'statistical_unit', 'point': None,
                                                  'placement_note': 'Source ISO support not in the reviewed reference marker catalog.'})
            data['observations'].append(observation(f'jme-stunting:{locator}', code, year, number(cells[5]), 'jme_2026_model', f'Stunting Prevalence!row-{locator}',
                lower=number(cells[6]), upper=number(cells[7]), evidence_kind='source_model',
                attributes={'sex': 'Both sexes', 'age': 'under five', 'bounds_semantics': 'Published JME model interval; retained without recomputation.',
                    'male': {'value': number(cells[8]), 'lower': number(cells[9]), 'upper': number(cells[10])},
                    'female': {'value': number(cells[11]), 'lower': number(cells[12]), 'upper': number(cells[13])},
                    'source_note': cells[14], 'note_1': 'If note 1 applies: latest model input predates 2000; interpret with caution.'}))
    finally:
        workbook.close()
    data['supports'] = list(supports.values())
    results = [finish(data, output)]
    survey_source = source('jme_2026_survey', 'unicef_who_wb_jme', 'JME age-adjusted survey estimates, March 2026',
        'UNICEF–WHO–World Bank JME March 2026 survey workbook, Age-Adjusted sheet; underlying survey citations preserved.',
        'CC BY 3.0 IGO; joint and underlying survey attribution retained.', source_info['url'])
    data = dataset('child_wasting', 'Child wasting', '% of children under five', 'health',
        'JME age-adjusted survey prevalence of weight-for-height below −2 SD. Surveys and fieldwork periods remain distinct. No annual interpolation, duplicate averaging or all-age population weighting.',
        [survey_source], display_domain=[0, 30])
    workbook = openpyxl.load_workbook(pinned('jme_2026_survey')[0], read_only=True, data_only=True)
    supports = {}
    try:
        rows = iter(workbook['Age-Adjusted'].values)
        columns = list(next(rows))
        if columns[22] != 'Wasting' or columns[17] != 'Stratifier':
            raise ValueError('JME survey columns changed')
        notes = {str(row[0]): row[1] for row in list(workbook['Notes'].values)[1:] if row[0]}
        for locator, cells in enumerate(rows, 2):
            if not cells[0]:
                continue
            if cells[17] != 'Total':
                raise ValueError('Age-Adjusted sheet changed its population universe')
            code, name, year = cells[0], cells[1], math.floor(float(cells[3]) + 0.5)
            supports[code] = countries.get(code, {'id': code, 'label': name, 'kind': 'statistical_unit', 'point': None, 'placement_note': 'Unplaced source support.'})
            attributes = dict(zip(columns, cells))
            attributes['date_note'] = 'Display uses the source reference year rounded to an integer; survey and fieldwork dates above remain authoritative.'
            data['observations'].append(observation(f'jme-wasting:{locator}', code, year, number(cells[22]), 'jme_2026_survey', f'Age-Adjusted!row-{locator}',
                evidence_kind='source_observation', attributes=attributes))
        data['source_notes'] = notes
    finally:
        workbook.close()
    data['supports'] = list(supports.values())
    results.append(finish(data, output))
    return results


def food_security(output: Path) -> list[dict]:
    results = []
    countries = country_supports()
    for slug, key, title in [
        ('undernourishment', 'fao_undernourishment_wdi', 'Undernourishment'),
        ('food_insecurity', 'fao_food_insecurity_wdi', 'Moderate or severe food insecurity'),
    ]:
        raw = json.loads(pinned(key)[0].read_text())
        if raw[0]['pages'] != 1 or raw[0]['total'] != len(raw[1]):
            raise ValueError('FAO/WDI response is incomplete')
        meta_key = key.replace('_wdi', '_metadata')
        metadata = json.loads(pinned(meta_key)[0].read_text())[1][0]
        data = dataset(slug, title, '% of population', 'economics', metadata['sourceNote'],
            [source(key, 'fao_food_security', 'FAO food security indicators via WDI',
                    f'FAO; World Bank WDI indicator {metadata["id"]}. Source reporting years retained.', 'World Bank data terms / CC BY 4.0 with FAO attribution.',
                    f'https://data.worldbank.org/indicator/{metadata["id"]}')], display_domain=[0, 100])
        supports = {}
        excluded = 0
        for locator, row in enumerate(raw[1], 1):
            code = row['countryiso3code']
            if code not in countries:
                excluded += 1
                continue
            supports[code] = countries[code]
            value = row['value']
            record = observation(f'{slug}:{locator}', code, int(row['date']), value, key, f'data[{locator - 1}]::{metadata["id"]}',
                evidence_kind='source_model' if slug == 'undernourishment' else 'source_estimate',
                attributes={'reporting_year': row['date'], 'source_indicator': metadata['id'], 'decimal': row['decimal'],
                    'period_note': 'Source reporting year; no Atlas annualization or interpolation.'})
            if slug == 'undernourishment' and value == 2.5:
                record.update(value=None, lower=0, upper=2.5, status='known', evidence_kind='atlas_inference',
                    derivation={'id': 'fao-reporting-floor-bound-v1', 'version': '1.0.0',
                        'input_ids': [f'{key}::data[{locator - 1}]', meta_key],
                        'parameters': {'reported_value': 2.5, 'lower': 0, 'upper': 2.5},
                        'rationale': 'WDI explicitly says 2.5 may signify below 2.5%; preserve the reported value and represent all compatible nonnegative values, including 2.5. This is a reporting bound, not a confidence interval.'})
                record['attributes']['source_reported_value'] = 2.5
            data['observations'].append(record)
        data['supports'] = list(supports.values())
        data['transform']['parameters'] = {'excluded_aggregate_or_unreviewed_support_rows': excluded, 'country_filter': 'Exact ISO IDs in pinned World Bank nonaggregate country metadata', 'interpolation': 'none'}
        results.append(finish(data, output))
    return results


def archaeology(output: Path) -> list[dict]:
    archive = zipfile.ZipFile(pinned('parkinson_data')[0])
    sources = [source('parkinson_data', 'parkinson_bioarchaeology', 'Parkinson (2026) bioarchaeological datasets',
        'Parkinson, E.W. (2026), supplementary datasets v1, DOI 10.5281/zenodo.18999959; original sample references retained.',
        'CC BY 4.0', 'https://doi.org/10.5281/zenodo.18999959')]
    results = []
    specs = [
        ('skeletal_stature', 'Archaeological adult stature', 'cm', '02_Body_size_data.csv', 'Stature', 'Site', [130, 190]),
        ('dietary_carbon', 'Ancient diet · carbon isotope', 'δ13C ‰', '03_Human_Isotopes.csv', 'C13', 'Site_name', [-25, -5]),
        ('dietary_nitrogen', 'Ancient diet · nitrogen isotope', 'δ15N ‰', '03_Human_Isotopes.csv', 'N15', 'Site_name', [0, 20]),
    ]
    for slug, label, unit, member, value_field, site_field, domain in specs:
        meaning = ('Adult skeletal stature estimates reflect genetics, growth environment, disease and nutrition; no conversion to a malnutrition prevalence or welfare score.' if slug == 'skeletal_stature'
                   else 'Human skeletal isotope measurements inform diet composition in ecological context; no conversion to calories, hunger, malnutrition or a rights/progress score.')
        data = dataset(slug, label, unit, 'health', meaning, sources, display_domain=domain, default_window=500)
        supports = {}
        rows = list(csv.DictReader(io.StringIO(archive.read(member).decode('utf-8-sig'))))
        for locator, row in enumerate(rows, 2):
            # Source coordinates are preserved row by row. Equal names alone never merge samples.
            support_id = f'{slug}-sample:{locator}'
            try:
                lat, lon = number(row['Latitude']), number(row['Longitude'])
            except ValueError:
                lat, lon = None, None
                row['placement_issue'] = 'Malformed source coordinate; marker withheld, original strings retained.'
            if (lat is not None and not -90 <= lat <= 90) or (lon is not None and not -180 <= lon <= 180):
                raise ValueError('Source sample coordinates outside WGS84 domain')
            bp = float(row['YearsBP'])
            year = math.floor(1950 - bp + 0.5)
            supports[support_id] = {'id': support_id, 'label': row[site_field].strip(), 'kind': 'site_sample',
                'point': [lon, lat] if lat is not None and lon is not None else None,
                'placement_note': 'Source site coordinates, possibly rounded; a sampled individual is not a population or territorial mean.'}
            data['observations'].append(observation(f'{slug}:{locator}', support_id, year, number(row[value_field]), 'parkinson_data', f'Parkinson_2026.zip::{member}::row-{locator}',
                temporal_basis='approximate_date', evidence_kind='source_estimate' if slug == 'skeletal_stature' else 'source_observation',
                attributes={**row, 'chronology': 'Source YearsBP referenced to 1950 CE, rounded only for the display year; original YearsBP retained. No dating uncertainty invented.'}))
        data['supports'] = list(supports.values())
        data['transform']['parameters'] = {'chronology': 'astronomical_year = round_half_up(1950 - YearsBP)',
            'view_window': '500-year viewing window only; nearby samples are not carried forward or interpolated', 'aggregation': 'none'}
        results.append(finish(data, output))
    archive.close()
    return results


def derive(output: Path) -> list[dict]:
    return jme(output) + food_security(output) + archaeology(output)
