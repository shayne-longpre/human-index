import type { MetricDefinition } from './types';

export const electricityAccessMetric: MetricDefinition = {
  id: 'access_to_electricity',
  label: 'Access to electricity',
  taxonomyIds: ['material_conditions', 'infrastructure_access'],
  definition: 'Share of the population with access to electricity.',
  unit: 'percent of population',
  aggregationKind: 'person_prevalence',
  statisticalUniverse: 'resident persons represented by nonaggregate World Bank entities',
  sourceSupportType: 'country_or_territory_year',
  contextVsIndividual: 'individual_rate',
  comparabilityGroup: 'world-bank-eg-elc-accs-zs-2026-07-13',
  temporalPolicy: 'exact_only',
  preferredPopulationSource: 'world-bank-sp-pop-totl-2026-07-13',
  displayScale: {
    transform: 'linear',
    fixedDomain: [0, 100],
    bins: [0, 20, 40, 60, 80, 100],
    scaleVersion: 'electricity-sequential-v1',
  },
  summarySentenceTemplate:
    'Estimated population with, without, or unknown access in the covered World Bank universe.',
  prohibitedInterpretations: [
    'local household measurement',
    'electricity reliability',
    'electricity affordability',
    'electricity consumption',
  ],
  globalSummaryEnabled: true,
};

export const populationTotalMetric: MetricDefinition = {
  id: 'population_total',
  label: 'Population',
  taxonomyIds: ['population_and_settlement'],
  definition: 'Resident population total for the statistical territory and year.',
  unit: 'people',
  aggregationKind: 'population_total',
  statisticalUniverse: 'resident persons represented by nonaggregate World Bank entities',
  sourceSupportType: 'country_or_territory_year',
  contextVsIndividual: 'population',
  comparabilityGroup: 'world-bank-sp-pop-totl-2026-07-13',
  temporalPolicy: 'exact_only',
  displayScale: {
    transform: 'log1p',
    fixedDomain: [10_000, 2_000_000_000],
    scaleVersion: 'population-country-total-v1',
  },
  summarySentenceTemplate:
    'Population represented by the declared World Bank statistical universe.',
  prohibitedInterpretations: ['local population density', 'gridded settlement reconstruction'],
  globalSummaryEnabled: true,
};

export const populationOutlookMetric: MetricDefinition = {
  id: 'population_outlook',
  label: 'UN population outlook',
  taxonomyIds: ['population_and_settlement'],
  definition: 'UN WPP 2024 July population estimates and Medium projections, with source states kept distinct.',
  unit: 'people',
  aggregationKind: 'population_total',
  statisticalUniverse: '237 UN WPP Country/Area series',
  sourceSupportType: 'un_wpp_country_or_area_year',
  contextVsIndividual: 'population',
  comparabilityGroup: 'un-wpp-2024-medium-population-1-july',
  temporalPolicy: 'exact_only',
  displayScale: {
    transform: 'log1p',
    fixedDomain: [10_000, 2_000_000_000],
    scaleVersion: 'population-country-total-v1',
  },
  summarySentenceTemplate: 'UN country/area population estimates and Medium projections at exact annual dates.',
  prohibitedInterpretations: ['observed census counts', 'statistical confidence intervals', 'local population density'],
  globalSummaryEnabled: true,
};

export const lifeExpectancyMetric: MetricDefinition = {
  id: 'life_expectancy_at_birth',
  label: 'Life expectancy',
  taxonomyIds: ['health_and_survival'],
  definition: 'Period life expectancy at birth for the national or territorial population in the stated year.',
  unit: 'years',
  aggregationKind: 'context_distribution',
  statisticalUniverse: 'resident persons represented by nonaggregate World Bank entities with population weights',
  sourceSupportType: 'country_or_territory_year',
  contextVsIndividual: 'territorial_context',
  comparabilityGroup: 'world-bank-sp-dyn-le00-in-2026-07-13',
  temporalPolicy: 'exact_only',
  preferredPopulationSource: 'world-bank-sp-pop-totl-2026-07-13',
  displayScale: {
    transform: 'linear',
    fixedDomain: [0, 100],
    bins: [0, 20, 30, 40, 50, 60, 70, 80, 90, 130],
    scaleVersion: 'life-expectancy-historical-bands-v2',
  },
  summarySentenceTemplate:
    'Population living in territories grouped by their published national mean life expectancy.',
  prohibitedInterpretations: [
    'an individual lifespan prediction',
    'a person-level distribution',
    'a global life-table estimate',
  ],
  globalSummaryEnabled: true,
};

export const gdpPerCapitaMetric: MetricDefinition = {
  id: 'gdp_per_capita_constant_2015_usd',
  label: 'GDP per person',
  taxonomyIds: ['material_conditions', 'economic_activity'],
  definition:
    'Territorial GDP divided by midyear population, expressed in constant 2015 US dollars for the stated World Bank economy and year.',
  unit: 'constant 2015 US$/person',
  aggregationKind: 'context_fact',
  statisticalUniverse: 'World Bank nonaggregate country and territory entities',
  sourceSupportType: 'country_or_territory_year',
  contextVsIndividual: 'territorial_context',
  comparabilityGroup: 'world-bank-ny-gdp-pcap-kd-2026-07-13',
  temporalPolicy: 'exact_only',
  displayScale: {
    transform: 'log1p',
    fixedDomain: [200, 250_000],
    scaleVersion: 'gdp-per-capita-constant-2015-usd-v1',
  },
  summarySentenceTemplate:
    'Source-published territorial GDP per capita; Atlas reports coverage without constructing a global average.',
  prohibitedInterpretations: [
    'individual income',
    'household wealth',
    'a purchasing-power-parity measure',
    'a welfare ranking',
  ],
  globalSummaryEnabled: false,
};

export const metricDefinitions = [
  populationTotalMetric,
  populationOutlookMetric,
  electricityAccessMetric,
  lifeExpectancyMetric,
  gdpPerCapitaMetric,
] as const;

export const metricTaxonomy = {
  population_and_settlement: [populationTotalMetric.id, populationOutlookMetric.id],
  material_conditions: [electricityAccessMetric.id, gdpPerCapitaMetric.id],
  infrastructure_access: [electricityAccessMetric.id],
  health_and_survival: [lifeExpectancyMetric.id],
  economic_activity: [gdpPerCapitaMetric.id],
} as const;
