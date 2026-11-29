import { useMemo } from 'react';
import type { AtlasReleaseManifest } from '@atlas/contracts';
import { useReleaseArtifact } from './useReleaseArtifact';
import type { EvidencePoint } from './components/ConditionEvidence';

export interface CoverageCase {
  metric: string;
  id: string;
  place: string;
  point: [number, number] | null;
  start: number;
  end: number;
  basis: string;
  frame: string;
  unit: string;
  interpolated: boolean;
  value: number | null;
  low: number | null;
  high: number | null;
  statement: string;
  method: string;
  alternative: string | null;
  links: string[];
  source_id: string;
  locator: string;
  level: string | null;
}
export interface Coverage {
  version: string;
  rows: CoverageCase[];
  unmatched_reasons: Record<string, string>;
  history_audit: Record<string, number>;
}
export const keyOf = (c: CoverageCase) => c.metric + '|' + c.id;
export const numberOf = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 1 });
export function caseCount(r: CoverageCase) {
  if (r.value != null) return numberOf(r.value);
  if (r.low != null && r.high != null) return numberOf(r.low) + '–' + numberOf(r.high);
  if (r.low != null) return 'At least ' + numberOf(r.low);
  if (r.high != null) return 'At most ' + numberOf(r.high);
  return 'Unknown';
}
export function tileOf([lon, lat]: [number, number]) {
  return [Math.min(150, Math.floor(lon / 30) * 30), Math.min(60, Math.floor(lat / 30) * 30)].join(',');
}
export function usePopulationCoverage(
  manifest: AtlasReleaseManifest | undefined,
  enabled: boolean,
  year: number,
  tile: string,
  estimates: boolean,
  kind: string,
  place: string,
) {
  const file = manifest?.progress_pilot?.representation_file;
  const result = useReleaseArtifact<Coverage>(enabled ? file : undefined);
  const data = result?.data;
  const error = result?.error;
  const eligible = useMemo(
    () =>
      enabled && data
        ? data.rows.filter(
            (r) =>
              (estimates || !r.interpolated) &&
              r.start <= year &&
              year < r.end &&
              (!tile || (r.point && tileOf(r.point) === tile)),
          )
        : [],
    [enabled, data, year, tile, estimates],
  );
  const kinds = useMemo(() => new Set(eligible.map((r) => r.metric)), [eligible]);
  const linkedRecords = useMemo(() => new Set(data?.rows.flatMap((r) => r.links)), [data]);
  // Keep a chosen filter when the slider reaches a date with no matches.
  const cases = useMemo(
    () =>
      eligible.filter(
        (r) =>
          (!kind || r.metric === kind) &&
          r.place.toLowerCase().includes(place.trim().toLowerCase()),
      ),
    [eligible, kind, place],
  );
  const points = useMemo<EvidencePoint[]>(() => {
    const locations = new Map<string, CoverageCase[]>();
    for (const r of cases)
      if (r.point) {
        const k = r.point.join(',');
        const group = locations.get(k);
        if (group) group.push(r);
        else locations.set(k, [r]);
      }
    return Array.from(locations.values()).map((group) => {
      const r = group[0];
      return {
        id: keyOf(r),
        point: r.point!,
        label: r.place,
        value: null,
        color: [110, 190, 176, 230],
        text:
          r.place +
          '\n' +
          caseCount(r) +
          ' · ' +
          r.unit +
          (group.length > 1 ? '\n' + group.length + ' evidence records at this location' : ''),
      };
    });
  }, [cases]);
  return {
    data,
    error,
    eligible,
    cases,
    points,
    kinds,
    kind,
    place,
    linkedRecords,
  };
}
export type CoverageSelection = ReturnType<typeof usePopulationCoverage>;
