import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { buildRedirectResponse } from '../worker/redirect.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const SITE = path.join(ROOT, 'site');

function walk(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    if (statSync(p).isDirectory()) out.push(...walk(p));
    else out.push(p);
  }
  return out;
}

test('build.py --check confirms all generated pages are fresh', () => {
  const out = execFileSync('python3', [path.join(ROOT, 'scripts', 'build.py'), '--check'], { encoding: 'utf8' });
  assert.match(out, /matterforhumanity site up to date/);
});

test('all expected routes, data snapshots, security headers, and Cloudflare Pages files exist', () => {
  const required = [
    'index.html',
    'research/index.html',
    'collaborate/index.html',
    'donate/index.html',
    'tracks/index.html',
    'tracks/superconductors/index.html',
    'tracks/batteries/index.html',
    'tracks/climate-catalysts/index.html',
    'tracks/clean-magnets/index.html',
    'tracks/clean-solar/index.html',
    'board/index.html',
    'partners/index.html',
    'mission/index.html',
    'llms.txt',
    'robots.txt',
    'sitemap.xml',
    '_headers',
    '_redirects',
    'data/tracks.json',
    'data/board.json',
    'data/times.json',
    'data/hypotheses.json',
    'data/dryruns/h3s-200gpa-dryrun.json',
    'data/dryruns/feni-l10-dryrun.json',
    'data/dryruns/nafeo2-pbe-dryrun.json',
    'data/dryruns/si-diamond-dryrun.json',
    'data/dryruns/pt-fcc-dryrun.json',
    'assets/site.css',
    'assets/config.js',
    'assets/app.js',
    'assets/wire-sim.js',
    'assets/favicon.svg',
    'assets/fonts/AlegreyaSans-400.woff2',
    'assets/fonts/AlegreyaSans-700.woff2',
  ];
  for (const rel of required) {
    assert.ok(existsSync(path.join(SITE, rel)), `missing required file site/${rel}`);
  }
  assert.ok(existsSync(path.join(ROOT, 'wrangler.jsonc')), 'missing wrangler.jsonc');
});

test('zero external CDNs, zero 300 K, exact mission & non-claim wording, and syntactically valid JS', () => {
  const files = walk(SITE).filter((p) => /\.(html|css|js|txt|xml|json)$/.test(p));
  const htmlFiles = files.filter((p) => p.endsWith('.html'));

  for (const f of files) {
    const rel = path.relative(SITE, f);
    const text = readFileSync(f, 'utf8');
    assert.equal(/fonts\.googleapis|cdn\.|unpkg\.|jsdelivr|cdnjs/i.test(text), false, `${rel} references external CDN`);
    assert.equal(/\b300\s*K\b/.test(text), false, `${rel} states 300 K instead of 293 K`);
  }

  for (const f of htmlFiles) {
    const rel = path.relative(SITE, f);
    const html = readFileSync(f, 'utf8');
    assert.ok(html.includes('humanitarian and physical-world (environmental) funds'), `${rel} missing public-benefit funds wording`);
    assert.ok(html.includes('Donors are not paid and the lab takes no payments'), `${rel} missing no-payments line`);
    assert.ok(html.includes('zero experimental measurements'), `${rel} missing zero-experimental-measurements honesty line`);
    // Every internal root-relative href resolves to a real file or directory index.html in site/
    for (const m of html.matchAll(/href="(\/[^"#?]*)"/g)) {
      const target = m[1];
      const exact = path.join(SITE, target);
      const asDir = path.join(SITE, target, 'index.html');
      assert.ok(existsSync(exact) || existsSync(asDir), `${rel} has broken internal link: ${target}`);
    }
  }

  for (const jsRel of ['assets/config.js', 'assets/app.js', 'assets/wire-sim.js']) {
    const code = readFileSync(path.join(SITE, jsRel), 'utf8');
    assert.doesNotThrow(() => new Function(code), `${jsRel} failed JS syntax check`);
  }
});

test('no private candidate ids leak into any served file and tracks.json matches schema', () => {
  const tracks = JSON.parse(readFileSync(path.join(SITE, 'data', 'tracks.json'), 'utf8'));
  assert.equal(tracks.schema, 'rtlab.tracks.v1');
  assert.deepEqual(tracks.tracks.map((t) => t.id), [
    'superconductors', 'batteries', 'climate-catalysts', 'clean-magnets', 'clean-solar',
  ]);
  for (const t of tracks.tracks) {
    const pageHtml = readFileSync(path.join(SITE, 'tracks', t.id, 'index.html'), 'utf8');
    assert.ok(pageHtml.includes(t.dry_run.id), `${t.id} track page missing dry_run id ${t.dry_run.id}`);
    assert.ok(pageHtml.includes('define-track.yml'), `${t.id} track page missing define-track.yml feedback CTA`);
    assert.ok(pageHtml.includes('id="gates"') && pageHtml.includes('id="dry-run"'), `${t.id} track page missing gates or dry-run section`);
  }
  const collabHtml = readFileSync(path.join(SITE, 'collaborate', 'index.html'), 'utf8');
  assert.ok(collabHtml.includes('h3s-200gpa-dryrun') && collabHtml.includes('feni-l10-dryrun') && collabHtml.includes('nafeo2-pbe-dryrun') && collabHtml.includes('si-diamond-dryrun') && collabHtml.includes('pt-fcc-dryrun'));
  const supHtml = readFileSync(path.join(SITE, 'tracks', 'superconductors', 'index.html'), 'utf8');
  assert.ok(supHtml.includes('h3s-200gpa-dryrun') && supHtml.includes('2026-12-16-lasch-nature-2026.md'));
  const resHtml = readFileSync(path.join(SITE, 'research', 'index.html'), 'utf8');
  for (const needle of ['preflight.py', 'run_prescreen.py', 'tier3_handoff.py', 'dryrun-bench.ipynb', 'covalent_framework_1bar', 'SSCHA Watchlist', 'request-verification.yml']) {
    assert.ok(resHtml.includes(needle), `research/index.html missing ${needle}`);
  }
  for (const f of walk(SITE).filter((p) => !p.endsWith('.woff2'))) {
    const text = readFileSync(f, 'utf8');
    const leaks = [...text.matchAll(/\b(c\d{3}|agm\d{5,})\b/g)].map((m) => m[1]);
    assert.deepEqual(leaks, [], `${path.relative(SITE, f)} leaks id: ${leaks.join(', ')}`);
  }
});

test('canonical redirect worker forwards www, .com, and submit subdomain cleanly', () => {
  for (const host of ['www.matterforhumanity.org', 'matterforhumanity.com', 'www.matterforhumanity.com']) {
    const res = buildRedirectResponse(`https://${host}/donate/?track=batteries`);
    assert.equal(res.status, 301);
    assert.equal(res.headers.get('location'), 'https://matterforhumanity.org/donate/?track=batteries');
    assert.ok(res.headers.get('strict-transport-security')?.includes('max-age=31536000'));
  }
  const sub = buildRedirectResponse('https://submit.matterforhumanity.org/?job=mgb2-grid-16');
  assert.equal(sub.status, 302);
  assert.equal(sub.headers.get('location'), 'https://submit.craigmerry.com/?job=mgb2-grid-16');
  assert.equal(sub.headers.get('cache-control'), 'no-store');
});
