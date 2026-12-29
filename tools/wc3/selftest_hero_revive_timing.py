#!/usr/bin/env python3
"""Regression selftest (#124): the generated hero-revive step computes the level-scaled revive time from stock data and
map overrides, waits long enough (with the full computed time as fallback when shortening has no effect) and reports
whether the hero is alive, at the altar and revived at the expected time.

Executes the generated JASS in a small interpreter with a simulated game. Works without stock data; when stock data is
installed, the values read from it are compared as well.

Run from the repository root:
  python3 tools/wc3/selftest_hero_revive_timing.py
"""
import math
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "mission_testmap"), os.path.join(HERE, "..", "lib", "wc3")]
import gen_trigger_test as G  # noqa: E402
import stockunits as SU  # noqa: E402

ERRORS = []
BASE = """globals
endglobals
function main takes nothing returns nothing
endfunction
function config takes nothing returns nothing
endfunction
"""
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"' + r"|'[^']*'|//.*|\s+|.")


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def fourcc(s):
    return int.from_bytes(s.encode("latin1"), "big")


def expression(e, integers):
    out = []
    for tok in re.findall(r'"(?:\\.|[^"\\])*"' + r"|'[^']*'|[A-Za-z_]\w*|\d+\.\d*|\.\d+|\d+|\s+|.", e):
        if tok.startswith("'") and len(tok) == 6:
            out.append(str(fourcc(tok[1:-1])))
        elif tok == "null":
            out.append("None")
        elif tok in ("true", "false"):
            out.append(tok.capitalize())
        elif tok == "function":
            out.append("")
        else:
            out.append(tok)
    x = "".join(out)
    # the revive id conversion is the only integer division in the simulated functions
    x = re.sub(r"\bid / 256\b", "id // 256", x)
    return x


def compile_function(src):
    m = re.match(r"function (\w+) takes (.*?) returns \w+\n(.*)\nendfunction", src, re.S)
    name, params, body = m.groups()
    args = [] if params.strip() == "nothing" else [p.strip().split()[-1] for p in params.split(",")]
    out = ["def %s(%s):" % (name, ", ".join(args))]
    assigned = sorted(set(re.findall(r"^\s*set\s+(gTT\w+)\s*=", body, re.M)))
    if assigned:
        out.append("    global " + ", ".join(assigned))
    stack = []
    depth = 1

    def emit(line, d=None):
        out.append("    " * (depth if d is None else d) + line)

    for raw in body.splitlines():
        line = "".join("" if t.startswith("//") else t for t in TOKEN.findall(raw)).strip()
        if not line:
            continue
        x = expression(line, None)
        if x.startswith("local "):
            d = x[6:].split(None, 1)[1]
            emit(d if "=" in d else d + " = None")
        elif x.startswith("set "):
            emit(x[4:])
        elif x.startswith("call "):
            emit(x[5:])
        elif x.startswith("exitwhen "):
            emit("if " + x[9:] + ":")
            emit("break", depth + 1)
        elif x.startswith("if "):
            emit("if " + x[3:].rsplit(" then", 1)[0] + ":")
            stack.append("if")
            depth += 1
            emit("pass")
        elif x.startswith("elseif "):
            depth -= 1
            emit("elif " + x[7:].rsplit(" then", 1)[0] + ":")
            depth += 1
            emit("pass")
        elif x == "else":
            depth -= 1
            emit("else:")
            depth += 1
            emit("pass")
        elif x == "endif":
            stack.pop()
            depth -= 1
        elif x == "loop":
            emit("while True:")
            stack.append("loop")
            depth += 1
        elif x == "endloop":
            stack.pop()
            depth -= 1
        elif x.startswith("return"):
            emit(x)
        else:
            raise ValueError("unsupported JASS line: " + line)
    emit("return None")
    return name, "\n".join(out)


class Unit:
    pass


class Sim:
    """Simulated game running the generated revive functions."""

    def __init__(self, script, mode="normal", heroes=(("Hpal", 5),), rate=1.0):
        self.mode, self.time, self.rate = mode, 0.0, rate
        self.initial_rate = rate
        self.results, self.logs, self.table = [], [], {}
        self.pending = None
        self.trigger = None
        self.current_trigger = None
        self.event = None
        self.max_stall = 0.0
        self.ordered = None
        self.script_revives = 0
        self.units = []
        for i, (typ, level) in enumerate(heroes):
            u = Unit()
            u.id, u.name, u.level, u.alive = fourcc(typ), "Hero%d" % i, level, True
            u.x, u.y, u.hero, u.order = 3000.0, 0.0, True, 0
            self.units.append(u)
        self.heroes = list(self.units)
        self.altar = None
        if mode != "no altar":
            a = Unit()
            a.id, a.name, a.level, a.alive = fourcc("halt"), "Altar", 1, True
            a.x, a.y, a.hero = 0.0, 0.0, False
            a.order = fourcc("hfoo") if mode in ("queued", "busy") else 0
            self.altar = a
            self.units.append(a)
        env = {
            "gTTOwner": "player", "gTTClock": "clock", "gTTH": self.table,
            "gTTStalled": False, "gTTLastT": 0.0, "TT_STEPMAX": 10.0,
            "UNIT_TYPE_HERO": "hero", "UNIT_TYPE_STRUCTURE": "structure", "UNIT_TYPE_DEAD": "dead",
            "PLAYER_STATE_RESOURCE_GOLD": 1, "PLAYER_STATE_RESOURCE_LUMBER": 2,
            "EVENT_UNIT_HERO_REVIVE_START": "start", "EVENT_UNIT_HERO_REVIVE_CANCEL": "cancel",
            "EVENT_UNIT_HERO_REVIVE_FINISH": "finish",
        }
        self.env = env
        api = dict(
            CreateGroup=list, CreateTrigger=lambda: [], DestroyGroup=lambda g: None, DestroyTrigger=self.destroy,
            GroupEnumUnitsOfPlayer=lambda g, p, f: g.extend(self.units),
            FirstOfGroup=lambda g: g[0] if g else None, GroupRemoveUnit=lambda g, u: g.remove(u),
            GroupAddUnit=lambda g, u: g.append(u),
            IsUnitType=lambda u, t: {"hero": u.hero, "structure": not u.hero, "dead": not u.alive}[t],
            GetWidgetLife=lambda u: 100.0 if u.alive else 0.0,
            GetOwningPlayer=lambda u: "player", GetUnitAbilityLevel=lambda u, a: 0,
            GetHeroLevel=lambda u: u.level, GetUnitTypeId=lambda u: u.id, GetUnitName=lambda u: u.name,
            GetUnitX=lambda u: u.x, GetUnitY=lambda u: u.y, GetUnitCurrentOrder=lambda u: u.order,
            IsUnitPaused=lambda u: mode == "paused",
            SetPlayerState=lambda p, k, v: None, GetPlayerState=lambda p, k: 0,
            GetPlayerHandicapReviveTime=lambda p: self.rate, SetPlayerHandicapReviveTime=self.set_rate,
            KillUnit=self.kill, ReviveHero=self.revive_script, IssueImmediateOrderById=self.order,
            TriggerSleepAction=self.sleep, TimerGetElapsed=lambda t: self.time,
            TT_HeroTrainLock=lambda a: None, TT_Stage=self.stage,
            TT_Res=self.result, TT_Log=self.logs.append,
            GetHandleId=lambda o: id(o), TriggerAddAction=self.add_action,
            TriggerRegisterUnitEvent=lambda *a: None,
            GetTriggeringTrigger=lambda: self.current_trigger, GetTriggerEventId=lambda: self.event,
            GetRevivingUnit=lambda: self.pending[0] if self.pending else None,
            GetTriggerUnit=lambda: self.altar,
            SaveUnitHandle=self.save, SaveReal=self.save, SaveBoolean=self.save,
            LoadUnitHandle=lambda h, k, c: h.get((k, c)), LoadReal=lambda h, k, c: h.get((k, c), 0.0),
            LoadBoolean=lambda h, k, c: h.get((k, c), False),
            FlushChildHashtable=lambda h, k: [h.pop(key) for key in list(h) if key[0] == k],
            I2S=str, I2R=float, RMinBJ=min, RMaxBJ=max, SquareRoot=math.sqrt,
            R2SW=lambda v, w, p: ("%." + str(p) + "f") % v,
            ModuloInteger=lambda a, b: a % b, SubString=lambda s, a, b: s[a:b],
            OrderId2String=lambda o: "train" if o else None,
        )
        env.update(api)
        for f in G.funcs(script):
            if f[0] in ("TT_HeroRevive", "TT_IsReviveAltar", "TT_UnitAlive", "TT_B2S") or f[0].startswith("TT_Revive"):
                name, code = compile_function(script[f[3]:f[4]])
                exec(compile(code, name, "exec"), env)

    def save(self, h, k, c, v):
        h[(k, c)] = v

    def set_rate(self, p, r):
        self.rate = r

    def destroy(self, tr):
        self.trigger = None

    def add_action(self, tr, fn):
        self.trigger = (tr, fn)

    def stage(self, name, seconds):
        self.env["gTTLastT"] = self.time

    def fire(self, event):
        if self.trigger:
            self.current_trigger = self.trigger[0]
            self.event = event
            self.trigger[1]()

    def kill(self, u):
        u.alive = False
        if self.mode == "auto":
            u.alive = True

    def revive_script(self, u, x, y, fx):
        self.script_revives += 1
        u.alive = True

    def order(self, alt, typ):
        if self.mode == "rejected":
            return False
        u = next(h for h in self.heroes if h.id == typ and not h.alive)
        base = 55.0 if typ == fourcc("Hpal") else (40.0 if typ == fourcc("Etyr") else 80.0)
        normal = min(base * min(u.level * 0.65, 2.0), 150.0)
        rate = self.initial_rate if self.mode in ("ignored",) else self.rate
        duration = normal * rate
        delay = 20.0 if self.mode == "queued" else 0.0
        if self.mode == "early":
            duration = 0.25
        self.ordered = self.time
        self.pending = [u, self.time + delay, self.time + delay + duration, False]
        alt.order = typ
        if delay == 0.0 and self.mode != "busy":
            self.pending[3] = True
            self.fire("start")
        return True

    def result(self, r, s):
        # the real TT_Res records every result and resets the stall watchdog
        self.results.append((r, s))
        self.env["gTTLastT"] = self.time

    def sleep(self, seconds):
        self.time += seconds
        if self.ordered is not None:
            self.max_stall = max(self.max_stall, self.time - self.env["gTTLastT"])
        p = self.pending
        if not p:
            return
        u = p[0]
        if self.mode in ("rejected", "never", "busy"):
            return
        if self.mode == "cancel":
            self.fire("cancel")
            self.pending = None
            return
        if self.mode == "destroyed":
            self.altar.alive = False
            self.pending = None
            return
        if self.mode == "paused":
            return
        if self.time >= p[1] and not p[3]:
            p[3] = True
            self.fire("start")
        if self.time >= p[2]:
            u.alive = True
            if self.mode != "far":
                u.x, u.y = self.altar.x + 200.0, self.altar.y
            self.altar.order = 0
            self.fire("finish")
            self.pending = None

    def run(self):
        self.env["TT_HeroRevive"]()
        out = []
        for r, s in self.results:
            if "dead exactly once" in s:
                continue
            # a hero revived by the mission on death leaves no corpse: the existing duplicate-death count reports this
            if self.mode == "auto" and (r, s) == (3, "hero revive :: 0 dead instances of Hero0 (each one is a Revive button: hero created twice?)"):
                continue
            out.append((r, s))
        return out


def fixture(root):
    units = os.path.join(root, "units")
    os.makedirs(units)
    with open(os.path.join(units, "miscgame.txt"), "w") as f:
        f.write("[Misc]\n// ReviveTimeFactor=9\nHeroMaxReviveTime=150\nReviveTimeFactor=0.65\nReviveMaxTimeFactor=2.0\n")
    rows = [["unitBalanceID", "bldtm", "collision"], ["Hpal", "55", "32"], ["Etyr", "40", "32"],
            ["halt", "60", "144"]]
    with open(os.path.join(units, "unitbalance.slk"), "w") as f:
        f.write("ID;PWXL\n")
        for y, row in enumerate(rows, 1):
            for x, v in enumerate(row, 1):
                f.write("C;X%d;Y%d;K%s\n" % (x, y, '"%s"' % v if y == 1 or x == 1 else v))
        f.write("E\n")


def build(data):
    A = G.analyse(BASE)
    A["revive_timing"] = data
    S = G.build_script(BASE, A, "main", "t", "logs", 1.0)[0]
    return "\n".join(S) if isinstance(S, list) else S


def one(script, mode="normal", **kw):
    sim = Sim(script, mode, **kw)
    return sim, sim.run()


def check_success(script, label, mode, heroes, rate=1.0):
    sim, res = one(script, mode, heroes=heroes, rate=rate)
    need(len(res) == len(heroes) and all(r == 1 for r, _ in res), "%s: expected OK, got %r" % (label, res))
    need(sim.script_revives == 0, "%s: a working revive ended in a script revive" % label)
    need(abs(sim.rate - rate) < 1e-9, "%s: previous revive rate not restored (%r)" % (label, sim.rate))
    need(sim.max_stall <= 20.0, "%s: watchdog would abort the wait (%.2f s)" % (label, sim.max_stall))
    for _, s in res:
        need("hero alive=true, at altar=true, at expected time=true" in s, "%s: evidence missing: %s" % (label, s))
    return sim, res


def main():
    tmp = tempfile.mkdtemp(prefix="revive_timing_")
    saved = os.environ.get("WC3_STOCK_DATA")
    try:
        real_root = saved or os.path.dirname(SU.U)
        fixture(tmp)
        os.environ["WC3_STOCK_DATA"] = tmp
        D = G.revive_timing_data({"H001": ("Hpal", {"ubld": {0: 80}}), "H002": ("Etyr", {})})
        need(D["builds"] == {"Hpal": 55.0, "Etyr": 40.0, "H001": 80.0, "H002": 40.0},
             "hero build times or custom inheritance wrong: %r" % D["builds"])
        C = D["C"]
        for level, want in ((1, 35.75), (2, 71.5), (3, 107.25), (4, 110.0), (10, 110.0)):
            need(abs(G.expected_revive_time(55.0, level, C) - want) < 1e-6,
                 "level %d revive time wrong: %r" % (level, G.expected_revive_time(55.0, level, C)))
        need(G.expected_revive_time(200.0, 10, C) == 150.0, "HeroMaxReviveTime does not cap the revive")
        custom = G.revive_timing_data({}, [("war3mapMisc.txt", b"[Misc]\nReviveTimeFactor=0.5\nReviveMaxTimeFactor=1.5\nHeroMaxReviveTime=90\n")])
        need(custom["C"] == {"ReviveTimeFactor": 0.5, "ReviveMaxTimeFactor": 1.5, "HeroMaxReviveTime": 90.0},
             "map constants do not override stock constants: %r" % custom["C"])

        S = build(D)
        need(not G.wait_caps(S), "generated revive exceeds the wait-cap rules: %r" % G.wait_caps(S))
        sim = Sim(S)
        for typ, b in (("Hpal", 55.0), ("Etyr", 40.0), ("H001", 80.0)):
            for level in (1, 2, 3, 10):
                got = sim.env["TT_ReviveExpected"](fourcc(typ), level)
                want = G.expected_revive_time(b, level, C)
                need(abs(got - want) < 1e-5, "generated %s level %d: %r != %r" % (typ, level, got, want))
        cs = Sim(build(custom))
        need(abs(cs.env["TT_ReviveExpected"](fourcc("Hpal"), 1) - 27.5) < 1e-5 and
             abs(cs.env["TT_ReviveExpected"](fourcc("Hpal"), 10) - 82.5) < 1e-5,
             "generated JASS ignores the map's revive constants")
        need(sim.env["TT_ReviveId"](fourcc("halt")) == "halt", "altar type is not reported as its unit id")

        heroes = (("Hpal", 1), ("Etyr", 3), ("H001", 10))
        sim, _ = check_success(S, "shortened", "normal", heroes)
        need(sim.time < 30.0, "shortened revives took too long: %.2f" % sim.time)
        sim, _ = check_success(S, "shortening ignored", "ignored", heroes)
        need(any("waiting for the full computed revive time" in l for l in sim.logs), "fallback wait was not reported")
        check_success(S, "custom player rate", "normal", (("Hpal", 3),), rate=1.5)
        check_success(S, "custom player rate, shortening ignored", "ignored", (("Hpal", 2),), rate=1.2)
        check_success(S, "queued", "queued", (("Hpal", 2),))

        short = G.revive_timing_data({"Hpal": ("Hpal", {"ubld": {0: 5}})})
        unknown = dict(D, builds={})
        sim, res = one(build(unknown), "ignored", heroes=(("Hpal", 10),))
        need(res and res[0][0] == 2 and "unknown build time" in res[0][1],
             "unknown build time must be named in the log: %r" % res)

        for mode, code, cause in (
            ("never", 3, "timeout"), ("rejected", 3, "order rejected"), ("busy", 3, "altar busy"),
            ("cancel", 3, "revive cancelled"), ("destroyed", 3, "altar destroyed"), ("paused", 3, "altar paused"),
            ("far", 2, "not at the altar"), ("early", 2, "unexpected revive time"),
            ("auto", 2, "script revive"), ("no altar", 2, "no altar"),
        ):
            sim, res = one(S, mode)
            ok = len(res) == 1 and res[0][0] == code and cause in res[0][1]
            need(ok, "%s: expected result %d with %r, got %r" % (mode, code, cause, res))
            need(abs(sim.rate - sim.initial_rate) < 1e-9, "%s: previous revive rate not restored" % mode)
            if mode == "never":
                waited = sim.time - sim.ordered
                need(113.0 <= waited <= 113.5, "broken revive did not wait the full 110 s + 3 s: %.2f" % waited)
                need(sim.script_revives == 1, "broken revive: hero not restored for the following tests")
                need("hero alive=false, at altar=false, at expected time=false" in res[0][1],
                     "broken revive: evidence missing")

        # a revive that is already short is not shortened further
        Sshort = build(short)
        sim = Sim(Sshort, "normal", heroes=(("Hpal", 1),))
        orig = sim.order

        def short_order(alt, typ):
            ok = orig(alt, typ)
            sim.pending[2] = sim.pending[1] + 5.0 * 0.65
            return ok
        sim.env["IssueImmediateOrderById"] = short_order
        res = sim.run()
        need(res and res[0][0] == 1 and "shortened" not in res[0][1], "already short revive wrong: %r" % res)

        # known-bad: the old fixed 9 s wait must not verify a normal level-scaled revive
        legacy = S.replace("set limit = expected + 3.0", "set limit = 9.0")
        sim, res = one(legacy, "ignored", heroes=(("Hpal", 5),))
        need(res and res[0][0] == 3, "legacy 9 s wait should be detected as insufficient: %r" % res)

        if os.path.isfile(os.path.join(real_root, "units", "miscgame.txt")) and \
                os.path.isfile(os.path.join(real_root, "units", "unitbalance.slk")):
            os.environ["WC3_STOCK_DATA"] = real_root
            R = G.revive_timing_data()
            old_u = SU.U
            try:
                SU.U = os.path.join(real_root, "units")
                bal = SU.slk("unitbalance.slk")
            finally:
                SU.U = old_u
            stock_misc = open(os.path.join(real_root, "units", "miscgame.txt"), encoding="latin1").read()
            for k, v in R["C"].items():
                m = re.search(r"^%s\s*=\s*([\d.]+)" % k, stock_misc, re.M)
                need(m is not None and float(m.group(1)) == v, "stock constant %s read incorrectly" % k)
            wrong = [k for k, b in R["builds"].items() if abs(float(bal[k]["bldtm"]) - b) > 1e-6]
            heroes_missing = [k for k in G.HERO_IDS if k not in R["builds"]]
            need(not wrong and not heroes_missing, "stock build times wrong %r or missing %r" % (wrong[:5], heroes_missing))
            print("pass  installed stock data: %d hero build times" % len(R["builds"]))
        else:
            print("info  stock data not installed; fixture data tested")
    finally:
        if saved is None:
            os.environ.pop("WC3_STOCK_DATA", None)
        else:
            os.environ["WC3_STOCK_DATA"] = saved
        shutil.rmtree(tmp, ignore_errors=True)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_hero_revive_timing: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
