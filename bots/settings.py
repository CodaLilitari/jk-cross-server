"""Shared settings for ordinary player bots; no engine or manager imports."""
from __future__ import annotations

import hashlib
from pathlib import Path


PROFILE_IDS = ("boba_fett", "jan_ors", "kyle_katarn", "stormtrooper",
               "bossk", "greedo", "sariss", "yun", "lily")
# Mysteries of the Sith class specialists (profiles.json "mots_profiles", models.dat skins).
MOTS_PROFILE_IDS = ("mara", "dark_mara", "luke", "vader", "ig88", "scout_trooper",
                    "tie_pilot", "cyborg_scout", "imp_commando", "rebel_cmdr", "imp_admiral",
                    "t800", "emperors_hand", "lord_vader")
BEHAVIOR_FIELDS = ("bots_sabers_only", "bots_fists_peace", "bots_force_enabled")

DEFAULT_FORCE_STYLE = "competitive"


def default_elite(profile_id: str) -> bool:
    """Only the named Scout Trooper gets standard combat, independent of class or skin."""
    return profile_id != "scout_trooper"


GAMES = ("jk1", "mots")
# MotS jkMultiEntry.multiModeFlags bits (types.h): 0x1000 = ranked Jedi only
# (clear = Personalities), 0x2000 = saber-only (JKM_SABER.GOO advertises 0x3000).
MOTS_FLAG_RANKED_JEDI = 0x1000
MOTS_FLAG_SABERS = 0x2000
MOTS_EPISODE_SABER = 0x10
STOCK_MOTS_EPISODES = ("jkm_mp", "jkm_kfy", "jkm_saber", "jkm")
STOCK_EPISODES = ("jk1mp", "jk1ctf", "jk1") + STOCK_MOTS_EPISODES

# MotS Personalities (misc/per/*.per): 1 Jedi, 2 Bounty Hunter, 3 Scout, 4 Soldier.
PERSONALITIES = ("jedi", "bounty", "scout", "soldier")
PERSONALITY_ALIASES = {
    "jedi": 1, "1": 1,
    "bounty": 2, "bounty_hunter": 2, "bounty-hunter": 2, "bh": 2, "2": 2,
    "scout": 3, "3": 3,
    "soldier": 4, "4": 4,
    "": 0, "auto": 0, "0": 0,
}

# Retail JKMRES.GOO misc/models.dat (numModels 55): (model, sound, class, label).
# Class 1..4 are the Personality classes, class 0 are the team-colour skins.
MOTS_MODELS = (
    ("ky.3do", "ky.snd", 1, "Katarn"), ("kyE6.3do", "ky.snd", 1, "DarkKyle"),
    ("kyJ1.3do", "kyJerec.snd", 1, "DarkRahn"), ("kyA9.3do", "mj.snd", 1, "Sariss"),
    ("kyA18.3do", "kyYun.snd", 1, "Yun"), ("kyA19.3do", "kyJerec.snd", 1, "Jerec"),
    ("kyMJ.3do", "mj.snd", 1, "Mara Jade"), ("kydm.3do", "mj.snd", 1, "Dark Mara"),
    ("kyluke.3do", "ky.snd", 1, "Luke Skywalker"), ("kydarth.3do", "kydarth.snd", 1, "Darth Vader"),
    ("kyC5.3do", "ky.snd", 2, "Red1Eye"), ("kyH4.3do", "kyBobaFett.snd", 2, "BobaFett"),
    ("kyI14.3do", "kybossk.snd", 2, "Bossk"), ("kyA16.3do", "ky3po.snd", 2, "C3PO"),
    ("kyA17.3do", "kygreedo.snd", 2, "Greedo"), ("kywq.3do", "ky.snd", 2, "Weequay"),
    ("kyp2.3do", "ky.snd", 2, "Pirate Raider 2"), ("kyab.3do", "ky.snd", 2, "Abron Mar"),
    ("kyB3.3do", "ky.snd", 3, "Cyborg"), ("kyF2.3do", "ky.snd", 3, "Silver"),
    ("kyA10.3do", "mj.snd", 3, "JanOrs"), ("kyA15.3do", "kytusken.snd", 3, "Tusken"),
    ("kyPR.3do", "ky.snd", 3, "Pirate"), ("KYkb.3do", "ky.snd", 3, "Kaerrobanii"),
    ("kyst.3do", "kyst.snd", 3, "Scout Trooper"), ("kytp.3do", "kyst.snd", 3, "TIE Pilot"),
    ("kyap.3do", "kyst.snd", 3, "AT-AT Pilot"),
    ("kyG7.3do", "kyipcom.snd", 4, "Admiral"), ("kyK7.3do", "ky.snd", 4, "Angry"),
    ("kyL8.3do", "ky.snd", 4, "Scarface"), ("kyA11.3do", "kyipcom.snd", 4, "Commando"),
    ("kyA12.3do", "kyipcom.snd", 4, "Officer"), ("kyM13.3do", "kyipcom.snd", 4, "Trooper"),
    ("kyrc.3do", "ky.snd", 4, "Rebel Soldier"), ("kyro.3do", "ky.snd", 4, "Rebel Officer"),
    ("kyrm.3do", "ky.snd", 4, "Rebel Commander"),
    ("kyT0.3do", "ky.snd", 0, "Green Kyle"), ("kyU0.3do", "ky.snd", 0, "Yellow Kyle"),
    ("kyV0.3do", "ky.snd", 0, "Blue Kyle"), ("kyW0.3do", "ky.snd", 0, "Purple Kyle"),
    ("kyX0.3do", "ky.snd", 0, "Red Kyle"), ("kyY0.3do", "ky.snd", 0, "Orange Kyle"),
    ("kyD0.3do", "ky.snd", 0, "Trainer Kyle"),
    ("kyh4r.3do", "ky.snd", 0, "Red Mandalore"), ("kyh4g.3do", "ky.snd", 0, "Green Mandalore"),
    ("kyh4b.3do", "ky.snd", 0, "Blue Mandalore"), ("kyh4y.3do", "ky.snd", 0, "Gold Mandalore"),
    ("kyprr.3do", "ky.snd", 0, "Red Pirate Raider"), ("kyprg.3do", "ky.snd", 0, "Green Pirate Raider"),
    ("kyprb.3do", "ky.snd", 0, "Blue Pirate Raider"), ("kypry.3do", "ky.snd", 0, "Gold Pirate Raider"),
    ("kym13r.3do", "ky.snd", 0, "Red Stormtrooper"), ("kym13g.3do", "ky.snd", 0, "Green Stormtrooper"),
    ("kym13b.3do", "ky.snd", 0, "Blue Stormtrooper"), ("kym13y.3do", "ky.snd", 0, "Gold Stormtrooper"),
)
_MOTS_BY_NAME = {model.casefold(): (model, sound, cls) for model, sound, cls, _ in MOTS_MODELS}

# Existing JK1 seats/profiles whose JK1 body is absent or wrong for MotS.
MOTS_FALLBACK_SKINS = {
    "lily": "kydm.3do", "crownbraid": "kyMJ.3do", "t800": "kyC5.3do", "yun": "kyA18.3do",
    "emperors_hand": "kyMJ.3do", "lord_vader": "kydarth.3do",
    "sariss": "kyA9.3do", "lilivane": "kyA9.3do", "jerec": "kyA19.3do", "boba": "kyH4.3do",
    "boba_fett": "kyH4.3do", "red": "kyH4.3do", "jan": "kyA10.3do", "jan_ors": "kyA10.3do",
    "biddy": "ky.3do", "kyle_katarn": "ky.3do", "stormtrooper": "kyM13.3do",
    "bossk": "kyI14.3do", "greedo": "kyA17.3do",
}
# Team skins (class 0) by family, ordered for team 1, team 2, then free-for-all.
_TEAM_FAMILIES = {
    "kyle": ("kyX0.3do", "kyU0.3do", "kyV0.3do", "kyT0.3do"),
    "mandalore": ("kyh4r.3do", "kyh4y.3do", "kyh4b.3do", "kyh4g.3do"),
    "trooper": ("kym13r.3do", "kym13y.3do", "kym13b.3do", "kym13g.3do"),
    "pirate": ("kyprr.3do", "kypry.3do", "kyprb.3do", "kyprg.3do"),
}


def personality_index(value) -> int:
    """1..4 for a Personality class name/alias/number, 0 for auto; ValueError otherwise."""
    key = str(value if value is not None else "").strip().casefold()
    if key not in PERSONALITY_ALIASES:
        raise ValueError("Personality must be auto, jedi, bounty, scout or soldier.")
    return PERSONALITY_ALIASES[key]


def personality_name(value) -> str:
    index = personality_index(value)
    return PERSONALITIES[index - 1] if index else "auto"


def mots_model(model: str):
    """(canonical model, sound, class) for a retail MotS models.dat skin, else None."""
    return _MOTS_BY_NAME.get(str(model).casefold())


def assign_personalities(roster, overrides=None, preferred=None) -> dict[str, str]:
    """Balanced, deterministic seat -> class map.

    Explicit overrides win, then each seat's specialist class (``preferred``),
    then the remaining seats fill the least-used classes in jedi, bounty,
    scout, soldier order, so any four seats showcase all four classes.
    """
    overrides, preferred = overrides or {}, preferred or {}
    result, counts = {}, dict.fromkeys(PERSONALITIES, 0)
    for seat in roster:
        for source in (overrides, preferred):
            index = personality_index(source.get(seat, "auto"))
            if index:
                result[seat] = PERSONALITIES[index - 1]
                counts[result[seat]] += 1
                break
    for seat in roster:
        if seat not in result:
            choice = min(PERSONALITIES, key=lambda name: (counts[name], PERSONALITIES.index(name)))
            result[seat] = choice
            counts[choice] += 1
    return result


def resolve_mots_skin(ident: str, model: str | None = None, personality="jedi", *,
                      teams: bool = False, team: int = 0, preferred: str | None = None) -> tuple[str, str]:
    """A valid MotS models.dat (model, sound) for this seat's effective class.

    ``preferred`` (a profile's ``mots_skin``) wins when its class matches; then a
    known JK1 -> MotS fallback, then the seat's own model when MotS ships it, and
    finally a stable per-seat pick among that class's retail skins. With team
    play, the class-0 team skin of the closest family is used.
    """
    candidates = [c for c in (preferred, MOTS_FALLBACK_SKINS.get(ident), model) if c]
    known = [mots_model(c) for c in candidates if mots_model(c)]
    if teams:
        base = (known[0][0] if known else "").casefold()
        family = ("mandalore" if base.startswith("kyh4") else "trooper" if base.startswith("kym13")
                  else "pirate" if base.startswith(("kyp2", "kypr")) else "kyle")
        skin = _TEAM_FAMILIES[family][team - 1 if team in (1, 2) else 2]
        return skin, _MOTS_BY_NAME[skin.casefold()][1]
    cls = personality_index(personality) or 1
    for found in known:
        if found[2] == cls:
            return found[0], found[1]
    pool = [row for row in MOTS_MODELS if row[2] == cls]
    pick = pool[int.from_bytes(hashlib.sha256(ident.encode("utf-8")).digest()[:4], "big") % len(pool)]
    return pick[0], pick[1]


def check_scope(config: dict, count: int, *, allow_mots: bool = False) -> None:
    """Native bot launch scope. MotS sessions are opt-in (``allow_mots``) for the
    -motsCompat launcher; the managed-server path keeps its JK-only contract."""
    mots = allow_mots and config["game"] == "mots"
    allowed_flags = 0x1BF | (MOTS_FLAG_RANKED_JEDI | MOTS_FLAG_SABERS if mots else 0)
    if (config["game"] not in (("jk", "mots") if allow_mots else ("jk",)) or config["password"] or config["mod_dir"]
            or config["game_flags"] & ~allowed_flags or config["episode"].casefold() == "jk1mpdem"
            or type(config["rank"]) is not int or not 0 <= config["rank"] <= 8):
        raise ValueError("Bots require a full-version JK multiplayer episode, rank 0–8, no password, no mod and ordinary multiplayer flags.")
    if config["episode"].casefold() == "jk1ctf" and not config["teams"]:
        raise ValueError("Stock JK1CTF bots require Team game to be enabled.")
    if config["episode"].casefold() == "jk1mp":
        if config["teams"] and not config["game_flags"] & 0x100:
            raise ValueError("JK1MP team bots need skin-based teams: include additional game flag 256.")
        if config["game_flags"] & 0x101 and not config["teams"]:
            raise ValueError("Enable Team game when using JK1MP team or team-skin flags with bots.")
    if not 1 <= count <= 4:
        raise ValueError("Choose between one and four bots.")
    if count + 1 >= config["max_players"]:
        raise ValueError("Allow at least the bot count plus two player slots for conservative launcher headroom; the dedicated host is added separately.")


def behavior_values(config: dict) -> dict:
    return {"sabers_only": config.get("bots_sabers_only", False),
            "fists_peace": config.get("bots_fists_peace", False),
            "force_enabled": config.get("bots_force_enabled", True)}


def write_behavior(path: Path, config: dict) -> None:
    """Publish a complete behavior revision; readers never see partial writes."""
    values = behavior_values(config)
    if any(type(value) is not bool for value in values.values()):
        raise ValueError("Bot behavior settings must be true or false.")
    text = "version=1\n" + "".join(f"{key}={int(value)}\n" for key, value in values.items())
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="ascii")
    temporary.chmod(0o600)
    temporary.replace(path)


def engine_path(config: dict) -> Path:
    return Path(config["bots_engine"]) if config.get("bots_engine") else Path(__file__).resolve().parents[1] / "bin/bots-linux-x86_64/jk-bot-competitive"
