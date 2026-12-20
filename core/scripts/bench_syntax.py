#!/usr/bin/env python3
"""Syntax tokenize benchmark (stdlib only)."""
from __future__ import annotations
import os, sys, time, statistics
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT,'src'))
from stdedit.languages import schema

SAMPLES = {
    'python': "def foo(x):\n    # comment\n    return x + 123\nclass C:\n    pass\n",
    'javascript': "function foo(x){ // c\n  return x + 1; }\nconst s = \"hi\";\n",
    'json': '{"name": "yuki", "n": 1, "ok": true, "arr": [1,2,3]}\n',
    'html': '<div class="x">hello</div><!-- c -->\n',
}
def bench(lang, text, n=5000):
    lines=text.splitlines() or ['']
    # warm
    for ln in lines: schema.tokenize(ln, lang)
    times=[]
    for _ in range(n):
        t0=time.perf_counter()
        for ln in lines:
            schema.tokenize(ln, lang)
        times.append((time.perf_counter()-t0)*1000)
    return {'lang':lang,'lines':len(lines),'n':n,'ms_p50':round(statistics.median(times),3),'ms_min':round(min(times),3)}

def main():
    for lang,text in SAMPLES.items():
        print(bench(lang,text))
if __name__=='__main__':
    main()
