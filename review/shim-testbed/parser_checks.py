"""Exercise the shim's own JSON parser/encoder over raw HTTP (token t)."""
import http.client, json, sys
H = {"Content-Type": "application/json", "X-Probe-Token": "t"}
def post(raw):
    c = http.client.HTTPConnection("127.0.0.1", 18750, timeout=30)
    c.request("POST", "/probe", raw.encode("utf-8") if isinstance(raw, str) else raw, H)
    r = c.getresponse(); body = r.read(); c.close()
    assert body.isascii(), body
    return r.status, json.loads(body)
bad = 0
def check(name, cond, got):
    global bad
    print(("ok  " if cond else "FAIL"), name, "" if cond else got); bad += (not cond)
s, b = post(json.dumps({"code": 'return "\u00e9\U0001F600 \\"q\\" \\\\ \\t"', "thread": "http"}))
check("unicode + escapes round-trip", s == 200 and b.get("result") == '\u00e9\U0001F600 "q" \\ \t', (s, b))
s, b = post('{"code":"return 1","x":[1,{"y":null,"z":[true,false]}],"n":-1.5e3,"big":123456789012345678901234}')
check("nested, numbers, extra fields", s == 200 and b.get("result") == "1", (s, b))
s, b = post('  {\n "code" : "return 2" , "thread" : "http" }\r\n ')
check("whitespace", s == 200 and b.get("result") == "2" and "http" in b.get("ran_on", ""), (s, b))
s, b = post('{"code":"return \'\'\'\\/\\b\\f\\n\\r\\t\'\'\'","thread":"http"}')
# Groovy 2.5 normalises a raw CR inside a multi-line string to LF; Groovy 3 and 4 keep it.
check("all escapes", s == 200 and b.get("result") in ("/\b\f\n\r\t", "/\b\f\n\n\t"), (s, b))
s, b = post(json.dumps({"code": "throw new IllegalStateException('bo\u00e9m \"x\"')", "thread": "http"}))
check("error text encoded", s == 200 and b == {"ok": False, "error_type": "java.lang.IllegalStateException", "error_message": 'bo\u00e9m "x"'}, (s, b))
for raw in ['{"code":"return 1"', '{"code":"return 1"} x', '{"code":1}', '[]', '', '{"code":"a\nb"}',
            '{"code":"\\x"}', '{"code":"\\u12"}', "{'code':'1'}", '{"code":"1",}', '{"code" "1"}', 'nul',
            '{"code":"1","n":01}', '{"code":"1","n":1.}', '[' * 100000]:
    s, b = post(raw)
    check("rejects " + repr(raw[:24]), s == 400 and b.get("error_type") == "BadRequest", (s, b))
sys.exit(1 if bad else 0)
