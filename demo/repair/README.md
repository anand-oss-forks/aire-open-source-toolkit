# Synthetic automatic repair example

This fixture is an invented sample, not a customer website.

From the repository root, run:

```sh
python aire_check.py demo/repair/site
python aire_repair.py plan demo/repair/site --language en
python aire_repair.py apply demo/repair/site --language en --output repair-preview
python aire_check.py repair-preview
```

On a case-sensitive filesystem the source has three findings (LANG, VIEWPORT and BROKEN_LOCAL); the repaired copy has zero. On case-insensitive filesystems the link may already resolve, so only two findings are expected. The original stays untouched. See the full [repair workflow](../../docs/repair-workflow.md). An existing output directory is never overwritten.
