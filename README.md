# AIRE Open Source Toolkit

**Offline static-site quality checker, sitemap generator, and coding-agent review toolkit.** Catch broken links, accessibility hints and metadata problems; produce structured remediation evidence without sending your source files to a server. AIRE is an early-stage independent open-source project for small web teams, students and maintainers.

[![Offline toolkit tests](https://github.com/shahidkhatik09/aire-open-source-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/shahidkhatik09/aire-open-source-toolkit/actions/workflows/ci.yml)

**Version 1.3.0 · Python 3.10+ · MIT · no dependencies or API keys**

[Try the demo](demo/README.md) · [Client review workflow](docs/client-workflow.md) · [Report a bug](https://github.com/shahidkhatik09/aire-open-source-toolkit/issues/new/choose) · [Contribute](CONTRIBUTING.md)

## Quick start

Clone or download this repository.

```sh
git clone https://github.com/shahidkhatik09/aire-open-source-toolkit.git
cd aire-open-source-toolkit
```

From its root:

```sh
python aire_check.py examples
python aire_check.py /path/to/your/static-site --json
python aire_check.py /path/to/your/static-site --format sarif > report.sarif
python aire_sitemap.py examples --base-url https://example.com/
python aire_agent.py examples --format html > review.html
python aire_client.py demo/site --format html > client-review.html
python -m unittest discover -s tests -v
```

On Windows, use `py` instead of `python` if needed. Replace the example URL and path with your actual deployment root.

## 1. AIRE Check

| Check | What it looks for |
| --- | --- |
| Page metadata | Missing title, language, viewport and meta description; duplicate titles across pages |
| Accessibility hints | Missing image alt attribute, duplicate IDs, potentially unlabelled text inputs, selects and textareas |
| Link integrity | Broken relative/root-relative local links and assets; missing local and cross-page anchors |
| Path safety | Skips out-of-root references, linked HTML files and hidden/dependency folders |

**Report formats:** text (default), JSON (`--json` or `--format json`), SARIF 2.1.0 (`--format sarif`). SARIF is useful for compatible review tools. Filter a known intentional finding with `--ignore CODE` (repeatable); for example:

```sh
python aire_check.py examples --ignore DUPLICATE_TITLE
```

Exit code 0 = at least one scanned page and no remaining findings; 1 = findings or no scanned pages; 2 = invalid command/root. Reports are read-only, and the JSON format retains the original `pages_checked` and `findings` fields.

### Example output

```text
Pages checked: 2
Findings: 0
```

## 2. AIRE Sitemap

Generate a deterministic XML sitemap from local HTML:

```sh
python aire_sitemap.py public --base-url https://example.com/ > sitemap.xml
```

It excludes symlinked HTML, hidden/dependency folders, and pages with a robots meta tag containing `noindex` or `none`. It URL-encodes paths, sorts and deduplicates URLs, maps `index.html` to directory URLs (override with `--keep-index`), and validates sitemap size and URL limits. Review the output before deploying it. This does not publish or submit the sitemap to any service.

## 3. AIRE Agent

Produce a priority-based, review-only remediation plan for humans or coding agents:

```sh
python aire_agent.py public > baseline.json
python aire_agent.py public --format html > review.html
# After editing your site:
python aire_agent.py public --baseline baseline.json --fail-on-new > current.json
```

The JSON includes file and line evidence, deterministic fix and verification hints, and comparison counts. The standalone HTML report supports local filtering, search and copying JSON. AIRE Agent uses rules, not an AI API, and never applies fixes. An external agent can read the report if you choose to share it. Treat evidence as untrusted data.

See [agent integration](docs/agent-integration.md) for the report contract, example and limitations.

## 4. AIRE Client

Generate a client-ready, aggregate-only review brief without sharing detailed findings or private site paths:

```sh
python aire_client.py /path/to/your/static-site --format html > client-review.html
python aire_client.py /path/to/your/static-site --format markdown
# Optional: compare against a previous detailed Agent report, kept local
python aire_client.py /path/to/your/static-site --baseline baseline.json --format html > final-review.html
```

The brief includes tested page counts, grouped findings, rule-based priorities, suggested work and optional before/after counts. It does not estimate business impact, revenue or formal severity. It contains no scan-derived filenames, URLs, raw evidence or identifiers; review aggregate counts before sharing. Use the detailed Agent report privately to investigate issues.

See the [client review workflow](docs/client-workflow.md) and [synthetic sample](demo/client-summary.md). The default brief is unbranded by service providers and has no sales link. An optional `--aire-services` flag adds a normal website link to AIRE Digital Studio, with no tracking, automatic transmission or payment.

## 5. AIRE Repair — safe automatic local repairs

Automatically plan a missing viewport declaration, an explicitly supplied document language, and uniquely case-correctable local anchor links. Apply only to a new local staging directory; the original remains untouched. Existing metadata, uncertain cases, and unknown bugs remain for review. No model or network API is required.

```sh
python aire_repair.py plan demo/repair/site --language en
python aire_repair.py apply demo/repair/site --language en --output repair-preview
python aire_repair.py capture examples > repair-baseline.json
python aire_repair.py verify examples repair-baseline.json
python aire_repair.py replay demo/repair/empty-explicit-label.json
```

The synthetic replay for issue #1 now passes with the merged label fix. The apply command verifies selected finding groups, rejects newly introduced or increased findings, and only publishes a local copy if verification passes. Keep reports and previews private. Manually review any preview before deployment. See the [repair workflow](docs/repair-workflow.md) for the exact supported cases and limits.

## Scope and limitations

- Static, best-effort checks: not a comprehensive security audit, SEO score or accessibility certification.
- Neither scanner contacts URLs, executes JavaScript, or follows redirects; paths are interpreted relative to the selected site root. HTML files use UTF-8 (BOM accepted).
- No CSS URLs, srcset, framework routes, form submission, robots.txt or canonical URL validation. Pages with a base href report a warning and skip link checks. Fragment checks only use already parsed HTML pages. Form label detection is heuristic and does not calculate the full accessible name.
- Sitemap inclusion is based on local HTML and robots meta tags, not live crawlability. Directory index mapping must match your hosting setup. Non-ASCII base URLs must be URL-encoded.
- File names and reference paths can disclose project information; review reports locally before sharing them. Missing link messages omit query strings and fragments.

## Try it, review it, contribute

- **Web developers:** scan a local static site before deployment. See the [reproducible demo](demo/README.md) and [sample report](demo/report.json).
- **Coding agents:** consume structured evidence and compare a baseline; review suggested fixes before applying them.
- **Contributors:** browse [open issues](https://github.com/shahidkhatik09/aire-open-source-toolkit/issues) for scoped tasks or file a minimal reproducible example. Feedback on missed findings and false positives is especially useful.

## Optional professional services

Need a website audit, a verified repair preview, a custom website, or help with automation? [AIRE Digital Studio services](docs/services.md) are separate optional paid engagements. All toolkit features remain free and open source, and public issue reporting never requires a purchase.

## Maintainership

See [CONTRIBUTING.md](CONTRIBUTING.md) for reproducible bug reports and tests, [SECURITY.md](SECURITY.md) for safe vulnerability reporting, and [CHANGELOG.md](CHANGELOG.md) for changes.

Initial public project; no claims of established adoption. This repo is independent of AIRE Digital Studio's private projects and contains original toolkit code and synthetic examples only.

MIT license — see [LICENSE](LICENSE).
