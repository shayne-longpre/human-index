import type { PopulationSurfaceDataset } from '@atlas/contracts';
import { textChecksum } from './data';

export function downloadJson(value: unknown, filename: string): void {
  const url = URL.createObjectURL(new Blob([`${JSON.stringify(value, null, 2)}\n`], { type: 'application/json' }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

export async function gridExport(dataset: PopulationSurfaceDataset) {
  return { kind: 'atlas_population_grid', checksum_encoding: 'SHA-256 of JSON.stringify(dataset), UTF-8, no final newline',
    sha256: await textChecksum(JSON.stringify(dataset)), dataset };
}
