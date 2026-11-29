import { useEffect, useState } from 'react';
import { loadReleaseArtifact } from './data';

/** Only expose results belonging to the selected file, including after failed loads. */
export function useReleaseArtifact<T>(file?: string) {
  const [result, setResult] = useState<{ file: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!file) return;
    let active = true;
    loadReleaseArtifact<T>(file)
      .then((data) => {
        if (active) setResult({ file, data });
      })
      .catch((cause: Error) => {
        if (active) setResult({ file, error: cause.message });
      });
    return () => {
      active = false;
    };
  }, [file]);
  return result?.file === file ? result : undefined;
}
