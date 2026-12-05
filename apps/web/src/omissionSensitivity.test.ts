import { describe, expect, it } from 'vitest';
import { comparePillarWeights, omissionTest } from '@atlas/contracts';

const equal = (v: number) =>
  comparePillarWeights(v, {
    'condition:index_rights': v / 3,
    'condition:index_material': v / 3,
    'condition:index_quality': v / 3,
  });

describe('single-signal omission and weight sensitivity', () => {
  it('includes the half-point endpoints in clear movements and preserves small disagreements', () => {
    expect(omissionTest({ a: 2 }, { a: 2.5 }, equal(1))?.label).toBe('Clear gain');
    expect(omissionTest({ a: 2 }, { a: 1.5 }, equal(-1))?.label).toBe('Clear loss');
    expect(omissionTest({ a: 2 }, { a: 1.9 }, equal(0.2))?.label).toBe('Small under all tests');
    expect(omissionTest({ a: 2 }, { a: 2.4 }, equal(1))?.label).toBe('Sensitive');
  });
  it('keeps alternative rights coding and pillar aggregation in the reported band', () => {
    const result = omissionTest({ a: 2 }, { a: 3 }, equal(1), {
      before: { ordinal: 60, geometric: 61 },
      after: { ordinal: 59, geometric: 61.8 },
    });
    expect(result?.label).toBe('Sensitive');
    expect(result?.low).toBe(-1);
    expect(result?.recipes?.geometric).toBeCloseTo(0.8);
  });
  it('requires matching and complete inputs at both endpoints', () => {
    expect(omissionTest({ a: 1 }, { b: 2 }, equal(1))).toBeUndefined();
    expect(omissionTest({ a: 1 }, { a: Infinity }, equal(1))).toBeUndefined();
    expect(omissionTest({}, {}, equal(1))).toBeUndefined();
    expect(omissionTest({ a: 1 }, { a: 2 }, undefined)).toBeUndefined();
  });
});
