import { createHash } from 'node:crypto';
import { cpSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { gzipSync } from 'node:zlib';
import type { Plugin } from 'vite';
import type { AtlasReleaseManifest } from '../../../packages/contracts/src/release';
import releases from '../releases.json';

export function releaseAssets(publicDir: string): Plugin {
  const root = path.join(publicDir, 'atlas/releases');
  const ids = [releases.current, ...releases.archives];
  const manifests = new Map(
    ids.map((id) => {
      const manifest: AtlasReleaseManifest = JSON.parse(
        readFileSync(path.join(root, id, 'manifest.json'), 'utf8'),
      );
      if (manifest.release_id !== id) throw new Error(`Wrong release manifest for ${id}`);
      return [id, manifest] as const;
    }),
  );
  const current = manifests.get(releases.current)!;
  const separateFiles: Record<string, string[]> = {};
  const cityYears: Record<string, number[]> = {};
  function verifiedBytes(id: string, file: string) {
    const bytes = readFileSync(path.join(root, id, file));
    const ref = manifests.get(id)!.artifacts[file];
    if (bytes.length !== ref.bytes || createHash('sha256').update(bytes).digest('hex') !== ref.sha256)
      throw new Error(`Release artifact does not match its manifest: ${id}/${file}`);
    return bytes;
  }
  for (const [id, manifest] of manifests) {
    if (id !== releases.current)
      separateFiles[id] = Object.keys(manifest.artifacts).filter(
        (file) => manifest.artifacts[file].sha256 !== current.artifacts[file]?.sha256,
      );
    for (const ref of [manifest.historical_cities, ...(manifest.historical_city_companions ?? [])]) {
      const hash = manifest.artifacts[ref.data_file].sha256;
      if (!cityYears[hash])
        cityYears[hash] = JSON.parse(verifiedBytes(id, ref.data_file).toString()).years;
    }
  }
  return {
    name: 'atlas-release-assets',
    config: (_config, { mode }) => ({
      define: {
        __ATLAS_SEPARATE_FILES__: JSON.stringify(separateFiles),
        __ATLAS_CITY_YEARS__: JSON.stringify(cityYears),
      },
      build: { copyPublicDir: mode === 'archive' },
    }),
    configurePreviewServer(server) {
      // Resolve raw archived bookmarks in preview using the same published file identity.
      server.middlewares.use((request, response, next) => {
        const match = /^\/atlas\/releases\/([^/]+)\/(.+)$/.exec(request.url?.split('?')[0] ?? '');
        if (match && match[1] !== releases.current) {
          const entry = manifests.get(match[1])?.artifacts[match[2]];
          if (entry && entry.sha256 === current.artifacts[match[2]]?.sha256) {
            response
              .writeHead(307, { Location: `/atlas/releases/${releases.current}/${match[2]}` })
              .end();
            return;
          }
        }
        next();
      });
    },
    writeBundle({ dir }) {
      if (!dir) throw new Error('Atlas needs a static output directory');
      cpSync(publicDir, dir, { recursive: true, filter: (src) => src !== root });
      const out = path.join(dir, 'atlas/releases');
      for (const [id, manifest] of manifests) {
        const base = path.join(out, id);
        mkdirSync(base, { recursive: true });
        cpSync(path.join(root, id, 'manifest.json'), path.join(base, 'manifest.json'));
        for (const file of separateFiles[id] ?? Object.keys(manifest.artifacts)) {
          const dest = path.join(base, file);
          const bytes = verifiedBytes(id, file);
          mkdirSync(path.dirname(dest), { recursive: true });
          writeFileSync(dest, bytes);
          // Many static hosts serve GeoJSON uncompressed. Keep the original for direct downloads.
          if (file.endsWith('.geojson')) writeFileSync(dest + '.gzip', gzipSync(bytes));
        }
      }
    },
  };
}
