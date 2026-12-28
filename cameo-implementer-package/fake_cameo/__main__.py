"""python -m fake_cameo build --out DIR
python -m fake_cameo run --plugin-class C --classpath P [--scenario S] [--port N] [--with-suite]"""
import argparse
import tempfile

from contract_constants import DEFAULT_PORT, SCENARIOS

from .build import build
from .cameo import FakeCameo

parser = argparse.ArgumentParser(prog="fake_cameo", description="The fake Cameo (test layer J)")
commands = parser.add_subparsers(dest="command", required=True)
make = commands.add_parser("build", help="compile the fake into a jar to compile your plugin against")
make.add_argument("--out", required=True)
run = commands.add_parser("run", help="run your plugin in the fake until you press Enter")
run.add_argument("--plugin-class", required=True)
run.add_argument("--classpath", required=True)
run.add_argument("--scenario", choices=SCENARIOS, default="sysml-project")
run.add_argument("--port", type=int, default=DEFAULT_PORT)
run.add_argument("--with-suite", action="store_true")
args = parser.parse_args()

if args.command == "build":
    print(build(args.out))
else:
    with tempfile.TemporaryDirectory() as out:
        cameo = FakeCameo(build(out), args.plugin_class, args.classpath, args.port, args.scenario, args.with_suite)
        try:
            print(f"{cameo.url}  scenario {args.scenario}  root {cameo.root_id}  suite {cameo.suite_id}")
            input("Press Enter to stop. ")
        except (EOFError, KeyboardInterrupt):
            pass
        finally:
            cameo.stop()
