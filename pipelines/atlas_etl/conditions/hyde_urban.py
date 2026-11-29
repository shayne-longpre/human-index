"""All HYDE baseline urban counts, in conservative one-degree, per-year files."""
from __future__ import annotations
import csv
import gzip
import io
import json
from pathlib import Path
import numpy as np
import rasterio
from ..core import artifact_record, sha256, write_json
from ..hyde_population import aggregate_aligned, atlas_year, ROOT
from .common import dataset

LOCK=Path('data/registry/hyde-urban-lock.json')
RAW=Path('data/raw/hyde/3.5/2026-11-28/urban_population.nc')

def record():
    parent=json.loads(Path('data/registry/hyde-population-lock.json').read_text())
    license=next(a for a in parent['artifacts'] if a['filename']=='License.txt')
    d={'schema_version':'1.0.0','license':'CC BY 4.0','license_artifact':license,
       'artifacts':[{'id':'hyde35_urban_population_nc','path':str(RAW),'url':ROOT+'original/gbc2025_7apr_base/NetCDF/urban_population.nc',
                    'retrieved_at':'2026-11-28','access_method':'ordinary_provider_browser_download',**artifact_record(RAW)}],
       'attempts':[{'file':'cropland.nc','date':'2026-11-28','result':'Browser download timed out after 120000 ms; not acquired. Automated directory fetch returned Anubis access denied; no bypass attempted.'},
                   {'file':'grazing_land.nc','date':'2026-11-28','result':'Background browser download attempt did not produce a verified local file; not acquired.'},
                   {'file':'urbc_c.txt','date':'2026-11-28','result':'Browser download timed out after 45000 ms; no independent urban control table claimed acquired.'}]}
    if LOCK.exists() and json.loads(LOCK.read_text())!=d:raise ValueError('Refusing changed urban source lock')
    write_json(LOCK,d)

def derive(output: Path) -> list[dict]:
    lock=json.loads(LOCK.read_text());a=lock['artifacts'][0];path=Path(a['path'])
    if artifact_record(path)!={k:a[k] for k in ('bytes','sha256')}:raise ValueError('Changed urban NetCDF')
    pop=next(a for a in json.loads(Path('data/registry/hyde-population-lock.json').read_text())['artifacts'] if a['filename']=='population.nc')
    if artifact_record(Path(pop['path']))!={k:pop[k] for k in ('bytes','sha256')}:raise ValueError('Changed baseline population')
    src={'id':a['id'],'registry_id':'hyde','label':'HYDE 3.5 · baseline urban population',
         'citation':'Klein Goldewijk and Beusen, HYDE 3.5 gbc2025_7apr_base, urban_population.nc; native historical reconstruction retained.',
         'license':'CC BY 4.0, current pinned provider notice. Embedded NetCDF still says CC BY 3.0 / HYDE3.4; retained in metadata.',
         'url':a['url'],'artifact':{k:a[k] for k in ('bytes','sha256')}}
    data=dataset('hyde_urban','HYDE modeled urban population','modeled urban people per 1° bin','population',
        'Source-modeled urban residents, a subset of the baseline total. Native counts summed into aligned one-degree bins; not a city footprint, national urbanization rate or inferred historical rights/health value.',[src])
    output.mkdir(parents=True,exist_ok=True);files={};artifacts={};years=[];audits=[];maximum=0
    with rasterio.open(path) as raster,rasterio.open(pop['path']) as total:
        if (raster.width,raster.height,raster.count,raster.nodata)!=(4320,2160,128,-9999):raise ValueError('Urban raster shape changed')
        if raster.tags().get('urban_population#units')!='capita':raise ValueError('Urban units changed')
        if tuple(raster.transform)!=tuple(total.transform) or raster.shape!=total.shape:raise ValueError('Urban/total grids not aligned')
        for band in raster.indexes:
            source_year=int(raster.tags(band)['NETCDF_DIM_time'])/365+1
            if source_year!=int(source_year) or raster.tags(band)['NETCDF_DIM_time']!=total.tags(band)['NETCDF_DIM_time']:raise ValueError('Unmatched urban date')
            source_year=int(source_year);year=atlas_year(source_year);years.append(year)
            raw=raster.read(band);total_raw=total.read(band);valid=raw!=raster.nodata
            if not np.array_equal(valid,total_raw!=total.nodata):raise ValueError('Urban mask differs from total mask')
            # Float32 rounding permits only relative numerical tolerance, never a substantive urban excess.
            if np.any(raw[valid]-total_raw[valid]>np.maximum(.01,total_raw[valid]*1e-6)):raise ValueError('Urban counts exceed total population')
            counts,coverage,audit=aggregate_aligned(raw,raster.nodata)
            cells=[[int(col),int(row),float(counts[row,col])] for row,col in np.argwhere(coverage>0)]
            maximum=max(maximum,float(counts.max()))
            transform={'id':'hyde-urban-aligned-bins-v1','version':'1.0.0','parameters':{
                'source_band':band,'native_variable':'urban_population','source_year_as_written':source_year,'source_sha256':a['sha256'],
                'total_population_comparison_sha256':pop['sha256'],'interpolation':'none; exact source snapshot years',
                'native_cell_locator':'urban_population[time=source_band-1, north_up_row=12*bin_row+i, column=12*bin_column+j], i,j=0..11; NODATA excluded',
                'native_resolution_degrees':1/12,'display_grid_degrees':1,'population_assignment':'none',**audit}}
            coverage_dict={'known_values':len(cells),'source_rows':len(cells),'support_count':len(cells),'start_year':year,'end_year':year,'inferred_values':0}
            shard={**data,'kind':'condition_grid','year':year,'source_date_label':f'{abs(source_year)} BCE' if source_year<0 else 'c. era boundary (source 0 AD)' if source_year==0 else f'{source_year} CE',
                'grid_degrees':1,'cells':cells,'coverage':coverage_dict,'transform':transform}
            stem=f'hyde-urban-{year}';jp=output/f'{stem}.json.gzip';cp=output/f'{stem}.csv.gzip'
            jp.write_bytes(gzip.compress((json.dumps(shard,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode(),mtime=0))
            text=io.StringIO();writer=csv.writer(text,lineterminator='\n');writer.writerow(['atlas_year','source_year_as_written','source_band','bin_column','bin_row','modeled_urban_people','source_sha256'])
            writer.writerows([year,source_year,band,*cell,a['sha256']] for cell in cells);cp.write_bytes(gzip.compress(text.getvalue().encode(),mtime=0))
            files[str(year)]={'data_file':f'conditions/r20/{jp.name}','download_file':f'conditions/r20/{cp.name}'}
            artifacts.update({f'conditions/{p.name}':artifact_record(p) for p in [jp,cp]});audits.append({'year':year,**audit})
        data['source_metadata']=raster.tags()
    data['display_domain']=[0,maximum]
    # One scale for the entire product, also present in standalone downloadable snapshots.
    for files_for_year in files.values():
        jp=output/Path(files_for_year['data_file']).name
        shard=json.loads(gzip.decompress(jp.read_bytes()))
        shard['display_domain']=data['display_domain']
        jp.write_bytes(gzip.compress((json.dumps(shard,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode(),mtime=0))
        artifacts[f'conditions/{jp.name}']=artifact_record(jp)
    data['coverage']={'known_values':sum(a['covered_bin_count'] for a in audits),'source_rows':sum(a['covered_bin_count'] for a in audits),
        'support_count':max(a['covered_bin_count'] for a in audits),'start_year':min(years),'end_year':max(years),'inferred_values':0}
    data['transform']['parameters']={'input_sha256':a['sha256'],'resolution':'Aligned 12×12 native cells into 1° bins; sum counts without smoothing',
        'interpolation':'none','date_policy':'HYDE BCE astronomical conversion; source 0 AD remains an explicitly approximate era-boundary anchor',
        'mask_policy':'Native valid zero retained; NODATA excluded, all years compared against baseline total population',
        'maximum_absolute_conservation_residual_people':max(abs(a['floating_point_residual_people']) for a in audits),
        'independent_control_totals':'Not acquired; native-cell conservation and per-cell urban<=total baseline checked instead.'}
    # Small metadata file also represents an empty, unsupported selected year.
    index=output/'hyde_urban.json.gzip';index.write_bytes(gzip.compress((json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode(),mtime=0))
    audit_path=output/'hyde-urban-audit.json';write_json(audit_path,{'years':audits,'source':a,'year_files':files})
    artifacts.update({f'conditions/{index.name}':artifact_record(index),f'conditions/{audit_path.name}':artifact_record(audit_path)})
    return [{'metric_id':data['metric_id'],'label':data['label'],'unit':data['unit'],'domain':data['domain'],'definition':data['definition'],
        'sources':[src],'coverage':data['coverage'],'available_years':years,'display_domain':data['display_domain'],'category_labels':None,'default_window':0,
        'data_file':f'conditions/{index.name}','download_file':f'conditions/{audit_path.name}','year_files':files,'artifacts':artifacts}]

if __name__=='__main__':
    record();out=Path('data/derived/integration-closure');catalog=derive(out);write_json(out/'catalog-hyde.json',catalog)
    print(json.dumps(catalog[0]['coverage']))
