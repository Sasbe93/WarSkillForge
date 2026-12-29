#!/usr/bin/env python3
"""Custom-race inheritance check (race_inheritance: a Wisp-based custom unit could still build Night Elf buildings).
For maps with race_*.json next to them: every race unit (units[] in the JSON) is a custom w3u type derived from a stock unit.
Stock lists the custom type does NOT override are inherited. FAIL if the effective
  ubui (builds) / utra (trains) / ures (researches) / upgr (upgrades used) / uabi (abilities) / uhab (hero abilities) / urev / usei / umki
contain an id that is neither a race unit/upgrade from the JSON, nor a custom ability defined in war3map.w3a, nor listed in the
JSON "allowed" list (e.g. AInv). Base types missing from the stock data: every list field must be overridden explicitly,
otherwise FAIL (unknown inheritance). Race field (race_info_panel/race_level_display: a creep-based race unit showed 'Level 4'): the unit info panel shows the creep level for units whose
race (urac) is creeps/other/neutral (also critters/demon/commoner/naga). Every race unit needs an effective urac of human/orc/undead/nightelf;
FAIL if urac is not overridden on a neutral base (ids starting n/N) or set to a non-playable race. A delivered map that cannot be changed
lists `RACE_LEVEL_OK <id> <reason>` in a Design_Note next to it -> WARN instead of FAIL.
Hero voice gender (example: a female hero using a male stock voice): a Design_Note line `HERO_GENDER <id> female|male` (or the
race unit's "gender" in race_*.json) must match the gender of the effective sound set (w3u usnd or the base type's default, tools/voice_gender.py).
FAIL on mismatch or unknown sound set; `VOICE_OK <id> <reason>` in a Design_Note -> WARN.
Usage: check_custom_race_inheritance.py M.w3x [--race race.json] -> exit 1 on FAIL"""
import sys,os,json,glob
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from w3common import open_map
from check_summon_food import objs
from voice_gender import VOICE,BASE as VBASE
import re
PLAY=('human','orc','undead','nightelf')
FIELDS=('ubui','utra','ures','upgr','uabi','uhab','urev','usei','umki')
# Stock list values come from the real stock data (external/wc3data/warpack-stock-data-0.0.1/data/units, git-ignored) when it is
# installed; otherwise from the committed fallback table tools/wc3/stock_unit_lists.json (generated from the same stock data,
# every stock unit). The hand-written table missed inherited upgr lists (e.g. hpea Rhlh,Rguv) and had wrong lists, so custom
# units inheriting stock upgrade lists passed. The source used is always printed (INFO).
def _clean(v):
    v=str(v or '').strip()
    return '' if v in ('_','-') else v
def _slk(path):
    cols,rows,cur,rid={},{},None,None
    for l in open(path,encoding='latin1'):
        if not l.startswith('C;'): continue
        xm=re.search(r';X(\d+)',l); ym=re.search(r';Y(\d+)',l); km=re.search(r';K(.*)$',l.rstrip('\r\n'))
        if xm: x=int(xm.group(1))
        if ym: cur=int(ym.group(1))
        v=km.group(1) if km else ''
        if v.startswith('"') and v.endswith('"'): v=v[1:-1]
        if cur==1: cols[x]=v
        elif x==1: rid=v; rows[rid]={}
        elif rid: rows[rid][cols.get(x,x)]=v
    return rows
def _ini(path):
    out,cur={},None
    for l in open(path,encoding='latin1'):
        l=l.strip(); m=re.match(r'^\[(\w{4})\]$',l)
        if m: cur=out.setdefault(m.group(1),{}); continue
        if cur is not None and '=' in l and not l.startswith('//'):
            k,v=l.split('=',1); cur[k.strip()]=v.strip()
    return out
def load_stock_dir(U):
    bal=_slk(os.path.join(U,'unitbalance.slk')); ab=_slk(os.path.join(U,'unitabilities.slk')); da=_slk(os.path.join(U,'unitdata.slk'))
    wp=_slk(os.path.join(U,'unitweapons.slk')) if os.path.isfile(os.path.join(U,'unitweapons.slk')) else {}
    prof={}
    for f in sorted(glob.glob(os.path.join(U,'*unitfunc.txt'))):
        for k,v in _ini(f).items(): prof.setdefault(k,{}).update(v)
    pm={'ubui':'Builds','utra':'Trains','ures':'Researches','usei':'Sellitems','umki':'Makeitems'}
    out={}
    for uid in sorted(set(bal)|set(ab)|set(da)|set(prof)):
        e={}
        for fld,pk in pm.items():
            v=_clean(prof.get(uid,{}).get(pk))
            if v: e[fld]=v
        for fld,src,col in (('upgr',bal,'upgrades'),('uabi',ab,'abilList'),('uhab',ab,'heroAbilList')):
            v=_clean(src.get(uid,{}).get(col))
            if v: e[fld]=v
        for fld,v in (('urev',_clean(prof.get(uid,{}).get('Revive'))),('upar',_clean(bal.get(uid,{}).get('requirePlace'))),('urac',_clean(da.get(uid,{}).get('race')))):
            if v: e[fld]=v
        if bal.get(uid,{}).get('isbldg')=='1': e['isbldg']=1
        fm=_clean(bal.get(uid,{}).get('fmade'))
        if fm: e['ufma']=int(float(fm))
        wo=_clean(wp.get(uid,{}).get('weapsOn'))
        if wo: e['uaen']=int(float(wo))
        out[uid]=e
    return out
STOCK_SOURCE=''
def load_stock():
    global STOCK_SOURCE
    root=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')
    D=os.environ.get('WC3_STOCK_DATA',os.path.join(root,'external','wc3data','warpack-stock-data-0.0.1','data'))
    U=os.path.join(D,'units')
    if all(os.path.isfile(os.path.join(U,f)) for f in ('unitbalance.slk','unitabilities.slk','unitdata.slk')) and glob.glob(os.path.join(U,'*unitfunc.txt')):
        try:
            st=load_stock_dir(U)
            if st:
                STOCK_SOURCE='stock data %s'%os.path.normpath(U)
                return st
        except Exception as ex:  # unreadable stock data: use the fallback, say so
            print('INFO custom_race_inheritance: stock data %s could not be read (%s)'%(U,ex))
    fb=os.path.join(os.path.dirname(os.path.abspath(__file__)),'stock_unit_lists.json')
    STOCK_SOURCE='committed fallback table tools/wc3/stock_unit_lists.json (stock data not installed at %s)'%os.path.normpath(U)
    return json.load(open(fb))
STOCK=load_stock()
BLIGHT_CREATE={'Abgs','Abgl','Abgm'}
def ids(v): return [x.strip() for x in str(v or '').split(',') if x.strip()]
def check(f,races):
    m,names=open_map(f)
    w3u=objs(m.read('war3map.w3u'),False) if 'war3map.w3u' in names else {}
    w3a=objs(m.read('war3map.w3a'),True) if 'war3map.w3a' in names else {}
    fail=0
    print('INFO custom_race_inheritance: stock lists from %s (%d stock units)'%(STOCK_SOURCE,len(STOCK)))
    jn='war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
    used=m.read(jn) or b''; doo=m.read('war3mapUnits.doo') or b''  # race units never placed/created in the map are skipped
    for rp in races:
        R=json.load(open(rp)); own={u['id'] for u in R.get('units',[])}|{u if isinstance(u,str) else u.get('id') for u in R.get('upgrades',[])}
        ok=own|set(w3a)|set(R.get('allowed',[]))
        blight_rule=str(R.get('blight_rule') or '').strip().lower()
        blight_exc=set(R.get('blight_exceptions') or [])
        bldg_blight=[]
        for u in R.get('units',[]):
            uid=u['id']
            if uid not in w3u and not re.search(rb"(CreateUnit\w*|ReplaceUnitBJ|CreateNUnitsAtLoc)\([^\n]*'"+uid.encode()+rb"'",used) and uid.encode() not in doo:
                print('note %s (%s): not used in this map (not in w3u, not placed, not created by script), skipped'%(uid,u['name'])); continue
            if uid not in w3u: print('FAIL %s (%s): not a custom w3u type, inherits a stock race unit unchanged'%(uid,u['name'])); fail+=1; continue
            base,md=w3u[uid]; st=STOCK.get(base)
            rc=md.get('urac')
            if (rc is None and base[0] in 'nN') or (rc is not None and rc not in PLAY):
                dn=' '.join(open(x).read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(f)),'Design_Note*.md')))
                tag='WARN' if ('RACE_LEVEL_OK '+uid) in dn else 'FAIL'
                print('%s %s (%s) base %s: race field urac=%s shows a creep level; set urac to a playable race'%(tag,uid,u['name'],base,rc or 'inherited (creeps)'))
                fail+=tag=='FAIL'
            dn2=' '.join(open(x).read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(f)),'Design_Note*.md')))
            g=u.get('gender') or (re.search(r'HERO_GENDER\s+%s\s+(female|male)'%uid,dn2) or [None,None])[1]
            if g:
                snd=md.get('usnd') or VBASE.get(base); vg=VOICE.get(snd)
                if vg!=g:
                    tag='WARN' if ('VOICE_OK '+uid) in dn2 else 'FAIL'
                    print('%s %s (%s): gender %s but sound set %s is %s'%(tag,uid,u['name'],g,snd,vg or 'unknown')); fail+=tag=='FAIL'
            # blight_construction: a custom building on an undead base inherits requirePlace=blighted and cannot be built without blight
            if u.get('kind')=='building' or (st or {}).get('isbldg'):
                eff_uabi=md['uabi'] if 'uabi' in md else (st or {}).get('uabi','')
                uabi_src='override' if 'uabi' in md else ('inherited from '+base)
                bl_ab=[a for a in ids(eff_uabi) if a in BLIGHT_CREATE]
                bldg_blight.append((uid,u['name'],base,bl_ab,uabi_src))
                # #109 building-role audit: inherited supply (ufma) and attack enable (uaen) vs declared role/tooltip
                _sup_bases={'hhou','otrb','uzig','emow','ocbw'}
                _eff_ufma=int(md['ufma']) if 'ufma' in md else int((st or {}).get('ufma') if (st or {}).get('ufma') is not None else (10 if base in _sup_bases else 0))
                _eff_uaen=int(md['uaen']) if 'uaen' in md else int((st or {}).get('uaen') if (st or {}).get('uaen') is not None else (0 if base in _sup_bases else 1))
                _role=str(u.get('role') or '').strip().lower()
                _utub=str(md.get('utub') or '')
                _claims_atk=_role in ('tower','defense','attacker') or ('tower' in u['name'].lower() and _role!='supply') or (bool(re.search(r'attacks\s+(land|air)',_utub,re.I)) and "can't attack" not in _utub.lower())
                if _role=='supply' and _eff_ufma<=0:
                    print('FAIL %s (%s) base %s: role=supply but effective ufma=%d (must provide food)'%(uid,u['name'],base,_eff_ufma)); fail+=1
                if _claims_atk:
                    if _eff_ufma>0 and ('MULTI_SUPPLY_OK '+uid) not in dn2:
                        print('FAIL %s (%s) base %s: defense/tower building inherits supply ufma=%d from %s (reset ufma=0)'%(uid,u['name'],base,_eff_ufma,base)); fail+=1
                    if _eff_uaen==0:
                        print('FAIL %s (%s) base %s: tower/attacking building has effective uaen=0 and cannot attack (set uaen=1 and weapon fields)'%(uid,u['name'],base)); fail+=1
                if 'upar' in md: pv,psrc=md['upar'],'override'
                elif st is None: pv,psrc=None,None
                else: pv,psrc=st.get('upar',''),'inherited from '+base
                if pv is not None and 'blighted' in str(pv).lower():
                    race_eff=md.get('urac') or (st or {}).get('urac','')
                    others=[(w3u[x['id']][1].get('urac') or STOCK.get(w3u[x['id']][0],{}).get('urac','')) for x in R.get('units',[]) if x['id'] in w3u and x['id']!=uid]
                    others=[o for o in others if o in PLAY]
                    race_major=max(set(others),key=others.count) if others else ''
                    if race_eff!='undead' or (race_major and race_major!='undead'):
                        print('FAIL %s (%s) base %s: placement requirement upar=%s (%s) needs blight, but the building/race is not undead (urac %s, race %s); set upar empty for non-undead construction'%(uid,u['name'],base,pv,psrc,race_eff or '?',race_major or '?'))
                        fail+=1
            for fld in FIELDS:
                if fld in md: val,src=md[fld],'override'
                elif st is None:
                    print('FAIL %s (%s) base %s: unknown stock lists, field %s not overridden'%(uid,u['name'],base,fld)); fail+=1; continue
                else: val,src=st.get(fld,''),'inherited from '+base
                if fld=='urev' and isinstance(val,(int,float)): continue  # w3u urev = 'revives heroes' flag (0/1), not an id list
                bad=[i for i in ids(val) if i not in ok]
                if bad: print('FAIL %s (%s) %s %s: foreign ids %s'%(uid,u['name'],fld,src,','.join(bad))); fail+=1
        # blight_creation (#113): audit effective Abgs/Abgl/Abgm against declared blight_rule (or consistency)
        if blight_rule=='none':
            for uid,uname,base,bl_ab,usrc in bldg_blight:
                if bl_ab and uid not in blight_exc:
                    print('FAIL %s (%s) base %s: creates blight (%s, %s), violating race blight_rule=none'%(uid,uname,base,','.join(bl_ab),usrc)); fail+=1
        elif blight_rule=='all':
            for uid,uname,base,bl_ab,usrc in bldg_blight:
                if not bl_ab and uid not in blight_exc:
                    print('FAIL %s (%s) base %s: does not create blight (missing Abgs/Abgl/Abgm, %s), violating race blight_rule=all'%(uid,uname,base,usrc)); fail+=1
        elif blight_rule=='exceptions':
            for uid,uname,base,bl_ab,usrc in bldg_blight:
                if bl_ab and uid not in blight_exc:
                    print('FAIL %s (%s) base %s: creates blight (%s, %s) without being listed in blight_exceptions'%(uid,uname,base,','.join(bl_ab),usrc)); fail+=1
        elif len(bldg_blight)>=2:
            with_b=[x[0] for x in bldg_blight if x[3] and x[0] not in blight_exc]
            without_b=[x[0] for x in bldg_blight if not x[3] and x[0] not in blight_exc]
            if with_b and without_b:
                print('FAIL blight_consistency: mixed blight creation across buildings (creates blight: %s; no blight: %s); declare blight_rule ("none"|"all"|"exceptions") in race JSON and align uabi (Abgs/Abgl/Abgm)'%(','.join(with_b),','.join(without_b))); fail+=1
    print('RESULT %s: %s'%('FAIL' if fail else 'PASS',f)); return fail
def missing_race(path, what):
    """Never report PASS when the custom-race check could not run."""
    import glob as _glob, os as _os
    d = _os.path.abspath(path)
    if not _os.path.isdir(d):
        d = _os.path.dirname(d)
    declared = _glob.glob(_os.path.join(_glob.escape(d), 'custom_race*.md'))
    level = 'FAIL' if declared else 'WARN'
    reason = 'custom race documentation exists beside the map' if declared else 'the check was skipped'
    print('%s %s: no race_*.json; %s not checked (%s). Add race_*.json or pass --race if the map contains a custom race.' % (level, path, what, reason))
    print('RESULT %s: %s (no race_*.json)' % (level, path))
    return 1 if declared else 0


if __name__=='__main__':
    a=sys.argv[1:]; races=[a[i+1] for i,x in enumerate(a) if x=='--race']; maps=[x for i,x in enumerate(a) if x!='--race' and (i==0 or a[i-1]!='--race')]
    rc=0
    for f in maps:
        r=races or glob.glob(os.path.join(os.path.dirname(os.path.abspath(f)),'race_*.json'))
        if not r: rc|=missing_race(f,'custom-race inheritance'); continue
        rc|=bool(check(f,r))
    sys.exit(1 if rc else 0)
