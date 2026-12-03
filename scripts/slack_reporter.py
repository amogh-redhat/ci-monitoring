#!/usr/bin/env python3
"""Build and send OpenShift CI daily reports to Slack via webhook."""

import json
import logging
import sys
import time
from datetime import datetime

import requests
from requests.adapters import HTTPAdapter, Retry

log = logging.getLogger("slack-reporter")

MAX_BLOCKS_PER_MESSAGE = 50
MAX_TEXT_LENGTH = 2900


def _escape(text):
    """Escape Slack mrkdwn special characters."""
    if not text:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fmt_num(n):
    """Format a number with comma separators."""
    if isinstance(n, float):
        return f"{n:,.1f}"
    return f"{n:,}"


def _trend_arrow(trend, change=None):
    if trend == "improving":
        arrow = "↑"
    elif trend == "degrading":
        arrow = "↓"
    else:
        arrow = "→"
    if change is not None:
        sign = "+" if change >= 0 else ""
        return f"{arrow} {sign}{change:.1f}%"
    return arrow


def _health_emoji(status):
    return {"healthy": "🟢", "warning": "🟡", "critical": "🔴"}.get(status, "⚪")


def _header_block(text):
    return {"type": "header", "text": {"type": "plain_text", "text": text[:150], "emoji": True}}


def _section(text):
    if len(text) > MAX_TEXT_LENGTH:
        text = text[: MAX_TEXT_LENGTH - 3] + "..."
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _divider():
    return {"type": "divider"}


def _context(text):
    return {"type": "context", "elements": [{"type": "mrkdwn", "text": text[:3000]}]}


def _build_header(analysis):
    report_date = analysis.get("report_date", "")
    try:
        dt = datetime.strptime(report_date, "%Y-%m-%d")
        date_str = dt.strftime("%B %-d, %Y")
    except (ValueError, TypeError):
        date_str = report_date or "Unknown"
    return _header_block(f"🔬 OpenShift CI Daily Report — {date_str}")


def _build_overall_health(analysis):
    health = analysis.get("overall_health", {})
    status = health.get("status", "unknown")
    emoji = _health_emoji(status)
    label = status.upper()
    rate = _fmt_num(health.get("avg_pass_rate", 0))
    total = _fmt_num(health.get("total_jobs", 0))
    failing = _fmt_num(health.get("total_failing", 0))
    infra = _fmt_num(health.get("total_infra_failures", 0))
    text = (
        f"{emoji} *Overall Health: {label}*\n"
        f"Avg Pass Rate: *{rate}%* | Total Jobs: *{total}* | "
        f"Failing: *{failing}* | Infra Failures: *{infra}*"
    )
    return _section(text)


def _build_version_summary(analysis):
    versions = analysis.get("version_summary", [])
    if not versions:
        return None

    lines = ["*📊 Version Summary*\n```"]
    lines.append(f"{'Version':<8} {'Pass Rate':>9} {'Failing':>8} {'Trend':>12}")
    lines.append("-" * 42)
    for v in versions:
        ver = v.get("version", "?")
        rate = f"{v.get('pass_rate', 0):.1f}%"
        failing = str(v.get("failing_jobs", 0))
        trend_str = _trend_arrow(v.get("trend", "stable"), v.get("week_change"))
        lines.append(f"{ver:<8} {rate:>9} {failing:>8} {trend_str:>12}")
    lines.append("```")
    return _section("\n".join(lines))


def _build_newly_failing(analysis):
    jobs = analysis.get("newly_failing_jobs", [])
    if not jobs:
        return None

    lines = ["*🚨 Newly Failing Jobs*"]
    for j in jobs[:5]:
        name = _escape(j.get("brief_name", "?"))
        ver = j.get("version", "?")
        prev = j.get("previous_pass_percentage", 0)
        curr = j.get("current_pass_percentage", 0)
        drop = j.get("drop", prev - curr)
        lines.append(f"• *{name}* ({ver}): {prev:.0f}% → {curr:.0f}% (↓{abs(drop):.0f}%)")
    remaining = len(jobs) - 5
    if remaining > 0:
        lines.append(f"_...and {remaining} more_")
    return _section("\n".join(lines))


def _build_recovering(analysis):
    jobs = analysis.get("recovering_jobs", [])
    if not jobs:
        return None

    lines = ["*✅ Recovering Jobs*"]
    for j in jobs[:5]:
        name = _escape(j.get("brief_name", "?"))
        ver = j.get("version", "?")
        prev = j.get("previous_pass_percentage", 0)
        curr = j.get("current_pass_percentage", 0)
        imp = j.get("improvement", curr - prev)
        lines.append(f"• *{name}* ({ver}): {prev:.0f}% → {curr:.0f}% (↑{abs(imp):.0f}%)")
    remaining = len(jobs) - 5
    if remaining > 0:
        lines.append(f"_...and {remaining} more_")
    return _section("\n".join(lines))


def _build_failure_patterns(analysis):
    patterns = analysis.get("failure_patterns", [])
    if not patterns:
        return None

    blocks = [_section("*🔍 Top Failure Patterns*")]
    for i, p in enumerate(patterns[:5], 1):
        name = _escape(p.get("pattern_name", "Unknown"))
        severity = p.get("severity", "medium").upper()
        occurrences = _fmt_num(p.get("total_occurrences", 0))
        job_count = _fmt_num(p.get("affected_jobs_count", 0))
        versions = ", ".join(p.get("affected_versions", [])[:5])
        cause = _escape(p.get("likely_cause", "Unknown"))
        fix = _escape(p.get("suggested_fix", "Investigation needed"))

        text = (
            f"*{i}. {name}* — {severity} severity\n"
            f"   {occurrences} occurrences across {job_count} jobs ({versions})\n"
            f"   💡 Cause: {cause}\n"
            f"   🔧 Fix: {fix}"
        )
        blocks.append(_section(text))
    return blocks


def _build_cross_version(analysis):
    issues = analysis.get("cross_version_issues", [])
    if not issues:
        return None

    lines = ["*🌐 Cross-Version Issues* _(likely infra, not product bugs)_"]
    for issue in issues[:3]:
        pattern = _escape(issue.get("pattern", "?"))
        ver_count = len(issue.get("versions_affected", []))
        occurrences = _fmt_num(issue.get("total_occurrences", 0))
        assessment = _escape(issue.get("assessment", ""))
        lines.append(f"• *{pattern}* — {ver_count} versions, {occurrences} occurrences")
        if assessment:
            lines.append(f"  _{assessment}_")
    return _section("\n".join(lines))


def _build_cluster_health(analysis):
    clusters = analysis.get("cluster_health", [])
    if not clusters:
        return None

    lines = ["*🏗️ Cluster Health*"]
    for c in clusters[:5]:
        name = _escape(c.get("cluster", "?"))
        failures = _fmt_num(c.get("total_failures", 0))
        pct = c.get("pct_of_all_failures", 0)
        versions = ", ".join(c.get("versions_affected", [])[:4])
        lines.append(f"• *{name}*: {failures} failures ({pct:.1f}% of total) — {versions}")
    return _section("\n".join(lines))


def _build_cost_estimate(analysis):
    cost = analysis.get("cost_estimate")
    if not cost:
        return None

    total_hours = _fmt_num(cost.get("total_failed_duration_hours", 0))
    total_cost = _fmt_num(cost.get("estimated_wasted_cost_usd", 0))

    top_jobs = cost.get("top_costly_jobs", [])[:5]
    top_parts = []
    for j in top_jobs:
        name = _escape(j.get("brief_name", "?"))
        ver = j.get("version", "?")
        c = j.get("estimated_cost", 0)
        top_parts.append(f"{name} ({ver}) ${c:,.0f}")
    top_str = " | ".join(top_parts) if top_parts else "N/A"

    text = (
        f"*💰 Estimated Wasted Resources* _(failed jobs only)_\n"
        f"Total failed compute: *{total_hours} hours* | Est. cost: *~${total_cost}*\n"
        f"Top costly: {top_str}"
    )
    return _section(text)


def _build_trends(analysis):
    trends = analysis.get("trends")
    if not trends:
        return None

    improving = trends.get("improving_versions", [])
    degrading = trends.get("degrading_versions", [])
    stable = trends.get("stable_versions", [])

    imp_str = ", ".join(f"{v['version']} (+{v['change']:.1f}%)" for v in improving[:5]) or "None"
    deg_str = ", ".join(f"{v['version']} ({v['change']:.1f}%)" for v in degrading[:5]) or "None"
    stb_str = ", ".join(v.get("version", "?") if isinstance(v, dict) else str(v) for v in stable[:6]) or "None"

    text = (
        f"*📈 Trends (7-day)*\n"
        f"Improving: {imp_str}\n"
        f"Degrading: {deg_str}\n"
        f"Stable: {stb_str}"
    )
    return _section(text)


def _build_ai_analysis(analysis):
    ai = analysis.get("ai_analysis")
    if not ai:
        return None

    text = f"*🤖 AI Analysis*\n{_escape(str(ai))}"
    if len(text) > MAX_TEXT_LENGTH:
        text = text[: MAX_TEXT_LENGTH - 3] + "..."
    return _section(text)


def _build_footer(analysis):
    updated = analysis.get("data_last_updated", "")
    try:
        dt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
        updated_str = dt.strftime("%b %-d, %Y %H:%M UTC")
    except (ValueError, TypeError, AttributeError):
        updated_str = updated or "Unknown"
    return _context(f"📎 Dashboard: http://localhost:8080 | Data updated: {updated_str}")


def build_report_blocks(analysis):
    """Build Slack Block Kit blocks from analysis dict."""
    blocks = []

    blocks.append(_build_header(analysis))
    blocks.append(_build_overall_health(analysis))
    blocks.append(_divider())

    version_block = _build_version_summary(analysis)
    if version_block:
        blocks.append(version_block)
        blocks.append(_divider())

    newly_failing = _build_newly_failing(analysis)
    if newly_failing:
        blocks.append(newly_failing)
        blocks.append(_divider())

    recovering = _build_recovering(analysis)
    if recovering:
        blocks.append(recovering)
        blocks.append(_divider())

    patterns = _build_failure_patterns(analysis)
    if patterns:
        blocks.extend(patterns)
        blocks.append(_divider())

    cross_version = _build_cross_version(analysis)
    if cross_version:
        blocks.append(cross_version)
        blocks.append(_divider())

    cluster = _build_cluster_health(analysis)
    if cluster:
        blocks.append(cluster)
        blocks.append(_divider())

    cost = _build_cost_estimate(analysis)
    if cost:
        blocks.append(cost)
        blocks.append(_divider())

    trends = _build_trends(analysis)
    if trends:
        blocks.append(trends)
        blocks.append(_divider())

    ai = _build_ai_analysis(analysis)
    if ai:
        blocks.append(ai)
        blocks.append(_divider())

    blocks.append(_build_footer(analysis))

    # Strip trailing divider before footer
    if len(blocks) >= 2 and blocks[-2].get("type") == "divider":
        del blocks[-2]

    return blocks


def _send_webhook(webhook_url, payload, retries=3):
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=Retry(total=retries, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504]))
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    resp = session.post(webhook_url, json=payload, timeout=30)
    if resp.status_code != 200 or resp.text != "ok":
        log.error("Slack webhook returned %s: %s", resp.status_code, resp.text[:200])
        return False
    return True


def _build_alerts(analysis, thresholds=None):
    """Build alert blocks for jobs breaching configured thresholds."""
    if not thresholds:
        return None
    critical_rate = thresholds.get("critical_pass_rate", 50)
    warning_rate = thresholds.get("warning_pass_rate", 70)
    monitor_tiers = set(thresholds.get("monitor_tiers", ["blocking", "informing"]))
    if not monitor_tiers:
        return None

    alerts = []
    jobs_by_version = analysis.get("jobs_by_version", {})
    for ver, jobs in jobs_by_version.items():
        for j in jobs:
            tier = j.get("tier", "unknown")
            if tier not in monitor_tiers:
                continue
            rate = j.get("p", 100)
            if rate < warning_rate and j.get("r", 0) >= 3:
                level = "critical" if rate < critical_rate else "warning"
                alerts.append({
                    "name": j.get("n", "?"),
                    "version": ver,
                    "rate": rate,
                    "tier": tier,
                    "level": level,
                })
    if not alerts:
        return None

    alerts.sort(key=lambda a: a["rate"])
    critical_count = sum(1 for a in alerts if a["level"] == "critical")
    warning_count = sum(1 for a in alerts if a["level"] == "warning")

    emoji = "🚨" if critical_count else "⚠️"
    header = f"{emoji} *ALERT: {len(alerts)} monitored jobs below threshold*"
    parts = []
    if critical_count:
        parts.append(f"🔴 {critical_count} critical (<{critical_rate}%)")
    if warning_count:
        parts.append(f"🟡 {warning_count} warning (<{warning_rate}%)")
    header += f"\n{' | '.join(parts)}"

    lines = [header, ""]
    for a in alerts[:5]:
        icon = "🔴" if a["level"] == "critical" else "🟡"
        name = _escape(a["name"])
        lines.append(f"{icon} *{name}* ({a['version']}, {a['tier']}): {a['rate']:.0f}%")
    if len(alerts) > 5:
        lines.append(f"_...and {len(alerts) - 5} more in full report_")

    return _section("\n".join(lines))


def build_compact_blocks(analysis, report_url=None, alert_thresholds=None, mention_user_id=None):
    """Build a compact Slack summary with a link to the full report."""
    blocks = []

    blocks.append(_build_header(analysis))

    if mention_user_id:
        blocks.append(_section(f"<@{mention_user_id}> please review the CI report analysis for today."))

    alert_block = _build_alerts(analysis, alert_thresholds)
    if alert_block:
        blocks.append(alert_block)
        blocks.append(_divider())

    blocks.append(_build_overall_health(analysis))
    blocks.append(_divider())

    # Compact version summary — just the table
    version_block = _build_version_summary(analysis)
    if version_block:
        blocks.append(version_block)
        blocks.append(_divider())

    # Top 3 newly failing only
    jobs = analysis.get("newly_failing_jobs", [])
    if jobs:
        lines = [f"*🚨 Newly Failing Jobs ({len(jobs)} total)*"]
        for j in jobs[:3]:
            name = _escape(j.get("brief_name", "?"))
            ver = j.get("version", "?")
            prev = j.get("previous_pass_percentage", 0)
            curr = j.get("current_pass_percentage", 0)
            lines.append(f"• *{name}* ({ver}): {prev:.0f}% → {curr:.0f}%")
        if len(jobs) > 3:
            lines.append(f"_...and {len(jobs) - 3} more in full report_")
        blocks.append(_section("\n".join(lines)))
        blocks.append(_divider())

    # Top 3 failure patterns — one-liners
    patterns = analysis.get("failure_patterns", [])
    if patterns:
        lines = [f"*🔍 Top Failure Patterns ({len(patterns)} total)*"]
        for p in patterns[:3]:
            name = _escape(p.get("pattern_name", "?"))
            sev = p.get("severity", "medium").upper()
            occ = _fmt_num(p.get("total_occurrences", 0))
            lines.append(f"• *{name}* ({sev}) — {occ} occurrences")
        blocks.append(_section("\n".join(lines)))
        blocks.append(_divider())

    # Cost one-liner
    cost = analysis.get("cost_estimate")
    if cost:
        hours = _fmt_num(cost.get("total_failed_duration_hours", 0))
        usd = _fmt_num(cost.get("estimated_wasted_cost_usd", 0))
        blocks.append(_section(f"*💰 Wasted Resources:* {hours} hours ≈ ${usd}"))
        blocks.append(_divider())

    # Report and dashboard links
    if report_url:
        blocks.append(_section(
            f"📄 *<{report_url}|View Full Report>*\n"
            f"📊 *<http://localhost:8080|Dashboard>* — complete history & past reports"
        ))
    else:
        blocks.append(_build_footer(analysis))

    # Strip trailing divider before last block
    if len(blocks) >= 2 and blocks[-2].get("type") == "divider":
        del blocks[-2]

    return blocks


def send_slack_report(analysis, webhook_url, report_url=None, compact=True, alert_thresholds=None, mention_user_id=None):
    """Build and send the report to Slack. Returns True if all messages succeeded."""
    if compact and report_url:
        blocks = build_compact_blocks(analysis, report_url, alert_thresholds=alert_thresholds, mention_user_id=mention_user_id)
    else:
        blocks = build_report_blocks(analysis)
    log.info("Built %d blocks for Slack report", len(blocks))

    chunks = []
    current_chunk = []
    for block in blocks:
        current_chunk.append(block)
        if len(current_chunk) >= MAX_BLOCKS_PER_MESSAGE:
            chunks.append(current_chunk)
            current_chunk = []
    if current_chunk:
        chunks.append(current_chunk)

    all_ok = True
    for i, chunk in enumerate(chunks):
        log.info("Sending message %d/%d (%d blocks)...", i + 1, len(chunks), len(chunk))
        payload = {"blocks": chunk}
        if not _send_webhook(webhook_url, payload):
            all_ok = False
        if i < len(chunks) - 1:
            time.sleep(1)

    if all_ok:
        log.info("Slack report sent successfully")
    else:
        log.error("One or more Slack messages failed to send")
    return all_ok


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Send CI analysis report to Slack")
    parser.add_argument("--analysis-file", required=True, help="Path to analysis JSON file")
    parser.add_argument("--webhook-url", required=True, help="Slack incoming webhook URL")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    with open(args.analysis_file) as f:
        analysis = json.load(f)

    ok = send_slack_report(analysis, args.webhook_url)
    sys.exit(0 if ok else 1)
