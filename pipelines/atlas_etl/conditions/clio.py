"""Clio's fixed-2012-territory compilations stay independent of modern releases."""
from __future__ import annotations
import json
from pathlib import Path
import openpyxl
from ..core import artifact_record, sha256
from .closure import acquired
from .common import country_supports, dataset, finish, observation

SPECS = {
    'life': ('clio_life_compact','Clio life expectancy','years at birth','health','Life expectancy at birth; archival Clio compilation with its own source vintages. No replacement or concatenation with OWID/WDI.'),
    'population': ('clio_infra_total_population_compact','Clio historical territorial population','thousands of inhabitants','population','Population estimated on modern 2012 territorial supports. Original thousands retained; no summation with overlapping polity estimates or HYDE.'),
    'gdp': ('clio_infra_gdp_per_capita_compact','Clio historical GDP per person','2011 international dollars per person','economics','Archival Clio/Maddison compilation. Separate vintage and PPP unit; no rebasing or concatenation with another GDP series.'),
    'internal_conflict': ('clio_infra_internal_conflict_compact','Clio internal conflict occurrence','source code','conflict','Source binary occurrence of internal conflict in the area of a modern 2012 country. Zero is a source-coded non-occurrence, not proof of complete conflict reporting.'),
    'international_conflict': ('clio_infra_international_conflict_compact','Clio international conflict occurrence','source code','conflict','Source binary occurrence of international conflict, including conflict between historical polities within a modern country. Not a count of deaths or wars.'),
    'recruitment': ('clio_infra_executive_recruitment_competitiveness_compact','Clio executive recruitment','source category','rights','Source Polity IV executive selection categories. Interruption, interregnum and transition codes remain distinct non-comparable states; not adult voting eligibility.'),
}

def derive(output: Path) -> list[dict]:
    lock=json.loads(Path('data/registry/candidate-source-lock.json').read_text())
    inputs={a['id']:a for a in lock['artifacts']}
    countries=country_supports()
    ne_path=Path('data/raw/natural_earth/v5.1.2/ne_110m_admin_0_countries.geojson')
    numeric={}
    for f in json.loads(ne_path.read_text())['features']:
        p=f['properties']; code=p['ISO_N3']; iso=p['ISO_A3']
        if str(code).isdigit() and iso in countries: numeric.setdefault(int(code),set()).add(iso)
    result=[]
    for slug,(key,label,unit,domain,definition) in SPECS.items():
        if slug=='life':path,artifact=acquired(key); metadata_key='clio_life_dataverse'
        else:path=Path(inputs[key]['path']);artifact=inputs[key];metadata_key=f'clio_{slug}_metadata'
        if artifact_record(path)!={k:artifact[k] for k in ('bytes','sha256')}:raise ValueError('Changed Clio input')
        metadata_path,metadata=acquired(metadata_key)
        if json.loads(metadata_path.read_text())['data']['latestVersion'].get('license',{}).get('name')!='CC0-1.0':raise ValueError('Unreviewed dataset terms')
        doc,documentation=acquired(f'clio_{slug}_documentation')
        book=openpyxl.load_workbook(path,read_only=True,data_only=True)
        sheet=book['Metadata'];sheet.reset_dimensions();meta={str(r[0]):r[1] for r in sheet.values if len(r)>1}
        src={'id':key,'registry_id':'clio_infra','label':label,'citation':meta['Text Citation'],
             'license':'CC0 1.0, dataset-specific Dataverse metadata; original author attribution retained.',
             'url':metadata['url'],'artifact':{k:artifact[k] for k in ('bytes','sha256')}}
        categories=({'0':'No occurrence coded by source','1':'Occurrence coded by source'} if 'conflict' in slug else
                    {'0':'Not applicable: unregulated recruitment or transition','1':'Selection / hereditary or designated','2':'Dual / transitional selection','3':'Competitive election','-66':'Foreign interruption','-77':'Interregnum','-88':'Institutional transition'} if slug=='recruitment' else None)
        data=dataset('clio_'+slug,label,unit,domain,definition,[src],category_labels=categories,display_domain=[0,100] if slug=='life' else None)
        supports={};sheet=book['Data Long Format'];sheet.reset_dimensions();rows=iter(sheet.values)
        if tuple(next(rows))!=('ccode','country.name','year','value'):raise ValueError('Clio schema changed')
        seen=set()
        for n,r in enumerate(rows,2):
            if all(v is None for v in r): continue
            if r[2] is None:raise ValueError('Missing Clio date')
            code=int(r[0]) if r[0] is not None else None
            sid=f'clio-2012:{code}' if code is not None else f'clio-{slug}-unresolved-row:{n}'
            year=int(r[2]);value=r[3]
            if r[2]!=year or (sid,year) in seen:raise ValueError('Non-integer or duplicate source year')
            seen.add((sid,year))
            matches=numeric.get(code,set());iso=next(iter(matches)) if len(matches)==1 else None
            supports[sid]={'id':sid,'label':str(r[1]),'kind':'statistical_unit' if code is not None else 'unresolved_statistical_unit','point':countries[iso]['point'] if iso else None,
                'placement_note':'Modern-2012 statistical support. Marker linked by exact source numeric/ISO numeric code via Natural Earth, not a historical jurisdiction.' if iso else 'No unique verified numeric-code reference marker; source unit retained in table.',
                'source_numeric_code':code,'reference_iso3':iso,'statistical_boundary_vintage':2012}
            status='unknown' if value is None else 'known';category=None
            if categories and value is not None:
                category=str(int(value))
                if value!=int(value) or category not in categories:raise ValueError('Unreviewed Clio source code')
                if slug=='recruitment' and value<=0:status='not_applicable'
                value=None
            data['observations'].append(observation(f'clio-{slug}:row-{n}',sid,year,value,key,f'{path.name}::Data Long Format!row-{n}',
                category=category,status=status,evidence_kind='source_coding' if categories else 'source_estimate',
                attributes={'source_country_code':code,'source_country_label':r[1],'source_value':r[3],
                    'boundary_vintage':2012,'metadata_sha256':metadata['sha256'],'documentation_sha256':documentation['sha256'],
                    'source_quality':'Mixed historical reconstructions, estimates and conjectures; no per-observation quality or statistical interval supplied in this export.'}))
        book.close();data['supports']=list(supports.values())
        data['transform']['parameters']={'source_sha256':artifact['sha256'],'metadata_sha256':metadata['sha256'],
            'documentation_sha256':documentation['sha256'],'numeric_reference_sha256':sha256(ne_path),
            'xlsx_dimension_policy':'Reset incorrect A1 worksheet dimensions; read actual cells without modifying source',
            'missingness':'Blank retained; negative institutional sentinels are not applicable, with original category preserved',
            'interpolation':'none; retain every source value and vintage independently','population_unit_conversion':'none'}
        if slug=='gdp':
            _, method=acquired('clio_gdp_methodology')
            data['transform']['parameters']['unit_reference']={'sha256':method['sha256'],'url':method['url'],
                'scope':'OECD How Was Life? Volume II, chapter 2: 2011 international-dollar numeraire with mixed PPP benchmarks. Not a uniform benchmark-price series or a unit conversion.'}
        result.append(finish(data,output))
    return result
