# Clay curiosity shorts

Three 30 s clay stop-motion shorts made with the `/clay` skill (`.claude/skills/clay`).
Each script is standalone: the skill's engine plus a topic section (props, captions, timeline).

| Script | Short | Sources for the claim |
|---|---|---|
| `taller_morning.py` | You're taller in the morning (up to ~2 cm) | spinal discs lose fluid under load by day, rehydrate lying down (diurnal height-loss studies, ~1-2 cm) |
| `nails_finger_vs_toe.py` | Fingernails grow ~2x faster than toenails | Yaemsiri et al. 2010: 3.47 vs 1.62 mm/month; toenail regrowth 12-18 months (AAD) |
| `beard_summer.py` | Your beard grows faster in summer | Randall & Ebling 1991, Br J Dermatol: 14 men, beard growth lowest Jan-Feb, highest July |

```bash
bash .claude/skills/clay/scripts/setup.sh
CLAY_OUT=output/taller_morning ~/.clay-venv/bin/python clay_shorts/taller_morning.py --frames 0:190 --no-encode
CLAY_OUT=output/taller_morning ~/.clay-venv/bin/python clay_shorts/taller_morning.py --frames 190:360 --no-encode
CLAY_OUT=output/taller_morning ~/.clay-venv/bin/python clay_shorts/taller_morning.py --encode-only
```
