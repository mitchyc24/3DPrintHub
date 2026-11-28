// Copies the generated catalog into public/catalog so Next can serve it.
// Source: <repo>/build/catalog when the pipeline has run, else the dev fixture.
// Skipped when CATALOG_URL is set (the catalog is then fetched remotely).
import {cp, rm, stat} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const built = path.resolve(appDir, '../../build/catalog');
const fixture = path.join(appDir, 'fixtures/catalog');
const target = path.join(appDir, 'public/catalog');

async function isFile(file) {
  try {
    return (await stat(file)).isFile();
  } catch {
    return false;
  }
}

if (process.env.CATALOG_URL) {
  console.log(`[sync-catalog] CATALOG_URL is set (${process.env.CATALOG_URL}); nothing to copy.`);
} else {
  const useBuilt = await isFile(path.join(built, 'catalog.json'));
  const source = useBuilt ? built : fixture;
  await rm(target, {recursive: true, force: true});
  await cp(source, target, {recursive: true});
  console.log(
    `[sync-catalog] ${useBuilt ? 'pipeline build' : 'fixture (build/catalog not found)'}: ` +
      `${path.relative(appDir, source)} -> ${path.relative(appDir, target)}`,
  );
}
