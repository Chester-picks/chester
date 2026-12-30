"""Checks that must hold before a change is trusted. Uses saved data only, no internet."""
import copy, itertools, json, re, subprocess
from datetime import datetime, timedelta
import chester as C
D = json.loads(C.DATA.read_text()); COL = D.get("college") or {"games": [], "picks": []}

# 1. grading, worked out by hand
g = dict(home="H", away="A", homeScore=24, awayScore=17, closeLine=6.0, closeTotal=44.0)
S = lambda side, line, odds=-110: C.grade(dict(kind="spread", side=side, line=line, odds=odds), g)
U = lambda line: C.grade(dict(kind="under", side="under", line=line, odds=-110), g)
assert S("H", -6.5)["result"] == "Win" and S("H", -7)["result"] == "Push" and S("H", -7.5)["result"] == "Loss"
assert S("A", 7.5)["result"] == "Win" and S("A", 6.5)["result"] == "Loss" and S("A", 7)["units"] == 0
assert U(41.5)["result"] == "Win" and U(41)["result"] == "Push" and U(40.5)["result"] == "Loss"
assert round(S("A", 7.5)["units"], 3) == .909 and S("A", 7.5, 120)["units"] == 1.2
assert S("H", -5)["clv"] == 1 and S("A", 7)["clv"] == 1 and U(45)["clv"] == 1
assert C.grade(dict(kind="spread", side="H", line=1, odds=-110), dict(g, homeScore=None)) is None

# 2. the saved file makes sense
for G, P in ((D["games"], D["picks"]), (COL["games"], COL["picks"])):
    by = {x["id"]: x for x in G}; assert len(by) == len(G), "a game is in the file twice"
    seen = [(p["bot"], p["game"]) for p in P]; assert len(set(seen)) == len(seen), "a bot has two picks on one game"
    for p in P:
        e = by[p["game"]]; assert p["bot"] in C.BOTS and p["side"] in (e["home"], e["away"], "under") and abs(p["odds"]) >= 100
        if p["status"] == "locked": assert datetime.fromisoformat(p["at"]) < datetime.fromisoformat(e["kick"]), "locked after kickoff"

# 3. Chester wakes up for a college final, and gives up after 8 hours
k = datetime(2026, 12, 30, 11, 30, tzinfo=C.ET); one = dict(games=[], college=dict(games=[dict(kick=k.isoformat(), homeScore=None)]))
assert C.next_due({}, one, k-timedelta(hours=1)) == k+timedelta(hours=3)
assert C.next_due({}, one, k+timedelta(hours=9)) is None

# 4. the page and the program grade every pick the same way, over many made-up finals
js = re.search(r"/\*grade\*/(.*?)/\*end\*/", (C.HERE/"index.html").read_text(), re.S)[1]; cases = []
for G, P in ((D["games"], D["picks"]), (COL["games"], COL["picks"])):
    by = {x["id"]: x for x in G}
    for p, (h, a) in itertools.product(P, ((None, None), (0, 0), (24, 17), (17, 24), (31, 28), (20, 23), (10, 40), (45, 3))):
        cases.append((p, dict(by[p["game"]], homeScore=h, awayScore=a)))
out = subprocess.run(["node", "-e", js+";const c=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(c.map(([p,g])=>grade(p,g))))"], input=json.dumps(cases), text=True, capture_output=True, check=True).stdout
for (p, g), j in zip(cases, json.loads(out), strict=True):
    r = C.grade(p, g)
    assert (r is None) == (j is None), (p, g)
    if r: assert r["result"] == j["r"] and abs(r["units"]-j["units"]) < 1e-9 and (r["clv"] is None) == (j["clv"] is None) and abs((r["clv"] or 0)-(j["clv"] or 0)) < 1e-9, (p, g, r, j)
print("all good:", len(cases), "page grades compared")
