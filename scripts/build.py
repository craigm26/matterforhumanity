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
DRYRUN_BENCH_URL = 'https://colab.research.google.com/github/craigm26/rtlab-runs/blob/main/notebooks/dryrun-bench.ipynb'
DROPBOX_URL = 'https://submit.craigmerry.com'
PROPOSE_URL = 'https://github.com/craigm26/rtlab-runs/issues/new?template=propose-job.yml'
DEFINE_TRACK_URL = 'https://github.com/craigm26/rtlab-runs/issues/new?template=define-track.yml'
REQUEST_VERIFY_URL = 'https://github.com/craigm26/rtlab-runs/issues/new?template=request-verification.yml'
CRITIQUE_URL = 'https://github.com/craigm26/rtlab-runs/issues/new?template=critique.yml'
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
    hyp_path = SITE / 'data' / 'hypotheses.json'
    hyp_doc = json.loads(hyp_path.read_text(encoding='utf-8')) if hyp_path.is_file() else {}
    return tracks_doc, board_doc, times_doc, hyp_doc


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


def define_track_url(track_id, topic):
    title = urllib.parse.quote_plus(f'Track feedback [{track_id}]: {topic}')
    return f'{DEFINE_TRACK_URL}&title={title}'


def maturity_badge(track, tot, open_n, conf):
    if tot > 0:
        txt = f'Active Flagship &middot; {open_n} open runs' if open_n > 0 else f'Active Flagship &middot; {conf} confirmed'
        return 'badge badge-active', txt
    label = H.escape(track.get('maturity_label') or 'Open Draft · Seeking Track Lead')
    if track.get('maturity') == 'pilot_dry_run':
        return 'badge badge-pilot', label
    return 'badge badge-draft', label


def preview_property_scf(spec):
    """Render exact scf.in matching rtlab-runs/run_property.py inputs() for public inspection."""
    n = lambda v: ' '.join(map(str, v))
    sp, pos, cell = spec['species'], spec['positions'], spec['cell_angstrom']
    pre = spec['prefix']
    occ = spec.get('occupations', 'smearing')
    sys_lines = [
        f" ibrav=0, nat={len(pos)}, ntyp={len(sp)}, ecutwfc={spec['ecutwfc']}, ecutrho={spec['ecutrho']},",
    ]
    if occ == 'fixed':
        nbnd_part = f", nbnd={int(spec['nbnd'])}" if spec.get('nbnd') else ''
        sys_lines.append(f" occupations='fixed'{nbnd_part},")
    else:
        sm = spec.get('smearing', 'methfessel-paxton')
        sys_lines.append(f" occupations='smearing', smearing='{sm}', degauss={spec.get('degauss', 0.02)},")
    if int(spec.get('nspin', 1)) == 2:
        mags = spec.get('starting_magnetization') or {}
        mag_terms = []
        for idx, (el, _, _) in enumerate(sp, 1):
            val = mags.get(el, mags.get(str(idx)))
            if val is not None:
                mag_terms.append(f"starting_magnetization({idx})={val}")
        mag_str = (', ' + ', '.join(mag_terms)) if mag_terms else ''
        sys_lines.append(f" nspin=2{mag_str},")
    sys_lines[-1] = sys_lines[-1].rstrip(',')
    sys_block = '\n'.join(sys_lines)
    conv_thr = spec.get('conv_thr', '1.0d-9')
    mixing_beta = spec.get('mixing_beta', 0.4)
    return (
        f"&control\n calculation='scf', prefix='{pre}', pseudo_dir='.', outdir='./tmp', "
        "tstress=.true., tprnfor=.true.\n/\n"
        f"&system\n{sys_block}\n/\n"
        f"&electrons\n conv_thr={conv_thr}, mixing_beta={mixing_beta}\n/\n"
        "ATOMIC_SPECIES\n"
        + ''.join(f'{el} {m} {upf}\n' for el, m, upf in sp)
        + "CELL_PARAMETERS angstrom\n"
        + ''.join(' '.join(f'{x:.8f}' for x in v) + '\n' for v in cell)
        + "ATOMIC_POSITIONS crystal\n"
        + ''.join(f'{el} ' + ' '.join(f'{x:.8f}' for x in xyz) + '\n' for el, *xyz in pos)
        + f"K_POINTS automatic\n{n(spec['kscf'])} 0 0 0\n"
    )


def preview_crystal_inputs(spec):
    """Render exact scf.in + elph.in matching rtlab-runs/run.py crystal_inputs()."""
    n = lambda v: ' '.join(map(str, v))
    sp, pos, cell = spec['species'], spec['positions'], spec['cell_angstrom']
    masses = ', '.join(f'amass({i})={m}' for i, (_, m, _) in enumerate(sp, 1))
    pre = spec['prefix']
    scf = (
        f"&control\n calculation='scf', prefix='{pre}', pseudo_dir='.', outdir='./tmp'\n/\n"
        f"&system\n ibrav=0, nat={len(pos)}, ntyp={len(sp)}, ecutwfc={spec['ecutwfc']}, ecutrho={spec['ecutrho']},\n"
        f" occupations='smearing', smearing='methfessel-paxton', degauss={spec['degauss']}\n/\n"
        "&electrons\n conv_thr=1.0d-11, mixing_beta=0.5\n/\n"
        "ATOMIC_SPECIES\n"
        + ''.join(f'{el} {m} {upf}\n' for el, m, upf in sp)
        + "CELL_PARAMETERS angstrom\n"
        + ''.join(' '.join(f'{x:.8f}' for x in v) + '\n' for v in cell)
        + "ATOMIC_POSITIONS crystal\n"
        + ''.join(f'{el} ' + ' '.join(f'{x:.8f}' for x in xyz) + '\n' for el, *xyz in pos)
        + f"K_POINTS automatic\n{n(spec['kscf'])} 0 0 0\n"
    )
    q = spec['q']
    elph = (
        f"Electron-phonon coefficients for {spec['material']}\n"
        "&inputph\n"
        f" tr2_ph=1.0d-14, prefix='{pre}', fildvscf='{pre}dv', {masses}, outdir='./tmp',\n"
        f" fildyn='{pre}.dyn', trans=.true., electron_phonon='interpolated',\n"
        f" el_ph_sigma=0.005, el_ph_nsigma=10, ldisp=.true., nq1={q[0]}, nq2={q[1]}, nq3={q[2]}\n/\n"
    )
    return scf + "\n# --- elph.in ---\n" + elph


def load_dryrun_spec(track):
    dr = track.get('dry_run') or {}
    rel = dr.get('spec_path') or ''
    if not rel.startswith('dryruns/'):
        return None
    p = SITE / 'data' / rel
    if p.is_file():
        return json.loads(p.read_text(encoding='utf-8'))
    return None


def shell(title, description, canonical_path, active_nav, body_html, *, extra_scripts=()):
    nav_items = [
        ('/tracks/', 'Tracks', 'tracks'),
        ('/research/', 'Research', 'research'),
        ('/collaborate/', 'Collaborate', 'collaborate'),
        ('/donate/', 'Donate', 'donate'),
        ('/board/', 'Board', 'board'),
        ('/partners/', 'Partners', 'partners'),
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
     <li><a href="/research/">Research Cycle &amp; Fast-Fail Hub</a></li>
     <li><a href="/collaborate/">Help Define Tracks &amp; Dry-Runs</a></li>
     <li><a href="/board/">Live Verification Board</a></li>
     <li><a href="{DRYRUN_BENCH_URL}" target="_blank" rel="noopener">1-Click Dry-Run Bench (Colab)</a></li>
     <li><a href="{REQUEST_VERIFY_URL}" target="_blank" rel="noopener">Request Verification (Labs)</a></li>
     <li><a href="/partners/">University &amp; HPC Partners</a></li>
    </ul>
   </div>
   <div>
    <h4>Open Records</h4>
    <ul>
     <li><a href="/mission/">Governance &amp; Honesty</a></li>
     <li><a href="{RTLAB_URL}" target="_blank" rel="noopener">RT Lab Physics Notebook</a></li>
     <li><a href="{RUNS_REPO}" target="_blank" rel="noopener">GitHub (rtlab-runs)</a></li>
     <li><a href="/data/tracks.json">tracks.json</a> &middot; <a href="/data/hypotheses.json">hypotheses.json</a> &middot; <a href="/llms.txt">llms.txt</a></li>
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
        badge_cls, badge_txt = maturity_badge(t, tot, open_n, conf)
        pressed = 'true' if idx == 0 else 'false'
        ico = TRACK_ICONS.get(t['id'], '')
        cards.append(
            f'<button type="button" class="track-card" data-home-track="{H.escape(t["id"])}" aria-pressed="{pressed}">'
            f'<div class="track-top"><span class="track-ico" aria-hidden="true">{ico}</span>'
            f'<span class="{badge_cls}" data-track-badge="{H.escape(t["id"])}">{badge_txt}</span></div>'
            f'<h3>{H.escape(t["name"])}</h3>'
            f'<p>{H.escape(t["tagline"])}</p>'
            f'<span class="track-more">Inspect goals &amp; dry-run &rarr;</span>'
            f'</button>'
        )
    first = tracks[0]
    first_obs = ''.join(f'<span>{H.escape(o)}</span>' for o in first['key_observables'])
    first_dr = first.get('dry_run') or {}
    first_dr_txt = f' &middot; Benchmark: {H.escape(first_dr["id"])}' if first_dr.get('id') else ''
    body = f'''
<section class="hero">
 <div class="wrap">
  <p class="kicker">Open science &middot; Published crystals only &middot; Zero hype, zero experimental claims</p>
  <h1>Open materials science, powered by spare compute, dedicated to humanity.</h1>
  <p class="hero-lead"><strong>Matter for Humanity</strong> turns unused cloud CPU credits (including expiring <strong>Google AI Pro</strong>, <strong>Google AI Ultra</strong>, and <strong>Colab Pro</strong> units) and volunteer machines into independently double-checked Quantum ESPRESSO physics calculations &mdash; active today in room-temperature superconductivity (<strong>RT Lab</strong>), with a <strong>Clean Magnets</strong> pilot dry-run and three open research drafts actively seeking domain Track Leads.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="/donate/">Donate Spare Compute (10 min)</a>
   <a class="btn" href="/research/">Explore Research Cycle &amp; Tools</a>
   <a class="btn" href="/collaborate/">Help Define Tracks &amp; Dry-Runs</a>
   <a class="btn" href="/board/">View Live Run Board</a>
  </div>

  <div class="pulse-strip" aria-label="Platform snapshot">
   <div class="pulse-item"><span>Humanitarian Tracks</span><strong>1 active &middot; 4 dry-runs</strong><small>Superconductors live; Magnets pilot; 3 seeking Leads</small></div>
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
   <h2 id="h-tracks">Five materials research tracks &mdash; honest about what is live vs. draft</h2>
   <p>Only <strong>Superconductors (RT Lab)</strong> has reconciled kill gates and active donor jobs today. <strong>Clean Magnets</strong> is our pilot dry-run track, and <strong>Batteries</strong>, <strong>Climate Catalysts</strong>, and <strong>Clean Solar</strong> publish transparent draft goals, physics gaps, and calibration dry-runs so domain scientists can tear them apart and help lead them.</p>
  </div>

  <div class="track-grid" role="group" aria-label="Select a humanitarian materials research track">
   {"".join(cards)}
  </div>

  <div class="mission-detail" id="home-track-detail" aria-live="polite">
   <div class="md-head">
    <div>
     <span class="badge badge-active" id="hd-status">Active Flagship &middot; {total_jobs} open runs</span>
     <h3 id="hd-title">{H.escape(first["name"])}</h3>
    </div>
    <span class="badge" id="hd-recipe">QE recipes: {", ".join(first["recipes"])}{first_dr_txt}</span>
   </div>
   <div class="md-cols">
    <div><h4>Why it matters to humanity</h4><p id="hd-why">{H.escape(first["why_humanity"])}</p></div>
    <div><h4>What Quantum ESPRESSO computes</h4><p id="hd-qe">{H.escape(first["what_qe_computes"])}</p><div class="obs-row" id="hd-obs">{first_obs}</div></div>
    <div><h4>Honest scientific caveat</h4><p id="hd-caveat">{H.escape(first["honest_caveat"])}</p></div>
   </div>
   <p class="help-note"><strong>How you can help:</strong> <span id="hd-help">{H.escape(first.get("seeking_help", ""))}</span></p>
   <div class="cli-strip">
    <span id="hd-cli-label">CLI / Colab command:</span>
    <code id="hd-cli">rtlab-donate auto --track superconductors --max-runs 3 --budget-units 0.5</code>
    <button type="button" class="btn btn-sm" data-copy-target="hd-cli">Copy</button>
   </div>
   <div class="action-row">
    <a class="btn btn-primary" id="hd-track-page" href="/tracks/superconductors/">Inspect Superconductors Goals &amp; Dry-Run</a>
    <a class="btn" id="hd-feedback" href="{define_track_url("superconductors", "critique roadmap & gates")}" target="_blank" rel="noopener">Critique Roadmap / Propose Job</a>
    <a class="btn" id="hd-donate" href="/donate/?track=superconductors">Donate Compute</a>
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

<section class="band band-alt" aria-labelledby="h-collab-home">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-collab-home">Are you a scientist, PhD student, or lab? Help define the tracks.</h2>
   <p>We do not pretend one person can be a superconductivity theorist, magnetics physicist, battery electrochemist, solar researcher, and catalysis specialist all at once. Matter for Humanity provides the SHA-256 verification engine and public donor pool &mdash; we need domain collaborators to define the physics honestly.</p>
  </div>
  <div class="grid-3">
   <article class="card">
    <span class="badge badge-pilot">Pilot Track #2</span>
    <h3>Co-lead Rare-Earth-Free Magnets</h3>
    <p class="muted">Our 2-atom <code>L1<sub>0</sub>-FeNi</code> tetrataenite calibration dry-run is live for testing. Help us validate a spin-orbit coupling MAE recipe and permanent-magnet kill gates before promoting Track #2 to active donor jobs.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="/tracks/clean-magnets/">Inspect Clean Magnets Pilot</a>
    </div>
   </article>
   <article class="card">
    <span class="badge badge-draft">3 Open Drafts</span>
    <h3>Adopt Batteries, Solar, or Catalysts</h3>
    <p class="muted">Inspect our draft target figures of merit, explicit bulk-PBE physics gaps (DFT+U, HSE06/GW, surface slabs), and calibration dry-runs (<code>alpha-NaFeO<sub>2</sub></code>, <code>Si</code>, <code>Pt</code>) &mdash; tell us what to fix or adopt a track.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="/collaborate/">See Open Track Lead Roles</a>
    </div>
   </article>
   <article class="card">
    <span class="badge badge-active">Open Peer Critique</span>
    <h3>Tear apart any draft gate or dry-run</h3>
    <p class="muted">Blunt, quantitative critique makes the science stronger. Every track page includes 1-click feedback links to challenge pseudopotentials, k-meshes, kill-gate thresholds, or benchmark crystal choices.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{DEFINE_TRACK_URL}" target="_blank" rel="noopener">Submit Track / Dry-Run Feedback</a>
    </div>
   </article>
  </div>
 </div>
</section>
'''
    return shell(
        'Matter for Humanity — Open Materials Compute Commons',
        'Donate spare Google AI Pro/Ultra Colab units or CPU time to independently verify open Quantum ESPRESSO materials science, or collaborate to define kill gates and dry-run benchmarks across superconductors, clean magnets, batteries, clean solar, and climate catalysts.',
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
        badge_cls, badge_txt = maturity_badge(t, tot, open_n, conf)
        ico = TRACK_ICONS.get(t['id'], '')
        obs = ''.join(f'<span>{H.escape(o)}</span>' for o in t['key_observables'])
        dr = t.get('dry_run') or {}
        dr_line = (
            f'<p class="small"><strong>Calibration benchmark:</strong> <code>{H.escape(dr["id"])}</code> &mdash; {H.escape(dr["material"])} ({H.escape(dr.get("est_colab_minutes", ""))}).</p>'
            if dr else ''
        )
        cards.append(f'''
<article class="card">
 <div class="track-top">
  <span class="track-ico" aria-hidden="true">{ico}</span>
  <span class="{badge_cls}" data-track-badge="{H.escape(t["id"])}">{badge_txt}</span>
 </div>
 <h3><a href="/tracks/{H.escape(t["id"])}/" style="text-decoration:none">{H.escape(t["name"])}</a></h3>
 <p class="muted">{H.escape(t["why_humanity"])}</p>
 {dr_line}
 <p class="small"><strong>Seeking support:</strong> {H.escape(t.get("seeking_help", ""))}</p>
 <div class="obs-row">{obs}</div>
 <p class="small"><strong>Honest caveat:</strong> {H.escape(t["honest_caveat"])}</p>
 <div class="action-row" style="margin-top:auto;padding-top:.55rem">
  <a class="btn btn-sm btn-primary" href="/tracks/{H.escape(t["id"])}/">Goals, Gates &amp; Dry-Run</a>
  <a class="btn btn-sm" href="{define_track_url(t["id"], "review draft gates & dry-run")}" target="_blank" rel="noopener">Give Feedback / Co-Lead</a>
  <a class="btn btn-sm" href="/donate/?track={H.escape(t["id"])}">Donate</a>
 </div>
</article>''')
    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">1 active flagship &middot; 1 pilot dry-run &middot; 3 open drafts seeking Domain Track Leads</p>
  <h1>Materials research tracks &amp; open dry-runs</h1>
  <p class="hero-lead">Radical transparency on where each track actually stands: <strong>Superconductors (RT Lab)</strong> runs 6 active jobs against reconciled kill gates; <strong>Clean Magnets</strong> is our pilot calibration track; and <strong>Batteries</strong>, <strong>Climate Catalysts</strong>, and <strong>Clean Solar</strong> publish honest draft goals, physics gaps, and runnable dry-runs inviting domain scientists to shape and lead them.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="/collaborate/">See Open Track Lead Roles &amp; Dry-Run Matrix</a>
   <a class="btn" href="{DEFINE_TRACK_URL}" target="_blank" rel="noopener">Critique Draft Gates or Adopt a Track</a>
  </div>
 </div>
</section>
<section class="band">
 <div class="wrap">
  <div class="grid-2">{"".join(cards)}</div>
 </div>
</section>
'''
    return shell(
        'Research Tracks & Dry-Runs — Matter for Humanity',
        'Inspect all 5 Matter for Humanity research tracks, draft kill gates, honest physics gaps, and calibration dry-run benchmarks. Seeking domain Track Leads and peer feedback.',
        '/tracks/',
        'tracks',
        body,
    )


def build_track_detail(track, tracks_doc, board_doc):
    tid = track['id']
    tot, open_n, conf = track_stats(board_doc, tid)
    badge_cls, badge_txt = maturity_badge(track, tot, open_n, conf)
    obs = ''.join(f'<span>{H.escape(o)}</span>' for o in track['key_observables'])
    recipes = ', '.join(track['recipes'])
    other_links = ''.join(
        f'<a class="pill" href="/tracks/{H.escape(o["id"])}/" aria-pressed="{"true" if o["id"] == tid else "false"}" style="text-decoration:none">{H.escape(o["short_name"])}</a>'
        for o in tracks_doc['tracks']
    )

    # Target figures of merit cards
    goal_cards = ''.join(
        f'<article class="card"><h3>{H.escape(g["metric"])}</h3>'
        f'<p><strong>Target:</strong> <code>{H.escape(g["target"])}</code></p>'
        f'<p class="small">{H.escape(g["why"])}</p></article>'
        for g in track.get('target_goals', [])
    )

    # Kill gates (in force vs draft seeking review)
    is_reconciled = track.get('gates_status') == 'reconciled_in_force'
    gates_badge = (
        '<span class="badge badge-active">RECONCILED &middot; IN FORCE</span>'
        if is_reconciled
        else '<span class="badge badge-draft">DRAFT &middot; SEEKING DOMAIN REVIEW</span>'
    )
    gate_rows = []
    for g in track.get('draft_kill_gates', []):
        gst = g.get('status', 'draft')
        g_cls = 'badge badge-active' if gst == 'in_force' else ('badge badge-heat' if gst == 'needs_recipe' else 'badge badge-draft')
        g_lbl = 'in force' if gst == 'in_force' else ('needs new QE recipe' if gst == 'needs_recipe' else 'draft for review')
        gate_rows.append(
            f'<li class="gate-row">'
            f'<span class="gate-step" aria-hidden="true">{int(g["step"])}</span>'
            f'<div class="gate-main"><h3>{H.escape(g["name"])}</h3>'
            f'<p>{H.escape(g["rule"])}</p>'
            f'<p class="small">{H.escape(g.get("notes", ""))}</p></div>'
            f'<span class="{g_cls}">{g_lbl}</span>'
            f'</li>'
        )

    # Physics gaps
    gap_items = ''.join(f'<li>{H.escape(item)}</li>' for item in track.get('physics_gaps', []))

    # Calibration dry-run block
    dr = track.get('dry_run') or {}
    dr_spec = load_dryrun_spec(track)
    dr_cmd = (
        f'rtlab-donate {dr["id"]} --local'
        if tid == 'superconductors'
        else f'python3 run_property.py {dr.get("spec_path", "")} ./dryrun-out'
    )
    dr_github_url = f'{RUNS_REPO}/blob/main/{dr.get("spec_path", "")}'
    dr_local_json = f'/data/{dr.get("spec_path", "")}' if dr_spec else ''
    dr_doi = dr.get('doi', '')
    dr_doi_html = (
        f'<a href="https://doi.org/{H.escape(dr_doi)}" target="_blank" rel="noopener">{H.escape(dr_doi)}</a>'
        if dr_doi else H.escape(dr.get('source_ref', ''))
    )
    scf_preview_html = ''
    if dr_spec:
        scf_txt = preview_property_scf(dr_spec)
        upf_lines = '\n'.join(f'{fname}: sha256={sha}' for fname, sha in dr_spec.get('upf', {}).items())
        scf_preview_html = f'''
   <details class="dryrun-details">
    <summary>Inspect exact generated Quantum ESPRESSO <code>scf.in</code> &amp; SHA-256 UPF pins</summary>
    <pre class="code-block"><code>{H.escape(scf_txt)}</code></pre>
    <p class="small" style="margin-top:.65rem"><strong>Pinned official PSlibrary 1.0.0 PAW pseudopotentials:</strong></p>
    <pre class="code-block"><code>{H.escape(upf_lines)}</code></pre>
   </details>'''

    dryrun_section = f'''
<section class="band band-alt" id="dry-run" aria-labelledby="h-dr">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-dr">Calibration dry-run benchmark: {H.escape(dr.get("material", ""))}</h2>
   <p>{"Live known-answer calibration job on the donor board today." if tid == "superconductors" else "Not yet on the active donor board. We publish this complete, SHA-256-UPF-pinned dry-run spec so scientists and volunteers can test timings, inspect every Quantum ESPRESSO input line, and critique it before we promote jobs to active donor runs."}</p>
  </div>
  <div class="dryrun-box">
   <div class="md-head">
    <div>
     <span class="badge {"badge-active" if tid == "superconductors" else "badge-pilot"}">{"Live Known-Answer Benchmark" if tid == "superconductors" else "Calibration Dry-Run · Open for Review"}</span>
     <h3><code>{H.escape(dr.get("id", ""))}</code> &mdash; {H.escape(dr.get("material", ""))}</h3>
    </div>
    <span class="badge">{H.escape(dr.get("space_group", ""))}</span>
   </div>
   <dl class="dryrun-meta">
    <div><dt>Measured Reference</dt><dd>{H.escape(dr.get("measured_reference", ""))}</dd></div>
    <div><dt>Literature Source / DOI</dt><dd>{dr_doi_html}</dd></div>
    <div><dt>Est. Colab CPU Time</dt><dd>{H.escape(dr.get("est_colab_minutes", ""))}</dd></div>
   </dl>
   <p class="muted"><strong>What this dry-run tests:</strong> {H.escape(dr.get("what_it_tests", ""))}</p>
   <p class="small"><strong>Honest PBE / calibration note:</strong> {H.escape(dr.get("expected_pbe_note", ""))}</p>
   <div class="cli-strip">
    <span>Run this calibration locally / Colab:</span>
    <code id="dr-cmd">{H.escape(dr_cmd)}</code>
    <button type="button" class="btn btn-sm" data-copy-target="dr-cmd">Copy</button>
   </div>
   {scf_preview_html}
   <div class="action-row">
    <a class="btn btn-sm btn-primary" href="{define_track_url(tid, f'dry-run timing & review ({dr.get("id", "")})')}" target="_blank" rel="noopener">Report Dry-Run Timing or Critique Inputs</a>
    <a class="btn btn-sm" href="{define_track_url(tid, 'suggest better benchmark crystal')}" target="_blank" rel="noopener">Suggest a Better Benchmark Crystal</a>
    <a class="btn btn-sm" href="{dr_github_url}" target="_blank" rel="noopener">View Spec JSON on GitHub</a>
    {f'<a class="btn btn-sm" href="{H.escape(dr_local_json)}">Download Raw JSON</a>' if dr_local_json else ''}
   </div>
  </div>
 </div>
</section>
'''

    super_extra = ''
    extra_scripts = ()
    if tid == 'superconductors':
        extra_scripts = ('/assets/wire-sim.js',)
        super_extra = f'''
<section class="band" aria-labelledby="h-sim">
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
   <a class="btn" href="{RUNS_REPO}/blob/main/notes/2026-12-16-lasch-nature-2026.md" target="_blank" rel="noopener">Audit: Supporting Megabar Experiments (La&ndash;Sc&ndash;H, Nature 2026)</a>
  </div>
 </div>
</section>
'''
        h3s_path = SITE / 'data' / 'dryruns' / 'h3s-200gpa-dryrun.json'
        if h3s_path.is_file():
            h3s_spec = json.loads(h3s_path.read_text(encoding='utf-8'))
            h3s_preview = preview_crystal_inputs(h3s_spec)
            h3s_upf = '\n'.join(f'{fn}: sha256={sh}' for fn, sh in h3s_spec.get('upf', {}).items())
            super_extra += f'''
<section class="band band-alt" id="high-pressure-control" aria-labelledby="h-hpc">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-hpc">Supporting high-pressure experiments: H<sub>3</sub>S (200 GPa) positive-control dry-run</h2>
   <p>Can community Colab compute recreate megabar DAC discoveries like Du et al. (<em>Nature</em> 2026, ~258&ndash;267 K onset in La&ndash;Sc&ndash;H at 240&ndash;260 GPa, <code>measured_unconfirmed</code>)? 27-atom <code>LaSc<sub>2</sub>H<sub>24</sub></code> exceeds Colab CPU by 15&ndash;120&times; and needs Tier-3 SSCHA &mdash; but <strong>4-atom <code>Im-3m</code> H<sub>3</sub>S at 200 GPa</strong> runs cleanly on Colab CPU as a reproducible high-pressure positive control.</p>
  </div>
  <div class="dryrun-box">
   <div class="md-head">
    <div>
     <span class="badge badge-pilot">High-Pressure Positive Control Dry-Run &middot; 200 GPa (Not 1 Bar)</span>
     <h3><code>h3s-200gpa-dryrun</code> &mdash; H<sub>3</sub>S (<em>Im-3m</em>, 4 atoms at 200 GPa)</h3>
    </div>
    <span class="badge">PAW core sum: 2.70 &lt; 2.819 Bohr</span>
   </div>
   <dl class="dryrun-meta">
    <div><dt>Measured Reference</dt><dd>203 K at 155 GPa (Drozdov et al., Nature 2015; resistance + Meissner)</dd></div>
    <div><dt>Structure / Pressure</dt><dd>a = 2.984 &Aring; at 200 GPa (<a href="https://doi.org/10.1038/srep06968" target="_blank" rel="noopener">10.1038/srep06968</a>)</dd></div>
    <div><dt>Est. Colab CPU Time</dt><dd>~15&ndash;35 min High-RAM (crystal DFPT, q=4&times;4&times;4)</dd></div>
   </dl>
   <p class="small"><strong>Honest caveats:</strong> (1) 200 GPa is 2 million atmospheres &mdash; completely separate from RT Lab's 1-bar goal; (2) harmonic DFPT overestimates H<sub>3</sub>S T<sub>c</sub> by ~30% without anharmonic SSCHA (Errea et al. 2016); (3) tests whether PBE PAW at <code>k=12<sup>3</sup>, q=4<sup>3</sup></code> avoids the coarse-mesh Fourier artifacts seen in our earlier LDA control.</p>
   <div class="cli-strip">
    <span>Run this high-pressure positive control via <code>run.py</code>:</span>
    <code id="h3s-cmd">python3 run.py dryruns/h3s-200gpa-dryrun.json ./dryrun-out</code>
    <button type="button" class="btn btn-sm" data-copy-target="h3s-cmd">Copy</button>
   </div>
   <details class="dryrun-details">
    <summary>Inspect exact generated Quantum ESPRESSO <code>scf.in</code>, <code>elph.in</code> &amp; SHA-256 UPF pins</summary>
    <pre class="code-block"><code>{H.escape(h3s_preview)}</code></pre>
    <p class="small" style="margin-top:.65rem"><strong>Pinned official PSlibrary 1.0.0 PAW pseudopotentials (verified zero core overlap at 200 GPa):</strong></p>
    <pre class="code-block"><code>{H.escape(h3s_upf)}</code></pre>
   </details>
   <div class="action-row">
    <a class="btn btn-sm btn-primary" href="{RUNS_REPO}/blob/main/notes/2026-12-16-lasch-nature-2026.md" target="_blank" rel="noopener">Read Full La&ndash;Sc&ndash;H (Nature 2026) Experimental-Support Audit</a>
    <a class="btn btn-sm" href="{define_track_url('superconductors', 'dry-run timing & review (h3s-200gpa-dryrun)')}" target="_blank" rel="noopener">Report H₃S Dry-Run Timing / Results</a>
    <a class="btn btn-sm" href="/data/dryruns/h3s-200gpa-dryrun.json">Download Raw JSON</a>
   </div>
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
  <aside class="collab-strip" aria-label="Call for collaborators and track feedback">
   <p><strong>Seeking scientific collaborators &amp; peer review:</strong> {H.escape(track.get("seeking_help", ""))}</p>
   <div class="action-row">
    <a class="btn btn-sm btn-primary" href="{define_track_url(tid, 'volunteer as Track Lead / Co-Lead')}" target="_blank" rel="noopener">{"Critique Roadmap / Propose Calculation" if tid == "superconductors" else "Volunteer as Track Lead / Co-Lead"}</a>
    <a class="btn btn-sm" href="{define_track_url(tid, 'critique draft kill gates')}" target="_blank" rel="noopener">Critique Kill Gates &amp; Goals</a>
    <a class="btn btn-sm" href="#dry-run">Inspect Calibration Dry-Run</a>
    <a class="btn btn-sm" href="/donate/?track={H.escape(tid)}">Donate Compute</a>
   </div>
  </aside>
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
    <h3>What Quantum ESPRESSO computes today</h3>
    <p class="muted">{H.escape(track["what_qe_computes"])}</p>
    <div class="obs-row">{obs}</div>
   </article>
   <article class="card">
    <h3>Honest scientific caveat</h3>
    <p class="muted">{H.escape(track["honest_caveat"])}</p>
   </article>
  </div>
 </div>
</section>

<section class="band band-alt" id="goals" aria-labelledby="h-goals">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-goals">Research goals: what we are looking for</h2>
   <p>Concrete physical figures of merit that separate genuinely useful materials from uninteresting crystals. Think these targets are off or incomplete? Tell us directly.</p>
  </div>
  <div class="grid-2">{goal_cards}</div>
 </div>
</section>

<section class="band" id="gates" aria-labelledby="h-gates">
 <div class="wrap">
  <div class="band-head">
   <div>
    {gates_badge}
    <h2 id="h-gates" style="margin-top:.45rem">Screening kill gates ({len(track.get("draft_kill_gates", []))} stages)</h2>
   </div>
   <p>{"These 6 criteria_rule gates are reconciled with RT Lab's public bench-policy.json and score_cells.py. Passing all 6 only earns a harder calculation — never a superconductor claim." if is_reconciled else "Draft screening criteria posted openly for blunt domain critique. We will NOT launch large donor sweeps in this track until qualified scientists review and refine these gates."}</p>
  </div>
  <ol class="gate-list">{"".join(gate_rows)}</ol>
  <div class="card" style="margin-top:1.15rem">
   <h3>Honest physics gaps: what bulk Quantum ESPRESSO cannot do yet</h3>
   <ul class="gap-list">{gap_items}</ul>
   <div class="action-row" style="margin-top:.85rem">
    <a class="btn btn-sm btn-primary" href="{define_track_url(tid, 'critique draft kill gates')}" target="_blank" rel="noopener">Critique or Tighten These Gates</a>
    <a class="btn btn-sm" href="{define_track_url(tid, 'propose missing QE recipe')}" target="_blank" rel="noopener">Propose a Missing QE Recipe</a>
    <a class="btn btn-sm" href="{propose_url_for(tid)}" target="_blank" rel="noopener">Propose a Published Crystal Job</a>
   </div>
  </div>
 </div>
</section>
{dryrun_section}
{super_extra}
<section class="band" id="track-board" aria-labelledby="h-tb">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-tb">Live active jobs in {H.escape(track["short_name"])}</h2>
   <p>Synced live from <code>board.json</code> in <code>craigm26/rtlab-runs</code>. Every active job requires two independent donor accounts agreeing within pre-registered tolerances before it is marked confirmed.</p>
  </div>
  <ul class="job-grid" id="track-job-list" data-fixed-track="{H.escape(tid)}"></ul>
 </div>
</section>
'''
    return shell(
        f'{track["name"]} — Matter for Humanity',
        f'{track["tagline"]} Inspect research goals, draft kill gates, honest physics gaps, and calibration dry-run benchmarks on Matter for Humanity.',
        f'/tracks/{tid}/',
        'tracks',
        body,
        extra_scripts=extra_scripts,
    )


def build_collaborate(tracks_doc, board_doc):
    matrix_rows = []
    dryrun_rows = []
    for t in tracks_doc['tracks']:
        tid = t['id']
        tot, open_n, conf = track_stats(board_doc, tid)
        b_cls, b_txt = maturity_badge(t, tot, open_n, conf)
        dr = t.get('dry_run') or {}
        gaps = t.get('physics_gaps') or []
        top_gap = gaps[0] if gaps else ''
        matrix_rows.append(
            f'<tr>'
            f'<td><strong><a href="/tracks/{H.escape(tid)}/">{H.escape(t["name"])}</a></strong></td>'
            f'<td><span class="{b_cls}">{b_txt}</span></td>'
            f'<td><code>{H.escape(dr.get("id", ""))}</code><br><span class="small">{H.escape(dr.get("material", ""))}</span></td>'
            f'<td class="small">{H.escape(top_gap)}</td>'
            f'<td><a class="btn btn-sm" href="{define_track_url(tid, "track collaboration & review")}" target="_blank" rel="noopener">Review / Co-Lead</a></td>'
            f'</tr>'
        )
        if tid == 'superconductors':
            dryrun_rows.append(
                f'<tr>'
                f'<td><strong><a href="/tracks/superconductors/#high-pressure-control">Superconductors</a></strong><br><span class="small">200 GPa control</span></td>'
                f'<td><code>h3s-200gpa-dryrun</code><br><span class="small">H<sub>3</sub>S (Im-3m, 4 atoms at 200 GPa)</span></td>'
                f'<td class="small">203 K measured at 155 GPa (Drozdov 2015); harmonic DFPT ~30% higher</td>'
                f'<td><code>python3 run.py dryruns/h3s-200gpa-dryrun.json ./dryrun-out</code></td>'
                f'<td><a class="btn btn-sm btn-primary" href="{define_track_url("superconductors", "dry-run test (h3s-200gpa-dryrun)")}" target="_blank" rel="noopener">Post Feedback</a></td>'
                f'</tr>'
            )
        if tid != 'superconductors' and dr:
            dryrun_rows.append(
                f'<tr>'
                f'<td><strong><a href="/tracks/{H.escape(tid)}/#dry-run">{H.escape(t["short_name"])}</a></strong></td>'
                f'<td><code>{H.escape(dr["id"])}</code><br><span class="small">{H.escape(dr["material"])}</span></td>'
                f'<td class="small">{H.escape(dr.get("measured_reference", ""))}</td>'
                f'<td><code>python3 run_property.py {H.escape(dr.get("spec_path", ""))} ./dryrun-out</code></td>'
                f'<td><a class="btn btn-sm btn-primary" href="{define_track_url(tid, f"dry-run test ({dr["id"]})")}" target="_blank" rel="noopener">Post Feedback</a></td>'
                f'</tr>'
            )

    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">Open scientific collaboration &middot; Seeking Domain Track Leads &middot; Radical honesty</p>
  <h1>Help define the science behind Matter for Humanity</h1>
  <p class="hero-lead">We already have an open SHA-256 verification engine, automated judge, and volunteer compute pool running live for <strong>Room-Temperature Superconductors (RT Lab)</strong>. Rather than guessing outside our expertise, we are inviting computational physicists, materials scientists, PhD students, and partner labs to <strong>critique our draft kill gates, run calibration dry-runs, and co-lead or adopt the other four tracks</strong>.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="{DEFINE_TRACK_URL}" target="_blank" rel="noopener">Open Track Feedback / Track Lead Form</a>
   <a class="btn" href="/tracks/clean-magnets/">Inspect Clean Magnets Pilot Track (#2)</a>
   <a class="btn" href="/partners/">University &amp; HPC Cluster Guide</a>
  </div>
 </div>
</section>

<section class="band" aria-labelledby="h-matrix">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-matrix">Honest maturity matrix across all 5 tracks</h2>
   <p>Every track states plainly what is live today, what is only a calibration dry-run, and which missing physics recipes we need domain scientists to help design.</p>
  </div>
  <div class="table-wrap">
   <table>
    <thead><tr><th>Track</th><th>Current Status</th><th>Calibration Benchmark</th><th>Primary Missing Physics / Next Step</th><th>Contribute</th></tr></thead>
    <tbody>{"".join(matrix_rows)}</tbody>
   </table>
  </div>
 </div>
</section>

<section class="band band-alt" aria-labelledby="h-ways">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-ways">Four high-impact ways to collaborate right now</h2>
   <p>Every piece of feedback goes into public GitHub records under CC BY 4.0 / MIT. Credit is given transparently by name, institution, or anonymously &mdash; your choice.</p>
  </div>
  <div class="grid-2">
   <article class="card">
    <span class="badge badge-pilot">Highest Impact</span>
    <h3>1. Adopt or co-lead a materials track</h3>
    <p class="muted">Own the scientific rigor for <strong>Clean Magnets</strong> (pilot #2), <strong>Batteries</strong>, <strong>Clean Solar</strong>, or <strong>Climate Catalysts</strong>: define kill gates, select published calibration crystals, and review donor job proposals while Matter for Humanity handles verification CI, dropbox hosting, and volunteer compute.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{define_track_url("clean-magnets", "volunteer as Track Lead / Co-Lead")}" target="_blank" rel="noopener">Volunteer as Track Lead / Co-Lead</a>
    </div>
   </article>
   <article class="card">
    <span class="badge badge-draft">Domain Peer Review</span>
    <h3>2. Tear apart our draft kill gates</h3>
    <p class="muted">Tell us where our draft thresholds, pseudopotentials, functionals, or k-meshes are naive. For example: what Hubbard <em>U</em> convention should we standardize for Na-ion cathodes? Which spin-orbit MAE protocol works best for <code>L1<sub>0</sub>-FeNi</code>?</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{DEFINE_TRACK_URL}" target="_blank" rel="noopener">Critique Draft Kill Gates</a>
    </div>
   </article>
   <article class="card">
    <span class="badge badge-active">Hands-On Testing</span>
    <h3>3. Test a calibration dry-run &amp; report timings</h3>
    <p class="muted">Run any of our 5 SHA-256-UPF-pinned dry-run benchmarks in 1 click via our <strong>Colab Dry-Run Bench</strong> (with Stage-0 preflight &amp; local judge diagnostics) or on local Quantum ESPRESSO 7.4 and post your timing and accuracy notes.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{DRYRUN_BENCH_URL}" target="_blank" rel="noopener">Open 1-Click Dry-Run Bench (Colab)</a>
     <a class="btn btn-sm" href="#dryrun-table">All 5 Specs</a>
    </div>
   </article>
   <article class="card">
    <span class="badge">Code &amp; HPC</span>
    <h3>4. Contribute a new QE recipe or HPC partner runs</h3>
    <p class="muted">Help extend <code>run_property.py</code> with verified recipes for spin-orbit MAE (<code>lspinorb=.true.</code>), DFT+U (<code>HUBBARD</code>), band paths (<code>bands.x</code>), or partner-HPC surface slabs / HSE06 / EPW / SSCHA.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{RUNS_REPO}/tree/main/dryruns" target="_blank" rel="noopener">Browse dryruns/ on GitHub</a>
     <a class="btn btn-sm" href="{CRITIQUE_URL}" target="_blank" rel="noopener">File a Scientific Critique</a>
    </div>
   </article>
  </div>
 </div>
</section>

<section class="band" id="dryrun-table" aria-labelledby="h-drt">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-drt">All 5 calibration dry-run benchmarks (open for testing)</h2>
   <p>Every dry-run spec uses published crystal structures and SHA-256-verified official Quantum ESPRESSO PSlibrary 1.0.0 PAW pseudopotentials (including our 200 GPa H<sub>3</sub>S high-pressure positive control for <code>run.py</code>). Clone <code>craigm26/rtlab-runs</code>, run one command, and share your findings.</p>
  </div>
  <div class="table-wrap">
   <table>
    <thead><tr><th>Track</th><th>Dry-Run Benchmark</th><th>Measured Reference</th><th>Run Locally / Colab</th><th>Feedback</th></tr></thead>
    <tbody>{"".join(dryrun_rows)}</tbody>
   </table>
  </div>
 </div>
</section>
'''
    return shell(
        'Collaborate & Define Tracks — Matter for Humanity',
        'Help define kill gates, test calibration dry-run benchmarks, or co-lead Clean Magnets, Batteries, Clean Solar, and Climate Catalysts on Matter for Humanity.',
        '/collaborate/',
        'collaborate',
        body,
    )


def build_research(tracks_doc, board_doc, hyp_doc):
    stages = hyp_doc.get('funnel_stages') or []
    stage_cards = []
    for st in stages:
        stage_cards.append(
            f'<article class="card">'
            f'<div class="track-top"><span class="badge badge-active">{H.escape(st["stage"])}</span>'
            f'<span class="badge">{H.escape(st["wall_time"])}</span></div>'
            f'<h3>{H.escape(st["name"])}</h3>'
            f'<p class="muted">{H.escape(st["what_it_kills"])}</p>'
            f'<p class="small" style="margin-top:auto"><strong>Tool:</strong> <code>{H.escape(st["tool"])}</code> &middot; <strong>Est. cost:</strong> {H.escape(st["cost_units"])}</p>'
            f'</article>'
        )

    hyp_rows = []
    for h in hyp_doc.get('hypotheses') or []:
        p_txt = '1 bar (0 GPa)' if float(h.get('pressure_gpa', 0)) <= 0.01 else f'{float(h["pressure_gpa"]):g} GPa'
        tags = ' '.join(f'<code>{H.escape(t)}</code>' for t in (h.get('failure_tags') or [])) or '<span class="small">none yet</span>'
        jobs = ', '.join(f'<code>{H.escape(j)}</code>' for j in (h.get('linked_jobs') or [])) or '<span class="small">design / HPC</span>'
        hyp_rows.append(
            f'<tr>'
            f'<td><strong>{H.escape(h["id"])}</strong><br><span class="badge">{H.escape(h["status"])}</span></td>'
            f'<td><strong>{H.escape(h["title"])}</strong><br><span class="small">{H.escape(h["question"])}</span></td>'
            f'<td class="small"><code>{H.escape(h["evidence_class"])}</code><br>{H.escape(p_txt)}</td>'
            f'<td class="small">{jobs}<br>{tags}</td>'
            f'<td class="small">{H.escape(h["next_step"])}</td>'
            f'</tr>'
        )

    profile_cards = []
    for pid, prof in (hyp_doc.get('gate_profiles') or {}).items():
        rules_li = ''.join(f'<li>{H.escape(r)}</li>' for r in (prof.get('rules') or []))
        bcls = 'badge-active' if prof.get('status') in ('reconciled', 'active-control') else 'badge-pilot'
        profile_cards.append(
            f'<article class="card">'
            f'<div class="track-top"><span class="badge {bcls}">{H.escape(prof.get("status", "draft"))}</span>'
            f'<code>{H.escape(pid)}</code></div>'
            f'<h3>{H.escape(prof["name"])}</h3>'
            f'<p class="small"><strong>Pressure scope:</strong> {H.escape(prof.get("pressure_scope", ""))}</p>'
            f'<ul class="gap-list">{rules_li}</ul>'
            f'</article>'
        )

    sscha_cards = []
    for item in hyp_doc.get('sscha_watchlist') or []:
        p_txt = '1 bar (0 GPa)' if float(item.get('pressure_gpa', 0)) <= 0.01 else f'{float(item["pressure_gpa"]):g} GPa'
        sscha_cards.append(
            f'<article class="card">'
            f'<div class="track-top"><span class="badge badge-pilot">SSCHA Watchlist</span>'
            f'<span class="badge">{H.escape(p_txt)}</span></div>'
            f'<h3>{H.escape(item["material"])}</h3>'
            f'<p class="small"><strong>Harmonic lowest mode:</strong> <code>{item["harmonic_lowest_cm1"]} cm&minus;1</code> &middot; <code>{H.escape(item["evidence_class"])}</code></p>'
            f'<p class="muted">{H.escape(item["why_watchlisted"])}</p>'
            f'<p class="small" style="margin-top:auto"><code>{H.escape(item["handoff_command"])}</code></p>'
            f'</article>'
        )

    tax_rows = []
    for ft in hyp_doc.get('failure_taxonomy') or []:
        tax_rows.append(
            f'<tr>'
            f'<td><code>{H.escape(ft["code"])}</code></td>'
            f'<td><strong>{H.escape(ft["label"])}</strong></td>'
            f'<td><span class="badge">{H.escape(ft["stage_caught"])}</span></td>'
            f'<td class="small">{H.escape(ft["description"])}</td>'
            f'</tr>'
        )

    # Pull live zero-cost diagnostics directly from board.json
    mg48_diag = None
    mg48_runs = ((board_doc.get('jobs') or {}).get('mgb2-grid-48') or {}).get('runs') or []
    if mg48_runs and mg48_runs[0].get('diagnostics'):
        mg48_diag = mg48_runs[0]['diagnostics']
    diag_callout = ''
    if mg48_diag:
        sc = mg48_diag.get('smearing_convergence') or {}
        bc = mg48_diag.get('band_coupling') or {}
        tc10 = (bc.get('allen_dynes_tc_k_by_mu') or {}).get('0.10', '?')
        diag_callout = (
            f'<aside class="covenant" style="margin-top:1.1rem">'
            f'<p><strong>Live zero-cost diagnostic example (<code>mgb2-grid-48</code>, <code>board.json</code>):</strong> '
            f'<code>judge.py</code> now automatically flags smearing spread across 0.015&ndash;0.040 Ry '
            f'(<code>drift_pct={sc.get("drift_pct", "?")}%</code>, status <code>{H.escape(str(sc.get("status", "")))}</code>), '
            f'splits coupling into low (&lt;60 meV: <code>{bc.get("lambda_low_lt60mev", "?")}</code>) vs mid (60&ndash;120 meV: '
            f'<code>{bc.get("lambda_mid_60_120mev", "?")}</code>), and computes isotropic Allen&ndash;Dynes T<sub>c</sub> at '
            f'&mu;* = 0.10 (<code>{tc10} K</code> vs 39 K measured at 1 bar, confirming the need for two-gap anisotropic EPW) at zero extra compute cost.</p>'
            f'</aside>'
        )

    body = f'''
<section class="page-head">
 <div class="wrap">
  <p class="kicker">Consolidated Scientific Methods Hub &middot; 4-Stage Fast-Fail Funnel &middot; Published Crystals Only</p>
  <h1>How we search, test, and falsify materials hypotheses</h1>
  <p class="hero-lead">Everything across Matter for Humanity and RT Lab in one place: our <strong>4-stage fast-fail screening pipeline</strong> (cutting wasted DFPT compute by 5&ndash;20&times;), our <strong>1-click Colab Dry-Run Bench</strong>, our structured <strong>Hypothesis &amp; Failure Taxonomy Ledger</strong>, the <strong>SSCHA Quantum-Stabilization Watchlist</strong>, and direct verification support for experimental labs.</p>
  <div class="hero-cta">
   <a class="btn btn-primary" href="{DRYRUN_BENCH_URL}" target="_blank" rel="noopener">Open 1-Click Dry-Run Bench (Colab)</a>
   <a class="btn" href="{REQUEST_VERIFY_URL}" target="_blank" rel="noopener">Request a Verification Check (Experimentalists)</a>
   <a class="btn" href="{RTLAB_URL}" target="_blank" rel="noopener">Open RT Lab Physics Notebook &amp; Atlas &rarr;</a>
  </div>
 </div>
</section>

<section class="band" id="funnel" aria-labelledby="h-fun">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-fun">The 4-stage fast-fail funnel (seconds before hours)</h2>
   <p>Rather than sending raw crystals straight into 60-minute electron&ndash;phonon runs, every candidate passes cheap, deterministic kill gates first &mdash; saving volunteer Colab units for genuinely open questions.</p>
  </div>
  <div class="grid-2">{"".join(stage_cards)}</div>
  <div class="grid-2" style="margin-top:1.1rem">
   <div class="cmd-card">
    <div class="cmd-head"><span>Stage 0 (&lt;1 s): PAW overlap, primitive cell, cost &amp; Cu K&alpha; XRD</span><button type="button" class="btn btn-sm" data-copy-target="cmd-s0">Copy</button></div>
    <pre class="code-block"><code id="cmd-s0">python3 preflight.py dryruns/h3s-200gpa-dryrun.json --xrd</code></pre>
   </div>
   <div class="cmd-card">
    <div class="cmd-head"><span>Stage 1 (2&ndash;5 min): Spin-polarized SCF, PDOS &amp; single-q soft-mode check</span><button type="button" class="btn btn-sm" data-copy-target="cmd-s1">Copy</button></div>
    <pre class="code-block"><code id="cmd-s1">python3 run_prescreen.py dryruns/h3s-200gpa-dryrun.json ./prescreen-out</code></pre>
   </div>
   <div class="cmd-card">
    <div class="cmd-head"><span>Stage 3 (Partner HPC): Generate EPW, SSCHA &amp; 293 K AIMD handoff pack</span><button type="button" class="btn btn-sm" data-copy-target="cmd-s3">Copy</button></div>
    <pre class="code-block"><code id="cmd-s3">python3 tier3_handoff.py jobs/li2bh6-0gpa-q2.json ./handoff-out --methods sscha epw aimd</code></pre>
   </div>
   <div class="cmd-card">
    <div class="cmd-head"><span>Weekly Preprint Triage Radar (human-reviewed arXiv briefs)</span><button type="button" class="btn btn-sm" data-copy-target="cmd-rad">Copy</button></div>
    <pre class="code-block"><code id="cmd-rad">python3 tools/literature_radar.py --category cond-mat.supr-con --markdown</code></pre>
   </div>
  </div>
  {diag_callout}
 </div>
</section>

<section class="band band-alt" id="hypotheses" aria-labelledby="h-hyp">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-hyp">Live hypothesis ledger &amp; mechanism gate profiles</h2>
   <p>Synced from <code>hypotheses.json</code>. Every hypothesis declares its pressure, evidence class, failure tags, and exact next falsification step &mdash; expanding beyond generic bulk hydrides into non-hydride covalent &sigma;-band frameworks, strained ambient films, and four non-superconductor tracks.</p>
  </div>
  <div class="table-wrap">
   <table>
    <thead><tr><th>ID / Status</th><th>Hypothesis &amp; Falsifiable Question</th><th>Evidence &amp; Pressure</th><th>Linked Specs / Tags</th><th>Next Step</th></tr></thead>
    <tbody>{"".join(hyp_rows)}</tbody>
   </table>
  </div>
  <div class="grid-2" style="margin-top:1.35rem">{"".join(profile_cards)}</div>
 </div>
</section>

<section class="band" id="sscha-watchlist" aria-labelledby="h-sscha">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-sscha">SSCHA quantum-stabilization watchlist &amp; failure taxonomy</h2>
   <p>Standard high-throughput harmonic screens discard any crystal with a shallow imaginary mode &mdash; even though <em>Fm-3m</em> LaH<sub>10</sub> (250 K measured at 170 GPa) is harmonically unstable until quantum zero-point motion stabilizes it. We route shallow soft modes (<code>&minus;120..&minus;20 cm&minus;1</code>) to Partner HPC SSCHA packs while tagging every killed run with a structured failure code.</p>
  </div>
  <div class="grid-3">{"".join(sscha_cards)}</div>
  <div class="table-wrap" style="margin-top:1.35rem">
   <table>
    <thead><tr><th>Kill Code</th><th>Failure Mode</th><th>Caught At</th><th>Why It Matters</th></tr></thead>
    <tbody>{"".join(tax_rows)}</tbody>
   </table>
  </div>
 </div>
</section>

<section class="band band-alt" id="resources" aria-labelledby="h-res">
 <div class="wrap">
  <div class="band-head">
   <h2 id="h-res">Consolidated resource directory &amp; experimental lab support</h2>
   <p>One front door for every notebook, dataset, audit note, and verification request across Matter for Humanity and RT Lab.</p>
  </div>
  <div class="grid-3">
   <article class="card">
    <span class="badge badge-active">For Experimentalists</span>
    <h3>Phase ID, XRD/Raman &amp; hull verification</h3>
    <p class="muted">Running DAC, thin-film, battery, or magnet synthesis? Request a published-structure Cu K&alpha; XRD simulation, PBE vs. PBEsol hull cross-check, or Tier 1/2/3 compute feasibility audit.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{REQUEST_VERIFY_URL}" target="_blank" rel="noopener">Request Verification</a>
     <a class="btn btn-sm" href="{RUNS_REPO}/blob/main/notes/2026-12-16-lasch-nature-2026.md" target="_blank" rel="noopener">La&ndash;Sc&ndash;H Audit</a>
    </div>
   </article>
   <article class="card">
    <span class="badge badge-pilot">1-Click Calibration</span>
    <h3>5-Track Dry-Run Lab Bench</h3>
    <p class="muted">Test all 5 pinned calibration benchmarks (H<sub>3</sub>S 200 GPa control, L1<sub>0</sub>-FeNi, &alpha;-NaFeO<sub>2</sub>, diamond Si, fcc Pt) in one Colab notebook with automatic preflight checks and local judge diagnostics.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{DRYRUN_BENCH_URL}" target="_blank" rel="noopener">Open Dry-Run Bench</a>
     <a class="btn btn-sm" href="/collaborate/#dryrun-table">Inspect All 5 Specs</a>
    </div>
   </article>
   <article class="card">
    <span class="badge">Deep Physics &amp; AI Tools</span>
    <h3>RT Lab Atlas, Roadmap &amp; Antigravity Plugin</h3>
    <p class="muted">Inspect RT Lab's interactive Eliashberg solver and 27,187-spectrum Alexandria Atlas, read the full EPW/SSCHA/SCDFT techniques roadmap, or run our adversarial <code>rtlab-skeptic</code> agent inside Antigravity.</p>
    <div class="action-row" style="margin-top:auto">
     <a class="btn btn-sm btn-primary" href="{RTLAB_URL}" target="_blank" rel="noopener">RT Lab Notebook &amp; Atlas</a>
     <a class="btn btn-sm" href="{RUNS_REPO}/blob/main/notes/techniques-roadmap.md" target="_blank" rel="noopener">Techniques Roadmap</a>
     <a class="btn btn-sm" href="{PLUGIN_URL}" target="_blank" rel="noopener">Antigravity Plugin</a>
    </div>
   </article>
  </div>
 </div>
</section>
'''
    return shell(
        'Research Cycle, Fast-Fail Funnel & Methods Hub — Matter for Humanity',
        'Consolidated research hub for Matter for Humanity and RT Lab: 4-stage fast-fail screening funnel, 1-click Dry-Run Bench, live hypothesis ledger, SSCHA watchlist, failure taxonomy, and experimentalist verification support.',
        '/research/',
        'research',
        body,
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
        f'- `{t["id"]}` ({t["name"]}, maturity: {t.get("maturity_label", t["status"])}, dry-run: {(t.get("dry_run") or {}).get("id", "none")}, recipes: {", ".join(t["recipes"])}): {t["tagline"]} Seeking: {t.get("seeking_help", "")} Caveat: {t["honest_caveat"]}'
        for t in tracks_doc['tracks']
    )
    return f'''# Matter for Humanity ({ORIGIN})

> Open materials compute commons powered by spare cloud CPU credits (including expiring Google AI Pro / Ultra Colab units), volunteer hardware, and partner HPC clusters — dedicated to benefiting humanity. Flagship active track: RT Lab (room-temperature superconductivity at 293 K and 1 bar). Clean Magnets is our pilot calibration track (`feni-l10-dryrun`), and Batteries, Clean Solar, and Climate Catalysts publish draft kill gates, honest physics gaps, and calibration dry-runs seeking Domain Track Leads.

{MISSION_STATEMENT}

## Research Tracks (`/data/tracks.json`, schema `rtlab.tracks.v1`)
{tlines}

## Pages
- Home & 5-track mission selector: {ORIGIN}/
- Consolidated Research Cycle, 4-Stage Fast-Fail Funnel, Hypothesis Ledger & Resource Hub: {ORIGIN}/research/
- Collaborate, Track Lead roles & dry-run calibration matrix: {ORIGIN}/collaborate/
- Donate spare compute (Colab 1-click, `rtlab-donate` CLI, Docker): {ORIGIN}/donate/
- All research tracks (with draft goals, kill gates, physics gaps & dry-run QE inputs): {ORIGIN}/tracks/
- Live multi-track verification board: {ORIGIN}/board/
- University & HPC partner playbook: {ORIGIN}/partners/
- Scientific honesty & public-benefit charter: {ORIGIN}/mission/
- Flagship RT Lab interactive physics notebook & 27,187-spectrum Atlas: {RTLAB_URL}

## Compute & Verification Infrastructure
- Public runs repo (runners `run.py`, `run_property.py`, `preflight.py`, `run_prescreen.py`, `tier3_handoff.py`, verifier `judge.py`, `hypotheses.json`, `dryruns/`, `tools/literature_radar.py`): {RUNS_REPO}
- Live board JSON: https://raw.githubusercontent.com/craigm26/rtlab-runs/main/board.json
- Structured hypotheses & failure taxonomy JSON: {ORIGIN}/data/hypotheses.json
- 1-click Colab Auto-Donor notebook: {AUTO_DONOR_URL}
- 1-click Colab 5-Track Calibration Dry-Run Bench notebook: {DRYRUN_BENCH_URL}
- Upload dropbox: {DROPBOX_URL}
- Track feedback / dry-run review / Track Lead form: {DEFINE_TRACK_URL}
- Experimentalist verification / XRD / hull check request form: {REQUEST_VERIFY_URL}
- Propose a published crystal job: {PROPOSE_URL}
- Agents: draft proposals and critiques for human review; never submit unattended; published crystals only.
'''


def build_sitemap(tracks_doc):
    urls = ['/', '/research/', '/collaborate/', '/donate/', '/tracks/', '/board/', '/partners/', '/mission/']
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
    tracks_doc, board_doc, _, hyp_doc = load_data()
    out = {
        'index.html': build_home(tracks_doc, board_doc),
        'research/index.html': build_research(tracks_doc, board_doc, hyp_doc),
        'collaborate/index.html': build_collaborate(tracks_doc, board_doc),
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
