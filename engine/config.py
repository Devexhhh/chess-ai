
DIFFICULTY_PRESETS = {
    "beginner": {
        "skill_level": 0,
        "time_limit": 0.2
    },
    "intermediate": {
        "skill_level": 7,
        "time_limit": 0.5
    },
    "advanced": {
        "skill_level": 14,
        "time_limit": 1.0
    },
    "maximum": {
        "skill_level": 20,
        "time_limit": 2.0
    }
}


def get_difficulty(name):

    name = name.lower()

    if name not in DIFFICULTY_PRESETS:
        raise ValueError(
            f"Unknown difficulty: {name}. "
            f"Choose from {list(DIFFICULTY_PRESETS)}"
        )

    return DIFFICULTY_PRESETS[name]
