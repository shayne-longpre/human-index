"""Public Equinox canonical facts, with source IDs and source-date semantics intact."""
from __future__ import annotations
import io
import json
import re
import zipfile
from pathlib import Path
import openpyxl
from ..core import artifact_record
from ..stage_seshat_institutions import WORKBOOK_MEMBER
from .common import astronomical, dataset, finish, observation, pinned

FIELDS = {
    'Polity Population': ('equinox_population', 'Polity population · Equinox', 'population', 'persons', 'Source polity population estimates and ranges. Overlapping polities are not summed or allocated to a map boundary.'),
    'Constraint on executive by government': ('equinox_executive_government', 'Executive constraints · government', 'rights', 'source code', 'Documented constraints on the chief executive by government bodies; not proof of elections, popular participation or equitable enforcement.'),
    'Constraint on executive by non-government': ('equinox_executive_external', 'Executive constraints · outside government', 'rights', 'source code', 'Documented constraints on the chief executive by non-government actors; not a popular-participation or rights score.'),
    'Impeachment': ('equinox_impeachment', 'Impeachment institutions', 'rights', 'source code', 'Documented impeachment mechanism; presence does not establish effectiveness, democratic access or equal rights.'),
    'Rulers are gods': ('equinox_divine_rulers', 'Divinity attributed to rulers', 'religious_context', 'source code', 'Source-coded religious characterization of rulers; descriptive context with no better/worse ranking.'),
    'Rulers are legitimated by gods': ('equinox_divine_legitimation', 'Religious legitimation of rulers', 'religious_context', 'source code', 'Documented religious legitimation; does not imply restrictions on other religions.'),
    'Ideological reinforcement of equality': ('equinox_equality_ideology', 'Equality in normative ideology', 'rights', 'source code', 'Documented normative ideology concerning equality. Ideology is not evidence of actual legal equality or material entitlements.'),
}
CODES = {'present':'Present','absent':'Absent','inferred present':'Inferred present (source)',
         'inferred absent':'Inferred absent (source)','unknown':'Unknown','suspected unknown':'Suspected unknown'}

def source_date(value: object) -> int | None:
    if value is None: return None
    m = re.fullmatch(r'(\d+)(BCE|CE)', str(value).strip())
    if not m: raise ValueError(f'Unreviewed Equinox date {value!r}')
    year = int(m[1])
    return astronomical(-year if m[2] == 'BCE' else year)

def derive(output: Path, fields: dict | None = None) -> list[dict]:
    a = next(a for a in json.loads(Path('data/registry/candidate-source-lock.json').read_text())['artifacts'] if a['id']=='seshat_equinox_v1_archive')
    path = Path(a['path'])
    if artifact_record(path) != {k:a[k] for k in ('bytes','sha256')}: raise ValueError('Changed Equinox input')
    with zipfile.ZipFile(path) as z: raw = z.read(WORKBOOK_MEMBER)
    book = openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    def records(sheet):
        rows=iter(book[sheet].values); header=next(rows)
        return [(n,{k:v for k,v in zip(header,row) if k is not None}) for n,row in enumerate(rows,2)]
    polities={r['PolID']:(n,r) for n,r in records('Polities') if r.get('PolID')}
    ngas={r['NGA']:r for _,r in records('NGAs') if r.get('NGA')}
    all_rows=records('Equinox2020_CanonDat'); book.close()
    src={'id':a['id'],'registry_id':'seshat','label':'Seshat Equinox v1 · canonical facts',
         'citation':'Seshat Global History Databank, Equinox v1 public archive (2022), canonical observations; workbook cell and polity IDs retained.',
         'license':'CC BY-SA 4.0, public Seshat data terms; original source attributions retained.',
         'url':'https://seshatdatabank.info/datasets','artifact':{k:a[k] for k in ('bytes','sha256')}}
    results=[]
    for variable,(slug,label,domain,unit,definition) in (FIELDS if fields is None else fields).items():
        data=dataset(slug,label,unit,domain,definition,[src],category_labels=CODES if unit=='source code' else None)
        supports={};quarantine=[]
        for n,r in all_rows:
            if r['Variable'] != variable: continue
            decisions=[];date_label=None
            try:
                pn,polity=polities[r['Polity']]
                if n==17293 and r['Polity']=='InSataL' and r['Date.From']=='0CE' and r['Date.To']=='100CE':
                    a,b=0,100
                    date_label='c. era boundary (1 BCE–1 CE)–100 CE'
                    decisions.append({'rule':'reviewed-era-boundary','original_start':'0CE','possible_astronomical_start_years':[0,1],
                        'meaning':'Earliest possible boundary used for browsing; no exact year-zero claim.'})
                else:a,b=source_date(r['Date.From']),source_date(r['Date.To'])
                period=a is None and b is None
                if period: a,b=astronomical(polity['Start']),astronomical(polity['End'])
                elif a is not None and b is None: b=a
                elif a is None: raise ValueError('Only end date supplied')
                if a>b: raise ValueError('Reversed dates')
                raw_value=r['Value.From']; raw_to=r['Value.To']; value=None; lower=None;upper=None;category=None
                if isinstance(raw_value,(float,int)):
                    if raw_to is None or raw_to==raw_value: value=raw_value
                    elif isinstance(raw_to,(float,int)) and raw_to>=raw_value: lower,upper=raw_value,raw_to
                    elif isinstance(raw_to,(float,int)) and r.get('Value.Note')=='range':
                        lower,upper=raw_to,raw_value
                        decisions.append({'rule':'order-explicit-source-range','original_from':raw_value,'original_to':raw_to,
                            'meaning':'Source explicitly labels the two values a range. Order the endpoints without changing either number.'})
                    else: raise ValueError('Non-numeric range')
                elif raw_value in CODES:
                    if raw_to is not None and raw_to!=raw_value: raise ValueError('Category range or transition needs separate interpretation')
                    category=raw_value
                elif n in (1004,1005) and r.get('Value.Note')=='list' and isinstance(raw_value,str) and re.fullmatch(r'\d+-\d+',raw_value):
                    category=' or '.join(raw_value.split('-'))+' (source alternatives)'
                    decisions.append({'rule':'retain-list-alternatives','original_string':raw_value,'meaning':'Distinct alternative numbers; not a midpoint, continuous range or statistical interval.'})
                elif raw_value is not None: raise ValueError('Unreviewed value encoding')
            except (ValueError,KeyError) as error:
                quarantine.append({'locator':f'Equinox2020_CanonDat!row-{n}','reason':str(error),'raw':r});continue
            sid=r['Polity']; nga=ngas.get(polity['NGA'])
            supports[sid]={'id':sid,'label':polity['PolName'],'kind':'historical_polity',
                'point':[nga['Longitude'],nga['Latitude']] if nga and nga['Longitude'] is not None and nga['Latitude'] is not None else None,
                'placement_note':'Source NGA reference location linked through the workbook’s NGA key; not a polity extent or assertion that residents lived at the marker.',
                'source_nga':polity['NGA']}
            note=str(r.get('Value.Note',''));status='known'
            if 'disputed' in note: status='disputed'
            elif 'uncertain' in note: status='uncertain'
            elif note=='list' and category and 'source alternatives' in category:status='uncertain'
            elif category in ['unknown','suspected unknown']: status='unknown'
            elif all(x is None for x in (value,lower,upper,category)): status='uncoded'
            derivation={'id':'equinox-polity-context-v1','version':'1.0.0','input_ids':[f'{src["id"]}::Equinox2020_CanonDat::{n}',f'{src["id"]}::Polities::{pn}'],
                'parameters':{'polity_id':sid,'source_start':polity['Start'],'source_end':polity['End']},
                'rationale':'Undated source fact attached to its source polity period for browsing; no assertion of continuous annual presence.'} if period else None
            if decisions:
                derivation={'id':'equinox-reviewed-cells-v1','version':'1.0.0',
                    'input_ids':derivation['input_ids'] if derivation else [f'{src["id"]}::Equinox2020_CanonDat::{n}'],
                    'parameters':{'decisions':decisions,**({'period_context':derivation['parameters']} if derivation else {})},
                    'rationale':'Explicit source-cell interpretations; original values and date strings retained unchanged. Any undated fact remains polity-period context, not an annual measurement.'}
            data['observations'].append(observation(f'{slug}:{n}',sid,a,value,src['id'],f'{WORKBOOK_MEMBER}::Equinox2020_CanonDat!row-{n}',
                end_year_exclusive=b+1,lower=lower,upper=upper,category=category,status=status,
                temporal_basis='period_summary' if period else 'source_valid_interval',
                evidence_kind='source_inference' if category and category.startswith('inferred') else 'source_coding',
                attributes={**r,'polity_metadata':polity,'bounds_semantics':'Source coded range, not a statistical confidence interval.',
                    **({'date_label':date_label} if date_label else {}),
                    'date_semantics':'Polity-period context only' if period else 'Explicit source date; a single source date is not carried forward.'},
                **({'derivation':derivation} if derivation else {})))
        data['supports']=list(supports.values());data['quarantined_records']=quarantine
        data['transform']['parameters']={'archive_sha256':src['artifact']['sha256'],'sheet':'Equinox2020_CanonDat',
            'variable':variable,'geography':'Exact workbook polity and NGA keys, independent of Polaris IDs',
            'code_policy':'Original present/absent/inferred/unknown states; disputed and uncertain flags retained',
            'interpolation':'none; model-imputed Equinox sheets are not used', 'public_terms_sha256':pinned('seshat_terms')[1]['sha256']}
        results.append(finish(data,output))
    return results
