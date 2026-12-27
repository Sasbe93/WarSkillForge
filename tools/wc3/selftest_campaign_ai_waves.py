#!/usr/bin/env python3
"""Regression selftest: the trigger test harness reports missing hostile spawns as info, not WATCH, when the mission
spawns its waves through the campaign AI (StartCampaignAI), and still reports WATCH when spawn code exists without a
campaign AI.

Run from the repository root:
  python3 tools/wc3/selftest_campaign_ai_waves.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "mission_testmap"))
import gen_trigger_test as G  # noqa: E402

ERRORS = []
BASE = """globals
endglobals
function InitTrig_W takes nothing returns nothing
%s    call CreateUnit(Player(PLAYER_NEUTRAL_AGGRESSIVE), 'ngrk', 0.0, 0.0, 0.0)
endfunction
function main takes nothing returns nothing
endfunction
function config takes nothing returns nothing
endfunction
"""


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def build(ai):
    J = BASE % ('    call StartCampaignAI(Player(1), "h1.ai")\n' if ai else "")
    A = G.analyse(J)
    S = G.build_script(J, A, "main", "t", "logs", 1.0)[0]
    return "\n".join(S) if isinstance(S, list) else S


def main():
    S = build(True)
    need("constant boolean TT_CAMPAIGNAI = true" in S, "campaign AI mission not marked TT_CAMPAIGNAI")
    need("info: no hostile unit spawned during the run; waves come from the campaign AI" in S,
         "campaign AI waves not reported as info")
    i_ai = S.find("elseif TT_CAMPAIGNAI then")
    i_watch = S.find('call TT_Res(2, "spawn code exists but no hostile unit was spawned during the run")')
    need(0 <= i_ai < i_watch, "campaign AI branch does not come before the spawn WATCH")
    S2 = build(False)
    need("constant boolean TT_CAMPAIGNAI = false" in S2, "mission without campaign AI wrongly marked TT_CAMPAIGNAI")
    need('call TT_Res(2, "spawn code exists but no hostile unit was spawned during the run")' in S2,
         "spawn WATCH removed for missions without campaign AI")
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_campaign_ai_waves: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
