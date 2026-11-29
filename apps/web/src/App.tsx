import { lazy, Suspense, useEffect, useState } from 'react';
import type { AtlasReleaseManifest } from '@atlas/contracts';
import { loadReleaseManifest } from './data';
import { ReleaseShell, ReleaseStatus } from './components/ReleaseShell';

const AtlasPage = lazy(() => import('./AtlasPage').then((module) => ({ default: module.AtlasPage })));
const SourcesPage = lazy(() =>
  import('./components/SourcesPage').then((module) => ({ default: module.SourcesPage })),
);

const ResearchPage = import.meta.env.DEV
  ? lazy(() => import('./components/ResearchPage').then((module) => ({ default: module.ResearchPage })))
  : null;

const referencePages = {
  sources: SourcesPage,
  review: lazy(() => import('./components/ReviewPage').then((m) => ({ default: m.ReviewPage }))),
  economics: lazy(() =>
    import('./components/EconomicsPage').then((m) => ({ default: m.EconomicsPage })),
  ),
  institutions: lazy(() =>
    import('./components/InstitutionsPage').then((m) => ({ default: m.InstitutionsPage })),
  ),
  conflict: lazy(() => import('./components/ConflictPage').then((m) => ({ default: m.ConflictPage }))),
  events: lazy(() =>
    import('./components/ConflictEventsPage').then((m) => ({ default: m.ConflictEventsPage })),
  ),
  labor: lazy(() => import('./components/LaborPage').then((m) => ({ default: m.LaborPage }))),
  places: lazy(() =>
    import('./components/AncientPlacesPage').then((m) => ({ default: m.AncientPlacesPage })),
  ),
  research: ResearchPage,
};

export function App() {
  const requested = new URLSearchParams(window.location.search).get('page');
  if (requested && Object.hasOwn(referencePages, requested)) {
    const page = requested as keyof typeof referencePages;
    if (referencePages[page]) return <ReferencePage page={page} />;
  }
  return (
    <Suspense fallback={<ReleaseStatus />}>
      <AtlasPage />
    </Suspense>
  );
}

function ReferencePage({ page }: { page: keyof typeof referencePages }) {
  const [manifest, setManifest] = useState<AtlasReleaseManifest | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    loadReleaseManifest()
      .then((result) => {
        if (active) setManifest(result);
      })
      .catch((cause: Error) => {
        if (active) setError(cause.message);
      });
    return () => {
      active = false;
    };
  }, []);
  if (!manifest) return <ReleaseStatus error={error} />;
  const Page = referencePages[page]!;
  return (
    <ReleaseShell manifest={manifest} active={page === 'sources' ? 'sources' : undefined}>
      <Suspense fallback={<p role="status">Opening the evidence…</p>}>
        <Page manifest={manifest} />
      </Suspense>
    </ReleaseShell>
  );
}
