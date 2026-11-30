import type { AtlasReleaseManifest, ResearchIndicator } from '@atlas/contracts';
import sourceRegistry from '../../../data/registry/sources.json';

export const sourceEntries = new Map(sourceRegistry.sources.map((source) => [source.id, source]));
export interface SourceProduct {
  source_id: string;
  metric_ids: string[];
  dataset_ids: string[];
  release_ids: string[];
  role: string;
  acquired?: boolean;
  issue?: string;
}
export interface LedgerIndicator extends ResearchIndicator {
  products?: SourceProduct[];
  synthesis?: string;
  gap_note?: string;
  mvp_priority?: 'later';
}
export function productAcquired(product: SourceProduct, released: boolean): boolean {
  return product.acquired ?? (released || sourceEntries.get(product.source_id)?.downloaded === true);
}
export function productInRelease(product: SourceProduct, manifest: AtlasReleaseManifest): boolean {
  const metrics = new Set(manifest.metrics.map((m) => m.id as string));
  const datasets = new Set(
    [
      ...(manifest.economic_evidence?.datasets ?? []),
      ...(manifest.institutional_evidence?.datasets ?? []),
    ].map((d) => d.id),
  );
  const releases = new Set(manifest.source_releases.map((s) => s.id));
  return (
    product.metric_ids.length + product.dataset_ids.length + product.release_ids.length > 0 &&
    product.metric_ids.every((id) => metrics.has(id)) &&
    product.dataset_ids.every((id) => datasets.has(id)) &&
    product.release_ids.every((id) => releases.has(id))
  );
}
export function ledgerProgress(
  indicator: Pick<LedgerIndicator, 'products' | 'source_ids'>,
  manifest: AtlasReleaseManifest,
) {
  const products: SourceProduct[] =
    indicator.products ??
    indicator.source_ids.map((source_id) => ({
      source_id,
      metric_ids: [],
      dataset_ids: [],
      release_ids: [],
      role: '',
    }));
  let acquired = 0;
  let released = 0;
  for (const product of products) {
    const published = productInRelease(product, manifest);
    if (published) released++;
    if (productAcquired(product, published)) acquired++;
  }
  const total = products.length;
  const complete = total > 0 && released === total;
  const stage =
    total === 0 ? 'selection' : acquired < total ? 'acquisition' : !complete ? 'integration' : 'complete';
  return { products, released, acquired, total, complete, stage } as const;
}
export type LedgerProgress = ReturnType<typeof ledgerProgress>;
