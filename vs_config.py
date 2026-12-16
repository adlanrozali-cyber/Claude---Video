import json, copy, os

DEFAULT_STYLE = {
    "name": "tag_and_stamp",
    "width": 1080, "height": 1920, "fps": 30,
    "accent": "#FFD60A",
    "highlight_words": ["sulam", "print", "patch", "gsm", "cotton", "royal blue"],
    "crop_top": 0.0, "crop_bottom": 0.0,          # pecahan bingkai asal yang dibuang (cth 0.06 = 6%)
    "mirror": "keep",                              # keep = kekal seperti rakaman | flip = putar supaya tulisan boleh dibaca
    "chip": {"x": 40, "y": 190, "size": 42},
    "caption": {"y": 1330, "size": 64, "group": 2, "enabled": True},
    "zoom": {"mode": "breath", "base": 1.05, "amp": 0.05, "period": 8.0, "pulse": 0.045, "ramp": 0.12},
    "progress_bar": True,
    "beat": {"enabled": True, "bpm": 96, "volume": 0.5},
    "sfx": {"enabled": True, "volume": 1.0, "tick_on_caption": False},
    "scene_threshold": 0.30,
}

def deep_merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out

BUILTIN_PROFILES = {
    "(lalai) Tag & Stamp": {},
    "jersi_laju": {"name": "jersi_laju", "beat": {"bpm": 112}, "zoom": {"ramp": 0.14}, "caption": {"enabled": False}},
}

def load_style(path=None, overrides=None):
    """path boleh jadi fail .json ATAU dict profil."""
    style = copy.deepcopy(DEFAULT_STYLE)
    if isinstance(path, dict):
        style = deep_merge(style, path)
    elif path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            style = deep_merge(style, json.load(f))
    return deep_merge(style, overrides or {})

def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
