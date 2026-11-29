import { validateEvidenceClaim, type EvidenceClaim } from './evidence';

export interface ResearchIndicator {
  id: string;
  label: string;
  source_ids: string[];
  metric_id?: string;
  dataset_id?: string;
  vocabulary_id?: string;
}

export interface ResearchHierarchy {
  id: string;
  version: string;
  status: 'research_framework';
  index_design: { status: 'not_computed' | 'pilot'; note: string; requirements: string[] };
  domains: Array<{
    id: string; label: string; role: 'index_candidate' | 'context';
    subdomains: Array<{ id: string; label: string; indicators: ResearchIndicator[] }>;
  }>;
  vocabularies: Array<{ id: string; label: string; codes: Array<{ id: string; label: string }> }>;
}

/** One primary parent per indicator prevents accidental double counting in a future index. */
export function validateResearchHierarchy(hierarchy: ResearchHierarchy): void {
  const ids = new Set<string>();
  const add = (id: string) => {
    if (!id || ids.has(id)) throw new Error(`Duplicate or empty hierarchy identity: ${id}`);
    ids.add(id);
  };
  const vocabularies = new Map(hierarchy.vocabularies.map((vocabulary) => [vocabulary.id, vocabulary]));
  if (vocabularies.size !== hierarchy.vocabularies.length) throw new Error('Duplicate vocabulary');
  for (const vocabulary of hierarchy.vocabularies) {
    if (!vocabulary.codes.length || new Set(vocabulary.codes.map((code) => code.id)).size !== vocabulary.codes.length) {
      throw new Error(`Invalid vocabulary: ${vocabulary.id}`);
    }
  }
  for (const domain of hierarchy.domains) {
    add(domain.id);
    for (const subdomain of domain.subdomains) {
      add(subdomain.id);
      for (const indicator of subdomain.indicators) {
        add(indicator.id);
        if (indicator.vocabulary_id && !vocabularies.has(indicator.vocabulary_id)) throw new Error('Unknown vocabulary');
      }
    }
  }
  if (!['not_computed','pilot'].includes(hierarchy.index_design.status)) throw new Error('No index calculation contract is published');
}

export interface HistoricalResearchClaim extends EvidenceClaim {
  subject: {
    group: string;
    aspect: 'law' | 'practice' | 'institutional_form' | 'outcome';
    scope_note: string;
  };
}

/** Validate a narrow claim; this does not infer a polity label from a voting percentage. */
export function validateHistoricalResearchClaim(claim: HistoricalResearchClaim, hierarchy: ResearchHierarchy): void {
  validateResearchHierarchy(hierarchy);
  validateEvidenceClaim(claim);
  const indicator = hierarchy.domains.flatMap((domain) => domain.subdomains)
    .flatMap((subdomain) => subdomain.indicators).find((item) => item.id === claim.metric_id);
  if (!indicator || !claim.subject?.group || !claim.subject.scope_note
    || !['law', 'practice', 'institutional_form', 'outcome'].includes(claim.subject.aspect)) {
    throw new Error('Historical claims need a defined indicator, group, aspect and scope');
  }
  if (indicator.vocabulary_id) {
    if (claim.value.kind !== 'category_set' || claim.value.vocabulary_id !== indicator.vocabulary_id) {
      throw new Error('Historical category must use its reviewed vocabulary');
    }
    const codes = new Set(hierarchy.vocabularies.find((item) => item.id === indicator.vocabulary_id)!.codes.map((item) => item.id));
    if (claim.value.possible_codes.some((code) => !codes.has(code))) throw new Error('Unknown historical category');
  }
}
