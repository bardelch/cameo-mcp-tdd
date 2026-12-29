"""Make the folder for a blind build of the Java plugin (authors only): python3 review/make_handoff.py OUT

OUT must not exist yet and must lie outside this repository. It gets the brief, the contract and the part of the implementer
package that a plugin builder needs. The fake plugin is left out, because it is a finished implementation of the same
rules, and with it the two folders that need it.
"""
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PACKAGE = "cameo-implementer-package"
LEFT_OUT = {"fake_plugin", "server_conformance", "selfcheck", "tools"}
# Nothing that leads to the authors' side may be in a handoff.
FORBIDDEN = re.compile(r"ajhcs|cameo-mcp-bridge|cameo-mcp-tdd|c00f0cf|cameo-probe/|cameo-reference-server|cameo-test-plugin|cameo-plugin/|"
                       r"testplugin|/home/|C:\\Users", re.IGNORECASE)


def leaks(folder: Path) -> list:
    found = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN.search(line):
                found.append(f"{path.relative_to(folder)}:{number}: {line.strip()[:120]}")
    return found


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    out = Path(sys.argv[1]).resolve()
    if out.exists() or REPO in out.parents:
        print(f"{out} exists already or lies inside the repository")
        return 2

    def skip(folder: str, names: list) -> set:
        top = LEFT_OUT if Path(folder) == REPO / PACKAGE else set()
        return {n for n in names if n in top or n == "__pycache__" or n.endswith(".pyc")}

    shutil.copytree(REPO / PACKAGE, out / PACKAGE, ignore=skip)
    shutil.copy(REPO / "cameo-contract.md", out)
    shutil.copy(REPO / "review" / "handoff" / "BRIEF.md", out)
    (out / "plugin").mkdir()
    found = leaks(out)
    if found:
        print("Do not hand this over; it names the authors' side:\n" + "\n".join(found))
        return 1
    print(f"{sum(p.is_file() for p in out.rglob('*'))} files in {out}. Start a new session there and say: read BRIEF.md and do it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
