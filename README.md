# Matter for Humanity (`matterforhumanity.org`)

Standalone, zero-CDN site on **Cloudflare Workers Static Assets** for **Matter for Humanity** — an open materials compute commons turning spare cloud CPU credits (including expiring Google AI Pro / Ultra Colab units), volunteer computers, and partner HPC clusters into independently verified Quantum ESPRESSO physics across 5 humanitarian and environmental tracks (with **RT Lab** as the flagship Superconductors track).

> **Scientific honesty & public-benefit mission:** No room-temperature superconductor or breakthrough material is claimed as found, and this project has made zero experimental measurements. Any discovery from this project will go toward development and licensing dedicated to benefiting humanity through **humanitarian** and **physical-world (environmental)** funds. Donors are not paid and the lab takes no payments.

## Domains & Routing

- `https://matterforhumanity.org` — primary site deployed via `wrangler.jsonc` (Cloudflare Workers Static Assets, zero Worker invocations per static request, `_headers` + `_redirects` enforced at the edge).
- `https://www.matterforhumanity.org`, `https://matterforhumanity.com`, `https://www.matterforhumanity.com` — canonical `301` redirect to `https://matterforhumanity.org` preserving path and query string via `wrangler.redirect.jsonc` (`worker/redirect.mjs`).
- `https://submit.matterforhumanity.org` — temporary `302` redirect to `https://submit.craigmerry.com` while GitHub OAuth stays anchored there (see `DEPLOY.md` to migrate the OAuth callback later).

## Structure

- `scripts/build.py` — deterministic Python static site builder (zero third-party dependencies). Generates all 14 HTML/TXT/XML files under `site/` from `site/data/tracks.json`, `site/data/board.json`, and `site/data/times.json`.
- `scripts/sync_data.py` — syncs data snapshots from `craigm26/rtlab-runs` and rebuilds `site/`.
- `site/` — static output (`/` home, `/donate/`, `/tracks/`, `/tracks/<slug>/`, `/board/`, `/partners/`, `/mission/`, `/llms.txt`, `/_headers`, `/_redirects`).
- `worker/redirect.mjs` — canonical edge redirector for `www`, `.com`, and `submit.matterforhumanity.org`.
- `tests/site.test.mjs` — zero-dependency Node test suite checking freshness, zero external CDNs, strict scientific honesty & mission invariants, zero private ID leaks, JS compilation, internal links, and redirect Worker behavior.
- `DEPLOY.md` — deployment and optional OAuth migration notes.

## Commands

```bash
python3 scripts/build.py                              # rebuild site/
python3 scripts/build.py --check                      # verify site/ is up to date
node --test tests/site.test.mjs                       # run full static & redirect test suite
wrangler deploy                                       # deploy matterforhumanity.org
wrangler deploy -c wrangler.redirect.jsonc            # deploy www / .com / submit redirector
```
