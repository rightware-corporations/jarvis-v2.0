#!/usr/bin/env python3
"""Read-only static API contract inventory for Front B. No requests to the runtime."""
from importlib.metadata import distribution
from pathlib import Path
import ast, json, re
d=distribution("dodaios")
if d.version!="6.1.1":raise SystemExit("BLOCKED: installed version differs")
root=Path(d.locate_file("dodaios/ui/web")).resolve()
names=re.compile(r"chat|conversation|session|voice|audio|look|auth|permission|task|agent|mission|memory|workspace|document|tool|design",re.I)
def relevant(decorator):
    return isinstance(decorator,ast.Call) and isinstance(decorator.func,ast.Attribute) and decorator.func.attr in {"get","post","put","patch","delete","websocket","api_route"}
records=[]
for path in sorted(root.glob("*.py")):
    if not names.search(path.name):continue
    try:tree=ast.parse(path.read_text())
    except (SyntaxError,UnicodeError):continue
    for fn in ast.walk(tree):
        if not isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
        for dec in fn.decorator_list:
            if not relevant(dec):continue
            if not dec.args or not isinstance(dec.args[0],ast.Constant) or not isinstance(dec.args[0].value,str):continue
            records.append({"file":path.name,"line":fn.lineno,"handler":fn.name,"method":dec.func.attr.upper(),"route_fragment":dec.args[0].value,"parameters":[{"name":a.arg,"annotation":ast.unparse(a.annotation) if a.annotation else None} for a in fn.args.args+fn.args.kwonlyargs]})
print(json.dumps({"version":d.version,"scope":"public installed Python route declarations only; prefixes/auth/streaming not verified","routes":records},indent=2,ensure_ascii=False))
print("ROUTE_DECLARATIONS:",len(records))
print("RUNTIME_REQUESTS: 0")
print("RUNTIME_WRITES: 0")
