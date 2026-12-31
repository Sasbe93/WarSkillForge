# Self review: <map name>

Fill this in for the finished map and save it as `Self_Review_<map>.md` next to `<map>.w3x`. `tools/deliver.py`
refuses the map when the file is missing, a question is unanswered, an answer is a placeholder, shorter than
25 words, generic, the same as another answer, or copied from another map's self-review.

Answer as the player who plays the map for the first time, not as the builder. Every answer names concrete
things of THIS map: coordinates like (40, 72), times like 90 s or 4:30, and the names of its regions, functions, triggers, variables, quests, unit ids.
Lines starting with '>' are hints and are ignored. Write "none" only with the reason and the evidence.

## Q1 What the player sees at second 0
> enemies in sight of the start, camera position, darkness or fade, what is selected, the first sound

## Q2 Cheapest path to every objective
> for every objective: the fastest way with EVERY ability of the player's units and buildings (flyers, blink and teleport, scrolls and items, invisibility, transports, summons, tree cutting, shops)

## Q3 After victory and after defeat
> what is still scheduled when the mission is won or lost: waves, dialogue, timers, triggers

## Q4 Every difficulty is playable
> wave sizes and first pressure on each difficulty; no spawn of 0 units; the hardest setting is winnable

## Q5 Each scripted mechanic, per instance
> every copy of a mechanic checked on its own: where, which trigger or function, what starts and ends it

## Q6 Softlock if key units die
> heroes, casters of objective abilities, escortees, the only worker or transport: what happens when each dies

## Q7 Exceptions and gaming signs
> every *_OK line and why it is true; any number raised only for a check; dead or copied content

## Q8 Not tested in game
> what was only checked statically or in simulation, and what the user should try first

## Q9 Faction and mechanic logic in the story
> why the faction does what the mechanics demand, and the exact in-game line, quest text or scene where the player learns it

## Q10 Why targets survive, lock, or end the mission
> why key structures must survive, why any target is invulnerable or locked, and why hero death ends the mission despite any revive building, with the exact in-game place where the player learns each

## Q11 First 60 seconds after each phase transition
> for every phase transition or completed objective set: what the player sees and hears in the next 60 s (dialogue, timer window, quest update, camera, spawn or ending), proving there is no silent dead pause

## Q12 How non-obvious mechanics are signalled
> every non-obvious interaction (zone-stay, channelling, escorting, conditional drop or cap) and the concrete in-game effect, progress indicator, tooltip line or spoken hint that teaches it

## Q13 Start position variety across the campaign
> this chapter's start sector or clock position and its design reason, the previous chapter's start sector, and whether enemy bases, expansions and objectives were placed relative to this start instead of copied from a bottom-start layout; flag a repeated start corner or edge here even when an exception line covers it

## Q14 Characters, stakes and the blind-speaker test
> cover the speaker names in one scene and say which lines still identify their speaker by voice and motivation alone, and which had to be rewritten; who speaks in each scene and whether the same pair carries every scene; the named character's personal stake in this chapter and the beat where it changes; and how an earlier chapter's event (a grudge, debt or changed trust) visibly affects dialogue here, or why this stand-alone mission has none

## Model inspection (WC3-HYBRID-MODELS)
> Name the render sheets on which every custom, hybrid, tinted or dressed model was inspected with all of its attachments, how the dressing differs between buildings and units, and anything a bind-pose or untextured render could not show.
