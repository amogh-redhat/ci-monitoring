#!/usr/bin/env python3
"""Analysis engine for OpenShift CI monitoring. Reads Sippy JSON data and produces actionable insights."""

import argparse
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

KNOWN_PATTERNS = {
    "[sig-sippy] openshift-tests should work": {
        "name": "Test Framework Failure",
        "cause": "OpenShift test infrastructure issue — the test runner itself failed",
        "fix": "Check openshift-tests binary and test infrastructure pods. This is usually transient.",
    },
    "[sig-sippy] infrastructure should work": {
        "name": "Infrastructure Check Failure",
        "cause": "Cluster infrastructure components not healthy",
        "fix": "Check cloud provider quotas, node provisioning, and core operator health.",
    },
    "Run multi-stage step": {
        "name": "Multi-Stage Step Failure",
        "cause": "CI step execution failure — the test step itself couldn't execute",
        "fix": "Check step configuration in ci-operator config. May be a transient infra issue.",
    },
    "ImagePullNeverCompletes": {
        "name": "Image Pull Timeout",
        "cause": "Container images couldn't be pulled in time — registry or network issue",
        "fix": "Check image registry availability, pull secrets, and image mirror configuration.",
    },
    "[sig-network]": {
        "name": "Network Test Failures",
        "cause": "Networking component regression or flake",
        "fix": "Check recent OVN/SDN changes in the payload. Review network operator logs.",
    },
    "[sig-auth]": {
        "name": "Authentication Test Failures",
        "cause": "Auth/OAuth component issue",
        "fix": "Review recent auth operator and OAuth server changes.",
    },
    "[sig-storage]": {
        "name": "Storage Test Failures",
        "cause": "Storage/CSI driver issue",
        "fix": "Check CSI driver pods and storage operator. Review recent storage changes.",
    },
    "[sig-node]": {
        "name": "Node Lifecycle Failures",
        "cause": "Node provisioning, kubelet, or machine-config issue",
        "fix": "Check MCO logs, kubelet status, and node readiness conditions.",
    },
    "[sig-apps]": {
        "name": "Application Lifecycle Failures",
        "cause": "Deployment/StatefulSet/DaemonSet management issue",
        "fix": "Check kube-controller-manager and app operator logs.",
    },
    "[sig-cli]": {
        "name": "CLI/oc Test Failures",
        "cause": "OpenShift CLI regression",
        "fix": "Review recent oc/kubectl changes.",
    },
    "NodeNotReady": {
        "name": "Node Not Ready",
        "cause": "Cluster nodes failed to become ready",
        "fix": "Check cloud provider capacity, instance launch errors, and kubelet logs.",
    },
    "ClusterOperatorDegraded": {
        "name": "Cluster Operator Degraded",
        "cause": "One or more cluster operators entered degraded state",
        "fix": "Check operator logs and conditions. Identify which specific operator degraded.",
    },
    "pods should be running and ready": {
        "name": "Pod Readiness Failures",
        "cause": "Critical pods not reaching ready state",
        "fix": "Check pod events, resource limits, and node capacity.",
    },
    "install should succeed": {
        "name": "Cluster Install Failure",
        "cause": "Cluster installation did not complete successfully",
        "fix": "Check installer logs, cloud credentials, and infrastructure provisioning.",
    },
}

SIG_RE = re.compile(r"\[sig-([a-zA-Z0-9_-]+)\]")
_COMPONENT_RE = re.compile(r"periodic-ci-(?:openshift|kubernetes(?:-sigs)?)-(.+?)-(release-|main-|master-|nightly-)")

CLOUD_COSTS = {
    "aws": 0.192,
    "gcp": 0.166,
    "azure": 0.192,
    "metal": 0.10,
    "vsphere": 0.15,
    "openstack": 0.14,
    "ovirt": 0.14,
    "libvirt": 0.10,
    "nutanix": 0.15,
    "ibmcloud": 0.18,
    "alibabacloud": 0.16,
    "default": 0.17,
}

TOPOLOGY_NODES = {
    "ha": 6,
    "single": 1,
    "compact": 3,
    "external": 6,
    "default": 6,
}


def _load_json(path):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def _extract_variant(variants, key):
    if not variants:
        return None
    prefix = f"{key}:"
    for v in variants:
        if v.startswith(prefix):
            return v[len(prefix):]
    return None


def _match_pattern(test_name):
    for key, info in KNOWN_PATTERNS.items():
        if key in test_name:
            return key, info
    m = SIG_RE.search(test_name)
    if m:
        sig = m.group(1)
        return f"[sig-{sig}]", {
            "name": f"sig-{sig} Test Failures",
            "cause": f"Failures in the {sig} test suite",
            "fix": f"Review recent changes in the {sig} area and check operator logs.",
        }
    return None, None


def _version_sort_key(v):
    parts = v.split(".")
    return tuple(int(p) for p in parts)


# ---------------------------------------------------------------------------
# Core analysis sections
# ---------------------------------------------------------------------------

def _compute_overall_health(versions_data):
    summary = versions_data.get("summary", {})
    total_jobs = 0
    total_failing = 0
    total_infra = 0
    weighted_rate = 0.0

    for s in summary.values():
        tj = s.get("total_jobs", 0)
        total_jobs += tj
        total_failing += s.get("failing_jobs", 0)
        total_infra += s.get("infrastructure_failures", 0)
        weighted_rate += s.get("pass_rate", 0) * tj

    avg_rate = round(weighted_rate / total_jobs, 2) if total_jobs else 0
    if avg_rate >= 85:
        status = "healthy"
    elif avg_rate >= 60:
        status = "warning"
    else:
        status = "critical"

    return {
        "status": status,
        "avg_pass_rate": avg_rate,
        "total_jobs": total_jobs,
        "total_failing": total_failing,
        "total_infra_failures": total_infra,
    }


def _compute_version_summary(versions_data, history_data):
    summary = versions_data.get("summary", {})
    versions = versions_data.get("versions", [])
    snapshots = (history_data or {}).get("snapshots", [])
    snapshots_sorted = sorted(snapshots, key=lambda s: s["date"])

    result = []
    for v in versions:
        s = summary.get(v, {})
        week_change = _week_change(v, snapshots_sorted)
        if week_change is not None:
            if week_change > 2:
                trend = "improving"
            elif week_change < -2:
                trend = "degrading"
            else:
                trend = "stable"
        else:
            trend = "unknown"

        result.append({
            "version": v,
            "total_jobs": s.get("total_jobs", 0),
            "pass_rate": s.get("pass_rate", 0),
            "failing_jobs": s.get("failing_jobs", 0),
            "infra_failures": s.get("infrastructure_failures", 0),
            "trend": trend,
            "week_change": round(week_change, 2) if week_change is not None else None,
        })

    result.sort(key=lambda x: _version_sort_key(x["version"]), reverse=True)
    return result


def _week_change(version, snapshots_sorted):
    if not snapshots_sorted:
        return None
    latest = None
    week_ago = None
    for snap in reversed(snapshots_sorted):
        vdata = snap.get("versions", {}).get(version)
        if not vdata:
            continue
        if latest is None:
            latest = vdata.get("pass_rate")
            latest_date = snap["date"]
        try:
            diff = (datetime.strptime(latest_date, "%Y-%m-%d") -
                    datetime.strptime(snap["date"], "%Y-%m-%d")).days
        except (ValueError, TypeError):
            continue
        if diff >= 7:
            week_ago = vdata.get("pass_rate")
            break

    if latest is not None and week_ago is not None:
        return latest - week_ago
    return None


def _find_newly_failing(data_dir, versions):
    results = []
    for v in versions:
        vdata = _load_json(os.path.join(data_dir, f"{v}.json"))
        if not vdata:
            continue
        for job in vdata.get("jobs", []):
            prev = job.get("previous_pass_percentage", 0)
            curr = job.get("current_pass_percentage", 0)
            if prev >= 80 and curr < 50:
                results.append({
                    "version": v,
                    "brief_name": job.get("brief_name", ""),
                    "name": job.get("name", ""),
                    "previous_pass_percentage": round(prev, 1),
                    "current_pass_percentage": round(curr, 1),
                    "drop": round(prev - curr, 1),
                })
    results.sort(key=lambda x: x["drop"], reverse=True)
    return results[:20]


def _find_recovering(data_dir, versions):
    results = []
    for v in versions:
        vdata = _load_json(os.path.join(data_dir, f"{v}.json"))
        if not vdata:
            continue
        for job in vdata.get("jobs", []):
            ni = job.get("net_improvement", 0)
            if ni > 20:
                results.append({
                    "version": v,
                    "brief_name": job.get("brief_name", ""),
                    "previous_pass_percentage": round(job.get("previous_pass_percentage", 0), 1),
                    "current_pass_percentage": round(job.get("current_pass_percentage", 0), 1),
                    "improvement": round(ni, 1),
                })
    results.sort(key=lambda x: x["improvement"], reverse=True)
    return results[:10]


def _detect_failure_patterns(data_dir, versions):
    pattern_agg = defaultdict(lambda: {
        "total_occurrences": 0,
        "affected_jobs": set(),
        "affected_versions": set(),
        "affected_platforms": set(),
        "affected_runs": [],
        "matching_tests": set(),
    })

    for v in versions:
        runs_data = _load_json(os.path.join(data_dir, "runs", f"{v}.json"))
        if not runs_data:
            continue

        for entry in runs_data.get("top_failing_tests", []):
            test_name = entry["name"]
            count = entry["count"]
            matched_key, info = _match_pattern(test_name)
            if matched_key is None:
                matched_key = test_name
                info = {
                    "name": "Unknown Test Failure",
                    "cause": "Unrecognised test failure",
                    "fix": "Investigate the test logs for details.",
                }

            bucket = pattern_agg[matched_key]
            bucket["total_occurrences"] += count
            bucket["affected_versions"].add(v)
            bucket["_info"] = info
            bucket["matching_tests"].add(test_name)

        for run in runs_data.get("runs", []):
            if not run.get("failed_test_names"):
                continue
            for test_name in run["failed_test_names"]:
                matched_key, _ = _match_pattern(test_name)
                if matched_key and matched_key in pattern_agg:
                    pattern_agg[matched_key]["affected_jobs"].add(run.get("job", ""))
                    pattern_agg[matched_key]["affected_runs"].append({
                        "version": v,
                        "job": run.get("job", ""),
                        "brief_name": run.get("brief_name", ""),
                        "timestamp": run.get("timestamp", ""),
                        "url": run.get("url", ""),
                        "cluster": run.get("cluster", ""),
                        "test_failures": run.get("test_failures", 0),
                        "infrastructure_failure": run.get("infrastructure_failure", False),
                        "matched_test": test_name,
                    })

        vdata = _load_json(os.path.join(data_dir, f"{v}.json"))
        if vdata:
            job_platforms = {}
            for job in vdata.get("jobs", []):
                plat = _extract_variant(job.get("variants"), "Platform")
                if plat:
                    job_platforms[job["name"]] = plat

            for key, bucket in pattern_agg.items():
                for job_name in bucket["affected_jobs"]:
                    if job_name in job_platforms:
                        bucket["affected_platforms"].add(job_platforms[job_name])

    results = []
    for key, bucket in pattern_agg.items():
        info = bucket.get("_info", {})
        occ = bucket["total_occurrences"]
        if occ > 20:
            severity = "high"
        elif occ > 5:
            severity = "medium"
        else:
            severity = "low"

        # Deduplicate runs by (job, timestamp) and keep most recent 30
        seen_runs = set()
        unique_runs = []
        for run in sorted(bucket["affected_runs"], key=lambda r: r["timestamp"], reverse=True):
            run_key = (run["job"], run["timestamp"])
            if run_key not in seen_runs:
                seen_runs.add(run_key)
                unique_runs.append(run)
        unique_runs = unique_runs[:30]

        results.append({
            "pattern_name": info.get("name", "Unknown"),
            "matching_test": key,
            "matching_tests": sorted(bucket["matching_tests"]),
            "total_occurrences": occ,
            "affected_jobs_count": len(bucket["affected_jobs"]),
            "affected_versions": sorted(bucket["affected_versions"], key=_version_sort_key),
            "affected_platforms": sorted(bucket["affected_platforms"]),
            "severity": severity,
            "likely_cause": info.get("cause", ""),
            "suggested_fix": info.get("fix", ""),
            "is_cross_version": len(bucket["affected_versions"]) >= 3,
            "affected_runs": unique_runs,
        })

    results.sort(key=lambda x: x["total_occurrences"], reverse=True)
    return results[:15]


def _cross_version_issues(failure_patterns):
    return [
        {
            "pattern": p["matching_test"],
            "pattern_name": p["pattern_name"],
            "versions_affected": p["affected_versions"],
            "total_occurrences": p["total_occurrences"],
            "assessment": (
                "Likely infrastructure or test framework issue, not a version-specific regression"
                if len(p["affected_versions"]) >= 5
                else "Appears across multiple versions — may be an infrastructure issue or a shared dependency"
            ),
        }
        for p in failure_patterns
        if p["is_cross_version"]
    ]


def _cluster_health(data_dir, versions):
    cluster_counts = Counter()
    cluster_versions = defaultdict(set)
    total_failures = 0

    for v in versions:
        runs_data = _load_json(os.path.join(data_dir, "runs", f"{v}.json"))
        if not runs_data:
            continue
        for run in runs_data.get("runs", []):
            cluster = run.get("cluster", "unknown")
            cluster_counts[cluster] += 1
            cluster_versions[cluster].add(v)
            total_failures += 1

    results = []
    for cluster, count in cluster_counts.most_common():
        results.append({
            "cluster": cluster,
            "total_failures": count,
            "versions_affected": sorted(cluster_versions[cluster], key=_version_sort_key),
            "pct_of_all_failures": round(count / total_failures * 100, 1) if total_failures else 0,
        })
    return results


def _cost_estimate(data_dir, versions):
    version_costs = {}
    job_costs = []

    for v in versions:
        vdata = _load_json(os.path.join(data_dir, f"{v}.json"))
        runs_data = _load_json(os.path.join(data_dir, "runs", f"{v}.json"))
        if not vdata or not runs_data:
            continue

        job_info = {}
        for job in vdata.get("jobs", []):
            platform = _extract_variant(job.get("variants"), "Platform") or "default"
            topo = _extract_variant(job.get("variants"), "Topology") or "default"
            job_info[job["name"]] = {
                "platform": platform.lower(),
                "topology": topo.lower(),
                "duration_minutes": job.get("current_average_duration_minutes", 0),
                "brief_name": job.get("brief_name", ""),
            }

        run_counts = Counter()
        for run in runs_data.get("runs", []):
            run_counts[run.get("job", "")] += 1

        v_hours = 0.0
        v_cost = 0.0
        for job_name, failed_runs in run_counts.items():
            info = job_info.get(job_name)
            if not info:
                continue
            dur_hrs = info["duration_minutes"] / 60.0
            nodes = TOPOLOGY_NODES.get(info["topology"], TOPOLOGY_NODES["default"])
            cost_per_hr = CLOUD_COSTS.get(info["platform"], CLOUD_COSTS["default"])
            total_hrs = dur_hrs * failed_runs
            total_cost = total_hrs * nodes * cost_per_hr
            v_hours += total_hrs
            v_cost += total_cost

            job_costs.append({
                "version": v,
                "brief_name": info["brief_name"],
                "failed_runs": failed_runs,
                "total_hours": round(total_hrs, 1),
                "estimated_cost": round(total_cost, 2),
            })

        version_costs[v] = {"failed_hours": round(v_hours, 1), "estimated_cost": round(v_cost, 2)}

    total_hours = sum(vc["failed_hours"] for vc in version_costs.values())
    total_cost = sum(vc["estimated_cost"] for vc in version_costs.values())

    job_costs.sort(key=lambda x: x["estimated_cost"], reverse=True)

    by_version = [
        {"version": v, **version_costs[v]}
        for v in sorted(version_costs, key=_version_sort_key, reverse=True)
    ]

    return {
        "total_failed_duration_hours": round(total_hours, 1),
        "estimated_wasted_cost_usd": round(total_cost, 2),
        "currency_note": "Estimated based on typical cloud instance on-demand costs",
        "by_version": by_version,
        "top_costly_jobs": job_costs[:10],
    }


def _compute_trends(version_summary):
    improving = []
    degrading = []
    stable = []
    for vs in version_summary:
        entry = {"version": vs["version"], "change": vs["week_change"]}
        if vs["week_change"] is None:
            continue
        if vs["trend"] == "improving":
            improving.append(entry)
        elif vs["trend"] == "degrading":
            degrading.append(entry)
        else:
            stable.append(entry)

    improving.sort(key=lambda x: x["change"], reverse=True)
    degrading.sort(key=lambda x: x["change"])
    return {
        "improving_versions": improving,
        "degrading_versions": degrading,
        "stable_versions": stable,
    }


def _extract_component(job_name):
    m = _COMPONENT_RE.match(job_name)
    if m:
        return m.group(1)
    if job_name.startswith("aggregated-"):
        return "release-analysis"
    return "other"


def _detect_flaky_jobs(data_dir, versions):
    results = []
    for v in versions:
        vdata = _load_json(os.path.join(data_dir, f"{v}.json"))
        if not vdata:
            continue
        for job in vdata.get("jobs", []):
            curr = job.get("current_pass_percentage", 0)
            runs = job.get("current_runs", 0)
            prev = job.get("previous_pass_percentage", 0)
            if runs >= 5 and 20 <= curr <= 80:
                results.append({
                    "version": v,
                    "brief_name": job.get("brief_name", ""),
                    "name": job.get("name", ""),
                    "current_pass_percentage": round(curr, 1),
                    "previous_pass_percentage": round(prev, 1),
                    "current_runs": runs,
                    "flakiness_score": round(min(curr, 100 - curr) / 50 * 100, 1),
                    "component": _extract_component(job.get("name", "")),
                    "open_bugs": job.get("open_bugs", 0),
                    "test_grid_url": job.get("test_grid_url", ""),
                    "tier": _extract_variant(job.get("variants"), "JobTier") or "unknown",
                })
    results.sort(key=lambda x: x["flakiness_score"], reverse=True)
    return results[:30]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_analysis(data_dir="docs/data"):
    versions_data = _load_json(os.path.join(data_dir, "versions.json"))
    if not versions_data:
        raise FileNotFoundError(f"No versions.json found in {data_dir}. Run fetch_sippy_data.py first.")

    history_data = _load_json(os.path.join(data_dir, "history.json"))
    versions = versions_data.get("versions", [])

    overall = _compute_overall_health(versions_data)
    version_summary = _compute_version_summary(versions_data, history_data)
    newly_failing = _find_newly_failing(data_dir, versions)
    recovering = _find_recovering(data_dir, versions)
    patterns = _detect_failure_patterns(data_dir, versions)
    cross_version = _cross_version_issues(patterns)
    clusters = _cluster_health(data_dir, versions)
    costs = _cost_estimate(data_dir, versions)
    trends = _compute_trends(version_summary)

    flaky = _detect_flaky_jobs(data_dir, versions)

    jobs_by_version = {}
    for v in versions:
        vdata = _load_json(os.path.join(data_dir, f"{v}.json"))
        if vdata:
            jobs_by_version[v] = [
                {
                    "n": j.get("brief_name", ""),
                    "p": round(j.get("current_pass_percentage", 0), 1),
                    "pp": round(j.get("previous_pass_percentage", 0), 1),
                    "r": j.get("current_runs", 0),
                    "c": _extract_component(j.get("name", "")),
                    "d": round(j.get("current_average_duration_minutes", 0), 1),
                    "bugs": j.get("open_bugs", 0),
                    "tg": j.get("test_grid_url", "") or "",
                    "tier": _extract_variant(j.get("variants"), "JobTier") or "unknown",
                }
                for j in vdata.get("jobs", [])
            ]

    return {
        "report_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "data_last_updated": versions_data.get("last_updated", ""),
        "overall_health": overall,
        "version_summary": version_summary,
        "newly_failing_jobs": newly_failing,
        "recovering_jobs": recovering,
        "flaky_jobs": flaky,
        "failure_patterns": patterns,
        "cross_version_issues": cross_version,
        "cluster_health": clusters,
        "cost_estimate": costs,
        "trends": trends,
        "jobs_by_version": jobs_by_version,
        "ai_analysis": None,
    }


def run_ai_analysis(analysis, api_key):
    try:
        import anthropic
    except ImportError:
        return "anthropic package not installed. Run: pip install anthropic"

    summary_lines = []
    oh = analysis["overall_health"]
    summary_lines.append(
        f"Overall: {oh['status']} — {oh['avg_pass_rate']}% avg pass rate, "
        f"{oh['total_failing']} failing out of {oh['total_jobs']} jobs."
    )

    for vs in analysis["version_summary"][:5]:
        wc = f", week change {vs['week_change']:+.1f}%" if vs["week_change"] is not None else ""
        summary_lines.append(
            f"  {vs['version']}: {vs['pass_rate']}% pass rate, {vs['failing_jobs']} failing{wc}"
        )

    summary_lines.append(f"\nTop failure patterns:")
    for p in analysis["failure_patterns"][:8]:
        summary_lines.append(
            f"  [{p['severity']}] {p['pattern_name']} — {p['total_occurrences']} occurrences "
            f"across {', '.join(p['affected_versions'])}"
        )

    if analysis["newly_failing_jobs"]:
        summary_lines.append(f"\nNewly failing jobs (was >=80%, now <50%): {len(analysis['newly_failing_jobs'])}")
        for nf in analysis["newly_failing_jobs"][:5]:
            summary_lines.append(
                f"  {nf['version']} {nf['brief_name']}: {nf['previous_pass_percentage']}% -> {nf['current_pass_percentage']}%"
            )

    cost = analysis["cost_estimate"]
    summary_lines.append(
        f"\nEstimated wasted cost from failures: ${cost['estimated_wasted_cost_usd']:,.0f} "
        f"({cost['total_failed_duration_hours']:.0f} compute hours)"
    )

    if analysis["cross_version_issues"]:
        summary_lines.append(f"\nCross-version issues (affecting 3+ versions): {len(analysis['cross_version_issues'])}")

    data_block = "\n".join(summary_lines)

    prompt = (
        "You are an OpenShift CI engineering expert. Analyse the following CI health report and provide:\n"
        "1. A prioritised list of the top 3–5 issues to investigate, with specific actionable steps.\n"
        "2. Root-cause hypotheses for the dominant failure patterns.\n"
        "3. Whether the failures suggest infrastructure problems, product regressions, or test flakiness.\n"
        "4. Recommendations to reduce wasted CI cost.\n"
        "5. Any correlations or trends that stand out.\n\n"
        "Be concise and actionable. Use bullet points.\n\n"
        f"--- CI HEALTH REPORT ({analysis['report_date']}) ---\n{data_block}"
    )

    client = anthropic.Anthropic(api_key=api_key)
    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyse OpenShift CI data from Sippy")
    parser.add_argument("--data-dir", default="docs/data")
    parser.add_argument("--claude-api-key", default=None)
    args = parser.parse_args()
    result = run_analysis(args.data_dir)
    if args.claude_api_key:
        result["ai_analysis"] = run_ai_analysis(result, args.claude_api_key)
    print(json.dumps(result, indent=2, default=str))
