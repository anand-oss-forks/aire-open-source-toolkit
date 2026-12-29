# From a free review to a client-ready brief

AIRE Client converts a local static HTML scan into an aggregate-only brief that
a freelancer, agency, or business owner can review and share. The original
toolkit remains MIT licensed and all scanning features work without payment.

## 1. Start with the free demo

From the repository root:

```sh
python aire_client.py demo/site --format html > client-review.html
python aire_client.py demo/site --format markdown
```

Open the HTML file locally and use the browser's print or PDF option if you
need a shareable document. See the [sample Markdown](../demo/client-summary.md)
or [sample JSON](../demo/client-summary.json). The [sample HTML](../demo/client-summary.html)
includes the optional professional-services link; download it to open locally.

## 2. Review an authorized client site

Scan a locally available directory that you have permission to review. Keep
detailed evidence private and agree on the scope first.

```sh
python aire_agent.py path/to/site > baseline.json
python aire_client.py path/to/site --format html > client-review.html
```

The client brief includes page and finding counts, rule-based priorities,
categories and suggested remediation scope. It never includes scan-derived
file paths, URL strings, findings' evidence, line numbers or identifiers. It
does not send data anywhere. Even aggregate counts can be sensitive: review
before sharing. The brief is not a live site review, security audit, complete
accessibility evaluation, search ranking prediction or revenue forecast.

The brief command returns 0 when at least one page was scanned (including if
there are findings), 1 when no pages were scanned, or 2 for invalid inputs.
Use AIRE Check or AIRE Agent to gate builds based on findings.

## 3. Agree on deliverables

Review the detailed report privately. For a paid engagement, agree a written
scope, price, timeline and acceptance tests before work begins. Do not treat
finding counts as an automatic price quote or guaranteed outcome.

## 4. Verify improvements

After approved fixes:

```sh
python aire_client.py path/to/site --baseline baseline.json --format html > final-review.html
```

The report shows only aggregate new, resolved and unchanged counts. Keep the
same scanner version and root; edited line positions can change finding IDs.
Review actual behavior and verify agreed deliverables separately.

## Optional service enquiry

The default outputs have no sales link. To include one intentionally:

```sh
python aire_client.py path/to/site --format html --aire-services > review-with-contact.html
```

This adds an ordinary link to AIRE Digital Studio. It does not embed analytics,
automatically open a site, upload a report or submit a form. Users may choose
whether to click the link.

See [optional paid services](services.md). Bug reports and open-source project
contributions remain separate and do not require paid support.
