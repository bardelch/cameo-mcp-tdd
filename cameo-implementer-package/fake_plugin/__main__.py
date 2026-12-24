"""python -m fake_plugin --scenario sysml-project --port 18740"""
import argparse
import time

from contract_constants import DEFAULT_PORT, SCENARIOS

from .server import FakePlugin


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m fake_plugin")
    parser.add_argument("--scenario", choices=SCENARIOS, default="sysml-project")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--api", type=int, choices=(1, 2, 3, 4, 5), default=1, help="api_version: 1 is Phase 1, 2 adds Phase 2, 3 adds Phase 3, 4 adds Phase 4a, 5 adds Phase 5")
    args = parser.parse_args()
    fake = FakePlugin(args.scenario, port=args.port, api_version=args.api).start()
    print(f"fake plugin ({args.scenario}, api {args.api}) listening on {fake.url}  (Ctrl+C to stop)")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        fake.stop()


main()
