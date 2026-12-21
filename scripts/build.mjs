import { cp, mkdir, readFile, readdir, stat } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const source = join(root, 'web');
const destination = join(root, 'dist');
const readJSON = async (path) => JSON.parse(await readFile(join(root, path), 'utf8'));
const lock = await readJSON('data/uci-source-lock.json');
const manifest = await readJSON('data/manifest.json');
const dashboard = await readJSON('dist/data/dashboard.json');
if (![lock.archiveSha256, lock.workbookSha256].every(hash => /^[a-f0-9]{64}$/.test(hash)) ||
    lock.archiveSha256 !== manifest.archiveSha256 || lock.workbookSha256 !== manifest.workbookSha256 ||
    lock.workbookBytes !== manifest.workbookBytes || lock.workbookSha256 !== dashboard.meta.sourceSha256) {
  throw new Error('Historical sources and exported dashboard must match the reviewed UCI lock.');
}
const required = ['index.html', 'market.js', 'market-model.mjs', 'lab.html', 'styles.css', 'app.js', 'model.mjs', 'demo-metrics.mjs'];
for (const file of required) {
  const entry = await stat(join(source, file));
  if (!entry.isFile()) throw new Error(`Missing web source: ${file}`);
}
await mkdir(destination, { recursive: true });
// Deliberately copy individual source entries: dist/data is owned by the pipeline.
const entries = await readdir(source, { withFileTypes: true });
if (entries.some((entry) => entry.name === 'data')) {
  throw new Error('web/data is reserved; analytical exports belong in dist/data.');
}
for (const entry of entries) {
  await cp(join(source, entry.name), join(destination, entry.name), { recursive: true });
}
console.log(`Built ${entries.length} web entries; retained analytical exports in dist/data.`);
