# AIRE Open Source Toolkit

An early-stage, independent offline toolkit for small web developers and maintainers. Its first utility, **AIRE Check**, catches common local static-site mistakes before deployment without sending your files to a server.

## Quick start

Requires Python 3.10+; no installation or API key required.

```sh
python aire_check.py examples
python aire_check.py /path/to/your/static-site --json
python -m unittest discover -s tests -v
```

On Windows, use `py` instead of `python` if needed.

### Checks

- Missing document title, language, viewport or meta description.
- Images missing alternative-text attributes (decorative images may have empty alt).
- Broken relative or root-relative local links and asset references in HTML.
- References that try to resolve outside the chosen site root.

Output is human-readable by default; `--json` emits a structured report suitable for CI and developer workflows. Exit code 0 means at least one page was read with no findings; 1 means findings or no pages; 2 means an invalid command/root.

### Scope and limitations

This is a static, best-effort checker, not a security audit or accessibility certification. It does not execute JavaScript, contact URLs, follow HTTP redirects, or check CSS URLs, srcset, fragment IDs, form submissions or framework routes. It treats directory links as index.html and assumes the chosen folder is the site's web root. Review generated output locally before sharing it, as it may contain file names and references.

## Contributing

Bug reports, reproducible examples, tests, and accessibility improvements are welcome. Keep new utilities offline by default and avoid dependencies unless necessary. Please do not include client data, secrets, or proprietary code in issues or contributions.

## Project status

Initial public release; no claims of established adoption or production readiness. It is separate from AIRE Digital Studio's private projects and contains only original toolkit code and synthetic examples.

## License

MIT. See LICENSE.
