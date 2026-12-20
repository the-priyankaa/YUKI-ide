#!/usr/bin/env python3
import os,sys,time,statistics,random,string
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT,'src'))
from stdedit import suggest

random.seed(0)
words=[''.join(random.choice(string.ascii_lowercase) for _ in range(8)) for _ in range(5000)]
lines=[]
for i in range(20000):
    a=words[i%len(words)]; b=words[(i*7)%len(words)]; c=words[(i*13)%len(words)]
    lines.append(f"def {a}_{i%1000}({b}, {c}):\n    return {b} + {c}\n")
# warm
dw=suggest.identifier_words(lines)
suggest.candidates('python', dw, 'ab')
samples=[]
for _ in range(20):
    t0=time.perf_counter(); dw=suggest.identifier_words(lines); t1=time.perf_counter(); s=suggest.candidates('python',dw,'ab'); t2=time.perf_counter()
    samples.append(((t1-t0)*1000,(t2-t1)*1000,len(dw),len(s)))
print('lines',len(lines))
print('scan_ms_p50', round(statistics.median(x[0] for x in samples),3))
print('cand_ms_p50', round(statistics.median(x[1] for x in samples),3))
print('unique_ids', samples[0][2], 'cand_n', samples[0][3])
