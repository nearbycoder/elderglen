"""Butterfly_A: orange-and-black (wingspan 0.08 m). See butterfly.py."""
import butterfly as BF

KIND = "creature"
ID = "Butterfly_A"
TEX = 256
CAM = (0.0, 0.3)
NO_GROUND = True
SIGMA = 0.003
NORMAL = False
AO = (0.01, 0.003)
SHADER = "cutout"
DOUBLE_SIDED = True
ALPHA_CLIP = 0.4
SMOOTHNESS = 0.25
FREE_RECT = BF.FREE_RECT
PREVIEW_ACTION = ("rest", 36)
UV_ANGLE = 89.0
UV_MARGIN = 2
PREVIEW_PITCH = 40

MATS = {
    "fur": dict(base="#2a1e18", pattern="hair", dark="#16100c", light="#4a3a30", pscale=4, pvec=(40, 3, 40), rough=0.9),
    "eye": dict(base="#0c0a08", rough=0.15),
    "antenna": dict(base="#1a1410", rough=0.6),
    "leg": dict(base="#2a2018", rough=0.6),
    "wing": dict(base="#e07a1a", rough=0.6),
}
SPEC = dict(base_in="#d8601a", base_out="#f0a028", border=0.09, border_col="#1a1410", vein="#1a1410", vein_amt=0.95,
            spots=[(0.9, 0.22, 0.024, (0.95, 0.9, 0.8)), (0.81, 0.37, 0.022, (0.95, 0.9, 0.8)), (0.7, 0.5, 0.02, (0.95, 0.9, 0.8)),
                   (0.8, 0.08, 0.02, (0.95, 0.9, 0.8)), (0.66, 0.045, 0.018, (0.95, 0.9, 0.8)),
                   (0.57, 0.8, 0.02, (0.95, 0.9, 0.8)), (0.47, 0.92, 0.019, (0.95, 0.9, 0.8)), (0.3, 0.975, 0.017, (0.95, 0.9, 0.8))],
            eyes=[], smooth=0.25)

skeleton = BF.skeleton
build = BF.build
post_textures = BF.post_textures_for(SPEC)


def clips(info):
    return BF.clips(info, flap_period=8)
