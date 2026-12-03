#!/usr/bin/env python3
"""Generate a multi-day interactive HTML report viewer for CI analysis."""

import json
import os
from datetime import datetime

MAX_DAYS = 10


def save_daily_snapshot(analysis, data_dir, max_days=MAX_DAYS):
    """Save analysis JSON for today, update manifest, clean old data."""
    os.makedirs(data_dir, exist_ok=True)
    date = analysis.get("report_date", datetime.now().strftime("%Y-%m-%d"))

    with open(os.path.join(data_dir, f"{date}.json"), "w") as f:
        json.dump(analysis, f, default=str)

    manifest_path = os.path.join(data_dir, "manifest.json")
    manifest = {"dates": []}
    if os.path.exists(manifest_path):
        with open(manifest_path) as f:
            manifest = json.load(f)

    if date not in manifest["dates"]:
        manifest["dates"].append(date)
    manifest["dates"].sort(reverse=True)

    while len(manifest["dates"]) > max_days:
        old = manifest["dates"].pop()
        old_file = os.path.join(data_dir, f"{old}.json")
        if os.path.exists(old_file):
            os.remove(old_file)

    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    return os.path.join(data_dir, f"{date}.json")


def _viewer_css():
    return """
:root { color-scheme: dark; }
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:#0f0f1a; color:#e8e8f0; line-height:1.6; }
.container { max-width:1200px; margin:0 auto; padding:24px; }

/* Top bar */
.top-bar { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:28px; flex-wrap:wrap; gap:16px; }
.top-bar h1 { font-size:24px; font-weight:700; letter-spacing:-0.5px; margin-bottom:8px; }
.date-bar { display:flex; gap:6px; flex-wrap:wrap; }
.date-pill { padding:5px 14px; border-radius:16px; border:1px solid #2a2a4a; background:#1e1e36; color:#a0a0b8; font-size:12px; font-family:inherit; cursor:pointer; transition:all 0.15s; }
.date-pill:hover { background:#252545; color:#e8e8f0; }
.date-pill.active { background:#6c63ff; color:#fff; border-color:#6c63ff; }
.mode-tabs { display:flex; gap:4px; margin-bottom:8px; }
.mode-tab { padding:6px 16px; border-radius:6px; border:1px solid #2a2a4a; background:transparent; color:#a0a0b8; font-size:13px; font-family:inherit; cursor:pointer; transition:all 0.15s; }
.mode-tab:hover { background:#1e1e36; color:#e8e8f0; }
.mode-tab.active { background:#252545; color:#e8e8f0; border-color:#6c63ff; }
.print-btn { padding:6px 14px; border:1px solid #3a3a5a; border-radius:6px; background:#1e1e36; color:#a0a0b8; font-family:inherit; font-size:12px; cursor:pointer; transition:all 0.15s; }
.print-btn:hover { background:#252545; color:#e8e8f0; }

/* Cards */
.summary-cards { display:grid; grid-template-columns:repeat(5,1fr); gap:14px; margin-bottom:28px; }
.card { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:16px; }
.card-value { font-size:24px; font-weight:700; line-height:1.2; }
.card-label { font-size:11px; color:#6a6a88; text-transform:uppercase; letter-spacing:0.4px; margin-top:4px; }
.card-delta { font-size:11px; margin-top:2px; }

/* Tables */
table { width:100%; border-collapse:collapse; font-size:13px; }
th { background:#16213e; padding:9px 12px; text-align:left; font-weight:600; color:#a0a0b8; font-size:11px; text-transform:uppercase; letter-spacing:0.5px; border-bottom:1px solid #2a2a4a; white-space:nowrap; }
td { padding:9px 12px; border-bottom:1px solid #1a1a2e; vertical-align:middle; }
tr:hover td { background:#1a1a30; }
.table-wrap { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; overflow-x:auto; margin-bottom:20px; }
.bar-bg { display:inline-block; width:60px; height:6px; background:#2a2a4a; border-radius:3px; overflow:hidden; vertical-align:middle; margin-right:8px; }
.bar-fill { display:block; height:100%; border-radius:3px; }

/* Patterns */
.pattern-card { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:16px; margin-bottom:12px; }
.pattern-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; flex-wrap:wrap; gap:8px; }
.pattern-name { font-size:14px; font-weight:600; }
.severity-badge { padding:2px 10px; border-radius:10px; font-size:11px; font-weight:700; text-transform:uppercase; }
.cross-badge { padding:2px 10px; border-radius:10px; font-size:10px; font-weight:600; background:rgba(108,99,255,0.15); color:#6c63ff; border:1px solid rgba(108,99,255,0.3); }
.pattern-row { display:flex; gap:20px; margin-bottom:6px; font-size:13px; color:#a0a0b8; flex-wrap:wrap; }
.pattern-detail { margin-top:8px; padding:8px 12px; border-radius:6px; font-size:13px; }
.cause-box { background:rgba(255,179,71,0.08); border-left:3px solid #ffb347; color:#ffb347; }
.fix-box { background:rgba(0,196,140,0.08); border-left:3px solid #00c48c; color:#00c48c; }
.chip { display:inline-block; padding:2px 8px; border-radius:10px; font-size:11px; background:rgba(108,99,255,0.1); color:#6c63ff; border:1px solid rgba(108,99,255,0.2); margin:2px; }
.chip-alt { display:inline-block; padding:2px 8px; border-radius:10px; font-size:11px; background:#252545; color:#a0a0b8; border:1px solid #3a3a5a; margin:2px; }

/* Charts */
.chart-container { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:18px; margin-bottom:20px; }
.chart-wrap { position:relative; height:280px; }
.charts-row { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:20px; }

/* Trends cards */
.trend-section { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin-bottom:20px; }
.trend-card { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:14px; }
.trend-card h3 { font-size:12px; font-weight:600; color:#a0a0b8; text-transform:uppercase; margin-bottom:8px; }
.trend-item { font-size:13px; padding:3px 0; }

/* Section headers */
.sh { font-size:17px; font-weight:600; color:#e8e8f0; margin:32px 0 14px; padding-bottom:8px; border-bottom:1px solid #2a2a4a; }

/* Health badge */
.health-badge { display:inline-flex; align-items:center; gap:8px; padding:5px 14px; border-radius:16px; font-size:13px; font-weight:600; }

/* Compare */
.compare-header { display:flex; gap:16px; align-items:center; flex-wrap:wrap; margin-bottom:24px; padding:16px; background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; }
.compare-select { padding:6px 12px; border-radius:6px; border:1px solid #3a3a5a; background:#252545; color:#e8e8f0; font-family:inherit; font-size:13px; }
.delta-pos { color:#00c48c; }
.delta-neg { color:#ff6b6b; }

/* Job trends */
.search-box { width:100%; padding:10px 14px; border-radius:8px; border:1px solid #2a2a4a; background:#1e1e36; color:#e8e8f0; font-family:inherit; font-size:14px; margin-bottom:12px; }
.search-box:focus { outline:none; border-color:#6c63ff; }
.job-list { max-height:300px; overflow-y:auto; background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; margin-bottom:20px; }
.job-item { padding:8px 14px; cursor:pointer; display:flex; justify-content:space-between; align-items:center; font-size:13px; border-bottom:1px solid #1a1a2e; }
.job-item:hover { background:#252545; }
.job-item.selected { background:rgba(108,99,255,0.15); border-color:rgba(108,99,255,0.3); }
.job-item .name { color:#e8e8f0; word-break:break-all; }
.job-item .meta { color:#6a6a88; font-size:11px; white-space:nowrap; margin-left:12px; }
.ver-filters { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px; }
.ver-filter { display:flex; align-items:center; gap:4px; }
.ver-filter input { accent-color:#6c63ff; }
.ver-filter label { font-size:12px; color:#a0a0b8; cursor:pointer; }

/* AI box */
.ai-box { background:#1e1e36; border:1px solid #6c63ff; border-radius:8px; padding:18px; margin-bottom:20px; white-space:pre-wrap; font-size:13px; color:#a0a0b8; line-height:1.7; }

/* Footer */
.footer { text-align:center; padding:20px 0; color:#6a6a88; font-size:12px; border-top:1px solid #2a2a4a; margin-top:32px; }
.footer a { color:#6c63ff; text-decoration:none; }

/* Details/Drilldown */
details summary { cursor:pointer; color:#6c63ff; font-size:13px; font-weight:500; }
details summary:hover { text-decoration:underline; }

/* Loading */
.loading { text-align:center; padding:60px; color:#6a6a88; font-size:14px; }
.empty-msg { color:#6a6a88; font-size:13px; }

@media print {
  body { background:#fff !important; color:#1a1a1a !important; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
  .container { max-width:100%; padding:12px; }
  .print-btn, .mode-tabs, .date-bar { display:none !important; }
  .card, .table-wrap, .pattern-card, .chart-container, .trend-card, .ai-box, .compare-header { background:#f8f8f8 !important; border-color:#ddd !important; }
  th { background:#eee !important; color:#333 !important; }
  td { border-color:#eee !important; color:#1a1a1a !important; }
  h1, h2, .sh, .card-value, .pattern-name { color:#1a1a1a !important; }
  .card-label, .pattern-row, .footer { color:#666 !important; }
}
@media (max-width:900px) {
  .summary-cards { grid-template-columns:repeat(2,1fr); }
  .charts-row { grid-template-columns:1fr; }
  .trend-section { grid-template-columns:1fr; }
}
@media (max-width:600px) {
  .summary-cards { grid-template-columns:1fr; }
  .top-bar { flex-direction:column; }
}
"""


def _viewer_js():
    return r"""
const App = {
  manifest: null,
  cache: {},
  currentDate: null,
  compareDate: null,
  mode: 'report',
  charts: {},
  trendJob: null,
  embedded: new URLSearchParams(window.location.search).has('embedded'),

  async init() {
    try {
      const r = await fetch('data/manifest.json');
      if (!r.ok) throw new Error('No data yet');
      this.manifest = await r.json();
      if (!this.manifest.dates || !this.manifest.dates.length) {
        document.getElementById('app').innerHTML = '<div class="loading">No data available. Run the agent to fetch data.</div>';
        return;
      }
      this.currentDate = this.manifest.dates[0];
      await this.render();
    } catch (e) {
      document.getElementById('app').innerHTML = '<div class="loading">No report data found. Run: python scripts/agent.py run --skip-fetch --save-report --print-summary</div>';
    }
  },

  async loadData(d) {
    if (!this.cache[d]) {
      const r = await fetch('data/' + d + '.json');
      if (!r.ok) throw new Error('Failed to load ' + d);
      this.cache[d] = await r.json();
    }
    return this.cache[d];
  },

  destroyCharts() { Object.values(this.charts).forEach(c => c.destroy()); this.charts = {}; },

  async render() {
    this.destroyCharts();
    const app = document.getElementById('app');
    app.innerHTML = this.renderTopBar() + '<div id="content"><div class="loading">Loading...</div></div>';
    this.bindTopBar();
    try {
      if (this.mode === 'report') {
        const d = await this.loadData(this.currentDate);
        document.getElementById('content').innerHTML = this.renderReport(d);
        requestAnimationFrame(() => this.initReportCharts(d));
      } else if (this.mode === 'compare') {
        await this.doCompare();
      } else if (this.mode === 'trends') {
        await this.doTrends();
      }
    } catch (e) {
      document.getElementById('content').innerHTML = '<div class="loading">Error: ' + this.esc(e.message) + '</div>';
    }
  },

  /* ---- helpers ---- */
  esc(s) { return s == null ? '' : String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); },
  fmt(n) { if (typeof n !== 'number') n = Number(n) || 0; return Number.isInteger(n) ? n.toLocaleString() : n.toLocaleString(undefined, {maximumFractionDigits:1}); },
  rateColor(r) { return r >= 90 ? '#00c48c' : r >= 70 ? '#ffb347' : '#ff6b6b'; },
  healthColor(s) { return ({healthy:'#00c48c',warning:'#ffb347',critical:'#ff6b6b'})[s] || '#636e88'; },
  sevColor(s) { return ({high:'#ff6b6b',medium:'#ffb347',low:'#636e88'})[s] || '#636e88'; },
  hexRgb(h) { h = h.replace('#',''); return [parseInt(h.substr(0,2),16),parseInt(h.substr(2,2),16),parseInt(h.substr(4,2),16)].join(','); },
  fmtDate(d) { const dt = new Date(d+'T12:00:00'); return dt.toLocaleDateString('en-US',{month:'short',day:'numeric'}); },
  fmtDateLong(d) { const dt = new Date(d+'T12:00:00'); return dt.toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'}); },
  trendArrow(trend, change) {
    let a, c;
    if (trend==='improving') { a='&#9650;'; c='#00c48c'; }
    else if (trend==='degrading') { a='&#9660;'; c='#ff6b6b'; }
    else { a='&mdash;'; c='#636e88'; }
    if (change != null && Math.abs(change) > 0.01) { const s = change >= 0 ? '+' : ''; return '<span style="color:'+c+'">'+a+' '+s+change.toFixed(1)+'%</span>'; }
    return '<span style="color:'+c+'">'+a+' stable</span>';
  },
  delta(a, b, invert) {
    const d = b - a;
    if (Math.abs(d) < 0.05) return '<span style="color:#636e88">&mdash;</span>';
    const good = invert ? d < 0 : d > 0;
    const s = d > 0 ? '+' : '';
    return '<span class="'+(good?'delta-pos':'delta-neg')+'">'+s+d.toFixed(1)+'</span>';
  },

  /* ---- top bar ---- */
  renderTopBar() {
    const pills = this.manifest.dates.map(d =>
      '<button class="date-pill'+(d===this.currentDate?' active':'')+'" data-date="'+d+'">'+this.fmtDate(d)+'</button>'
    ).join('');
    const modes = [{k:'report',l:'Daily Report'},{k:'compare',l:'Compare'},{k:'trends',l:'Job Trends'}];
    const tabs = modes.map(m =>
      '<button class="mode-tab'+(m.k===this.mode?' active':'')+'" data-mode="'+m.k+'">'+m.l+'</button>'
    ).join('');
    const title = this.embedded ? '' : '<h1>OpenShift CI Reports</h1>';
    return '<div class="top-bar"'+(this.embedded?' style="margin-top:0;padding-top:0"':'')+'><div>'+title+'<div class="date-bar">'+pills+'</div></div>' +
      '<div style="display:flex;flex-direction:column;align-items:flex-end;gap:8px"><div class="mode-tabs">'+tabs+'</div>' +
      '<button class="print-btn" onclick="window.print()">Print / PDF</button></div></div>';
  },

  bindTopBar() {
    document.querySelectorAll('.date-pill').forEach(b => b.addEventListener('click', () => { this.currentDate = b.dataset.date; this.render(); }));
    document.querySelectorAll('.mode-tab').forEach(b => b.addEventListener('click', () => { this.mode = b.dataset.mode; this.compareDate = null; this.trendJob = null; this.render(); }));
  },

  /* ---- REPORT MODE ---- */
  renderReport(d) {
    return [
      this.rHeader(d), this.rAlerts(d), this.rCards(d), this.rTierFilter(d),
      this.rVersionTable(d),
      '<div class="chart-container"><div class="chart-wrap"><canvas id="versionChart"></canvas></div></div>',
      this.rNewlyFailing(d), this.rRecovering(d), this.rFlakyJobs(d), this.rPatterns(d),
      this.rCrossVersion(d), this.rClusters(d), this.rCost(d),
      '<div id="costChartWrap"></div>',
      this.rTrendCards(d), this.rAi(d), this.rFooter(d)
    ].join('');
  },

  rHeader(d) {
    const h = d.overall_health || {};
    const c = this.healthColor(h.status);
    const rgb = this.hexRgb(c);
    const label = (h.status||'unknown').toUpperCase();
    let upd = d.data_last_updated || '';
    try { upd = new Date(upd).toUTCString(); } catch(e){}
    return '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;flex-wrap:wrap;gap:12px">' +
      '<div style="font-size:12px;color:#6a6a88">Data updated: '+this.esc(upd)+'</div>' +
      '<span class="health-badge" style="background:rgba('+rgb+',0.12);color:'+c+';border:1px solid '+c+'">' +
      '<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:'+c+'"></span> '+label+'</span></div>';
  },

  rAlerts(d) {
    const jbv = d.jobs_by_version || {};
    const critical = [], warning = [];
    for (const [ver, jobs] of Object.entries(jbv)) {
      for (const j of jobs) {
        if (j.tier !== 'blocking' && j.tier !== 'informing') continue;
        if (j.p < 50 && j.r >= 3) critical.push({...j, version: ver});
        else if (j.p < 70 && j.r >= 3) warning.push({...j, version: ver});
      }
    }
    if (!critical.length && !warning.length) return '';
    critical.sort((a,b) => a.p - b.p);
    warning.sort((a,b) => a.p - b.p);
    let html = '<div style="background:rgba(255,107,107,0.08);border:1px solid #ff6b6b40;border-radius:8px;padding:16px;margin-bottom:20px">';
    html += '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px"><span style="font-size:18px">&#9888;</span><strong style="color:#ff6b6b">Alert: Release-Gating Jobs Below Threshold</strong></div>';
    if (critical.length) {
      html += '<div style="font-size:13px;color:#ff6b6b;margin-bottom:6px">Critical (&lt;50% pass rate): '+critical.length+' jobs</div>';
      html += '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px">';
      critical.slice(0,5).forEach(j => { html += '<span class="chip" style="background:#ff6b6b20;color:#ff6b6b;border-color:#ff6b6b40">'+this.esc(j.n)+' ('+j.version+') '+j.p+'%</span>'; });
      if (critical.length > 5) html += '<span style="color:#6a6a88;font-size:12px">+' + (critical.length-5) + ' more</span>';
      html += '</div>';
    }
    if (warning.length) {
      html += '<div style="font-size:13px;color:#ffb347;margin-bottom:6px">Warning (&lt;70% pass rate): '+warning.length+' jobs</div>';
      html += '<div style="display:flex;flex-wrap:wrap;gap:6px">';
      warning.slice(0,5).forEach(j => { html += '<span class="chip" style="background:#ffb34720;color:#ffb347;border-color:#ffb34740">'+this.esc(j.n)+' ('+j.version+') '+j.p+'%</span>'; });
      if (warning.length > 5) html += '<span style="color:#6a6a88;font-size:12px">+' + (warning.length-5) + ' more</span>';
      html += '</div>';
    }
    html += '</div>';
    return html;
  },

  rTierFilter(d) {
    const jbv = d.jobs_by_version || {};
    const tiers = new Map();
    for (const jobs of Object.values(jbv)) {
      for (const j of jobs) { tiers.set(j.tier || 'unknown', (tiers.get(j.tier || 'unknown') || 0) + 1); }
    }
    const order = ['blocking','informing','candidate','standard','hidden','other'];
    const sorted = [...tiers.entries()].sort((a,b) => {
      const ia = order.indexOf(a[0]), ib = order.indexOf(b[0]);
      return (ia===-1?99:ia) - (ib===-1?99:ib);
    });
    const btns = sorted.map(([t,c]) =>
      '<button class="tier-btn chip" data-tier="'+t+'" style="cursor:pointer">'+t+' ('+c+')</button>'
    ).join('');
    return '<div style="margin-bottom:16px"><span style="font-size:12px;color:#6a6a88;margin-right:8px">Filter by tier:</span>' +
      '<button class="tier-btn chip active" data-tier="all" style="cursor:pointer;background:#6c63ff30;color:#6c63ff;border-color:#6c63ff">All</button> ' + btns + '</div>';
  },

  rCards(d) {
    const h = d.overall_health||{}, cost = d.cost_estimate||{};
    const r = h.avg_pass_rate||0;
    const items = [
      [this.fmt(h.total_jobs||0),'Total Jobs','#6c63ff'],
      [r.toFixed(1)+'%','Avg Pass Rate',this.rateColor(r)],
      [this.fmt(h.total_failing||0),'Failing Jobs','#ff6b6b'],
      [this.fmt(h.total_infra_failures||0),'Infra Failures','#ff9f43'],
      ['$'+this.fmt(cost.estimated_wasted_cost_usd||0),'Recovery Opportunity','#ffb347']
    ];
    return '<h2 class="sh">Executive Summary</h2><div class="summary-cards">' +
      items.map(([v,l,c]) => '<div class="card"><div class="card-value" style="color:'+c+'">'+v+'</div><div class="card-label">'+l+'</div></div>').join('') + '</div>';
  },

  rVersionTable(d) {
    const vs = d.version_summary || [];
    if (!vs.length) return '';
    const rows = vs.map(v => {
      const rc = this.rateColor(v.pass_rate||0);
      return '<tr><td><strong>'+this.esc(v.version)+'</strong></td><td>'+v.total_jobs+'</td>' +
        '<td><span class="bar-bg"><span class="bar-fill" style="width:'+(v.pass_rate||0)+'%;background:'+rc+'"></span></span> '+(v.pass_rate||0).toFixed(1)+'%</td>' +
        '<td>'+(v.total_jobs-(v.failing_jobs||0)-(v.infra_failures||0))+'</td><td style="color:#ff6b6b">'+(v.failing_jobs||0)+'</td><td>'+(v.infra_failures||0)+'</td>' +
        '<td>'+this.trendArrow(v.trend, v.week_change)+'</td></tr>';
    }).join('');
    return '<h2 class="sh">Version Summary</h2><div class="table-wrap"><table>' +
      '<thead><tr><th>Version</th><th>Total</th><th>Pass Rate</th><th>Passing</th><th>Failing</th><th>Infra</th><th>Trend</th></tr></thead>' +
      '<tbody>'+rows+'</tbody></table></div>';
  },

  _jobMeta(d, version, briefName) {
    const jbv = d.jobs_by_version || {};
    const jobs = jbv[version] || [];
    return jobs.find(j => j.n === briefName) || {};
  },

  _tierBadge(tier) {
    if (!tier || tier === 'unknown') return '';
    const colors = {blocking:'#ff6b6b',informing:'#ffb347',candidate:'#636e88',standard:'#636e88'};
    const c = colors[tier] || '#636e88';
    return '<span style="font-size:10px;padding:1px 6px;border-radius:8px;background:'+c+'20;color:'+c+';border:1px solid '+c+'30">'+tier+'</span>';
  },

  _bugsBadge(bugs) {
    if (!bugs) return '';
    return '<span style="font-size:10px;padding:1px 6px;border-radius:8px;background:#ff6b6b20;color:#ff6b6b;border:1px solid #ff6b6b30">'+bugs+' bug'+(bugs>1?'s':'')+'</span>';
  },

  _tgLink(url) {
    if (!url) return '';
    return '<a href="'+this.esc(url)+'" target="_blank" rel="noopener" style="color:#6c63ff;text-decoration:none;font-size:11px">TestGrid</a>';
  },

  rNewlyFailing(d) {
    const jobs = d.newly_failing_jobs || [];
    if (!jobs.length) return '<h2 class="sh">Newly Failing Jobs</h2><p class="empty-msg">No newly failing jobs detected.</p>';
    const rows = jobs.map(j => {
      const meta = this._jobMeta(d, j.version, j.brief_name);
      return '<tr style="background:rgba(255,107,107,0.05)" data-job-tier="'+(meta.tier||'unknown')+'"><td>'+this.esc(j.version)+'</td>' +
        '<td>'+this.esc(j.brief_name)+'</td><td><span class="chip-alt">'+(meta.c||'—')+'</span></td>' +
        '<td>'+(j.previous_pass_percentage||0).toFixed(1)+'%</td><td style="color:#ff6b6b;font-weight:600">'+(j.current_pass_percentage||0).toFixed(1)+'%</td>' +
        '<td style="color:#ff6b6b;font-weight:600">-'+Math.abs(j.drop||(j.previous_pass_percentage-j.current_pass_percentage)).toFixed(1)+'%</td>' +
        '<td>'+this._tierBadge(meta.tier)+'</td><td>'+this._bugsBadge(meta.bugs)+'</td><td>'+this._tgLink(meta.tg)+'</td></tr>';
    }).join('');
    return '<h2 class="sh">Newly Failing Jobs ('+jobs.length+')</h2><div class="table-wrap"><table>' +
      '<thead><tr><th>Version</th><th>Job</th><th>Component</th><th>Prev</th><th>Current</th><th>Drop</th><th>Tier</th><th>Bugs</th><th>Links</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  },

  rRecovering(d) {
    const jobs = d.recovering_jobs || [];
    if (!jobs.length) return '<h2 class="sh">Recovering Jobs</h2><p class="empty-msg">No recovering jobs detected.</p>';
    const rows = jobs.map(j => {
      const meta = this._jobMeta(d, j.version, j.brief_name);
      return '<tr style="background:rgba(0,196,140,0.05)" data-job-tier="'+(meta.tier||'unknown')+'"><td>'+this.esc(j.version)+'</td>' +
        '<td>'+this.esc(j.brief_name)+'</td><td><span class="chip-alt">'+(meta.c||'—')+'</span></td>' +
        '<td>'+(j.previous_pass_percentage||0).toFixed(1)+'%</td><td style="color:#00c48c;font-weight:600">'+(j.current_pass_percentage||0).toFixed(1)+'%</td>' +
        '<td style="color:#00c48c;font-weight:600">+'+(j.improvement||Math.abs(j.current_pass_percentage-j.previous_pass_percentage)).toFixed(1)+'%</td>' +
        '<td>'+this._tierBadge(meta.tier)+'</td><td>'+this._bugsBadge(meta.bugs)+'</td><td>'+this._tgLink(meta.tg)+'</td></tr>';
    }).join('');
    return '<h2 class="sh">Recovering Jobs ('+jobs.length+')</h2><div class="table-wrap"><table>' +
      '<thead><tr><th>Version</th><th>Job</th><th>Component</th><th>Prev</th><th>Current</th><th>Improvement</th><th>Tier</th><th>Bugs</th><th>Links</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  },

  rFlakyJobs(d) {
    const jobs = d.flaky_jobs || [];
    if (!jobs.length) return '<h2 class="sh">Flaky Jobs</h2><p class="empty-msg">No flaky jobs detected.</p>';
    const rows = jobs.map(j => {
      const score = j.flakiness_score || 0;
      const scoreColor = score >= 80 ? '#ff6b6b' : score >= 50 ? '#ffb347' : '#636e88';
      return '<tr data-job-tier="'+(j.tier||'unknown')+'"><td>'+this.esc(j.version)+'</td>' +
        '<td>'+this.esc(j.brief_name)+'</td><td><span class="chip-alt">'+(j.component||'—')+'</span></td>' +
        '<td>'+(j.current_pass_percentage||0).toFixed(1)+'%</td><td>'+(j.previous_pass_percentage||0).toFixed(1)+'%</td>' +
        '<td>'+(j.current_runs||0)+'</td>' +
        '<td style="color:'+scoreColor+';font-weight:600">'+score.toFixed(0)+'</td>' +
        '<td>'+this._tierBadge(j.tier)+'</td><td>'+this._bugsBadge(j.open_bugs)+'</td><td>'+this._tgLink(j.test_grid_url)+'</td></tr>';
    }).join('');
    return '<h2 class="sh">Flaky Jobs ('+jobs.length+')</h2>' +
      '<p style="color:#6a6a88;font-size:13px;margin-bottom:12px">Jobs with pass rate between 20-80% (&#8805;5 runs). Flakiness score: 100 = most unpredictable (50% pass rate).</p>' +
      '<div class="table-wrap"><table>' +
      '<thead><tr><th>Version</th><th>Job</th><th>Component</th><th>Current</th><th>Previous</th><th>Runs</th><th>Flakiness</th><th>Tier</th><th>Bugs</th><th>Links</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  },

  rPatterns(d) {
    const pats = d.failure_patterns || [];
    if (!pats.length) return '<h2 class="sh">Failure Patterns</h2><p class="empty-msg">No failure patterns detected.</p>';
    const cards = pats.map((p, i) => {
      const sc = this.sevColor(p.severity);
      const rgb = this.hexRgb(sc);
      const cross = p.is_cross_version ? ' <span class="cross-badge">CROSS-VERSION</span>' : '';
      const vers = (p.affected_versions||[]).map(v => '<span class="chip">'+v+'</span>').join('');
      const plats = (p.affected_platforms||[]).map(pl => '<span class="chip-alt">'+this.esc(pl)+'</span>').join('');

      let testsHtml = '';
      const mt = p.matching_tests || [];
      if (mt.length) {
        const items = mt.slice(0,20).map(t => '<li style="padding:3px 0;border-bottom:1px solid #2a2a4a;font-size:12px;color:#a0a0b8;word-break:break-all">'+this.esc(t)+'</li>').join('');
        const more = mt.length > 20 ? '<li style="padding:3px 0;font-size:12px;color:#6a6a88">...and '+(mt.length-20)+' more</li>' : '';
        testsHtml = '<details style="margin-top:10px"><summary>Matching test names ('+mt.length+')</summary><ul style="list-style:none;padding:8px 0 0 0;margin:0">'+items+more+'</ul></details>';
      }

      let runsHtml = '';
      const runs = p.affected_runs || [];
      if (runs.length) {
        const rr = runs.slice(0,30).map(r => {
          const link = r.url ? '<a href="'+this.esc(r.url)+'" target="_blank" rel="noopener" style="color:#6c63ff;text-decoration:none">View Logs</a>' : '&mdash;';
          const infra = r.infrastructure_failure ? '<span style="color:#ff9f43;margin-left:4px;font-weight:600">INFRA</span>' : '';
          return '<tr><td style="color:#a0a0b8;white-space:nowrap">'+this.esc((r.timestamp||'').substring(0,16).replace('T',' '))+'</td>' +
            '<td>'+this.esc(r.version)+'</td><td style="max-width:220px;white-space:normal;word-break:break-all">'+this.esc(r.brief_name||r.job)+'</td>' +
            '<td>'+this.esc(r.cluster)+'</td><td style="color:#ff6b6b">'+(r.test_failures||0)+infra+'</td>' +
            '<td style="max-width:260px;white-space:normal;word-break:break-all;font-size:11px;color:#6a6a88">'+this.esc(r.matched_test)+'</td><td>'+link+'</td></tr>';
        }).join('');
        const moreR = runs.length >= 30 ? '<tr><td colspan="7" style="color:#6a6a88;text-align:center;padding:8px">...showing 30 of '+runs.length+'+ runs</td></tr>' : '';
        runsHtml = '<details style="margin-top:10px"><summary>Affected runs ('+Math.min(runs.length,30)+' shown)</summary>' +
          '<div class="table-wrap" style="margin-top:8px"><table style="font-size:12px"><thead><tr><th>Time</th><th>Ver</th><th>Job</th><th>Cluster</th><th>Failures</th><th>Matched Test</th><th>Logs</th></tr></thead>' +
          '<tbody>'+rr+moreR+'</tbody></table></div></details>';
      }

      return '<div class="pattern-card"><div class="pattern-header"><span class="pattern-name">'+(i+1)+'. '+this.esc(p.pattern_name)+'</span>' +
        '<span><span class="severity-badge" style="background:rgba('+rgb+',0.15);color:'+sc+'">'+(p.severity||'medium').toUpperCase()+'</span>'+cross+'</span></div>' +
        '<div class="pattern-row"><span>'+this.fmt(p.total_occurrences||0)+' occurrences</span><span>'+this.fmt(p.affected_jobs_count||0)+' affected jobs</span></div>' +
        '<div style="margin:8px 0">Versions: '+vers+'</div>' +
        (plats ? '<div style="margin:4px 0">Platforms: '+plats+'</div>' : '') +
        '<div class="pattern-detail cause-box">Likely cause: '+this.esc(p.likely_cause)+'</div>' +
        '<div class="pattern-detail fix-box" style="margin-top:6px">Suggested fix: '+this.esc(p.suggested_fix)+'</div>' +
        testsHtml + runsHtml + '</div>';
    }).join('');
    return '<h2 class="sh">Failure Patterns ('+pats.length+')</h2>' + cards;
  },

  rCrossVersion(d) {
    const issues = d.cross_version_issues || [];
    if (!issues.length) return '<h2 class="sh">Cross-Version Issues</h2><p class="empty-msg">No cross-version issues detected.</p>';
    const rows = issues.map(c =>
      '<tr><td style="max-width:280px;white-space:normal;word-break:break-all">'+this.esc(c.pattern)+'</td>' +
      '<td>'+this.esc((c.versions_affected||[]).join(', '))+'</td><td>'+this.fmt(c.total_occurrences||0)+'</td>' +
      '<td style="color:#a0a0b8;white-space:normal">'+this.esc(c.assessment)+'</td></tr>'
    ).join('');
    return '<h2 class="sh">Cross-Version Issues ('+issues.length+')</h2>' +
      '<p style="color:#6a6a88;font-size:13px;margin-bottom:12px">Issues across 3+ versions &mdash; likely infrastructure or test framework problems.</p>' +
      '<div class="table-wrap"><table><thead><tr><th>Pattern</th><th>Versions</th><th>Occurrences</th><th>Assessment</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  },

  rClusters(d) {
    const cl = d.cluster_health || [];
    if (!cl.length) return '<h2 class="sh">Cluster Health</h2><p class="empty-msg">No cluster data available.</p>';
    const mx = Math.max(...cl.map(c => c.total_failures || 0)) || 1;
    const rows = cl.map(c => {
      const int = Math.min((c.total_failures||0) / mx, 1);
      return '<tr style="background:rgba(255,107,107,'+(int*0.12).toFixed(2)+')"><td><strong>'+this.esc(c.cluster)+'</strong></td>' +
        '<td>'+this.fmt(c.total_failures||0)+'</td><td>'+(c.pct_of_all_failures||0).toFixed(1)+'%</td>' +
        '<td>'+this.esc((c.versions_affected||[]).join(', '))+'</td></tr>';
    }).join('');
    return '<h2 class="sh">Cluster Health ('+cl.length+')</h2><div class="table-wrap"><table>' +
      '<thead><tr><th>Cluster</th><th>Failures</th><th>% of Total</th><th>Versions</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  },

  rCost(d) {
    const cost = d.cost_estimate;
    if (!cost) return '<h2 class="sh">Cost Estimate</h2><p class="empty-msg">No cost data.</p>';
    const bv = cost.by_version || [];
    const vRows = bv.map(v =>
      '<tr><td><strong>'+this.esc(v.version)+'</strong></td><td>'+this.fmt(v.failed_hours||0)+'h</td><td>$'+this.fmt(v.estimated_cost||0)+'</td></tr>'
    ).join('');
    const tj = (cost.top_costly_jobs||[]).slice(0,10);
    const jRows = tj.map(j =>
      '<tr><td>'+this.esc(j.version)+'</td><td>'+this.esc(j.brief_name)+'</td><td>'+(j.failed_runs||0)+'</td>' +
      '<td>'+this.fmt(j.total_hours||0)+'h</td><td style="color:#ff6b6b;font-weight:600">$'+this.fmt(j.estimated_cost||0)+'</td></tr>'
    ).join('');
    return '<h2 class="sh">Cost Estimate</h2>' +
      '<div class="summary-cards" style="grid-template-columns:repeat(2,1fr);margin-bottom:16px">' +
      '<div class="card"><div class="card-value" style="color:#ffb347">'+this.fmt(cost.total_failed_duration_hours||0)+'h</div><div class="card-label">Total Failed Compute Hours</div></div>' +
      '<div class="card"><div class="card-value" style="color:#ffb347">$'+this.fmt(cost.estimated_wasted_cost_usd||0)+'</div><div class="card-label">Recovery Opportunity</div></div></div>' +
      '<div class="charts-row"><div class="table-wrap"><table><thead><tr><th>Version</th><th>Failed Hours</th><th>Est. Cost</th></tr></thead><tbody>'+vRows+'</tbody></table></div>' +
      '<div class="chart-container"><div class="chart-wrap"><canvas id="costChart"></canvas></div></div></div>' +
      '<div class="table-wrap"><table><thead><tr><th>Version</th><th>Job</th><th>Failed Runs</th><th>Hours</th><th>Est. Cost</th></tr></thead><tbody>'+jRows+'</tbody></table></div>';
  },

  rTrendCards(d) {
    const t = d.trends || {};
    const renderList = (list, color, arrow) => {
      if (!list || !list.length) return '<div class="trend-item" style="color:#6a6a88">None detected</div>';
      return list.map(v => {
        if (typeof v === 'object') {
          const ch = v.change || 0;
          const s = ch >= 0 ? '+' : '';
          return '<div class="trend-item" style="color:'+color+'">'+arrow+' '+this.esc(v.version)+' ('+s+ch.toFixed(1)+'%)</div>';
        }
        return '<div class="trend-item" style="color:#a0a0b8">'+this.esc(v)+'</div>';
      }).join('');
    };
    return '<h2 class="sh">Trends (7-Day)</h2><div class="trend-section">' +
      '<div class="trend-card"><h3 style="color:#00c48c">Improving</h3>'+renderList(t.improving_versions,'#00c48c','&#9650;')+'</div>' +
      '<div class="trend-card"><h3 style="color:#ff6b6b">Degrading</h3>'+renderList(t.degrading_versions,'#ff6b6b','&#9660;')+'</div>' +
      '<div class="trend-card"><h3>Stable</h3>'+renderList(t.stable_versions,'#a0a0b8','&mdash;')+'</div></div>';
  },

  rAi(d) {
    if (!d.ai_analysis) return '';
    return '<h2 class="sh">AI Analysis</h2><div class="ai-box">'+this.esc(String(d.ai_analysis))+'</div>';
  },

  rFooter(d) {
    return '<div class="footer">Generated by OpenShift CI Monitor &middot; <a href="http://localhost:8080">Dashboard</a></div>';
  },

  initReportCharts(d) {
    // Tier filter buttons
    document.querySelectorAll('.tier-btn').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('.tier-btn').forEach(x => { x.classList.remove('active'); x.style.background=''; x.style.color='#a0a0b8'; x.style.borderColor='#3a3a5a'; });
      b.classList.add('active'); b.style.background='#6c63ff30'; b.style.color='#6c63ff'; b.style.borderColor='#6c63ff';
      const t = b.dataset.tier;
      document.querySelectorAll('[data-job-tier]').forEach(r => { r.style.display = (t==='all' || r.dataset.jobTier===t) ? '' : 'none'; });
    }));
    // Version chart
    const vs = (d.version_summary || []).slice().reverse();
    const vCtx = document.getElementById('versionChart');
    if (vCtx && vs.length) {
      this.charts.version = new Chart(vCtx.getContext('2d'), {
        type: 'bar',
        data: { labels: vs.map(v=>v.version), datasets: [{label:'Pass Rate %', data: vs.map(v=>v.pass_rate||0), backgroundColor: vs.map(v=>this.rateColor(v.pass_rate||0)+'b3'), borderRadius:4, borderSkipped:false}] },
        options: { responsive:true, maintainAspectRatio:false, plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.parsed.y.toFixed(1)+'%'}}}, scales:{y:{beginAtZero:true,max:100,grid:{color:'rgba(42,42,74,0.5)'},ticks:{color:'#6a6a88',callback:v=>v+'%'}},x:{grid:{display:false},ticks:{color:'#a0a0b8'}}}}
      });
    }
    // Cost chart
    const cost = d.cost_estimate;
    if (cost) {
      const bv = cost.by_version || [];
      const cCtx = document.getElementById('costChart');
      const palette = ['#6c63ff','#00c48c','#ff6b6b','#ffb347','#54a0ff','#ff9ff3','#feca57','#48dbfb','#ff9f43','#c8d6e5'];
      if (cCtx && bv.length) {
        this.charts.cost = new Chart(cCtx.getContext('2d'), {
          type: 'doughnut',
          data: { labels: bv.map(v=>v.version), datasets: [{data: bv.map(v=>Math.round(v.estimated_cost||0)), backgroundColor: palette.slice(0,bv.length), borderColor:'#1e1e36', borderWidth:2}] },
          options: { responsive:true, maintainAspectRatio:false, plugins:{legend:{position:'right',labels:{color:'#a0a0b8',padding:10,font:{size:11}}},tooltip:{callbacks:{label:c=>' $'+c.parsed.toFixed(0)}}}}
        });
      }
    }
  },

  /* ---- COMPARE MODE ---- */
  async doCompare() {
    const content = document.getElementById('content');
    if (this.manifest.dates.length < 2) {
      content.innerHTML = '<div class="loading">Need at least 2 days of data to compare.</div>';
      return;
    }
    if (!this.compareDate) {
      this.compareDate = this.manifest.dates.find(d => d !== this.currentDate) || this.manifest.dates[1];
    }
    const opts = this.manifest.dates.filter(d => d !== this.currentDate)
      .map(d => '<option value="'+d+'"'+(d===this.compareDate?' selected':'')+'>'+this.fmtDateLong(d)+'</option>').join('');

    content.innerHTML = '<div class="compare-header"><strong>Comparing:</strong> <span style="color:#6c63ff">'+this.fmtDateLong(this.currentDate)+'</span> <span style="color:#6a6a88">vs</span> ' +
      '<select id="cmp-select" class="compare-select">'+opts+'</select></div><div id="cmp-body"><div class="loading">Loading...</div></div>';

    document.getElementById('cmp-select').addEventListener('change', async (e) => {
      this.compareDate = e.target.value;
      await this.fillCompare();
    });
    await this.fillCompare();
  },

  async fillCompare() {
    const [curr, base] = await Promise.all([this.loadData(this.currentDate), this.loadData(this.compareDate)]);
    this.destroyCharts();
    const body = document.getElementById('cmp-body');
    body.innerHTML = this.buildCompare(curr, base);
    requestAnimationFrame(() => this.initCompareChart(curr, base));
  },

  buildCompare(curr, base) {
    const ch = curr.overall_health||{}, bh = base.overall_health||{};
    // Health comparison
    let html = '<h2 class="sh">Health Comparison</h2><div class="summary-cards" style="grid-template-columns:repeat(4,1fr)">';
    const metrics = [
      ['Avg Pass Rate', (ch.avg_pass_rate||0).toFixed(1)+'%', (bh.avg_pass_rate||0).toFixed(1)+'%', this.delta(bh.avg_pass_rate||0, ch.avg_pass_rate||0, false)+'%'],
      ['Failing Jobs', this.fmt(ch.total_failing||0), this.fmt(bh.total_failing||0), this.delta(bh.total_failing||0, ch.total_failing||0, true)],
      ['Total Jobs', this.fmt(ch.total_jobs||0), this.fmt(bh.total_jobs||0), this.delta(bh.total_jobs||0, ch.total_jobs||0, false)],
      ['Infra Failures', this.fmt(ch.total_infra_failures||0), this.fmt(bh.total_infra_failures||0), this.delta(bh.total_infra_failures||0, ch.total_infra_failures||0, true)]
    ];
    metrics.forEach(([label, cv, bv, d]) => {
      html += '<div class="card"><div class="card-label">'+label+'</div>' +
        '<div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:4px">' +
        '<span style="font-size:18px;font-weight:600;color:#6c63ff">'+cv+'</span>' +
        '<span style="font-size:12px;color:#6a6a88">was '+bv+'</span></div>' +
        '<div class="card-delta">'+d+'</div></div>';
    });
    html += '</div>';

    // Version comparison table
    const cv = curr.version_summary||[], bvs = base.version_summary||[];
    const baseMap = {}; bvs.forEach(v => { baseMap[v.version] = v; });
    html += '<h2 class="sh">Version Pass Rates</h2><div class="table-wrap"><table>' +
      '<thead><tr><th>Version</th><th>'+this.fmtDate(this.currentDate)+' Pass%</th><th>'+this.fmtDate(this.compareDate)+' Pass%</th><th>Change</th>' +
      '<th>'+this.fmtDate(this.currentDate)+' Failing</th><th>'+this.fmtDate(this.compareDate)+' Failing</th><th>Change</th></tr></thead><tbody>';
    cv.forEach(v => {
      const bv = baseMap[v.version] || {};
      html += '<tr><td><strong>'+this.esc(v.version)+'</strong></td>' +
        '<td>'+(v.pass_rate||0).toFixed(1)+'%</td><td>'+(bv.pass_rate||0).toFixed(1)+'%</td>' +
        '<td>'+this.delta(bv.pass_rate||0, v.pass_rate||0, false)+'%</td>' +
        '<td style="color:#ff6b6b">'+(v.failing_jobs||0)+'</td><td>'+(bv.failing_jobs||0)+'</td>' +
        '<td>'+this.delta(bv.failing_jobs||0, v.failing_jobs||0, true)+'</td></tr>';
    });
    html += '</tbody></table></div>';

    // Chart placeholder
    html += '<div class="chart-container"><div class="chart-wrap"><canvas id="compareChart"></canvas></div></div>';

    // Cost comparison
    const cc = curr.cost_estimate||{}, bc = base.cost_estimate||{};
    if (cc.estimated_wasted_cost_usd || bc.estimated_wasted_cost_usd) {
      html += '<h2 class="sh">Cost Comparison</h2><div class="summary-cards" style="grid-template-columns:repeat(2,1fr)">' +
        '<div class="card"><div class="card-label">Recovery Opportunity</div><div style="margin-top:4px"><span style="font-size:20px;font-weight:600;color:#ffb347">$'+this.fmt(cc.estimated_wasted_cost_usd||0)+'</span>' +
        ' <span style="color:#6a6a88;font-size:12px">was $'+this.fmt(bc.estimated_wasted_cost_usd||0)+'</span></div>' +
        '<div class="card-delta">'+this.delta(bc.estimated_wasted_cost_usd||0, cc.estimated_wasted_cost_usd||0, true)+'</div></div>' +
        '<div class="card"><div class="card-label">Failed Hours</div><div style="margin-top:4px"><span style="font-size:20px;font-weight:600;color:#ffb347">'+this.fmt(cc.total_failed_duration_hours||0)+'h</span>' +
        ' <span style="color:#6a6a88;font-size:12px">was '+this.fmt(bc.total_failed_duration_hours||0)+'h</span></div>' +
        '<div class="card-delta">'+this.delta(bc.total_failed_duration_hours||0, cc.total_failed_duration_hours||0, true)+'</div></div></div>';
    }

    // Pattern changes
    const cp = curr.failure_patterns||[], bp = base.failure_patterns||[];
    const bpMap = {}; bp.forEach(p => { bpMap[p.pattern_name] = p; });
    const newPats = cp.filter(p => !bpMap[p.pattern_name]);
    const gone = bp.filter(p => !cp.find(c => c.pattern_name === p.pattern_name));
    if (newPats.length || gone.length) {
      html += '<h2 class="sh">Pattern Changes</h2>';
      if (newPats.length) {
        html += '<h3 style="color:#ff6b6b;font-size:14px;margin:12px 0 8px">New Patterns</h3>';
        newPats.forEach(p => { html += '<div class="pattern-card" style="border-color:#ff6b6b30"><span class="pattern-name">'+this.esc(p.pattern_name)+'</span> &mdash; '+this.fmt(p.total_occurrences)+' occurrences</div>'; });
      }
      if (gone.length) {
        html += '<h3 style="color:#00c48c;font-size:14px;margin:12px 0 8px">Resolved Patterns</h3>';
        gone.forEach(p => { html += '<div class="pattern-card" style="border-color:#00c48c30"><span class="pattern-name">'+this.esc(p.pattern_name)+'</span> &mdash; was '+this.fmt(p.total_occurrences)+' occurrences</div>'; });
      }
    }

    return html;
  },

  initCompareChart(curr, base) {
    const ctx = document.getElementById('compareChart');
    if (!ctx) return;
    const vs = (curr.version_summary||[]).slice().reverse();
    const baseMap = {}; (base.version_summary||[]).forEach(v => { baseMap[v.version] = v; });
    this.charts.compare = new Chart(ctx.getContext('2d'), {
      type: 'bar',
      data: {
        labels: vs.map(v=>v.version),
        datasets: [
          { label: this.fmtDate(this.currentDate), data: vs.map(v=>v.pass_rate||0), backgroundColor: '#6c63ffb3', borderRadius:4, borderSkipped:false },
          { label: this.fmtDate(this.compareDate), data: vs.map(v=>(baseMap[v.version]||{}).pass_rate||0), backgroundColor: '#636e88b3', borderRadius:4, borderSkipped:false }
        ]
      },
      options: { responsive:true, maintainAspectRatio:false, plugins:{legend:{labels:{color:'#a0a0b8'}},tooltip:{callbacks:{label:c=>c.dataset.label+': '+c.parsed.y.toFixed(1)+'%'}}}, scales:{y:{beginAtZero:true,max:100,grid:{color:'rgba(42,42,74,0.5)'},ticks:{color:'#6a6a88',callback:v=>v+'%'}},x:{grid:{display:false},ticks:{color:'#a0a0b8'}}}}
    });
  },

  selectedJobs: [],
  trendColors: ['#6c63ff','#00c48c','#ff6b6b','#ffb347','#54a0ff','#ff9ff3','#feca57','#48dbfb','#ff9f43','#e056fd'],

  /* ---- JOB TRENDS MODE ---- */
  async doTrends() {
    const content = document.getElementById('content');
    if (this.manifest.dates.length < 2) {
      content.innerHTML = '<div class="loading">Need at least 2 days of data for trend analysis.</div>';
      return;
    }
    content.innerHTML = '<div class="loading">Loading all days for trend analysis...</div>';
    await Promise.all(this.manifest.dates.map(d => this.loadData(d)));
    this.selectedJobs = [];

    const versions = this.getVersions();
    const verChecks = versions.map(v => '<label class="ver-filter"><input type="checkbox" class="ver-cb" value="'+v+'" checked> '+v+'</label>').join('');

    // Build component list from all data
    const compSet = new Set();
    for (const d of this.manifest.dates) {
      const data = this.cache[d];
      if (!data || !data.jobs_by_version) continue;
      for (const jobs of Object.values(data.jobs_by_version)) {
        for (const j of jobs) if (j.c) compSet.add(j.c);
      }
    }
    const comps = [...compSet].sort();
    const compOpts = '<option value="all">All Components</option>' + comps.map(c => '<option value="'+c+'">'+c+'</option>').join('');
    const tierOpts = '<option value="all">All Tiers</option><option value="blocking">blocking</option><option value="informing">informing</option><option value="candidate">candidate</option><option value="standard">standard</option>';

    content.innerHTML =
      '<h2 class="sh">Job Trends</h2>' +
      '<p style="color:#a0a0b8;font-size:13px;margin-bottom:12px">Search for jobs, select one or more, and see pass rate and duration trends across available days.</p>' +
      '<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:12px">' +
        '<div class="ver-filters" style="margin-bottom:0">'+verChecks+'</div>' +
      '</div>' +
      '<div style="display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap">' +
        '<input type="text" class="search-box" id="job-search" placeholder="Type to filter jobs..." style="margin-bottom:0;flex:1;min-width:200px">' +
        '<select id="comp-filter" class="compare-select" style="min-width:160px">'+compOpts+'</select>' +
        '<select id="tier-filter" class="compare-select" style="min-width:120px">'+tierOpts+'</select>' +
        '<button id="search-btn" class="mode-tab active" style="white-space:nowrap;padding:8px 20px">Search</button>' +
      '</div>' +
      '<div id="job-results" class="job-list" style="display:none"></div>' +
      '<div id="selected-tags" style="display:none;margin-bottom:12px;flex-wrap:wrap;gap:6px"></div>' +
      '<div id="trend-chart-area" style="display:none">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">' +
          '<span style="font-size:13px;color:#a0a0b8" id="chart-label"></span>' +
          '<div style="display:flex;gap:8px;align-items:center"><label style="font-size:12px;color:#6a6a88"><input type="checkbox" id="show-duration" style="accent-color:#6c63ff"> Show Duration</label>' +
          '<button id="clear-btn" class="print-btn" style="color:#ff6b6b;border-color:#ff6b6b40">Clear All</button></div>' +
        '</div>' +
        '<div class="chart-container"><div class="chart-wrap" style="height:320px"><canvas id="trendChart"></canvas></div></div>' +
        '<div id="trend-table"></div>' +
      '</div>';

    const searchInput = document.getElementById('job-search');
    const searchBtn = document.getElementById('search-btn');
    let debounce = null;

    const doSearch = () => { this.searchJobs(searchInput.value); };
    searchBtn.addEventListener('click', doSearch);
    searchInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') doSearch(); });
    searchInput.addEventListener('input', () => {
      const results = document.getElementById('job-results');
      if (results.style.display === 'block') {
        clearTimeout(debounce);
        debounce = setTimeout(doSearch, 200);
      }
    });

    document.getElementById('clear-btn').addEventListener('click', () => { this.clearTrends(); });
    document.querySelectorAll('.ver-cb').forEach(cb => {
      cb.addEventListener('change', () => {
        const results = document.getElementById('job-results');
        if (results.style.display === 'block') doSearch();
      });
    });
    document.getElementById('comp-filter').addEventListener('change', () => {
      const results = document.getElementById('job-results');
      if (results.style.display === 'block') doSearch();
    });
    document.getElementById('tier-filter').addEventListener('change', () => {
      const results = document.getElementById('job-results');
      if (results.style.display === 'block') doSearch();
    });
    document.getElementById('show-duration').addEventListener('change', () => {
      if (this.selectedJobs.length) this.updateTrendChart();
    });
  },

  getVersions() {
    const vs = new Set();
    for (const d of this.manifest.dates) {
      const data = this.cache[d];
      if (data && data.jobs_by_version) Object.keys(data.jobs_by_version).forEach(v => vs.add(v));
    }
    return Array.from(vs).sort((a,b) => {
      const pa = a.split('.').map(Number), pb = b.split('.').map(Number);
      for (let i = 0; i < Math.max(pa.length,pb.length); i++) { if ((pa[i]||0) !== (pb[i]||0)) return (pb[i]||0) - (pa[i]||0); }
      return 0;
    });
  },

  searchJobs(query) {
    const results = document.getElementById('job-results');
    const checked = new Set();
    document.querySelectorAll('.ver-cb:checked').forEach(cb => checked.add(cb.value));
    const compFilter = document.getElementById('comp-filter').value;
    const tierFilter = document.getElementById('tier-filter').value;
    const q = (query || '').toLowerCase().trim();
    const matches = [];
    const seen = new Set();
    const latestData = this.cache[this.manifest.dates[0]];
    if (!latestData || !latestData.jobs_by_version) return;

    for (const [ver, jobs] of Object.entries(latestData.jobs_by_version)) {
      if (!checked.has(ver)) continue;
      for (const j of jobs) {
        if (q && !j.n.toLowerCase().includes(q)) continue;
        if (compFilter !== 'all' && j.c !== compFilter) continue;
        if (tierFilter !== 'all' && j.tier !== tierFilter) continue;
        const key = ver + '|' + j.n;
        if (seen.has(key)) continue;
        seen.add(key);
        matches.push({ version: ver, name: j.n, passRate: j.p, runs: j.r, component: j.c, tier: j.tier, duration: j.d, bugs: j.bugs, tg: j.tg });
      }
    }

    matches.sort((a, b) => a.passRate - b.passRate || a.name.localeCompare(b.name));
    const display = matches.slice(0, 100);
    const totalCount = matches.length;
    const selKeys = new Set(this.selectedJobs.map(j => j.version+'|'+j.name));

    if (!display.length) {
      results.innerHTML = '<div style="padding:12px;color:#6a6a88;font-size:13px">'+(q ? 'No jobs matching "'+this.esc(query)+'"' : 'No jobs found')+'</div>';
      results.style.display = 'block';
      return;
    }

    const countInfo = totalCount > 100 ? ' (showing 100 of '+totalCount+')' : ' ('+totalCount+')';
    const header = '<div style="padding:8px 14px;font-size:12px;color:#6a6a88;border-bottom:1px solid #2a2a4a;display:flex;justify-content:space-between">' +
      '<span>'+(q ? 'Matching "'+this.esc(query)+'"' : 'Sorted by lowest pass rate')+countInfo+'</span>' +
      '<span>Select jobs to chart</span></div>';

    results.innerHTML = header + display.map(m => {
      const key = m.version+'|'+m.name;
      const isChecked = selKeys.has(key) ? ' checked' : '';
      const tgLink = m.tg ? ' <a href="'+this.esc(m.tg)+'" target="_blank" rel="noopener" style="color:#6c63ff;font-size:10px;text-decoration:none" onclick="event.stopPropagation()">TG</a>' : '';
      const bugsBadge = m.bugs ? ' <span style="font-size:10px;padding:0 4px;border-radius:6px;background:#ff6b6b20;color:#ff6b6b">'+m.bugs+'bug'+(m.bugs>1?'s':'')+'</span>' : '';
      return '<div class="job-item" data-ver="'+m.version+'" data-name="'+this.esc(m.name)+'">' +
        '<label style="display:flex;align-items:center;gap:10px;flex:1;cursor:pointer">' +
        '<input type="checkbox" class="job-cb" data-ver="'+m.version+'" data-name="'+this.esc(m.name)+'"'+isChecked+' style="accent-color:#6c63ff;flex-shrink:0">' +
        '<span class="name">'+this.esc(m.name)+' <span class="chip">'+m.version+'</span> <span class="chip-alt">'+(m.component||'')+'</span>'+
        (m.tier==='blocking'||m.tier==='informing'?' '+this._tierBadge(m.tier):'')+bugsBadge+tgLink+'</span></label>' +
        '<span class="meta"><span style="color:'+this.rateColor(m.passRate)+'">'+m.passRate.toFixed(1)+'%</span> <span style="color:#6a6a88">'+m.runs+'r '+(m.duration||0).toFixed(0)+'m</span></span></div>';
    }).join('');
    results.style.display = 'block';

    results.querySelectorAll('.job-cb').forEach(cb => {
      cb.addEventListener('change', () => {
        const ver = cb.dataset.ver, name = cb.dataset.name;
        if (cb.checked) {
          if (!this.selectedJobs.find(j => j.version===ver && j.name===name)) {
            this.selectedJobs.push({version: ver, name: name});
          }
        } else {
          this.selectedJobs = this.selectedJobs.filter(j => !(j.version===ver && j.name===name));
        }
        this.updateTrendChart();
        this.updateSelectedTags();
      });
    });
  },

  updateSelectedTags() {
    const container = document.getElementById('selected-tags');
    if (!this.selectedJobs.length) { container.style.display = 'none'; return; }
    container.style.display = 'flex';
    container.innerHTML = this.selectedJobs.map((j, i) => {
      const color = this.trendColors[i % this.trendColors.length];
      return '<span style="display:inline-flex;align-items:center;gap:4px;padding:3px 10px;border-radius:12px;font-size:12px;background:'+color+'20;color:'+color+';border:1px solid '+color+'40">' +
        '<span style="width:8px;height:8px;border-radius:50%;background:'+color+'"></span>' +
        this.esc(j.name)+' ('+j.version+')' +
        '<button data-idx="'+i+'" style="background:none;border:none;color:'+color+';cursor:pointer;font-size:14px;padding:0 2px;line-height:1">&times;</button></span>';
    }).join('');
    container.querySelectorAll('button').forEach(btn => {
      btn.addEventListener('click', () => {
        this.selectedJobs.splice(parseInt(btn.dataset.idx), 1);
        this.updateSelectedTags();
        this.updateTrendChart();
        // Uncheck in list if visible
        const results = document.getElementById('job-results');
        if (results.style.display === 'block') this.searchJobs(document.getElementById('job-search').value);
      });
    });
  },

  clearTrends() {
    this.selectedJobs = [];
    this.updateSelectedTags();
    if (this.charts.trend) { this.charts.trend.destroy(); delete this.charts.trend; }
    document.getElementById('trend-chart-area').style.display = 'none';
    document.getElementById('trend-table').innerHTML = '';
    // Uncheck all in list
    document.querySelectorAll('.job-cb').forEach(cb => { cb.checked = false; });
  },

  updateTrendChart() {
    const area = document.getElementById('trend-chart-area');
    const label = document.getElementById('chart-label');
    if (!this.selectedJobs.length) {
      area.style.display = 'none';
      document.getElementById('trend-table').innerHTML = '';
      if (this.charts.trend) { this.charts.trend.destroy(); delete this.charts.trend; }
      return;
    }
    area.style.display = 'block';
    label.textContent = this.selectedJobs.length + ' job' + (this.selectedJobs.length > 1 ? 's' : '') + ' selected';
    const dates = [...this.manifest.dates].reverse();
    const showDuration = document.getElementById('show-duration') && document.getElementById('show-duration').checked;

    const datasets = [];
    this.selectedJobs.forEach((job, i) => {
      const color = this.trendColors[i % this.trendColors.length];
      const points = dates.map(d => {
        const data = this.cache[d];
        if (!data || !data.jobs_by_version || !data.jobs_by_version[job.version]) return {p:null, d:null};
        const found = data.jobs_by_version[job.version].find(j => j.n === job.name);
        return found ? {p: found.p, d: found.d} : {p:null, d:null};
      });
      datasets.push({
        label: job.name + ' (' + job.version + ')',
        data: points.map(pt => pt.p),
        borderColor: color,
        backgroundColor: color + '18',
        fill: false,
        tension: 0.3,
        spanGaps: true,
        pointRadius: 4,
        pointBackgroundColor: color,
        borderWidth: 2,
        yAxisID: 'y',
      });
      if (showDuration) {
        datasets.push({
          label: job.name + ' duration (min)',
          data: points.map(pt => pt.d),
          borderColor: color,
          backgroundColor: 'transparent',
          borderDash: [5, 3],
          fill: false,
          tension: 0.3,
          spanGaps: true,
          pointRadius: 2,
          borderWidth: 1,
          yAxisID: 'y1',
        });
      }
    });

    if (this.charts.trend) this.charts.trend.destroy();
    const ctx = document.getElementById('trendChart');
    const scales = {
      y: { beginAtZero: true, max: 100, position: 'left', grid: { color: 'rgba(42,42,74,0.5)' }, ticks: { color: '#6a6a88', callback: v=>v+'%' }, title: { display: true, text: 'Pass Rate %', color: '#6a6a88' } },
      x: { grid: { display: false }, ticks: { color: '#a0a0b8' } }
    };
    if (showDuration) {
      scales.y1 = { beginAtZero: true, position: 'right', grid: { drawOnChartArea: false }, ticks: { color: '#6a6a88', callback: v=>v+'m' }, title: { display: true, text: 'Duration (min)', color: '#6a6a88' } };
    }
    this.charts.trend = new Chart(ctx.getContext('2d'), {
      type: 'line',
      data: { labels: dates.map(d => this.fmtDate(d)), datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: { legend: { labels: { color: '#a0a0b8', font: { size: 11 }, filter: item => !item.text.includes('duration') || showDuration } },
          tooltip: { callbacks: { label: c => { const u = c.dataset.yAxisID==='y1' ? 'm' : '%'; return c.dataset.label+': '+(c.parsed.y!=null?c.parsed.y.toFixed(1)+u:'N/A'); } } } },
        scales
      }
    });

    // Table with all selected jobs — pass rate + duration
    let tableHtml = '<div class="table-wrap" style="margin-top:16px"><table><thead><tr><th>Date</th>';
    this.selectedJobs.forEach((j, i) => {
      const color = this.trendColors[i % this.trendColors.length];
      tableHtml += '<th style="color:'+color+'">'+this.esc(j.name)+' ('+j.version+')</th>';
    });
    tableHtml += '</tr></thead><tbody>';
    dates.forEach(d => {
      tableHtml += '<tr><td>'+this.fmtDate(d)+'</td>';
      this.selectedJobs.forEach(job => {
        const data = this.cache[d];
        let val = null, dur = null;
        if (data && data.jobs_by_version && data.jobs_by_version[job.version]) {
          const found = data.jobs_by_version[job.version].find(j => j.n === job.name);
          if (found) { val = found.p; dur = found.d; }
        }
        const durStr = dur != null ? ' <span style="color:#6a6a88;font-size:11px">'+dur.toFixed(0)+'m</span>' : '';
        tableHtml += '<td style="color:'+(val!=null?this.rateColor(val):'#636e88')+';font-weight:600">'+(val!=null?val.toFixed(1)+'%':'N/A')+durStr+'</td>';
      });
      tableHtml += '</tr>';
    });
    tableHtml += '</tbody></table></div>';
    document.getElementById('trend-table').innerHTML = tableHtml;
  },
};

App.init();
"""


def _build_viewer_html():
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        '<meta charset="UTF-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1.0">\n'
        '<title>OpenShift CI Reports</title>\n'
        '<link rel="icon" href="data:image/svg+xml,<svg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 100 100\'><text y=\'.9em\' font-size=\'90\'>📊</text></svg>">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">\n'
        '<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>\n'
        '<style>' + _viewer_css() + '</style>\n'
        '</head>\n<body>\n'
        '<div class="container" id="app"><div class="loading">Loading...</div></div>\n'
        '<script>' + _viewer_js() + '</script>\n'
        '</body>\n</html>'
    )


def generate_report(analysis, output_dir="docs/reports"):
    """Save daily snapshot and generate interactive viewer. Returns viewer path."""
    data_dir = os.path.join(output_dir, "data")
    save_daily_snapshot(analysis, data_dir)

    viewer_path = os.path.join(output_dir, "index.html")
    os.makedirs(output_dir, exist_ok=True)
    with open(viewer_path, "w") as f:
        f.write(_build_viewer_html())
    return viewer_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate multi-day CI report viewer")
    parser.add_argument("--analysis-file", required=True, help="Path to analysis JSON")
    parser.add_argument("--output-dir", default="docs/reports", help="Output directory")
    args = parser.parse_args()

    with open(args.analysis_file) as f:
        analysis_data = json.load(f)

    path = generate_report(analysis_data, args.output_dir)
    print(f"Report generated: {path}")
