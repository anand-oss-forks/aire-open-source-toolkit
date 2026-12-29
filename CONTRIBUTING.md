# Contributing

Thanks for considering a contribution. The goal is a small, readable toolkit for static-site maintainers that runs offline.

1. Open an issue with expected and actual behavior and a minimal synthetic HTML example. Avoid including private URLs, credentials or client data.
2. Fork the repository and create a branch for related changes.
3. Run `python -m unittest discover -s tests -v` and `python aire_check.py examples`.
4. Add a regression test when fixing a bug, update the README for feature changes, and submit a focused pull request.

Keep Python 3.10 compatibility, avoid unnecessary dependencies and network requests, and prefer explicit limitations over misleading guarantees. Be respectful and discuss substantial changes before implementing them.

Start with [good first issues](https://github.com/shahidkhatik09/aire-open-source-toolkit/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22), or [try the synthetic demo](demo/README.md) and report a false positive or missed check. Ideas for future contributions include CSS URL checking, better accessible-name heuristics, and testing against diverse hosting conventions. These are proposals, not completed features. Please follow our [community expectations](CODE_OF_CONDUCT.md).
