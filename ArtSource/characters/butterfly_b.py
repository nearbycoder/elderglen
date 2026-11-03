"""Butterfly_B: pale blue with a dusky border and little orange eye-spots (wingspan 0.08 m).
See butterfly.py."""
import butterfly as BF

KIND = "creature"
ID = "Butterfly_B"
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
    "fur": dict(base="#6a7a90", pattern="hair", dark="#3a4656", light="#a0b0c4", pscale=4, pvec=(40, 3, 40), rough=0.9),
    "eye": dict(base="#0c0a08", rough=0.15),
    "antenna": dict(base="#2a2a30", rough=0.6),
    "leg": dict(base="#3a3a40", rough=0.6),
    "wing": dict(base="#9ec4e8", rough=0.6),
}
SPEC = dict(base_in="#c8e0f4", base_out="#8ab4e0", border=0.06, border_col="#4a4652", vein="#5a6070", vein_amt=0.55,
            spots=[(0.9, 0.2, 0.017, (0.96, 0.97, 1.0)), (0.82, 0.34, 0.016, (0.96, 0.97, 1.0)), (0.8, 0.08, 0.015, (0.96, 0.97, 1.0))],
            eyes=[(0.52, 0.82, 0.046, (0.95, 0.55, 0.15), (0.12, 0.1, 0.12)), (0.4, 0.92, 0.04, (0.95, 0.55, 0.15), (0.12, 0.1, 0.12)),
                  (0.59, 0.68, 0.038, (0.95, 0.55, 0.15), (0.12, 0.1, 0.12)), (0.25, 0.965, 0.032, (0.95, 0.55, 0.15), (0.12, 0.1, 0.12))],
            smooth=0.3)

skeleton = BF.skeleton
build = BF.build
post_textures = BF.post_textures_for(SPEC)


def clips(info):
    return BF.clips(info, flap_period=10, rest_open=12, rest_closed=86)
