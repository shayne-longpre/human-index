import type { AtlasReleaseManifest, PopulationSurfaceDataset, PopulationSurfaceReference } from './release';

export interface SurfaceSelection {
  requestedYear: number;
  method: 'source' | 'linear_counts';
  endpoints: PopulationSurfaceReference[];
  maxGapYears: number;
}

export function resolvePopulationSurface(
  manifest: AtlasReleaseManifest, sourceId: string | null, year: number, estimatesEnabled: boolean,
): SurfaceSelection | null {
  const snapshots = manifest.population_surfaces.snapshots.filter((item) => item.source_release_id === sourceId)
    .sort((a, b) => a.year - b.year);
  const exact = snapshots.find((item) => item.year === year);
  if (exact) return { requestedYear: year, method: 'source', endpoints: [exact], maxGapYears: 0 };
  const policy = manifest.population_surfaces.interpolation;
  if (!estimatesEnabled || !policy || policy.source_release_id !== sourceId) return null;
  const left = snapshots.filter((item) => item.year < year).at(-1);
  const right = snapshots.find((item) => item.year > year);
  if (!left || !right || right.year - left.year > policy.max_gap_years
    || left.evidence_state !== 'modeled_estimate' || right.evidence_state !== 'modeled_estimate') return null;
  return { requestedYear: year, method: 'linear_counts', endpoints: [left, right], maxGapYears: policy.max_gap_years };
}

/** A convex blend preserves nonnegative counts and the blended source total.
 * No political geometry, camera state, density or invented uncertainty enters it.
 */
export function interpolatePopulationSurface(
  selection: SurfaceSelection, left: PopulationSurfaceDataset, right: PopulationSurfaceDataset,
  endpointHashes: [string, string],
): PopulationSurfaceDataset {
  const [a, b] = selection.endpoints;
  const year = selection.requestedYear;
  if (selection.method !== 'linear_counts' || !a || !b || !(a.year < year && year < b.year)
    || b.year - a.year > selection.maxGapYears || left.source_year !== a.year || right.source_year !== b.year
    || left.source_release_id !== right.source_release_id || left.source_release_id !== a.source_release_id
    || a.source_release_id !== b.source_release_id || left.interpolation || right.interpolation
    || left.source_artifact.sha256 !== a.source_artifact_sha256 || right.source_artifact.sha256 !== b.source_artifact_sha256
    || left.source_artifact.sha256 !== right.source_artifact.sha256
    || !left.transformation.native_valid_mask_sha256
    || left.transformation.native_valid_mask_sha256 !== right.transformation.native_valid_mask_sha256
    || JSON.stringify(left.cell_area_km2_by_row) !== JSON.stringify(right.cell_area_km2_by_row)
    || left.cells.length !== right.cells.length || endpointHashes.some((hash) => !/^[a-f0-9]{64}$/.test(hash))) {
    throw new Error('Population interpolation requires compatible, pinned source snapshots');
  }
  const weight = (year - a.year) / (b.year - a.year);
  const blend = (x: number, y: number) => x * (1 - weight) + y * weight;
  const cells = left.cells.map(([col, row, people], index): [number, number, number] => {
    const other = right.cells[index];
    if (col !== other[0] || row !== other[1] || !Number.isFinite(people) || !Number.isFinite(other[2]) || people < 0 || other[2] < 0) throw new Error('Population masks, counts or cell order differ');
    return [col, row, blend(people, other[2])];
  });
  const total = cells.reduce((sum, cell) => sum + cell[2], 0);
  const sourceTotal = blend(a.source_total_people, b.source_total_people);
  const outside = blend(a.unassigned_outside_grid_people, b.unassigned_outside_grid_people);
  const residual = sourceTotal - total - outside;
  if (Math.abs(residual) > 0.002) throw new Error('Interpolated population does not conserve endpoint totals');
  return {
    schema_version: '0.1.0', source_release_id: left.source_release_id, source_year: year,
    statistical_support: left.statistical_support, display_geometry: left.display_geometry,
    cell_area_km2_by_row: left.cell_area_km2_by_row,
    source_artifact: { ...left.source_artifact, archive_member: `${left.source_artifact.archive_member} + ${right.source_artifact.archive_member}` },
    transformation: {
      id: 'population-temporal-linear-counts-v1', version: '1.0.0', grid_degrees: 1,
      area_method: left.transformation.area_method, temporal_policy: 'bounded_linear_counts', political_allocation: 'none',
      source_positive_pixels: null, native_valid_mask_sha256: left.transformation.native_valid_mask_sha256,
      source_total_people: sourceTotal, published_bin_total_people: total,
      unassigned_outside_grid_people: outside,
      unassigned_outside_grid_pixels: 0, floating_point_residual_people: residual,
      covered_bin_count: cells.length, known_zero_bin_count: cells.filter((cell) => cell[2] === 0).length,
      no_data_bin_count: 360 * 180 - cells.length,
    },
    interpolation: {
      method: 'linear_counts', version: '1.0.0', requested_year: year, right_weight: weight,
      max_gap_years: selection.maxGapYears,
      endpoints: selection.endpoints.map((reference, index) => ({ reference, artifact_sha256: endpointHashes[index] })),
      assumption: 'Population changes linearly within each fixed bin between these two HYDE baseline model snapshots. No intervening shocks or migration paths are reconstructed; no confidence bounds inferred.',
    }, cells,
  };
}
