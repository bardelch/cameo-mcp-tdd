"""Compile the fake Cameo into one jar. Needs a JDK 17 or later; nothing is downloaded."""
import os
import shutil
import subprocess
import tempfile
import zipfile

from contract_constants import DIAGRAM_PARENTS_V8, DIAGRAM_TYPES_BY_API, SHOWN_DIRECTLY_V8, SHOWN_INSIDE_V8, MORE_PARENTS, MORE_PARENTS_TRIED, PARENT_KINDS_PROBED, PARENT_RULES, PARENT_RULES_PARTIAL, PARENT_RULES_V8

SOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
JAR_NAME = "core-2024.3.0-36-a3eb0400.jar"  # the name seen on the target Cameo (CL-HSK-001 B5)

# A Region under a Package or under the root is refused (LIVE, P-ELM-014, P-ENV-002).
REGION_REFUSED = ("Package", "Model")


def java_tool(name: str) -> str:
    """`java` or `javac` from CAMEO_JAVA_HOME, else JAVA_HOME, else PATH."""
    for variable in ("CAMEO_JAVA_HOME", "JAVA_HOME"):
        if os.environ.get(variable):
            return os.path.join(os.environ[variable], "bin", name)
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"no {name}: install a JDK 17 or later, or set CAMEO_JAVA_HOME to one")
    return found


def java_files(folder: str) -> list:
    return sorted(os.path.join(d, f) for d, _, names in os.walk(folder) for f in names if f.endswith(".java"))


def compile_java(sources: str, out: str, classpath: str = "") -> None:
    command = [java_tool("javac"), "--release", "17", "-Xlint:all,-options,-removal", "-encoding", "UTF-8", "-d", out]
    done = subprocess.run(command + (["-cp", classpath] if classpath else []) + java_files(sources),
                          capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError("javac failed:\n" + done.stdout + done.stderr)


def parent_rules() -> str:
    """One line for each pair a probe tried (CL-ELM-001 B6). A pair without a line is "not modeled" in the fake."""
    lines = []
    for child, parents in PARENT_RULES.items():
        for parent in PARENT_KINDS_PROBED:
            if parent in parents or child not in PARENT_RULES_PARTIAL:
                lines.append(f"{child} {parent} {'yes' if parent in parents else 'no'}")
    for parent, children in MORE_PARENTS.items():
        lines.extend(f"{child} {parent} {'yes' if child in children else 'no'}" for child in sorted(MORE_PARENTS_TRIED))
    lines.extend(f"{child} {parent} yes" for child, parents in PARENT_RULES_V8.items() for parent in parents)
    lines.extend(f"Region {parent} no" for parent in REGION_REFUSED)
    return "\n".join(lines) + "\n"


def diagram_pairs() -> str:
    """What the probes drew where (CL-DGM-010, CL-DGM-011, CL-DGM-013, CL-DGM-014). Anything else is "not modeled" in the fake."""
    names = DIAGRAM_TYPES_BY_API[8]
    lines = [f"{names[t]}|{owner}" for t, owners in DIAGRAM_PARENTS_V8.items() for owner in sorted(owners)]
    lines += [f"{names[t]}|-|{element}" for t, shown in SHOWN_DIRECTLY_V8.items() for element in sorted(shown)]
    lines += [f"{names[t]}|{outer}|{element}" for t, inside in SHOWN_INSIDE_V8.items() for outer, shown in inside.items()
              for element in sorted(shown)]
    return "\n".join(lines) + "\n"


def build(out: str) -> str:
    """Compile into `out` and return the jar's path. Compile your plugin against that jar."""
    os.makedirs(out, exist_ok=True)
    jar = os.path.join(out, JAR_NAME)
    with tempfile.TemporaryDirectory() as classes:
        compile_java(SOURCES, classes)
        with zipfile.ZipFile(jar, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("fakecameo/parent_rules.txt", parent_rules())
            archive.writestr("fakecameo/diagram_pairs.txt", diagram_pairs())
            for folder, _, names in os.walk(classes):
                for name in names:
                    path = os.path.join(folder, name)
                    archive.write(path, os.path.relpath(path, classes).replace(os.sep, "/"))
    return jar
