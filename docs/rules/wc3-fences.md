# Warcraft III: fences and enclosures

### WC3-FENCE-BUDGET: Fences dress owned enclosures with an opening

- **Rule:** Fences are dressing for a specific enclosure, such as a farmyard, animal pen, garden, cemetery, zoo or prison yard. Every fence run needs an **owner** (the person, household, faction or former inhabitant who built or keeps it), a **purpose** (what the enclosure holds or protects) and an **opening** (a visible entrance that fits that purpose). An abandoned or ruined enclosure still has a former owner and a former purpose; its opening may be a broken section. Do not use fences to mark map boundaries, line paths or roads, or separate generic zones. Use material that fits the place instead: hedges, low walls, ditches, tree lines, rocks, cliffs, water, buildings, ground textures, or open ground. Vary these materials between neighbouring areas. This applies even when a map is below the numeric budget.
- **Why:** Repeated fence lines were used as default boundaries across unlike areas, making farms, yards and camps look templated and blocking movement without a reason.
- **Verify:** Checks: `check_fence_budget`. Review the top-down preview and close-up views: each fenced place shows who owns it, what it contains and where to enter.
- **Enforcement:** automated

## Counted fences and runs

The check counts the stock doodads `VOfl`, `VOal`, `VOfs`, `VOas`, `NOfl` and `NOal`, including custom doodads and destructibles copied from them or using a fence model or name. Nearby pieces form a run when the distance between their centres is at most the sum of their half lengths plus the length of the longer piece. An opening usually splits one enclosure into several runs; one declaration can cover all runs of that same enclosure.

## Budgets

Ten official campaign maps, including their available multiplayer versions, were measured. Human05 has the most fences: 34 pieces and 9587 world units on 128 × 96 playable tiles; its busiest quarter has 13 pieces and 4196 world units. The other nine have between 0 and 4 fences.

| Area | Base budget |
|---|---|
| Whole map | 34 pieces and 9600 world units |
| Each quarter of the playable area | 13 pieces and 4200 world units |

The playable area is divided into four quarters at its centre; fences outside it count toward the nearest quarter. For a map smaller than 128 × 96 tiles, the budgets shrink in proportion to its playable area, down to a floor of 12 pieces / 3600 world units for the map and 8 pieces / 2400 world units per quarter. Larger maps keep the same base budget. Both the piece count and the combined piece length are checked, so enlarging fences does not avoid the budget.

## Declaring enclosures

When a campaign or mission map exceeds a budget, the check fails unless the Design Note declares enough of its runs as enclosures that the remaining undeclared fences are within budget. Add one line per enclosure to `Design_Note_<map>.md`:

~~~text
FENCE_ENCLOSURE: area=-1300,-900,-500,-100 :: owner=the farmer :: purpose=sheep pasture :: opening=-900,-900 wooden gate on the south side
~~~

- Coordinates are world units. `area=x1,y1,x2,y2` must contain every piece of each run it covers. The checker prints the area of each run; expand that rectangle to include the opening when needed.
- `owner` and `purpose` must be concrete. Placeholders and purposes that describe a map boundary or a path marker are rejected.
- `opening=x,y description` locates and describes the entrance. It must be near the enclosure's fences and clear of every fence piece.
- Declare separate, distant enclosures on separate lines.
- Invalid or stale declarations fail, even when the map is within budget. Correct or remove them.

Campaign missions may contain a town, but still declare its enclosures individually when they exceed the budget.

## Ranked and town maps

Some ranked town maps use hundreds of fences: MarketSquare has 271 and MesonDeLaTaberna has 451. These belong to densely divided town properties. Ranked maps (`deliver.py --ranked`, or `GAME_FORM` ranked, melee or competitive) and non-campaign town maps with `GAME_FORM: custom` can declare:

~~~text
FENCE_THEME: town :: Household gardens and livestock yards surround the market town
~~~

With that declaration the town budget is 451 pieces / 82500 world units for the map and 141 pieces / 24700 world units per quarter. Each fence still belongs to an identifiable property with an entrance. Campaign and mission maps cannot use this theme. Ranked checks report excess fences as warnings; campaign, mission and custom maps are blocked. A map without a declared game form is treated as a mission.

## Engine limits

Many stock fence doodads have pathing footprints and can block movement even when they look decorative. The static check reads placed doodads in `war3map.doo`; it cannot tell whether a described owner exists, whether an entrance is readable to the player, or what a script creates during play. Review those points in the preview and in the game. Static checks do not prove in-game behaviour.

~~~bash
python3 tools/wc3/check_fence_budget.py output/<map>.w3x
python3 tools/wc3/selftest_fence_budget.py
~~~
