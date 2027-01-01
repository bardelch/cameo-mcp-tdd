"""P-ENV-002 compares Cameo with the class and method list in probes/fake_api.py. The list is made from the fake Cameo's
own Java sources by read_api below; this test keeps the two in step. To make it again, run
`python -m tests.test_fake_api` in the cameo-probe folder."""
import os
import re
import unittest

from cameo_probe.probes.fake_api import FAKE_API

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = os.path.join(HERE, "..", "..", "cameo-implementer-package", "fake_cameo", "src")
TYPE = re.compile(r"public (?:(?:final|abstract) )*(interface|class|enum) (\w+)(?:<\w+>)?(?: extends ([\w., ]+?)(?:<\w+>)?)?(?: implements ([\w., ]+?))? \{")
METHOD = re.compile(r"^    (?:public )?((?:(?:static|abstract) )*)(?!public|private)([\w.<>]+(?:, [\w.<>]+)*) (\w+)\(([^)]*)\)(?: throws ([\w., ]+))?(?: \{|;)$", re.M)
PRIMITIVE = ("void", "boolean", "int")


def read_api(folder):
    """Lines "type NAME KIND SUPERS", "method RETURN NAME(PARAMETERS) THROWS" and "constant NAME"; "-" means none."""
    files = []
    for top in ("com", "org"):
        for where, _, names in os.walk(os.path.join(folder, top)):
            files += [os.path.join(where, n) for n in names if n.endswith(".java")]
    known = {os.path.relpath(f, folder)[:-5].replace(os.sep, ".") for f in files}
    lines = []
    for path in sorted(files):
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        package = re.search(r"^package ([\w.]+);", text, re.M).group(1)
        imports = {i.rsplit(".", 1)[1]: i for i in re.findall(r"^import ([\w.]+);", text, re.M)}

        def full(name):
            if "." in name or name in PRIMITIVE or name == "extends":
                return name
            local = f"{package}.{name}"
            return imports.get(name) or (local if local in known else f"java.lang.{name}")

        def full_type(written):
            return re.sub(r"[\w.]+", lambda m: full(m.group()), written)

        kind, name, *supers = TYPE.search(text).groups()
        supers = ",".join(s for s in supers if s)
        lines.append(f"type {package}.{name} {kind} {','.join(full(s.strip()) for s in supers.split(',') if s.strip()) or '-'}")
        lines += [f"constant {c}" for c in re.findall(r"^    public static final \w+ ([A-Z]+) =", text, re.M)]
        for modifiers, returns, method, parameters, throws in METHOD.findall(text):
            while "<" in parameters:                     # the probe compares without type arguments, as getParameterTypes gives them
                parameters = re.sub(r"<[^<>]*>", "", parameters)
            types = ",".join(full_type(p.strip().rsplit(" ", 1)[0]) for p in parameters.split(",") if p.strip())
            thrown = ",".join(full(t.strip()) for t in throws.split(",") if t.strip()) or "-"
            static = "static " if "static" in modifiers else ""
            lines.append(f"method {static}{full_type(returns)} {method}({types}) {thrown}")
    return "\n".join(lines) + "\n"


@unittest.skipUnless(os.path.isdir(SOURCES), "the implementer package is not next to this folder")
class FakeApiTests(unittest.TestCase):
    def test_the_list_follows_the_fake_cameo(self):
        self.assertEqual(FAKE_API, read_api(SOURCES), "run: python -m tests.test_fake_api")


if __name__ == "__main__":
    with open(os.path.join(HERE, "..", "cameo_probe", "probes", "fake_api.py"), "w", encoding="utf-8", newline="\n") as out:
        out.write('"""What the fake Cameo assumes about Cameo\'s Java API, for P-ENV-002.\n\n'
                  'Made from the fake\'s sources by `python -m tests.test_fake_api`; do not edit by hand."""\n'
                  'FAKE_API = """\\\n' + read_api(SOURCES) + '"""\n')
