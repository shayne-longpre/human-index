import { describe, expect, it } from 'vitest';
import { metricColor } from './metricViews';

describe('GDP map colors', () => {
  it('clamps values above the published scale instead of extrapolating colors', () => {
    expect(metricColor('gdp_per_capita_constant_2015_usd', 1_000_000)).toEqual(
      metricColor('gdp_per_capita_constant_2015_usd', 250_000),
    );
  });
});

describe('release-specific life-expectancy colors', () => {
  it('distinguishes lower values in the new scale while preserving the old pinned scale', () => {
    expect(metricColor('life_expectancy_at_birth', 20, [0, 100])).not.toEqual(metricColor('life_expectancy_at_birth', 40, [0, 100]));
    expect(metricColor('life_expectancy_at_birth', 20, [45, 90])).toEqual(metricColor('life_expectancy_at_birth', 40, [45, 90]));
    expect(metricColor('life_expectancy_at_birth', null, [0, 100])).not.toEqual(metricColor('life_expectancy_at_birth', 0, [0, 100]));
  });
});
