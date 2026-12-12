"""Static presentation checks for the two published documents.

This is a closed HTML subset with a reviewed stylesheet. It does not render
arbitrary CSS, infer readability, or replace browser and reader checks.
"""
from hashlib import sha256
from html.parser import HTMLParser
import re


CSS = "b6623678b1c4448f49251a51c661c44836f2ab3ba17d06429b0775e5e17b1164"
INLINE = {"strong", "b", "em", "i", "span", "code", "small", "a"}
BLOCK = {"html", "head", "body", "title", "main", "header", "footer", "nav",
         "article", "section", "p", "div", "ul", "ol", "li", "details", "summary",
         "h1", "h2", "h3", "h4", "h5", "h6", "pre", "table", "thead", "tbody", "tr", "th", "td"}
VOID = {"br", "meta", "link", "hr"}
EXTRA = {
    "html": {"lang"}, "a": {"href", "class"}, "details": {"open"},
    "p": {"data-claim"}, "link": {"rel", "href"},
    "meta": {"charset", "name", "content"},
}


class Presentation(HTMLParser):
    def __init__(self, wiki):
        super().__init__()
        self.wiki = wiki
        self.stack = []
        self.parts = []
        self.claims = []
        self.sheets = 0
        self.titles = 0

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag not in BLOCK | VOID | INLINE or len(fields) != len(attrs):
            raise ValueError("검토하지 않은 HTML 요소 또는 중복 속성 · " + tag)
        # Only reviewed style declarations are accepted, including on ancestors.
        if "style" in fields:
            style = fields.pop("style") or ""
            if not re.fullmatch(r"\s*(?:font-weight\s*:\s*(?:bold|[4-9]00)|visibility\s*:\s*visible"
                                r"|opacity\s*:\s*1|display\s*:\s*(?:inline|block))\s*;?\s*", style, re.I):
                raise ValueError("검토하지 않은 인라인 스타일")
        if set(fields) - EXTRA.get(tag, set()) - {"id"}:
            raise ValueError("검토하지 않은 표시 속성 · " + tag)
        if "class" in fields and fields["class"] != "primary":
            raise ValueError("검토하지 않은 표시 클래스")
        if tag == "title":
            self.titles += 1
            if self.titles != 1 or set(self.stack) - {"html", "head"}:
                raise ValueError("본문에 문서 제목을 넣을 수 없습니다.")
        if tag == "head" and self.stack != ["html"]:
            raise ValueError("문서 머리글의 위치가 잘못되었습니다.")
        if tag == "meta" and not (fields == {"charset": "utf-8"} or
                                 fields == {"name": "viewport", "content": "width=device-width, initial-scale=1"}):
            raise ValueError("문서 표시 설정을 확인하세요.")
        if tag == "link":
            if fields != {"rel": "stylesheet", "href": "common.css"}:
                raise ValueError("검토하지 않은 스타일시트")
            self.sheets += 1
        if tag == "details" and self.wiki and "open" not in fields:
            raise ValueError("위키 전제를 접어 둘 수 없습니다.")
        if "data-claim" in fields:
            key = fields["data-claim"]
            if not key or key in self.claims or "main" not in self.stack or {"head", "title"} & set(self.stack):
                raise ValueError("위키 전제의 위치 또는 식별자가 잘못되었습니다.")
            self.claims.append(key)
        if tag not in INLINE:
            self.parts.append("\n")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        if tag not in VOID:
            raise ValueError("닫는 태그가 필요합니다.")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError("태그의 시작과 끝이 다릅니다.")
        if tag not in INLINE:
            self.parts.append("\n")

    def handle_data(self, text):
        self.parts.append(text)


def read_text(source, wiki=False):
    parser = Presentation(wiki)
    parser.feed(source)
    parser.close()
    if parser.stack:
        raise ValueError("닫지 않은 표시 요소")
    if wiki and (parser.sheets != 1 or "human" not in parser.claims):
        raise ValueError("위키 표시 규칙이나 수락 조건 누락")
    return "".join(parser.parts)


class Prose(Presentation):
    """Published Markdown subset. Keep closed disclosures apart from initial prose."""
    def __init__(self):
        super().__init__(False)
        self.disclosures = []
        self.lines = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == "details":
            self.disclosures.append("open" in dict(attrs))

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == "details":
            self.disclosures.pop()

    def handle_data(self, text):
        if {"head", "title", "pre", "code"} & set(self.stack):
            return
        for line in text.splitlines():
            if line.strip():
                self.lines.append((line, all(self.disclosures)))


def prose_lines(source):
    """Exclude code examples, HTML comments and hidden elements from display checks."""
    rows = []
    delimiter = None
    for line in source.splitlines():
        if delimiter:
            if re.fullmatch(r" {0,3}" + delimiter[0] + "{%s,}" % len(delimiter) + r"[ \t]*", line):
                delimiter = None
            continue
        start = re.match(r" {0,3}(\x60{3,}|~{3,})", line)
        if start:
            delimiter = start[1]
        elif not line.startswith(("    ", "\t")):
            rows.append(line)
    parser = Prose()
    parser.feed("\n".join(rows))
    parser.close()
    if parser.stack or delimiter:
        raise ValueError("펼침 요소 또는 코드 예시가 끝나지 않았습니다.")
    return parser.lines


def check_css(data):
    if sha256(data.replace(b"\r\n", b"\n")).hexdigest() != CSS:
        raise ValueError("위키 표시 규칙 변경 · 새 스타일을 별도로 검토하세요.")
