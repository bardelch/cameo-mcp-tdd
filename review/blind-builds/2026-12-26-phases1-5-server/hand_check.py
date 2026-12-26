"""Drive the server by hand against the fake plugin in a process of its own, at API 5 and at API 1.

Run: python3 hand_check.py > hand_run.txt
"""
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.join(os.path.dirname(HERE), "cameo-implementer-package")


def start_fake(api):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-S", "-m", "fake_plugin", "--scenario", "sysml-project", "--port", str(port),
                                "--api", str(api)], cwd=PACKAGE, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return process, port
        except OSError:
            time.sleep(0.1)
    process.kill()
    raise SystemExit("the fake did not start")


class Client:
    def __init__(self, port):
        env = dict(os.environ, PYTHONPATH=HERE, CAMEO_BRIDGE_PORT=str(port))
        self.process = subprocess.Popen([sys.executable, "-S", "-m", "cameo_mcp_server"], env=env,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.number = 0

    def send(self, message):
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()

    def request(self, method, params=None):
        self.number += 1
        self.send({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params or {}})
        return json.loads(self.process.stdout.readline())

    def tool(self, name, /, **arguments):
        result = self.request("tools/call", {"name": name, "arguments": arguments})["result"]
        shown = json.dumps(result["structuredContent"])
        print("\n> %s %s\n  isError=%s %s" % (name, json.dumps(arguments), result["isError"],
                                             shown if len(shown) < 1500 else shown[:1500] + " ..."))
        for item in result["content"][1:]:
            data = base64.b64decode(item["data"])
            print("  %s item, %s, %d bytes, PNG header %s, size %s" % (
                item["type"], item["mimeType"], len(data), data[:8] == b"\x89PNG\r\n\x1a\n", struct.unpack(">II", data[16:24])))
        return result["structuredContent"]

    def close(self):
        self.process.stdin.close()
        print("\nserver exit status", self.process.wait(10))
        self.process.stdout.close()


def with_api(api, steps):
    print("\n================ fake plugin at API %d" % api)
    fake, port = start_fake(api)
    try:
        client = Client(port)
        try:
            print("initialize ->", json.dumps(client.request("initialize", {"protocolVersion": "2025-06-18"})["result"]))
            client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            steps(client)
        finally:
            client.close()
    finally:
        fake.terminate()
        print("fake stopped, status", fake.wait(10))


def full(client):
    tools = client.request("tools/list")["result"]["tools"]
    print("tools/list -> %d tools: %s" % (len(tools), ", ".join(tool["name"] for tool in tools)))
    client.tool("cameo_status")
    root = client.tool("cameo_get_project")["root_model_id"]
    package = client.tool("cameo_create_element", type="Package", name="Hand check", parent_id=root)["id"]
    pump = client.tool("cameo_create_element", type="Block", name="Pump", parent_id=package)["id"]
    device = client.tool("cameo_create_element", type="Block", name="Gerät", parent_id=package)["id"]
    link = client.tool("cameo_create_relationship", type="Generalization", source_id=pump, target_id=device)["id"]
    diagram = client.tool("cameo_create_diagram", type="BDD", name="Structure", parent_id=package)["id"]
    client.tool("cameo_add_to_diagram", diagram_id=diagram, element_id=device, x=100, y=50)
    client.tool("cameo_add_to_diagram", diagram_id=diagram, element_id=pump, x=100, y=300)
    client.tool("cameo_check_diagram", diagram_id=diagram)
    client.tool("cameo_add_diagram_path", diagram_id=diagram, relationship_id=link)
    client.tool("cameo_get_diagram", diagram_id=diagram)
    client.tool("cameo_get_diagram_image", diagram_id=diagram)
    client.tool("cameo_check_diagram", diagram_id=diagram, expected_element_ids=[pump, device, link])
    client.tool("cameo_check_requirements", root_id=package)
    client.tool("cameo_get_trace_graph", element_id=pump)
    client.tool("cameo_check_diagram", diagram_id="query")


def old(client):
    client.tool("cameo_status")
    client.tool("cameo_get_project")
    client.tool("cameo_create_diagram", type="BDD", name="Structure", parent_id="x")
    client.tool("cameo_check_traceability", root_id="x")


if __name__ == "__main__":
    with_api(5, full)
    with_api(1, old)
