# Deploying `matterforhumanity.org` & `matterforhumanity.com` on Cloudflare

Both `matterforhumanity.org` and `matterforhumanity.com` are hosted on Cloudflare (`workers_dev: false`) using Wrangler Custom Domains, which automatically manage DNS records and edge TLS certificates on both zones.

## 1. Deploy the main static site (`matterforhumanity.org`)

`wrangler.jsonc` deploys `./site` as **Cloudflare Workers Static Assets** directly on `matterforhumanity.org` (zero Worker invocations per static request; `site/_headers` and `site/_redirects` apply at the edge):

```bash
python3 scripts/build.py --check
node --test tests/site.test.mjs
wrangler deploy
```

## 2. Deploy the canonical redirector (`www`, `.com`, `submit`)

`wrangler.redirect.jsonc` deploys `worker/redirect.mjs` onto:
- `www.matterforhumanity.org` → `301` → `https://matterforhumanity.org<path><query>`
- `matterforhumanity.com` → `301` → `https://matterforhumanity.org<path><query>`
- `www.matterforhumanity.com` → `301` → `https://matterforhumanity.org<path><query>`
- `submit.matterforhumanity.org` → `302` → `https://submit.craigmerry.com<path><query>`

```bash
wrangler deploy -c wrangler.redirect.jsonc
```

## 3. Optional: move GitHub OAuth directly onto `submit.matterforhumanity.org`

Right now `submit.matterforhumanity.org` serves a temporary `302` to `https://submit.craigmerry.com` so the existing GitHub OAuth App callback (`https://submit.craigmerry.com/auth/callback`) keeps working without interruption.

Whenever you want `rtlab-dropbox` to run directly at `https://submit.matterforhumanity.org`:
1. Remove `{ "pattern": "submit.matterforhumanity.org", "custom_domain": true }` from `wrangler.redirect.jsonc` and redeploy `wrangler deploy -c wrangler.redirect.jsonc`.
2. In `rtlab-runs/dropbox/wrangler.jsonc`, add `{ "pattern": "submit.matterforhumanity.org", "custom_domain": true }` to `routes`, set `PUBLIC_BASE_URL` to `"https://submit.matterforhumanity.org"`, and run `wrangler deploy`.
3. Update the Authorization Callback URL in your GitHub OAuth App settings to `https://submit.matterforhumanity.org/auth/callback`.
4. Update `dropboxUrl` in `site/assets/config.js` to `"https://submit.matterforhumanity.org"` and redeploy `matterforhumanity`.

## 4. Keep `craigmerry.com/rtlab/*` live

`craigmerry.com/rtlab/` remains the permanent home of the interactive RT Lab Eliashberg/Meissner notebook, the 27,187-spectrum Alexandria Atlas, `claims.json`, `corrections.json`, and existing citations. Both `craigmerry.com/rtlab/` and `matterforhumanity.org` cross-link to each other cleanly.
