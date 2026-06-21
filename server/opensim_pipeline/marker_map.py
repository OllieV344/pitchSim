MARKER_MAP = {
    "head": ["r.ear", "l.ear", "top_head"],
    "neck": ["vertebrae_C7"],
    "spine_mid": ["vertebrae_T10"],
    "root": ["r.asis", "l.asis", "r.psis", "l.psis", "sacrum"],
    "left_shoulder": ["l.acromion"],
    "right_shoulder": ["r.acromion"],
    "left_elbow": ["l.lateral_epicondyle"],
    "right_elbow": ["r.lateral_epicondyle"],
    "left_wrist": ["l.radius_styloid", "l.ulnar_styloid"],
    "right_wrist": ["r.radius_styloid", "r.ulnar_styloid"],
    "left_hip": ["l.femoral_epicondyle_medial"],
    "right_hip": ["r.femoral_epicondyle_medial"],
    "left_knee": ["l.lateral_epicondyle_tibia", "l.medial_epicondyle_tibia"],
    "right_knee": ["r.lateral_epicondyle_tibia", "r.medial_epicondyle_tibia"],
    "left_ankle": ["l.lateral_malleolus", "l.medial_malleolus"],
    "right_ankle": ["r.lateral_malleolus", "r.medial_malleolus"],
    "left_foot": ["l.calcaneus", "l.midfoot", "l.toe"],
    "right_foot": ["r.calcaneus", "r.midfoot", "r.toe"],
    "left_hand": ["l.third_metacarpal"],
    "right_hand": ["r.third_metacarpal"],
}

ALL_MARKERS: list[str] = sorted({m for markers in MARKER_MAP.values() for m in markers})

EXPECTED_MARKER_COUNT = len(ALL_MARKERS)


def get_expected_marker_count() -> int:
    return EXPECTED_MARKER_COUNT
