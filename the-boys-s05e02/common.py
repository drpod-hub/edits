"""Settings shared by the three The Boys S05E02 shorts (source: 1920x800, 5.1 audio)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import minimal  # noqa: E402,F401

LABEL = "The Boys"
SRC_SIZE = (1920, 800)
FPS = "24000/1001"
# dialogue lives in the centre channel; keep it on top of music and effects
AUDIO_PAN = "pan=stereo|c0=1.0*FC+0.5*FL+0.3*BL+0.2*LFE|c1=1.0*FC+0.5*FR+0.3*BR+0.2*LFE"
SUB_STROKE = 3  # white floors and shirts behind the text
