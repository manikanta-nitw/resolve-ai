"""Generate a self-contained simulation with precomputed agent outputs."""
import json
import os
from pathlib import Path
from investigation import CASES, fixture, investigate

def export():
    if os.getenv("RESOLVE_API_KEY"):
        raise RuntimeError("Unset RESOLVE_API_KEY for an offline export")
    cases = [fixture(name,10482+i,n) for i,(name,n) in enumerate(zip(
        CASES,[50000,8250,27500,14900,9600,36000,68000],strict=True))]
    answers = {f"{c['name']}/{t}/{p}":investigate(dict(c,second=t,posted=bool(p)))
               for c in cases for t in (60,130,180) for p in (0,1)}
    data = json.dumps(dict(cases=cases,answers=answers)).replace("<",r"\u003c")
    script = "<script>window.DEMO="+data+";\n"+Path("app.js").read_text()+"</script>"
    Path("Resolve-AI.html").write_text(Path("index.html").read_text().replace(
        '<script src="/app.js"></script>',script))

if __name__ == "__main__":
    export()
