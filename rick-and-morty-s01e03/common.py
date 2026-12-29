"""Settings shared by the Rick and Morty S01E03 shorts (source: 1920x1080, 5.1 audio)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import minimal  # noqa: E402,F401

LABEL = "Rick and Morty"
SRC_SIZE = (1920, 1080)
FPS = "24000/1001"
AUDIO_PAN = "pan=stereo|c0=1.0*FC+0.5*FL+0.3*BL+0.2*LFE|c1=1.0*FC+0.5*FR+0.3*BR+0.2*LFE"
SUB_STROKE = 3  # bright cartoon backgrounds behind the text
