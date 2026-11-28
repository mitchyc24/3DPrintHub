// Renders a square product thumbnail from a GLB using headless Chromium and three.js.
// Usage: node thumbnail.mjs <model.glb> <out.webp> [--colour #RRGGBB] [--size 1200]
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { build } from 'esbuild';
import { chromium } from 'playwright';

const here = path.dirname(fileURLToPath(import.meta.url));
const [input, output, ...rest] = process.argv.slice(2);
if (!input || !output) {
  console.error('usage: node thumbnail.mjs <model.glb> <out.webp> [--colour #RRGGBB] [--size N]');
  process.exit(2);
}
const flag = (name, fallback) => {
  const i = rest.indexOf(name);
  return i >= 0 && rest[i + 1] ? rest[i + 1] : fallback;
};
const colour = flag('--colour', '#ECE8E1');
const size = Number(flag('--size', '1200'));

const bundle = await build({
  entryPoints: [path.join(here, 'scene.js')],
  bundle: true,
  format: 'iife',
  write: false,
  minify: true,
  logLevel: 'silent',
});

// A system Chromium (e.g. in a container image) can be supplied through CHROMIUM_PATH.
const executablePath = process.env.CHROMIUM_PATH || undefined;
const browser = await chromium.launch({
  executablePath,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
try {
  const page = await browser.newPage({ viewport: { width: size, height: size }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.setContent(
    `<!doctype html><html><body style="margin:0;background:#F4F1EC"><canvas id="c" width="${size}" height="${size}"></canvas></body></html>`,
  );
  await page.addScriptTag({ content: bundle.outputFiles[0].text });
  const glb = (await readFile(input)).toString('base64');
  const dataUrl = await page.evaluate(
    ([data, tint, px]) => window.renderThumbnail(data, tint, px),
    [glb, colour, size],
  );
  if (errors.length) throw new Error(errors.join('; '));
  if (!dataUrl.startsWith('data:image/webp')) throw new Error('the browser did not produce a WebP image');
  await writeFile(output, Buffer.from(dataUrl.split(',')[1], 'base64'));
} finally {
  await browser.close();
}
