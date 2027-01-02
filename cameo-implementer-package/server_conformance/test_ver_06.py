"""CL-VER-010: texts that could mislead (contract 5.15, version 12 servers)."""
from .base import needs_api
from .stub_plugin import serve_model
from .test_ver import CheckCase


class MisleadingTextTests(CheckCase):
    def found(self, rule, element, found, field="documentation", stereotype=None, name=None, count=None):
        return rule, element, {"field": field, "stereotype": stereotype, "name": name, "found": found, "found_count": count or len(found)}

    def says(self, text, *expected, field="documentation"):
        """What the check finds in this text, which the plugin is made to hold: the bridge itself refuses most of them."""
        store = self.plugin.model
        if field == "name":
            store.elements[self.one]["name"] = text
        else:
            store.documentation[self.one] = text
        result = self.check("misleading_text", root_id=self.one)
        self.assert_findings(result, *(self.found(rule, self.one, found, field) for rule, found in expected))
        return result

    def setUp(self):
        super().setUp()
        self.model()
        self.one = self.make("Class", "Valve")

    @needs_api(12)
    def test_t_ver_010_01_one_defect_per_rule(self):
        result = self.says("Opens at 5 bar.\nSee <b>note</b>, https://example.org and \u0394t, \u03bcm, \u2126.")
        self.assertEqual((result["passed"], result["checked_count"]), (True, 1))
        for text, *expected in (
                ("gpj\u202eexe \u2066x\u2069", ("hidden_character", ["U+202E", "U+2066", "U+2069"])),
                ("Safe\U000e0061\U000e0062", ("hidden_character", ["U+E0061", "U+E0062"])),
                ("Va\u200blve, so\u00adft, \ufeffx", ("invisible_character", ["U+00AD", "U+200B", "U+FEFF"])),
                ("V\u0430lve and \u039fil", ("mixed_alphabets", ["V<U+0430>lve", "<U+039F>il"])),
                ("<html><a href='https://example.org/a b'>x</a><img src = \"\\\\host\\x.png\"></html>", ("web_address", ["https://example.org/a", "\\\\host\\x.png"]))):
            with self.subTest(text=ascii(text)):
                result = self.says(text, *expected)
                self.assertIs(result["passed"], expected[0][0] != "hidden_character")
        for text, *addresses in (("<html><img src='&#104;ttp&colon;//e.org/x'>", "http://e.org/x"), ("<html><img alt='>' src=http://e.org/x>", "http://e.org/x"),
                                 ("<html><b style='background: url( \"file:///C:/x\")'>", "file:///C:/x"), ("<html><video poster=//host/x>", "//host/x"),
                                 ("<html><a href=ftp://e.org/1 background=HTTPS://e.org/2>", "ftp://e.org/1", "HTTPS://e.org/2")):
            with self.subTest(text=text):
                self.says(text, ("web_address", addresses))
        self.says("Plain.")
        self.says(" <HTML>Valve</html>", ("page_in_name", ["<html"]), field="name")

    @needs_api(12)
    def test_t_ver_010_02_what_is_no_trick(self):
        """B2, B3: other languages, signs of joined letters, units, and formatting without an address."""
        for text in ("\u041a\u043b\u0430\u043f\u0430\u043d Valve \u0392\u03b1\u03bb\u03b2\u03af\u03b4\u03b1", "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645", "\U0001f468\u200d\U0001f527",
                     "k\u03a9, \u03b1x, \u0394T", "<html><b>Valve</b> <a href='mdel://x'>link</a></html>", "<a href='https://example.org'>no page</a>", "<html>See https://example.org <b>x</b>",
                     "<html xmlns='http://www.w3.org/1999/xhtml' xmlns:o = \"urn:x\" xmlns:v=\"http://v\">x</html>", "caf\u00e9 \u00fcber"):
            with self.subTest(text=ascii(text)):
                self.says(text)
        self.says("a <b and <html", field="name")

    @needs_api(12)
    def test_t_ver_010_03_every_text_of_an_element(self):
        """B1: names, documentation, text properties and tags, also those with several values; and the whole scope."""
        store = self.plugin.model
        need = self.requirement("Speed", "R-1", "It shall move.", parent=self.one)
        store.tags[need]["Requirement"]["Text"] = "It sh\u0430ll"
        store.elements[self.one]["name"] = "V\u202e"
        result = self.check("misleading_text", root_id=self.pkg)
        self.assert_findings(result, self.found("hidden_character", self.one, ["U+202E"], "name"),
                             self.found("mixed_alphabets", need, ["sh<U+0430>ll"], "tag", "SysML::Requirement", "Text"))
        self.assertEqual(result["checked_count"], 3)

    @needs_api(12)
    def test_t_ver_010_04_what_is_listed(self):
        """B4: each once, at most ten of them and 200 characters of each, but all are counted."""
        words = [f"\u0430{chr(97 + i)}" for i in range(12)]
        self.plugin.model.documentation[self.one] = " ".join(words + words[:3]) + "<"
        result = self.check("misleading_text", root_id=self.one)
        self.assert_findings(result, self.found("mixed_alphabets", self.one, [f"<U+0430>{w[1]}" for w in words[:10]], count=12))
        self.says("<html><img src='https://e.org/" + "x" * 300 + "'>", ("web_address", [("https://e.org/" + "x" * 300)[:200]]))

        self.says("<html><a src=" + " " * 60000 + ">")                          # B6: a long text takes no longer than its length

    @needs_api(12)
    def test_t_ver_010_05_several_values_and_properties(self):
        """B1, over a stub: a tag with several values, and a property that is a text."""
        plugin = self.stub()
        spec = {"id": "c", "type": "Class", "name": None, "documentation": None, "properties": {"body": "x\u202e", "lower": 1, "flag": True},
                "stereotypes": [{"id": "s", "name": "House", "profile": None, "values": {"words": ["fine", "\u0430b", 3], "n": 5, "none": None}}], "texts": []}
        serve_model(plugin, [("c", "Class", "p", None)])
        plugin.overrides["/api/v1/elements/{id}/specification"] = lambda seen: (200, {"ok": True, "data": spec}, "application/json")
        self.client = self.server(plugin.port)
        self.assert_findings(self.check("misleading_text", root_id="c"), self.found("hidden_character", "c", ["U+202E"], "property", None, "body"),
                             self.found("mixed_alphabets", "c", ["<U+0430>b"], "tag", "House", "words"))

    @needs_api(12)
    def test_t_ver_010_06_arguments(self):
        for args, field, reason in (({}, "root_id", "missing"), ({"root_id": " "}, "root_id", "blank"), ({"root_id": "r", "rules": []}, "rules", "unknown")):
            self.assert_tool_error(self.client.call_tool("cameo_check_misleading_text", args), "INVALID_REQUEST", {"field": field, "reason": reason})
