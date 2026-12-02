import type { ConditionObservation } from '@atlas/contracts';

const bins = [
  { lower: 0, label: 'Under 5' },
  { lower: 5, label: '5 to <10' },
  { lower: 10, label: '10 to <25' },
  { lower: 25, label: '25 to <50' },
  { lower: 50, label: '50 to <100' },
  { lower: 100, label: '100 to <200' },
  { lower: 200, label: '200 to <1,000' },
  { lower: 1000, label: '1,000 or more' },
];

export function isHousingSample(row: ConditionObservation) {
  return row.derivation?.id === 'southwest-asia-residential-area-gini';
}

const area = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });

export function HousingEvidence({ row }: { row: ConditionObservation }) {
  const { buildings, eligible_buildings: eligible, median_area_m2: median, references } = row.attributes;
  if (!Array.isArray(buildings) || typeof eligible !== 'number') return null;
  const counts = bins.map(() => 0);
  const areas: number[] = [];
  const types = new Map<string, number>();
  for (const building of buildings) {
    if (building.included && typeof building.area_m2 === 'number') {
      areas.push(building.area_m2);
      types.set(building.type, (types.get(building.type) ?? 0) + 1);
      const next = bins.findIndex((bin) => bin.lower > building.area_m2);
      counts[(next === -1 ? bins.length : next) - 1]++;
    }
  }
  return (
    <section className="housing-sample" aria-label="Measured housing sample">
      <h4>Residential floor space</h4>
      <p>
        {eligible} of {buildings.length} recorded buildings meet the area filters
        {typeof median === 'number' && <> · median {area.format(median)} m²</>}
      </p>
      {areas.length > 0 && (
        <p>
          Measured range {area.format(Math.min(...areas))}–{area.format(Math.max(...areas))} m². Source
          building types · {Array.from(types, ([type, count]) => type + ' (' + count + ')').join(' · ')}
        </p>
      )}
      {eligible > 0 && (
        <table>
          <caption>Floor area of the eligible buildings</caption>
          <thead>
            <tr>
              <th scope="col">Area (m²)</th>
              <th scope="col">Buildings</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((bin, i) => (
              <tr key={bin.lower}>
                <th scope="row">{bin.label}</th>
                <td>
                  <span className="housing-bar" aria-hidden="true">
                    <i style={{ width: (100 * counts[i]) / eligible + '%' }} />
                  </span>
                  {counts[i]}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {Array.isArray(references) && references.length > 0 && (
        <details>
          <summary>Excavation and study references ({references.length})</summary>
          <ul>
            {references.map((ref: string) => (
              <li key={ref}>{ref}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
