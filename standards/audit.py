"""Offline delivery audit. Bind the returned inventory to the tested operation.

Only Wiki HTML is interpreted. Build is opaque. This is a constrained static
authoring profile, not a browser sandbox, a media decoder or an approval.
"""
from hashlib import file_digest, sha256
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import re
import stat
import unicodedata
from urllib.parse import unquote, urlsplit

INDEX = "Wiki/index.html"
OBJECTS = "Wiki/objects.html"
STYLE = "Wiki/common.css"
CONTROLS_SHA256 = "a361860ce2a98557a56409dfff6e65e3418ecb11388aa2c22604b2845ba02397"
COMMON_SHA256 = "b6623678b1c4448f49251a51c661c44836f2ab3ba17d06429b0775e5e17b1164"
HTML = {".html", ".htm"}
IMAGE = {".png", ".gif", ".jpg", ".jpeg", ".webp"}


def _require(ok, path, reason):
    if not ok:
        raise ValueError(f"{path} — {reason}")


def _mode(path):
    try:
        meta = path.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"{path} — missing source") from exc
    _require(not stat.S_ISLNK(meta.st_mode)
             and not (getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
             path, "linked or reparse path")
    return meta.st_mode


def _walk(folder, relative):
    _require(stat.S_ISDIR(_mode(folder)), relative, "expected a directory")
    seen = set()
    for path in sorted(folder.iterdir()):
        key = relative + "/" + path.name
        identity = unicodedata.normalize("NFC", path.name).casefold()
        _require(identity not in seen and not re.search(r'[\\:*?"<>|\x00-\x1f]|[ .]$', path.name),
                 key, "ambiguous archive path")
        seen.add(identity)
        mode = _mode(path)
        if stat.S_ISDIR(mode):
            if not (relative.startswith("Build") and path.name.endswith("_BurstDebugInformation_DoNotShip")):
                yield from _walk(path, key)
        else:
            _require(stat.S_ISREG(mode), key, "non-regular file")
            yield key, path


def _resolve(source, raw, navigation=False):
    """Resolve only within the inventoried Wiki tree, never against the host filesystem."""
    _require(raw and raw == raw.strip() and not re.search(r'[\\\x00-\x1f\x7f]', raw),
             source, "invalid URL characters")
    url = urlsplit(raw)
    if navigation and url.scheme == "https" and url.hostname:
        return None
    _require(not url.scheme and not url.netloc and not raw.startswith("/"), source, "nonlocal URL")
    path = unquote(url.path, errors="strict")
    fragment = unquote(url.fragment, errors="strict")
    _require(not re.search(r'[\\:\x00-\x1f\x7f]|%[0-9a-fA-F]{2}', path)
             and not re.search(r'%2[fF]', url.path), source, "ambiguous encoded path")
    if not path:
        _require(navigation and fragment, source, "empty target")
        return source, fragment
    parts = source.split("/")[:-1]
    for piece in path.split("/"):
        if piece == "..":
            _require(len(parts) > 1, source, "reference leaves Wiki")
            parts.pop()
        elif piece != ".":
            _require(piece, source, "empty path component")
            parts.append(piece)
    return "/".join(parts), fragment


def _css(source, text):
    # Explicit subset. No imports, escaped identifiers or string-based image-set.
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    _require(not re.search(r'\\|@(?:import|charset)\b|(?:image-set|image|src|expression)\s*\(',
                           text, re.I), source, "unsupported CSS loader")
    for m in re.finditer(r'\burl\s*\(', text, re.I):
        value = re.match(r"""\s*(?:"([^"]+)"|'([^']+)'|([^'"\s()]+))\s*\)""", text[m.end():])
        _require(value, source, "invalid CSS URL")
        raw = next(v for v in value.groups() if v is not None)
        yield _resolve(source, raw)


class _Page(HTMLParser):
    def __init__(self, name, text):
        super().__init__()
        self.name = name
        self.ids = set()
        self.links = set()
        self.refs = []
        self.style = self.disclosure = self.in_style = False
        self.details_depth = 0
        self.media = None
        self.has_source = False
        _require(text.strip() and "REPLACE_BEFORE_DELIVERY" not in text, name, "unfinished wiki")
        self.control_source = None
        self.feed(text)
        self.close()
        _require(self.control_source is None, name, "unclosed node controls")
        _require(not self.media, name, "unclosed media element")
        _require(self.style, name, "missing Common stylesheet")

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        _require(len(a) == len(attrs), self.name, "duplicate attribute")
        if tag == "script":
            _require(self.name == OBJECTS and attrs == [("id", "node-controls")], self.name, "unsupported element script")
            self.control_source = ""
        _require(tag not in {"base", "iframe", "frame", "frameset", "object", "embed",
                             "applet", "form", "svg", "math", "template", "noscript", "portal"},
                 self.name, "unsupported element " + tag)
        for key in a:
            _require(not key.startswith("on") and key not in {
                "srcset", "imagesrcset", "srcdoc", "ping", "xlink:href", "formaction", "action",
                "background", "manifest", "http-equiv", "attributionsrc", "lowsrc", "dynsrc"},
                self.name, "unsupported attribute " + key)
        if "charset" in a:
            _require((a["charset"] or "").lower() in {"utf-8", "utf8"}, self.name, "non-UTF8")
        if "id" in a:
            ident = a["id"]
            _require(ident and not re.search(r"\s", ident) and ident not in self.ids,
                     self.name, f"invalid or duplicate id {ident}")
            self.ids.add(ident)
        if tag == "details":
            self.details_depth += 1
        if tag == "summary" and self.details_depth:
            self.disclosure = True
        if tag == "style":
            self.in_style = True
        if "style" in a:
            self.refs.extend(_css(self.name, a["style"] or ""))
        if tag == "link":
            _require((a.get("rel") or "").lower() == "stylesheet" and a.get("href"),
                     self.name, "unsupported stylesheet")
        if tag in {"img", "source", "track"}:
            _require(a.get("src"), self.name, "missing media src")
        if tag in {"audio", "video"}:
            _require(not self.media, self.name, "nested media element")
            self.media, self.has_source = tag, "src" in a
        elif tag == "source":
            _require(self.media, self.name, "unbound media source")
            self.has_source = True
        for kind in ("href", "src", "poster"):
            if kind not in a:
                continue
            navigation = kind == "href" and tag == "a"
            _require(navigation or kind == "href" and tag == "link"
                     or kind == "src" and tag in {"img", "audio", "video", "source", "track"}
                     or kind == "poster" and tag == "video", self.name, "unsupported URL attribute")
            ref = _resolve(self.name, a[kind], navigation)
            if ref is None:
                continue
            target, _ = ref
            ext = PurePosixPath(target).suffix.lower()
            if navigation:
                self.links.add(target)
            elif tag == "link":
                _require(ext == ".css", self.name, "expected CSS")
                if target == STYLE:
                    _require("disabled" not in a and (a.get("media") or "all").lower() in {"all", "screen"},
                             self.name, "inactive Common stylesheet")
                    self.style = True
            elif tag == "img" or kind == "poster":
                _require(ext in IMAGE, self.name, "unsupported image")
            self.refs.append(ref)

    def handle_endtag(self, tag):
        if tag == "script":
            _require(self.control_source is not None and sha256(self.control_source.encode()).hexdigest() == CONTROLS_SHA256,
                     self.name, "untrusted node controls")
            self.control_source = None
        if tag in {"audio", "video"}:
            _require(tag == self.media and self.has_source, self.name, "missing media source")
            self.media = None
        if tag == "style":
            self.in_style = False
        if tag == "details":
            self.details_depth = max(0, self.details_depth - 1)

    def handle_data(self, data):
        if self.control_source is not None:
            self.control_source += data
        if self.in_style:
            self.refs.extend(_css(self.name, data))


def _check_image(key, ext, blob):
    # Only reject obvious substitutions and truncation. Playback needs a real renderer.
    if ext == ".gif":
        ok = (blob[:6] in {b"GIF87a", b"GIF89a"} and len(blob) >= 29 and blob.endswith(b";")
              and min(int.from_bytes(blob[i:i+2], "little") for i in (6, 8)) > 0 and b"," in blob[13:])
    elif ext == ".png":
        ok = (blob.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR") and b"IDAT" in blob
              and blob.endswith(b"\0\0\0\0IEND\xaeB\x60\x82"))
    elif ext == ".webp":
        ok = blob[:4] == b"RIFF" and blob[8:16] in {b"WEBPVP8 ", b"WEBPVP8L", b"WEBPVP8X"}
    else:
        ok = len(blob) > 16 and blob.startswith(b"\xff\xd8\xff") and blob.endswith(b"\xff\xd9")
    _require(ok, key, "invalid image envelope")


def _check_links(pages, references, nonempty, require_objects):
    _require(INDEX in pages and pages[INDEX].disclosure, INDEX, "missing index or details summary")
    if require_objects:
        _require(OBJECTS in pages, OBJECTS, "missing object view")
    for source, refs in references.items():
        for target, fragment in refs:
            _require(target in nonempty, source, "missing or empty target " + target)
            if fragment:
                _require(target in pages and fragment in pages[target].ids,
                         source, f"unknown anchor {target}#{fragment}")

    def reachable(first):
        seen, queue = set(), [first]
        while queue:
            current = queue.pop()
            if current not in seen:
                seen.add(current)
                queue.extend(pages[current].links.intersection(pages))
        return seen

    orphans = set(pages) - reachable(INDEX)
    _require(not orphans, INDEX, f"unreachable HTML pages {sorted(orphans)}")
    if require_objects:
        _require(INDEX in reachable(OBJECTS), OBJECTS, "no path back to index")


def validate(root: Path, *, require_objects: bool = True) -> dict[str, str]:
    """Validate source files before packaging. Return POSIX-relative keys and SHA-256 hex.

    Generated ZIP-only metadata is excluded. Recheck against the original receipt
    and the bytes actually shipped. A fresh inventory alone cannot detect reauthoring.
    """
    root = Path(root).absolute()
    for folder in (*reversed(root.parents), root):
        _mode(folder)
    hashes, pages, refs, nonempty = {}, {}, {}, set()
    for folder in ("Build", "Wiki"):
        for key, path in _walk(root / folder, folder):
            ext = path.suffix.lower()
            if path.stat().st_size:
                nonempty.add(key)
            if folder == "Wiki" and ext in HTML | IMAGE | {".css"}:
                blob = path.read_bytes()
                hashes[key] = sha256(blob).hexdigest()
                if ext in HTML:
                    pages[key] = _Page(key, blob.decode("utf-8-sig"))
                    refs[key] = pages[key].refs
                elif ext == ".css":
                    refs[key] = list(_css(key, blob.decode("utf-8-sig")))
                else:
                    _check_image(key, ext, blob)
            else:
                with path.open("rb") as stream:
                    hashes[key] = file_digest(stream, "sha256").hexdigest()
    _require(any(k.startswith("Build/") for k in nonempty), root, "empty Build")
    _require(hashes.get(STYLE) == COMMON_SHA256, STYLE, "Common CSS drift")
    _check_links(pages, refs, nonempty, require_objects)
    return dict(sorted(hashes.items()))
