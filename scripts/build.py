#!/usr/bin/env python3
"""Deterministic static site builder for matterforhumanity.org (Cloudflare Pages).

Reads site/data/tracks.json, site/data/board.json, and site/data/times.json and writes:
  - site/index.html
  - site/donate/index.html
  - site/tracks/index.html
  - site/tracks/<track-id>/index.html  (all 5 humanitarian tracks)
  - site/board/index.html
  - site/partners/index.html
  - site/mission/index.html
  - site/llms.txt, site/robots.txt, site/sitemap.xml

Usage:
  python3 scripts/build.py           # write generated pages
  python3 scripts/build.py --check   # exit 1 if any generated file is stale
"""
import html as H
import json
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
ORIGIN = 'https://matterforhumanity.org'
RUNS_REPO = 'https://github.com/craigm26/rtlab-runs'
AUTO_DONOR_URL = 'https://colab.research.google.com/github/craigm26/rtlab-runs/blob/main/notebooks/auto-donor.ipynb'
DROPBOX_URL = 'https://submit.craigmerry.com'
PROPOSE_URL = 'https://github.com/craigm26/rtlab-runs/issues/new?template=propose-job.yml'
RTLAB_URL = 'https://craigmerry.com/rtlab/'
PLUGIN_URL = 'https://github.com/craigm26/antigravity-plugins'

MISSION_STATEMENT = (
    'No room-temperature superconductor or breakthrough material is claimed as found, and this project '
    'has made zero experimental measurements. Any discovery from this project will go toward development '
    'and licensing dedicated to benefiting humanity through humanitarian and physical-world (environmental) '
    'funds. Donors are not paid and the lab takes no payments.'
)

TRACK_ICONS = {
    'superconductors': '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="16" cy="16" r="10"/><path d="M8 16c3-4 5-4 8 0s5 4 8 0"/><circle cx="12" cy="16" r="1.6" fill="currentColor"/><circle cx="20" cy="16" r="1.6" fill="currentColor"/></svg>',
    'batteries': '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="10" width="18" height="12" rx="2.5"/><path d="M24 14h2.5v4H24M11 16h4M13 14v4M18 16h3"/></svg>',
    'climate-catalysts': '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 6c-5 5-8 9-8 13a8 8 0 0 0 16 0c0-4-3-8-8-13Z"/><path d="M13 20c1.2 1.4 3.6 1.4 5 0"/></svg>',
    'clean-magnets': '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 9v9a7 7 0 0 0 14 0V9"/><path d="M9 13h4M19 13h4M9 9h4v4H9zM19 9h4v4h-4z"/></svg>',
    'clean-solar': '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="16" cy="16" r="5"/><path d="M16 5v3M16 24v3M5 16h3M24 16h3M8.2 8.2l2.1 2.1M21.7 21.7l2.1 2.1M23.8 8.2l-2.1 2.1M10.3 21.7l-2.1 2.1"/></svg>',
}

BRAND_SVG = (
    '<svg viewBox="0 0 64 64" fill="none" aria-hidden="true">'
    '<rect width="64" height="64" rx="14" fill="#141c13"/>'
    '<polygon points="32,10 51,21 51,43 32,54 13,43 13,21" stroke="#f6f4ee" stroke-width="2.8" fill="none"/>'
    '<line x1="32" y1="10" x2="32" y2="54" stroke="#7dd4be" stroke-width="2.2" stroke-opacity=".8"/>'
    '<line x1="13" y1="21" x2="51" y2="43" stroke="#7dd4be" stroke-width="2.2" stroke-opacity=".8"/>'
    '<line x1="51" y1="21" x2="13" y2="43" stroke="#7dd4be" stroke-width="2.2" stroke-opacity=".8"/>'
    '<circle cx="32" cy="32" r="5.5" fill="#7dd4be"/>'
    '</svg>'
)


def load_data():
    tracks_doc = json.loads((SITE / 'data' / 'tracks.json').read_text(encoding='utf-8'))
    board_doc = json.loads((SITE / 'data' / 'board.json').read_text(encoding='utf-8'))
    times_doc = json.loads((SITE / 'data' / 'times.json').read_text(encoding='utf-8'))
    return tracks_doc, board_doc, times_doc


def track_stats(board_doc, track_id):
    jobs = board_doc.get('jobs', {})
    total = open_n = conf = 0
    for j in jobs.values():
        if (j.get('track') or 'superconductors') != track_id:
            continue
        total += 1
        if j.get('state') in ('confirmed', 'confirmed unstable'):
            conf += 1
        else:
            open_n += 1
    return total, open_n, conf


def propose_url_for(track_id):
    title = urllib.parse.quote_plus(f'Job proposal: [{track_id}] ')
    return f'{PROPOSE_URL}&title={title}'


def shell(title, description, canonical_path, active_nav, body_html, *, extra_scripts=()):
    nav_items = [
        ('/tracks/', 'Tracks', 'tracks'),
        ('/donate/', 'Donate Compute', 'donate'),
        ('/board/', 'Live Board', 'board'),
        ('/partners/', 'Partner Labs', 'partners'),
        ('/mission/', 'Mission', 'mission'),
    ]
    nav_links = []
    for href, label, key in nav_items:
        cur = ' aria-current="page"' if key == active_nav else ''
        nav_links.append(f'<a href="{href}"{cur}>{H.escape(label)}</a>')
    nav_links.append('<a class="nav-cta" href="/donate/">Donate a Run</a>')

    scripts = ['<script src="/assets/config.js" defer></script>', '<script src="/assets/app.js" defer></script>']
    for sc in extra_scripts:
        scripts.append(f'<script src="{sc}" defer></script>')

    canon = f'{ORIGIN}{canonical_path}'
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{H.escape(title)}</title>
<meta name="description" content="{H.escape(description)}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Matter for Humanity">
<meta property="og:title" content="{H.escape(title)}">
<meta property="og:description" content="{H.escape(description)}">
<meta property="og:url" content="{canon}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{H.escape(title)}">
<meta name="twitter:description" content="{H.escape(description)}">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/assets/fonts/AlegreyaSans-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/AlegreyaSans-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="alternate" type="text/plain" href="/llms.txt" title="LLM &amp; AI agent summary">
<link rel="stylesheet" href="/assets/site.css">
{"".join(scripts)}
</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
<header class="mast">
 <div class="wrap mast-in">
  <a class="brand" href="/">
   {BRAND_SVG}
   <span class="brand-text"><b>Matter for Humanity</b><span>Open Materials Compute Commons</span></span>
  </a>
  <nav class="nav" aria-label="Primary navigation">
   {"".join(nav_links)}
  </nav>
 </div>
</header>
<main id="main">
{body_html}
</main>
<footer class="foot">
 <div class="wrap">
  <div class="foot-grid">
   <div>
    <h4>Matter for Humanity</h4>
    <p>{H.escape(MISSION_STATEMENT)}</p>
   </div>
   <div>
    <h4>Research Tracks</h4>
    <ul>
     <li><a href="/tracks/superconductors/">Superconductors (RT Lab)</a></li>
     <li><a href="/tracks/batteries/">Cobalt-Free Batteries</a></li>
     <li><a href="/tracks/climate-catalysts/">Climate Catalysts</a></li>
     <li><a href="/tracks/clean-magnets/">Clean Magnets</a></li>
     <li><a href="/tracks/clean-solar/">Clean Solar</a></li>
    </ul>
   </div>
   <div>
    <h4>Participate</h4>
    <ul>
     <li><a href="/donate/">Donate Spare Compute</a></li>
     <li><a href="/board/">Live Verification Board</a></li>
     <li><a href="{DROPBOX_URL}" target="_blank" rel="noopener" data-dropbox-link>Upload Result (.tgz)</a></li>
     <li><a href="{PROPOSE_URL}" target="_blank" rel="noopener">Propose a Published Job</a></li>
     <li><a href="/partners/">University &amp; HPC Partners</a></li>
    </ul>
   </div>
   <div>
    <h4>Open Records</h4>
    <ul>
     <li><a href="/mission/">Governance &amp; Honesty</a></li>
     <li><a href="{RTLAB_URL}" target="_blank" rel="noopener">RT Lab Physics Notebook</a></li>
     <li><a href="{RUNS_REPO}" target="_blank" rel="noopener">GitHub (rtlab-runs)</a></li>
     <li><a href="/data/tracks.json">tracks.json</a> &middot; <a href="/llms.txt">llms.txt</a></li>
     <li><a href="{PLUGIN_URL}" target="_blank" rel="noopener">Antigravity RT Lab Plugin</a></li>
    </ul>
   </div>
  </div>
  <div class="foot-base">
   <span>Matter for Humanity &middot; Flagship track powered by RT Lab (Craig Merry)</span>
   <span>Published crystals only &middot; Outputs shared under CC BY 4.0 &middot; Code MIT</span>
  </div>
 </div>
</footer>
</body>
</html>
'''


def build_home(tracks_doc, board_doc):
    tracks = tracks_doc['tracks']
    total_jobs = len(board_doc.get('jobs', {}))
    cards = []
    for idx, t in enumerate(tracks):
        tot, open_n, conf = track_stats(board_doc, t['id'])
        badge_cls = 'badge badge-active' if tot > 0 else 'badge'
        badge_txt = f'Active &middot; {open_n} open runs' if open_n > 0 else (f'Active &middot; {conf} confirmed' if tot > 0 else 'Accepting proposals')
        pressed = 'true' if idx == 0 else 'false'
        ico = TRACK_ICONS.get(t['id'], '')
        cards.append(
            f'<button type="button" class="track-card" data-home-track="{H.escape(t["id"])}" aria-pressed="{pressed}">'
            f'<div class="track-top"><span class="track-ico" aria-hidden="true">{ico}</span>'
            f'<span class="{badge_cls}" data-track-badge="{H.escape(t["id"])}">{badge_txt}</span></div>'
            f'<h3>{H.escape(t["name"])}</h3>'
            f'<p>{H.escape(t["tagline"])}</p>'
            f'<span class="track-more">Inspect track &rarr;</span>'
            f'</button>'
        )
    first = tracks[0]
    first_obs = ''.join(f'<span>{H.escape(o)}</span>' for o in first['key_observables'])
    body = f'''
<section class="hero">
 <div class="wrap">
  <p class="kicker">Open science &middot; Published crystals only &middot; Zero hype, zero experimental claims</p>
  <h1>Open materials science, powered by spare compute, dedicated to humanity.</h1>
  <p class="hero-lead"><strong>Matter for Humanity</strong> turns unused cloud CPU credits (including expiring <strong>Google AI Pro</strong>, <strong>Google AI Ultra</strong>, and <strong>Colab Pro</strong> units) and volunteer machines into independently double-checked Quantum ESPRESSO physics calculations &mdash; starting with our flagship room-temperature superconductivity track (<strong>RT Lab</strong>) and expanding across batteries, clean catalysts, rare-earth-free magnets, and lead-free solar.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="/donate/">Donate Spare Compute (10 min)</a>
   <a class="btn" href="#tracks">Choose a Research Track</a>
   <a class="btn" href="/board/">View Live Run Board</a>
  </div>

  <div class="pulse-strip" aria-label="Platform snapshot">
   <div class="pulse-item"><span>Humanitarian Tracks</span><strong>{len(tracks)} missions</strong><small>Superconductors active; 4 tracks open for proposals</small></div>
   <div class="pulse-item"><span>Published Board Jobs</span><strong id="pulse-jobs">{total_jobs} jobs</strong><small id="pulse-sync">Synced from rtlab-runs board.json</small></div>
   <div class="pulse-item"><span>Typical Browser Run</span><strong>~0.03&ndash;0.15 u</strong><small>CPU-only, auto-disconnects, zero coding</small></div>
   <div class="pulse-item"><span>Experimental Claims</span><strong>0 found</strong><small>Computed models only &middot; 100% open CC BY 4.0</small></div>
  </div>

  <aside class="covenant" aria-label="Public-benefit commitment and scientific honesty">
   <p><strong>Public-benefit commitment:</strong> {H.escape(MISSION_STATEMENT)}</p>
  </aside>
 </div>
</section>

<section class="band band-alt" id="tracks" aria-labelledby="h-tracks">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-tracks">Five materials research tracks that benefit humanity</h2>
   <p>Every calculation uses pre-registered, SHA-256-pinned Quantum ESPRESSO recipes on already-published crystals. Select any track to inspect what donated CPU runs compute, what the honest caveats are, and how to donate or propose a job.</p>
  </div>

  <div class="track-grid" role="group" aria-label="Select a humanitarian materials research track">
   {"".join(cards)}
  </div>

  <div class="mission-detail" id="home-track-detail" aria-live="polite">
   <div class="md-head">
    <div>
     <span class="badge badge-active" id="hd-status">Active &middot; {total_jobs} open runs</span>
     <h3 id="hd-title">{H.escape(first["name"])}</h3>
    </div>
    <span class="badge" id="hd-recipe">QE recipes: {", ".join(first["recipes"])}</span>
   </div>
   <div class="md-cols">
    <div><h4>Why it matters to humanity</h4><p id="hd-why">{H.escape(first["why_humanity"])}</p></div>
    <div><h4>What Quantum ESPRESSO computes</h4><p id="hd-qe">{H.escape(first["what_qe_computes"])}</p><div class="obs-row" id="hd-obs">{first_obs}</div></div>
    <div><h4>Honest scientific caveat</h4><p id="hd-caveat">{H.escape(first["honest_caveat"])}</p></div>
   </div>
   <div class="cli-strip">
    <span>CLI / Colab command:</span>
    <code id="hd-cli">rtlab-donate auto --track superconductors --max-runs 3 --budget-units 0.5</code>
    <button type="button" class="btn btn-sm" data-copy-target="hd-cli">Copy</button>
   </div>
   <div class="action-row">
    <a class="btn btn-primary" id="hd-track-page" href="/tracks/superconductors/">Open Superconductors Track Page</a>
    <a class="btn" id="hd-donate" href="/donate/?track=superconductors">Donate Compute to This Track</a>
    <a class="btn" id="hd-propose" href="{propose_url_for("superconductors")}" target="_blank" rel="noopener">Propose a Published Job</a>
   </div>
  </div>
 </div>
</section>

<section class="band" aria-labelledby="h-how">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-how">Turn expiring credits into verified open science in 3 steps</h2>
   <p>Have <strong>Google AI Pro</strong> or <strong>Google AI Ultra</strong>? Your subscription already bundles monthly Google Colab compute units that expire if unused. One person's calculation is never trusted on its own &mdash; every job waits for a second, independent donor to reproduce the exact same numbers.</p>
  </div>
  <div class="grid-3">
   <article class="card">
    <span class="step-num" aria-hidden="true">1</span>
    <h3>Pick a track &amp; open Auto-Donor</h3>
    <p class="muted">Choose a humanitarian track (or all active tracks) and press <strong>Runtime &rarr; Run all</strong> in Google Colab. Want to batch multiple runs? Set <code>max_runs</code> and a fail-closed <code>max_credit_units</code> cap right in Step 1.</p>
   </article>
   <article class="card">
    <span class="step-num" aria-hidden="true">2</span>
    <h3>Run SHA-256-verified Quantum ESPRESSO</h3>
    <p class="muted">Your browser VM verifies every input hash, runs CPU-only Quantum ESPRESSO 7.4 (never expensive GPUs), plots your spectrum or density of states, downloads your <code>.tgz</code> file, and auto-disconnects so no idle units burn.</p>
   </article>
   <article class="card">
    <span class="step-num" aria-hidden="true">3</span>
    <h3>Drop your file(s) on the automated judge</h3>
    <p class="muted">Sign in with GitHub on the dropbox (so nobody can confirm their own run) and drag one or all <code>.tgz</code> files in at once. The judge rechecks every input byte and updates the public board automatically.</p>
   </article>
  </div>
  <div class="hero-cta">
   <a class="btn btn-primary" href="{AUTO_DONOR_URL}" target="_blank" rel="noopener">Launch 1-Click Auto-Donor in Colab</a>
   <a class="btn" href="/donate/">Estimate Your Spare Credit Impact</a>
   <a class="btn" href="/partners/">University &amp; HPC Cluster Guide</a>
  </div>
 </div>
</section>
'''
    return shell(
        'Matter for Humanity — Open Materials Compute Commons',
        'Donate spare Google AI Pro/Ultra Colab units or CPU time to independently verify open Quantum ESPRESSO materials science across superconductors, batteries, climate catalysts, clean magnets, and clean solar. Zero breakthroughs claimed; public-benefit licensing.',
        '/',
        'home',
        body,
    )


def build_donate(tracks_doc):
    options = ['<option value="all" selected>All active tracks</option>']
    for t in tracks_doc['tracks']:
        options.append(f'<option value="{H.escape(t["id"])}">{H.escape(t["name"])}</option>')
    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">Zero coding required &middot; Fail-closed credit caps &middot; CPU-only &middot; Zero passwords stored</p>
  <h1>Donate spare compute to open materials science</h1>
  <p class="hero-lead">Whether you have 10 minutes in a Chrome tab with expiring <strong>Google AI Pro / Ultra</strong> credits, want a hard-capped monthly CLI timer, or prefer running free Docker containers on your own hardware, every verified run independently double-checks published physics.</p>
 </div>
</section>

<section class="band" aria-labelledby="h-est">
 <div class="wrap">
  <div class="grid-2">
   <div class="card card-strong">
    <h2 id="h-est" style="font-size:1.55rem">Spare Credit Impact Estimator</h2>
    <p class="small">Select your subscription and research track to see how many independent crystal checks your expiring monthly Colab units can fund (for $0 beyond what you already pay).</p>
    <div class="field">
     <label for="don-track">Materials research track</label>
     <select id="don-track">{"".join(options)}</select>
    </div>
    <div class="filter-group" style="margin-top:.85rem" role="group" aria-label="Choose your plan">
     <button type="button" class="pill" data-plan="pro" aria-pressed="true">Google AI Pro</button>
     <button type="button" class="pill" data-plan="ultra" aria-pressed="false">Google AI Ultra</button>
     <button type="button" class="pill" data-plan="colab" aria-pressed="false">Colab Pro</button>
     <button type="button" class="pill" data-plan="free" aria-pressed="false">No paid plan (Docker)</button>
    </div>
    <p class="small" id="don-plan-note" style="margin-top:.5rem"></p>

    <div id="don-colab-panel">
     <div class="dial">
      <label for="don-units">Spare monthly units to donate</label>
      <span class="out" id="don-units-out">10 units / month</span>
      <input type="range" id="don-units" min="0.5" max="60" step="0.5" value="10">
     </div>
     <div class="dial">
      <label for="don-floor">Balance floor to keep untouched (hard min 10)</label>
      <span class="out" id="don-floor-out">15 units minimum</span>
      <input type="range" id="don-floor" min="10" max="150" step="5" value="15">
     </div>
     <div class="radio-row" role="radiogroup" aria-label="Colab CPU machine">
      <label class="radio-opt"><input type="radio" name="don-m" value="cpu-highmem" checked><span><strong>High-RAM CPU</strong><br>8&ndash;18 min (~0.08 u/run)</span></label>
      <label class="radio-opt"><input type="radio" name="don-m" value="cpu"><span><strong>Standard CPU</strong><br>18&ndash;38 min (~0.03 u/run)</span></label>
     </div>
     <dl class="kpis">
      <div><dt>Independent checks</dt><dd id="don-kpi-runs">~125</dd></div>
      <div><dt>Typical cost / run</dt><dd id="don-kpi-cost">~0.08 u</dd></div>
      <div><dt>Wall time / run</dt><dd id="don-kpi-time">8&ndash;18 min</dd></div>
     </dl>
     <div class="tile-wrap">
      <div class="tile-head"><span>Visual impact</span><span id="don-tile-label">60+ crystal checks shown</span></div>
      <div class="tile-grid" id="don-tiles" aria-hidden="true"></div>
     </div>
    </div>

    <div id="don-free-panel" hidden style="margin-top:.85rem">
     <p class="small">Run published crystal jobs directly on your Mac, Windows, or Linux CPU with Docker &mdash; zero Google account or Colab units needed:</p>
     <pre class="code-block" style="margin-top:.55rem"><code id="don-docker-inline">docker build -t rtlab-runner https://github.com/craigm26/rtlab-runs.git &amp;&amp; docker run --rm -v "$PWD/out:/out" rtlab-runner auto</code></pre>
    </div>
   </div>

   <div class="card">
    <h3>Check your Colab balance in 10 seconds</h3>
    <p class="small">Most Google AI Pro and Ultra subscribers never realize monthly Colab compute units are sitting in their account:</p>
    <ol style="margin:.4rem 0 .8rem;padding-left:1.3rem;display:grid;gap:.5rem;color:var(--ink-2)">
     <li>Open <a href="https://colab.research.google.com/" target="_blank" rel="noopener">colab.research.google.com</a> while signed into your Google account.</li>
     <li>Click <strong>Runtime &rarr; View resources</strong> in the top menu bar.</li>
     <li>Check <strong>Compute units</strong>. Even <strong>0.2 units</strong> is enough for a complete physics verification run today.</li>
    </ol>
    <h3 style="margin-top:.5rem">Hard fail-closed safety guarantees</h3>
    <ul class="checklist">
     <li><strong>CPU-only always:</strong> GPUs are refused so you never pay GPU rates.</li>
     <li><strong>Never buys units:</strong> zero billing or purchase code paths exist anywhere.</li>
     <li><strong>Auto-disconnect built in:</strong> Colab notebooks unassign the VM after saving your <code>.tgz</code>; the CLI adds an on-VM deadman timer + 30-min watchdog.</li>
     <li><strong>Zero credentials shared:</strong> runs inside your own Google account; asks for no password, token, or Drive access.</li>
     <li><strong>SHA-256 pinned:</strong> every notebook and CLI call verifies exact commit-pinned SHA-256 hashes before running a line of physics.</li>
    </ul>
    <div class="action-row" style="margin-top:auto;padding-top:.75rem">
     <a class="btn btn-primary" href="{AUTO_DONOR_URL}" target="_blank" rel="noopener">Launch 1-Click Auto-Donor</a>
     <a class="btn" href="{DROPBOX_URL}" target="_blank" rel="noopener" data-dropbox-link>Upload Finished .tgz</a>
    </div>
   </div>
  </div>
 </div>
</section>

<section class="band band-alt" aria-labelledby="h-paths">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-paths">Choose your contribution path</h2>
   <p>Every path feeds into the exact same SHA-256-verified public board and automated judge. Pick what matches your comfort level and schedule.</p>
  </div>

  <div class="tabs" role="tablist" aria-label="Contribution paths">
   <button type="button" role="tab" id="t-browser" aria-selected="true" aria-controls="p-browser"><b>1. Browser 1-Click (Colab)</b><span>Single run or credit-capped bulk batch</span></button>
   <button type="button" role="tab" id="t-cli" aria-selected="false" aria-controls="p-cli"><b>2. Monthly Auto-Donor CLI</b><span>Hard monthly cap + 30-min watchdog</span></button>
   <button type="button" role="tab" id="t-docker" aria-selected="false" aria-controls="p-docker"><b>3. Free Local CPU / Docker</b><span>Zero Colab account needed</span></button>
  </div>

  <div class="tab-panel" role="tabpanel" id="p-browser" aria-labelledby="t-browser">
   <div class="grid-2">
    <div>
     <h3>Run one job or a bounded batch in one tab</h3>
     <p class="muted">Open the Auto-Donor notebook in Google Colab, pick your <code>research_track</code> (default: <code>all active tracks</code>), leave <code>max_runs = 1</code> for a quick test or raise <code>max_runs</code> (up to 10) with a fail-closed <code>max_credit_units</code> cap (hard-clamped &le; 5.0 units), and choose <strong>Runtime &rarr; Run all</strong>.</p>
     <p class="muted">When finished, drag one or all downloaded <code>.tgz</code> files onto the dropbox at once. Sign in with GitHub so nobody can confirm their own run; pick any board credit name or stay anonymous.</p>
     <div class="action-row" style="margin-top:1rem">
      <a class="btn btn-primary" href="{AUTO_DONOR_URL}" target="_blank" rel="noopener">Launch 1-Click Auto-Donor</a>
      <a class="btn" href="{DROPBOX_URL}" target="_blank" rel="noopener" data-dropbox-link>Open Result Dropbox</a>
      <a class="btn" href="/board/">Pick a Specific Job</a>
     </div>
    </div>
    <div class="card">
     <h4>What happens inside the notebook</h4>
     <ul class="checklist">
      <li>Fetches live <code>board.json</code> and <code>times.json</code> from <code>craigm26/rtlab-runs</code>.</li>
      <li>Filters to your chosen track and picks randomly among needed jobs to prevent stampedes.</li>
      <li>Verifies commit-pinned SHA-256 hashes of <code>run.py</code> / <code>run_property.py</code> and the job file.</li>
      <li>Plots your coupling curve or electronic DOS, saves offline Save buttons, and calls <code>runtime.unassign()</code>.</li>
     </ul>
    </div>
   </div>
  </div>

  <div class="tab-panel" role="tabpanel" id="p-cli" aria-labelledby="t-cli" hidden>
   <div class="grid-2">
    <div>
     <h3>2-minute unattended setup (<code>rtlab-donate</code>)</h3>
     <p class="muted">Commands below update automatically from your track, monthly unit cap, balance floor, and CPU speed above. Zero third-party Python dependencies.</p>
     <div class="field">
      <label for="don-name">Optional public board name (blank = anonymous)</label>
      <input type="text" id="don-name" maxlength="40" placeholder="Leave blank for anonymous" autocomplete="off">
     </div>
     <ul class="checklist" style="margin-top:1rem">
      <li>Never starts below <code>--floor</code> (hard minimum 10 units).</li>
      <li>Hard caps: &le; 1 unit/job, &le; 2 units/day, plus your monthly ceiling.</li>
      <li><code>rtlab-donate timer</code> installs both daily runs and a 30-min VM watchdog.</li>
     </ul>
    </div>
    <div style="display:grid;gap:.75rem">
     <div class="cmd-card">
      <div class="cmd-head"><span>1. Install &amp; sign in once</span><button type="button" class="btn btn-sm" data-copy-target="cli-install">Copy</button></div>
      <pre class="code-block"><code id="cli-install">pipx install git+https://github.com/craigm26/rtlab-runs.git
pip install google-colab-cli &amp;&amp; colab usage
gh auth login</code></pre>
     </div>
     <div class="cmd-card">
      <div class="cmd-head"><span>2. Save hard cap &amp; track preference</span><button type="button" class="btn btn-sm" data-copy-target="cli-setup">Copy</button></div>
      <pre class="code-block"><code id="cli-setup">rtlab-donate setup --monthly-units 10 --floor 15 --machine cpu-highmem</code></pre>
     </div>
     <div class="cmd-card">
      <div class="cmd-head"><span>3. Run a bounded batch now or enable daily timer</span><button type="button" class="btn btn-sm" data-copy-target="cli-run">Copy</button></div>
      <pre class="code-block"><code id="cli-run">rtlab-donate auto --max-runs 3 --budget-units 0.5
rtlab-donate timer</code></pre>
     </div>
    </div>
   </div>
  </div>

  <div class="tab-panel" role="tabpanel" id="p-docker" aria-labelledby="t-docker" hidden>
   <div class="grid-2">
    <div>
     <h3>1-line Docker runner (Linux, macOS, Windows)</h3>
     <p class="muted">No Google account or paid plan required. Runs Quantum ESPRESSO 7.4 in a reproducible container and writes verified <code>&lt;job&gt;-&lt;hash&gt;.tgz</code> bundles into <code>./out</code>.</p>
     <div class="cmd-card" style="margin-top:.85rem">
      <div class="cmd-head"><span>Build &amp; run in Docker</span><button type="button" class="btn btn-sm" data-copy-target="cli-docker">Copy</button></div>
      <pre class="code-block"><code id="cli-docker">docker build -t rtlab-runner https://github.com/craigm26/rtlab-runs.git
docker run --rm -v "$PWD/out:/out" rtlab-runner auto</code></pre>
     </div>
    </div>
    <div>
     <h3>Native Linux CPU (without Docker)</h3>
     <p class="muted">If you are on Linux, <code>rtlab-donate auto --local</code> downloads the pinned runner and runs directly on your own CPU cores.</p>
     <div class="cmd-card" style="margin-top:.85rem">
      <div class="cmd-head"><span>Run locally on Linux</span><button type="button" class="btn btn-sm" data-copy-target="cli-local">Copy</button></div>
      <pre class="code-block"><code id="cli-local">rtlab-donate auto --local --submit</code></pre>
     </div>
     <p class="small" style="margin-top:.75rem">Representing a university HPC cluster or national supercomputer? See the <a href="/partners/">Partner Labs &amp; Slurm Playbook</a>.</p>
    </div>
   </div>
  </div>
 </div>
</section>
'''
    return shell(
        'Donate Spare Compute — Matter for Humanity',
        'Put expiring Google AI Pro / Ultra Colab units or free Docker CPU time to work on verified Quantum ESPRESSO materials science across 5 humanitarian tracks. Hard fail-closed spending caps.',
        '/donate/',
        'donate',
        body,
    )


def build_tracks_index(tracks_doc, board_doc):
    cards = []
    for t in tracks_doc['tracks']:
        tot, open_n, conf = track_stats(board_doc, t['id'])
        badge_cls = 'badge badge-active' if tot > 0 else 'badge'
        badge_txt = f'Active &middot; {open_n} open runs' if open_n > 0 else (f'Active &middot; {conf} confirmed' if tot > 0 else 'Accepting proposals')
        ico = TRACK_ICONS.get(t['id'], '')
        obs = ''.join(f'<span>{H.escape(o)}</span>' for o in t['key_observables'])
        cards.append(f'''
<article class="card">
 <div class="track-top">
  <span class="track-ico" aria-hidden="true">{ico}</span>
  <span class="{badge_cls}" data-track-badge="{H.escape(t["id"])}">{badge_txt}</span>
 </div>
 <h3><a href="/tracks/{H.escape(t["id"])}/" style="text-decoration:none">{H.escape(t["name"])}</a></h3>
 <p class="muted">{H.escape(t["why_humanity"])}</p>
 <p class="small"><strong>Quantum ESPRESSO computes:</strong> {H.escape(t["what_qe_computes"])}</p>
 <div class="obs-row">{obs}</div>
 <p class="small"><strong>Honest caveat:</strong> {H.escape(t["honest_caveat"])}</p>
 <div class="action-row" style="margin-top:auto;padding-top:.55rem">
  <a class="btn btn-sm btn-primary" href="/tracks/{H.escape(t["id"])}/">Explore Track</a>
  <a class="btn btn-sm" href="/donate/?track={H.escape(t["id"])}">Donate</a>
  <a class="btn btn-sm" href="{propose_url_for(t["id"])}" target="_blank" rel="noopener">Propose Job</a>
 </div>
</article>''')
    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">5 humanitarian &amp; environmental tracks &middot; Published crystals only</p>
  <h1>Materials research tracks</h1>
  <p class="hero-lead">Every track uses the same transparent infrastructure: pre-registered pass/fail rules, SHA-256-pinned Quantum ESPRESSO recipes (<code>run.py</code> for electron-phonon coupling and <code>run_property.py</code> for general SCF/NSCF/DOS/magnetism/band-gap benchmarks), and Two-Independent-Donors confirmation.</p>
 </div>
</section>
<section class="band">
 <div class="wrap">
  <div class="grid-2">{"".join(cards)}</div>
 </div>
</section>
'''
    return shell(
        'Research Tracks — Matter for Humanity',
        'Explore all 5 humanitarian and environmental materials research tracks powered by open Quantum ESPRESSO donor compute: superconductors, batteries, climate catalysts, clean magnets, and clean solar.',
        '/tracks/',
        'tracks',
        body,
    )


def build_track_detail(track, tracks_doc, board_doc):
    tid = track['id']
    tot, open_n, conf = track_stats(board_doc, tid)
    badge_cls = 'badge badge-active' if tot > 0 else 'badge'
    badge_txt = f'Active flagship track &middot; {open_n} open runs' if tot > 0 else 'Accepting published proposals &middot; QE property recipe live'
    obs = ''.join(f'<span>{H.escape(o)}</span>' for o in track['key_observables'])
    recipes = ', '.join(track['recipes'])
    other_links = ''.join(
        f'<a class="pill" href="/tracks/{H.escape(o["id"])}/" aria-pressed="{"true" if o["id"] == tid else "false"}" style="text-decoration:none">{H.escape(o["short_name"])}</a>'
        for o in tracks_doc['tracks']
    )

    super_extra = ''
    extra_scripts = ()
    if tid == 'superconductors':
        extra_scripts = ('/assets/wire-sim.js',)
        super_extra = f'''
<section class="band band-alt" aria-labelledby="h-sim">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-sim">Why cold is the wall: copper wire vs. a superconductor</h2>
   <p>In ordinary copper wire, moving electrons scatter off vibrating atoms and lose energy as heat. Below a confirmed superconductor's transition temperature, electrons pair up and glide with zero electrical resistance. Tap the temperatures below to compare.</p>
  </div>
  <div class="sim-card">
   <div class="sim-top">
    <div class="filter-group" role="group" aria-label="Choose a temperature to compare">
     <button type="button" class="pill" data-wire-mode="room" aria-pressed="true">Room temp (20 &deg;C / 68 &deg;F)</button>
     <button type="button" class="pill pill-cobalt" data-wire-mode="ln2" aria-pressed="false">Liquid nitrogen (&minus;196 &deg;C)</button>
     <button type="button" class="pill pill-cobalt" data-wire-mode="lhe" aria-pressed="false">Liquid helium (&minus;269 &deg;C)</button>
     <button type="button" class="pill pill-cobalt" data-wire-mode="target" aria-pressed="false">The Goal (293 K, not found)</button>
    </div>
    <span class="badge badge-heat" id="sim-badge" aria-live="polite">Both wires lose energy as heat</span>
   </div>
   <div class="sim-stage">
    <canvas id="wire-cv" role="img" aria-label="Interactive comparison showing resistive heat scattering in copper wire versus zero-resistance electron pairs in a cooled superconductor."></canvas>
   </div>
   <div class="sim-stats">
    <div class="sim-stat is-heat" id="sim-loss"><span>Resistive heat loss</span><strong>High resistive heat loss in both</strong></div>
    <div class="sim-stat" id="sim-cooling"><span>Cooling required</span><strong>None (ordinary room air)</strong></div>
    <div class="sim-stat" id="sim-status"><span>Confirmed ambient record</span><strong>Stops at &minus;140 &deg;C (133 K)</strong></div>
   </div>
   <p class="sim-note" id="sim-takeaway">At ordinary room temperature (20 &deg;C / 293 K), every confirmed ambient-pressure superconductor stops superconducting. Removing that cryogenic wall could reshape clean power transmission, helium-free hospital MRIs, and fusion magnets.</p>
  </div>
  <div class="action-row" style="margin-top:1.15rem">
   <a class="btn btn-ink" href="{RTLAB_URL}" target="_blank" rel="noopener">Open Full RT Lab Physics Notebook &amp; 27,187-Spectrum Atlas &rarr;</a>
   <a class="btn" href="{RUNS_REPO}/blob/main/notes/techniques-roadmap.md" target="_blank" rel="noopener">Read Scientific Techniques Roadmap (EPW, SSCHA, SCDFT)</a>
  </div>
 </div>
</section>
'''

    body = f'''
<section class="page-head">
 <div class="wrap">
  <div class="filter-group" style="margin-bottom:1rem" aria-label="Switch research track">{other_links}</div>
  <p class="kicker"><span class="{badge_cls}" data-track-badge="{H.escape(tid)}">{badge_txt}</span> <span>QE recipes: <code>{H.escape(recipes)}</code></span></p>
  <h1>{H.escape(track["name"])}</h1>
  <p class="hero-lead">{H.escape(track["tagline"])}</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="/donate/?track={H.escape(tid)}">Donate Compute to {H.escape(track["short_name"])}</a>
   <a class="btn" href="{propose_url_for(tid)}" target="_blank" rel="noopener">Propose a Published Crystal Job</a>
   {"<a class='btn' href='" + RTLAB_URL + "' target='_blank' rel='noopener'>Full RT Lab Physics Notebook</a>" if tid == "superconductors" else "<a class='btn' href='/board/'>View All Active Board Jobs</a>"}
  </div>
 </div>
</section>

<section class="band">
 <div class="wrap">
  <div class="grid-3">
   <article class="card">
    <h3>Why it matters to humanity</h3>
    <p class="muted">{H.escape(track["why_humanity"])}</p>
   </article>
   <article class="card">
    <h3>What Quantum ESPRESSO computes</h3>
    <p class="muted">{H.escape(track["what_qe_computes"])}</p>
    <div class="obs-row">{obs}</div>
   </article>
   <article class="card">
    <h3>Honest scientific caveat</h3>
    <p class="muted">{H.escape(track["honest_caveat"])}</p>
   </article>
  </div>
  <div class="cli-strip" style="margin-top:1.15rem">
   <span>Donate directly to this track from CLI:</span>
   <code id="track-cli">rtlab-donate auto --track {H.escape(tid)} --max-runs 3 --budget-units 0.5</code>
   <button type="button" class="btn btn-sm" data-copy-target="track-cli">Copy</button>
  </div>
 </div>
</section>
{super_extra}
<section class="band" id="track-board" aria-labelledby="h-tb">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-tb">Live jobs in {H.escape(track["short_name"])}</h2>
   <p>Synced live from <code>board.json</code> in <code>craigm26/rtlab-runs</code>. Every result requires two independent donor accounts agreeing within pre-registered tolerances before it is marked confirmed.</p>
  </div>
  <ul class="job-grid" id="track-job-list" data-fixed-track="{H.escape(tid)}"></ul>
 </div>
</section>
'''
    return shell(
        f'{track["name"]} — Matter for Humanity',
        f'{track["tagline"]} Open Quantum ESPRESSO verification track on Matter for Humanity. Published crystals only; zero breakthroughs claimed.',
        f'/tracks/{tid}/',
        'tracks',
        body,
        extra_scripts=extra_scripts,
    )


def build_board(tracks_doc):
    track_pills = ['<button type="button" class="pill" data-board-track="all" aria-pressed="true">All tracks</button>']
    for t in tracks_doc['tracks']:
        track_pills.append(
            f'<button type="button" class="pill" data-board-track="{H.escape(t["id"])}" aria-pressed="false">{H.escape(t["short_name"])}</button>'
        )
    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">Two-Independent-Donors confirmation &middot; SHA-256 input checks &middot; Anti-copy enforcement</p>
  <h1>Live verification board</h1>
  <p class="hero-lead">Every row below is a pre-registered Quantum ESPRESSO calculation on a published crystal. One run is never enough: a job only turns <strong>confirmed</strong> when a second, independent account reproduces the exact numbers within the declared tolerance.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="{AUTO_DONOR_URL}" target="_blank" rel="noopener">Launch 1-Click Auto-Donor</a>
   <button type="button" class="btn" id="board-pick-btn">Pick a random open job for me</button>
   <a class="btn" href="{DROPBOX_URL}" target="_blank" rel="noopener" data-dropbox-link>Upload Finished .tgz</a>
   <a class="btn" href="{PROPOSE_URL}" target="_blank" rel="noopener">Propose a Published Job</a>
  </div>
 </div>
</section>

<section class="band">
 <div class="wrap">
  <div class="picked-banner" id="board-picked" hidden></div>

  <div class="filter-bar" aria-label="Filter jobs by research track">
   <div class="filter-group" role="group" aria-label="Research tracks">{"".join(track_pills)}</div>
   <div class="filter-group">
    <span class="badge" id="board-sync-badge">Built-in snapshot</span>
    <button type="button" class="btn btn-sm" id="board-sync-btn">Sync live</button>
   </div>
  </div>

  <div class="filter-bar" aria-label="Filter jobs by confirmation status">
   <div class="prog-wrap">
    <strong id="board-prog-text">0 of 6 jobs confirmed</strong>
    <div class="prog-track" aria-hidden="true"><div class="prog-fill" id="board-prog-fill"></div></div>
   </div>
   <div class="filter-group" role="group" aria-label="Confirmation status">
    <button type="button" class="pill" data-board-status="all" aria-pressed="true">All</button>
    <button type="button" class="pill" data-board-status="needs" aria-pressed="false">Needs confirmation</button>
    <button type="button" class="pill" data-board-status="confirmed" aria-pressed="false">Confirmed</button>
   </div>
  </div>

  <ul class="job-grid" id="main-board-list"></ul>

  <aside class="covenant" style="margin-top:1.5rem">
   <p><strong>What "confirmed" means:</strong> Two independent donors ran the exact same declared recipe and agreed within tolerance (<code>0.002</code> in every coupling row for MgB<sub>2</sub> grids, <code>0.01</code> for crystal jobs, <code>5.0 cm&minus;1</code> on soft phonon modes for confirmed unstable crystals, or the job's declared property tolerances for <code>recipe: "property"</code>). Confirmation checks numerical reproducibility of the recipe, not that the recipe is the final physics. Computed model output, not a measurement.</p>
  </aside>
 </div>
</section>
'''
    return shell(
        'Live Verification Board — Matter for Humanity',
        'Live multi-track Quantum ESPRESSO verification board synced from craigm26/rtlab-runs. Filter open and confirmed published-crystal jobs across 5 humanitarian tracks.',
        '/board/',
        'board',
        body,
    )


def build_partners():
    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">University HPC &middot; ACCESS / NERSC / EuroHPC &middot; Cloud compute grants</p>
  <h1>Partner labs &amp; institutional compute</h1>
  <p class="hero-lead">Ready to contribute 100 to 10,000+ CPU core-hours across Slurm clusters, Kubernetes, Apptainer, or cloud grants? Our sharded batch runner verifies every SHA-256 pin before execution and enforces the <strong>Two-Independent-Institutions</strong> confirmation rule.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="{RUNS_REPO}/blob/main/PARTNER_LABS.md" target="_blank" rel="noopener">Read Full Partner Labs Playbook</a>
   <a class="btn" href="{RUNS_REPO}/tree/main/infra" target="_blank" rel="noopener">Browse Slurm / Apptainer / K8s Templates</a>
  </div>
 </div>
</section>

<section class="band">
 <div class="wrap">
  <div class="band-head">
   <h2>Three compute tiers (CPU-only Quantum ESPRESSO)</h2>
   <p>All current board recipes run CPU-only Quantum ESPRESSO 7.4 (<code>OMP_NUM_THREADS=1</code>). Never allocate GPUs for these jobs &mdash; CPU nodes deliver the best science per dollar.</p>
  </div>
  <div class="table-wrap">
   <table>
    <thead><tr><th>Tier</th><th>Target Hardware</th><th>Typical Wall Time</th><th>Recommended Resources</th><th>Scientific Scope</th></tr></thead>
    <tbody>
     <tr><td><strong>Tier 1</strong></td><td>Colab CPU / High-RAM, laptops, Docker</td><td>8&ndash;75 min</td><td>2&ndash;8 vCPU, 4&ndash;16 GB RAM</td><td>Current published board jobs (<code>mgb2</code>, <code>crystal</code>, and <code>property</code> SCF/NSCF/DOS tracks).</td></tr>
     <tr><td><strong>Tier 2</strong></td><td>University Slurm, Kubernetes, Spot Cloud VMs</td><td>2&ndash;12 hr</td><td>8&ndash;32 CPU cores, 16&ndash;64 GB RAM</td><td>Denser k/q convergence sweeps, multi-pressure checks, and independent confirmation sweeps across dozens of crystals.</td></tr>
     <tr><td><strong>Tier 3</strong></td><td>ACCESS, NERSC Perlmutter CPU, EuroHPC</td><td>12&ndash;72 hr</td><td>32&ndash;128+ CPU cores, fast <code>$TMPDIR</code></td><td>Versioned next-gen recipes: dense q 8&times;8&times;8 DFPT, EPW anisotropic Eliashberg, anharmonic SSCHA, and meta-GGA checks.</td></tr>
    </tbody>
   </table>
  </div>
 </div>
</section>

<section class="band band-alt">
 <div class="wrap">
  <div class="grid-2">
   <div class="card">
    <h3>The Two-Independent-Institutions Rule</h3>
    <p class="muted">200 nodes sharing one university allocation, container image, and MPI/BLAS build count as <strong>one independent institution (<code>donor_org</code>)</strong> and can never self-confirm. Confirmation always requires a second independent institution or independent donor account.</p>
    <ul class="checklist" style="margin-top:.5rem">
     <li>Pass <code>--donor-org your-lab-slug</code> and <code>--skip-donor</code> to avoid duplicate compute.</li>
     <li>Freeze shard plans once on the login node (<code>--write-plan</code>) so parallel arrays never drift.</li>
     <li>Every shard pre-verifies outputs locally with <code>judge.py</code> and quarantines rejections.</li>
     <li>Large sweeps archive to Cloudflare R2 ($0 egress) and NOMAD (CC BY 4.0 citable DOIs).</li>
    </ul>
   </div>
   <div style="display:grid;gap:.85rem">
    <div class="cmd-card">
     <div class="cmd-head"><span>1. Dry-run &amp; freeze a deterministic shard plan</span><button type="button" class="btn btn-sm" data-copy-target="hpc-plan">Copy</button></div>
     <pre class="code-block"><code id="hpc-plan">python3 infra/batch_runner.py --live-board --track all \
  --donor "State Univ HPC" --donor-org state-univ-hpc \
  --shard-total 4 --write-plan shard_plan.json</code></pre>
    </div>
    <div class="cmd-card">
     <div class="cmd-head"><span>2. Submit Slurm array or Kubernetes IndexedJob</span><button type="button" class="btn btn-sm" data-copy-target="hpc-slurm">Copy</button></div>
     <pre class="code-block"><code id="hpc-slurm">sbatch --array=0-3 --export=ALL,RTLAB_DONOR="State Univ HPC",RTLAB_DONOR_ORG="state-univ-hpc",RTLAB_PLAN="$PWD/shard_plan.json" infra/slurm/rtlab_array.sbatch</code></pre>
    </div>
    <div class="cmd-card">
     <div class="cmd-head"><span>3. Deduplicate &amp; prepare bulk handoff manifest</span><button type="button" class="btn btn-sm" data-copy-target="hpc-handoff">Copy</button></div>
     <pre class="code-block"><code id="hpc-handoff">python3 infra/batch_submit_plan.py --in ./rtlab-out --donor-org state-univ-hpc</code></pre>
    </div>
   </div>
  </div>
 </div>
</section>
'''
    return shell(
        'Partner Labs & HPC Compute — Matter for Humanity',
        'Institutional playbook for university HPC clusters, ACCESS/NERSC/EuroHPC, and cloud compute sponsors donating CPU allocations to Matter for Humanity.',
        '/partners/',
        'partners',
        body,
    )


def build_mission():
    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">Public-benefit charter &middot; Zero hype &middot; Radical scientific honesty</p>
  <h1>Mission, honesty rules, and stewardship</h1>
  <p class="hero-lead">{H.escape(MISSION_STATEMENT)}</p>
 </div>
</section>

<section class="band">
 <div class="wrap">
  <div class="band-head">
   <h2>Six scientific honesty invariants</h2>
   <p>Every calculation, claim, and website page follows strict verification guardrails inherited from RT Lab so donors, scientists, and AI agents can trust what is stated &mdash; and what is not.</p>
  </div>
  <div class="grid-3">
   <article class="card"><h3>1. Zero claimed breakthroughs</h3><p class="muted">Passing computational gates only earns a harder calculation. Proving any real material requires physical synthesis, measurement, and independent lab replication.</p></article>
   <article class="card"><h3>2. Evidence classes stay separate</h3><p class="muted">Experimental measurements, literature predictions, our own DFT/DFPT computations, synthetic demand models, and withdrawn runs are never mixed or relabeled.</p></article>
   <article class="card"><h3>3. Pre-registered pass/fail rules</h3><p class="muted">Every donor job fixes its scientific question, input files, and confirmation tolerance in Git before anyone runs a single CPU cycle.</p></article>
   <article class="card"><h3>4. Published materials only</h3><p class="muted">All board jobs test published peer-reviewed or public-database crystals. Private or unpublished compositions never appear on public boards or issues.</p></article>
   <article class="card"><h3>5. Append-only corrections</h3><p class="muted">Mistakes and withdrawn calculations remain permanently visible on the public record alongside what replaced them &mdash; never silently deleted.</p></article>
   <article class="card"><h3>6. Independent confirmation</h3><p class="muted">No account or institution can confirm its own run. Anti-copy fingerprinting rejects copied files and timing-trace duplicates automatically.</p></article>
  </div>
 </div>
</section>

<section class="band band-alt">
 <div class="wrap">
  <div class="grid-2">
   <div class="card">
    <h3>Public-benefit licensing &amp; non-profit stewardship</h3>
    <p class="muted">Matter for Humanity started with Craig Merry's open RT Lab superconductivity notebook and is architected from day one to scale beyond any single maintainer:</p>
    <ul class="checklist" style="margin-top:.5rem">
     <li><strong>100% open artifacts:</strong> donor datasets under CC BY 4.0, verification &amp; runner code under MIT.</li>
     <li><strong>Humanitarian &amp; environmental funds:</strong> any discovery or downstream licensing is dedicated to benefiting humanity through humanitarian and physical-world (environmental) funds.</li>
     <li><strong>Zero donor payments:</strong> donors are never paid, and the lab takes no payments for compute or access.</li>
     <li><strong>Stewardship path:</strong> structured cleanly for future 501(c)(3) fiscal sponsorship (e.g. NumFOCUS / Hack Club / Linux Foundation) or university co-stewardship with multi-maintainer governance.</li>
    </ul>
   </div>
   <div class="card">
    <h3>For physicists, auditors, and AI agents</h3>
    <p class="muted">Everything is machine-readable, SHA-256 hashed, and inspectable without login walls:</p>
    <ul style="margin:.4rem 0 0;padding-left:1.25rem;display:grid;gap:.45rem;color:var(--ink-2)">
     <li><a href="/data/tracks.json"><code>/data/tracks.json</code></a> &mdash; 5-track humanitarian catalog (<code>rtlab.tracks.v1</code>)</li>
     <li><a href="/llms.txt"><code>/llms.txt</code></a> &mdash; concise AI agent &amp; researcher index</li>
     <li><a href="{RTLAB_URL}data/claims.json" target="_blank" rel="noopener">RT Lab Claims Ledger</a> &amp; <a href="{RTLAB_URL}data/corrections.json" target="_blank" rel="noopener">Corrections Log</a></li>
     <li><a href="{RUNS_REPO}" target="_blank" rel="noopener"><code>craigm26/rtlab-runs</code></a> &mdash; runners, judge, intake CI, and donor notebooks</li>
     <li><a href="{PLUGIN_URL}" target="_blank" rel="noopener">Antigravity <code>rtlab</code> plugin</a> &mdash; local Eliashberg solver, Atlas query, bundle judge, and skeptic agent</li>
    </ul>
   </div>
  </div>
 </div>
</section>
'''
    return shell(
        'Mission, Honesty & Stewardship — Matter for Humanity',
        'Scientific honesty invariants, public-benefit humanitarian and environmental licensing commitment, and open governance for Matter for Humanity.',
        '/mission/',
        'mission',
        body,
    )


def build_llms(tracks_doc):
    tlines = '\n'.join(
        f'- `{t["id"]}` ({t["name"]}, status: {t["status"]}, recipes: {", ".join(t["recipes"])}): {t["tagline"]} Caveat: {t["honest_caveat"]}'
        for t in tracks_doc['tracks']
    )
    return f'''# Matter for Humanity ({ORIGIN})

> Open materials compute commons powered by spare cloud CPU credits (including expiring Google AI Pro / Ultra Colab units), volunteer hardware, and partner HPC clusters — dedicated to benefiting humanity. Flagship active track: RT Lab (room-temperature superconductivity at 293 K and 1 bar).

{MISSION_STATEMENT}

## Research Tracks (`/data/tracks.json`, schema `rtlab.tracks.v1`)
{tlines}

## Pages
- Home & 5-track mission selector: {ORIGIN}/
- Donate spare compute (Colab 1-click, `rtlab-donate` CLI, Docker): {ORIGIN}/donate/
- All research tracks: {ORIGIN}/tracks/
- Live multi-track verification board: {ORIGIN}/board/
- University & HPC partner playbook: {ORIGIN}/partners/
- Scientific honesty & public-benefit charter: {ORIGIN}/mission/
- Flagship RT Lab interactive physics notebook & 27,187-spectrum Atlas: {RTLAB_URL}

## Compute & Verification Infrastructure
- Public runs repo (runners `run.py` + `run_property.py`, verifier `judge.py`, intake CI): {RUNS_REPO}
- Live board JSON: https://raw.githubusercontent.com/craigm26/rtlab-runs/main/board.json
- 1-click Colab Auto-Donor notebook: {AUTO_DONOR_URL}
- Upload dropbox: {DROPBOX_URL}
- Propose a published crystal job: {PROPOSE_URL}
- Agents: draft proposals and critiques for human review; never submit unattended; published crystals only.
'''


def build_sitemap(tracks_doc):
    urls = ['/', '/donate/', '/tracks/', '/board/', '/partners/', '/mission/']
    for t in tracks_doc['tracks']:
        urls.append(f'/tracks/{t["id"]}/')
    entries = '\n'.join(f'  <url><loc>{ORIGIN}{u}</loc></url>' for u in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'{entries}\n'
        '</urlset>\n'
    )


def generate_all():
    tracks_doc, board_doc, _ = load_data()
    out = {
        'index.html': build_home(tracks_doc, board_doc),
        'donate/index.html': build_donate(tracks_doc),
        'tracks/index.html': build_tracks_index(tracks_doc, board_doc),
        'board/index.html': build_board(tracks_doc),
        'partners/index.html': build_partners(),
        'mission/index.html': build_mission(),
        'llms.txt': build_llms(tracks_doc),
        'sitemap.xml': build_sitemap(tracks_doc),
        'robots.txt': f'User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n',
    }
    for t in tracks_doc['tracks']:
        out[f'tracks/{t["id"]}/index.html'] = build_track_detail(t, tracks_doc, board_doc)
    return out


def main():
    files = generate_all()
    if '--check' in sys.argv:
        stale = [
            rel for rel, content in files.items()
            if not (SITE / rel).is_file() or (SITE / rel).read_text(encoding='utf-8') != content
        ]
        if stale:
            print('stale files: ' + ', '.join(stale) + ' (run python3 scripts/build.py)')
            sys.exit(1)
        print(f'matterforhumanity site up to date ({len(files)} generated files)')
        return
    for rel, content in files.items():
        p = SITE / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
    print(f'built {len(files)} files under {SITE}')


if __name__ == '__main__':
    main()
