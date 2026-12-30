"""Conservative offline static HTML repairs; never overwrite a source directory."""
import hashlib
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import stat
import tempfile

from aire_check import html_files
from aire_repair import capture, validated_groups, verify, stable_id

MAX_FILES = 2000
MAX_BYTES = 64 * 1024 * 1024
MAX_HTML = 2 * 1024 * 1024
LANGUAGE = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,5}\Z")
LINK = re.compile(r"(?P<path>/?[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*(?:/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)*)(?P<suffix>(?:\?[^\s<>\"'&]*)?(?:#[^\s<>\"'&]*)?)\Z")
ATTR = re.compile(r"""\s+href\s*=\s*(["'])([^"']*)\1""", re.I)
OPAQUE = {"script", "style", "template", "textarea", "title", "noscript", "svg", "math", "xmp", "iframe", "noembed", "noframes", "plaintext"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_root(value):
    root = Path(os.path.abspath(value))
    if not root.is_dir() or root.resolve() != root or root.is_symlink():
        raise ValueError("Use an existing non-linked local site directory")
    return root


def raise_walk_error(error):
    raise error


def inventory(root):
    """Bound the snapshot and refuse links/special files; omit hidden/dependency trees."""
    files = {}
    size = 0
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=raise_walk_error):
        parent = Path(folder)
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "node_modules")
        for name in dirs + sorted(n for n in names if not n.startswith(".")):
            path = parent / name
            info = path.lstat()
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Linked paths are unsupported in automatic repair")
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Special or hard-linked files are unsupported")
            size += info.st_size
            if len(files) >= MAX_FILES or size > MAX_BYTES:
                raise ValueError("Static snapshot exceeds file/size limits")
            if path.suffix.lower() in {".html", ".htm"} and info.st_size > MAX_HTML:
                raise ValueError("HTML page exceeds 2 MiB")
            files[path.relative_to(root).as_posix()] = digest(path.read_bytes())
    return files


class Structure(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.starts = [0]
        self.starts.extend(i + 1 for i, c in enumerate(text) if c == "\n")
        self.tags, self.ends, self.opaque = [], [], []
        self.feed(text)
        self.close()

    def position(self):
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if self.opaque:
            if tag in OPAQUE:
                self.opaque.append(tag)
            return
        self.tags.append((tag, attrs, self.position(), self.get_starttag_text()))
        if tag in OPAQUE:
            self.opaque.append(tag)

    def handle_startendtag(self, tag, attrs):
        if tag in OPAQUE:
            return
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self.opaque:
            if tag == self.opaque[-1]:
                self.opaque.pop()
            return
        self.ends.append((tag, self.position()))


def corrected_link(root, page, value):
    """Only correct plain local paths with a single case-insensitive match at every level."""
    match = LINK.fullmatch(value)
    if not match:
        return None
    path, suffix = match.group("path", "suffix")
    current = root if path.startswith("/") else page.parent
    actual = []
    for part in path.strip("/").split("/"):
        if not current.is_dir():
            return None
        matches = [p for p in current.iterdir() if p.name.casefold() == part.casefold()
                   and not p.name.startswith(".") and p.name != "node_modules"]
        if len(matches) != 1:
            return None
        current = matches[0]
        if current.is_symlink() or current.resolve() != current:
            return None
        actual.append(current.name)
    if not current.is_file():
        return None
    corrected = ("/" if path.startswith("/") else "") + "/".join(actual)
    # No rewriting if a differently cased path is already valid on this filesystem.
    base = root if path.startswith("/") else page.parent
    if corrected == path or (base / path.lstrip("/")).is_file():
        return None
    return corrected + suffix


def edits_for(root, page, data, language):
    bom = data.startswith(b"\xef\xbb\xbf")
    text = data.decode("utf-8-sig")
    parser = Structure(text)
    tags = parser.tags
    html = [t for t in tags if t[0] == "html"]
    heads = [t for t in tags if t[0] == "head"]
    headends = [p for t, p in parser.ends if t == "head"]
    body = [t for t in tags if t[0] == "body"]
    if (parser.opaque or len(html) != 1 or len(heads) != 1 or len(headends) != 1
            or len(body) != 1 or not html[0][2] < heads[0][2] < headends[0] < body[0][2]
            or any(t == "base" for t, *_ in tags)):
        return data, []
    patches = []
    _, attrs, offset, raw = html[0]
    if language and not any(k == "lang" for k, _ in attrs) and raw.endswith(">") and not raw.endswith("/>"):
        patches.append((offset + len(raw) - 1, offset + len(raw) - 1,
                        ' lang="' + language + '"', "LANG", "Missing document language"))
    viewport = any(t == "meta" and (dict(a).get("name") or "").lower() == "viewport"
                   for t, a, _, _ in tags)
    if not viewport:
        patches.append((headends[0], headends[0],
                        '<meta name="viewport" content="width=device-width, initial-scale=1">',
                        "VIEWPORT", "Missing viewport declaration"))
    for tag, attrs, offset, raw in tags:
        if tag != "a" or sum(k == "href" for k, _ in attrs) != 1:
            continue
        value = dict(attrs).get("href") or ""
        matches = list(ATTR.finditer(raw))
        if len(matches) != 1 or matches[0].group(2) != value:
            continue
        fixed = corrected_link(root, page, value)
        if fixed:
            m = matches[0]
            # Keep the original quote style and every other character intact.
            patches.append((offset + m.start(2), offset + m.end(2), fixed,
                            "BROKEN_LOCAL", "Missing local href: " + LINK.fullmatch(value).group("path")[:180]))
    if not patches:
        return data, []
    for start, end, replacement, _, _ in sorted(patches, reverse=True):
        text = text[:start] + replacement + text[end:]
    return (b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"), patches


def build_plan(root, language=None):
    root = safe_root(root)
    if language is not None and not LANGUAGE.fullmatch(language):
        raise ValueError("Use an explicit language tag, e.g. en or hi-IN")
    snapshot = inventory(root)
    baseline = capture(root)
    groups = validated_groups(baseline)
    changes, replacements, targets = [], {}, set()
    for page in html_files(root):
        rel = page.relative_to(root).as_posix()
        data = page.read_bytes()
        if snapshot.get(rel) != digest(data):
            raise ValueError("Source changed during scan; retry on a stable local copy")
        revised, edits = edits_for(root, page, data, language)
        if not edits:
            continue
        selected = {stable_id({"file": rel, "code": code, "message": msg})
                    for _, _, _, code, msg in edits}
        if not selected.issubset(groups):
            continue
        targets.update(selected)
        replacements[rel] = revised
        changes.append({"file": rel, "rules": sorted({p[3] for p in edits}),
                        "edits": len(edits), "before_sha256": digest(data),
                        "after_sha256": digest(revised)})
    return root, snapshot, baseline, replacements, targets, {
        "generator": "aire-autofix", "schema_version": "1.0", "mode": "plan",
        "pages_checked": baseline["pages_checked"], "changes": changes,
        "candidate_edits": sum(c["edits"] for c in changes),
        "target_groups": sorted(targets),
        "manual_or_unselected_groups": [g for g in baseline["groups"] if g["id"] not in targets],
        "source_modified": False,
    }


def plan(root, language=None):
    return build_plan(root, language)[-1]


def apply(root, output, language=None):
    """Make and validate a new private staging directory. Source never gets written."""
    root, snapshot, baseline, replacements, targets, report = build_plan(root, language)
    output = Path(os.path.abspath(output))
    if (output.exists() or output.is_symlink() or output.is_relative_to(root)
            or not output.parent.is_dir() or output.parent.resolve() != output.parent):
        raise ValueError("Output must be a new path outside the site, with a non-linked existing parent")
    report["mode"] = "apply"
    if not replacements:
        report.update({"passed": True, "output_created": False, "status": "no_safe_changes"})
        return report
    with tempfile.TemporaryDirectory(prefix=".aire-stage-", dir=output.parent) as temp:
        staged = Path(temp) / "site"
        staged.mkdir(mode=0o700)
        for name, checksum in snapshot.items():
            src, dest = root / name, staged / name
            if src.is_symlink() or src.resolve() != src:
                raise ValueError("Source path changed during staging")
            data = src.read_bytes()
            if digest(data) != checksum:
                raise ValueError("Source changed during staging")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(replacements.get(name, data))
            dest.chmod(stat.S_IMODE(src.stat().st_mode) & 0o777)
        if inventory(root) != snapshot:
            raise ValueError("Source changed during staging")
        result = verify(staged, baseline, sorted(targets))
        if not result["passed"]:
            report.update({"passed": False, "output_created": False,
                           "status": "regression_blocked", "verification": result})
            return report
        if output.exists() or output.is_symlink():
            raise ValueError("Output path became occupied")
        staged.rename(output)
    report.update({"passed": True, "output_created": True, "status": "verified_preview",
                   "verification": result})
    return report
