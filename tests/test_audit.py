"""Regression and mutation fixtures for the project delivery boundary."""
import base64
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

STANDARDS = Path(__file__).resolve().parents[1] / "standards"
sys.path.insert(0, str(STANDARDS))
import audit

PIXEL = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
HEADER = '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="common.css">'
INDEX = (HEADER + '<details id="help"><summary>검증</summary>자료</details>'
         '<A HREF=objects.html#scene>모듈</A><a href="https://example.org/help">참조</a>')
OBJECTS = (HEADER + "<h1 id='scene'>장면</h1><a href='index.html#help'>홈</a>"
           '<a href="info/notes.html#%ED%82%A4">도움말</a>')
NOTES = (HEADER.replace("common.css", "../common.css") +
         '<h2 id="키">입력</h2><img src="../media/run%20test.gif"><a href="../objects.html">복귀</a>')


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.build, self.wiki = self.root / "Build", self.root / "Wiki"
        self.build.mkdir()
        self.wiki.mkdir()
        self.app = self.build / "index.html"
        # Live product HTML is outside the offline wiki profile.
        self.app.write_text('<script>const game = 1</script>', "utf8")
        (self.wiki / "info").mkdir()
        (self.wiki / "media").mkdir()
        self.media = self.wiki / "media/run test.gif"
        self.media.write_bytes(PIXEL)
        self.index = self.wiki / "index.html"
        self.objects = self.wiki / "objects.html"
        self.topic = self.wiki / "info/notes.html"
        self.index.write_text(INDEX, "utf8")
        self.objects.write_text(OBJECTS, "utf8")
        self.topic.write_text(NOTES, "utf8")
        shutil.copyfile(STANDARDS / "common.css", self.wiki / "common.css")

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            audit.validate(self.root)

    def test_nested_graph_exact_hashes_and_opaque_product(self):
        result = audit.validate(self.root)
        self.assertEqual(result, {path.relative_to(self.root).as_posix():
                                  hashlib.sha256(path.read_bytes()).hexdigest()
                                  for path in self.root.rglob("*") if path.is_file()})
        self.assertEqual(list(result), sorted(result))
        self.assertEqual(result, audit.validate(self.root))

    def test_dependency_changes_and_section_rename_change_receipt(self):
        start = audit.validate(self.root)
        self.index.write_text(INDEX.replace("scene", "stage"), "utf8")
        self.reject("unknown anchor")
        self.objects.write_text(OBJECTS.replace("scene", "stage"), "utf8")
        after = audit.validate(self.root)
        self.assertNotEqual(start["Wiki/objects.html"], after["Wiki/objects.html"])
        (self.build / "runtime.dat").write_bytes(b"dependency")
        self.assertNotEqual(after, audit.validate(self.root))

    def test_object_file_required_even_when_all_links_disappear(self):
        self.objects.unlink()
        self.topic.unlink()
        self.index.write_text(INDEX.split("<A ")[0], "utf8")
        self.reject("missing object view")
        self.assertIn("Wiki/index.html", audit.validate(self.root, require_objects=False))

    def test_unreachable_objects(self):
        self.index.write_text(INDEX.split("<A ")[0], "utf8")
        self.reject("unreachable HTML")

    def test_object_navigation_must_return(self):
        self.objects.write_text(OBJECTS.replace("index.html#help", "#scene"), "utf8")
        self.reject("no path back")

    def test_orphan_file_is_still_audited(self):
        self.topic.write_text(NOTES + '<a href="absent.html">link</a>', "utf8")
        self.objects.write_text(OBJECTS.split('<a href="info')[0], "utf8")
        self.reject("missing or empty target")

    def test_nested_cross_page_anchor(self):
        self.topic.write_text(NOTES.replace('id="키"', 'id="방법"'), "utf8")
        self.reject("unknown anchor")

    def test_ambiguous_markup(self):
        for markup in ('<A HREF=x Href=y>', '<img SRC=x src=y>', '<a id=one ID=two>', '<p id="키">'):
            with self.subTest(markup=markup):
                self.topic.write_text(NOTES + markup, "utf8")
                self.reject("duplicate")

    def test_nonlocal_paths(self):
        for value in ("../../outside.txt", "&#46;&#46;/&#46;&#46;/data", "%2e%2e/%2e%2e/x",
                      "C:/outside", "%252e%252e/a", "//cdn.example/test", "/logo.png",
                      "hello%2fworld", r"..\info", "%5c%5cserver", "file:///tmp", "http://example.org"):
            with self.subTest(value=value):
                self.topic.write_text(NOTES + f'<a href="{value}">go</a>', "utf8")
                self.reject("reference leaves|nonlocal|ambiguous encoded|invalid URL")

    def test_no_active_elements_or_remote_resources(self):
        for markup in ('<base href="https://example.org">', '<META HTTP-EQUIV="refresh">',
                       '<img src=https://example.org/ad.png>', '<video poster="//host/x.gif"></video>',
                       '<script>void(0)</script>', '<p onClick="run()">', '<img srcset=hidden.png>',
                       '<a href="javascript:void(0)">', '<a href="#키" ping="https://example.org">',
                       '<iframe srcdoc="something"></iframe>', '<svg></svg>'):
            with self.subTest(markup=markup):
                self.topic.write_text(NOTES + markup, "utf8")
                self.reject("unsupported|nonlocal")

    def test_nested_stylesheet_dependencies(self):
        self.objects.write_text(OBJECTS + '<link rel="stylesheet" href="info/help.css">', "utf8")
        css = self.wiki / "info/help.css"
        css.write_text('.art { background:url("../media/run%20test.gif") }', "utf8")
        self.assertIn("Wiki/info/help.css", audit.validate(self.root))
        css.write_text(".art{background:URL(missing.gif)}", "utf8")
        self.reject("missing or empty target")

    def test_remote_css_and_obfuscated_loaders(self):
        for css in ('@import "//example.org/style.css";', 'a{background:url(https://example.org/i)}',
                    r'b{background:u\72l(x)}', 'p{background:image-set("//host/x" 1x)}',
                    'h1{background:url(//example.org/a)}'):
            with self.subTest(css=css):
                self.objects.write_text(OBJECTS + f"<style>{css}</style>", "utf8")
                self.reject("unsupported CSS|nonlocal")
        self.objects.write_text(OBJECTS + '<div style="background:url(//example.org/x)"></div>', "utf8")
        self.reject("nonlocal")

    def test_missing_or_invalid_media(self):
        self.media.unlink()
        self.reject("missing or empty target")
        for data in (b"", b"GIF89a;", PIXEL[:-1], b"another type"):
            with self.subTest(data=data):
                self.media.write_bytes(data)
                self.reject("invalid image envelope")

    def test_audio_and_video_require_local_sources(self):
        for markup in ("<audio></audio>", "<video poster='../media/run%20test.gif'></video>",
                       "<video><source src='missing.webm'></video>", "<audio src='absent.wav'></audio>",
                       "<audio><source src='https://example.org/clip.mp3'></audio>"):
            with self.subTest(markup=markup):
                self.topic.write_text(NOTES + markup, "utf8")
                self.reject("missing media|missing or empty|nonlocal")
        (self.wiki / "media/clip.webm").write_bytes(b"opaque dependency, no playback check")
        self.topic.write_text(NOTES + "<video><source src='../media/clip.webm'></video>", "utf8")
        self.assertIn("Wiki/media/clip.webm", audit.validate(self.root))

    def test_css_is_required_and_pinned(self):
        self.objects.write_text(OBJECTS.replace(HEADER, ""), "utf8")
        self.reject("missing Common")
        self.objects.write_text(OBJECTS.replace("<link", "<link disabled"), "utf8")
        self.reject("inactive Common")
        self.objects.write_text(OBJECTS, "utf8")
        (self.wiki / "common.css").write_bytes(b"body{}")
        self.reject("CSS drift")

    def test_unfinished_source_and_missing_summary(self):
        self.index.write_text(INDEX.replace("summary", "div"), "utf8")
        self.reject("missing index or details")
        self.index.write_text(INDEX, "utf8")
        self.topic.write_text(NOTES + "REPLACE_BEFORE_DELIVERY", "utf8")
        self.reject("unfinished wiki")

    def test_debug_artifacts_do_not_count_as_build(self):
        debug = self.build / "Example_BurstDebugInformation_DoNotShip"
        debug.mkdir()
        (debug / "symbols.txt").write_bytes(b"debug only")
        self.assertFalse(any("DoNotShip" in path for path in audit.validate(self.root)))
        self.app.write_bytes(b"")
        self.reject("empty Build")

    def test_link_boundary_before_read(self):
        # Portable fixture for Windows sessions without symlink creation privileges.
        from unittest.mock import patch
        original = Path.lstat

        def metadata(path):
            if path == self.wiki / "info":
                class Reparse:
                    st_mode = original(path).st_mode
                    st_file_attributes = 0x400
                return Reparse()
            return original(path)

        with patch.object(Path, "lstat", metadata):
            self.reject("linked or reparse path")
