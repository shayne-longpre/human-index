import { describe, expect, it } from 'vitest';
import { decodeConditionGrid, selectConditions, type ConditionGrid } from './conditions';

// Deliberately synthetic fixture: decoder boundary cases, never served to the app.
function fixture():ConditionGrid {
  return {kind:'condition_grid',schema_version:'1.0.0',metric_id:'condition:fixture',label:'Synthetic test only',unit:'people',domain:'population',definition:'Test only',
    sources:[{id:'fixture',registry_id:'fixture',label:'Test',citation:'Synthetic',license:'Test',url:'https://example.test',artifact:{bytes:1,sha256:'a'.repeat(64)}}],
    supports:[],observations:[],year:0,source_date_label:'Approximate era boundary',grid_degrees:1,cells:[[0,0,0],[359,179,12]],
    transform:{id:'test-v1',version:'1',parameters:{source_band:1,native_variable:'urban_population'}},
    coverage:{known_values:2,source_rows:2,support_count:2,start_year:0,end_year:0,inferred_values:0}};
}
describe('selected-year source grids',()=>{
  it('preserves zero, locates native cells and never carries snapshots forward',()=>{
    const d=decodeConditionGrid(fixture());
    expect(d.observations[0].status).toBe('known');expect(d.observations[0].value).toBe(0);
    expect(d.supports.map(s=>s.point)).toEqual([[-179.5,89.5],[179.5,-89.5]]);
    expect(d.observations[1].original_record_locator).toContain('columns=4308:4319');
    expect(d.observations[0].derivation?.parameters.source_sha256).toBe('a'.repeat(64));
    expect(selectConditions(d,0)).toHaveLength(2);expect(selectConditions(d,1)).toEqual([]);
  });
  it('rejects duplicate, out-of-range and missing cells or source locators',()=>{
    for(const cells of [[[0,0,0],[0,0,1]],[[360,0,1]],[[0,180,1]],[[0,0,-9999]],[[0,0,NaN]]] as ConditionGrid['cells'][]){
      const d=fixture();d.cells=cells;expect(()=>decodeConditionGrid(d)).toThrow();
    }
    const d=fixture();delete d.transform.parameters?.source_band;expect(()=>decodeConditionGrid(d)).toThrow('source locator');
  });
});
