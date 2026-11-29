import { useEffect, useMemo, useState } from 'react';
import type { HistoricalCityDataset } from '@atlas/contracts';
import { loadCitySeries, type ReleaseBase } from './data';
import type { HistoricalCityPoint } from './components/MapView';

export function useCityPoints(release: ReleaseBase | null, year: number, enabled: boolean) {
  const files = useMemo(
    () =>
      enabled && release
        ? [release.historicalCities, ...release.historicalCityCompanions]
            .filter((series) => series.years.includes(year))
            .map((series) => series.data_file)
            .join('|')
        : '',
    [release, enabled, year],
  );
  const [result, setResult] = useState<{
    files: string;
    datasets?: HistoricalCityDataset[];
    error?: string;
  }>();
  useEffect(() => {
    if (!files || !release) return;
    let active = true;
    Promise.all(files.split('|').map((file) => loadCitySeries(release.manifest, file)))
      .then((datasets) => {
        if (active) setResult({ files, datasets });
      })
      .catch((error: Error) => {
        if (active) setResult({ files, error: error.message });
      });
    return () => {
      active = false;
    };
  }, [release, files]);
  const selected = files && result?.files === files ? result : undefined;
  const points = useMemo<HistoricalCityPoint[]>(
    () =>
      (selected?.datasets ?? []).flatMap((dataset) => {
        const byId = new Map(dataset.cities.map((city) => [city.id, city]));
        return dataset.observations
          .filter((observation) => observation.year === year)
          .flatMap((observation) => {
            const city = byId.get(observation.city_id);
            return city ? [{ city, observation }] : [];
          });
      }),
    [selected, year],
  );
  return { points, loading: Boolean(files && !selected), error: selected?.error };
}
