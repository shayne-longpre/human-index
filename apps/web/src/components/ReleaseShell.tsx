import type { ReactNode } from 'react';
import type { AtlasReleaseManifest } from '@atlas/contracts';

export function ReleaseStatus({ error }: { error?: string | null }) {
  return error ? (
    <main id="main-content" className="fatal-state" tabIndex={-1}>
      <span className="eyebrow">Atlas unavailable</span>
      <h1>The evidence release could not be opened.</h1>
      <p>{error}</p>
    </main>
  ) : (
    <main id="main-content" tabIndex={-1} className="loading-state" aria-live="polite">
      <div className="loading-mark" aria-hidden="true" />
      <span>Opening the evidence release…</span>
    </main>
  );
}

export function ReleaseShell({
  manifest,
  atlasUrl,
  active,
  children,
}: {
  manifest: AtlasReleaseManifest;
  atlasUrl?: string;
  active?: 'atlas' | 'sources';
  children: ReactNode;
}) {
  const pin = 'release=' + encodeURIComponent(manifest.release_id);
  const atlas = atlasUrl ?? '?' + pin;
  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="wordmark" href={atlas} aria-label="Atlas of Humanity home">
          <span className="wordmark-mark" aria-hidden="true">
            A
          </span>
          <span>Atlas of Humanity</span>
        </a>
        <nav className="site-tabs" aria-label="Primary navigation">
          <a href={atlas} aria-current={active === 'atlas' ? 'page' : undefined}>
            Atlas
          </a>
          <a href={'?page=sources&' + pin} aria-current={active === 'sources' ? 'page' : undefined}>
            Sources
          </a>
        </nav>
      </header>
      {children}
      <footer>
        <span>Atlas release {manifest.release_id}</span>
        <span>Published {manifest.published_on}</span>
      </footer>
    </div>
  );
}
