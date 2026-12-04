import type { ConditionObservation } from '@atlas/contracts';

export function povertyLabel(row: ConditionObservation) {
  const a = row.attributes;
  const endpoint = (method: unknown, years: unknown, wdi: unknown) => {
    if (method === 'interpolated' && Array.isArray(years))
      return `interpolated between the ${years[0]} and ${years[1]} surveys`;
    if (method === 'survey') return wdi ? 'observed survey · identified via WDI' : 'observed survey';
    return '';
  };
  if (a.poverty_method === 'provider') {
    const years = Array.isArray(a.nearby_surveys) ? a.nearby_surveys.join(', ') : '';
    return 'Poverty depth · World Bank ' + a.provider_method + ' for this level' + (years ? ' · nearby national survey years ' + years : '');
  }
  if (a.from_poverty_method === 'provider') return 'Earlier poverty level uses a World Bank reference-year estimate.';
  const end = endpoint(a.poverty_method, a.poverty_years, a.poverty_wdi_match);
  const start = endpoint(a.from_poverty_method, a.from_poverty_years, a.from_poverty_wdi_match);
  if (!start && !end) return '';
  return (
    'Poverty depth · ' +
    (a.from_year !== undefined
      ? `${a.from_year}: ${start || 'unknown'} → ${row.start_year}: ${end || 'unknown'}`
      : end)
  );
}
