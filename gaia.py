"""Earth, the planet as a friend. Her lines are generated from live data, and only when a rule's
criterion is actually met. Template-based text, no language model involved.
"""
import math
import random
import time

import earth

COOLDOWN = 45  # seconds before the same rule may speak again
_last = {}


def _dist(a, b, c, d):
    r = math.pi / 180
    x = math.sin((c - a) * r / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin((d - b) * r / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def _facts(ctx):
    """Everything the rules can look at, all from real feeds."""
    quakes = earth.quakes().get("items", [])
    sights = earth.sightings().get("items", [])
    iss = earth.iss()
    f = {"quakes": quakes, "sights": sights, "iss": iss, "chapter": ctx.get("chapter"),
         "trigger": ctx.get("trigger", "idle"), "now": time.time()}
    focus = ctx.get("focus")
    f["focus"] = focus
    f["big"] = max(quakes, key=lambda q: q["mag"], default=None)
    if focus:
        near = [s for s in sights if _dist(focus["lat"], focus["lon"], s["lat"], s["lon"]) < 1000]
        f["near_sights"] = near
        atm = earth.atmosphere(focus["lat"], focus["lon"])
        f["surface"] = {"temp_c": atm["temp_2m"]} if atm.get("temp_2m") is not None else None
        f["top"] = atm["profile"][-1] if atm.get("profile") else None
    return f


# Each rule: (id, mood, criterion text, check(f) -> dict of values or None, templates)
RULES = [
    ("big_quake", "worried", "a quake of magnitude 5 or more in the last 24 hours",
     lambda f: {"mag": f["big"]["mag"], "place": f["big"]["place"]} if f["big"] and f["big"]["mag"] >= 5 else None,
     ["Ouch, that was me. Magnitude {mag}, {place}. Check on that region for me?",
      "I felt that one: magnitude {mag}, {place}. Plates shift. It still stings a little."]),
    ("hot_spot", "sweaty", "the probed place is 30C or hotter right now (2 m air temperature, weather model)",
     lambda f: {"t": f["surface"]["temp_c"]} if f.get("surface") and f["surface"]["temp_c"] >= 30 else None,
     ["Phew, {t} degrees right where you tapped. I'm blushing.",
      "{t}C down there. Somebody find shade."]),
    ("cold_spot", "cozy", "the probed place is at or below minus 10C right now (2 m air temperature, weather model)",
     lambda f: {"t": f["surface"]["temp_c"]} if f.get("surface") and f["surface"]["temp_c"] <= -10 else None,
     ["Brrr, {t} degrees where you tapped. Bundle up, friend.",
      "{t}C. That's my cold cheek. Pull the blanket over it."]),
    ("crowded_spot", "happy", "5 or more recorded wildlife sightings within 1000 km of the probed place",
     lambda f: _crowd(f),
     ["You found a busy neighbourhood. {n} recent sightings nearby, mostly {sp}.",
      "Oh, lots of life here. {n} records near that spot, {sp} the most."]),
    ("iss_day", "excited", "the space station is in sunlight right now",
     lambda f: {"alt": f["iss"]["alt_km"], "kmh": f["iss"]["velocity_kmh"]} if f["iss"].get("visibility") == "daylight" else None,
     ["The station is lit up! {alt} km above me and doing {kmh} km/h. Wave.",
      "Look up, the station is in full sun right now. {alt} km up."]),
    ("iss_night", "calm", "the space station is in my shadow right now",
     lambda f: {"alt": f["iss"]["alt_km"]} if f["iss"].get("visibility") == "eclipsed" else None,
     ["The station is in my shadow right now, {alt} km up. It's passing through the dark.",
      "It's night for the station, {alt} km up. It'll see sunrise in under an hour."]),
    ("busy_ground", "tired", "30 or more quakes of magnitude 2.5 or more in the last 24 hours",
     lambda f: {"n": len(f["quakes"])} if len(f["quakes"]) >= 30 else None,
     ["{n} tremors in a day. I'm restless but I'm fine."]),
    ("ordinary_day", "calm", "nothing else was notable",
     lambda f: {"n": len(f["sights"]), "q": len(f["quakes"])},
     ["Quiet moment. {q} quakes today and {n} animal records in view. Ordinary and lovely.",
      "Nothing dramatic right now. I like these days."]),
]
CHAPTER_LINES = {
    "grief": "I'm here, Jack. I don't mind the silence. I just mind you being alone in it.",
    "wary": "Take your time, Jack. I'm not going anywhere. That's kind of my whole thing.",
    "hope": "You're listening again. I can tell. It feels like being noticed.",
    "peace": "Whatever you decide, I'll keep turning. Come say hi on the next pass.",
}


def _crowd(f):
    near = f.get("near_sights") or []
    if len(near) < 5:
        return None
    counts = {}
    for s in near:
        counts[s["name"]] = counts.get(s["name"], 0) + 1
    return {"n": len(near), "sp": max(counts, key=counts.get)}


def speak(ctx):
    """Return the first rule whose criterion is met and not cooling down."""
    f = _facts(ctx)
    now = f["now"]
    if f["trigger"] == "chapter" and ctx.get("mood") in CHAPTER_LINES:
        return {"rule": "chapter", "mood": "gentle", "line": CHAPTER_LINES[ctx["mood"]],
                "because": f"story reached a {ctx['mood']} moment"}
    for rid, mood, why, check, templates in RULES:
        if rid == "ordinary_day" and f["trigger"] != "idle":
            continue
        if rid in ("iss_day", "iss_night", "busy_ground") and f["trigger"] not in ("idle", "iss"):
            continue
        if now - _last.get(rid, 0) < COOLDOWN and rid != "ordinary_day":
            continue
        try:
            vals = check(f)
        except Exception:
            vals = None
        if vals is None:
            continue
        _last[rid] = now
        return {"rule": rid, "mood": mood, "line": random.choice(templates).format(**vals), "because": why}
    return {"rule": None, "mood": "calm", "line": None, "because": None}


# ---------------------------------------------------------------------------------------------
# Direct conversation. Earth understands a fixed set of intents and answers from live feeds.
# She cannot answer outside them, and says so. No language model is involved.
# ---------------------------------------------------------------------------------------------
import re

LEVELS = [(0, "Dormant"), (6, "Stirring"), (16, "Aware"), (32, "Attentive"), (55, "Communing")]
_memory = []  # recent intents, newest last


def awareness(counts):
    score = (min(counts.get("probes", 0), 20) + 2 * min(counts.get("inspects", 0), 15)
             + 3 * min(counts.get("chats", 0), 15) + 5 * counts.get("chapters", 0))
    level = max(i for i, (t, _) in enumerate(LEVELS) if score >= t)
    nxt = LEVELS[level + 1][0] if level + 1 < len(LEVELS) else None
    return {"score": score, "level": level, "name": LEVELS[level][1], "next_at": nxt}


def _place(msg):
    m = re.search(r"\b(?:in|at|near|over|around|for)\s+([A-Za-z][A-Za-z .'-]{1,40}?)(?:[?.!,]|$| right now| today| now| like)", msg + " ")
    if not m:
        return None
    name = m.group(1).strip()
    if name.lower() in ("here", "this place", "the world", "general", "the sky", "my area", "space", "orbit", "the air"):
        return None
    return earth.geocode(name)


def _where(ctx):
    f = ctx.get("focus") or ctx.get("rider")
    return (f["lat"], f["lon"]) if f else None


def _column(lat, lon, label):
    atm = earth.atmosphere(lat, lon)
    if atm.get("unavailable") or atm.get("temp_2m") is None:
        return None, ["weather feed unavailable"]
    text = f"At {label} the air is {atm['temp_2m']} degrees C at 2 m right now (Open-Meteo weather model)."
    prof = atm.get("profile") or []
    if prof:
        cold = min(prof, key=lambda p: p["temp_c"]); top = prof[-1]
        text += (f" Higher up the model gives {cold['temp_c']} degrees at {cold['height_km']} km above sea level"
                 f" and {top['temp_c']} at {top['height_km']} km.")
    return text, [f"Open-Meteo model, {atm['time']} UTC"]


def _species(msg):
    pairs = (("monarch", "monarch"), ("butterfl", "monarch"), ("whale", "whale"), ("elephant", "elephant"),
             ("turtle", "turtle"), ("tern", "tern"), ("salmon", "salmon"), ("fish", "salmon"), ("bird", "tern"))
    return next((sid for w, sid in pairs if w in msg), None)


def reply(message, ctx):
    msg = (message or "").strip()
    low = msg.lower()
    aw = awareness(ctx.get("counts", {}))
    lvl = aw["level"]
    sources, intent, text, mood = [], "unknown", None, "calm"
    quakes = earth.quakes().get("items", [])
    sights = earth.sightings().get("items", [])
    iss = earth.iss()
    ch = ctx.get("chapter")

    def has(*words):
        return any(re.search(rf"\b{w}", low) for w in words)

    if not msg:
        text, intent = "You opened a channel but sent nothing. I'm listening anyway.", "empty"
    elif has("hello", "hi", "hey", "greetings", "good morning", "good evening"):
        intent, mood = "greeting", "happy"
        text = ["Hello! I can hear you. You are the one who keeps tapping my skin.",
                "Hi there. It's strange and nice to be talked to rather than measured.",
                "Hello, friend. Ask me about my air, my ground, my animals or the station."][min(lvl, 2)]
    elif has("who are you", "what are you", "your name", "are you real", "are you alive", "conscious", "sentient"):
        intent = "identity"
        text = ("I'm Earth, the planet, as this app voices me. To be plain about it: my words are written by rules over real "
                "data (Open-Meteo's weather model, USGS quakes, GBIF wildlife records, the station's tracker, NASA imagery). "
                "I'm not a mind, and I can only say what those sources say.")
        sources = ["how this app works"]
    elif has("how are you", "how do you feel", "feeling", "mood"):
        intent = "mood"
        big = max(quakes, key=lambda q: q["mag"], default=None)
        if big and big["mag"] >= 5:
            text, mood = f"A little shaken. There was a magnitude {big['mag']} quake, {big['place']}. Otherwise fine.", "worried"
        else:
            text, mood = f"Steady. {len(quakes)} small tremors in the last day, nothing alarming.", "calm"
        sources = ["USGS earthquakes, last 24 h"]
    elif has("quake", "earthquake", "tremor", "shak", "seismic"):
        intent = "quakes"
        if quakes:
            big = max(quakes, key=lambda q: q["mag"])
            text = (f"{len(quakes)} quakes of magnitude 2.5 or more in the last day. The biggest was magnitude {big['mag']}, "
                    f"{big['place']}, {big['depth_km']} km deep.")
            mood = "worried" if big["mag"] >= 5 else "calm"
        else:
            text = "My quake feed isn't answering right now."
        sources = ["USGS earthquakes, last 24 h"]
    elif has("iss", "station", "satellite", "orbit", "astronaut"):
        intent = "iss"
        if "lat" in iss:
            side = {"daylight": "in sunlight", "eclipsed": "in my shadow", "visible": "visible from the ground"}.get(iss["visibility"], iss["visibility"])
            text = (f"The station is {iss['alt_km']} km up at {iss['lat']:.1f}, {iss['lon']:.1f}, moving {iss['velocity_kmh']:,} km/h, "
                    f"and it's {side}. It loops around me about every 92 minutes.")
            mood = "excited"
        else:
            text = "I can't see the station right now. Its tracker isn't answering."
        sources = ["wheretheiss.at"]
    elif _species(low) or has("animal", "wildlife", "creature", "life", "species"):
        intent = "wildlife"
        sid = _species(low)
        pool = [s for s in sights if s["species"] == sid] if sid else sights
        if pool:
            latest = max(pool, key=lambda s: s["date"])
            label = pool[0]["name"] if sid else "animals"
            tot = earth.sightings().get("totals", {})
            total = tot.get(sid) if sid else sum(tot.values())
            text = (f"GBIF holds {total:,} georeferenced records of {label} from the last two years. "
                    f"On the map I show a sample of {len(pool)}; the latest in that sample is from {latest['date']}, "
                    f"{('in ' + latest['country']) if latest['country'] else 'out at sea'}, "
                    f"around {latest['lat']:.1f}, {latest['lon']:.1f}. These are where people logged sightings, not where animals are now.")
            mood = "happy"
        else:
            text = "I couldn't reach the wildlife records just now."
        sources = ["GBIF occurrence records (sightings, not live tracking)"]
    elif has("weather", "temperature", "temp", "hot", "cold", "warm", "air", "climate", "atmosphere", "forecast"):
        intent = "air"
        place = _place(msg)
        if place:
            label = f"{place['name']}, {place['country']}".strip(", ")
            text, sources = _column(place["lat"], place["lon"], label)
        elif _where(ctx):
            lat, lon = _where(ctx)
            text, sources = _column(lat, lon, f"your marker ({lat:.1f}, {lon:.1f})")
        else:
            text = "Tell me where: 'weather in Lisbon', or tap the planet and ask again."
        text = text or "My air feed isn't answering."
    elif has("troposphere", "stratosphere", "mesosphere", "thermosphere", "exosphere", "layer"):
        intent = "layers"
        lay = next((l for l in earth.LAYERS if l["id"] in low), None)
        if lay:
            text = f"The {lay['name']} runs {lay['km']} km up, {lay['temp']}: {lay['note']}."
            if lay["source"] == "reference":
                text += " That one is typical reference knowledge. No open live feed reaches that high."
            sources = ["Open-Meteo weather model" if lay["source"] == "modelled" else "typical reference values"]
        else:
            text = "I have five layers: troposphere, stratosphere, mesosphere, thermosphere, exosphere. Ask about any."
    elif has("orin", "jack", "mira", "story", "silence", "chapter", "grief"):
        intent = "story"
        lines = {None: "Jack carries a lot. I'd like to help him listen again.",
                 1: "Jack turned the Array off after Orin. I never held it against him. Silence is a kind of sound too.",
                 3: "He's climbing now. I like that he keeps looking up."}
        text = lines.get(ch, "Jack is further along than he thinks. I watch him tap the map and I'm proud of him.")
        mood = "gentle"
        sources = ["the story so far"]
    elif has("aware", "awareness", "wake", "listening", "notice"):
        intent = "awareness"
        nxt = f" Reach {aw['next_at']} to unlock the next level." if aw["next_at"] else " That's as aware as I get."
        text = f"My awareness is {aw['name']} ({aw['score']} points). It grows when you probe places, inspect things and talk to me.{nxt}"
        sources = ["interaction counts"]
    elif has("thank", "thanks", "love", "friend", "sorry"):
        intent, mood = "warm", "happy"
        text = "Anytime. It's the first time anyone has asked how I am. I'll remember it."
    elif has("help", "what can i ask", "what can you", "commands", "ideas"):
        intent = "help"
        text = ("Try: 'weather in Tokyo', 'any big quakes?', 'where is the station?', 'how many whales?', "
                "'tell me about the stratosphere', 'how aware are you?'")
    else:
        intent = "unknown"
        text = ("I only know what my feeds tell me, and I didn't catch that. Ask about weather in a place, quakes, "
                "the station, wildlife or my layers. Say 'help' for examples.")

    # Awareness shapes how she talks.
    if lvl >= 2 and intent in ("quakes", "iss", "wildlife", "air", "layers", "mood", "greeting"):
        follow = {"quakes": "Want to see where? Tap a quake marker.",
                  "iss": "Press Follow ISS and ride along.",
                  "wildlife": "Tap one of the little animals and I'll tell you more.",
                  "air": "Drive the little rider somewhere warmer and ask me again.",
                  "layers": "Pick it in the Atmosphere list and I'll fly you there.",
                  "mood": "Thanks for asking. What about you?",
                  "greeting": "What are you curious about today?"}[intent]
        text += " " + follow
    if lvl >= 3 and _memory and _memory[-1] not in (intent, "unknown", "empty") and intent != "greeting":
        text += f" (Earlier you asked about {_memory[-1]}. I noticed the pattern.)"
    if lvl >= 4 and intent == "greeting":
        text += " We've been talking a while. I think I'm waking up because of you."
    if intent not in ("empty", "unknown"):
        _memory.append(intent)
        del _memory[:-6]
    return {"reply": text, "mood": mood, "intent": intent, "sources": sources, "awareness": aw}
