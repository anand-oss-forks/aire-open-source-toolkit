"""Produce a redacted, client-ready static-site review brief, entirely offline."""

import argparse
from collections import Counter
from html import escape
import json
import sys

from aire_agent import PRIORITIES, RULES, UNKNOWN, make_plan, read_baseline
from aire_check import VERSION, scan

SERVICES_URL = "https://aire-digital-studio.onrender.com/"
CATEGORIES = {
    "links": ("Links and assets", "Review broken local links and assets; verify target pages and deployment paths."),
    "accessibility": ("Accessibility hints", "Review text alternatives, form labels and duplicate IDs; test keyboard interaction manually."),
    "metadata": ("Page metadata", "Review titles, descriptions, document language and viewport settings."),
    "integrity": ("File integrity", "Review files that could not be read and confirm the intended scan scope."),
    "path-safety": ("Path safety", "Review skipped or invalid paths without accessing files outside the authorized root."),
    "other": ("Other findings", "Inspect individual findings locally and agree on the appropriate remediation."),
}
LIMITATIONS = (
    "This is a local static-HTML review, not a live website, security, SEO or accessibility certification.",
    "Priority is a rule-based review hint, not measured business impact or formal severity.",
    "Finding counts are occurrences, not the number of affected pages. No revenue, conversion or ranking gains are estimated.",
    "Reports omit scan-derived file names, paths, line numbers, URLs, evidence and finding IDs. Review aggregate counts before sharing.",
)


def summarize(plan, include_services=False):
    """Project trusted rule classifications and counts; never copy evidence or IDs."""
    counts = Counter()
    categories = Counter()
    for finding in plan["findings"]:
        priority, category, _, _ = RULES.get(finding["code"], UNKNOWN)
        counts[priority] += 1
        categories[category if category in CATEGORIES else "other"] += 1

    groups = [
        {"category": key, "area": label, "findings": categories[key], "suggested_scope": description}
        for key, (label, description) in CATEGORIES.items() if categories[key]
    ]
    source_comparison = plan.get("comparison")
    comparison = None if source_comparison is None else {
        key: source_comparison[key] for key in ("new", "resolved", "unchanged")
    }
    pages = plan["summary"]["pages_checked"]
    return {
        "schema_version": "1.0",
        "generator": "aire-client",
        "toolkit_version": VERSION,
        "review_status": "no-pages" if not pages else ("review-needed" if groups else "no-findings"),
        "summary": {"pages_checked": pages, "findings": sum(counts.values()),
                    **{priority: counts[priority] for priority in PRIORITIES}},
        "areas": groups,
        "comparison": comparison,
        "suggested_next_steps": [
            "Agree on the authorized site scope and review detailed evidence privately.",
            "Prioritize fixes, agree on deliverables, and verify the actual site in a browser.",
            "Rerun the same scan after changes and compare results before accepting the work.",
        ],
        "limitations": list(LIMITATIONS),
        "quote_request": {
            "provider": "AIRE Digital Studio",
            "url": SERVICES_URL,
            "message": "Optional independent paid services. Visit the website to discuss scope and request a quote; no report is transmitted automatically.",
        } if include_services else None,
    }


def to_markdown(report):
    s = report["summary"]
    lines = [
        "# Static-site review brief",
        "",
        "Generated offline by AIRE Open Source Toolkit " + report["toolkit_version"] + ".",
        "",
        f"- Pages reviewed: {s['pages_checked']}",
        f"- Findings: {s['findings']} (high {s['high']}, medium {s['medium']}, low {s['low']})",
        "",
    ]
    if report["review_status"] == "no-pages":
        lines += ["**No HTML pages scanned.** Update the authorized directory and rerun before drawing conclusions.", ""]
    elif report["review_status"] == "no-findings":
        lines += ["No findings from these checks. This does not certify the website or eliminate the need for manual testing.", ""]
    else:
        lines += ["## Suggested scope", "", "| Area | Findings | Suggested work |", "| --- | ---: | --- |"]
        lines += [f"| {a['area']} | {a['findings']} | {a['suggested_scope']} |" for a in report["areas"]]
        lines += [""]
    if report["comparison"] is not None:
        c = report["comparison"]
        lines += ["## Before / after comparison", "", f"New: {c['new']} · Resolved: {c['resolved']} · Unchanged: {c['unchanged']}.",
                  "Compare the same site root and scanner version; shifted line numbers can change finding identities.", ""]
    lines += ["## Next steps", ""] + [f"{i}. {item}" for i, item in enumerate(report["suggested_next_steps"], 1)]
    lines += ["", "## Limitations", ""] + ["- " + item for item in report["limitations"]]
    if report["quote_request"]:
        q = report["quote_request"]
        lines += ["", "## Optional professional help", "", f"[{q['provider']}]({q['url']}) — {q['message']}"]
    return "\n".join(lines) + "\n"


def to_html(report):
    def e(value):
        return escape(str(value), quote=True)

    s = report["summary"]
    metrics = "".join(f'<div class="metric"><span>{label}</span><strong>{s[key]}</strong></div>'
                      for label, key in (("Pages reviewed", "pages_checked"), ("Findings", "findings"),
                                         ("High priority", "high"), ("Medium priority", "medium"), ("Low priority", "low")))
    rows = "".join(f"<tr><th scope='row'>{e(a['area'])}</th><td>{a['findings']}</td><td>{e(a['suggested_scope'])}</td></tr>"
                   for a in report["areas"])
    if report["review_status"] == "no-pages":
        scope = "<p class='notice'><strong>No HTML pages scanned.</strong> Update the authorized directory and rerun before drawing conclusions.</p>"
    elif report["review_status"] == "no-findings":
        scope = "<p class='notice'>No findings from these checks. Manual review is still needed; this is not a certification.</p>"
    else:
        scope = f"<section><h2>Suggested scope</h2><table><thead><tr><th scope='col'>Area</th><th scope='col'>Findings</th><th scope='col'>Suggested work</th></tr></thead><tbody>{rows}</tbody></table></section>"
    comparison = ""
    if report["comparison"] is not None:
        c = report["comparison"]
        comparison = (f"<section><h2>Before / after comparison</h2><div class='metrics'>"
                      f"<div class='metric'><span>New</span><strong>{c['new']}</strong></div>"
                      f"<div class='metric'><span>Resolved</span><strong>{c['resolved']}</strong></div>"
                      f"<div class='metric'><span>Unchanged</span><strong>{c['unchanged']}</strong></div></div>"
                      "<p>Compare the same site root and scanner version; shifted line numbers can change finding identities.</p></section>")
    steps = "".join(f"<li>{e(x)}</li>" for x in report["suggested_next_steps"])
    limits = "".join(f"<li>{e(x)}</li>" for x in report["limitations"])
    offer = ""
    if report["quote_request"]:
        q = report["quote_request"]
        offer = (f"<aside><h2>Optional professional help</h2><p>{e(q['message'])}</p>"
                 f"<a class='action' href='{e(q['url'])}' rel='noreferrer noopener' referrerpolicy='no-referrer'>"
                 f"Visit {e(q['provider'])}</a></aside>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Offline static-site review brief"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>AIRE | Static-site review brief</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3f4f2;color:#182321;font:16px/1.6 system-ui,sans-serif}}
main{{max-width:940px;margin:0 auto;padding:42px 24px}}header{{border-bottom:1px solid #d4dcd5;padding-bottom:22px;margin-bottom:26px}}
.brand{{font-size:.78rem;letter-spacing:.22em;font-weight:800;color:#216755}}h1{{font-size:clamp(2rem,5vw,3.1rem);line-height:1.12;letter-spacing:-.04em;margin:12px 0}}
h2{{font-size:1.25rem;letter-spacing:-.01em;margin:0 0 14px}}p{{margin:8px 0 14px}}.muted{{color:#52615b}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px}}
.metric{{border:1px solid #d4dcd5;border-radius:9px;background:#fff;padding:14px;min-width:0}}.metric span{{display:block;font-size:.77rem;color:#52615b}}.metric strong{{font-size:1.8rem;line-height:1.3}}
section,aside{{margin-top:24px;padding:22px;background:#fff;border:1px solid #d4dcd5;border-radius:10px}}table{{width:100%;border-collapse:collapse;text-align:left}}th,td{{padding:12px 10px;vertical-align:top;border-bottom:1px solid #d4dcd5;overflow-wrap:anywhere}}thead{{font-size:.79rem;color:#52615b}}tbody tr:last-child>*{{border-bottom:0}}td:nth-child(2){{font-variant-numeric:tabular-nums;font-weight:700}}ul,ol{{padding-left:22px;margin:8px 0}}li+li{{margin-top:6px}}
aside{{border-color:#a9c9b5;background:#e9f4ed}}.action{{display:inline-block;padding:10px 18px;background:#185b46;color:#fff;border-radius:6px;text-decoration:none;font-weight:650}}.action:focus-visible{{outline:3px solid #182321;outline-offset:3px}}
.notice{{padding:16px;border:1px solid #d4dcd5;background:#fff;border-radius:8px;margin-top:20px}}footer{{margin-top:28px;font-size:.8rem;color:#52615b}}@media(max-width:520px){{main{{padding:24px 14px}}section,aside{{padding:14px}}th,td{{padding:8px 5px;font-size:.85rem}}}}@media print{{body{{background:#fff}}main{{max-width:none;padding:0}}section,aside,.metric{{break-inside:avoid}}.action{{background:none;color:#185b46;padding:0;text-decoration:underline}}}}
</style></head><body><main><header><div class="brand">AIRE OPEN SOURCE TOOLKIT</div><h1>Static-site review brief</h1><p class="muted">Local review · aggregate findings only · toolkit {e(report['toolkit_version'])}</p></header>
<div class="metrics">{metrics}</div>{comparison}{scope}<section><h2>Next steps</h2><ol>{steps}</ol></section><section><h2>Review limitations</h2><ul>{limits}</ul></section>{offer}
<footer>Generated offline. No analytics, forms, script, automatic upload or remote resource requests.</footer></main></body></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="Authorized local static-site directory")
    parser.add_argument("--format", choices=("html", "markdown", "json"), default="markdown")
    parser.add_argument("--baseline", help="Previous detailed AIRE Agent JSON report, kept local")
    parser.add_argument("--aire-services", action="store_true", help="Opt in to an optional AIRE Digital Studio link")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    try:
        baseline = read_baseline(args.baseline) if args.baseline else None
        report = summarize(make_plan(scan(args.root), baseline), args.aire_services)
    except (ValueError, OSError, UnicodeError, RuntimeError) as exc:
        parser.error(str(exc))
    if args.format == "html":
        print(to_html(report))
    elif args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print(to_markdown(report), end="")
    return 1 if report["review_status"] == "no-pages" else 0


if __name__ == "__main__":
    sys.exit(main())
