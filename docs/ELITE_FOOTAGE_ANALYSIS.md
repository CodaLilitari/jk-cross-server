# Elite JKDF2 Multiplayer Footage Analysis & v143 / `RED_TACTICS_V3` Engineering Mapping

## 1. Scope, Corpus & Evidence Discipline

This document extends the bounded human-reference methodology established in [`docs/reviews/2026-11-22-human-oasis-reference.md`](reviews/2026-11-22-human-oasis-reference.md) and the stock-mechanics audit in [`docs/reviews/2026-11-22-elite-bot-feedback.md`](reviews/2026-11-22-elite-bot-feedback.md). Six bounded public YouTube excerpts of Spidey and competitive *Star Wars Jedi Knight: Dark Forces II* (JKDF2) multiplayer matches were decoded locally (kept strictly outside the repository under external run storage; no `.mp4` or `.jpg` media are committed to git) into timestamped `3×3` contact sheets and visually inspected across **219 sampled frames**, supplemented by 8 native `1280×720` frame checks where HUD messages or Force icons required exact text verification.

Following our evidence discipline:
- **Timestamps** are given as both original video wall-clock time (`MM:SS` / `MM:SS.s`) and clip-relative sheet offset (`+00:SS.s`) so every observation is independently auditable.
- **Visual observations** record only what appears in the frames (geometry, player posture, weapon viewmodel/worldmodel, explosions, particles, screen tints, wireframe overlay, and legible HUD text).
- **Engine mappings** separate observed human patterns from stock OpenJKDF2 physics/COG rules and specify measurable candidate `v143` C primitives plus `RED_TACTICS_V3` (`24 → 32 ReLU → 8 heads`) features and heads whose actual gameplay lift must be verified in matched native and JKWeb WASM trials.

### Inspected Public Footage Corpus

| # | Local Contact Sheets | YouTube ID & Match Context | Ruleset / Map | Video Window (Clip Cadence) | Frames Inspected | Key Visual Coverage |
| :-: | --- | --- | --- | --- | :-: | --- |
| 1 | `durham_01..05.jpg` | [`_tTWrQepvn4`](https://www.youtube.com/watch?v=_tTWrQepvn4) — jkdf2.net Tournament 1v1, Spidey vs Durham (Spidey POV) | FF Guns 1v1 — Canyon Oasis (`01oasis`) | `01:00–01:45` (`45.0s`, `1.000s` step) | 45 | Near-continuous Force Seeing (`43/45`) + 3D wireframe overlay (`45/45`), shaft/gap airborne Concussion fire, ramp corridor combat, zero swimming |
| 2 | `spidey_ff_oasis_shinji_01..04.jpg` | [`XfU43kYxC88`](https://www.youtube.com/watch?v=XfU43kYxC88) — 1v1, WD_Shinji vs Spidey (Spidey POV) | FF Guns 1v1 — Canyon Oasis (`01oasis`) | `03:00–04:00` (`60.0s`, `1.667s` step) | 36 (+2 HD) | Near-continuous Force Seeing (`35/36`) + wireframe red enemy blip (`36/36`), lightning ramp ambush/patrol (`03:33–03:45`), falling Concussion shots, Grip damage response, zero autoswitch |
| 3 | `spidey_finals_01..04.jpg` | [`AyLFuNR1Od8`](https://www.youtube.com/watch?v=AyLFuNR1Od8) — Championship Finals, Jedimatt02 (`Matt`) vs Spidey (`Matt` POV) | FF Guns 1v1 — Canyon Oasis (`01oasis`) | `01:00–02:00` (`60.0s`, `1.667s` step) | 36 (+2 HD) | First-person proof of **armed red lightning ramp emitter (`cel==1`)** (`01:28–01:30`), **red-tile pool corner diagonal jump & pillar strafe** (`01:38–01:58`), zero pickup autoswitch past Rail alcove |
| 4 | `nf_oasis_01..04.jpg` | [`AXsAB4Fi2js`](https://www.youtube.com/watch?v=AXsAB4Fi2js) — 3v3 (`dP_DeViL`, `best n world`, `Gordakarn`, `Iwaselitein98`, `Trio`, `Dark Jester`) | NF Guns Permaconc 3v3 — Canyon Oasis (high-vis retexture) | `05:00–05:50` (`50.0s`, `1.667s` step) | 30 (+2 HD) | Sustained mid-air Concussion duels across water pool (`05:16–05:28`), bridge drop-fall fire (`05:11–05:13`), angled red-tile pillar run-up (`05:15`), immediate vertical water escape (`05:40`), no Thermal Detonator autoswitch |
| 5 | `elite_ff_sabers_01..04.jpg` | [`hRbIJXCNdLM`](https://www.youtube.com/watch?v=hRbIJXCNdLM) — FFA featuring `spidey`, `Gordakarn`, `Dark Jester`, `DarthTommy`, `UIS_Falke` | FF Sabers FFA — Battleground Jedi (`02bgj`) | `02:00–03:00` (`60.0s`, `1.667s` step) | 36 (+2 HD) | Upright defensive saber guard vs committed lunge spacing, Force Absorb yellow spark bursts during `"You are taking Grip damage!"`, Grip immobilization vs Absorb, Deadly Sight pressure |
| 6 | `elite_ctf_01..04.jpg` | [`PKlVxiWzHJA`](https://www.youtube.com/watch?v=PKlVxiWzHJA) — 4v4 (`best n world`, `I3P_Nok`, `Jedi_Caleb`, `Jedi_Creep`, etc.) | NF CTF 4v4 — Dralloc | `03:00–04:00` (`60.0s`, `1.667s` step) | 36 | NF jump-pad & rooftop ledge-to-ledge chains flying directly over central water basin (`03:21–03:35`), mid-air/ledge Concussion flag-drop contest (`03:36–03:38`), heavy-gun retention across flag rotations |

*(Note: `1.0–1.67s` sampling captures spatial trajectories, postures, blasts, weapon state, and HUD logs cleanly, while sub-second key press timing and exact damage frames remain unobservable without synchronized engine traces. Where native `1280×720` frame checks resolved HUD text—such as `"Force Boost"` in `AXsAB4Fi2js` and `"You are taking Grip damage!"` / `"Force Seeing"` in `XfU43kYxC88` and `hRbIJXCNdLM`—they are explicitly cited.)*

---

## 2. Timestamped Findings Across the Six Target Behaviors

### (a) Firing While Falling & Mid-Air Jumping (Concussion, Rail, Repeater)

Elite players across **FF Canyon Oasis, NF Guns Canyon Oasis, and NF CTF** treat airtime as active firing time rather than a fire-locked transition. Falling down shafts, dropping off high bridges, and leaping across water gaps are routinely coupled with aimed shots and vertical lead.

- **FF Canyon Oasis — Spidey vs Durham (`_tTWrQepvn4`, `durham_01..05.jpg`)**:
  - `01:04` (`+00:04.0`): Mid-fall inside the vertical rock canyon chasm after dropping off the upper metal catwalk (`01:00–01:02`), Spidey keeps the Concussion Rifle pitched outward/upward ready to fire while descending rather than locking view to landing geometry.
  - `01:12–01:13` (`+00:12.0–00:13.0`): Launches completely airborne directly over the water canal holding Concussion Rifle on target, transitioning straight onto the far bank (`01:14`) and elevated catwalk (`01:15`) where bright blast/pickup effects appear.
  - `01:34` (`+00:34.0`): Mid-jump above the central canyon trench over the red-tile colonnade, aiming horizontally across the gap with a visible projectile streak in the upper-right frame.
  - `01:41–01:44` (`+00:41.0–00:44.0`): Elevated high-ground/jumping Concussion exchange from the metal bridge into the upper wall alcove (`01:41` horizontal cyan blast impact; `01:42–01:44` upward-pitched Concussion shots trading cyan bolts across the chasm).
- **FF Canyon Oasis — WD_Shinji vs Spidey (`XfU43kYxC88`, `spidey_ff_oasis_shinji_01..04.jpg`)**:
  - `03:03.3` (`+00:03.3`): Mid-air beside the high metal bridge under active Grip damage, maintaining Concussion Rifle orientation toward the fight.
  - `03:20.0–03:21.7` (`+00:20.0–00:21.7`): Fires from the high catwalk into the upper alcove (`03:20.0`), then executes a textbook **falling downward Concussion shot** at `03:21.7`—suspended high above the lower stone/grass corner, pitching sharply downward as a bright cyan Concussion blast detonates directly below.
  - `03:25.0–03:28.3` (`+00:25.0–00:28.3`): Leaps across the central pool (`03:25.0`), stays airborne mid-span while a cyan bolt streaks past below (`03:26.7`), and lands on the far rim immediately firing back across the water (`03:28.3`).
  - `03:45.0–03:50.0` (`+00:45.0–00:50.0`): Airborne Concussion blast inside the metal-grate ramp shaft (`03:45.0`), leaping off the upper stone ledge with rifle raised (`03:46.7`), and jumping off the high bridge over the water pool as a cyan blast hits the opposite ledge (`03:50.0`).
- **NF Guns Permaconc Canyon Oasis 3v3 (`AXsAB4Fi2js`, `nf_oasis_01..04.jpg`)**:
  - `05:11.7–05:13.3` (`+00:11.7–00:13.3`): Engages a yellow-armored opponent from the high bridge (`05:11.7`), then drops off the bridge edge at `05:13.3` turning mid-fall to continue firing.
  - `05:16.7–05:28.3` (`+00:16.7–05:28.3`): **Continuous mid-air Concussion exchange over the central water basin.** POV launches off the dry rim (`05:16.7`), fires while fully airborne above the water (`05:18.3`, `05:20.0`, white shockwave clouds on the opposite rim), fires a diagonal blue bolt while knocked/leaping sideways mid-air (`05:21.7`), exchanges shots with an **equally airborne opponent** leaping off the far rim (`05:23.3`), trades massive dual Concussion domes across the pool corner (`05:25.0–05:26.7`), and fires again mid-air over the basin during a green impact/mod flash (`05:28.3`, confirmed on native `1280×720` frame).
  - `05:30.0–05:31.7` & `05:48.3` (`+00:30.0–00:31.7`, `+00:48.3`): Upper-catwalk opponent fires downward while airborne/moving (`05:30.0–05:31.7`), and a far-side opponent visibly leaps mid-air off the upper ramp aiming horizontally (`05:48.3`).
- **NF CTF 4v4 Dralloc (`PKlVxiWzHJA`, `elite_ctf_01..04.jpg`)**:
  - `03:36.7–03:38.3` (`+00:36.7–03:38.3`): Amid `"Gold Flag Has Been Dropped!"`, the POV player leaps across an exterior chasm edge toward the dropped Gold flag marker right through a white Concussion blast dome (`03:38.3`) while keeping the rifle raised on target.

**Gap vs. `v142` baseline:** As noted in [`docs/reviews/2026-11-22-elite-bot-feedback.md`](reviews/2026-11-22-elite-bot-feedback.md), the pre-`v143` controller held `bot.routeAim` through jumps/run-jumps, blocked heavy weapons (`Bot_HeavyGrounded`) during airborne flight, and clamped vertical target prediction to `[-0.12, 0.12]` without airborne gravity `0.5 * g * t^2`.

---

### (b) Canyon Oasis Lightning Ramp Trap Arming & Baiting

In Canyon Oasis (`01oasis.jkl`), the central metal-grate ramp houses the lightning trap (`BOT_TRAP_LIGHTNING`, `zapsector`), toggled via its adjacent wall emitter/switch (`cel == 0` off, `cel == 1` armed red). Elite Oasis play shows both explicit arming (`cel == 1`) and prolonged spatial control / baiting around the ramp mouth rather than immediately walking back to disarm it.

- **First-Person Armed Trap Proof — Championship Finals (`AyLFuNR1Od8`, `spidey_finals_02..03.jpg` + HD `01:29`)**:
  - `01:28.3–01:30.0` (`+00:28.3–00:30.0`): Entering the metal-grate ramp with Concussion Rifle out and `Force Speed` active, the right-wall lightning emitter/switch panel is unmistakably **lit glowing RED** (5 red indicator bars = `cel == 1` armed state, confirmed on native `1280×720` frame at `01:29`). The player checks the armed ramp corridor while preserving high-speed mobility rather than disarming it prematurely.
- **Ramp Control, Tracking & Baiting — WD_Shinji vs Spidey (`XfU43kYxC88`, `spidey_ff_oasis_shinji_03..04.jpg` + HD `03:37`)**:
  - `03:33.3–03:35.0` (`+00:33.3–00:35.0`): Spidey enters the metal-grate ramp directly past the slotted wall emitter panel (upper-right frame) after topping up `Health Pack` + `Armor Vest` (`200` shields on HD `03:37`).
  - `03:36.7–03:38.3` (`+00:36.7–00:38.3`): Holds directly beside the green-lit supply window adjoining the lightning ramp while watching the **red opponent blip** on the 3D wireframe overlay approaching the adjacent ramp corridor.
  - `03:40.0–03:45.0` (`+00:40.0–00:45.0`): Reverses back and forth along the grate corridor edges (`03:40.0–03:43.3`) keeping line-of-sight up the shaft before delivering a cyan Concussion blast directly down/up the ramp throat at `03:45.0`.
- **Contested Ramp Corridor — Spidey vs Durham (`_tTWrQepvn4`, `durham_03..04.jpg`)**:
  - `01:18–01:21` (`+00:18.0–00:21.0`): Ascends the metal-grate lightning ramp past the right-wall emitter vents while trading a cyan Concussion blast at the top (`01:20`).
  - `01:26–01:30` (`+00:26.0–00:30.0`): Drops back into the grate corridor as a cyan Concussion dome explodes directly on the grates (`01:27`), passes the emitter/switch alcove (`01:28`), and duels across the grate entrance (`01:29–01:30`).

**Gap vs. `v142` baseline:** `v142` limited `BOT_TRAP_LIGHTNING` passing-arm checks to a `1.5`-unit radius with a `20s` retry cooldown, used a short `BOT_TRAP_SETTLE` of `10.0s` (causing bots to disarm their own armed ramp quickly), and had no combat positioning bias (`Bot_TrapBaitMove`) to stand safely across an armed ramp and draw a pursuing opponent into `zapsector`.

---

### (c) Awkward NF & FF Strafe-Run Jumps Across Water / Gaps Instead of Swimming

Across **all six clips**, elite players treat water as a last-resort hazard rather than a normal transit lane—chaining diagonal/angled corner jumps (notably around the Canyon Oasis red-tile pillars and pool corners) and elevated ledge-to-ledge hops even when the straight runway is short or awkward.

- **FF Canyon Oasis — Red-Tile Pool Corner & Zero Swimming (`AyLFuNR1Od8`, `spidey_finals_03..04.jpg`)**:
  - `01:38.3` (`+00:38.3`): Textbook first-person **diagonal leap directly over the Canyon Oasis red-tile pool corner**—crossing the corner water inlet cleanly from one red-tile bank to the perpendicular red-tile walkway instead of wading/swimming.
  - `01:40.0–01:45.0` (`+00:40.0–00:45.0`): Lands on the narrow red-tile lip, strafes tightly around the square **red-tile pillar** (`01:41.7`, collecting `Shield Recharge`), and continues along the dry perimeter (`01:43.3–01:45.0`).
  - `01:46.7–01:58.3` (`+00:46.7–00:58.3`): Sweeps the full red-tile perimeter (`01:46.7–01:51.7`) with zero water entry, then launches straight from the red-tile rim up onto the elevated dry rock arch (`01:53.3–01:58.3`) overlooking the pool and colonnade.
- **FF Canyon Oasis — Bank-to-Bank Pool Clears (`_tTWrQepvn4`, `XfU43kYxC88`)**:
  - `_tTWrQepvn4` `01:08–01:16` (`+00:08.0–00:16.0`): Starts at the orange/red-tile pillar corner (`01:08`), jumps up onto the high metal platform (`01:10–01:11`), leaps **cleanly over the entire water canal** (`01:12–01:13`, full player model suspended high above the water surface), lands on the dry grass/stone bank (`01:14`), and immediately chains back onto the elevated catwalk (`01:15–01:16`). **0 seconds swimming** across all 45 frames.
  - `XfU43kYxC88` `03:08.3–03:10.0` & `03:25.0–03:31.7` (`+00:08.3–00:10.0`, `+00:25.0–00:31.7`): Repeated bank-to-bank jumps directly across the central pool (`03:25.0`, `03:26.7`, `03:30.0`—suspended over the water basin heading straight for the dry ledge). **0 seconds swimming** across all 36 frames.
- **NF Guns Canyon Oasis 3v3 — Angled Pillar Run-Ups & Immediate Vertical Water Exit (`AXsAB4Fi2js`, `nf_oasis_01..04.jpg`)**:
  - `05:15.0–05:16.7` (`+00:15.0–00:16.7`): Uses an **angled strafe-run right past the orange red-tile pillar corner** (`05:15.0`) to clear the pool rim (`05:16.7`) without an unobstructed straight runway.
  - `05:38.3–05:43.3` (`+00:38.3–00:43.3`): Only enters the water when blasted off a ledge (`05:36.7–05:38.3`; earlier `05:00–05:06.7` similarly exits underwater immediately). Rather than swimming horizontally across the pool, the player swims straight vertically upward (`05:40.0`), pops directly onto the dry rim (`05:41.7`), and resumes dry ramp movement (`05:43.3–05:46.7`).
- **NF CTF 4v4 Dralloc (`PKlVxiWzHJA`, `elite_ctf_02..03.jpg`) & FF Sabers BGJ (`hRbIJXCNdLM`, `elite_ff_sabers_01..02.jpg`)**:
  - `PKlVxiWzHJA` `03:21.7–03:35.0` (`+00:21.7–00:35.0`): Chains an NF wall-vault (`03:21.7`), pyramid jump pad (`03:23.3–03:25.0`), high-altitude arc **directly over the courtyard water basin** (`03:26.7`) onto the Red tower ledge (`03:28.3`), and three consecutive rooftop **ledge-to-ledge gaps** (`03:30.0`, `03:31.7`, `03:33.3`, `03:35.0`) with **0 seconds swimming**.
  - `hRbIJXCNdLM` `02:11.7–02:16.7` (`+00:11.7–00:16.7`): Leaps directly over the narrow BGJ canyon stream between sandy ledges rather than wading through water.

**Gap vs. `v142` baseline:** `v142` capped `BOT_RUNJUMPS` at `192`, required a `1.3`-unit minimum gap and long straight runway (`>= 0.30` without angled corner run-ups), applied the same strict `2.2x + 2.5` shortcut filter even when the shortest path forced a swim, and priced `SWIM_COST` low enough on short wet crossings that bots swam across the Oasis pool instead of jumping corner-to-corner.

---

### (d) Defensive Lightsaber Guarding/Deflection & Saber Duel Spacing / Force Absorb vs. Grip

- **Saber Guard Stance vs. Selective Lunge Spacing — FF Sabers FFA on BGJ (`hRbIJXCNdLM`, `elite_ff_sabers_01..04.jpg` + HD `02:06.7`, `02:21.7`)**:
  - **Upright defensive guard held outside contact range:** Throughout closing, strafing, and Force exchanges—`02:00.0`, `02:03.3`, `02:05.0`, `02:06.7` (HD confirmed: purple blade held straight vertical while facing an approaching dark-armored opponent ~`1.5–2.0` units away), `02:18.3`, `02:20.0` (vertical guard facing red-saber enemy as a green-saber third party closes from left), `02:21.7` (HD confirmed: vertical blade held through Deadly Sight storm), `02:33.3`, `02:38.3`, `02:51.7`, `02:55.0`, and `02:56.7`—the player holds the saber **upright without blind pre-swinging**, preserving defensive guard posture and full movement control.
  - **Committed slashes timed strictly to melee reach:** Wide horizontal/backhand swings appear only at immediate blade-tip engagement (`02:01.7` side-strafe sweep, `02:36.7` classic lunge-extension horizontal cut hitting a green-saber opponent at tip reach, `02:50.0` close-edge cut, `02:53.3` wall-strafe slash).
- **Force Absorb vs. Force Grip & Deadly Sight Interplay (`hRbIJXCNdLM`, `XfU43kYxC88`)**:
  - `hRbIJXCNdLM` `02:06.7–02:08.3` (`+00:06.7–00:08.3`): Native `1280×720` HUD reads `"You are taking Grip damage!"` (repeated) while bright yellow Force Absorb square particles erupt (`02:06.7` sheet tile) during the active Grip; by `02:08.3` the player is still immobilized/dropped as an opponent with a yellow saber rushes in. This directly illustrates the stock `kyle.cog` distinction audited in [`docs/reviews/2026-11-22-elite-bot-feedback.md`](reviews/2026-11-22-elite-bot-feedback.md): **Force Absorb mitigates Grip's magic damage, whereas Force Protection gates immobilization**—so Absorb alone does not free a gripped player from melee follow-up, reinforcing `ABSORB_RESERVE` and spacing discipline.
  - `hRbIJXCNdLM` `02:18.3–02:25.0` & `02:35.0–02:58.3`: Repeated yellow Absorb sparks (`02:18.3`, `02:23.3` in a 3-way trench clash) paired with proactive `"Force Grip"` + `"Force Deadly Sight"` casting (`02:20.0`, `02:21.7` HD `"You are taking Deadly Sight damage!"` red particle burst, `02:35.0–02:40.0`, `02:51.7–02:58.3`).
  - `XfU43kYxC88` `03:03.3–03:08.3` (`+00:03.3–00:08.3`, HD `03:07`): Even in FF Guns Canyon Oasis, `"You are taking Grip damage!"` appears repeatedly while Spidey maintains `Force Speed`, `Force Jump`, and `Force Seeing` (`186` shields, `325` cells) to break LOS and escape without panicking into a saber draw against Concussion fire.
- **Stock Engine Deflection Rule (Guns vs. Saber):**
  - Across all FF/NF Guns Oasis and CTF clips (`_tTWrQepvn4`, `XfU43kYxC88`, `AyLFuNR1Od8`, `AXsAB4Fi2js`, `PKlVxiWzHJA`), players **never** draw a lightsaber against Concussion Rifle or Rail Detonator splash fire.
  - Conversely, OpenJKDF2's stock deflection code (`sithWeapon.c:726` and `sithActor.c:425`) automatically deflects any live projectile with `(weaponParams.flags & SITH_WF_IMPACTSOUND)` (and no explosion template—i.e., Bryar Pistol, Stormtrooper Rifle, Bowcaster bolts, Repeater bolts) **when the player holds `SITHBIN_LIGHTSABER`, faces the incoming projectile, and is NOT pressing `FIRE1`/`FIRE2` (guard up)**. While the six sampled excerpts feature Concussion-dominated gun fights and FF Sabers rather than Bryar/Repeater deflection clips, the upright guard posture seen in `hRbIJXCNdLM` maps directly onto this stock non-swinging guard mechanic for low-HP, flag-carrying, or outgunned bots under deflectable blaster/repeater fire.

---

### (e) Near-Continuous Force Seeing + Wireframe Automap Usage for Opponent Positioning

The clearest perceptual signature in Spidey's FF Canyon Oasis POV is maintaining **near-100% Force Seeing uptime combined with a permanently enabled 3D wireframe automap overlay**, turning opponent tracking through canyon walls into a continuous awareness loop rather than a purely reactive anti-Blind cast.

- **Spidey vs Durham (`_tTWrQepvn4`, `durham_01..05.jpg`)**:
  - **Force Seeing uptime: `43 / 45` frames (`95.6%`).** The characteristic teal/cyan Force Seeing screen tint is active continuously from `01:00` through `01:44` except for exactly **two single-second expirations** at `01:08` (`+00:08.0`) and `01:34` (`+00:34.0`). In **both** instances, Spidey recasts Force Seeing within `<= 1.0s` (`01:09` and `01:35`).
  - **Wireframe automap overlay: `45 / 45` frames (`100%`).** Centered green 3D level geometry remains overlaid throughout every jump, shaft drop, and ramp duel so opponent positions revealed by Force Seeing read out directly as map coordinates.
- **WD_Shinji vs Spidey (`XfU43kYxC88`, `spidey_ff_oasis_shinji_01..04.jpg` + HD `03:07`, `03:37`)**:
  - **Force Seeing uptime: `35 / 36` frames (`97.2%`).** The sole normal-color frame is `03:06.7` (`+00:06.7`) during an intense blast/Grip impact on the red-tile corridor, with Force Seeing immediately back up by `03:08.3` (`+00:08.3`).
  - **Wireframe overlay + opponent blip: `36 / 36` frames (`100%`).** Native `1280×720` frames at `03:07` and `03:37` clearly show the **active Force Seeing icon** (top-right, stacked below Force Speed), explicit `"Force Seeing"` casts in the top message log (`03:33.3`, `03:36.7`, `03:58.3`), and the **red opponent marker** tracked against the blue player marker on the 3D wireframe right before Spidey ambushes the lightning ramp (`03:36.7–03:45.0`).
- **Stylistic Contrast — Championship Finals (`AyLFuNR1Od8`, `Matt` POV)**:
  - `Matt` does **not** keep the wireframe overlay permanently open, but still keeps Force Seeing bound on the primary Force bar (`01:25.0–01:30.0`, `01:48.3–01:53.3`) and casts `"Force Seeing"` selectively (`01:48.3`) while holding high-ground sightlines. This confirms that Force Seeing upkeep should respect mana reserves (`ABSORB_RESERVE`) and scale smoothly between privileged-perception play and opt-in human-fair perception (`ADJOIN_FAIR_PERCEPTION=1`).

**Gap vs. `v142` baseline:** `docs/reviews/2026-11-22-elite-bot-feedback.md` intentionally left `Bot_NeedsSeeing` conditional on Blind or hostile Persuasion because the default bot had privileged target visibility. Under `v143`, opt-in `ADJOIN_FAIR_PERCEPTION=1` gates target acquisition and pursuit through direct LOS, hearing, damage scan, and active `SITHBIN_F_SEEING` memory, making proactive Force Seeing upkeep genuinely tactical.

---

### (f) Weapon Prioritization Without Pickup Autoswitch Hijacking Heavy Guns

In stock OpenJKDF2, pickup/reload autoswitch defaults (`sithWeapon_bAutoPickup = 1`, `sithWeapon_bMultiAutoPickup = 15`, `sithWeapon_bAutoReload = 0`, `sithWeapon_bMultiAutoReload = 3`) automatically yank a player's active weapon whenever they walk over a newly acquired or higher-priority-flag weapon/ammo pickup—a well-known competitive hazard that elite players disable in their JK control settings.

- **Consistent Heavy-Weapon Retention Across Every Armed Clip**:
  - **FF Oasis (`_tTWrQepvn4`, `01:00–01:44`)**: Concussion Rifle held uninterrupted across `45/45` frames while traversing bridges, ramps, ledges, and pickup spawn lanes (`01:04`, `01:09`, `01:13`, `01:15`, `01:20`, `01:24`, `01:29`, `01:31`, `01:35`, `01:42–01:44`).
  - **FF Oasis (`XfU43kYxC88`, `03:00–03:58.3`)**: Concussion Rifle stays continuously equipped through explicit HUD pickups of `Power Cells` / `Energy Cells` (`03:16.7–03:20.0`, `03:55.0–03:58.3`), `Shield Recharge` (`03:30.0`), and `Health Pack` / `Armor Vest` (`03:31.7–03:35.0`).
  - **FF Oasis (`AyLFuNR1Od8`, `01:00–02:00`, HD `01:07`)**: `Matt` holds the Concussion Rifle continuously while sweeping the yellow-lit ammo/Rail Detonator window alcove (`01:06.7–01:10.0`), the lightning ramp (`01:28.3–01:30.0`), and `Shield Recharge` pickups along the red-tile pool perimeter (`01:41.7–01:48.3`).
  - **NF Guns Oasis (`AXsAB4Fi2js`, `05:00–05:48.3`, HD `05:03.3`)**: Even after picking up `Thermal Detonators` (`05:01.7–05:05.0`) and `Health Pack` (`05:48.3`), the player never suffers an autoswitch hijack away from the Concussion Rifle during active combat (`05:10.0–05:48.3`).
  - **NF CTF Dralloc (`PKlVxiWzHJA`, `03:10.0`, `03:35.0–03:45.0`)**: Heavy rifle remains locked in hand across respawn supply racks and courtyard rotations during flag fights.

**Gap vs. `v142` baseline:** `v142` relied on `Bot_SelectWeapon` re-selecting the desired weapon *after* OpenJKDF2's pickup autoswitch had already interrupted firing/ready animations. Explicitly zeroing the four pickup/ammo autoswitch globals in `Bot_EnforceNoPickupAutoSwitch()` eliminates mid-fight weapon hijacks at the source in both native and JKWeb WASM builds while preserving `sithWeapon_bMultiplayerAutoSwitch` for empty-gun fallback.

---

## 3. Explicit Traceability Matrix: Footage → `v143` C Primitives → `RED_TACTICS_V3`

| Behavior | Concrete Footage Evidence | `v143` Engine C Primitives & Files | Telemetry / Verification Signal | `RED_TACTICS_V3` Features & Policy Head |
| --- | --- | --- | --- | --- |
| **(a) Firing while falling / mid-air jumping** | `_tTWrQepvn4` (`01:04`, `01:13`, `01:34`, `01:41–01:44`); `XfU43kYxC88` (`03:20–03:21.7`, `03:25–03:28.3`, `03:45–03:50`); `AXsAB4Fi2js` (`05:11.7–05:13.3`, `05:16.7–05:28.3`); `PKlVxiWzHJA` (`03:36.7–03:38.3`) | - `jkBotNavigate.inc`, `jkBotRunJump.inc`: release `bot.routeAim = 0` once airborne (`!self->attach_flags`) during `nav.jumpUntil > bot.now` and `nav.runPhase == 2` (`!grounded && !nav.runSalvage`) when `bot.targetSlot >= 0`, keeping world-space air steering (`Bot_NavDirectMove` / `Bot_ThrustAxes`).<br>- `jkBotCombat.inc` (`Bot_PredictedPosition`): when `!thing->attach_flags`, add gravity `0.5 * g * t^2` and widen vertical lead clamp from `[-0.12, 0.12]` to `[-1.25, 0.90]` clamped to floor below target.<br>- `jkBotCombat.inc` (`Bot_HeavyGrounded`, `Bot_AirRecoilSafe`, `Bot_FireGunShot`, `Bot_SelectWeapon`): allow non-recoil guns & Concussion alt beam mid-air freely; allow heavy recoil guns (Conc primary / Rail) airborne when safe landing floor exists (`Bot_AirRecoilSafe`) and not before 70% of a narrow-gap run-jump. | `BOT_MOVE` counter `bot.tele.airFire += dt` whenever `!self->attach_flags && !wet && (FIRE1 \|\| FIRE2)`; measurable `air_fire` gain vs. `v142` baseline. | **Inputs:** `[14]` `grounded`, `[16]` `self_vz_mms`, `[17]` `enemy_vz_mms`, `[4]` `enemy_dz_mm`, `[23]` `has_heavy_gun`.<br>**Head 5:** `midair_fire_commit` (`1` = commit airborne heavy fire when `Bot_AirRecoilSafe`, `0` = hold heavy recoil until touchdown). |
| **(b) Canyon Oasis lightning ramp trap arming & baiting** | `AyLFuNR1Od8` (`01:28.3–01:30.0`, red armed emitter `cel==1`); `XfU43kYxC88` (`03:33.3–03:45.0`, ramp patrol & wireframe-tracked ambush); `_tTWrQepvn4` (`01:18–01:21`, `01:26–01:30`) | - `jkBotTraps.inc`: for `BOT_TRAP_LIGHTNING`, widen passing-arm radius `1.5f → 3.0f`, raise passing-arm probability (`0.75f`, or `0.90f` when Head 6 `trap_bait_bias == 1`), shorten passing retry `20s → 8s`, extend `BOT_TRAP_SETTLE` `10s → 25s`, and suppress self-disarm while any opponent is within `6.5f` of the ramp.<br>- `jkBotTraps.inc` / `jkBot.c` (`Bot_TrapBaitMove`): when lightning ramp is armed (`cel == 1`) and target is within `5.0f`, bias safe combat movement toward the far side of the armed ramp (strictly outside `zapsector`) to draw pursuers across the emitters. | `BOT_TRAP event=bait`; `BOT_MOVE` counter `bot.tele.trapBaits`; higher traps sprung / lower premature disarms on Canyon Oasis. | **Inputs:** `[19]` `trap_armed_dist_mm`, `[20]` `enemy_trap_dist_mm`, `[3]` `enemy_dist_mm`, `[5]` `enemy_closing_mms`.<br>**Head 6:** `trap_bait_bias` (`1` = aggressively arm & bait across armed ramp, `0` = standard combat positioning). |
| **(c) Awkward NF & FF strafe-run jumps instead of swimming** | `AyLFuNR1Od8` (`01:38.3–01:58.3` red-tile pool corner & pillar chain); `_tTWrQepvn4` (`01:08–01:16`); `XfU43kYxC88` (`03:25–03:31.7`); `AXsAB4Fi2js` (`05:15–05:16.7`, `05:40–05:41.7`); `PKlVxiWzHJA` (`03:21.7–03:35.0`); `hRbIJXCNdLM` (`02:11.7–02:16.7`) | - `jkBot.c`: raise `BOT_RUNJUMPS` `192 → 384`.<br>- `jkBotRunJump.inc` (`Bot_RunJumpSolve`, `Bot_RunJumpBuildStep`): lower min dry gap `1.3f → 0.75f` over real gaps/water (no dry floor within `0.45f` or floor underwater); detect wet shortest path (`pathWets`) and accept dry run-jump at `distance[j] >= 1.5f*h + 1.2f` (vs `2.2f*h + 2.5f` dry-only), plus unreachable high-ground nodes with `b->nEdges > 0`.<br>- `Bot_RunJumpSolve`: permit shorter NF runways down to `0.15f`; when straight runway `< 0.30f`, probe angled run-ups `±18° / ±30°` stored as `runDir` in `BotRunJump` with conservative `cos(angle)` takeoff speed so pillar/red-tile corner jumps solve in both NF and FF.<br>- `jkBotTactics.inc`: raise default `SWIM_COST` (`1.6f → 2.6f`, preserving `BOT_TACTIC_TABLE` schema/order parity with `bots/tactics.py`). | Higher `run_jumps` and reduced `wet` seconds on Canyon Oasis FF & NF Guns without breaking C3 CTF water routes. | **Inputs:** `[13]` `wet`, `[14]` `grounded`, `[15]` `route_nodes`, `[11]` `force_enabled`, `[16]` `self_vz_mms`.<br>**Interaction:** synergizes with **Head 0 (`pickup_vs_fight`)** and **Head 3 (`carrier_evade_sprint`)** for dry high-ground supply/flag escape paths. |
| **(d) Defensive lightsaber guarding/deflection & Absorb vs. Grip** | `hRbIJXCNdLM` (`02:00–02:58.3` upright guard vs selective contact slashes; `02:06.7–02:08.3` yellow Absorb sparks vs Grip immobilization; `02:18.3`, `02:23.3`); `XfU43kYxC88` (`03:03.3–03:08.3` Grip survival); stock engine `sithWeapon.c:726`, `sithActor.c:425` | - `jkBotCombat.inc` (`Bot_IncomingDeflectable`): scans live hostile `SITH_THING_WEAPON` projectiles with `(weaponParams.flags & SITH_WF_IMPACTSOUND)` and `!weaponParams.pExplosionTemplate` heading toward self (`ETA < 0.75s`, miss `< 0.45`).<br>- `jkBotCombat.inc` / `jkBot.c`: defensive saber guard with `0.65s` hysteresis—draw `SITHBIN_LIGHTSABER` and face threat **without pressing `FIRE1`/`FIRE2`** outside melee contact when under incoming deflectable fire while low HP / flag-carrying / lacking a loaded heavy counter-weapon (**never** against Concussion/Rail/splash!).<br>- `jkBotForce.inc` / `jkBotTactics.inc`: retain `ABSORB_RESERVE` & Protection-vs-Grip priority (`docs/reviews/2026-11-22-elite-bot-feedback.md`). | `BOT_MOVE` counters `bot.tele.saberBlockSec` and `bot.tele.saberBlockDraws`; verified zero defensive saber draws against Concussion/Rail. | **Inputs:** `[18]` `incoming_deflectable`, `[0]` `health`, `[1]` `shields`, `[8]` `enemy_weapon`, `[12]` `carrying_flag`, `[23]` `has_heavy_gun`, `[10]` `saber_only`.<br>**Head 4:** `defensive_saber_block` (`1` = draw & guard vs deflectable fire, `0` = stay on gun/offense); **Head 1 (`saber_aggression`)** & **Head 2 (`force_offense_bias`)** control BGJ duel spacing & Grip/Absorb balance. |
| **(e) Near-continuous Force Seeing + wireframe positioning** | `_tTWrQepvn4` (`43/45 = 95.6%` Sight uptime, `45/45` wireframe, `<1s` recasts at `01:09`, `01:35`); `XfU43kYxC88` (`35/36 = 97.2%` Sight uptime, `36/36` wireframe with red enemy dot, logs `03:33–03:58`); `AyLFuNR1Od8` (`01:48.3` selective cast) | - `jkBot.c` / `jkBotNavigate.inc`: opt-in `bot.fairPerception` via `ADJOIN_FAIR_PERCEPTION=1` (default `0` for backwards compatibility), maintaining per-slot `bot.seenSlotAt[]` / `bot.seenSlotPos[]` updated on direct `Bot_VisibleTarget` LOS, hearing events, hurt scans, or active `SITHBIN_F_SEEING` (which reveals all living enemies). Gates `Bot_CanAcquire` and `Bot_Plan` pursuit in fair-perception mode.<br>- `jkBotForce.inc` (`Bot_NeedsSeeing`, `Bot_ForceTick`): proactively cast `SITHBIN_F_SEEING` (20 mana, respects `ABSORB_RESERVE`) when `forceEnabled && competitiveForce && Sight rank > 0 && !active` whenever (`fairPerception && unseen > 2.5s && mana >= 45`) OR Head 7 (`force_sight_upkeep`) requests upkeep (`mana >= 45` fair / `>= 120` standard). | `BOT_MOVE` counters `bot.tele.sightUp` and `bot.tele.sightCasts`; verified active `SITHBIN_F_SEEING` casts & competitive kills under `ADJOIN_FAIR_PERCEPTION=1`. | **Inputs:** `[21]` `sight_active`, `[22]` `unseen_ms`, `[2]` `mana`, `[11]` `force_enabled`.<br>**Head 7:** `force_sight_upkeep` (`1` = proactive Sight upkeep, `0` = conserve mana). |
| **(f) Weapon prioritization without pickup autoswitch hijack** | `_tTWrQepvn4` (`01:00–01:44`); `XfU43kYxC88` (`03:16–03:58` cells/armor/health); `AyLFuNR1Od8` (`01:06–01:10` Rail/cells alcove, `01:41–01:48` shields); `AXsAB4Fi2js` (`05:01–05:05` Thermals); `PKlVxiWzHJA` (`03:10–03:45`) | - `jkBot.c` (mirrored into JKWeb WASM): `Bot_EnforceNoPickupAutoSwitch()` sets `sithWeapon_bAutoPickup = 0`, `sithWeapon_bMultiAutoPickup = 0`, `sithWeapon_bAutoReload = 0`, `sithWeapon_bMultiAutoReload = 0` whenever `bot.enabled`, invoked in `jkBot_Configure`, `jkBot_OnJoined`, and `jkBot_Tick` (leaving `sithWeapon_bMultiplayerAutoSwitch` intact for empty-gun fallback). | Zero unwanted weapon switches off Concussion/Rail/Repeater when walking over lesser pickups in native & JKWeb match logs. | **Inputs:** `[7]` `weapon`, `[9]` `ammo`, `[23]` `has_heavy_gun`, `[6]` `item_dist_mm`.<br>**Head 0 (`pickup_vs_fight`)** and **Head 5 (`midair_fire_commit`)** operate on stable, non-hijacked `weapon`/`has_heavy_gun` state. |

---

## 4. `RED_TACTICS_V3` Policy Schema (`24 → 32 ReLU → 8 Heads`)

`RED_TACTICS_V3` extends [`docs/TACTICS_V2.md`](TACTICS_V2.md) (`RED_TACTICS_V2 16 24 4`) in both `native/red_tactics_v2.inc` (auto-detecting V2 vs. V3 headers, `MAX_BYTES = 65536`) and `bots/brain_v2.py` (`TacticsV3Model`), preserving bit-exact C99 truncating integer arithmetic (`Q = 1024`, `Z_CLIP = 2048`, `H_CLIP = 32768`, `W_CLIP = 16384`, `B_CLIP = 33554432`) and full backwards compatibility with `RED_TACTICS_V2` and `RED_NEURAL_V1`.

### 24 Signed Integer Input Features (`f[0..23]`)

| Index | Feature Name | Range / Units | Origin | Elite Footage / Tactical Role |
| :-: | --- | --- | --- | --- |
| `0..15` | `health`, `shields`, `mana`, `enemy_dist_mm`, `enemy_dz_mm`, `enemy_closing_mms`, `item_dist_mm`, `weapon`, `enemy_weapon`, `ammo`, `saber_only`, `force_enabled`, `carrying_flag`, `wet`, `grounded`, `route_nodes` | Exact `RED_TACTICS_V2` ABI | Inherited V2 | Core survival, inventory, vertical separation, water/ground state, and CTF carrier context |
| `16` | `self_vz_mms` | `[-10000, 10000]` (mm/s) | **New V3** | Self vertical velocity during falls/Force Jumps/pad arcs — directly informs **Head 5 (`midair_fire_commit`)** |
| `17` | `enemy_vz_mms` | `[-10000, 10000]` (mm/s) | **New V3** | Opponent vertical velocity (e.g., airborne pool duels in `AXsAB4Fi2js` `05:23.3`) — informs **Head 5** and airborne shot timing |
| `18` | `incoming_deflectable` | `[0, 8]` (count) | **New V3** | Count of live hostile `SITH_WF_IMPACTSOUND` non-explosive projectiles heading toward self (`ETA < 0.75s`) — primary trigger for **Head 4 (`defensive_saber_block`)** |
| `19` | `trap_armed_dist_mm` | `[0, 20000]` (mm) | **New V3** | Distance to nearest armed lightning ramp (`cel == 1`, `20000` if none) — informs **Head 6 (`trap_bait_bias`)** |
| `20` | `enemy_trap_dist_mm` | `[0, 20000]` (mm) | **New V3** | Distance from target opponent to the armed lightning ramp (`XfU43kYxC88` `03:36–03:45`) — gates **Head 6 (`trap_bait_bias`)** |
| `21` | `sight_active` | `{0, 1}` | **New V3** | Whether `SITHBIN_F_SEEING` is currently active (`_tTWrQepvn4` / `XfU43kYxC88` 95–97% uptime) — directly observed by **Head 7 (`force_sight_upkeep`)** |
| `22` | `unseen_ms` | `[0, 20000]` (ms) | **New V3** | Elapsed milliseconds since last enemy sighting/LOS (`ADJOIN_FAIR_PERCEPTION=1` & general tracking) — primary driver for **Head 7 (`force_sight_upkeep`)** |
| `23` | `has_heavy_gun` | `{0, 1}` | **New V3** | Whether bot currently holds a loaded heavy gun (Concussion/Rail/Repeater), kept stable by `Bot_EnforceNoPickupAutoSwitch()` — informs **Heads 0, 4, 5** |

### 8 Binary Tactical Policy Heads (`act[0..7]`, `logit >= 0`)

| Head | Name | Action Semantics (`1` vs `0`) | Footage & Engine Grounding |
| :-: | --- | --- | --- |
| `0` | `pickup_vs_fight` | `1` = pursue valid supply goal; `0` = engage visible opponent | Preserved from V2; enhanced by stable `has_heavy_gun` (`f[23]`) and dry run-jump routes |
| `1` | `saber_aggression` | `1` = close-in aggressive lunge/heavy pressure; `0` = upright spacing guard | Grounded in `hRbIJXCNdLM` BGJ spacing vs. contact-only horizontal slashes |
| `2` | `force_offense_bias` | `1` = proactive Grip/Pull/Deadly Sight; `0` = preserve mana reserve for Absorb/Protection/Heal | Grounded in `hRbIJXCNdLM` (`02:06.7–02:23.3`) Grip + Absorb interplay |
| `3` | `carrier_evade_sprint` | `1` = sprint home with CTF flag; `0` = turn and duel close pursuer | Grounded in `PKlVxiWzHJA` Dralloc CTF fast dry-ground rotations |
| `4` | `defensive_saber_block` | `1` = draw `SITHBIN_LIGHTSABER` (guard up, no swing) vs incoming `SITH_WF_IMPACTSOUND` bolts; `0` = stay on weapon | Stock `sithWeapon.c:726` / `sithActor.c:425` deflection + never vs Concussion/Rail splash |
| `5` | `midair_fire_commit` | `1` = commit heavy recoil fire (Conc primary / Rail) mid-air when `Bot_AirRecoilSafe`; `0` = hold heavy recoil until grounded | Grounded in `_tTWrQepvn4`, `XfU43kYxC88`, `AXsAB4Fi2js` (`05:16–05:28`), `PKlVxiWzHJA` (`03:38`) |
| `6` | `trap_bait_bias` | `1` = arm lightning ramp at `0.90` passing chance & steer combat to bait pursuer across armed `zapsector`; `0` = standard combat steering | Grounded in `AyLFuNR1Od8` (`01:28–01:30` armed red ramp) & `XfU43kYxC88` (`03:33–03:45` ramp ambush) |
| `7` | `force_sight_upkeep` | `1` = proactively cast `SITHBIN_F_SEEING` respecting `ABSORB_RESERVE`; `0` = defer Sight upkeep | Grounded in `_tTWrQepvn4` (`95.6%` uptime) & `XfU43kYxC88` (`97.2%` uptime) vs `AyLFuNR1Od8` selective casts |

### Trace & Qualification Contract

Under `ADJOIN_RED_TRACE=1`, `v143` emits:
```text
BOT_TACTICS_V3 name=%s t=%.4f seq=%d life=%d f=<24 ints> logits=<8 int64s> act=<8 0/1s> teacher=<8 0/1s> model=%s game_ms=%u
```
Legacy `BOT_TACTICS_V2` rows remain ingestible in `bots/brain_v2.py` (embedded into the 24-feature layout with head mask on `0..3`), while `v143` self-play rollouts across **Canyon Oasis FF Guns (standard + `ADJOIN_FAIR_PERCEPTION=1`), Canyon Oasis NF Guns, Nar Drill NF Guns, BGJ FF Sabers, C3 CTF, and JHS** populate all 24 features and all 8 heads for GPU AWR training (`bots/weights/red_tactics_v3_elite.txt`).

---

## 5. Qualification Acceptance Criteria Motivated by Footage

Human footage identifies *what* to implement and measure; matched stock-engine A/B trials (`v143 + RED_TACTICS_V3` vs. frozen `v142` baseline `c1146283…`) establish whether the primitives actually deliver measurable competitive gains:

1. **Zero pickup autoswitch hijacks**: walking over lesser weapons/ammo/detonators never displaces an equipped Concussion Rifle, Rail Detonator, or Repeater in native or JKWeb WASM logs.
2. **Measurable airborne combat lift**: `bot.tele.airFire` increases substantially on Canyon Oasis FF & NF Guns without introducing fall-death regressions (`Bot_AirRecoilSafe` holds).
3. **Dry traversal over swimming**: Canyon Oasis FF & NF Guns log increased `run_jumps` (including angled corner/pillar launches) and materially lower `wet` seconds while C3 CTF return legs remain intact.
4. **Active lightning ramp arming & baiting**: Canyon Oasis logs show `BOT_TRAP event=spring`, `event=bait`, and `bot.tele.trapBaits > 0` with fewer premature self-disarms.
5. **Selective defensive saber deflection**: `bot.tele.saberBlockDraws` and `bot.tele.saberBlockSec` fire against deflectable blaster/repeater projectiles (low HP / flag carrier / outgunned) and remain strictly zero against Concussion/Rail splash.
6. **Fair-perception Force Seeing viability**: under `ADJOIN_FAIR_PERCEPTION=1`, bots actively cast `SITHBIN_F_SEEING` (`bot.tele.sightCasts > 0`, substantial `bot.tele.sightUp`) and remain competitively lethal without privileged wall-hack awareness.
