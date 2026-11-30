import type { MvpMetricId, PublishedMetric } from '@atlas/contracts';
import { electricityColor, formatInteger, formatPercent, type Rgba, unknownColor } from './format';

interface MetricView {
  mapCaption: string;
  mapCaution: string;
  legendLabels: string[];
  legendAria: string;
  legendClass: string;
}

export const metricViews: Record<Exclude<MvpMetricId, `condition:${string}`>, MetricView> = {
  population_total: {
    mapCaption: 'Country / territorial total',
    mapCaution: 'Color does not show local density.',
    legendLabels: ['10K', '1M', '100M', '500M', '2B'],
    legendAria: 'Population total color scale from ten thousand to two billion people on a logarithmic scale',
    legendClass: 'legend-ramp-population',
  },
  population_outlook: {
    mapCaption: 'UN Country / Area total · 1 July',
    mapCaution: '2024 onward is the UN Medium projection.',
    legendLabels: ['10K', '1M', '100M', '500M', '2B'],
    legendAria: 'UN population total color scale from ten thousand to two billion people on a logarithmic scale',
    legendClass: 'legend-ramp-population',
  },
  access_to_electricity: {
    mapCaption: 'National / territorial estimate',
    mapCaution: 'Color does not identify local households.',
    legendLabels: ['0%', '25', '50', '75', '100%'],
    legendAria: 'Electricity access color scale from zero to one hundred percent',
    legendClass: 'legend-ramp-electricity',
  },
  life_expectancy_at_birth: {
    mapCaption: 'National / territorial period mean',
    mapCaution: 'Color is context, not an individual lifespan prediction.',
    legendLabels: ['45', '55', '65', '75', '90 years'],
    legendAria: 'Life expectancy color scale from forty-five to ninety years',
    legendClass: 'legend-ramp-life',
  },
  gdp_per_capita_constant_2015_usd: {
    mapCaption: 'Territorial national-accounts context',
    mapCaution: 'Constant 2015 US$ is not individual income or a PPP welfare ranking.',
    legendLabels: ['$200', '$2K', '$20K', '$80K', '$250K'],
    legendAria: 'GDP per capita color scale from two hundred to two hundred fifty thousand constant 2015 US dollars on a logarithmic scale',
    legendClass: 'legend-ramp-gdp',
  },
  poverty_headcount_3usd: {
    mapCaption: 'Source-published national poverty estimate',
    mapCaution: '$3/day in 2021 PPP; survey gaps remain unknown.',
    legendLabels: ['0%', '25', '50', '75', '100%'],
    legendAria: 'Poverty headcount from zero to one hundred percent', legendClass: 'legend-ramp-electricity',
  },
  welfare_gini: {
    mapCaption: 'Source survey welfare inequality',
    mapCaution: 'Income and consumption surveys are different concepts; no global average.',
    legendLabels: ['0', '25', '50', '75', '100'],
    legendAria: 'Gini coefficient from zero to one hundred points', legendClass: 'legend-ramp-electricity',
  },
  statutory_suffrage: {
    mapCaption: 'Legal eligibility · modern reference outlines from 2012',
    mapCaution: 'Statutory adult citizens, not all residents; earlier coding units remain in the table.',
    legendLabels: ['0%', '25', '50', '75', '100%'],
    legendAria: 'Statutory adult voting eligibility from zero to one hundred percent', legendClass: 'legend-ramp-electricity',
  },
  religion_policy: {
    mapCaption: 'V-Dem source categories · modern reference outlines from 2012',
    mapCaution: 'Repression of religious organizations; earlier coding units remain in the table.',
    legendLabels: ['Severe', 'Substantial', 'Moderate', 'Weak', 'None'],
    legendAria: 'Source categories for religious organization repression: severe, substantial, moderate, weak, none',
    legendClass: 'legend-ramp-religion',
  },
};

const populationStops: Array<{ value: number; color: Rgba }> = [
  { value: 10_000, color: [25, 50, 48, 255] },
  { value: 1_000_000, color: [39, 82, 74, 255] },
  { value: 100_000_000, color: [96, 131, 91, 255] },
  { value: 500_000_000, color: [176, 169, 93, 255] },
  { value: 2_000_000_000, color: [245, 211, 127, 255] },
];

function populationColor(value: number | null): Rgba {
  if (value === null) return unknownColor;
  const logged = Math.log1p(Math.max(populationStops[0].value, value));
  const loggedStops = populationStops.map((stop) => Math.log1p(stop.value));
  const upperIndex = Math.min(
    populationStops.length - 1,
    Math.max(1, loggedStops.findIndex((stop) => stop >= logged)),
  );
  const lower = populationStops[upperIndex - 1];
  const upper = populationStops[upperIndex];
  const mix = (logged - loggedStops[upperIndex - 1]) /
    (loggedStops[upperIndex] - loggedStops[upperIndex - 1] || 1);
  return lower.color.map((channel, index) =>
    index === 3 ? channel : Math.round(channel + (upper.color[index] - channel) * mix),
  ) as Rgba;
}

const gdpStops: Array<{ value: number; color: Rgba }> = [
  { value: 200, color: [30, 48, 48, 255] },
  { value: 2_000, color: [43, 82, 73, 255] },
  { value: 20_000, color: [101, 131, 91, 255] },
  { value: 80_000, color: [182, 168, 91, 255] },
  { value: 250_000, color: [245, 211, 127, 255] },
];

function gdpColor(value: number | null): Rgba {
  if (value === null) return unknownColor;
  const boundedValue = Math.min(
    gdpStops[gdpStops.length - 1].value,
    Math.max(gdpStops[0].value, value),
  );
  const logged = Math.log1p(boundedValue);
  const loggedStops = gdpStops.map((stop) => Math.log1p(stop.value));
  const upperIndex = Math.min(
    gdpStops.length - 1,
    Math.max(1, loggedStops.findIndex((stop) => stop >= logged)),
  );
  const lower = gdpStops[upperIndex - 1];
  const upper = gdpStops[upperIndex];
  const mix = (logged - loggedStops[upperIndex - 1]) /
    (loggedStops[upperIndex] - loggedStops[upperIndex - 1] || 1);
  return lower.color.map((channel, index) =>
    index === 3 ? channel : Math.round(channel + (upper.color[index] - channel) * mix),
  ) as Rgba;
}

export function metricColor(metricId: MvpMetricId, value: number | null, fixedDomain?: [number, number]): Rgba {
  if (metricId === 'population_total' || metricId === 'population_outlook') return populationColor(value);
  if (metricId === 'access_to_electricity') return electricityColor(value);
  if (metricId === 'poverty_headcount_3usd' || metricId === 'welfare_gini') return electricityColor(value);
  if (metricId === 'statutory_suffrage') return electricityColor(value === null ? null : value * 100);
  if (metricId === 'religion_policy') {
    const categories: Rgba[] = [[70, 61, 108, 255], [96, 89, 140, 255], [122, 126, 158, 255], [160, 172, 184, 255], [209, 221, 219, 255]];
    return value === null ? unknownColor : categories[value] ?? unknownColor;
  }
  if (metricId === 'gdp_per_capita_constant_2015_usd') return gdpColor(value);
  if (value === null) return unknownColor;
  const [minimum, maximum] = fixedDomain ?? [45, 90];
  if (metricId.startsWith('condition:index_') && minimum === -100) {
    const magnitude=Math.min(1,Math.log1p(Math.abs(value))/Math.log(101));
    const neutral=[222,223,206], end=value<0?[171,74,46]:[24,121,94];
    return [...neutral.map((c,i)=>Math.round(c+(end[i]-c)*magnitude)),255] as Rgba;
  }
  if (metricId === 'condition:hyde_urban') return electricityColor(Math.log1p(Math.max(0,Math.min(maximum,value)))/Math.log1p(maximum)*100);
  return electricityColor((Math.max(minimum, Math.min(maximum, value)) - minimum) / (maximum - minimum) * 100);
}

export function metricView(metric: PublishedMetric): MetricView {
  if (metric.id.startsWith('condition:index_') && metric.display_scale.fixed_domain?.[0]===-100) return {
    mapCaption:'Change in territorial conditions',mapCaution:'Paired endpoints only',legendLabels:['−100','−9','0','+9','+100'],
    legendAria:'Signed change in index points, logarithmic magnitude either side of zero',legendClass:'legend-ramp-change'};
  if (metric.id === 'condition:hyde_urban') return {mapCaption:'Urban residents · modeled 1° bins',mapCaution:'Counts summed from source model cells. Zero is gray; blank is no source coverage. Bins are not city footprints or political territories.',legendLabels:['0',`${((metric.display_scale.fixed_domain?.[1] ?? 0)/1e6).toFixed(1)}m`],legendAria:'Modeled urban people per one-degree bin, fixed logarithmic scale',legendClass:'legend-ramp-electricity'};
  if (metric.id.startsWith('condition:')) return { mapCaption: 'Source evidence · reference markers', mapCaution: 'Markers locate samples or reference places, not historical territories. Period summaries are not annual values.', legendLabels: metric.display_scale.fixed_domain?.map(String) ?? ['Source categories'], legendAria: 'Source evidence scale', legendClass: 'legend-ramp-electricity' };
  const view = metricViews[metric.id as keyof typeof metricViews];
  if (metric.id !== 'life_expectancy_at_birth' || metric.display_scale.scale_version !== 'life-expectancy-historical-bands-v2') return view;
  return { ...view, legendLabels: ['0', '25', '50', '75', '100 years'],
    legendAria: 'Life expectancy color scale from zero to one hundred years; lower historical bands do not imply ancient data coverage' };
}

export function formatMetricValue(metric: PublishedMetric, value: number | null): string {
  if (value === null) return 'Unknown';
  if (metric.id.startsWith('condition:')) return metric.category_labels?.[String(value)] ?? `${value.toLocaleString()} ${metric.unit}`;
  if (metric.id === 'population_total' || metric.id === 'population_outlook') return `${formatInteger(value)} people`;
  if (metric.id === 'access_to_electricity') return formatPercent(value);
  if (metric.id === 'poverty_headcount_3usd') return formatPercent(value);
  if (metric.id === 'welfare_gini') return `${value.toFixed(1)} Gini points`;
  if (metric.id === 'statutory_suffrage') return `${formatPercent(value * 100)} of statutory adults`;
  if (metric.id === 'religion_policy') return `${metric.category_labels?.[String(value)] ?? value} (source category ${value})`;
  if (metric.id === 'gdp_per_capita_constant_2015_usd') {
    return `$${formatInteger(value)} constant 2015 US$`;
  }
  return `${value.toFixed(1)} years`;
}
