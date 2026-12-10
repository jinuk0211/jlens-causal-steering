"""Zip-fix checks (CPU): patched backend from tmp_zip/src (PYTHONPATH) vs the live file.  Unit cases from h-04's spec,
then a replay of every logged agent turn: airline must parse identically, retail may differ only by int -> str on
string-typed parameters.  Run from tau2-bench/ with PYTHONPATH=<R>/tmp_zip/src."""

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
import tau2.agent.jlens_backend as new  # noqa: E402

assert "/tmp_zip/src/" in new.__file__, new.__file__
spec = importlib.util.spec_from_file_location("jb_old", R / "tau2-bench/src/tau2/agent/jlens_backend.py")
old = importlib.util.module_from_spec(spec)
sys.modules["jb_old"] = old
spec.loader.exec_module(old)
assert not hasattr(old, "tool_parameter_schemas")

from tau2.domains.airline.environment import get_environment as air_env  # noqa: E402
from tau2.domains.retail.environment import get_environment as ret_env  # noqa: E402

SCHEMAS = {"airline": new.tool_parameter_schemas(air_env().get_tools()),
           "retail": new.tool_parameter_schemas(ret_env().get_tools())}
assert len(SCHEMAS["airline"]) == 14 and len(SCHEMAS["retail"]) == 16, {k: len(v) for k, v in SCHEMAS.items()}
assert SCHEMAS["retail"]["find_user_id_by_name_zip"]["zip"]["type"] == "string"
fails = []


def check(label, got, want):
    ok = got == want and type(got) is type(want) and (
        not isinstance(want, list) or all(type(a) is type(b) for a, b in zip(got, want)))
    print(("ok  " if ok else "FAIL"), label, repr(got))
    if not ok:
        fails.append((label, got, want))


def xml(name, **params):
    body = "".join(f"<parameter={k}>\n{v}\n</parameter>\n" for k, v in params.items())
    return f"<think>\n\n</think>\n\n<tool_call>\n<function={name}>\n{body}</function>\n</tool_call>"


def one(mod, text, schemas):
    calls = mod.parse_qwen_tool_calls(text, schemas) if mod is new else mod.parse_qwen_tool_calls(text)
    assert len(calls) == 1, calls
    return calls[0]


RET, AIR = SCHEMAS["retail"], SCHEMAS["airline"]
t = xml("find_user_id_by_name_zip", first_name="Yusuf", last_name="Rossi", zip="46236")
check("zip 46236 -> str", one(new, t, RET).arguments, {"first_name": "Yusuf", "last_name": "Rossi", "zip": "46236"})
check("zip 46236 old parser (bug) -> int", one(old, t, None).arguments["zip"], 46236)
check("zip leading zero 02134 -> str", one(new, xml("find_user_id_by_name_zip", first_name="A", last_name="B", zip="02134"), RET).arguments["zip"], "02134")
check("product_id digits -> str", one(new, xml("get_product_details", product_id="6086499569"), RET).arguments, {"product_id": "6086499569"})
check("item_id digits -> str", one(new, xml("get_item_details", item_id="1008292230"), RET).arguments, {"item_id": "1008292230"})
for raw in ('["1008292230"]', "[1008292230]", "['1008292230']"):
    a = one(new, xml("return_delivered_order_items", order_id="#W2378156", item_ids=raw, payment_method_id="credit_card_9513926"), RET).arguments
    check(f"item_ids {raw} -> list[str]", a["item_ids"], ["1008292230"])
a = one(new, xml("exchange_delivered_order_items", order_id="#W2378156", item_ids="[1008292230, 4983901480]",
                 new_item_ids='["7706410293", 4983901480]', payment_method_id="credit_card_9513926"), RET).arguments
check("exchange item_ids mixed -> list[str]", (a["item_ids"], a["new_item_ids"]), (["1008292230", "4983901480"], ["7706410293", "4983901480"]))
a = one(new, xml("modify_pending_order_address", order_id="#W2378156", address1="123 Main St", address2="Suite 4",
                 city="Philadelphia", state="PA", country="USA", zip="19122"), RET).arguments
check("modify_pending_order_address zip -> str", a["zip"], "19122")
t = xml("update_reservation_baggages", reservation_id="4NQLHD", total_baggages="2", nonfree_baggages="0", payment_id="credit_card_7815826")
check("airline total_baggages stays int", one(new, t, AIR).arguments, {"reservation_id": "4NQLHD", "total_baggages": 2, "nonfree_baggages": 0, "payment_id": "credit_card_7815826"})
check("send_certificate amount int", one(new, xml("send_certificate", user_id="mia_li_3668", amount="150"), AIR).arguments["amount"], 150)
flights = '[{"flight_number": "HAT190", "date": "2024-05-15"}]'
pax = '[{"first_name": "Mia", "last_name": "Li", "dob": "1990-04-05"}]'
pay = '[{"payment_id": "credit_card_7815826", "amount": 300}]'
airline_texts = [
    t,
    xml("book_reservation", user_id="mia_li_3668", origin="JFK", destination="SEA", flight_type="one_way", cabin="economy",
        flights=flights, passengers=pax, payment_methods=pay, total_baggages="1", nonfree_baggages="0", insurance="no"),
    xml("update_reservation_flights", reservation_id="4NQLHD", cabin="business", flights=flights, payment_id="gift_card_1"),
    xml("search_direct_flight", origin="JFK", destination="SEA", date="2024-05-15"),
    xml("get_reservation_details", reservation_id="4NQLHD"),
    xml("calculate", expression="300 * 2 - 50"),
]
for i, text in enumerate(airline_texts):
    a, b = one(old, text, None), one(new, text, AIR)
    check(f"airline call {i} same before/after", (b.name, b.arguments, b.name_span, b.arguments_span),
          (a.name, a.arguments, a.name_span, a.arguments_span))
js = '<tool_call>\n{"name": "find_user_id_by_name_zip", "arguments": {"first_name": "A", "last_name": "B", "zip": 46236}}\n</tool_call>'
check("JSON tool_call path unchanged (explicit int kept)", one(new, js, RET).arguments["zip"], 46236)
check("unknown tool keeps legacy", one(new, xml("no_such_tool", x="123"), RET).arguments, {"x": 123})
check("unknown param keeps legacy", one(new, xml("find_user_id_by_name_zip", zip="1", extra="5"), RET).arguments, {"zip": "1", "extra": 5})
check("no schema keeps legacy", one(new, xml("find_user_id_by_name_zip", zip="46236"), None).arguments, {"zip": 46236})
c = new._convert_xml_parameter
check("string quoted keeps legacy unquote", c('"abc"', {"type": "string"}), "abc")
check("string 'null' -> 'null'", c("null", {"type": "string"}), "null")
check("anyOf string|null digits -> str", c("123", {"anyOf": [{"type": "string"}, {"type": "null"}]}), "123")
check("integer '07' -> 7", c("07", {"type": "integer"}), 7)
check("integer 'abc' -> raw", c("abc", {"type": "integer"}), "abc")
check("number '3.5' -> 3.5", c("3.5", {"type": "number"}), 3.5)
check("number '3' -> 3 (json)", c("3", {"type": "number"}), 3)
check("boolean 'True' -> True", c("True", {"type": "boolean"}), True)
check("boolean 'false' -> False", c("false", {"type": "boolean"}), False)
check("boolean 'maybe' -> raw", c("maybe", {"type": "boolean"}), "maybe")
check("object python literal", c("{'a': 1}", {"type": "object"}), {"a": 1})
check("array garbage -> raw", c("[1, 2", {"type": "array", "items": {"type": "string"}}), "[1, 2")
check("array of objects untouched", c(pax, AIR["book_reservation"]["passengers"]), json.loads(pax))
msg, calls = new.assistant_message_from_generation(xml("find_user_id_by_name_zip", first_name="Yusuf", last_name="Rossi", zip="19122"),
                                                   generation_time_seconds=0.1, prompt_tokens=1, completion_tokens=1, tool_schemas=RET)
check("assistant_message_from_generation with schemas", msg.tool_calls[0].arguments["zip"], "19122")
msg, calls = new.assistant_message_from_generation(xml("find_user_id_by_name_zip", zip="19122"),
                                                   generation_time_seconds=0.1, prompt_tokens=1, completion_tokens=1)
check("assistant_message_from_generation without schemas (legacy)", msg.tool_calls[0].arguments["zip"], 19122)
src = Path(new.__file__).read_text()
check("generate threads tool_schemas into both parse calls", src.count("tool_schemas=tool_schemas"), 2)

print("== replay of logged agent turns (old parser vs new parser with the domain schemas)")
TEL = Path("data/jlens-telemetry")
for dom in ("airline", "retail"):
    turns = ncalls = same = 0
    diff = Counter()
    bad = []
    for f in sorted(TEL.glob(f"*/{dom}/*/*.jsonl")):
        for line in f.open():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = rec.get("generated_text") or ""
            turns += 1
            a, b = old.parse_qwen_tool_calls(text), new.parse_qwen_tool_calls(text, SCHEMAS[dom])
            if len(a) != len(b):
                bad.append((str(f), "count", len(a), len(b)))
                continue
            for x, y in zip(a, b):
                ncalls += 1
                if (x.name, x.name_span, x.arguments_span, list(x.arguments)) != (y.name, y.name_span, y.arguments_span, list(y.arguments)):
                    bad.append((str(f), "shape", x.name))
                    continue
                if x.arguments == y.arguments and all(type(x.arguments[k]) is type(y.arguments[k]) for k in x.arguments):
                    same += 1
                    continue
                for k in x.arguments:
                    u, v = x.arguments[k], y.arguments[k]
                    if u == v and type(u) is type(v):
                        continue
                    prop = SCHEMAS[dom].get(x.name, {}).get(k, {})
                    if prop.get("type") == "string" and isinstance(u, (int, float)) and v == str(u):
                        diff[f"{x.name}.{k} int->str"] += 1
                    elif prop.get("type") == "array" and isinstance(u, list) and v == [str(e) for e in u]:
                        diff[f"{x.name}.{k} list[int]->list[str]"] += 1
                    else:
                        bad.append((str(f), x.name, k, repr(u)[:40], repr(v)[:40]))
    print(f"{dom}: turns {turns}, calls {ncalls}, identical {same}, changed {ncalls - same}; changes {dict(diff)}; unexpected {len(bad)}")
    for b_ in bad[:10]:
        print("   UNEXPECTED", b_)
    if bad:
        fails.append((dom, "replay unexpected", len(bad)))
    if dom == "airline" and ncalls != same:
        fails.append((dom, "airline changed", ncalls - same))

print("ZIPFIX_TESTS PASS" if not fails else f"ZIPFIX_TESTS FAIL {len(fails)}: {fails}")
