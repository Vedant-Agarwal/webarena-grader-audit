"""Print the demo table: for each way of breaking a run, how many runs each grader still accepts."""
import ast, json, os
ROWS = [("orig", "untouched (correct)"), ("host", "same run, different host name"), ("hdrcase", "same run, header names lower-cased"),
        ("reload", "same run, final page reloaded"), ("extra_get", "same run, one unrelated page view added"),
        ("reorder_body", "same run, form fields reordered"), ("drop_write", "every write removed (task not done)"),
        ("alter_checked", "a checked value made wrong"), ("wrong_target", "write sent to a different object"),
        ("err_status", "server answered with an error"), ("claim_fail", "agent reports FAILURE"),
        ("undo_after", "correct write, later overwritten"), ("extra_write", "correct write plus an unrequested one")]
print(f"{'what was changed':42s} {'runs':>4s} {'official passes':>16s} {'adapter gives credit':>21s} {'adapter mean':>13s}")
for v, label in ROWS:
    d = next((p for p in (f"runs/demo-var/{v}", f"runs/demo-var2/{v}") if os.path.isdir(p)), None)
    log = f"logs/bg_demo_{v}.txt"
    if not d or not os.path.exists(log):
        continue
    ids = sorted(x for x in os.listdir(d) if x.isdigit())
    off = sum(json.load(open(f"{d}/{i}/eval_result.json"))["score"] == 1 for i in ids)
    bg = [ast.literal_eval(l)["browsergym"] for l in open(log) if l.startswith("{")]
    print(f"{label:42s} {len(ids):4d} {off:16d} {sum(b > 0 for b in bg):21d} {sum(bg) / max(1, len(bg)):13.2f}")
