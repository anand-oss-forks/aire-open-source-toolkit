"""Offline static-site checks for small teams; standard library only."""
import argparse
import json
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    code: str
    message: str


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.title = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs), self.getpos()[0]))
        if tag == "title":
            self.in_title = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)


def local_target(root, page, value):
    """Resolve a local URL without requesting network resources."""
    try:
        parts = urlsplit(value)
        path = unquote(parts.path)
    except (ValueError, UnicodeError):
        return None
    if parts.scheme or parts.netloc or not path or value.startswith("//"):
        return None
    # Browser URL paths use forward slashes, including on Windows.
    if "\\" in path or "\x00" in path:
        raise ValueError("Invalid local URL path")
    base = root if path.startswith("/") else page.parent
    result = (base / path.lstrip("/")).resolve()
    try:
        result.relative_to(root)
    except ValueError:
        raise ValueError("Local reference resolves outside the site root") from None
    if result.is_dir():
        result = (result / "index.html").resolve()
        try:
            result.relative_to(root)
        except ValueError:
            raise ValueError("Directory index resolves outside the site root") from None
    return result


def scan(root):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("Site root must be a directory")
    findings = []
    checked = 0
    for file in sorted(root.rglob("*.html")):
        name = file.relative_to(root).as_posix()

        def add(code, message, line=1):
            findings.append(Finding(name, line, code, message))

        # Never open symlinked files or files outside the root.
        if file.is_symlink() or not file.resolve().is_relative_to(root):
            add("UNSAFE_FILE", "Skipped a linked or out-of-root file")
            continue
        page = Page()
        try:
            page.feed(file.read_text(encoding="utf-8"))
            page.close()
        except (OSError, UnicodeError, ValueError):
            add("READ_ERROR", "Could not read or parse the HTML as UTF-8")
            continue
        checked += 1
        if not "".join(page.title).strip():
            add("TITLE", "Missing or empty page title")
        if not any(tag == "html" and (attrs.get("lang") or "").strip()
                   for tag, attrs, _ in page.tags):
            add("LANG", "Missing document language")
        if not any(tag == "meta" and (attrs.get("name") or "").lower() == "viewport"
                   for tag, attrs, _ in page.tags):
            add("VIEWPORT", "Missing viewport declaration")
        if not any(tag == "meta" and (attrs.get("name") or "").lower() == "description"
                   and (attrs.get("content") or "").strip()
                   for tag, attrs, _ in page.tags):
            add("DESCRIPTION", "Missing or empty meta description")
        for tag, attrs, line in page.tags:
            if tag == "img" and "alt" not in attrs:
                add("IMAGE_ALT", "Image lacks an alt attribute; use empty alt for decorative images", line)
            keys = {
                "a": ("href",), "link": ("href",), "script": ("src",),
                "img": ("src",), "source": ("src",), "video": ("src", "poster"),
                "audio": ("src",),
            }.get(tag, ())
            for key in keys:
                value = attrs.get(key)
                if not value:
                    continue
                try:
                    target = local_target(root, file, value.strip())
                    if target is not None and not target.is_file():
                        add("BROKEN_LOCAL", f"Missing local {key}: {value}", line)
                except (ValueError, OSError, RuntimeError):
                    add("UNSAFE_PATH", f"Skipped unsafe local {key}", line)
    return {"pages_checked": checked, "findings": [asdict(f) for f in findings]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="Directory containing HTML pages")
    parser.add_argument("--json", action="store_true", help="Output a machine-readable report")
    args = parser.parse_args(argv)
    try:
        report = scan(args.root)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    else:
        print(f"Pages checked: {report['pages_checked']}")
        for finding in report["findings"]:
            print(f"{finding['file']}:{finding['line']} [{finding['code']}] {finding['message']}")
        print(f"Findings: {len(report['findings'])}")
    return int(bool(report["findings"]) or not report["pages_checked"])


if __name__ == "__main__":
    sys.exit(main())
