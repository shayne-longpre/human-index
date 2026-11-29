import type { AtlasReleaseManifest, ResearchIndicator } from '@atlas/contracts';
export interface SourceProduct {
  source_id: string; metric_ids: string[]; dataset_ids: string[]; release_ids: string[]; role: string; acquired?: boolean; issue?: string;
}
export interface LedgerIndicator extends ResearchIndicator {
  products?: SourceProduct[]; synthesis?: string; gap_note?: string; mvp_priority?: 'later';
}
export function productInRelease(product: SourceProduct, manifest: AtlasReleaseManifest): boolean {
  const metrics = new Set(manifest.metrics.map(m => m.id as string));
  const datasets = new Set([...(manifest.economic_evidence?.datasets ?? []), ...(manifest.institutional_evidence?.datasets ?? [])].map(d => d.id));
  const releases = new Set(manifest.source_releases.map(s => s.id));
  return product.metric_ids.length + product.dataset_ids.length + product.release_ids.length > 0
    && product.metric_ids.every(id => metrics.has(id)) && product.dataset_ids.every(id => datasets.has(id)) && product.release_ids.every(id => releases.has(id));
}
export function ledgerProgress(indicator: LedgerIndicator, manifest: AtlasReleaseManifest) {
  const products: SourceProduct[] = indicator.products ?? indicator.source_ids.map(source_id => ({ source_id, metric_ids: [], dataset_ids: [], release_ids: [], role: '' }));
  const released = products.filter(p => productInRelease(p, manifest)).length;
  return { products, released, total: products.length, complete: products.length > 0 && released === products.length };
}
