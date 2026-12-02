#!/usr/bin/env python3
"""Generate a self-contained HTML report from CI analysis data."""

import json
import os
from datetime import datetime
from html import escape


def _health_color(status):
    return {"healthy": "#00c48c", "warning": "#ffb347", "critical": "#ff6b6b"}.get(status, "#636e88")


def _health_label(status):
    return {"healthy": "HEALTHY", "warning": "WARNING", "critical": "CRITICAL"}.get(status, "UNKNOWN")


def _rate_color(rate):
    if rate >= 90:
        return "#00c48c"
    if rate >= 70:
        return "#ffb347"
    return "#ff6b6b"


def _severity_color(sev):
    return {"high": "#ff6b6b", "medium": "#ffb347", "low": "#636e88"}.get(sev, "#636e88")


def _trend_arrow(trend, change=None):
    if trend == "improving":
        arrow, color = "&#9650;", "#00c48c"
    elif trend == "degrading":
        arrow, color = "&#9660;", "#ff6b6b"
    else:
        arrow, color = "&#8212;", "#636e88"
    if change is not None and abs(change) > 0.01:
        sign = "+" if change >= 0 else ""
        return f'<span style="color:{color}">{arrow} {sign}{change:.1f}%</span>'
    return f'<span style="color:{color}">{arrow} stable</span>'


def _fmt(n):
    if isinstance(n, float):
        return f"{n:,.1f}"
    return f"{n:,}"


def _chip(text, bg="#252545", color="#a0a0b8"):
    t = escape(str(text))
    return f'<span style="display:inline-block;padding:2px 8px;border-radius:10px;font-size:11px;background:{bg};color:{color};border:1px solid #3a3a5a;margin:2px">{t}</span>'


def _section_header(title, anchor):
    return f'<h2 id="{anchor}" style="font-size:18px;font-weight:600;color:#e8e8f0;margin:36px 0 16px;padding-bottom:8px;border-bottom:1px solid #2a2a4a">{escape(title)}</h2>'


def _build_css():
    return """
<style>
  :root { color-scheme: dark; }
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:#0f0f1a; color:#e8e8f0; line-height:1.6; }
  .container { max-width:1200px; margin:0 auto; padding:24px; }
  .header { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:32px; flex-wrap:wrap; gap:16px; }
  .header-left h1 { font-size:28px; font-weight:700; letter-spacing:-0.5px; }
  .header-left .date { font-size:15px; color:#a0a0b8; margin-top:4px; }
  .header-left .updated { font-size:12px; color:#6a6a88; margin-top:2px; }
  .header-right { display:flex; align-items:center; gap:12px; }
  .health-badge { display:inline-flex; align-items:center; gap:8px; padding:6px 16px; border-radius:20px; font-size:14px; font-weight:600; }
  .print-btn { padding:8px 16px; border:1px solid #3a3a5a; border-radius:6px; background:#1e1e36; color:#a0a0b8; font-family:inherit; font-size:13px; cursor:pointer; transition:all 0.2s; }
  .print-btn:hover { background:#252545; color:#e8e8f0; }
  .summary-cards { display:grid; grid-template-columns:repeat(5,1fr); gap:14px; margin-bottom:32px; }
  .card { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:18px; }
  .card-value { font-size:26px; font-weight:700; line-height:1.2; }
  .card-label { font-size:11px; color:#6a6a88; text-transform:uppercase; letter-spacing:0.4px; margin-top:4px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th { background:#16213e; padding:10px 14px; text-align:left; font-weight:600; color:#a0a0b8; font-size:11px; text-transform:uppercase; letter-spacing:0.5px; border-bottom:1px solid #2a2a4a; white-space:nowrap; }
  td { padding:10px 14px; border-bottom:1px solid #1a1a2e; vertical-align:middle; }
  tr:hover td { background:#1a1a30; }
  .table-wrap { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; overflow:hidden; margin-bottom:24px; }
  .bar-bg { display:inline-block; width:60px; height:6px; background:#2a2a4a; border-radius:3px; overflow:hidden; vertical-align:middle; margin-right:8px; }
  .bar-fill { display:block; height:100%; border-radius:3px; }
  .pattern-card { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:18px; margin-bottom:12px; }
  .pattern-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-wrap:wrap; gap:8px; }
  .pattern-name { font-size:15px; font-weight:600; }
  .severity-badge { padding:2px 10px; border-radius:10px; font-size:11px; font-weight:700; text-transform:uppercase; }
  .cross-badge { padding:2px 10px; border-radius:10px; font-size:10px; font-weight:600; background:rgba(108,99,255,0.15); color:#6c63ff; border:1px solid rgba(108,99,255,0.3); }
  .pattern-row { display:flex; gap:24px; margin-bottom:6px; font-size:13px; color:#a0a0b8; flex-wrap:wrap; }
  .pattern-detail { margin-top:10px; padding:10px 14px; border-radius:6px; font-size:13px; }
  .cause-box { background:rgba(255,179,71,0.08); border-left:3px solid #ffb347; color:#ffb347; }
  .fix-box { background:rgba(0,196,140,0.08); border-left:3px solid #00c48c; color:#00c48c; }
  .chart-container { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:20px; margin-bottom:24px; }
  .chart-wrap { position:relative; height:300px; }
  .charts-row { display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-bottom:24px; }
  .trend-section { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin-bottom:24px; }
  .trend-card { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:16px; }
  .trend-card h3 { font-size:13px; font-weight:600; color:#a0a0b8; text-transform:uppercase; margin-bottom:10px; }
  .trend-item { font-size:13px; padding:4px 0; }
  .footer { text-align:center; padding:24px 0; color:#6a6a88; font-size:12px; border-top:1px solid #2a2a4a; margin-top:36px; }
  .toc { background:#1e1e36; border:1px solid #2a2a4a; border-radius:8px; padding:18px; margin-bottom:32px; }
  .toc h3 { font-size:13px; font-weight:600; color:#a0a0b8; text-transform:uppercase; margin-bottom:10px; }
  .toc-list { display:grid; grid-template-columns:repeat(3,1fr); gap:4px 24px; list-style:none; }
  .toc-list a { color:#6c63ff; text-decoration:none; font-size:13px; }
  .toc-list a:hover { text-decoration:underline; }
  .ai-box { background:#1e1e36; border:1px solid #6c63ff; border-radius:8px; padding:20px; margin-bottom:24px; white-space:pre-wrap; font-size:13px; color:#a0a0b8; line-height:1.7; }
  @media print {
    body { background:#fff !important; color:#1a1a1a !important; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
    .container { max-width:100%; padding:12px; }
    .print-btn { display:none !important; }
    .card, .table-wrap, .pattern-card, .chart-container, .trend-card, .toc, .ai-box { background:#f8f8f8 !important; border-color:#ddd !important; }
    th { background:#eee !important; color:#333 !important; }
    td { border-color:#eee !important; color:#1a1a1a !important; }
    h1, h2, .card-value, .pattern-name { color:#1a1a1a !important; }
    .card-label, .header-left .date, .header-left .updated, .pattern-row, .footer { color:#666 !important; }
    .toc-list a { color:#333 !important; }
  }
  @media (max-width:900px) {
    .summary-cards { grid-template-columns:repeat(2,1fr); }
    .charts-row { grid-template-columns:1fr; }
    .trend-section { grid-template-columns:1fr; }
    .toc-list { grid-template-columns:1fr 1fr; }
  }
  @media (max-width:600px) {
    .summary-cards { grid-template-columns:1fr; }
    .toc-list { grid-template-columns:1fr; }
  }
</style>"""


def _build_toc():
    items = [
        ("summary", "Executive Summary"),
        ("versions", "Version Summary"),
        ("version-chart", "Version Chart"),
        ("newly-failing", "Newly Failing Jobs"),
        ("recovering", "Recovering Jobs"),
        ("patterns", "Failure Patterns"),
        ("cross-version", "Cross-Version Issues"),
        ("clusters", "Cluster Health"),
        ("cost", "Cost Estimate"),
        ("trends", "Trends"),
    ]
    links = "".join(f'<li><a href="#{a}">{t}</a></li>' for a, t in items)
    return f'<div class="toc"><h3>Contents</h3><ol class="toc-list">{links}</ol></div>'


def _build_header(analysis):
    h = analysis.get("overall_health", {})
    status = h.get("status", "unknown")
    color = _health_color(status)
    label = _health_label(status)
    date_str = analysis.get("report_date", "")
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        pretty_date = dt.strftime("%B %-d, %Y")
    except (ValueError, TypeError):
        pretty_date = date_str or "Unknown"
    updated = analysis.get("data_last_updated", "")
    try:
        udt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
        updated_str = udt.strftime("%b %-d, %Y %H:%M UTC")
    except (ValueError, TypeError, AttributeError):
        updated_str = updated or "Unknown"

    return f"""
<div class="header">
  <div class="header-left">
    <h1>OpenShift CI Daily Report</h1>
    <div class="date">{escape(pretty_date)}</div>
    <div class="updated">Data updated: {escape(updated_str)}</div>
  </div>
  <div class="header-right">
    <span class="health-badge" style="background:rgba({_hex_to_rgb(color)},0.12);color:{color};border:1px solid {color}">
      <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:{color}"></span>
      {label}
    </span>
    <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
  </div>
</div>"""


def _hex_to_rgb(hex_color):
    h = hex_color.lstrip("#")
    return ",".join(str(int(h[i:i+2], 16)) for i in (0, 2, 4))


def _build_summary_cards(analysis):
    h = analysis.get("overall_health", {})
    cost = analysis.get("cost_estimate", {})
    rate = h.get("avg_pass_rate", 0)
    rate_color = _rate_color(rate)
    items = [
        (_fmt(h.get("total_jobs", 0)), "Total Jobs", "#6c63ff"),
        (f'{rate:.1f}%', "Avg Pass Rate", rate_color),
        (_fmt(h.get("total_failing", 0)), "Failing Jobs", "#ff6b6b"),
        (_fmt(h.get("total_infra_failures", 0)), "Infra Failures", "#ff9f43"),
        (f'${_fmt(cost.get("estimated_wasted_cost_usd", 0))}', "Est. Wasted Cost", "#ffb347"),
    ]
    cards = ""
    for val, label, color in items:
        cards += f'<div class="card"><div class="card-value" style="color:{color}">{val}</div><div class="card-label">{label}</div></div>'
    return f'{_section_header("Executive Summary", "summary")}<div class="summary-cards">{cards}</div>'


def _build_version_table(analysis):
    rows = ""
    for v in analysis.get("version_summary", []):
        ver = escape(str(v.get("version", "?")))
        total = v.get("total_jobs", 0)
        rate = v.get("pass_rate", 0)
        passing = total - v.get("failing_jobs", 0) - v.get("infra_failures", 0)
        failing = v.get("failing_jobs", 0)
        infra = v.get("infra_failures", 0)
        rc = _rate_color(rate)
        trend = _trend_arrow(v.get("trend", "stable"), v.get("week_change"))
        rows += f"""<tr>
          <td><strong>{ver}</strong></td><td>{total}</td>
          <td><span class="bar-bg"><span class="bar-fill" style="width:{rate}%;background:{rc}"></span></span>{rate:.1f}%</td>
          <td>{passing}</td><td style="color:#ff6b6b">{failing}</td><td>{infra}</td><td>{trend}</td>
        </tr>"""
    return f"""{_section_header("Version Summary", "versions")}
<div class="table-wrap"><table>
<thead><tr><th>Version</th><th>Total Jobs</th><th>Pass Rate</th><th>Passing</th><th>Failing</th><th>Infra</th><th>Trend</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""


def _build_version_chart(analysis):
    versions = analysis.get("version_summary", [])
    labels = [v.get("version", "?") for v in reversed(versions)]
    rates = [v.get("pass_rate", 0) for v in reversed(versions)]
    colors = [_rate_color(r) for r in rates]
    labels_js = json.dumps(labels)
    data_js = json.dumps(rates)
    colors_js = json.dumps([c + "b3" for c in colors])
    return f"""{_section_header("Version Pass Rates", "version-chart")}
<div class="chart-container"><div class="chart-wrap"><canvas id="versionChart"></canvas></div></div>
<script>
new Chart(document.getElementById('versionChart').getContext('2d'), {{
  type:'bar',
  data:{{labels:{labels_js},datasets:[{{label:'Pass Rate %',data:{data_js},backgroundColor:{colors_js},borderRadius:4,borderSkipped:false}}]}},
  options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:c=>c.parsed.y.toFixed(1)+'%'}}}}}},scales:{{y:{{beginAtZero:true,max:100,grid:{{color:'rgba(42,42,74,0.5)'}},ticks:{{color:'#6a6a88',callback:v=>v+'%'}}}},x:{{grid:{{display:false}},ticks:{{color:'#a0a0b8'}}}}}}}}
}});
</script>"""


def _build_newly_failing(analysis):
    jobs = analysis.get("newly_failing_jobs", [])
    if not jobs:
        return f'{_section_header("Newly Failing Jobs", "newly-failing")}<p style="color:#6a6a88">No newly failing jobs detected.</p>'
    rows = ""
    for j in jobs:
        name = escape(j.get("brief_name", "?"))
        ver = escape(str(j.get("version", "?")))
        prev = j.get("previous_pass_percentage", 0)
        curr = j.get("current_pass_percentage", 0)
        drop = j.get("drop", prev - curr)
        rows += f'<tr style="background:rgba(255,107,107,0.05)"><td>{ver}</td><td>{name}</td><td>{prev:.1f}%</td><td style="color:#ff6b6b;font-weight:600">{curr:.1f}%</td><td style="color:#ff6b6b;font-weight:600">-{abs(drop):.1f}%</td></tr>'
    return f"""{_section_header(f"Newly Failing Jobs ({len(jobs)})", "newly-failing")}
<div class="table-wrap"><table>
<thead><tr><th>Version</th><th>Job Name</th><th>Previous %</th><th>Current %</th><th>Drop</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""


def _build_recovering(analysis):
    jobs = analysis.get("recovering_jobs", [])
    if not jobs:
        return f'{_section_header("Recovering Jobs", "recovering")}<p style="color:#6a6a88">No recovering jobs detected.</p>'
    rows = ""
    for j in jobs:
        name = escape(j.get("brief_name", "?"))
        ver = escape(str(j.get("version", "?")))
        prev = j.get("previous_pass_percentage", 0)
        curr = j.get("current_pass_percentage", 0)
        imp = j.get("improvement", curr - prev)
        rows += f'<tr style="background:rgba(0,196,140,0.05)"><td>{ver}</td><td>{name}</td><td>{prev:.1f}%</td><td style="color:#00c48c;font-weight:600">{curr:.1f}%</td><td style="color:#00c48c;font-weight:600">+{abs(imp):.1f}%</td></tr>'
    return f"""{_section_header(f"Recovering Jobs ({len(jobs)})", "recovering")}
<div class="table-wrap"><table>
<thead><tr><th>Version</th><th>Job Name</th><th>Previous %</th><th>Current %</th><th>Improvement</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""


def _build_failure_patterns(analysis):
    patterns = analysis.get("failure_patterns", [])
    if not patterns:
        return f'{_section_header("Failure Patterns", "patterns")}<p style="color:#6a6a88">No failure patterns detected.</p>'
    cards = ""
    for i, p in enumerate(patterns, 1):
        name = escape(p.get("pattern_name", "Unknown"))
        sev = p.get("severity", "medium")
        sc = _severity_color(sev)
        occ = _fmt(p.get("total_occurrences", 0))
        jc = _fmt(p.get("affected_jobs_count", 0))
        cross = '<span class="cross-badge">CROSS-VERSION</span>' if p.get("is_cross_version") else ""
        versions = "".join(_chip(v, "rgba(108,99,255,0.1)", "#6c63ff") for v in p.get("affected_versions", []))
        platforms = "".join(_chip(pl) for pl in p.get("affected_platforms", []))
        cause = escape(p.get("likely_cause", "Unknown"))
        fix = escape(p.get("suggested_fix", "Investigation needed"))
        # Build matching tests list
        matching_tests = p.get("matching_tests", [])
        tests_html = ""
        if matching_tests:
            tests_items = "".join(f'<li style="padding:3px 0;border-bottom:1px solid #2a2a4a;font-size:12px;color:#a0a0b8;word-break:break-all">{escape(t)}</li>' for t in matching_tests[:20])
            more_tests = f'<li style="padding:3px 0;font-size:12px;color:#6a6a88">...and {len(matching_tests) - 20} more</li>' if len(matching_tests) > 20 else ""
            tests_html = f"""<details style="margin-top:10px">
  <summary style="cursor:pointer;color:#6c63ff;font-size:13px;font-weight:500">Matching test names ({len(matching_tests)})</summary>
  <ul style="list-style:none;padding:8px 0 0 0;margin:0">{tests_items}{more_tests}</ul>
</details>"""

        # Build affected runs drill-down
        runs = p.get("affected_runs", [])
        runs_html = ""
        if runs:
            run_rows = ""
            for r in runs[:30]:
                ts = escape(r.get("timestamp", "")[:16].replace("T", " "))
                job = escape(r.get("brief_name", r.get("job", "?")))
                ver = escape(r.get("version", "?"))
                cluster = escape(r.get("cluster", "?"))
                url = r.get("url", "")
                matched = escape(r.get("matched_test", ""))
                tf = r.get("test_failures", 0)
                infra = '<span style="color:#ff9f43;font-weight:600;margin-left:4px">INFRA</span>' if r.get("infrastructure_failure") else ""
                link = f'<a href="{escape(url)}" target="_blank" rel="noopener" style="color:#6c63ff;text-decoration:none">View Logs</a>' if url else "—"
                run_rows += f"""<tr>
  <td style="color:#a0a0b8;white-space:nowrap">{ts}</td>
  <td>{ver}</td>
  <td style="max-width:250px;white-space:normal;word-break:break-all">{job}</td>
  <td>{cluster}</td>
  <td style="color:#ff6b6b">{tf}{infra}</td>
  <td style="max-width:300px;white-space:normal;word-break:break-all;font-size:11px;color:#6a6a88">{matched}</td>
  <td>{link}</td>
</tr>"""
            more_runs = f'<tr><td colspan="7" style="color:#6a6a88;text-align:center;padding:8px">...and more runs (showing 30 of {len(runs)}+)</td></tr>' if len(runs) >= 30 else ""
            runs_html = f"""<details style="margin-top:10px">
  <summary style="cursor:pointer;color:#6c63ff;font-size:13px;font-weight:500">Affected runs ({min(len(runs), 30)} shown)</summary>
  <div class="table-wrap" style="margin-top:8px"><table style="font-size:12px">
  <thead><tr><th>Time</th><th>Ver</th><th>Job</th><th>Cluster</th><th>Failures</th><th>Matched Test</th><th>Logs</th></tr></thead>
  <tbody>{run_rows}{more_runs}</tbody></table></div>
</details>"""

        cards += f"""<div class="pattern-card">
  <div class="pattern-header">
    <span class="pattern-name">{i}. {name}</span>
    <span><span class="severity-badge" style="background:rgba({_hex_to_rgb(sc)},0.15);color:{sc}">{sev.upper()}</span> {cross}</span>
  </div>
  <div class="pattern-row"><span>{occ} occurrences</span><span>{jc} affected jobs</span></div>
  <div style="margin:8px 0">Versions: {versions}</div>
  {'<div style="margin:4px 0">Platforms: ' + platforms + '</div>' if platforms else ''}
  <div class="pattern-detail cause-box">Likely cause: {cause}</div>
  <div class="pattern-detail fix-box" style="margin-top:6px">Suggested fix: {fix}</div>
  {tests_html}
  {runs_html}
</div>"""
    return f'{_section_header(f"Failure Patterns ({len(patterns)})", "patterns")}{cards}'


def _build_cross_version(analysis):
    issues = analysis.get("cross_version_issues", [])
    if not issues:
        return f'{_section_header("Cross-Version Issues", "cross-version")}<p style="color:#6a6a88">No cross-version issues detected.</p>'
    rows = ""
    for c in issues:
        pattern = escape(str(c.get("pattern", "?")))
        versions = ", ".join(c.get("versions_affected", []))
        occ = _fmt(c.get("total_occurrences", 0))
        assessment = escape(c.get("assessment", ""))
        rows += f'<tr><td style="max-width:300px;white-space:normal;word-break:break-all">{pattern}</td><td>{escape(versions)}</td><td>{occ}</td><td style="color:#a0a0b8;white-space:normal">{assessment}</td></tr>'
    return f"""{_section_header(f"Cross-Version Issues ({len(issues)})", "cross-version")}
<p style="color:#6a6a88;font-size:13px;margin-bottom:12px">Issues appearing across 3+ versions &mdash; likely infrastructure or test framework problems, not product regressions.</p>
<div class="table-wrap"><table>
<thead><tr><th>Pattern</th><th>Versions</th><th>Occurrences</th><th>Assessment</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""


def _build_cluster_health(analysis):
    clusters = analysis.get("cluster_health", [])
    if not clusters:
        return f'{_section_header("Cluster Health", "clusters")}<p style="color:#6a6a88">No cluster data available.</p>'
    max_failures = max((c.get("total_failures", 0) for c in clusters), default=1) or 1
    rows = ""
    for c in clusters:
        name = escape(c.get("cluster", "?"))
        failures = c.get("total_failures", 0)
        pct = c.get("pct_of_all_failures", 0)
        versions = ", ".join(c.get("versions_affected", []))
        intensity = min(failures / max_failures, 1.0)
        bg = f"rgba(255,107,107,{intensity * 0.12:.2f})"
        rows += f'<tr style="background:{bg}"><td><strong>{name}</strong></td><td>{_fmt(failures)}</td><td>{pct:.1f}%</td><td>{escape(versions)}</td></tr>'
    return f"""{_section_header(f"Cluster Health ({len(clusters)} clusters)", "clusters")}
<div class="table-wrap"><table>
<thead><tr><th>Cluster</th><th>Failures</th><th>% of Total</th><th>Versions Affected</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""


def _build_cost_estimate(analysis):
    cost = analysis.get("cost_estimate")
    if not cost:
        return f'{_section_header("Cost Estimate", "cost")}<p style="color:#6a6a88">No cost data available.</p>'

    total_hours = cost.get("total_failed_duration_hours", 0)
    total_cost = cost.get("estimated_wasted_cost_usd", 0)

    summary = f"""<div class="summary-cards" style="grid-template-columns:repeat(2,1fr);margin-bottom:20px">
  <div class="card"><div class="card-value" style="color:#ffb347">{_fmt(total_hours)}h</div><div class="card-label">Total Failed Compute Hours</div></div>
  <div class="card"><div class="card-value" style="color:#ff6b6b">${_fmt(total_cost)}</div><div class="card-label">Estimated Wasted Cost</div></div>
</div>"""

    by_version = cost.get("by_version", [])
    ver_rows = ""
    for v in by_version:
        ver_rows += f'<tr><td><strong>{escape(str(v.get("version", "?")))}</strong></td><td>{_fmt(v.get("failed_hours", 0))}h</td><td>${_fmt(v.get("estimated_cost", 0))}</td></tr>'

    top_jobs = cost.get("top_costly_jobs", [])[:10]
    job_rows = ""
    for j in top_jobs:
        job_rows += f'<tr><td>{escape(str(j.get("version", "?")))}</td><td>{escape(j.get("brief_name", "?"))}</td><td>{j.get("failed_runs", 0)}</td><td>{_fmt(j.get("total_hours", 0))}h</td><td style="color:#ff6b6b;font-weight:600">${_fmt(j.get("estimated_cost", 0))}</td></tr>'

    # Chart data
    chart_labels = json.dumps([v.get("version", "?") for v in by_version])
    chart_data = json.dumps([round(v.get("estimated_cost", 0), 2) for v in by_version])
    palette = ["#6c63ff", "#00c48c", "#ff6b6b", "#ffb347", "#54a0ff", "#ff9ff3", "#feca57", "#48dbfb", "#ff9f43", "#c8d6e5"]
    chart_colors = json.dumps(palette[:len(by_version)])

    return f"""{_section_header("Cost Estimate", "cost")}
{summary}
<div class="charts-row">
  <div class="table-wrap"><table>
    <thead><tr><th>Version</th><th>Failed Hours</th><th>Est. Cost</th></tr></thead>
    <tbody>{ver_rows}</tbody></table></div>
  <div class="chart-container"><div class="chart-wrap"><canvas id="costChart"></canvas></div></div>
</div>
<div class="table-wrap"><table>
<thead><tr><th>Version</th><th>Job Name</th><th>Failed Runs</th><th>Hours</th><th>Est. Cost</th></tr></thead>
<tbody>{job_rows}</tbody></table></div>
<script>
new Chart(document.getElementById('costChart').getContext('2d'), {{
  type:'doughnut',
  data:{{labels:{chart_labels},datasets:[{{data:{chart_data},backgroundColor:{chart_colors},borderColor:'#1e1e36',borderWidth:2}}]}},
  options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{position:'right',labels:{{color:'#a0a0b8',padding:10,font:{{size:11}}}}}},tooltip:{{callbacks:{{label:c=>' $'+c.parsed.toFixed(0)}}}}}}}}
}});
</script>"""


def _build_trends(analysis):
    trends = analysis.get("trends", {})
    improving = trends.get("improving_versions", [])
    degrading = trends.get("degrading_versions", [])
    stable = trends.get("stable_versions", [])

    def items_html(lst, color, arrow):
        if not lst:
            return '<div class="trend-item" style="color:#6a6a88">None detected</div>'
        html = ""
        for v in lst:
            if isinstance(v, dict):
                ver = v.get("version", "?")
                ch = v.get("change", 0)
                sign = "+" if ch >= 0 else ""
                html += f'<div class="trend-item" style="color:{color}">{arrow} {escape(str(ver))} ({sign}{ch:.1f}%)</div>'
            else:
                html += f'<div class="trend-item" style="color:#a0a0b8">{escape(str(v))}</div>'
        return html

    return f"""{_section_header("Trends (7-Day)", "trends")}
<div class="trend-section">
  <div class="trend-card"><h3 style="color:#00c48c">Improving</h3>{items_html(improving, '#00c48c', '&#9650;')}</div>
  <div class="trend-card"><h3 style="color:#ff6b6b">Degrading</h3>{items_html(degrading, '#ff6b6b', '&#9660;')}</div>
  <div class="trend-card"><h3>Stable</h3>{items_html(stable, '#a0a0b8', '&#8212;')}</div>
</div>"""


def _build_ai_analysis(analysis):
    ai = analysis.get("ai_analysis")
    if not ai:
        return ""
    return f'{_section_header("AI Analysis", "ai-analysis")}<div class="ai-box">{escape(str(ai))}</div>'


def _build_footer():
    now = datetime.now(tz=__import__("datetime").timezone.utc).strftime("%b %-d, %Y %H:%M UTC")
    return f"""<div class="footer">
  Generated by OpenShift CI Monitor &middot; {now}<br>
  <a href="http://localhost:8080" style="color:#6c63ff;text-decoration:none">Dashboard</a>
</div>"""


def _build_html(analysis):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>OpenShift CI Report &mdash; {escape(analysis.get("report_date", ""))}</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📊</text></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
{_build_css()}
</head>
<body>
<div class="container">
{_build_header(analysis)}
{_build_toc()}
{_build_summary_cards(analysis)}
{_build_version_table(analysis)}
{_build_version_chart(analysis)}
{_build_newly_failing(analysis)}
{_build_recovering(analysis)}
{_build_failure_patterns(analysis)}
{_build_cross_version(analysis)}
{_build_cluster_health(analysis)}
{_build_cost_estimate(analysis)}
{_build_trends(analysis)}
{_build_ai_analysis(analysis)}
{_build_footer()}
</div>
</body>
</html>"""


def generate_report(analysis, output_dir="docs/reports"):
    """Generate HTML report. Returns path to the generated file."""
    date = analysis.get("report_date", datetime.now().strftime("%Y-%m-%d"))
    filename = f"report-{date}.html"
    filepath = os.path.join(output_dir, filename)
    os.makedirs(output_dir, exist_ok=True)
    html = _build_html(analysis)
    with open(filepath, "w") as f:
        f.write(html)
    return filepath


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate CI analysis HTML report")
    parser.add_argument("--analysis-file", required=True, help="Path to analysis JSON")
    parser.add_argument("--output-dir", default="docs/reports", help="Output directory")
    args = parser.parse_args()

    with open(args.analysis_file) as f:
        analysis_data = json.load(f)

    path = generate_report(analysis_data, args.output_dir)
    print(f"Report generated: {path}")
