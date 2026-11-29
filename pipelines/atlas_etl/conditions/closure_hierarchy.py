"""Add exact reviewed products to the existing ledger without deleting unfinished scope."""
from __future__ import annotations
import copy

BINDINGS = {
 'child_survival':['child_mortality'], 'maternal_mortality':['maternal_mortality'],
 'water':['basic_water','safe_water'], 'sanitation':['basic_sanitation','safe_sanitation'],
 'personal_autonomy':['v2cldmovem_ord','v2cldmovew_ord'],
 'life_expectancy':['clio_life'], 'population_by_area':['clio_population','equinox_population'],
 'historical_economic_context':['clio_gdp'], 'historical_conflict_context':['clio_internal_conflict','clio_international_conflict'],
 'historical_institutional_features':['clio_recruitment','equinox_executive_government','equinox_executive_external','equinox_impeachment','equinox_equality_ideology'],
 'ancient_religious_practices':['equinox_divine_rulers','equinox_divine_legitimation'],
 'gridded_settlement':['hyde_urban'],
}
SESHAT_GAPS = {
 'freedom_from_servitude':'Evidence gap: the reviewed public canonical selection does not establish general freedom from servitude. Wartime enslavement is a different scope; needs dated, group-specific source annotations.',
 'group_legal_status':'Evidence gap: ideology about equality is published as context, but does not establish actual legal personhood by sex, class or status. Need dated legal-status annotations.',
 'access_to_justice':'Evidence gap: legal codes, judges and courts are published. Their presence does not establish who could obtain fair justice; needs group-specific access evidence.',
 'public_expression':'Evidence gap: no reviewed direct measure of ordinary people’s freedom of discussion in this canonical selection. Requires source-coded historical annotations.',
 'participatory_body':'Evidence gap: executive constraints are published, but do not identify a participatory assembly. Requires dated body identity and composition.',
 'participatory_power':'Evidence gap: executive constraints do not establish the authority of a representative body. Requires body-specific power and enforcement evidence.',
 'participatory_selection':'Evidence gap: no reviewed historical body-selection procedure in this canonical selection; requires appointment/election/lot/heredity annotations.',
 'participatory_inclusion':'Evidence gap: no reviewed historical inclusion denominator. Requires eligibility/exclusion by sex, class, citizenship and legal status.',
 'personal_autonomy':'Evidence gap: modern sex-specific movement measures are published. Ancient movement, family choice, privacy and property protections need separately dated evidence.',
 'material_entitlements':'Evidence gap: public-goods ideology and food stores do not establish enforceable entitlements or equal access. Needs legal/practice-specific annotations.',
 'subsistence_organization':'Semantic review: modeled agricultural yield and land-use shares do not determine a population’s complete subsistence mix. Requires explicit activity codes and a geographic crosswalk.',
}

def build(manifest: dict, catalog: list) -> dict:
    h=copy.deepcopy(manifest['research_hierarchy']);h.update(id='human-conditions-hierarchy-v3',version='3.0.0')
    leaves={i['id']:i for d in h['domains'] for s in d['subdomains'] for i in s['indicators']}
    refs={c['metric_id']:c for c in catalog}
    for iid,slugs in BINDINGS.items():
        i=leaves[iid]; products={p['source_id']:p for p in i['products']}
        for slug in slugs:
            c=refs['condition:'+slug]
            for src in c['sources']:
                p=products.setdefault(src['registry_id'],{'source_id':src['registry_id'],'metric_ids':[],'dataset_ids':[],'release_ids':[],'role':''})
                if c['metric_id'] not in p['metric_ids']:p['metric_ids'].append(c['metric_id'])
                p['acquired']=True
                p['role']='Reviewed source-native records. Expand the linked measure for units, original codes, dates, source rows and limitations.'
        i['products']=list(products.values());i['source_ids']=list(products)
        i['gap_note']='Selected products are published as independent source evidence. Missing years, disputed records and unmatched geography remain visible; no automatic cross-source blending or index value.'
    # Repair missing bindings for products already delivered, without re-downloading them.
    for p in leaves['settlement']['products']:
        if p['source_id']=='reba_historical_urban_population':
            p['release_ids']=['reba-modelski-ancient-v2'];p['role']='Ancient city population points at their published dates; no national urbanization ratio inferred.'
        elif p['source_id']=='ghsl_ghs_pop':
            p['release_ids']=['ghsl-ghs-pop-r2023a'];p['role']='Modeled spatial concentration of resident population, in five-year grids. Population grids alone do not classify urban status or imply a national urbanization rate.'
    for iid,i in leaves.items():
        for p in i['products']:
            for field in ['metric_ids','dataset_ids','release_ids']:p[field]=list(dict.fromkeys(p[field]))
            sid=p['source_id']
            if sid=='seshat' and iid in SESHAT_GAPS:p['issue']=SESHAT_GAPS[iid]
            if sid=='world_religion_project':p['issue']='Permission required: COW’s published data-use terms prohibit third-party redistribution without written permission. Local acquired data remains available for research; no public bundle.'
            if sid=='comparative_constitutions_project':p['issue']='Terms unresolved: the download page distinguishes copyrighted constitutional texts but does not specify redistribution terms for this coded export. Need dataset-specific permission or a license statement; local files/codebook are acquired.'
            if sid=='clio_infra' and p['metric_ids']:
                p['issue']='Published on fixed modern-2012 statistical supports, independently of OWID/Maddison and political boundaries. Numeric-code gaps remain unplaced; no annual interpolation or cross-release concatenation.'
            if sid=='seshat' and p['metric_ids']:
                p['issue']='Canonical Equinox facts published with exact polity IDs and NGA reference markers. Source alternatives and explicit date/range interpretation decisions remain visible; period summaries are not annual measurements.'
            if sid=='hyde' and iid=='gridded_land_use':p['issue']='Acquisition blocked in this session: automated provider access denied and the ordinary-browser cropland download timed out at 120 seconds. Need completed cropland/grazing NetCDF downloads; population/urban files do not complete land-use grids.'
            if sid=='hyde' and iid=='gridded_settlement':p['issue']='All 128 urban-population model snapshots published in aligned one-degree bins. Urban people are a subset, never added to total population. Built-up area and alternative scenarios remain separate future products.'
    h['index_design']['note']='Evidence → source-specific measures → subdomains → domain indices → a possible Human Progress summary. No composite values are computed. Population, geography and religious affiliation are descriptive context. Modern shared-year readiness is audited separately from deep-history evidence.'
    h['index_design']['requirements']=[
        'Fix the first version’s domains, measure definitions, directions, normalization anchors and weights; publish these normative choices as a versioned recipe.',
        'Use a reviewed geography crosswalk and the correct population or exposure denominator for each measure. Never treat a reference marker as a territorial allocation.',
        'Preserve exact dates and source vintages. Interpolate only short, stable-support gaps under metric-specific rules with endpoint IDs, assumptions and maximum gaps.',
        'Report domain coverage and unknown weight. Do not silently redistribute missing weight or publish complete-case trends that change population composition.',
        'Carry reported bounds, source disagreements and model uncertainty separately; test sensitivity to weights and historical assumptions.',
        'Validate ancient evidence-to-measure models and geographic supports before extending composite scores into deep time. Sparse samples and institutional proxies remain evidence, not universal annual scores.',
    ]
    return h
