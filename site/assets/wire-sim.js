/* Interactive Copper vs. Superconductor wire visualizer for /tracks/superconductors/.
   Cobalt (#2231b4) is reserved strictly for the superconducting zero-resistance state. */
(function () {
  'use strict';

  const MODES = {
    room: {
      badge: 'Both wires lose energy as heat',
      badgeCls: 'badge badge-heat',
      superOn: false,
      hyp: false,
      label: 'Best ambient-pressure superconductor today (Hg-1223, limit 133 K)',
      loss: 'High resistive heat loss in both',
      lossCls: 'is-heat',
      cool: 'None (ordinary room air)',
      stat: 'Confirmed ambient record stops at −140 °C (133 K)',
      note: 'At ordinary room temperature (20 °C / 293 K), every confirmed ambient-pressure superconductor turns back into an ordinary resistive solid.',
    },
    ln2: {
      badge: 'Hg-1223 superconducts (liquid nitrogen)',
      badgeCls: 'badge badge-cobalt',
      superOn: true,
      hyp: false,
      label: 'Hg-1223 superconductor (measured up to 133 K at 1 bar)',
      loss: '0% resistive heat in Hg-1223',
      lossCls: 'is-cold',
      cool: 'Liquid-nitrogen cryostats (−196 °C)',
      stat: 'Real today, yet cryostats & brittle tapes limit grid scale',
      note: 'Cool Hg-1223 to −196 °C in liquid nitrogen and resistance vanishes — electrons pair up and glide without heating the wire.',
    },
    lhe: {
      badge: 'MRI coils & MgB₂ superconduct (liquid helium)',
      badgeCls: 'badge badge-cobalt',
      superOn: true,
      hyp: false,
      label: 'Hospital MRI magnets & MgB₂ (measured up to 39 K at 1 bar)',
      loss: '0% resistive heat in MRI coil',
      lossCls: 'is-cold',
      cool: 'Scarce liquid helium (−269 °C)',
      stat: 'Powers hospital MRIs today, keeping scanners large & costly',
      note: 'Hospital MRI magnets run near −269 °C in liquid helium — a major reason scanners cost millions and stay scarce worldwide.',
    },
    target: {
      badge: 'Hypothetical target (NOT FOUND)',
      badgeCls: 'badge badge-cobalt',
      superOn: true,
      hyp: true,
      label: 'Target: 293 K, normal air pressure (NOT YET FOUND)',
      loss: '0% resistive heat (target, unfound)',
      lossCls: 'is-cold',
      cool: 'None (ordinary room air, 1 bar)',
      stat: 'Not found — RT Lab tests published claims openly',
      note: 'No material is confirmed to do this at room temperature and 1 bar, and Gao et al. (2025) found strong evidence against conventional ambient-pressure routes. RT Lab tests published claims honestly in public.',
    },
  };

  function boot() {
    const cv = document.getElementById('wire-cv');
    if (!cv) return;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let mode = 'room';
    let raf = 0, lastTs = 0;

    const topE = Array.from({ length: 12 }, (_, i) => ({ x: i / 12, y: 0.25 + ((i * 37) % 50) / 100, ph: i * 1.1 }));
    const botE = Array.from({ length: 10 }, (_, i) => ({ x: i / 10, y: 0.25 + (i % 3) * 0.25, ph: i * 0.9 }));

    function syncReadout() {
      const m = MODES[mode];
      const b = document.getElementById('sim-badge');
      if (b) { b.textContent = m.badge; b.className = m.badgeCls; }
      const l = document.getElementById('sim-loss');
      if (l) { l.querySelector('strong').textContent = m.loss; l.className = 'sim-stat ' + m.lossCls; }
      const c = document.getElementById('sim-cooling');
      if (c) c.querySelector('strong').textContent = m.cool;
      const s = document.getElementById('sim-status');
      if (s) s.querySelector('strong').textContent = m.stat;
      const t = document.getElementById('sim-takeaway');
      if (t) t.textContent = m.note;
      document.querySelectorAll('[data-wire-mode]').forEach((btn) => {
        btn.setAttribute('aria-pressed', String(btn.dataset.wireMode === mode));
      });
    }

    function draw(tSec, dt) {
      const rect = cv.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) return;
      const dpr = Math.min(devicePixelRatio || 1, 2);
      const W = Math.round(rect.width * dpr), H = Math.round(rect.height * dpr);
      if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
      const g = cv.getContext('2d');
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      const w = rect.width, h = rect.height, pad = 14, ww = w - pad * 2, lh = Math.min(82, (h - 70) / 2);
      const m = MODES[mode];
      g.clearRect(0, 0, w, h);

      function lane(y0, title, isSuper, hyp, list) {
        g.fillStyle = isSuper ? '#2231b4' : '#141c13';
        g.font = '700 13px "Alegreya Sans", sans-serif';
        g.fillText(title, pad, y0 - 7);
        g.save();
        g.beginPath();
        g.roundRect(pad, y0, ww, lh, 10);
        g.fillStyle = isSuper ? 'rgba(34,49,180,0.10)' : 'rgba(181,69,29,0.10)';
        g.fill();
        g.strokeStyle = isSuper ? '#2231b4' : '#a9a693';
        g.lineWidth = isSuper ? 2 : 1.5;
        if (hyp) g.setLineDash([6, 4]);
        g.stroke();
        g.setLineDash([]);
        g.clip();

        const cols = Math.max(8, Math.floor(ww / 48));
        for (let r = 0; r < 3; r++) {
          for (let c = 0; c < cols; c++) {
            const bx = pad + ((c + 0.5) / cols) * ww;
            const by = y0 + ((r + 0.5) / 3) * lh;
            const j = isSuper ? 1 : 2.8;
            g.beginPath();
            g.arc(bx + Math.sin(tSec * 5 + c + r) * j, by + Math.cos(tSec * 4 + c) * j, 3.8, 0, Math.PI * 2);
            g.fillStyle = isSuper ? 'rgba(34,49,180,0.22)' : 'rgba(20,28,19,0.22)';
            g.fill();
          }
        }

        for (const e of list) {
          if (!reduced) {
            e.x += (isSuper ? 0.16 : 0.11) * dt;
            if (e.x > 1.04) e.x -= 1.08;
          }
          const ex = pad + e.x * ww;
          const ey = y0 + e.y * lh + (isSuper ? 0 : Math.sin(tSec * 8 + e.ph) * 6.5);
          if (isSuper) {
            g.strokeStyle = '#2231b4';
            g.lineWidth = 2;
            g.beginPath(); g.moveTo(ex - 6, ey); g.lineTo(ex + 6, ey); g.stroke();
            for (const off of [-6, 6]) {
              g.beginPath(); g.arc(ex + off, ey, 3.8, 0, Math.PI * 2); g.fillStyle = '#2231b4'; g.fill();
            }
          } else {
            g.beginPath(); g.arc(ex, ey, 4.2, 0, Math.PI * 2); g.fillStyle = '#b5451d'; g.fill();
          }
        }
        g.restore();
      }

      lane(26, 'Ordinary copper wire (always resistive)', false, false, topE);
      lane(26 + lh + 40, m.label, m.superOn, m.hyp, botE);
    }

    function tick(ts) {
      const dt = lastTs ? Math.min(0.05, (ts - lastTs) / 1000) : 0.016;
      lastTs = ts;
      draw(ts / 1000, dt);
      if (!reduced) raf = requestAnimationFrame(tick);
    }

    document.querySelectorAll('[data-wire-mode]').forEach((btn) => {
      btn.addEventListener('click', () => {
        mode = btn.dataset.wireMode;
        syncReadout();
        if (reduced) draw(1.2, 0);
      });
    });

    syncReadout();
    if (reduced) draw(1.2, 0);
    else raf = requestAnimationFrame(tick);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true });
  else boot();
})();
