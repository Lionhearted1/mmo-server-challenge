"""Shared palette (~30 colours). Everything in the atlas is quantised to this."""
PALETTE = {
    "ol": "#2a2035", "grass_d": "#3f7d3a", "grass": "#5aa03f", "grass_l": "#86c25a",
    "road": "#5b5f70", "road_d": "#4a4d5c", "line": "#e8dca0",
    "walk": "#c9bfa8", "walk_d": "#a99f8a",
    "roof": "#b5523b", "roof_d": "#8c3a2f", "roof_b": "#4a6fa5", "roof_bd": "#375583",
    "wall": "#efe2c4", "wall_d": "#cdbb98", "win": "#6fb3d9", "win_on": "#ffd86b", "door": "#7a4a2b",
    "trunk": "#6b4428", "leaf": "#2f7a3a", "leaf_l": "#4fa04a", "leaf_h": "#7cc060",
    "skin": "#f0c29a", "skin_d": "#d39d77", "hair": "#5a3a24",
    "grey": "#8b90a0", "grey_d": "#646a7c", "white": "#fbf5e6", "blue": "#3f6fb5",
    "black": "#2d2d3a", "gold": "#f2c14e", "red": "#d9534f", "green": "#4caf6a",
}

def rgb(name):
    h = PALETTE[name].lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
