import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { gunzipSync } from 'node:zlib';
import { afterEach, beforeEach, expect, it } from 'vitest';
import { build } from 'vite';
import { releaseAssets } from '../build/releaseAssets';
import releases from '../releases.json';

let root: string, publicDir: string;
const shared = '{"type":"FeatureCollection","features":[]}';
function file(dir: string, release: string, name: string) {
  return path.join(root, dir, 'atlas/releases', release, name);
}
beforeEach(() => {
  root = realpathSync(mkdtempSync(path.join(tmpdir(), 'atlas-packaging-')));
  publicDir = path.join(root, 'public');
  writeFileSync(path.join(root, 'index.html'), '<title>Packaging test</title>');
  for (const release of [releases.current, ...releases.archives, 'legacy']) {
    const contents = {
      'geometry.geojson': shared,
      'cities.json': '{"years":[1000]}',
      'series.json': release === releases.archives[0] ? '{"value":1}' : '{"value":2}',
    };
    mkdirSync(file('public', release, ''), { recursive: true });
    const artifacts = Object.fromEntries(
      Object.entries(contents).map(([name, bytes]) => {
        writeFileSync(file('public', release, name), bytes);
        return [
          name,
          { bytes: Buffer.byteLength(bytes), sha256: createHash('sha256').update(bytes).digest('hex') },
        ];
      }),
    );
    writeFileSync(
      file('public', release, 'manifest.json'),
      JSON.stringify({
        release_id: release,
        artifacts,
        historical_cities: { data_file: 'cities.json' },
      }),
    );
  }
});
afterEach(() => rmSync(root, { recursive: true, force: true }));

function pack(mode: string) {
  return build({
    root,
    publicDir,
    configFile: false,
    mode,
    logLevel: 'silent',
    plugins: [releaseAssets(publicDir)],
  });
}

it('packages shared bytes once, keeps divergent evidence and restores raw paths in archive mode', async () => {
  await pack('production');
  expect(readFileSync(file('dist', releases.archives[0], 'series.json'), 'utf8')).toBe('{"value":1}');
  expect(existsSync(file('dist', releases.archives[1], 'series.json'))).toBe(false);
  expect(existsSync(file('dist', releases.archives[1], 'manifest.json'))).toBe(true);
  expect(existsSync(file('dist', 'legacy', 'manifest.json'))).toBe(false);
  expect(
    gunzipSync(readFileSync(file('dist', releases.current, 'geometry.geojson.gzip'))).toString(),
  ).toBe(shared);
  await pack('archive');
  expect(readFileSync(file('dist', releases.archives[1], 'series.json'), 'utf8')).toBe('{"value":2}');
  expect(existsSync(file('dist', 'legacy', 'manifest.json'))).toBe(true);
});

it('rejects changed bytes even if the file size matches the published size', async () => {
  writeFileSync(file('public', releases.current, 'series.json'), '{"value":9}');
  await expect(pack('production')).rejects.toThrow('does not match its manifest');
});
