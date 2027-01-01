"""python -m fake_plugin --scenario sysml-project --port 18740"""
import argparse
import time

from contract_constants import DEFAULT_PORT, SCENARIOS, SWITCHES, TEST_TOKEN

from .server import FakePlugin


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m fake_plugin")
    parser.add_argument("--scenario", choices=SCENARIOS, default="sysml-project")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--api", type=int, choices=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12), default=1, help="api_version: 1 is Phase 1, 2 adds Phase 2, 3 adds Phase 3, 4 adds Phase 4a, 5 adds Phase 5, 6 adds release 0.2, 7 adds release 0.3, 8 adds release 0.4, 9 adds release 0.5, 10 adds release 0.6")
    parser.add_argument("--with-suite", action="store_true", help="put a hand-made validation suite in the model and print its ID (contract G-019)")
    parser.add_argument("--switch-on", action="append", choices=SWITCHES, default=[], metavar="NAME",
                        help="switch on what is off otherwise (contract G-025): " + " or ".join(SWITCHES) + "; may be repeated")
    parser.add_argument("--token", default=TEST_TOKEN, help="what every request must carry (contract G-029); default: %(default)s")
    args = parser.parse_args()
    fake = FakePlugin(args.scenario, port=args.port, api_version=args.api, with_suite=args.with_suite,
                      switches=args.switch_on, token=args.token).start()
    print(f"fake plugin ({args.scenario}, api {args.api}) listening on {fake.url}  (Ctrl+C to stop)")
    print(f"token={args.token}")
    if fake.model.suite_id:
        print(f"validation suite: {fake.model.suite_id}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        fake.stop()


main()
