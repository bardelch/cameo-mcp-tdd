#!/usr/bin/env python3
"""Compile the plugin against a Cameo and make the folder to install: a jar and plugin.xml.

    python build.py --cameo <Cameo's lib folder, or the fake Cameo's jar> [--out dist]

The JDK comes from CAMEO_JAVA_HOME, else JAVA_HOME, else the path. It must be 17 or later.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "cameo.mcp.bridge"
JAR = "cameo-mcp-bridge.jar"
with open(os.path.join(HERE, "src", "cameomcp", "Api.java"), encoding="utf-8") as source:
    VERSION = re.search(r'PLUGIN_VERSION = "([^"]+)"', source.read()).group(1)      # the one that status reports

# After the vendor's page "Plugin descriptor"; no live Cameo has loaded it yet (contract A-006).
PLUGIN_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<plugin id="{FOLDER}" name="Cameo MCP Bridge" version="{VERSION}" provider-name="cameo-mcp"
        class="cameomcp.BridgePlugin" ownClassloader="true">
    <requires>
        <api version="1.0"/>
    </requires>
    <runtime>
        <library name="{JAR}"/>
    </runtime>
</plugin>
"""


def java_tool(name):
    for variable in ("CAMEO_JAVA_HOME", "JAVA_HOME"):
        if os.environ.get(variable):
            return os.path.join(os.environ[variable], "bin", name)
    found = shutil.which(name)
    if not found:
        sys.exit(f"no {name}: install a JDK 17 or later, or set CAMEO_JAVA_HOME to one")
    return found


def files(folder, suffix):
    return sorted(os.path.join(d, f) for d, _, names in os.walk(folder) for f in names if f.endswith(suffix))


def main():
    parser = argparse.ArgumentParser(description="Build the Cameo MCP bridge plugin")
    parser.add_argument("--cameo", required=True, help="Cameo's lib folder, or one jar to compile against")
    parser.add_argument("--out", default=os.path.join(HERE, "dist"), help="where the plugin folder is made")
    args = parser.parse_args()

    cameo = os.path.abspath(args.cameo)
    classpath = files(cameo, ".jar") if os.path.isdir(cameo) else [cameo]
    if not classpath or not os.path.isfile(classpath[0]):
        sys.exit(f"no jar found at {cameo}")

    target = os.path.join(os.path.abspath(args.out), FOLDER)
    with tempfile.TemporaryDirectory() as work:
        classes = os.path.join(work, "classes")
        # A real Cameo has hundreds of jars, too many for a command line, so javac reads its options from a file.
        options = ["--release", "17", "-encoding", "UTF-8", "-proc:none", "-d", classes,
                   "-cp", os.pathsep.join(classpath), *files(os.path.join(HERE, "src"), ".java")]
        argfile = os.path.join(work, "javac.args")
        with open(argfile, "w", encoding="utf-8") as out:
            for option in options:
                escaped = option.replace("\\", "\\\\").replace('"', '\\"')
                out.write(f'"{escaped}"\n')
        if subprocess.run([java_tool("javac"), "@" + argfile]).returncode:
            sys.exit("javac failed")
        os.makedirs(target, exist_ok=True)
        with zipfile.ZipFile(os.path.join(target, JAR), "w", zipfile.ZIP_DEFLATED) as jar:
            jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\n\r\n")
            for path in files(classes, ".class"):
                jar.write(path, os.path.relpath(path, classes).replace(os.sep, "/"))
    with open(os.path.join(target, "plugin.xml"), "w", encoding="utf-8", newline="\n") as out:
        out.write(PLUGIN_XML)
    print(target)


if __name__ == "__main__":
    main()
