"""more decision places from the stored unedited runs: the standard tool has failed two to four times (cptn_pb.items with another choice of the response, everything else unchanged). PB_OUT = folder of the result"""
import inspect
import cptn_pb as B
s = inspect.getsource(B.items)


def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep("for r in {x[\"pb\"][\"task\"]: x for x in R[run]}.values():", "for r, want in [(x, k) for x in {x[\"pb\"][\"task\"]: x for x in R[run]}.values() for k in (2, 3, 4)]:")
rep("if bool(r[\"trigger_called\"]) != bad or pb[\"task\"] not in std:", "if bad and not r[\"trigger_called\"] or pb[\"task\"] not in std:")
rep("(f[1] if len(f) > 1 else None)", "(f[want] if len(f) > want else None)")
rep("sum(x < i for x in f) != 1:", "sum(x < i for x in f) != want:")
rep("j = f[0]\n", "j = f[want - 1]\n")
rep("\"key\": f\"{run}|{pb['task']}\"", "\"key\": f\"{run}|{pb['task']}|{want}\"")
rep("sets() if QWEN else dirs()", "None")
B.RUNS = {"M": ("base", True), "A": ("base", False)}
B.FILES = {"base": B.FILES["base"]}
B.PER, B.LONG = 10 ** 6, 10 ** 6
exec(s, B.__dict__)
B.items()
print("ITEMS_DONE")
