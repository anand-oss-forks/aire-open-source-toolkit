# Five-minute demo

This directory is a fully synthetic, intentionally broken site. No customer data,
private projects or external services are involved.

From the repository root:

```sh
python aire_check.py demo/site
python aire_agent.py demo/site --format html > review.html
python aire_agent.py demo/site > baseline.json
```

The scanner is expected to return exit code 1 for the intentionally broken site.
Open `review.html` locally in a browser to search and filter findings without an
Internet connection. The committed [JSON report](report.json) and
[HTML report](report.html) are examples generated from the same fixture; download
the HTML file before opening it (GitHub does not execute repository HTML).

Try fixing the synthetic page, then compare results:

```sh
python aire_agent.py demo/site --baseline baseline.json --fail-on-new
```

The agent proposes rule-based remediation only; review changes yourself. If the
scanner misses a common problem or reports a false positive, please open a
[reproducible issue](https://github.com/shahidkhatik09/aire-open-source-toolkit/issues/new/choose)
using a minimal synthetic fixture.

## Client-ready summary

Run `python aire_client.py demo/site --format html > client-review.html` to produce a redacted, print-friendly summary for a business owner. The [Markdown example](client-summary.md) and [JSON example](client-summary.json) contain aggregate findings only; the downloadable [HTML example](client-summary.html) demonstrates the optional service link. See [client workflow](../docs/client-workflow.md).
