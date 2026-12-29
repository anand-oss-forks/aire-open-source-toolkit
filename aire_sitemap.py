"""Generate a deterministic XML sitemap from local static HTML files."""
import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from aire_check import html_files, read_page

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"


def sitemap(root, base_url, *, clean_index=True):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("Site root must be a directory")
    base = urlsplit(base_url)
    if (base.scheme not in {"http", "https"} or not base.hostname
            or base.username or base.password or base.query or base.fragment
            or "\\" in base_url or any(ch.isspace() or not ch.isprintable() for ch in base_url)):
        raise ValueError("Provide a public HTTP(S) base URL without credentials, query or fragment")
    # Validate port, and require an already URL-encoded base path.
    _ = base.port
    if any(ord(c) > 127 for c in base.netloc + base.path):
        raise ValueError("Use an ASCII (punycode/URL-encoded) base URL")
    prefix = urlunsplit((base.scheme, base.netloc, base.path.rstrip("/") + "/", "", ""))
    urls = set()
    for file in html_files(root):
        if file.is_symlink() or not file.resolve().is_relative_to(root):
            continue
        page = read_page(file)
        if any(tag == "meta" and (attrs.get("name") or "").lower() == "robots"
               and {"noindex", "none"} & set((attrs.get("content") or "").lower().replace(",", " ").split())
               for tag, attrs, _ in page.tags):
            continue
        path = file.relative_to(root).as_posix()
        if clean_index and file.name == "index.html":
            path = path[:-len("index.html")]
        urls.add(prefix + quote(path, safe="/"))
    if not urls:
        raise ValueError("No indexable HTML files found")
    if len(urls) > 50_000:
        raise ValueError("More than 50,000 URLs: split into multiple sitemaps")
    ET.register_namespace("", NS)
    urlset = ET.Element(f"{{{NS}}}urlset")
    for url in sorted(urls):
        if len(url) >= 2048:
            raise ValueError("Sitemap URL must be shorter than 2048 characters")
        ET.SubElement(ET.SubElement(urlset, f"{{{NS}}}url"), f"{{{NS}}}loc").text = url
    ET.indent(urlset)
    data = ET.tostring(urlset, encoding="utf-8", xml_declaration=True)
    if len(data) > 50 * 1024 * 1024:
        raise ValueError("Sitemap exceeds the uncompressed 50 MB limit")
    return data.decode("utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="Local static site directory")
    parser.add_argument("--base-url", required=True, help="Published site URL, e.g. https://example.com/")
    parser.add_argument("--keep-index", action="store_true", help="Keep index.html in URLs")
    args = parser.parse_args(argv)
    try:
        print(sitemap(args.root, args.base_url, clean_index=not args.keep_index))
    except (ValueError, OSError, UnicodeError, RuntimeError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
