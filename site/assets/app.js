/* Matter for Humanity — interactive client script (zero dependencies, zero external CDNs).
   Powers:
   - Live board.json / times.json / tracks.json hydration with local /data/ fallback
   - Homepage 5-track interactive mission selector
   - /donate/ spare credit impact calculator, 3-path tabs, and live --track CLI generator
   - /board/ and /tracks/<slug>/ live filtered verification boards + anti-stampede job picker
   - Copy-to-clipboard buttons */
(function () {
  'use strict';

  const CFG = window.MFH_CONFIG || {
    runsRepo: 'craigm26/rtlab-runs',
    dropboxUrl: 'https://submit.craigmerry.com',
    liveBoardUrl: 'https://raw.githubusercontent.com/craigm26/rtlab-runs/main/board.json',
    liveTimesUrl: 'https://raw.githubusercontent.com/craigm26/rtlab-runs/main/times.json',
    autoDonorUrl: 'https://colab.research.google.com/github/craigm26/rtlab-runs/blob/main/notebooks/auto-donor.ipynb',
    proposeJobUrl: 'https://github.com/craigm26/rtlab-runs/issues/new?template=propose-job.yml',
    defineTrackUrl: 'https://github.com/craigm26/rtlab-runs/issues/new?template=define-track.yml',
  };

  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const colabNb = (job) => `https://colab.research.google.com/github/${CFG.runsRepo}/blob/main/notebooks/${encodeURIComponent(job)}.ipynb`;
  const proposeFor = (trackId) => `${CFG.proposeJobUrl}&title=${encodeURIComponent(`Job proposal: [${trackId}] `)}`;
  const feedbackFor = (trackId, topic) => `${CFG.defineTrackUrl || 'https://github.com/craigm26/rtlab-runs/issues/new?template=define-track.yml'}&title=${encodeURIComponent(`Track feedback [${trackId}]: ${topic || 'gates & dry-run review'}`)}`;
  const isConfirmed = (st) => st === 'confirmed' || st === 'confirmed unstable';
  const BOARD_ORDER = { 'needs a second run': 0, open: 1, disputed: 2, confirmed: 3, 'confirmed unstable': 3 };

  const state = {
    tracks: [],
    board: { jobs: {} },
    times: { jobs: {} },
    liveSynced: false,
    homeTrack: 'superconductors',
    boardTrack: 'all',
    boardStatus: 'all',
    pickedJob: null,
    plan: 'pro',
  };

  function getTrack(id) {
    return state.tracks.find((t) => t.id === id) || state.tracks[0] || null;
  }

  function trackStats(trackId) {
    const jobs = (state.board && state.board.jobs) || {};
    let total = 0, open = 0, confirmed = 0;
    for (const j of Object.values(jobs)) {
      if ((j.track || 'superconductors') !== trackId) continue;
      total++;
      if (isConfirmed(j.state)) confirmed++;
      else open++;
    }
    return { total, open, confirmed };
  }

  function maturityBadge(tr, st) {
    if (st.total > 0) {
      return {
        cls: 'badge badge-active',
        txt: st.open > 0
          ? `Active Flagship · ${st.open} open ${st.open === 1 ? 'run' : 'runs'}`
          : `Active Flagship · ${st.confirmed} confirmed`,
      };
    }
    if (tr.maturity === 'pilot_dry_run') {
      return { cls: 'badge badge-pilot', txt: tr.maturity_label || 'Pilot Dry-Run · Seeking Co-Lead' };
    }
    return { cls: 'badge badge-draft', txt: tr.maturity_label || 'Open Draft · Seeking Track Lead' };
  }

  function updateAllBadges() {
    state.tracks.forEach((tr) => {
      const st = trackStats(tr.id);
      const mb = maturityBadge(tr, st);
      $$(`[data-track-badge="${tr.id}"]`).forEach((el) => {
        el.textContent = mb.txt;
        el.className = mb.cls;
      });
    });
    const pulseJobs = $('#pulse-jobs');
    if (pulseJobs) {
      const n = Object.keys((state.board && state.board.jobs) || {}).length;
      pulseJobs.textContent = `${n} ${n === 1 ? 'job' : 'jobs'}`;
    }
    const pulseSync = $('#pulse-sync');
    if (pulseSync && state.liveSynced) {
      pulseSync.textContent = 'Live synced from GitHub board.json';
    }
  }

  /* ---------- Homepage 5-Track Selector ---------- */
  function renderHomeTrackDetail() {
    const detail = $('#home-track-detail');
    if (!detail || !state.tracks.length) return;
    const tr = getTrack(state.homeTrack);
    if (!tr) return;
    const st = trackStats(tr.id);
    const mb = maturityBadge(tr, st);
    $$('[data-home-track]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.homeTrack === tr.id));
    });
    const stEl = $('#hd-status');
    if (stEl) {
      stEl.textContent = mb.txt;
      stEl.className = mb.cls;
    }
    if ($('#hd-title')) $('#hd-title').textContent = tr.name;
    if ($('#hd-recipe')) {
      const dr = tr.dry_run ? ` · Dry-run: ${tr.dry_run.id}` : '';
      $('#hd-recipe').textContent = 'QE recipes: ' + (tr.recipes || ['property']).join(', ') + dr;
    }
    if ($('#hd-why')) $('#hd-why').textContent = tr.why_humanity || tr.tagline;
    if ($('#hd-qe')) $('#hd-qe').textContent = tr.what_qe_computes || '';
    if ($('#hd-obs')) $('#hd-obs').innerHTML = (tr.key_observables || []).map((k) => `<span>${esc(k)}</span>`).join('');
    if ($('#hd-caveat')) $('#hd-caveat').textContent = tr.honest_caveat || '';
    if ($('#hd-help')) $('#hd-help').textContent = tr.seeking_help || '';
    if ($('#hd-cli')) {
      $('#hd-cli').textContent = st.total > 0
        ? `rtlab-donate auto --track ${tr.id} --max-runs 3 --budget-units 0.5`
        : (tr.dry_run ? `python3 run_property.py ${tr.dry_run.spec_path} ./dryrun-out` : `rtlab-donate auto --track ${tr.id}`);
    }
    if ($('#hd-cli-label')) {
      $('#hd-cli-label').textContent = st.total > 0 ? 'CLI / Colab command:' : 'Calibration dry-run command:';
    }
    const tp = $('#hd-track-page');
    if (tp) {
      tp.href = `/tracks/${encodeURIComponent(tr.id)}/`;
      tp.textContent = `Inspect ${tr.short_name} Goals & Dry-Run`;
    }
    const fb = $('#hd-feedback');
    if (fb) {
      fb.href = feedbackFor(tr.id, 'review draft gates & dry-run');
      fb.textContent = st.total > 0 ? 'Critique Roadmap / Propose Job' : 'Review Gates / Co-Lead Track';
    }
    const dn = $('#hd-donate');
    if (dn) dn.href = `/donate/?track=${encodeURIComponent(tr.id)}`;
    const pr = $('#hd-propose');
    if (pr) pr.href = proposeFor(tr.id);
  }

  /* ---------- Job Board Rendering (/board/ and /tracks/<slug>/) ---------- */
  function formatTimeMeta(jobId) {
    const t = ((state.times && state.times.jobs) || {})[jobId];
    if (!t || !t.cpu || !t['cpu-highmem']) return '10–35 min on CPU (~0.05–0.15 units)';
    const hi = t['cpu-highmem'][0], lo = t.cpu[0];
    const hiU = (0.26 * ((hi + 3) / 60)).toFixed(2);
    const loU = (0.08 * ((lo + 3) / 60)).toFixed(2);
    return `~${hi} min High-RAM (~${hiU} u) · ~${lo} min standard CPU (~${loU} u)`;
  }

  function renderJobList(ul, trackFilter, statusFilter) {
    if (!ul) return;
    const jobs = (state.board && state.board.jobs) || {};
    const tm = (state.times && state.times.jobs) || {};
    const entries = Object.entries(jobs)
      .filter(([, j]) => {
        const jt = j.track || 'superconductors';
        if (trackFilter !== 'all' && jt !== trackFilter) return false;
        if (statusFilter === 'confirmed') return isConfirmed(j.state);
        if (statusFilter === 'needs') return !isConfirmed(j.state);
        return true;
      })
      .sort(([a, ja], [b, jb]) => {
        const oa = BOARD_ORDER[ja.state] ?? 9, ob = BOARD_ORDER[jb.state] ?? 9;
        if (oa !== ob) return oa - ob;
        const ta = (tm[a] && tm[a]['cpu-highmem'] && tm[a]['cpu-highmem'][0]) || 999;
        const tb = (tm[b] && tm[b]['cpu-highmem'] && tm[b]['cpu-highmem'][0]) || 999;
        return ta - tb || a.localeCompare(b);
      });

    if (!entries.length) {
      const tr = trackFilter !== 'all' ? getTrack(trackFilter) : null;
      const dr = tr && tr.dry_run ? tr.dry_run : null;
      const title = tr
        ? `${tr.name} has no active board jobs yet (${tr.maturity_label || 'Open Draft'})`
        : (statusFilter === 'confirmed' ? 'No jobs have two confirming independent runs yet' : 'No jobs match this filter');
      const desc = tr
        ? (dr
          ? `Calibration dry-run ${dr.id} (${dr.material}) is open for domain review and test timings before we promote jobs to the active board. ${tr.seeking_help || ''}`
          : 'The general Quantum ESPRESSO property runner (run_property.py) is ready. Help us define the kill gates or propose the first published benchmark.')
        : 'Be the second independent donor on any open job to move it to confirmed.';
      const drLink = tr && dr
        ? `<a class="btn btn-sm btn-primary" href="/tracks/${encodeURIComponent(tr.id)}/#dry-run">Inspect Calibration Dry-Run (${esc(dr.id)})</a>`
        : '';
      const fbLink = tr
        ? `<a class="btn btn-sm" href="${feedbackFor(tr.id, 'review draft gates & dry-run')}" target="_blank" rel="noopener">Review Draft Gates / Co-Lead Track</a>`
        : '';
      ul.innerHTML = `<li class="empty-box">`
        + `<h3>${esc(title)}</h3>`
        + `<p class="muted">${esc(desc)}</p>`
        + `<div class="action-row">`
        + drLink
        + fbLink
        + `<a class="btn btn-sm" href="${proposeFor(trackFilter !== 'all' ? trackFilter : 'clean-magnets')}" target="_blank" rel="noopener">Propose a Published Job</a>`
        + `<a class="btn btn-sm" href="/board/">View Active Superconductors Jobs</a>`
        + `</div></li>`;
      return;
    }

    ul.innerHTML = entries.map(([id, j]) => {
      const jt = j.track || 'superconductors';
      const tr = getTrack(jt);
      const st = j.state || 'open';
      const runs = Array.isArray(j.runs) ? j.runs : [];
      const done = isConfirmed(st);
      const badgeCls = done ? 'badge badge-active' : 'badge';
      const qHtml = esc(j.question || id)
        .replace(/MgB2/g, 'MgB<sub>2</sub>')
        .replace(/Li2BH6/g, 'Li<sub>2</sub>BH<sub>6</sub>');
      const donors = runs.length
        ? [...new Set(runs.map((r) => (r && r.donor) || 'anonymous'))].slice(0, 3).join(', ')
        : 'Waiting for first donor';
      const pickedCls = state.pickedJob === id ? ' is-picked' : '';
      return `<li class="job-card${pickedCls}" data-track="${esc(jt)}" data-state="${esc(st)}">`
        + `<div class="job-head">`
        + `<div class="filter-group"><span class="${badgeCls}">${esc(st)}</span><span class="badge">${esc(tr ? tr.short_name : jt)}</span></div>`
        + `<span class="job-id">${esc(id)}</span>`
        + `</div>`
        + `<p class="job-q">${qHtml}</p>`
        + `<p class="job-meta">Runs so far: ${runs.length} (${esc(donors)}) &middot; ${esc(formatTimeMeta(id))}</p>`
        + `<div class="job-foot">`
        + `<a class="btn btn-sm btn-primary" href="${colabNb(id)}" target="_blank" rel="noopener">Run in Colab</a>`
        + `<a class="btn btn-sm" href="${CFG.dropboxUrl}/?job=${encodeURIComponent(id)}" target="_blank" rel="noopener">Submit Result</a>`
        + `</div></li>`;
    }).join('');
  }

  function renderBoardPage() {
    const ul = $('#main-board-list');
    if (!ul) return;
    const jobs = (state.board && state.board.jobs) || {};
    const scoped = Object.values(jobs).filter((j) => state.boardTrack === 'all' || (j.track || 'superconductors') === state.boardTrack);
    const total = scoped.length;
    const confirmed = scoped.filter((j) => isConfirmed(j.state)).length;
    const needs = total - confirmed;

    if ($('#board-prog-text')) $('#board-prog-text').textContent = `${confirmed} of ${total} jobs confirmed`;
    if ($('#board-prog-fill')) $('#board-prog-fill').style.width = total ? `${Math.round((confirmed / total) * 100)}%` : '0%';
    $$('[data-board-track]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.boardTrack === state.boardTrack)));
    const stLabels = { all: `All (${total})`, needs: `Needs confirmation (${needs})`, confirmed: `Confirmed (${confirmed})` };
    $$('[data-board-status]').forEach((b) => {
      const k = b.dataset.boardStatus;
      if (stLabels[k]) b.textContent = stLabels[k];
      b.setAttribute('aria-pressed', String(k === state.boardStatus));
    });
    renderJobList(ul, state.boardTrack, state.boardStatus);
  }

  function renderTrackPageBoard() {
    const ul = $('#track-job-list');
    if (!ul) return;
    renderJobList(ul, ul.dataset.fixedTrack || 'superconductors', 'all');
  }

  /* ---------- /donate/ Estimator & Live CLI Generator ---------- */
  const PLAN_INFO = {
    pro: { units: 10, free: false, note: 'Google AI Pro bundles monthly Colab compute units that expire if unused. Donating 2–10 spare units uses a tiny slice of your allowance.' },
    ultra: { units: 35, free: false, note: 'Google AI Ultra includes a large monthly Colab unit pool. A modest cap can independently confirm dozens of open crystal calculations.' },
    colab: { units: 5, free: false, note: 'Colab Pro and pay-as-you-go balances work identically. Every run is CPU-only and auto-disconnects when done.' },
    free: { units: 0, free: true, note: 'No paid Google plan? Donate directly on any Linux, macOS, or Windows computer with Docker for $0.' },
  };

  function updateDonateUI() {
    const trackEl = $('#don-track');
    const unitsEl = $('#don-units');
    const floorEl = $('#don-floor');
    if (!trackEl || !unitsEl || !floorEl) return;

    const p = PLAN_INFO[state.plan] || PLAN_INFO.pro;
    $$('[data-plan]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.plan === state.plan)));
    if ($('#don-plan-note')) $('#don-plan-note').textContent = p.note;
    if ($('#don-colab-panel')) $('#don-colab-panel').hidden = p.free;
    if ($('#don-free-panel')) $('#don-free-panel').hidden = !p.free;

    const track = trackEl.value || 'all';
    const units = Math.max(0.5, Number(unitsEl.value) || 10);
    const floor = Math.max(10, Number(floorEl.value) || 15);
    const machine = ($('input[name="don-m"]:checked') || {}).value === 'cpu' ? 'cpu' : 'cpu-highmem';
    const rate = machine === 'cpu' ? 0.08 : 0.26;
    const avgMin = machine === 'cpu' ? 30 : 15;
    const perRun = rate * ((avgMin + 3) / 60);
    const effUnits = Math.min(units, 60);
    const runs = Math.max(1, Math.floor(effUnits / perRun));

    if ($('#don-units-out')) $('#don-units-out').textContent = `${units} ${units === 1 ? 'unit' : 'units'} / month`;
    if ($('#don-floor-out')) $('#don-floor-out').textContent = `${floor} units minimum`;
    if ($('#don-kpi-runs')) $('#don-kpi-runs').textContent = `~${runs.toLocaleString('en-US')}`;
    if ($('#don-kpi-cost')) $('#don-kpi-cost').textContent = `~${perRun.toFixed(2)} u`;
    if ($('#don-kpi-time')) $('#don-kpi-time').textContent = machine === 'cpu' ? '18–38 min' : '8–18 min';

    const tiles = $('#don-tiles');
    if (tiles) {
      const lit = Math.min(60, runs);
      let h = '';
      for (let i = 0; i < 60; i++) h += `<span class="tile${i < lit ? ' on' : ''}"></span>`;
      tiles.innerHTML = h;
    }
    if ($('#don-tile-label')) {
      $('#don-tile-label').textContent = runs > 60 ? `60+ crystal checks shown (~${runs} total)` : `${runs} crystal ${runs === 1 ? 'check' : 'checks'}`;
    }

    const rawName = (($('#don-name') || {}).value || '').replace(/[\r\n\t]/g, ' ').trim().slice(0, 40);
    const trackFlag = track !== 'all' ? ` --track ${track}` : '';
    const nameFlag = rawName ? ` --name '${rawName.replace(/'/g, "'\\''")}'` : '';
    const setupCmd = `rtlab-donate setup --monthly-units ${Math.round(units)} --floor ${Math.round(floor)} --machine ${machine}${trackFlag}${nameFlag}`;
    const runCmd = `rtlab-donate auto${trackFlag} --max-runs 3 --budget-units 0.5\nrtlab-donate timer`;
    const dockerCmd = track !== 'all'
      ? `docker build -t rtlab-runner https://github.com/${CFG.runsRepo}.git\ndocker run --rm -e RTLAB_TRACK=${track} -v "$PWD/out:/out" rtlab-runner auto`
      : `docker build -t rtlab-runner https://github.com/${CFG.runsRepo}.git\ndocker run --rm -v "$PWD/out:/out" rtlab-runner auto`;

    if ($('#cli-setup')) $('#cli-setup').textContent = setupCmd;
    if ($('#cli-run')) $('#cli-run').textContent = runCmd;
    if ($('#cli-docker')) $('#cli-docker').textContent = dockerCmd;
    if ($('#don-docker-inline')) $('#don-docker-inline').textContent = dockerCmd.replace('\n', ' && ');
    if ($('#cli-local')) $('#cli-local').textContent = `rtlab-donate auto${trackFlag} --local --submit`;
  }

  /* ---------- Data Hydration & Event Wiring ---------- */
  async function fetchJson(url) {
    try {
      const r = await fetch(url, { cache: 'no-store' });
      return r.ok ? await r.json() : null;
    } catch {
      return null;
    }
  }

  async function syncLiveBoard() {
    const btn = $('#board-sync-btn');
    if (btn) { btn.disabled = true; btn.textContent = 'Syncing...'; }
    try {
      const [b, t] = await Promise.all([fetchJson(CFG.liveBoardUrl), fetchJson(CFG.liveTimesUrl)]);
      if (b && b.jobs) {
        state.board = b;
        if (Array.isArray(b.tracks) && b.tracks.length && b.tracks[0] && b.tracks[0].seeking_help) {
          state.tracks = b.tracks;
        }
        if (t && t.jobs) state.times = t;
        state.liveSynced = true;
        const badge = $('#board-sync-badge');
        if (badge) {
          const d = new Date();
          badge.textContent = `Live from GitHub · ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
          badge.className = 'badge badge-active';
        }
        renderAll();
      }
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Sync live'; }
    }
  }

  function renderAll() {
    updateAllBadges();
    renderHomeTrackDetail();
    renderBoardPage();
    renderTrackPageBoard();
    updateDonateUI();
  }

  function wireEvents() {
    /* Update dropbox URLs from config */
    $$('[data-dropbox-link]').forEach((a) => { a.href = CFG.dropboxUrl; });

    /* Homepage track cards */
    $$('[data-home-track]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.homeTrack = btn.dataset.homeTrack;
        renderHomeTrackDetail();
      });
    });

    /* Board filters & picker */
    $$('[data-board-track]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.boardTrack = btn.dataset.boardTrack || 'all';
        renderBoardPage();
      });
    });
    $$('[data-board-status]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.boardStatus = btn.dataset.boardStatus || 'all';
        renderBoardPage();
      });
    });
    const syncBtn = $('#board-sync-btn');
    if (syncBtn) syncBtn.addEventListener('click', syncLiveBoard);

    const pickBtn = $('#board-pick-btn');
    if (pickBtn) {
      pickBtn.addEventListener('click', () => {
        const jobs = (state.board && state.board.jobs) || {};
        const scoped = Object.entries(jobs).filter(([, j]) => state.boardTrack === 'all' || (j.track || 'superconductors') === state.boardTrack);
        const open = scoped.filter(([, j]) => j.state === 'open');
        const need = scoped.filter(([, j]) => j.state === 'needs a second run' || j.state === 'disputed');
        const pool = open.length ? open : need;
        const box = $('#board-picked');
        if (!box) return;
        if (!pool.length) {
          box.innerHTML = `<div><strong>No open jobs in this track yet.</strong> Propose a published crystal job or switch to All tracks.</div>`
            + `<a class="btn btn-sm btn-primary" href="${proposeFor(state.boardTrack !== 'all' ? state.boardTrack : 'batteries')}" target="_blank" rel="noopener">Propose a Job</a>`;
          box.hidden = false;
          return;
        }
        const [jid, j] = pool[Math.floor(Math.random() * pool.length)];
        state.pickedJob = jid;
        if (state.boardStatus === 'confirmed') state.boardStatus = 'all';
        renderBoardPage();
        box.innerHTML = `<div><strong>Random pick (anti-stampede): <code>${esc(jid)}</code></strong><br><span class="small">${esc(j.question || '')} &middot; ${esc(formatTimeMeta(jid))}</span></div>`
          + `<a class="btn btn-sm btn-primary" href="${colabNb(jid)}" target="_blank" rel="noopener">Run ${esc(jid)} in Colab</a>`;
        box.hidden = false;
      });
    }

    /* Donate page controls & tabs */
    const urlTrack = new URLSearchParams(location.search).get('track');
    const donTrack = $('#don-track');
    if (donTrack && urlTrack && [...donTrack.options].some((o) => o.value === urlTrack)) {
      donTrack.value = urlTrack;
    }
    if (donTrack) donTrack.addEventListener('change', updateDonateUI);
    $$('[data-plan]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.plan = btn.dataset.plan;
        const p = PLAN_INFO[state.plan];
        if (p && !p.free && $('#don-units')) $('#don-units').value = String(p.units);
        updateDonateUI();
      });
    });
    ['don-units', 'don-floor', 'don-name'].forEach((id) => {
      const el = $('#' + id);
      if (el) el.addEventListener('input', updateDonateUI);
    });
    $$('input[name="don-m"]').forEach((r) => r.addEventListener('change', updateDonateUI));

    const tabs = $$('.tabs [role="tab"]');
    function activateTab(tab) {
      tabs.forEach((t) => {
        const on = t === tab;
        t.setAttribute('aria-selected', String(on));
        t.tabIndex = on ? 0 : -1;
        const panel = $('#' + t.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      });
    }
    tabs.forEach((t, idx) => {
      t.addEventListener('click', () => activateTab(t));
      t.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          const next = tabs[(idx + (e.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length];
          activateTab(next);
          next.focus();
        }
      });
    });

    /* Universal copy buttons */
    $$('[data-copy-target]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const el = $('#' + btn.dataset.copyTarget);
        if (!el) return;
        const text = el.textContent || '';
        try {
          await navigator.clipboard.writeText(text);
          const prev = btn.textContent;
          btn.textContent = 'Copied';
          setTimeout(() => { btn.textContent = prev; }, 1600);
        } catch {
          btn.textContent = 'Select & copy';
        }
      });
    });
  }

  async function boot() {
    wireEvents();
    const [tracksDoc, boardDoc, timesDoc] = await Promise.all([
      fetchJson('/data/tracks.json'),
      fetchJson('/data/board.json'),
      fetchJson('/data/times.json'),
    ]);
    if (tracksDoc && Array.isArray(tracksDoc.tracks)) state.tracks = tracksDoc.tracks;
    if (boardDoc && boardDoc.jobs) state.board = boardDoc;
    if (timesDoc && timesDoc.jobs) state.times = timesDoc;

    const urlTrack = new URLSearchParams(location.search).get('track');
    if (urlTrack && state.tracks.some((t) => t.id === urlTrack)) {
      state.homeTrack = urlTrack;
      state.boardTrack = urlTrack;
    }
    renderAll();

    const isLocal = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
    if (location.protocol !== 'file:' && !isLocal) {
      syncLiveBoard();
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true });
  else boot();
})();
