# WC3 custom icon anatomy (64x64 grid)

Frame type is gameplay communication: a bevel means clickable, no bevel means passive, gold corner brackets mean
autocast/toggle capable, and grey/dark means disabled. `check_icons.py` checks these signals in the pixels of imported
icons (`icon_anatomy` failures), not only in file names.

| Zone | Coordinates (64 grid) | Rule |
|---|---|---|
| Frame | outer 4 px | BTN/ATC: raised bevel, light top-left and dark bottom-right, neutral grey (mean channel spread <= 30). PASBTN: no bevel. |
| Core | x,y 8..55 | Painted art, not flat: luminance deviation >= 12. |
| Autocast corners | 12x12 blocks at the four corners, frame pixels only | BTN<X>On and BTN<X>Off both need gold corner brackets in 4/4 corners; other icons must not carry them. |
| On/Off cores | x,y 8..55 | On and Off share the same core art (mean luminance difference <= 12). |
| Disabled twins | whole icon | DISBTN/DISPASBTN/DISATC: greyscale (channel spread <= 24), darker, no bevel. |

`check_custom_race_icons.py` applies the same anatomy to the icons referenced by custom race units, heroes and buildings. Known limits: the checks measure these pixel signals only. They cannot judge painterly quality, and thresholds are
calibrated on synthetic fixtures, not on stock icons.
