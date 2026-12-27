#!/usr/bin/env python3
"""check_timer_sleep (Fixed rule, timer_sleep): FAIL if a function used as timer callback (TimerStart/TimerStartBJ),
trigger condition (TriggerAddCondition/Condition/Filter), or enum callback (ForGroup/ForGroupBJ/ForForce/
EnumDestructablesInRect/EnumItemsInRect/GroupEnum*) reaches TriggerSleepAction/PolledWait/TriggerWaitForSound/
TriggerSleepActionBJ, or a TransmissionFromUnitWithNameBJ/TransmissionFromUnitTypeWithNameBJ call with wait true,
directly or via direct calls. Such waits kill the thread silently -> the rest never runs.
ExecuteFunc("...") is not a thread boundary: it runs in the same thread, so waits in the called function still kill the
timer thread, and ExecuteFunc targets are followed. TriggerExecute or a new trigger/timer thread starts a new thread (not followed).
Usage: check_timer_sleep.py map.w3x|map.j"""
import sys,re,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from check_defeat_condition import load
SLEEP={'TriggerSleepAction','PolledWait','TriggerWaitForSound','TriggerSleepActionBJ','PolledWaitBJ'}
# transmission helpers whose last argument (wait) is true block the caller: they wait via WaitTransmissionDuration,
# which calls TriggerSleepAction. With wait false they return immediately.
TRANS={'TransmissionFromUnitWithNameBJ','TransmissionFromUnitTypeWithNameBJ'}
def _split_args(s):
    out=[]; d=0; cur=''
    for ch in s:
        if ch==',' and d==0: out.append(cur.strip()); cur=''; continue
        d+=(ch=='(')-(ch==')'); cur+=ch
    out.append(cur.strip()); return out
def blocking_transmissions(body):
    hits=set()
    for name in TRANS:
        for m in re.finditer(r'\b'+name+r'\s*\(', body):
            i=m.end()-1; d=0
            for j in range(i,len(body)):
                d+=(body[j]=='(')-(body[j]==')')
                if d==0:
                    a=_split_args(body[i+1:j])
                    if a and a[-1]=='true': hits.add(name)
                    break
    return hits
KW={'if','elseif','and','or','not','return','function','set','call','loop','exitwhen'}
def check(src):
    orig=src
    # blank string contents but keep the length, so call arguments can be read from the original text
    src=re.sub(r'"(?:\\.|[^"\\])*"', lambda m: '"' + 'x'*(len(m.group(0))-2) + '"', src)
    src=re.sub(r'//[^\n]*', lambda m: ' '*len(m.group(0)), src)
    funcs={m.group(1):m.group(2) for m in re.finditer(r'^\s*(?:constant\s+)?function\s+(\w+)\b[^\n]*$(.*?)^\s*endfunction',src,re.M|re.S)}
    rawf={m.group(1):m.group(2) for m in re.finditer(r'^\s*(?:constant\s+)?function\s+(\w+)\b[^\n]*$(.*?)^\s*endfunction',orig,re.M|re.S)}
    calls={}
    for f,b in funcs.items():
        b2=re.sub(r'function\s+\w+','',b)   # callback references are not direct calls
        calls[f]={c for c in re.findall(r'\b(\w+)\s*\(',b2) if c not in KW}
        calls[f]|={c for c in re.findall(r'\bExecuteFunc\s*\(\s*"(\w+)"',rawf.get(f,'')) if c in funcs}
    roots={}
    pats=[(r'\bTimerStart(?:BJ)?\s*\([^\n]*?function\s+(\w+)','timer'),
          (r'\b(?:Condition|Filter)\s*\(\s*function\s+(\w+)','condition/filter'),
          (r'\b(?:ForGroup|ForGroupBJ|ForForce|ForForceBJ|EnumDestructablesInRect|EnumDestructablesInRectAll|EnumDestructablesInCircleBJ|EnumItemsInRect|EnumItemsInRectBJ)\s*\([^\n]*?function\s+(\w+)','enum')]
    for p,k in pats:
        for m in re.finditer(p,src): roots.setdefault(m.group(1),k)
    bad=[]
    for r,k in sorted(roots.items()):
        if r not in funcs: continue
        stack=[(r,(r,))]; seen=set()
        while stack:
            f,path=stack.pop()
            if f in seen: continue
            seen.add(f)
            hit=(calls.get(f,set())&SLEEP)|blocking_transmissions(funcs.get(f,''))
            if hit: bad.append((k,' -> '.join(path+(sorted(hit)[0],)))); break
            for c in calls.get(f,()):
                if c in funcs: stack.append((c,path+(c,)))
    return bad
if __name__=='__main__':
    src=load(sys.argv[1]); bad=check(src)
    for k,p in bad: print(f'FAIL {k} callback waits: {p}')
    print('RESULT', 'FAIL' if bad else 'PASS', f'({len(bad)} waiting callbacks)')
    sys.exit(1 if bad else 0)
