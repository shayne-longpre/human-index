import {
  pairedChange,
  partialScoreRange,
  pillarWeightTest,
  type WeightSensitivity,
  surveyOnlyLevel,
  usesInterpolatedPoverty,
  type ConditionDataset,
  type ConditionObservation,
} from '@atlas/contracts';

export function pillarView(
  data: ConditionDataset,
  selected: ConditionObservation[],
  year: number,
  from: number | null,
  requestedRegion: string,
  file: string,
  sha: string,
  firstScoreYear: number,
  estimates = true,
) {
  const historical = year < firstScoreYear;
  const frame = selected.filter(
    (r) => Boolean(r.attributes.historical_pillar) === historical,
  );
  const regions = historical
    ? []
    : [...new Set(frame.map((r) => String(r.attributes.region).trim()))].sort();
  const region = regions.includes(requestedRegion) ? requestedRegion : '';
  const rows = region
    ? frame.filter((r) => String(r.attributes.region).trim() === region)
    : frame;
  const baseline =
    from === null
      ? []
      : data.observations.filter(
          (r) => r.start_year === from && !r.attributes.historical_pillar,
        );
  const level = (r: ConditionObservation) => estimates ? r : surveyOnlyLevel(r);
  const first = new Map(baseline.map((r) => [r.support_id, level(r)]));
  const observations =
    from === null
      ? rows.map(level)
      : rows.map((r) =>
          pairedChange(level(r), first.get(r.support_id), from, file, sha),
        );
  const revisedComposite = from !== null && data.metric_id === 'condition:index_progress' &&
    data.observations.some((r) => r.attributes.alternative_levels !== undefined);
  const transform = historical
    ? {
        id: 'released-context-categories',
        version: '1.0',
        parameters: {
          node: data.metric_id,
          artifact_file: file,
          artifact_sha256: sha,
          year,
        },
      }
    : from === null
      ? data.transform
      : {
          id: 'same-territory-point-change',
          version: '1.0',
          parameters: {
            from,
            to: year,
            ...(data.metric_id === 'condition:index_progress' ? {
              weight_sensitivity: pillarWeightTest.method,
              weight_parameters: pillarWeightTest,
              ...(revisedComposite ? { recipe_sensitivity: 'score-specifications-v2' } : {}),
            } : {}),
            region,
            artifact_file: file,
            artifact_sha256: sha,
          },
        };
  const definition = historical
    ? 'Dated historical evidence for this branch. Select a marker or table row for the underlying category, study population and source assumptions.'
    : from !== null
      ? `Change in ${data.label} from ${from} to ${year}, in index points. Each territory needs a comparable level at both dates.`
      : data.definition;
  let covered = 0,
    weighted = 0,
    residents = 0,
    scoredResidents = 0,
    reference = 0;
  const weightedChildren: Record<string, number> = {};
  for (const r of observations) {
    const weight =
      from === null ? r.attributes.residents : r.attributes.baseline_residents;
    if (typeof weight !== 'number' || weight <= 0) continue;
    reference += weight;
    if (r.value == null) continue;
    scoredResidents += weight;
    if (!r.attributes.fixed_cohort) continue;
    covered++;
    residents += weight;
    weighted += r.value * weight;
    const children = (
      from === null
        ? r.attributes.child_levels
        : r.attributes.child_contributions
    ) as Record<string, number> | undefined;
    for (const [id, v] of Object.entries(children ?? {}))
      weightedChildren[id] = (weightedChildren[id] ?? 0) + v * weight;
  }
  const testedChange = from !== null && data.metric_id === 'condition:index_progress' &&
    data.observations.some(r => r.attributes.omission_levels !== undefined);
  const summary = {
    node: data.metric_id,
    year,
    from,
    region,
    mode: historical
      ? 'historical categories'
      : from === null
        ? 'level'
        : 'change',
    color_scale: historical
      ? { kind: 'pillar categories', unknown: 'gray' }
      : from === null
        ? { kind: 'level', domain: [0, 100], transform: 'linear' }
        : {
            kind: testedChange ? 'change robustness categories' : 'change',
            domain: [-100, 100],
            transform: testedChange ? (revisedComposite ? 'four weights, single-signal omissions, ordinal coding and geometric pillar mean' : 'four weights and single-signal omissions') : 'signed log1p',
            ...(testedChange ? { threshold_points: 0.5, categories: ['Clear gain', 'Clear loss', 'Small under all tests', 'Sensitive'] } : {}),
            unit: 'index points',
          },
    records: observations.length,
    partial: observations.filter(r => partialScoreRange(r)).length,
    flips: observations.filter(r => (r.attributes.weight_sensitivity as WeightSensitivity | undefined)?.flips).length,
    known: observations.filter((r) => r.status === 'known').length,
    ...(rows.some(r => r.attributes.survey_only_cohort !== undefined) ? {
      poverty_inputs: {
        survey: observations.filter(r => r.value !== null && !usesInterpolatedPoverty(r)).length,
        interpolated: observations.filter(r => r.value !== null && (r.attributes.poverty_method === 'interpolated' || r.attributes.from_poverty_method === 'interpolated')).length,
        provider: observations.filter(r => r.value !== null && r.attributes.poverty_method === 'provider').length,
      },
    } : {}),
    children: Object.fromEntries(
      Object.entries(weightedChildren).map(([id, sum]) => [
        id,
        sum / residents,
      ]),
    ),
    cohort_territories: covered,
    covered_residents: residents,
    scored_residents: scoredResidents,
    reference_residents: reference,
    mean: residents ? weighted / residents : null,
    weight_year: from ?? year,
  };
  return {
    dataset: {
      ...data,
      observations,
      definition,
      transform,
      unit: from === null ? data.unit : 'index points of change',
    },
    summary,
    regions,
  };
}
