"""The Seven Days of the Long Silence: a fixed storyline Jack walks through.

Chapters unlock in order. Each one is completed by a real interaction with the live
planet (an event the UI reports), never by waiting.
"""

TITLE = "The Long Silence"
PREMISE = ("Jack is the last Warden of the Aurora Array, a ring of listening stations. "
           "Seven days ago the Array went quiet. He switched it off himself the night his mentor Orin "
           "was lost in a storm, and he has not listened to the planet since.")

CHAPTERS = [
    {"id": 1, "day": "Day 1", "title": "The Silence", "mood": "grief",
     "goal": "Probe 2 places on the planet", "event": "probe", "need": 2,
     "intro": ["The Array has been dark for a week. I told everyone it was maintenance.",
               "It wasn't. I just could not bear to hear the planet go on without Orin.",
               "Fine. One listen. Tap somewhere, anywhere, and let's see what is still out there."],
     "outro": ["Still breathing. Cold air, warm air, all of it carrying on.",
               "I hate how much that helps."]},
    {"id": 2, "day": "Day 2", "title": "Orin's Route", "mood": "grief",
     "goal": "Inspect the space station", "event": "iss", "need": 1,
     "intro": ["Orin's last job was relaying the station's passes to the Array.",
               "Find the station, the little satellite on the globe, and tap it. I want to see its route again."],
     "outro": ["Same orbit he plotted. It never missed a pass, not even that night.",
               "Maybe the route was never the thing that broke."]},
    {"id": 3, "day": "Day 3", "title": "The Climb", "mood": "wary",
     "goal": "Fly to the Stratosphere layer", "event": "layer", "match": "stratosphere", "need": 1,
     "intro": ["Orin always said you cannot understand weather from the ground.",
               "Take me up through the air. The Stratosphere. Choose it in the Atmosphere list."],
     "outro": ["Cold, thin and perfectly still. This is where the storm that took him was born, and it is calm now.",
               "Both of those can be true."]},
    {"id": 4, "day": "Day 4", "title": "Small Wings", "mood": "wary",
     "goal": "Inspect a wildlife sighting", "event": "sighting", "need": 1,
     "intro": ["He logged animals in the margins of every report. Butterflies, whales, anything.",
               "Tap one of the animals on the globe. I want to read a real record again."],
     "outro": ["Somebody saw this one, wrote it down, and sent it into the world. That is all a record is.",
               "That is all Orin's logs were, too. Proof that someone paid attention."]},
    {"id": 5, "day": "Day 5", "title": "The Shaking Ground", "mood": "hope",
     "goal": "Inspect an earthquake", "event": "quake", "need": 1,
     "intro": ["The ground moves every hour somewhere. The Array used to catch every tremor.",
               "Tap one of the orange quake markers. Let's feel what we've been missing."],
     "outro": ["Nothing stopped when I looked away. Nothing started again when I looked back.",
               "The planet was never waiting for me to forgive it."]},
    {"id": 6, "day": "Day 6", "title": "Orin's Module", "mood": "hope",
     "goal": "Compile a module in the Workbench", "event": "compile", "need": 1,
     "intro": ["His last module is still in the workbench. A receiver. He never got to run it.",
               "Open the Workbench and compile it. It only registers it. Nothing runs, nothing breaks."],
     "outro": ["Registered. It is a small thing, a few lines that listen.",
               "He built it for the day I'd be ready. I think I'm ready."]},
    {"id": 7, "day": "Day 7", "title": "The Edge of Space", "mood": "peace",
     "goal": "Fly to the Exosphere layer", "event": "layer", "match": "exosphere", "need": 1,
     "intro": ["One more climb. Past the weather, past the station, to where the air runs out.",
               "Choose the Exosphere. I'll say goodbye from up there."],
     "outro": ["Orin, the Array is listening again.",
               "I'm not leaving you behind. I'm taking you with me, every pass, every tremor, every wing.",
               "The Long Silence is over."]},
]
ENDING = ("The Array is awake. Jack keeps listening, and so can you: the planet is still live. "
          "Replay the seven days any time.")


def story():
    return {"title": TITLE, "premise": PREMISE, "chapters": CHAPTERS, "ending": ENDING}
