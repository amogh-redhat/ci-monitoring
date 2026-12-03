#!/usr/bin/env python3
"""CI Monitoring Agent — fetches data, runs analysis, and sends Slack reports."""

import argparse
import json
import logging
import os
import subprocess
import sys
from datetime import datetime, timezone

log = logging.getLogger("ci-agent")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
DEFAULT_DATA_DIR = os.path.join(PROJECT_DIR, "docs", "data")
CONFIG_PATH = os.path.join(PROJECT_DIR, "agent_config.json")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)


def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH) as f:
            return json.load(f)
    return {}


def save_config(config):
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)


def fetch_data(data_dir, versions=None):
    log.info("Fetching fresh data from Sippy...")
    cmd = [sys.executable, "-I", os.path.join(SCRIPT_DIR, "fetch_sippy_data.py"), "--output-dir", data_dir]
    if versions:
        cmd += ["--versions"] + versions
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log.error("Data fetch failed:\n%s", result.stderr)
        return False
    log.info("Data fetch complete.")
    return True


def run_analysis(data_dir, claude_api_key=None):
    log.info("Running analysis...")
    from analyze import run_analysis as _analyze, run_ai_analysis
    analysis = _analyze(data_dir)
    if claude_api_key:
        log.info("Running Claude AI analysis...")
        analysis["ai_analysis"] = run_ai_analysis(analysis, claude_api_key)
    return analysis


def generate_html_report(analysis, report_dir=None):
    log.info("Generating HTML report...")
    from report_generator import generate_report
    if report_dir is None:
        report_dir = os.path.join(PROJECT_DIR, "docs", "reports")
    path = generate_report(analysis, report_dir)
    log.info("Report generated: %s", path)
    return path


def send_report(analysis, webhook_url, report_url=None, alert_thresholds=None, mention_user_id=None):
    log.info("Sending Slack report...")
    from slack_reporter import send_slack_report
    ok = send_slack_report(analysis, webhook_url, report_url=report_url, compact=bool(report_url),
                           alert_thresholds=alert_thresholds, mention_user_id=mention_user_id)
    if ok:
        log.info("Slack report sent successfully.")
    else:
        log.error("Failed to send Slack report.")
    return ok


def cmd_setup(args):
    """Interactive setup for the agent."""
    config = load_config()

    print("\n=== CI Monitoring Agent Setup ===\n")

    webhook = input(f"Slack webhook URL [{config.get('slack_webhook_url', '')}]: ").strip()
    if webhook:
        config["slack_webhook_url"] = webhook

    api_key = input(f"Claude API key (optional, press Enter to skip) [{('***' + config['claude_api_key'][-4:]) if config.get('claude_api_key') else ''}]: ").strip()
    if api_key:
        config["claude_api_key"] = api_key
    elif api_key == "" and "claude_api_key" not in config:
        config["claude_api_key"] = None

    config["data_dir"] = input(f"Data directory [{config.get('data_dir', DEFAULT_DATA_DIR)}]: ").strip() or config.get("data_dir", DEFAULT_DATA_DIR)

    versions_input = input(f"Versions to monitor (comma-separated) [{','.join(config.get('versions', []))}]: ").strip()
    if versions_input:
        config["versions"] = [v.strip() for v in versions_input.split(",")]

    save_config(config)
    print(f"\nConfig saved to {CONFIG_PATH}")
    print("Run 'python agent.py run' to execute the agent.")


def cmd_run(args):
    """Run the full agent pipeline: fetch → analyze → report."""
    config = load_config()

    data_dir = args.data_dir or config.get("data_dir", DEFAULT_DATA_DIR)
    webhook_url = args.webhook_url or os.environ.get("SLACK_WEBHOOK_URL") or config.get("slack_webhook_url")
    claude_api_key = args.claude_api_key or os.environ.get("CLAUDE_API_KEY") or config.get("claude_api_key")
    versions = args.versions or config.get("versions")

    if not args.skip_fetch:
        if not fetch_data(data_dir, versions):
            if not args.force:
                log.error("Data fetch failed. Use --force to continue with existing data.")
                sys.exit(1)
            log.warning("Continuing with existing data despite fetch failure.")

    analysis = run_analysis(data_dir, claude_api_key)

    if args.save_report:
        report_path = os.path.join(PROJECT_DIR, "last_report.json")
        with open(report_path, "w") as f:
            json.dump(analysis, f, indent=2, default=str)
        log.info("Report saved to %s", report_path)

    report_url = args.report_url or os.environ.get("REPORT_URL") or "http://localhost:8080/reports/"
    try:
        html_path = generate_html_report(analysis)
        log.info("Report URL: %s", report_url)
    except Exception as e:
        log.warning("Could not generate HTML report: %s", e)
        report_url = None

    if args.print_summary:
        print_summary(analysis)
        if report_url:
            print(f"\n📄 Full report: {report_url}")

    if webhook_url and not args.no_slack:
        alert_thresholds = config.get("alert_thresholds")
        mention_user_id = config.get("slack_mention_user_id")
        send_report(analysis, webhook_url, report_url=report_url,
                    alert_thresholds=alert_thresholds, mention_user_id=mention_user_id)
    elif not args.print_summary and not args.no_slack:
        log.warning("No Slack webhook configured. Use --webhook-url or run 'agent.py setup'.")
        print_summary(analysis)


def cmd_analyze_only(args):
    """Run analysis without fetching or sending."""
    config = load_config()
    data_dir = args.data_dir or config.get("data_dir", DEFAULT_DATA_DIR)
    claude_api_key = args.claude_api_key or config.get("claude_api_key")
    analysis = run_analysis(data_dir, claude_api_key)
    if args.output:
        with open(args.output, "w") as f:
            json.dump(analysis, f, indent=2, default=str)
        log.info("Analysis written to %s", args.output)
    else:
        print(json.dumps(analysis, indent=2, default=str))


def print_summary(analysis):
    """Print a human-readable summary to stdout."""
    h = analysis["overall_health"]
    icon = {"healthy": "🟢", "warning": "🟡", "critical": "🔴"}.get(h["status"], "⚪")

    print(f"\n{icon} OpenShift CI Report — {analysis['report_date']}")
    print("=" * 55)
    print(f"Overall: {h['avg_pass_rate']:.1f}% pass rate | {h['total_jobs']:,} jobs | {h['total_failing']:,} failing")
    print()

    print("Version Summary:")
    print(f"  {'Version':<8} {'Pass%':>7} {'Failing':>8} {'Trend':>10}")
    for v in analysis["version_summary"]:
        trend_str = ""
        wc = v.get("week_change")
        if wc is not None and abs(wc) > 0.1:
            trend_str = f"{'↑' if wc > 0 else '↓'} {wc:+.1f}%"
        else:
            trend_str = "→ stable"
        print(f"  {v['version']:<8} {v['pass_rate']:>6.1f}% {v['failing_jobs']:>8} {trend_str:>10}")
    print()

    if analysis.get("newly_failing_jobs"):
        print(f"🚨 Newly Failing ({len(analysis['newly_failing_jobs'])} jobs):")
        for j in analysis["newly_failing_jobs"][:5]:
            print(f"  • {j['brief_name']} ({j['version']}): {j['previous_pass_percentage']:.0f}% → {j['current_pass_percentage']:.0f}%")
        print()

    if analysis.get("failure_patterns"):
        print(f"🔍 Top Failure Patterns:")
        for p in analysis["failure_patterns"][:5]:
            print(f"  • {p['pattern_name']} ({p['severity'].upper()}) — {p['total_occurrences']} hits, {p['affected_jobs_count']} jobs")
            print(f"    Fix: {p['suggested_fix']}")
        print()

    cost = analysis.get("cost_estimate", {})
    if cost.get("total_failed_duration_hours"):
        print(f"💰 Wasted: {cost['total_failed_duration_hours']:.0f}h compute ≈ ${cost['estimated_wasted_cost_usd']:,.0f}")
        print()

    if analysis.get("ai_analysis"):
        print("🤖 AI Analysis:")
        print(f"  {analysis['ai_analysis'][:500]}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="OpenShift CI Monitoring Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  setup          Interactive configuration
  run            Fetch data, analyze, and send report
  analyze        Run analysis only (no fetch, no send)

Examples:
  python agent.py setup
  python agent.py run
  python agent.py run --skip-fetch --print-summary
  python agent.py analyze --output report.json
  python agent.py run --webhook-url https://hooks.slack.com/...
        """,
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("setup", help="Interactive setup")

    run_p = sub.add_parser("run", help="Run full pipeline")
    run_p.add_argument("--data-dir", help="Data directory")
    run_p.add_argument("--webhook-url", help="Slack webhook URL (or set SLACK_WEBHOOK_URL env var)")
    run_p.add_argument("--claude-api-key", help="Claude API key for AI analysis")
    run_p.add_argument("--report-url", help="URL where the HTML report is hosted (default: localhost)")
    run_p.add_argument("--versions", nargs="+", help="Versions to monitor (e.g. 5.1 5.0 4.23)")
    run_p.add_argument("--skip-fetch", action="store_true", help="Skip data fetching")
    run_p.add_argument("--force", action="store_true", help="Continue even if fetch fails")
    run_p.add_argument("--save-report", action="store_true", help="Save report JSON to last_report.json")
    run_p.add_argument("--print-summary", action="store_true", help="Print summary to stdout")
    run_p.add_argument("--no-slack", action="store_true", help="Skip sending Slack report")

    analyze_p = sub.add_parser("analyze", help="Run analysis only")
    analyze_p.add_argument("--data-dir", help="Data directory")
    analyze_p.add_argument("--claude-api-key", help="Claude API key")
    analyze_p.add_argument("--output", "-o", help="Output file (default: stdout)")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    if args.command == "setup":
        cmd_setup(args)
    elif args.command == "run":
        cmd_run(args)
    elif args.command == "analyze":
        cmd_analyze_only(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
