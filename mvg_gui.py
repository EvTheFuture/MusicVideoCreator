#!/usr/bin/env python3
"""
A graphical front end to mvg_drum.py, in the browser.

Starts a small web server on this computer only and opens its page: the
songs fetched so far, fetching more from a Mureka link, a song's files and
its cover (Mureka's picture or moving cover, or a picture or video of one's
own), every setting of mvg_drum.py with presets, a lyrics editor, a preview
of any moment of the video and rendering with its progress.

It needs nothing beyond what mvg_drum.py needs: Python's standard library
serves the page, and any browser shows it, so it runs the same on every
Linux. The options are read from mvg_drum.py's own parser, so a new option
there shows up here without a change. Previews are mvg_drum.py --snapshot,
renders are mvg_drum.py itself: what the page shows is what the command
line makes, and the page shows that command line.

Settings are remembered per song (mvg.json in the song's folder) and the
last ones used start a new song. Presets are kept in
$XDG_CONFIG_HOME/mvg/presets.json (~/.config/mvg).

Usage:
  mvg_gui.py [--songs DIR] [--port N] [--no-browser]
"""

import argparse
import collections
import hashlib
import json
import mimetypes
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import mvg_clean
import mvg_drum
import mvg_poster
import mvg_song
import mvg_stems
import mvg_version

CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "mvg")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "mvg")

# The program's files as they were when it started: the page is read anew
# each time it is opened, the program is not, and a page newer than its
# program says so
PARTS = [os.path.join(HERE, name) for name in ("mvg_gui.py", "mvg_drum.py", "mvg_song.py", "mvg_poster.py",
                                            "mvg_stems.py", "mvg_clean.py")]
STARTED = {path: os.path.getmtime(path) for path in PARTS if os.path.exists(path)}

PAGE = os.path.join(HERE, "mvg_gui.html")


def own_key():
    """The key the page gets and sends with every request, so no other page
    open in the browser can drive this server. Kept between runs, readable
    by its owner only: a tab left open then still belongs to the program
    when that is started again, and can be told to load itself anew."""

    path = os.path.join(CONFIG, "key")

    try:

        with open(path, encoding="ascii") as fh:
            key = fh.read().strip()

        if re.fullmatch(r"[\w-]{20,}", key):
            return key
    except (OSError, ValueError):
        pass

    key = secrets.token_urlsafe(18)

    try:
        os.makedirs(CONFIG, exist_ok=True)

        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as fh:
            fh.write(key + "\n")
    except OSError:
        pass

    return key


KEY = own_key()

# This run of the program, for a page to tell it from the one before
RUN = secrets.token_hex(6)


def stale():
    """Whether the program's files have changed since it was started."""

    return any(not os.path.exists(path) or os.path.getmtime(path) != stamp for path, stamp in STARTED.items())


def in_the_back(proc):
    """A program that draws something to look at, behind all else the
    computer does: with much to do it leaves the processors to the browser
    and what else is in use. What it starts itself goes there with it."""

    try:
        os.setpriority(os.PRIO_PROCESS, proc.pid, 10)
    except OSError:
        # Done already, or not allowed: as fast as it goes then
        pass


def page_stamp():
    """The page's file as it is now, to tell one version from another."""

    try:
        return str(os.path.getmtime(PAGE))
    except OSError:
        return ""

PICTURES = (".jpg", ".jpeg", ".png", ".webp")
VIDEOS = mvg_drum.VIDEO_TYPES

# Options the page handles in its own places (the song, its files, the
# render's range and name) or that make no sense in it
HIDDEN = {"analyse", "stem", "beats_spread", "rain_wave_splashes", "snow_layer", "beats_leave_out", "beats_boxes", "layout", "live", "help", "version", "source", "audio", "cover", "background", "avatar", "lyrics", "lyrics_js", "output", "refresh", "fetch_only",
          "still_cover", "mureka_lyrics", "snapshot", "start", "duration", "chrome_flag",
          "no_camera"}

# Settings that belong to one song and stay out of presets
PER_SONG = {"title", "artist", "bpm", "lyrics_offset", "intro", "no_lyrics", "living_lights_mask", "living_lights_add",
            "rain_splash_mask", "fog_mask", "snow_mask", "snow_keep_off", "carvings_mask",
            "echoes_mask", "strands_mask"}

# The light boxes' keyframes, their pull points and the round they go are
# set to the song's time and its picture: the song's own too, never what
# the next new song starts with
PER_SONG |= {"beats_from_keys", "beats_to_keys", "beats_via", "beats_keys_loop", "beats_keys_loop_from"}
PER_SONG |= {"beats_%d_%s" % (n, what) for n in (2, 3, 4) for what in ("from_keys", "to_keys", "via", "fall_from")}
PER_SONG.add("beats_fall_from")

# Settings the page keeps and passes on like the others, with no row among
# them: it sets them in a place of its own (the mask painted on the preview)
UNSEEN = {"living_lights_mask", "living_lights_add", "boxes", "rain_splash_mask", "fog_mask", "snow_mask",
          "snow_keep_off", "carvings_mask",
            "echoes_mask", "strands_mask"}

# The parts that wake up one by one: painted on the preview, and when each
# does goes by the song
UNSEEN |= {"wake_%d_mask" % _n for _n in mvg_drum.WAKE_PARTS}
PER_SONG |= {"wake", "wake_start"} | {"wake_%d_%s" % (_n, _what) for _n in mvg_drum.WAKE_PARTS
                                      for _what in ("mask", "at")}

# The parts of the picture that show the layers of the music, painted too
UNSEEN |= {"layer_%d_mask" % _n for _n in mvg_drum.LAYER_KINDS}
PER_SONG |= {"layer_%d_mask" % _n for _n in mvg_drum.LAYER_KINDS}

# What each pair of the beat lights' boxes starts and ends behind, likewise
BORN = {"beats_%s%s_mask" % (_n, _end) for _n in ("", "2_", "3_", "4_") for _end in ("from", "to")}
UNSEEN |= BORN
PER_SONG |= BORN

# The things in the picture that stand in the rain and the snow, likewise
WEATHER_THINGS = range(1, mvg_drum.WEATHER_THINGS + 1)
UNSEEN |= {_of % _n for _n in WEATHER_THINGS for _of in ("weather_object_%d_mask", "snow_object_%d_mask",
                                                              "rain_object_%d_splash_mask")}
PER_SONG |= {_of % _n for _n in WEATHER_THINGS for _of in ("weather_object_%d_mask", "snow_object_%d_mask",
                                                              "rain_object_%d_splash_mask")}

# The scenes and their looks have a place of their own in the page, and so
# has the song's cleaned sound
UNSEEN |= {"scenes", "scene_looks", "sound"}
PER_SONG.add("sound")

# The speed of all the moving backgrounds together is not shown: each has
# its own. Kept settings with it are turned into those (clean_settings)
HIDDEN.add("fx_speed")

# The dark area behind the title, said in settings of its own before there
# were boxes: one of the boxes now (see clean_settings)
TITLE_SHADE = ("title_shade", "title_shade_soft", "title_shade_fade", "title_shade_fade_length", "title_shade_width",
               "title_shade_height", "title_shade_x", "title_shade_y")
HIDDEN.update(TITLE_SHADE)

# Options that take one or several of their choices, comma separated
MULTI = {"spectrum": ["bars", "wave", "ring"], "time": ["elapsed", "remaining", "total"],
         "stars_shape": ["streak", "round", "spark"], "fx": ["stars", "bokeh", "spores"],
         "rain_splash_on": ["cover", "title", "artist", "wave", "mask"],
         "snow_settle_on": ["cover", "title", "artist", "arm", "ground", "mask"],
         "panel": ["vinyl", "visualizer", "notes", "words"], "living_lights_on": ["background", "cover"],
         "carvings_on": ["background", "cover"], "echoes_on": ["background", "cover"],
         "wake_on": ["background", "cover"], "strands_on": ["background", "cover"],
         "layers_on": ["background", "cover"],
         "spores_on": ["background", "cover"], "fog_on": ["background", "cover"],
         "beats_kinds": list(mvg_drum.LIGHT_KINDS), "beats_box_kinds": list(mvg_drum.LIGHT_KINDS),
         "beats_2_kinds": list(mvg_drum.LIGHT_KINDS), "beats_3_kinds": list(mvg_drum.LIGHT_KINDS),
         "beats_4_kinds": list(mvg_drum.LIGHT_KINDS)}

# Of these several-of-a-kind choices one at least stays chosen: there is no
# such thing as none of them
AT_LEAST_ONE = {"stars_shape", "living_lights_on", "spores_on", "fog_on", "carvings_on", "echoes_on", "wake_on",
                "strands_on", "layers_on"}

# Numbers where 0 means "worked out from the frame or the computer"
AUTO_ZERO = {"lyric_size", "bands", "jobs"}

# When a setting or a group of them is shown: only where it has an effect,
# the page hides it otherwise. A rule is a list of alternatives, any of
# which will do; an alternative a list of clauses that must all hold: an
# option (or @panel, what is under the title as the video will have it,
# @coverVideo, whether the cover is a video, @backgroundVideo, whether what
# the background is made from is one, @ownBackgroundVideo, whether that is
# a video of the background's own, or @lyrics, whether the song has timed
# lyrics) and a test of its value: is
# (one of) a value, not, has (a choice among several), any (choice at all),
# on, off, gt or lt a number. The page evaluates them as settings change
def when(*alternatives):
    """A rule: each alternative a list of (option, test, value) clauses."""

    return [[list(clause) for clause in alt] for alt in alternatives]


def panel_is(*kinds):
    """The rule that what is under the title is one of these kinds."""

    return when(*[[("@panel", "is", kind)] for kind in kinds])


LYRICS = panel_is("drum")

# Switches shown the other way round: on for what the option turns off,
# where that reads more plainly (Lyrics on, rather than No lyrics off)
INVERTED = {"no_lyrics", "notes_no_rhythm", "beats_no_boxes", "no_pulse"}
NOTES = panel_is("notes")
# The beat lights: with the music notes unless switched off there, with
# anything else under the title when switched on
LIGHTS = when([("@panel", "is", "notes"), ("notes_no_rhythm", "off", None)],
              [("@panel", "not", "notes"), ("beats", "on", None)])
TIME = when([("time", "any", None)])
HEAD = when([("wave_progress", "gt", 0), ("no_wave_head", "off", None)])

# The vignette's look, where there is one
VIGNETTE = when([("vignette", "gt", 0)])

# The rain's and the lightning's look, where there is each
RAIN = ("rain_speed", "rain_angle", "rain_length", "rain_size", "rain_opacity", "rain_color", "rain_splashes",
        "rain_ground", "rain_layer")
RAIN_WAVE = ("rain_wave_blur",)
RAIN_ON = ("rain_splash_on", "rain_on_objects", "rain_on_cover", "rain_on_title", "rain_on_artist", "rain_on_wave",
           "rain_on_mask", "rain_splash_mask")
RAIN_SPLASH = ("rain_splash_size", "rain_splash_height", "rain_splash_drops", "rain_splash_brightness")

# The snow's look and where it settles, where there is snow
SNOW_SETS = [["snow", "snow_front_cover", "snow_front_player"], ["snow_speed", "snow_size", "snow_opacity"],
             ["snow_wind", "snow_sway", "snow_color"], ["snow_wave_blur"],
             ["snow_settle_on", "snow_build", "snow_mask", "snow_keep_off"],
             ["snow_depth", "snow_cover", "snow_ground"]]
LIGHTNING = ("lightning_on", "lightning_strength", "lightning_bolts", "lightning_x", "lightning_spread",
             "lightning_reach", "lightning_color", "lightning_layer")

# The cover's pulse: with the glow unless turned off there, without it when
# turned on (one switch shown, the one of the two that says it)
PULSING = when([("glow", "on", None), ("no_pulse", "off", None)], [("glow", "off", None), ("pulse", "on", None)])

# Settings that are only shown where there is a cover (added to their rules
# below, when those are all there)
WITH_COVER = set()

SHOWN = {
    "cover_shadow_size": when([("cover_shadow", "gt", 0)]), "cover_shadow_y": when([("cover_shadow", "gt", 0)]),
    "cover_loop": when([("@coverVideo", "on", None)]),
    "cover_fade": when([("@coverVideo", "on", None), ("cover_loop", "is", "repeat")]),
    "still_background": when([("@backgroundVideo", "on", None)]),
    "background_loop": when([("@ownBackgroundVideo", "on", None)]),
    "background_fade": when([("@ownBackgroundVideo", "on", None), ("background_loop", "is", "repeat")]),
    "background_color": when([("background_opacity", "lt", 1)]),
    "drum": LYRICS, "ahead": LYRICS, "fit_min": LYRICS, "keep_semicolons": LYRICS, "lyrics_offset": LYRICS,
    "bpm": panel_is("drum", "words"),
    "no_lyrics": when([("@lyrics", "on", None)]),
    "beats": when([("@panel", "not", "notes")]), "notes_no_rhythm": NOTES,
    "panel": when([("@lyrics", "off", None)], [("no_lyrics", "on", None)]),
    "intro": when([("no_intro", "off", None)]), "intro_length": when([("no_intro", "off", None)]),
    "intro_saturation": when([("no_intro", "off", None)]), "intro_vibrance": when([("no_intro", "off", None)]),
    "intro_blur": when([("no_intro", "off", None)]), "intro_darken": when([("no_intro", "off", None)]),
    "time_position": TIME, "time_size": TIME, "time_x": TIME, "time_y": TIME,
    "bokeh_speed": when([("fx", "has", "bokeh")]), "stars_speed": when([("fx", "has", "stars")]),
    "fx_over_text": when([("fx", "any", None)], [("fog", "on", None)]),
    "fx_over_spectrum": when([("fx", "any", None), ("spectrum", "any", None)], [("fog", "on", None), ("spectrum", "any", None)]),
    "glow_smooth": when([("glow", "on", None)]), "no_pulse": when([("glow", "on", None)]),
    "pulse": when([("glow", "off", None)]),
    "pulse_size": PULSING, "pulse_on": PULSING, "pulse_sensitivity": PULSING, "pulse_smooth": PULSING,
    "glow_opacity": when([("glow", "on", None)]), "glow_size": when([("glow", "on", None)]),
    "glow_color": when([("glow", "on", None), ("glow_colors", "not", "cover")]),
    "glow_react": when([("glow", "on", None)]), "glow_colors": when([("glow", "on", None)]),
    "glow_color_2": when([("glow", "on", None), ("glow_colors", "is", "own")]),
    "glow_color_3": when([("glow", "on", None), ("glow_colors", "is", "own")]),
    "glow_color_4": when([("glow", "on", None), ("glow_colors", "is", "own")]),
    "glow_turn": when([("glow", "on", None), ("glow_colors", "is", "own")]),
    "stars_count": when([("fx", "has", "stars")]),
    "stars_size": when([("fx", "has", "stars")]),
    "stars_size_random": when([("fx", "has", "stars")]),
    "stars_opacity": when([("fx", "has", "stars")]),
    "stars_trail": when([("fx", "has", "stars")]),
    "stars_trail_fade": when([("fx", "has", "stars")]),
    "stars_x": when([("fx", "has", "stars")]), "stars_y": when([("fx", "has", "stars")]),
    "stars_spread": when([("fx", "has", "stars")]), "stars_spread_y": when([("fx", "has", "stars")]),
    "stars_hole": when([("fx", "has", "stars")]), "stars_arc": when([("fx", "has", "stars")]),
    "stars_direction": when([("fx", "has", "stars")]),
    "stars_shape": when([("fx", "has", "stars")]), "stars_react": when([("fx", "has", "stars")]),
    "stars_color_1": when([("fx", "has", "stars")]),
    "stars_color_2": when([("fx", "has", "stars")]),
    "stars_color_mix": when([("fx", "has", "stars")]),
    "stars_color_random": when([("fx", "has", "stars")]),
    "spectrum_opacity": when([("spectrum", "any", None)]),
    "spectrum_color": when([("spectrum", "has", "bars")], [("spectrum", "has", "ring")]),
    "spectrum_color_1": when([("spectrum_color", "is", "custom")]), "spectrum_color_2": when([("spectrum_color", "is", "custom")]),
    "bars_shadow_blur": when([("bars_shadow", "gt", 0)]), "bars_shadow_x": when([("bars_shadow", "gt", 0)]),
    "bars_shadow_y": when([("bars_shadow", "gt", 0)]),
    "bars_mirror_length": when([("bars_mirror", "gt", 0)]), "bars_mirror_fade": when([("bars_mirror", "gt", 0)]),
    "bars_mirror_tilt": when([("bars_mirror", "gt", 0)]),
    "bands": when([("spectrum", "any", None)], [("@panel", "is", "visualizer")]),
    "gain": when([("spectrum", "any", None)], [("@panel", "is", "visualizer")]),
    "smooth": when([("spectrum", "any", None)], [("@panel", "is", "visualizer")]),
    "ring_depth": when([("ring_from", "is", "center")]),
    "no_wave_head": when([("wave_progress", "gt", 0)]), "wave_progress_blur": when([("wave_progress", "gt", 0)]),
    "wave_progress_color": when([("wave_progress", "gt", 0)]),
    "wave_head_width": HEAD, "wave_head_opacity": HEAD, "wave_head_height": HEAD, "wave_head_color": HEAD,
    "preset": when([("encoder", "not", "vaapi")]), "crf": when([("encoder", "not", "vaapi")]),
    "qp": when([("encoder", "is", ["auto", "vaapi"])]), "vaapi_device": when([("encoder", "is", ["auto", "vaapi"])]),
}

for _dest in ("vignette_size", "vignette_soft", "vignette_round", "vignette_color", "vignette_layer"):
    SHOWN[_dest] = VIGNETTE

for _dest in RAIN:
    SHOWN[_dest] = when([("rain", "gt", 0)])

SHOWN["rain_ground"] = when([("rain", "gt", 0), ("rain_splashes", "gt", 0)])

for _dest in RAIN_WAVE:
    SHOWN[_dest] = when([("rain", "gt", 0), ("spectrum", "has", "wave")])

SHOWN["rain_splash_on"] = when([("rain", "gt", 0)])

# The things in the rain and the snow: as many as there are said to be, each
# with what is of the weather there is
WEATHER_OBJECTS = [["weather_objects", "lightning_behind_objects"]] + [
    ["weather_object_%d_%s" % (_n, _what) for _what in ("shape", "through", "mask")]
    + ["rain_object_%d_%s" % (_n, _what) for _what in ("front", "splashes", "where", "splash_mask")]
    + ["snow_object_%d_%s" % (_n, _what) for _what in ("front", "stays", "amount", "mask")] for _n in WEATHER_THINGS]
SHOWN["weather_objects"] = when([("rain", "gt", 0)], [("snow", "gt", 0)], [("lightning", "gt", 0)])
SHOWN["lightning_behind_objects"] = when([("lightning", "gt", 0), ("weather_objects", "gt", 0)])

for _n in WEATHER_THINGS:
    _there = ("weather_objects", "gt", _n - 1)

    for _dest in WEATHER_OBJECTS[_n]:
        SHOWN[_dest] = when([("rain", "gt", 0), _there], [("snow", "gt", 0), _there], [("lightning", "gt", 0), _there]) \
            if _dest.startswith("weather") else when([(_dest[:4], "gt", 0), _there])

    SHOWN["rain_object_%d_where" % _n] = when([("rain", "gt", 0), _there, ("rain_object_%d_splashes" % _n, "gt", 0)])
    SHOWN["rain_object_%d_splash_mask" % _n] = when([("rain", "gt", 0), _there,
                                                     ("rain_object_%d_splashes" % _n, "gt", 0),
                                                     ("rain_object_%d_where" % _n, "is", ["painted"])])
    SHOWN["snow_object_%d_amount" % _n] = when([("snow", "gt", 0), _there, ("snow_object_%d_stays" % _n, "is",
                                                                            ["top", "all", "painted"])])
    SHOWN["snow_object_%d_mask" % _n] = when([("snow", "gt", 0), _there, ("snow_object_%d_stays" % _n, "is",
                                                                          ["painted"])])

for _set in SNOW_SETS:

    for _dest in _set[1:] if _set[0] == "snow" else _set:
        SHOWN[_dest] = when([("snow", "gt", 0)])

SHOWN["snow_build"] = when([("snow", "gt", 0), ("snow_settle_on", "any", None)])
SHOWN["snow_wave_blur"] = when([("snow", "gt", 0), ("spectrum", "has", "wave")])
SHOWN["snow_depth"] = when([("snow", "gt", 0), ("snow_settle_on", "has", "cover")],
                           [("snow", "gt", 0), ("snow_settle_on", "has", "title")],
                           [("snow", "gt", 0), ("snow_settle_on", "has", "artist")],
                           [("snow", "gt", 0), ("snow_settle_on", "has", "arm")])
SHOWN["snow_cover"] = when([("snow", "gt", 0), ("snow_settle_on", "has", "ground")],
                           [("snow", "gt", 0), ("snow_settle_on", "has", "mask")])
SHOWN["snow_ground"] = when([("snow", "gt", 0), ("snow_settle_on", "has", "ground")])
SHOWN["snow_mask"] = when([("snow", "gt", 0), ("snow_settle_on", "has", "mask")])
SHOWN["snow_keep_off"] = SHOWN["snow_cover"]

for _dest in RAIN_SPLASH:
    SHOWN[_dest] = when([("rain", "gt", 0), ("rain_splashes", "gt", 0)], [("rain", "gt", 0), ("rain_splash_on", "any", None)])
SHOWN["rain_on_objects"] = when([("rain", "gt", 0), ("rain_splash_on", "any", None)])

for _place in ("cover", "title", "artist", "mask"):
    SHOWN["rain_on_" + _place] = when([("rain", "gt", 0), ("rain_splash_on", "has", _place)])

SHOWN["rain_on_wave"] = when([("rain", "gt", 0), ("rain_splash_on", "has", "wave"), ("spectrum", "has", "wave")])
SHOWN["rain_splash_mask"] = when([("rain", "gt", 0), ("rain_splash_on", "has", "mask")])

for _dest in LIGHTNING:
    SHOWN[_dest] = when([("lightning", "gt", 0)])

for _dest in ("lightning_x", "lightning_spread", "lightning_reach"):
    SHOWN[_dest] = when([("lightning", "gt", 0), ("lightning_bolts", "gt", 0)])

# The picture's own lights lit up with the music: their settings with them,
# which beats count where a drum is followed
LIVING = when([("living_lights", "on", None)])

for _dest in ("living_lights_on", "living_lights_strength", "living_lights_glow", "living_lights_cool",
              "living_lights_warm", "living_lights_fade"):
    SHOWN[_dest] = LIVING

# How a scene comes in
SHOWN["scene_change"] = when([("@scenes", "on", None)])
SHOWN["scene_camera"] = when([("@scenes", "on", None), ("scene_change", "is", ["fade"])])
SHOWN["scene_change_length"] = when([("@scenes", "on", None), ("scene_change", "not", "cut")])

# How the background is filmed
SHOWN["camera_drift_speed"] = when([("camera_drift", "gt", 0)])
SHOWN["camera_push_at"] = SHOWN["camera_push_length"] = when([("camera_push", "gt", 0)])
SHOWN["camera_sensitivity"] = when([("camera_punch", "gt", 0)], [("camera_shake", "gt", 0)])
SHOWN["camera_x"] = SHOWN["camera_y"] = when(
    [("camera_zoom", "gt", 1)], [("camera_zoom_to", "gt", 1)], [("camera_push", "gt", 0)],
    [("camera_punch", "gt", 0)])
PER_SONG.add("camera_push_at")

# What is about the cover has no effect without one (the full picture)
for _dest in ("cover_aspect", "cover_size", "cover_width", "cover_shadow", "cover_shadow_size", "cover_shadow_y",
              "cover_right", "cover_down", "living_lights_on", "carvings_on", "echoes_on", "wake_on", "strands_on", "layers_on", "spores_on",
              "fog_on", "glow", "no_pulse", "pulse"):
    WITH_COVER.add(_dest)

# The lines cut in a thing in the picture, glowing with the sound
CARVINGS_SETS = [["carvings", "carvings_on", "carvings_mask"],
                 ["carvings_follow", "carvings_sensitivity", "carvings_way", "carvings_travel"],
                 ["carvings_lines", "carvings_rest", "carvings_glow"], ["carvings_color", "carvings_color_2"]]

for _set in CARVINGS_SETS:

    for _dest in _set:

        if _dest != "carvings":
            SHOWN[_dest] = when([("carvings", "gt", 0)])

SHOWN["carvings_sensitivity"] = when([("carvings", "gt", 0), ("carvings_follow", "is", ["kick", "snare", "hat"])])

# The picture waking up part by part
WAKE_SETS = [["wake", "wake_start", "wake_on"], ["wake_dark", "wake_fade", "wake_flare"],
             ["wake_%d_at" % _n for _n in mvg_drum.WAKE_PARTS] + ["wake_%d_mask" % _n for _n in mvg_drum.WAKE_PARTS]]

for _set in WAKE_SETS:

    for _dest in _set:

        if _dest != "wake":
            SHOWN[_dest] = when([("wake", "gt", 0)])

# Lines of light in the picture that move with the music
STRANDS_SETS = [["strands", "strands_on", "strands_mask"], ["strands_cool", "strands_warm", "strands_sensitivity"],
                ["strands_way", "strands_length", "strands_speed"], ["strands_glow", "strands_thick"]]

for _set in STRANDS_SETS:

    for _dest in _set:

        if _dest != "strands":
            SHOWN[_dest] = when([("strands", "gt", 0)])

SHOWN["strands_sensitivity"] = when(*[[("strands", "gt", 0), (_dest, "is", ["kick", "snare", "hat"])]
                                      for _dest in ("strands_cool", "strands_warm")])

# The layers of the music, each with a part of the picture that shows it
LAYERS_SETS = [["layer_%d" % _n] + ["layer_%d_%s" % (_n, _what) for _what in ("follow", "does", "color", "mask")]
               for _n in mvg_drum.LAYER_KINDS] + [["layers_on", "layers_sensitivity"]]

for _n in mvg_drum.LAYER_KINDS:

    for _what in ("follow", "does", "mask"):
        SHOWN["layer_%d_%s" % (_n, _what)] = when([("layer_%d" % _n, "gt", 0)])

    SHOWN["layer_%d_color" % _n] = when([("layer_%d" % _n, "gt", 0),
                                         ("layer_%d_does" % _n, "is", ["light", "sparks"])])

SHOWN["layers_on"] = when(*[[("layer_%d" % _n, "gt", 0)] for _n in mvg_drum.LAYER_KINDS])
SHOWN["layers_sensitivity"] = when(*[[("layer_%d" % _n, "gt", 0), ("layer_%d_follow" % _n, "is",
                                                                   ["kick", "snare", "hat"])]
                                     for _n in mvg_drum.LAYER_KINDS])

# The ghosts a figure in the picture throws on the beats
ECHOES_SETS = [["echoes", "echoes_on", "echoes_mask"],
               ["echoes_follow", "echoes_sensitivity"],
               ["echoes_copies", "echoes_distance", "echoes_life", "echoes_grow"],
               ["echoes_sides", "echoes_angle", "echoes_color", "echoes_color_2"]]

for _set in ECHOES_SETS:

    for _dest in _set:

        if _dest != "echoes":
            SHOWN[_dest] = when([("echoes", "gt", 0)])

SHOWN["echoes_color"] = when([("echoes", "gt", 0), ("echoes_sides", "is", ["both", "back"])])
SHOWN["echoes_color_2"] = when([("echoes", "gt", 0), ("echoes_sides", "is", ["both", "forward"])])

# How much of the picture counts as its lights: for all that goes by them
SHOWN["living_lights_reach"] = when([("living_lights", "on", None)], [("fx", "has", "spores")],
                                    [("fog", "on", None), ("fog_behind_lights", "gt", 0)])

SHOWN["fog_on"] = when([("fog", "on", None)])

# How the fog looks: the background's and the cover's, each where it is;
# how it is cut out around the picture's lights where they show through
for _dest in ("amount", "turbulence", "soft", "opacity", "travel", "color", "fade_end", "behind_lights"):
    SHOWN["fog_" + _dest] = when([("fog", "on", None), ("fog_on", "has", "background")])
    SHOWN["fog_cover_" + _dest] = when([("fog", "on", None), ("fog_on", "has", "cover")])

for _dest in ("lights_soft", "lights_reach"):
    SHOWN["fog_" + _dest] = when([("fog", "on", None), ("fog_on", "has", "background"), ("fog_behind_lights", "gt", 0)])
    SHOWN["fog_cover_" + _dest] = when([("fog", "on", None), ("fog_on", "has", "cover")])

# The fog's path: the background's and the cover's, each where the fog is
FOG_PATH = ("from_x", "from_y", "from_size", "from_height", "to_x", "to_y", "to_size", "to_height", "bend_x",
            "bend_y")

for _what in FOG_PATH:
    SHOWN["fog_" + _what] = when([("fog", "on", None), ("fog_on", "has", "background")])
    SHOWN["fog_cover_" + _what] = when([("fog", "on", None), ("fog_on", "has", "cover")])

for _dest in ("spores_on", "spores_count", "spores_size", "spores_opacity", "spores_life", "spores_rise",
              "spores_drift", "spores_push"):
    SHOWN[_dest] = when([("fx", "has", "spores")])

# How blurred the background's motes are: where there are any
SHOWN["gpu_api"] = when([("gpu", "on", None)])
SHOWN["spores_blur"] = when([("fx", "has", "spores"), ("spores_on", "has", "background")])

SHOWN["living_lights_sensitivity"] = when(
    [("living_lights", "on", None), ("living_lights_cool", "is", ["kick", "snare", "hat"])],
    [("living_lights", "on", None), ("living_lights_warm", "is", ["kick", "snare", "hat"])])

# The beat lights' settings, but the switch that turns them off
for _dest in ("beats_kinds", "beats_color_1", "beats_color_2", "beats_opacity", "beats_strength", "beats_size",
              "beats_life",
              "beats_depth", "beats_fade", "beats_no_boxes"):
    SHOWN[_dest] = LIGHTS

# Whether they wait for the title card to go: where there is one
SHOWN["beats_after_intro"] = [alt + [["no_intro", "off", None]] for alt in LIGHTS]
SHOWN["beats_layer"] = [alt + [["beats_no_boxes", "off", None]] for alt in LIGHTS]

# Where they start and go: by the two boxes drawn on the preview, or by the
# places and distances of before
for _dest in ("beats_from_box", "beats_from_mask", "beats_to_mask", "beats_from_point",
              "beats_to_box", "beats_to_point", "beats_follow", "beats_pairs",
              "beats_gravity", "beats_life_distance", "beats_pace", "beats_via", "beats_via_random",
              "beats_from_keys", "beats_to_keys", "beats_keys_loop", "beats_keys_loop_from", "beats_keys_ease"):
    SHOWN[_dest] = [alt + [["beats_no_boxes", "off", None]] for alt in LIGHTS]

PAINTED_OVER = []

# How lights come out from behind what is painted, and go in: where a pair is
BORN_BEHIND = [
    alt + [["beats_no_boxes", "off", None], ["beats_pairs", "gt", _n - 1],
           ["beats_%sfrom_mask" % ("" if _n == 1 else "%d_" % _n), "on", None]]
    for alt in LIGHTS for _n in (1, 2, 3, 4)]
SHOWN["beats_from_mask_soft"] = BORN_BEHIND + [
    alt[:-1] + [[alt[-1][0].replace("from_mask", "to_mask"), "on", None]] for alt in BORN_BEHIND]

# How they grow: where all do, or any comes out from behind paint
SHOWN["beats_grow"] = LIGHTS

for _dest in ("beats_grow_from", "beats_from_mask_swell", "beats_grow_time", "beats_grow_jelly"):
    SHOWN[_dest] = [alt + [["beats_grow", "is", ["all"]]] for alt in LIGHTS] + BORN_BEHIND

# Whether a pair's go by all of its paint: where it has any
for _n in ("", "2_", "3_", "4_"):
    _dest = "beats_%smask_all_over" % _n
    SHOWN[_dest] = [alt for alt in SHOWN["beats_from_mask_soft"]
                    if alt[-1][0] in ("beats_%sfrom_mask" % _n, "beats_%sto_mask" % _n)]
    PAINTED_OVER.append(_dest)

# The pairs of boxes after the first, each where there are that many, and
# which beats the first is for where it is not the only one
SHOWN["beats_box_kinds"] = [alt + [["beats_no_boxes", "off", None], ["beats_pairs", "gt", 1]] for alt in LIGHTS]

for _n in (2, 3, 4):

    for _what in ("kinds", "shape", "tune_from", "from_mask", "to_mask", "from_box", "from_point",
                  "to_box", "to_point", "gravity", "via", "from_keys",
                  "to_keys", "on_beat"):
        SHOWN["beats_%d_%s" % (_n, _what)] = [alt + [["beats_no_boxes", "off", None], ["beats_pairs", "gt", _n - 1]]
                                              for alt in LIGHTS]

    SHOWN["beats_%d_gravity_ground" % _n] = [alt + [["beats_no_boxes", "off", None], ["beats_pairs", "gt", _n - 1],
                                                    ["beats_%d_gravity" % _n, "on", None]] for alt in LIGHTS]
    SHOWN["beats_%d_gravity_after_via" % _n] = SHOWN["beats_%d_gravity_ground" % _n]
    SHOWN["beats_%d_fall_from" % _n] = [alt + [["beats_%d_gravity_after_via" % _n, "on", None]]
                                        for alt in SHOWN["beats_%d_gravity_ground" % _n]]

# What goes out on the beats, and how much notes sway: where a pair has them
SHOWN["beats_shape"] = LIGHTS
SHOWN["beats_tune_from"] = [alt + [["beats_kinds", "has", "tune"]] for alt in LIGHTS]
SHOWN["notes_from"] = NOTES
SHOWN["spectrum_from"] = when([("spectrum", "any", None)], [("@panel", "is", "visualizer")])
SHOWN["beats_sway"] = ([alt + [["beats_shape", "is", ["notes"]]] for alt in LIGHTS]
                       + [alt + [["beats_no_boxes", "off", None], ["beats_pairs", "gt", _n - 1],
                                 ["beats_%d_shape" % _n, "is", ["notes"]]] for _n in (2, 3, 4) for alt in LIGHTS])

# Whose pull a pair's gravity is: where the pair has gravity
SHOWN["beats_gravity_ground"] = [alt + [["beats_no_boxes", "off", None], ["beats_gravity", "on", None]]
                                 for alt in LIGHTS]
SHOWN["beats_gravity_after_via"] = SHOWN["beats_gravity_ground"]
SHOWN["beats_fall_from"] = [alt + [["beats_gravity_after_via", "on", None]] for alt in SHOWN["beats_gravity_ground"]]
SHOWN["beats_on_beat"] = [alt + [["beats_no_boxes", "off", None]] for alt in LIGHTS]

# How the lights with gravity are thrown: where a pair in use has it
for _dest in ("beats_gravity_throw", "beats_gravity_spread"):
    SHOWN[_dest] = ([alt + [["beats_no_boxes", "off", None], ["beats_gravity", "on", None]] for alt in LIGHTS]
                    + [alt + [["beats_no_boxes", "off", None], ["beats_pairs", "gt", _n - 1],
                              ["beats_%d_gravity" % _n, "on", None]] for _n in (2, 3, 4) for alt in LIGHTS])

for _dest in ("beats_from", "beats_x", "beats_y", "beats_random_x", "beats_random_y", "beats_to_x", "beats_to_y",
              "beats_random_to_x", "beats_random_to_y"):
    SHOWN[_dest] = [alt + [["beats_no_boxes", "on", None]] for alt in LIGHTS]

# A colour's chance only with the colour; a kind's colours only while the
# kind has lights
for _n in ("1", "2"):
    SHOWN["beats_chance_" + _n] = [alt + [["beats_color_" + _n, "on", None]] for alt in LIGHTS]

    for _kind in mvg_drum.LIGHT_KINDS:
        _lit = [alt + [["beats_kinds", "has", _kind]] for alt in LIGHTS]
        SHOWN["beats_%s_sensitivity" % _kind] = _lit

        if _kind == "snare":
            SHOWN["beats_snare_short"] = _lit
        SHOWN["beats_%s_size" % _kind] = _lit
        SHOWN["beats_%s_brightness" % _kind] = _lit
        SHOWN["beats_%s_color_%s" % (_kind, _n)] = _lit
        SHOWN["beats_%s_chance_%s" % (_kind, _n)] = [alt + [["beats_%s_color_%s" % (_kind, _n), "on", None]]
                                                     for alt in _lit]

# The page's groups of settings, in order: name, when the group is shown
# (a rule as above, None: always) and its options. Options named nowhere
# here land in Advanced
# Each kind of beat's own settings for its lights
LIGHT_KIND = {kind: ["beats_%s_%s" % (kind, what) for what in ("sensitivity", "size", "brightness")]
              + ["beats_%s_%s_%s" % (kind, what, n) for n in ("1", "2") for what in ("color", "chance")]
              for kind in mvg_drum.LIGHT_KINDS}

# (the snare's: only the short ones, after how sensitive)
LIGHT_KIND["snare"].insert(1, "beats_snare_short")

# Parts of a group that fold away on their own, each under a heading:
# settings that belong together and would crowd their group when all are
# shown. By setting, the part's name
PARTS = {}

for _kind in mvg_drum.LIGHT_KINDS:
    PARTS.update({_dest: "Melody" if _kind == "tune" else _kind.capitalize() for _dest in LIGHT_KIND[_kind]})

PARTS.update({_dest: "Cover pulse" for _dest in ("no_pulse", "pulse", "pulse_size", "pulse_on", "pulse_sensitivity",
                                                "pulse_smooth")})
PARTS.update({_dest: "Living lights" for _dest in (
    "living_lights_on", "living_lights_strength", "living_lights_reach", "living_lights_glow", "living_lights_cool",
    "living_lights_warm", "living_lights_sensitivity", "living_lights_fade")})
# The fog: where it is, then for the background and for the cover each how
# it looks and its path; the cover's look each the background's unless set
FOG_LOOK = [["amount", "turbulence", "soft"], ["opacity", "color", "travel", "fade_end"],
            ["behind_lights", "lights_soft", "lights_reach"]]
FOG_SETS = [["fog", "fog_on", "fog_mask"]]

for _lead in ("fog_", "fog_cover_"):
    FOG_SETS += [[_lead + _what for _what in _set] for _set in FOG_LOOK]
    FOG_SETS += [[_lead + _what for _what in FOG_PATH if _what.startswith(_end)] for _end in ("from", "to", "bend")]

FOG_DESTS = [_dest for _set in FOG_SETS for _dest in _set]
PARTS.update({_dest: "Fog" for _dest in FOG_DESTS})
SHOWN["fog_mask"] = when([("fog", "on", None)])
PARTS.update({_lead + _what: _part for _lead, _part in (("fog_", "Fog/Background"), ("fog_cover_", "Fog/Cover"))
              for _set in FOG_LOOK for _what in _set})
PARTS.update({_dest: "Spores" for _dest in ("spores_on", "spores_count", "spores_size", "spores_opacity",
                                           "spores_life", "spores_rise", "spores_drift", "spores_push",
                                           "spores_blur")})
PARTS["bokeh_speed"] = "Bokeh"
PARTS.update({_dest: "Rain" for _dest in ("rain",) + RAIN + RAIN_WAVE + RAIN_ON + RAIN_SPLASH})
PARTS.update({_dest: "Objects in the weather" for _set in WEATHER_OBJECTS for _dest in _set})
PARTS.update({_dest: "Lightning" for _dest in ("lightning",) + LIGHTNING})
PARTS.update({_dest: "Glowing carvings" for _set in CARVINGS_SETS for _dest in _set})
PARTS.update({_dest: "Waking up" for _set in WAKE_SETS for _dest in _set})
PARTS.update({_dest: "Living sound waves" for _set in STRANDS_SETS for _dest in _set})
PARTS.update({_dest: "Layers of the music" for _set in LAYERS_SETS for _dest in _set})
PARTS.update({_dest: "Ghosts on the beat" for _set in ECHOES_SETS for _dest in _set})
PARTS.update({_dest: "Snow" for _set in SNOW_SETS for _dest in _set})
PARTS.update({_dest: "Stars" for _dest in (
    "stars_speed", "stars_react", "stars_count", "stars_size", "stars_size_random", "stars_opacity", "stars_trail", "stars_trail_fade",
    "stars_x", "stars_y", "stars_spread", "stars_spread_y", "stars_hole", "stars_arc", "stars_direction",
    "stars_shape", "stars_color_1", "stars_color_2", "stars_color_mix", "stars_color_random")})
PARTS.update({_dest: "Colours for all kinds" for _dest in ("beats_color_1", "beats_chance_1", "beats_color_2",
                                                           "beats_chance_2")})
PARTS.update({_dest: "How they grow" for _dest in (
    "beats_grow", "beats_grow_from", "beats_from_mask_swell", "beats_grow_time", "beats_grow_jelly")})
PARTS.update({_dest: "Where they start and go" for _dest in (
    "beats_from_mask_soft", "beats_mask_all_over", "beats_2_mask_all_over",
    "beats_3_mask_all_over", "beats_4_mask_all_over",
    "beats_no_boxes", "beats_pairs", "beats_box_kinds", "beats_from_box", "beats_from_point", "beats_to_box",
    "beats_to_point", "beats_2_kinds", "beats_2_from_box", "beats_2_from_point", "beats_2_to_box", "beats_2_to_point",
    "beats_3_kinds", "beats_3_from_box", "beats_3_from_point", "beats_3_to_box", "beats_3_to_point",
    "beats_2_shape", "beats_3_shape", "beats_4_shape", "beats_2_tune_from", "beats_3_tune_from",
    "beats_4_tune_from",
    "beats_4_kinds", "beats_4_from_box", "beats_4_from_point", "beats_4_to_box", "beats_4_to_point", "beats_follow",
    "beats_life_distance",
    "beats_gravity", "beats_2_gravity", "beats_3_gravity", "beats_4_gravity", "beats_gravity_throw",
    "beats_gravity_ground", "beats_2_gravity_ground", "beats_3_gravity_ground", "beats_4_gravity_ground",
    "beats_fall_from", "beats_2_fall_from", "beats_3_fall_from", "beats_4_fall_from",
    "beats_gravity_after_via", "beats_2_gravity_after_via", "beats_3_gravity_after_via", "beats_4_gravity_after_via",
    "beats_on_beat", "beats_2_on_beat", "beats_3_on_beat", "beats_4_on_beat",
    "beats_gravity_spread", "beats_keys_loop", "beats_keys_loop_from", "beats_keys_ease", "beats_pace", "beats_via", "beats_via_random", "beats_from_keys", "beats_to_keys",
    "beats_2_via", "beats_3_via", "beats_4_via", "beats_2_from_keys", "beats_3_from_keys", "beats_4_from_keys",
    "beats_2_to_keys", "beats_3_to_keys", "beats_4_to_keys", "beats_from", "beats_x", "beats_y", "beats_random_x", "beats_random_y", "beats_to_x", "beats_to_y",
    "beats_random_to_x", "beats_random_to_y")})

# Where a thing is and how large, and the part of a picture shown, are set
# on the picture itself, by dragging: the numbers this comes to are seldom
# set by hand, so they are in parts of their own, shut until opened. A part
# within a part is named with both, a slash between. (The time stamps'
# places are not among them: those are only set by their numbers)
PLACED = {
    "Placement": ("cover_right", "cover_down", "title_x", "title_y", "artist_x", "artist_y", "lyrics_x", "lyrics_y",
                  "lyrics_scale", "lyrics_width", "vinyl_size", "vinyl_x",
                  "vinyl_y", "viz_width", "viz_height", "viz_x", "viz_y", "bars_width", "bars_height", "bars_x", "bars_y",
                  "title_scale",
                  "artist_scale"),
    "Shadow and outline": tuple(_text + "_" + _what for _text in mvg_drum.TEXT_LOOKS
                                for _what in mvg_drum.TEXT_LOOKS[_text]),
    "Part shown": ("cover_x", "cover_y", "cover_zoom", "background_x", "background_y", "background_zoom"),
    "Stars/Placement": ("stars_x", "stars_y"),
    "Fog/Placement": tuple("fog_" + _what for _what in FOG_PATH),
    "Fog/Placement on the cover": tuple("fog_cover_" + _what for _what in FOG_PATH),
}

for _part in PLACED:
    PARTS.update({_dest: _part for _dest in PLACED[_part]})

# The settings of each group, in the order they are shown and in the sets
# that belong together: the page draws a faint line between one set and
# the next, so a long group reads as a few short ones. The settings of a
# part stand together, a part within a part last in it. (Group, the rule
# it is shown by, its sets)
GROUP_SETS = [
    ("Cover", None, [["full_picture", "title_stays", "title_for"], ["cover_aspect", "cover_size", "cover_width"],
                     ["cover_shadow", "cover_shadow_size", "cover_shadow_y"],
                     ["cover_loop", "cover_fade"],
                     ["cover_x", "cover_y", "cover_zoom"],
                     ["cover_right", "cover_down"]]),
    ("Background", None, [["background_blur", "background_darken", "background_opacity"],
                          ["background_saturation", "background_vibrance", "background_color"],
                          ["background_loop", "background_fade", "still_background"],
                          ["background_x", "background_y", "background_zoom"]]),
    ("Scenes", None, [["scene_change", "scene_change_length", "scene_camera", "scenes", "scene_looks"]]),
    ("Camera", None, [["camera_drift", "camera_drift_speed"],
                      ["camera_zoom", "camera_zoom_to", "camera_x", "camera_y"],
                      ["camera_push", "camera_push_at", "camera_push_length"],
                      ["camera_punch", "camera_shake", "camera_sensitivity"]]),
    ("Vignette", None, [["vignette", "vignette_size", "vignette_soft"],
                        ["vignette_round", "vignette_color", "vignette_layer"]]),
    ("Background effects", None, [
        ["fx", "fx_over_text", "fx_over_spectrum"],
        ["stars_speed", "stars_react"],
        ["stars_count", "stars_size", "stars_size_random", "stars_opacity"],
        ["stars_trail", "stars_trail_fade", "stars_shape"],
        ["stars_spread", "stars_spread_y", "stars_hole", "stars_arc", "stars_direction"],
        ["stars_color_1", "stars_color_2", "stars_color_mix", "stars_color_random"],
        ["stars_x", "stars_y"],
        ["bokeh_speed"],
        ["spores_on"],
        ["spores_rise", "spores_life", "spores_drift", "spores_push"],
        ["spores_count", "spores_size", "spores_opacity", "spores_blur"],
        ["glow", "glow_react", "glow_smooth", "glow_opacity", "glow_size"],
        ["glow_colors", "glow_color", "glow_color_2", "glow_color_3", "glow_color_4", "glow_turn"],
        ["no_pulse", "pulse", "pulse_size", "pulse_on", "pulse_sensitivity", "pulse_smooth"],
        ["living_lights"],
        ["living_lights_on", "living_lights_strength", "living_lights_reach", "living_lights_glow"],
        ["living_lights_cool", "living_lights_warm", "living_lights_sensitivity", "living_lights_fade",
         "living_lights_mask", "living_lights_add"]]),
    ("Living picture", None, WAKE_SETS + LAYERS_SETS + STRANDS_SETS + ECHOES_SETS + CARVINGS_SETS),
    ("Weather", None, [["rain", "rain_layer"],
                       ["rain_speed", "rain_angle", "rain_length"],
                       ["rain_size", "rain_opacity", "rain_color"],
                       ["rain_splashes", "rain_ground"],
                       ["rain_wave_blur"],
                       ["rain_splash_on", "rain_on_objects", "rain_splash_mask"],
                       ["rain_on_cover", "rain_on_title", "rain_on_artist", "rain_on_wave", "rain_on_mask"],
                       ["rain_splash_size", "rain_splash_height", "rain_splash_drops", "rain_splash_brightness"]]
     + [
                       ["lightning", "lightning_on", "lightning_layer"],
                       ["lightning_strength", "lightning_bolts", "lightning_color"],
                       ["lightning_x", "lightning_spread", "lightning_reach"]] + SNOW_SETS + WEATHER_OBJECTS + FOG_SETS),
    ("Title and lyrics", None, [["title", "artist", "avatar_mirror"],
                                ["no_lyrics", "lyric_size", "font", "panel"],
                                ["drum", "ahead", "fit_min", "keep_semicolons"],
                                ["lyrics_offset", "bpm"],
                                ["title_shadow", "title_shadow_size", "title_shadow_x", "title_shadow_y",
                                 "title_shadow_color"], ["title_outline", "title_outline_color"],
                                ["artist_shadow", "artist_shadow_size", "artist_shadow_x", "artist_shadow_y",
                                 "artist_shadow_color"], ["artist_outline", "artist_outline_color"],
                                ["title_scale", "artist_scale"],
                                ["title_x", "title_y"], ["artist_x", "artist_y"],
                                ["lyrics_scale", "lyrics_width"], ["lyrics_x", "lyrics_y"]]),
    ("Record", panel_is("vinyl"), [["vinyl_rpm", "vinyl_warp"], ["vinyl_size", "vinyl_x", "vinyl_y"]]),
    ("Large spectrum", panel_is("visualizer"), [["viz_style", "viz_bar"],
                                               ["viz_color_1", "viz_color_2", "viz_opacity"],
                                               ["viz_width", "viz_height"], ["viz_x", "viz_y"]]),
    ("Music notes", NOTES, [["notes_sensitivity", "notes_opacity"],
                            ["notes_travel", "notes_early", "notes_pop"],
                            ["notes_wave", "notes_depth_start", "notes_depth_middle", "notes_depth"]]),
    ("Beat lights", None, [
        ["beats", "notes_no_rhythm", "beats_kinds", "beats_shape", "beats_sway", "beats_after_intro", "beats_layer"],
        ["beats_opacity", "beats_strength", "beats_size"],
        ["beats_life", "beats_depth", "beats_fade"],
        ["beats_grow", "beats_grow_from", "beats_from_mask_swell", "beats_grow_time", "beats_grow_jelly"]]
        + [_set for k in mvg_drum.LIGHT_KINDS for _set in (LIGHT_KIND[k][:-4], LIGHT_KIND[k][-4:])]
        + [["beats_color_1", "beats_chance_1", "beats_color_2", "beats_chance_2"],
           ["beats_no_boxes", "beats_pairs"],
           ["beats_from_mask_soft"],
           ["beats_box_kinds", "beats_from_mask", "beats_to_mask", "beats_mask_all_over", "beats_from_box", "beats_from_point", "beats_to_box", "beats_to_point",
            "beats_gravity", "beats_gravity_ground", "beats_gravity_after_via", "beats_fall_from",
            "beats_on_beat", "beats_via",
            "beats_from_keys", "beats_to_keys"]]
        + [["beats_%d_%s" % (n, what) for what in ("kinds", "shape", "tune_from", "from_mask", "to_mask", "mask_all_over", "from_box",
                                                   "from_point", "to_box", "to_point",
                                                   "gravity", "gravity_ground", "gravity_after_via", "fall_from", "on_beat",
                                                   "via", "from_keys", "to_keys")]
           for n in (2, 3, 4)]
        + [["beats_gravity_throw", "beats_gravity_spread"],
           ["beats_follow", "beats_life_distance"],
           ["beats_pace", "beats_via_random"],
           ["beats_keys_ease", "beats_keys_loop", "beats_keys_loop_from"],
           ["beats_from", "beats_x", "beats_y", "beats_random_x", "beats_random_y"],
           ["beats_to_x", "beats_to_y", "beats_random_to_x", "beats_random_to_y"]]),
    ("Stems", None, [["drums_from", "notes_from", "beats_tune_from", "spectrum_from", "glow_from"]]),
    ("Words", panel_is("words"), [["words", "words_every"]]),
    ("Opening and end", None, [["no_intro", "intro", "intro_length"], ["intro_blur", "intro_darken"], ["intro_saturation", "intro_vibrance"],
                                ["fade_in", "fade_out", "sound"]]),
    ("Time", None, [["time", "time_position", "time_size"], ["time_x", "time_y"]]),
    ("Elapsed time", when([("time", "has", "elapsed")]), [["elapsed_position", "elapsed_align"],
                                                           ["elapsed_x", "elapsed_y", "elapsed_size"]]),
    ("Remaining time", when([("time", "has", "remaining")]), [["remaining_position", "remaining_align"],
                                                               ["remaining_x", "remaining_y", "remaining_size"]]),
    ("Total time", when([("time", "has", "total")]), [["total_position", "total_align"],
                                                       ["total_x", "total_y", "total_size"]]),
    ("Spectrum", None, [["spectrum", "spectrum_opacity", "spectrum_color", "spectrum_color_1", "spectrum_color_2"],
                        ["bands", "gain", "smooth"]]),
    ("Bars", when([("spectrum", "has", "bars")]), [["bars_layer"], ["bars_shadow", "bars_shadow_blur", "bars_shadow_x",
                                                                    "bars_shadow_y"],
                                                     ["bars_mirror", "bars_mirror_length", "bars_mirror_fade",
                                                      "bars_mirror_tilt"],
                                                   ["bars_width", "bars_height"], ["bars_x", "bars_y"]]),
    ("Ring", when([("spectrum", "has", "ring")]), [["ring_from", "ring_mirror"],
                                                   ["ring_length", "ring_rest", "ring_offset"],
                                                   ["ring_depth", "ring_shadow"]]),
    ("Wave", when([("spectrum", "has", "wave")]), [["wave_height", "wave_opacity", "wave_blur"],
                                                   ["wave_color", "wave_color_2"], ["wave_fill_color", "wave_fill_opacity"],
                                                   ["wave_progress", "wave_progress_color", "wave_progress_blur",
                                                    "no_wave_head", "wave_head_width",
                                                    "wave_head_opacity", "wave_head_height", "wave_head_color"]]),
    ("Video file", None, [["size", "fps"], ["quality", "codec", "bits", "encoder"], ["jobs"]]),
    ("Advanced", None, [["gpu", "gpu_api", "vaapi_device"], ["chrome", "no_sandbox"], ["preset", "crf", "qp"]]),
]

# Each group's settings in one row, for the order; and the settings a new
# set starts with, before which the line is drawn. (Advanced is where a
# setting in no group goes: it is the last group the page shows, by a
# rule of its own, and has its place here only for its sets)
GROUPS = [(_name, _rule, [_dest for _set in _sets for _dest in _set])
          for _name, _rule, _sets in GROUP_SETS if _name != "Advanced"]
CUTS = {_set[0] for _name, _rule, _sets in GROUP_SETS for _set in _sets[1:]}

# Sliders: lowest, highest and step
RANGES = {
    "cover_size": (0.2, 0.95, 0.01), "cover_width": (0.15, 0.6, 0.01), "cover_fade": (0, 3, 0.1),
    "cover_shadow": (0, 1, 0.05), "cover_shadow_size": (0, 200, 2), "cover_shadow_y": (-100, 100, 1),
    "still_background": (0, 30, 0.05), "background_x": (0, 1, 0.01), "background_y": (0, 1, 0.01),
    "background_blur": (0, 100, 1), "background_darken": (0, 1, 0.01), "background_saturation": (0, 3, 0.05),
    "background_vibrance": (-2, 2, 0.05), "background_fade": (0, 3, 0.1),
    "cover_x": (0, 1, 0.01), "cover_y": (0, 1, 0.01), "cover_zoom": (1, 4, 0.05),
    "background_zoom": (1, 4, 0.05), "background_opacity": (0, 1, 0.05), "lyric_size": (20, 120, 1), "drum": (0.6, 3.5, 0.1),
    "ahead": (0, 2000, 50), "fit_min": (0.3, 1, 0.05), "lyrics_offset": (-2000, 2000, 10),
    "bpm": (0, 240, 1), "intro_length": (2, 10, 0.5),
    "intro_blur": (0, 100, 1), "intro_darken": (0, 1, 0.01), "intro_saturation": (0, 3, 0.05), "intro_vibrance": (-2, 2, 0.05), "fade_in": (0, 5, 0.1), "fade_out": (0, 10, 0.1),
    "time_size": (12, 72, 1), "time_x": (-60, 900, 1), "time_y": (-1000, 1000, 1),
    "stars_speed": (0.1, 3, 0.05), "bokeh_speed": (0.1, 3, 0.05), "fx_over_text": (0, 1, 0.05), "fx_over_spectrum": (0, 1, 0.05), "stars_react": (0, 1, 0.05), "stars_count": (10, 3000, 10),
    "stars_size": (0.2, 6, 0.05), "stars_size_random": (0, 1, 0.05), "stars_opacity": (0, 1, 0.05),
    "stars_trail": (0, 30, 0.5), "stars_trail_fade": (0, 1, 0.05), "stars_x": (-1, 1, 0.001),
    "stars_y": (-1, 1, 0.001), "stars_spread": (0.2, 4, 0.05), "stars_spread_y": (0.1, 3, 0.05),
    "stars_hole": (0, 1.5, 0.01), "stars_arc": (10, 360, 5), "stars_direction": (0, 360, 5), "stars_color_mix": (0, 1, 0.05), "stars_color_random": (0, 1, 0.05),
    "glow_opacity": (0, 3, 0.05), "glow_size": (0.2, 4, 0.05), "glow_react": (0, 1, 0.05), "glow_turn": (0, 360, 5), "pulse_size": (0, 10, 0.1),
    "pulse_sensitivity": (0, 1, 0.05), "pulse_smooth": (0, 1, 0.05),
    "glow_smooth": (0, 1, 0.05), "spectrum_opacity": (0, 1, 0.05), "bands": (8, 128, 1), "gain": (0.2, 2, 0.05),
    "smooth": (0, 1, 0.05), "ring_length": (5, 240, 1), "ring_rest": (0, 40, 1), "ring_offset": (0, 80, 1),
    "ring_depth": (0.5, 2, 0.05), "ring_shadow": (0, 1, 0.05), "wave_height": (20, 500, 2),
    "wave_opacity": (0, 1, 0.05), "wave_fill_opacity": (0, 1, 0.05), "wave_blur": (0, 60, 1), "wave_progress_blur": (0, 60, 1), "wave_progress": (0, 1, 0.05), "wave_head_width": (0.5, 40, 0.5),
    "wave_head_opacity": (0, 1, 0.05), "wave_head_height": (4, 400, 2), "fps": (12, 60, 1), "jobs": (1, 32, 1),
    "crf": (0, 63, 1), "qp": (0, 255, 1), "vinyl_rpm": (10, 78, 0.1), "vinyl_warp": (0, 1, 0.05), "viz_width": (0.2, 3, 0.01), "viz_height": (0.2, 3, 0.01),
    "bars_shadow": (0, 1, 0.05), "bars_shadow_blur": (0, 60, 1), "bars_shadow_x": (-200, 200, 1),
    "bars_shadow_y": (-200, 200, 1),
    "bars_mirror": (0, 1, 0.01), "bars_mirror_length": (0.05, 1.5, 0.05), "bars_mirror_fade": (0, 1, 0.05),
    "bars_mirror_tilt": (-70, 70, 1),
    "bars_width": (0.2, 3, 0.01), "bars_height": (0.2, 3, 0.01), "bars_x": (-1920, 1920, 1), "bars_y": (-1080, 1080, 1),
    "viz_x": (-1, 1, 0.001), "viz_y": (-1, 1, 0.001), "viz_opacity": (0, 1, 0.05), "viz_bar": (0.1, 1, 0.01), "vinyl_size": (0.3, 3, 0.01),
    "vinyl_x": (-1, 1, 0.001), "vinyl_y": (-1, 1, 0.001), "notes_travel": (2, 20, 0.5), "notes_sensitivity": (0, 1, 0.05),
    "notes_wave": (0, 1, 0.05), "words_every": (2, 20, 0.5), "notes_opacity": (0, 1, 0.05), "notes_pop": (0, 1, 0.05), "notes_early": (0, 5, 0.1),
    "title_scale": (0.3, 3, 0.01),
    "artist_scale": (0.3, 3, 0.01), "lyrics_scale": (0.3, 3, 0.01), "lyrics_width": (0.3, 3, 0.01),
    "lyrics_x": (-1920, 1920, 1), "lyrics_y": (-1080, 1080, 1),
    "title_x": (-1920, 1920, 1), "title_y": (-1080, 1080, 1), "artist_x": (-1920, 1920, 1),
    "artist_y": (-1080, 1080, 1), "cover_right": (-1, 1, 0.001), "cover_down": (-1, 1, 0.001),
    "beats_chance_1": (0, 1, 0.05), "beats_chance_2": (0, 1, 0.05),
    "beats_kick_sensitivity": (0, 1, 0.05), "beats_snare_sensitivity": (0, 1, 0.05), "beats_snare_short": (0, 1, 0.05),
    "beats_hat_sensitivity": (0, 1, 0.05),
    "beats_kick_brightness": (0, 3, 0.05), "beats_snare_brightness": (0, 3, 0.05),
    "beats_hat_brightness": (0, 3, 0.05), "beats_strength": (0, 3, 0.05),
    "beats_kick_size": (0.1, 4, 0.05), "beats_snare_size": (0.1, 4, 0.05), "beats_hat_size": (0.1, 4, 0.05),
    "beats_kick_chance_1": (0, 1, 0.05), "beats_kick_chance_2": (0, 1, 0.05),
    "beats_snare_chance_1": (0, 1, 0.05), "beats_snare_chance_2": (0, 1, 0.05),
    "beats_hat_chance_1": (0, 1, 0.05), "beats_hat_chance_2": (0, 1, 0.05), "beats_opacity": (0, 2, 0.05), "beats_size": (0.2, 4, 0.05), "beats_life": (0.3, 10, 0.1),
    "beats_depth": (0, 1, 0.01), "beats_follow": (0, 1, 0.05), "beats_to_x": (-0.5, 1.5, 0.01), "beats_to_y": (-600, 600, 2),
    "beats_y": (-600, 600, 2), "beats_x": (-1100, 1100, 2), "beats_random_x": (0, 1100, 2), "beats_random_y": (0, 600, 2),
    "beats_random_to_x": (0, 1100, 2), "beats_random_to_y": (0, 600, 2),
    "notes_depth": (0, 2, 0.05), "notes_depth_start": (0, 2, 0.05), "notes_depth_middle": (0, 2, 0.05),
}

# Names shown where the option's own name says too little
LABELS = {
    "scenes": "Where they are", "scene_looks": "A scene's look", "scene_change": "A scene comes in", "scene_change_length": "Taking", "scene_camera": "Camera moves over in", "camera_drift": "Drift", "camera_drift_speed": "Drift speed", "camera_zoom": "Zoom",
    "camera_zoom_to": "Zoom at the end", "camera_x": "Looks at, across", "camera_y": "Looks at, down",
    "camera_push": "Push in before the drop", "camera_push_at": "Lets go at", "camera_push_length": "Push takes",
    "camera_punch": "Punch on kicks", "camera_shake": "Shake on kicks", "camera_sensitivity": "Sensitivity",
    "full_picture": "Full picture, no cover", "title_stays": "Title stays all the song",
    "title_for": "Title stays for", "cover_aspect": "Aspect ratio", "cover_size": "Tallest", "cover_width": "Widest", "cover_loop": "Video loop", "avatar_mirror": "Creator's picture mirrored",
    "panel": "Instead of lyrics", "vinyl_rpm": "Record speed", "vinyl_warp": "Record warp", "viz_style": "Bars", "viz_width": "Width", "viz_height": "Height", "bars_layer": "Under or over the cover", "bars_width": "Width", "bars_height": "Height", "bars_x": "Moved right", "bars_y": "Moved down",
    "viz_x": "Moved right", "viz_y": "Moved down", "viz_bar": "Bar's width", "viz_color_1": "Colour, low end",
    "viz_color_2": "Colour, high end", "viz_opacity": "Opacity", "vinyl_size": "Record size",
    "vinyl_x": "Record moved right", "vinyl_y": "Record moved down", "notes_sensitivity": "Notes sensitivity", "notes_travel": "Notes take", "notes_wave": "Staff waves",
    "title_scale": "Title size", "artist_scale": "By-line size", "lyrics_scale": "Lyrics size",
    "lyrics_width": "Lyrics width", "lyrics_x": "Lyrics, right", "lyrics_y": "Lyrics, down",
    "title_x": "Title, to the right", "title_y": "Title, down", "artist_x": "By-line, to the right",
    "artist_y": "By-line, down", "cover_right": "Cover moved right", "cover_down": "Cover moved down", "no_lyrics": "Lyrics",
    "notes_opacity": "Notes opacity", "notes_pop": "Notes come out", "notes_early": "Notes come early",
    "notes_depth_start": "Staff depth, start", "notes_depth_middle": "Staff depth, middle",
    "notes_depth": "Staff depth, end",
    "notes_no_rhythm": "Beat lights", "beats": "Beat lights", "beats_kinds": "Lights for", "beats_after_intro": "Start after the title card", "beats_layer": "In front or behind",
    "beats_color_1": "Colour 1", "beats_chance_1": "Colour 1, chance", "beats_color_2": "Colour 2",
    "beats_chance_2": "Colour 2, chance", "beats_opacity": "Brightness", "beats_strength": "Beat strength shows", "beats_size": "Size", "beats_life": "Each lasts", "beats_depth": "Speed into the screen",
    "beats_to_x": "Go towards, across", "beats_to_y": "Go towards, down", "beats_x": "Start, to the right", "beats_y": "Start, down",
    "beats_pairs": "Pairs of boxes", "beats_box_kinds": "Pair 1 is for", "beats_gravity": "Thrown, with gravity",
    "beats_life_distance": "Life by distance",
    "beats_gravity_throw": "Gravity, throw", "beats_gravity_spread": "Gravity, directions",
    "beats_pace": "Pace", "beats_via": "Pull points", "beats_via_random": "Spread about points",
    "beats_from_keys": "Start box keyframes", "beats_to_keys": "End box keyframes",
    "beats_keys_loop": "Keyframes go round", "beats_keys_loop_from": "Round starts at",
    "beats_keys_ease": "Between keyframes", "beats_fade": "Fades",
    "vignette": "Darkness at the corners", "vignette_size": "Reaches in", "vignette_soft": "Softness",
    "vignette_round": "Round", "vignette_color": "Colour", "vignette_layer": "Lies over",
    "rain": "How much", "rain_speed": "Speed", "rain_angle": "Wind lean", "rain_length": "Streak length",
    "rain_size": "Thickness", "rain_opacity": "Visibility", "rain_color": "Colour", "rain_splashes": "Splashes",
    "rain_ground": "Ground starts at", "rain_layer": "Falls",
    "rain_wave_blur": "Blurred behind the wave",
    "rain_splash_on": "Splashes on", "rain_on_objects": "How many on them",
    "rain_on_cover": "How many on the cover", "rain_on_title": "How many on the title",
    "rain_on_artist": "How many on the by-line", "rain_on_wave": "How many on the wave",
    "rain_on_mask": "How many on painted places",
    "wake": "All awake at", "wake_start": "First part at", "wake_on": "On", "wake_dark": "Dark while asleep",
    "wake_fade": "Each part takes", "wake_flare": "Flash", "wake_1_at": "First painted at",
    "wake_2_at": "Second painted at", "wake_3_at": "Third painted at", "wake_4_at": "Fourth painted at",
    "layers_on": "On", "layers_sensitivity": "Sensitivity",
    "strands": "How far", "strands_on": "On", "strands_cool": "Blue ones follow", "strands_warm": "Red ones follow",
    "strands_sensitivity": "Sensitivity", "strands_way": "Run", "strands_length": "Wave length",
    "strands_speed": "Speed", "strands_glow": "Brighter with the sound", "strands_thick": "Thickest line",
    "echoes": "Brightness", "echoes_on": "On", "echoes_follow": "Thrown by", "echoes_sensitivity": "Sensitivity",
    "echoes_copies": "Ghosts a side", "echoes_distance": "How far", "echoes_life": "Each lasts",
    "echoes_grow": "Grow by", "echoes_sides": "Go to", "echoes_angle": "Direction",
    "echoes_color": "Colour, to the left", "echoes_color_2": "Colour, to the right",
    "carvings": "Brightness", "carvings_on": "On", "carvings_lines": "What glows",
    "carvings_follow": "Follows", "carvings_sensitivity": "Sensitivity", "carvings_way": "Runs",
    "carvings_travel": "End to end in", "carvings_rest": "Glow when quiet", "carvings_glow": "Light spreads",
    "carvings_color": "Colour", "carvings_color_2": "Colour, far end",
    "snow": "How much", "snow_front_cover": "In front of the cover",
    "snow_front_player": "In front of the record player", "snow_speed": "Speed", "snow_size": "Flake size",
    "snow_opacity": "Visibility", "snow_wind": "Wind", "snow_sway": "Sway", "snow_color": "Colour",
    "snow_settle_on": "Settles on", "snow_build": "Builds up over", "snow_wave_blur": "Blurred behind the wave", "snow_depth": "Depth on things",
    "snow_cover": "Covers in the end", "snow_ground": "Ground starts at",
    "rain_splash_size": "Splash size", "rain_splash_height": "Splash height", "rain_splash_drops": "Splash droplets",
    "rain_splash_brightness": "Splash brightness",
    "lightning": "Strikes a minute", "lightning_on": "When", "lightning_strength": "Brightness",
    "lightning_bolts": "With a bolt", "lightning_x": "Bolts at", "lightning_spread": "Spread across",
    "lightning_reach": "Reach down", "lightning_color": "Colour", "lightning_layer": "Lies over",
    "beats_gravity_ground": "Gravity like the ground's",
    "beats_gravity_after_via": "Falling from a pull point", "beats_fall_from": "Falls from point (0 the last)",
    "beats_on_beat": "On the beat",
    "beats_no_boxes": "Use start and end boxes", "beats_from_box": "Start box", "beats_from_point": "Start box, most at",
    "beats_to_box": "End box", "beats_to_point": "End box, most at", "beats_follow": "End follows start",
    "beats_from": "Come from", "beats_random_x": "Start random, across",
    "beats_random_y": "Start random, up and down", "beats_random_to_x": "End random, across",
    "beats_random_to_y": "End random, up and down",
    "words": "Words", "words_every": "Each of the words for",
    "cover_shadow": "Shadow", "cover_shadow_size": "Shadow spread", "cover_shadow_y": "Shadow drop",
    "cover_fade": "Loop crossfade", "still_background": "One still frame of the video",
    "background_x": "Part shown, across", "background_y": "Part shown, up and down",
    "background_blur": "Blur", "background_darken": "Darken", "background_saturation": "Saturation",
    "background_vibrance": "Vibrance", "background_loop": "Video loop",
    "background_fade": "Loop crossfade", "cover_x": "Part shown, across", "cover_y": "Part shown, up and down",
    "cover_zoom": "Part shown, zoom",
    "background_zoom": "Part shown, zoom", "background_opacity": "Brightness", "background_color": "Base colour", "lyric_size": "Text size",
    "drum": "Drum radius", "ahead": "Lines roll in early", "fit_min": "Shrink long lines to",
    "keep_semicolons": "Keep ; in lyrics", "lyrics_offset": "Move all lyrics", "bpm": "Tempo",
    "no_intro": "No title card", "intro": "Line under the title card", "intro_length": "Title card length",
    "intro_blur": "Title card blur", "intro_darken": "Title card darken", "intro_saturation": "Title card saturation", "intro_vibrance": "Title card vibrance",
    "fade_in": "Fade in", "fade_out": "Fade out", "time": "Show", "time_position": "Row",
    "time_size": "Text size", "time_x": "Ends in from the sides", "time_y": "All down",
    "fx": "Moving background", "stars_speed": "Speed", "bokeh_speed": "Speed", "fx_over_text": "Strength over lyrics", "fx_over_spectrum": "Strength over spectrum",
    "stars_count": "Stars", "stars_size": "Stars' size", "stars_size_random": "Size, how unlike",
    "stars_opacity": "Stars' opacity", "stars_trail": "Trail", "stars_trail_fade": "Trail fades",
    "stars_x": "Come from, to the right", "stars_y": "Come from, down", "stars_spread": "Spread",
    "stars_spread_y": "Spread, up and down", "stars_hole": "Start this far out", "stars_arc": "Fan, how wide",
    "stars_direction": "Fan, towards", "stars_shape": "Shapes", "stars_react": "Speed follows music", "stars_color_1": "Colour 1",
    "stars_color_2": "Colour 2", "stars_color_mix": "Colour 2, how many", "stars_color_random": "Colours, how mixed",
    "glow_opacity": "Glow strength", "glow_size": "Glow reach", "glow_color": "Glow colour", "glow_colors": "Glow colours",
    "glow_color_2": "Glow colour 2", "glow_color_3": "Glow colour 3", "glow_color_4": "Glow colour 4",
    "glow_turn": "Glow colours turned",
    "glow_react": "Glow breathes",
    "glow": "Glow behind the cover", "glow_smooth": "Glow calmness", "no_pulse": "Cover pulses on kicks", "pulse": "Cover pulses on kicks", "pulse_size": "Strength",
    "pulse_on": "Follows", "pulse_sensitivity": "Sensitivity", "pulse_smooth": "Calmness",
    "spectrum": "Styles", "spectrum_opacity": "Bar and ring opacity", "spectrum_color": "Colours", "spectrum_color_1": "Colour of the low bands",
    "spectrum_color_2": "Colour of the high bands", "bars_shadow": "Shadow of each band", "bars_shadow_blur": "Shadow, softness",
    "bars_shadow_x": "Shadow, to the right", "bars_shadow_y": "Shadow, down",
    "bars_mirror": "Mirror image", "bars_mirror_length": "Mirror, length", "bars_mirror_fade": "Mirror, fades away",
    "bars_mirror_tilt": "Mirror, leaning", "bands": "Bands",
    "gain": "Height", "smooth": "Calmness", "ring_from": "Bars come from", "ring_mirror": "Mirrored half",
    "ring_length": "Length", "ring_rest": "Silent bars peek out", "ring_offset": "Distance from the cover",
    "ring_depth": "3D strength", "ring_shadow": "Shadow", "wave_height": "Height", "wave_opacity": "Wave opacity", "wave_blur": "Blur behind the wave",
    "wave_progress": "Progress fill", "wave_progress_blur": "Blur behind the fill", "no_wave_head": "No line at the fill's end",
    "wave_head_width": "End line, width", "wave_head_opacity": "End line, opacity",
    "wave_color": "Colour", "wave_color_2": "Colour at the line's ends",
    "wave_fill_color": "Fill not played yet, colour", "wave_fill_opacity": "Fill not played yet, opacity", "wave_progress_color": "Progress fill, colour", "wave_head_height": "End line, height", "wave_head_color": "End line, colour", "size": "Frame size", "fps": "Frames per second", "quality": "Quality",
    "codec": "Codec", "bits": "Colour depth", "encoder": "Encoder", "jobs": "Parallel workers",
    "preset": "Encoder preset", "crf": "CRF", "qp": "QP", "vaapi_device": "VAAPI device",
    "chrome": "Chromium binary", "no_sandbox": "Chromium without sandbox", "gpu": "Chromium draws on the GPU", "gpu_api": "GPU through",
}

# The pairs of boxes after the first: named by their number
for _n in (2, 3, 4):
    LABELS.update({"beats_%d_kinds" % _n: "Pair %d is for" % _n, "beats_%d_from_box" % _n: "Pair %d, start box" % _n,
                   "beats_%d_from_point" % _n: "Pair %d, start, most at" % _n,
                   "beats_%d_to_box" % _n: "Pair %d, end box" % _n,
                   "beats_%d_to_point" % _n: "Pair %d, end, most at" % _n,
                   "beats_%d_gravity" % _n: "Pair %d, with gravity" % _n,
                   "beats_%d_gravity_ground" % _n: "Pair %d, gravity like the ground's" % _n,
                   "beats_%d_gravity_after_via" % _n: "Pair %d, falling from a pull point" % _n,
                   "beats_%d_fall_from" % _n: "Pair %d, falls from point (0 the last)" % _n,
                   "beats_%d_on_beat" % _n: "Pair %d, on the beat" % _n,
                   "beats_%d_via" % _n: "Pair %d, pull points" % _n,
                   "beats_%d_from_keys" % _n: "Pair %d, start box keyframes" % _n,
                   "beats_%d_to_keys" % _n: "Pair %d, end box keyframes" % _n})

RANGES.update({"living_lights_strength": (0, 3, 0.05), "living_lights_reach": (0, 1, 0.05),
               "living_lights_glow": (0, 3, 0.05), "living_lights_sensitivity": (0, 1, 0.05),
               "living_lights_fade": (0, 1, 0.05)})
LABELS.update({"living_lights": "The picture's lights come alive", "living_lights_on": "On",
               "living_lights_strength": "Strength", "living_lights_reach": "How much counts as light",
               "living_lights_glow": "Light spreads", "living_lights_cool": "Cool lights follow",
               "living_lights_warm": "Warm lights follow", "living_lights_sensitivity": "Sensitivity",
               "living_lights_fade": "Afterglow"})
RANGES.update({"spores_count": (10, 1500, 10), "spores_size": (0.2, 6, 0.05), "spores_opacity": (0, 1, 0.05),
               "spores_life": (1, 30, 0.5), "spores_rise": (0, 4, 0.05), "spores_drift": (0, 4, 0.05),
               "spores_push": (0, 4, 0.05), "spores_blur": (0, 100, 1)})
LABELS.update({"spores_count": "Spores", "spores_size": "Size", "spores_opacity": "Brightness",
               "spores_life": "Each lasts", "spores_rise": "Speed, rising", "spores_drift": "Sway",
               "spores_push": "Pushed by kicks", "spores_blur": "Blur on the background"})
RANGES.update({"fog_amount": (4, 80, 1), "fog_opacity": (0, 3, 0.05), "fog_fade_end": (0, 1, 0.05), "fog_travel": (3, 60, 0.5),
               "fog_behind_lights": (0, 1, 0.05), "fog_lights_soft": (0, 12, 0.1),
               "fog_turbulence": (0, 3, 0.05), "fog_soft": (0, 6, 0.1),
               "fog_lights_reach": (0, 1, 0.05)})
LABELS.update({"fog": "On", "fog_on": "Where", "spores_on": "On", "fog_amount": "Fine wisps", "fog_opacity": "Thickness",
               "fog_turbulence": "Turbulence", "fog_soft": "Softness", "fog_travel": "Trip time", "fog_fade_end": "Thins out over its end", "fog_color": "Colour", "fog_behind_lights": "Lights show through",
               "fog_lights_soft": "Lights, soft edge", "fog_lights_reach": "Lights, how much is kept clear"})

# The two paths' settings, the cover's named as the cover's
for _lead, _where in (("fog_", ""), ("fog_cover_", "Cover: ")):

    for _what, _name, _range in (("from_x", "start, to the right", (-1, 1, 0.001)),
                                 ("from_y", "start, down", (-1, 1, 0.001)),
                                 ("from_size", "width at the start", (0.3, 10, 0.01)),
                                 ("from_height", "height at the start", (0.1, 10, 0.01)),
                                 ("to_x", "end, to the right", (-1, 1, 0.001)), ("to_y", "end, down", (-1, 1, 0.001)),
                                 ("to_size", "width at the end", (0.3, 10, 0.01)),
                                 ("to_height", "height at the end", (0.1, 10, 0.01)),
                                 ("bend_x", "bend, to the right", (-1, 1, 0.001)),
                                 ("bend_y", "bend, down", (-1, 1, 0.001))):
        LABELS[_lead + _what] = (_where + _name) if _where else _name.capitalize()
        RANGES[_lead + _what] = _range

RANGES["beats_pairs"] = (1, 4, 1)
RANGES["beats_gravity_throw"] = (0, 3, 0.05)
RANGES["beats_via_random"] = (0, 1, 0.05)
RANGES.update({_dest: (0, 1, 0.05) for _dest in ("vignette", "vignette_size", "vignette_soft", "vignette_round")})
RANGES.update({_dest: (0, 1, 0.05) for _dest in ("rain", "rain_opacity", "rain_splashes", "lightning_bolts",
                                                 "lightning_x", "lightning_spread")})
RANGES.update({_dest: (0.3, 3, 0.05) for _dest in ("rain_speed", "rain_length", "rain_size")})
RANGES.update({_dest: (0, 1, 0.05) for _dest in ("rain_on_cover", "rain_on_title", "rain_on_artist", "rain_on_wave",
                                                 "rain_on_mask")})
RANGES.update({"scene_change_length": (0.05, 10, 0.05), "scene_camera": (0, 20, 0.5)})
RANGES.update({"camera_drift": (0, 3, 0.05), "camera_drift_speed": (0.1, 5, 0.1), "camera_zoom": (1, 4, 0.01),
               "camera_zoom_to": (1, 4, 0.01), "camera_x": (0, 1, 0.01), "camera_y": (0, 1, 0.01),
               "camera_push": (0, 3, 0.05), "camera_push_length": (0.5, 120, 0.5), "camera_punch": (0, 4, 0.05),
               "camera_shake": (0, 4, 0.05), "camera_sensitivity": (0, 1, 0.05)})
RANGES.update({"title_for": (0, 600, 0.5)})
SHOWN["title_stays"] = when([("full_picture", "on", None)])
SHOWN["title_for"] = when([("full_picture", "off", None)], [("title_stays", "off", None)])
RANGES.update({"wake": (0, 600, 0.1), "wake_start": (0, 600, 0.1), "wake_dark": (0, 1, 0.02),
               "wake_fade": (0.1, 30, 0.1), "wake_flare": (0, 3, 0.05)})
RANGES.update({"wake_%d_at" % _n: (0, 600, 0.1) for _n in mvg_drum.WAKE_PARTS})

# Times of the song: the page lets them go as far as the song that is open
# does, the range said here is for when none is
SONG_TIMES = {"title_for", "wake", "wake_start"} | {"wake_%d_at" % _n for _n in mvg_drum.WAKE_PARTS}
RANGES.update({"layer_%d" % _n: (0, 4, 0.05) for _n in mvg_drum.LAYER_KINDS})
RANGES["layers_sensitivity"] = (0, 1, 0.05)
RANGES.update({"strands": (0, 4, 0.05), "strands_length": (0.02, 2, 0.01), "strands_speed": (0.02, 4, 0.02),
               "strands_glow": (0, 3, 0.05), "strands_thick": (0.3, 5, 0.1), "strands_sensitivity": (0, 1, 0.05)})
RANGES.update({"echoes": (0, 3, 0.05), "echoes_sensitivity": (0, 1, 0.05), "echoes_copies": (1, 6, 1),
               "echoes_distance": (0.05, 4, 0.05), "echoes_life": (0.1, 5, 0.05), "echoes_grow": (-0.5, 2, 0.05),
               "echoes_angle": (-180, 180, 1)})
RANGES.update({"carvings": (0, 3, 0.05), "carvings_travel": (0, 10, 0.1), "carvings_rest": (0, 1, 0.02),
               "carvings_glow": (0, 4, 0.05), "carvings_sensitivity": (0, 1, 0.05)})
RANGES.update({"snow_front_cover": (0, 1, 0.05), "snow_front_player": (0, 1, 0.05), "snow": (0, 1, 0.05), "snow_speed": (0.3, 3, 0.05), "snow_size": (0.3, 3, 0.05),
               "snow_opacity": (0, 1, 0.05), "snow_wind": (-1, 1, 0.05), "snow_sway": (0, 3, 0.05),
               "snow_build": (5, 600, 5), "snow_wave_blur": (0, 60, 1), "snow_depth": (1, 60, 1), "snow_cover": (0, 1, 0.05),
               "snow_ground": (0.2, 0.98, 0.01)})
RANGES.update({"rain_splash_size": (0.3, 4, 0.05), "rain_splash_height": (0.3, 4, 0.05),
               "rain_splash_drops": (0.3, 3, 0.05), "rain_splash_brightness": (0, 3, 0.05), "rain_on_objects": (0, 1, 0.05), "rain_wave_blur": (0, 60, 1), "rain_angle": (-60, 60, 1), "rain_ground": (0.2, 0.98, 0.01), "lightning": (0, 30, 0.5),
               "lightning_strength": (0, 2, 0.05), "lightning_reach": (0.1, 1, 0.05)})
RANGES["beats_keys_loop_from"] = (0, 600, 0.01)
RANGES["beats_life_distance"] = (0, 1, 0.05)

# Notes in the place of lights, and the melody's
LABELS["beats_shape"] = "Lights or notes"
LABELS["beats_sway"] = "Notes sway"
LABELS["beats_from_mask_soft"] = "Soft edge of the shape"
RANGES["beats_from_mask_soft"] = (0, 100, 1)

for _dest in PAINTED_OVER:
    LABELS[_dest] = "All over the shape"


# What is heard in the whole song or in one of its stems
LABELS.update({"drums_from": "Kick, snare and hi-hat from", "notes_from": "Notes on the staff from",
               "beats_tune_from": "Melody for the beat lights from", "spectrum_from": "Spectrum from",
               "glow_from": "Glow and stars from"})
RANGES["beats_sway"] = (0, 1, 0.05)
RANGES["beats_tune_sensitivity"] = (0, 1, 0.05)
RANGES["beats_tune_brightness"] = (0, 3, 0.05)
RANGES["beats_tune_size"] = (0.1, 5, 0.05)

for _n in ("1", "2"):
    RANGES["beats_tune_chance_" + _n] = (0, 1, 0.05)

for _n in (2, 3, 4):
    LABELS["beats_%d_tune_from" % _n] = "Pair %d, melody from" % _n
    LABELS["beats_%d_shape" % _n] = "Pair %d, lights or notes" % _n

RANGES["beats_gravity_spread"] = (0, 360, 5)

# The beat lights' own settings for each kind of beat
for _kind in mvg_drum.LIGHT_KINDS:
    LABELS["beats_%s_sensitivity" % _kind] = "Sensitivity"
    LABELS["beats_snare_short"] = "Only short hits"
    LABELS["beats_%s_size" % _kind] = "Size"
    LABELS["beats_%s_brightness" % _kind] = "Brightness"

    for _n in ("1", "2"):
        LABELS["beats_%s_color_%s" % (_kind, _n)] = "Colour %s" % _n
        LABELS["beats_%s_chance_%s" % (_kind, _n)] = "Colour %s, chance" % _n

# Units after a number
UNITS = {
    "cover_fade": "s", "background_fade": "s", "background_blur": "px", "cover_shadow_size": "px", "cover_shadow_y": "px", "still_background": "s", "lyric_size": "px", "ahead": "ms", "lyrics_offset": "ms",
    "bpm": "BPM", "intro_length": "s", "fade_in": "s", "fade_out": "s", "time_size": "px", "time_x": "px", "time_y": "px", "ring_length": "px",
    "ring_rest": "px", "ring_offset": "px", "wave_height": "px", "drum": "rows", "wave_head_width": "px",
    "wave_head_height": "px", "vinyl_rpm": "rpm", "notes_travel": "s", "notes_early": "s", "stars_arc": "\u00b0", "beats_gravity_spread": "\u00b0", "glow_turn": "\u00b0", "stars_direction": "\u00b0", "words_every": "s", "bars_x": "px", "bars_y": "px", "title_x": "px", "title_y": "px", "artist_x": "px", "artist_y": "px",
    "scene_change_length": "s", "scene_camera": "s", "camera_drift": "x", "camera_drift_speed": "x", "camera_zoom": "x", "camera_zoom_to": "x", "camera_push": "x",
    "camera_push_length": "s", "camera_punch": "x", "camera_shake": "x",
    "title_for": "s", "wake": "s", "wake_start": "s", "wake_fade": "s", "wake_flare": "x", "wake_1_at": "s", "wake_2_at": "s",
    "wake_3_at": "s", "wake_4_at": "s",
    "strands": "x", "strands_glow": "x", "strands_thick": "x",
    "echoes": "x", "echoes_distance": "x", "echoes_life": "s", "echoes_angle": "\u00b0",
    "carvings": "x", "carvings_glow": "x", "carvings_travel": "s",
    "living_lights_strength": "x", "living_lights_glow": "x", "spores_size": "x", "spores_life": "s",
    "spores_rise": "x", "spores_drift": "x", "spores_push": "x", "fog_travel": "s",
    "beats_size": "x", "beats_kick_brightness": "x", "beats_snare_brightness": "x", "beats_hat_brightness": "x",
    "beats_kick_size": "x", "beats_snare_size": "x", "beats_hat_size": "x", "beats_life": "s", "beats_to_y": "px", "beats_y": "px", "beats_x": "px", "beats_random_x": "px",
    "beats_random_y": "px", "beats_random_to_x": "px", "beats_random_to_y": "px",
}

# Frame sizes offered, any other WxH can be typed
SIZES = ["1280x720", "1920x1080", "2560x1440", "3840x2160"]

# The cover's shapes to choose from in a list, each with what it is called
# there; any other width:height can be typed
SHAPES = [["auto", "auto: the picture's own"], ["1:1", "1:1 square"], ["4:5", "4:5 upright"], ["3:4", "3:4 upright"],
          ["9:16", "9:16 upright"], ["4:3", "4:3"], ["3:2", "3:2"], ["16:9", "16:9 wide"]]

# Starting points that come with the program
BUILTIN = {
    "Plain": {},
    "Ring and glow": {"glow": True, "spectrum": ["ring"]},
    "Wave with progress and time": {"spectrum": ["wave"], "wave_progress": 0.35, "time": ["elapsed", "remaining"]},
    "Full show": {"glow": True, "fx": ["stars"], "spectrum": ["ring", "wave"], "wave_progress": 0.35,
                  "time": ["elapsed", "remaining"], "ring_from": "center"},
}

# What Mureka's files in a song folder are
KNOWN = {
    "song.json": "Song details and timed lyrics",
    "lyrics.lrc": "Lyrics as LRC, for other players",
    "lyrics.txt": "The lyrics the video shows, yours to edit",
    mvg_song.MUREKA_VIDEO: "Moving cover",
    "mvg.json": "Settings remembered for this song",
    "snapshot.png": "A snapshot",
    "poster.jpg": "YouTube thumbnail",
    "chrome.log": "Log of a failed render",
}


def shown_when(dest):
    """When a setting is shown, None for always: its rule, and for what is
    about the cover that there is one."""

    rule = SHOWN.get(dest)

    if dest not in WITH_COVER:
        return rule

    return [alt + [["full_picture", "off", None]] for alt in rule or [[]]]


# Parts of a whole, 0 - 1, that the page shows as 0 - 100 %
PERCENT = set()


def make_schema():
    """mvg_drum.py's options as the page needs them: what kind of control,
    its choices, default, range, name, group and help."""

    grouped = {dest: name for name, _, dests in GROUPS for dest in dests}
    order = {dest: n for n, dest in enumerate(d for _, _, sets in GROUP_SETS for part in sets for d in part)}
    out = []

    for a in mvg_drum.build_parser()._actions:
        flags = [f for f in a.option_strings if f.startswith("--")]

        if a.dest in HIDDEN or not flags:
            continue

        # (what it is unless said with the full picture, where that is
        # another)
        item = {"dest": a.dest, "flag": flags[0], "help": " ".join((a.help or "").split()),
                "label": LABELS.get(a.dest, a.dest.replace("_", " ").capitalize()),
                "group": grouped.get(a.dest, "Advanced"), "perSong": a.dest in PER_SONG, "when": shown_when(a.dest),
                "part": PARTS.get(a.dest, ""), "unseen": a.dest in UNSEEN, "cut": a.dest in CUTS,
                "unit": UNITS.get(a.dest, ""), "percent": a.dest in PERCENT}

        if isinstance(a, argparse._StoreTrueAction):
            item.update(kind="bool", default=False, invert=a.dest in INVERTED)
        elif a.dest in MULTI:
            item.update(kind="multi", choices=MULTI[a.dest], default=list(a.default or []),
                        least=1 if a.dest in AT_LEAST_ONE else 0, names=CHOICE_NAMES.get(a.dest, {}))
        elif a.choices:
            item.update(kind="choice", choices=[str(c) for c in a.choices],
                        default="" if a.default is None else str(a.default), blank=BLANK.get(a.dest, "auto"),
                        names=CHOICE_NAMES.get(a.dest, {}))
        elif a.type in (int, float):
            lo, hi, step = RANGES.get(a.dest, (None, None, 1 if a.type is int else 0.1))

            # A switch with a value (--still-background [SECONDS]), a number
            # that may be left to the program, or a plain number
            if a.nargs == "?" and a.default is None:
                item.update(kind="switch", default=None, const=a.const)
            elif a.default is None or a.dest in AUTO_ZERO:
                item.update(kind="number", optional=True, default=None, blank=BLANK.get(a.dest, "auto"))
            else:
                item.update(kind="number", optional=False, default=a.default)

            item.update(min=lo, max=hi, step=step, whole=a.type is int, songTime=a.dest in SONG_TIMES)
        else:
            default = "auto" if a.dest == "cover_aspect" else (a.default or "")

            # A colour, or several numbers (a box, a point): as written
            if isinstance(default, list) and a.type is mvg_drum.colour:
                default = "#%02x%02x%02x" % tuple(default)
            elif isinstance(default, list):
                default = ",".join("%g" % v for v in default)

            item.update(kind="text", default=default, colour=a.type is mvg_drum.colour,
                        blank=BLANK.get(a.dest, ""))

            if a.dest == "size":
                item["options"] = SIZES
            elif a.dest == "cover_aspect":
                item["shapes"] = SHAPES

        # (what is the whole video's is not in a scene's look)
        item["sceneNot"] = a.dest in mvg_drum.SCENE_NOT or a.dest in PER_SONG

        if a.dest in mvg_drum.FULL_PICTURE:
            item["fullDefault"] = mvg_drum.FULL_PICTURE[a.dest]

        out.append(item)

    out.sort(key=lambda i: order.get(i["dest"], 1000))

    return out


# Choices shown by a name of their own where the option's word says too
# little to someone who has not read its help
HEARD_NAMES = {"drone": "Drone (120 - 400 Hz)", "bass": "Bass", "mids": "Mids", "highs": "Highs", "kick": "Kick",
               "snare": "Snare", "hat": "Hi-hat", "none": "Nothing, always lit"}
STEM_NAMES = {"drums": "Drums", "bass": "Bass", "vocals": "Vocals", "guitar": "Guitar", "piano": "Piano",
              "other": "The rest"}
FOLLOWED = {"stem-" + _stem: "%s stem" % _name if _stem != "other" else "The rest's stem"
            for _stem, _name in STEM_NAMES.items()}
HEARD_NAMES.update(FOLLOWED)
SOURCE_NAMES = dict({"mix": "The whole song"}, **{_stem: _name if _stem != "other" else "The rest"
                                                  for _stem, _name in STEM_NAMES.items()})
LIGHT_NAMES = {"kick": "Kick", "snare": "Snare", "hat": "Hi-hat", "tune": "Melody"}
LIGHT_SHAPES = {"lights": "Lights", "notes": "Music notes"}
CHOICE_NAMES = {"drums_from": SOURCE_NAMES, "notes_from": SOURCE_NAMES, "beats_tune_from": SOURCE_NAMES,
                "beats_2_tune_from": SOURCE_NAMES, "beats_3_tune_from": SOURCE_NAMES,
                "beats_4_tune_from": SOURCE_NAMES, "spectrum_from": SOURCE_NAMES, "glow_from": SOURCE_NAMES,
                "beats_kinds": LIGHT_NAMES, "beats_box_kinds": LIGHT_NAMES, "beats_2_kinds": LIGHT_NAMES,
                "beats_3_kinds": LIGHT_NAMES, "beats_4_kinds": LIGHT_NAMES, "beats_shape": LIGHT_SHAPES,
                "beats_2_shape": LIGHT_SHAPES, "beats_3_shape": LIGHT_SHAPES, "beats_4_shape": LIGHT_SHAPES,
                "scene_change": {"fade": "Fading in", "cut": "With a cut", "flash": "With a flash",
                                 "black": "Through black"},
                "echoes_follow": {"kick": "Kick", "snare": "Snare", "hat": "Hi-hat"},
                "echoes_sides": {"both": "Both sides", "back": "The left", "forward": "The right"},
                "carvings_follow": HEARD_NAMES, "strands_cool": HEARD_NAMES, "strands_warm": HEARD_NAMES,
                "strands_way": {"out": "Out from the middle", "in": "In from the sides", "forward": "Left to right",
                                "back": "Right to left"},
                "carvings_way": {"forward": "Left to right", "back": "Right to left", "out": "Out from the middle",
                                 "in": "In from the ends"},
                "carvings_lines": {"ridges": "The bright lines", "grooves": "The dark lines"},
                "glow_colors": {"one": "One", "cover": "Cover", "own": "Own"},
                "rain_splash_on": {"cover": "cover", "title": "title", "artist": "by-line", "wave": "wave",
                                   "mask": "painted places"},
                "snow_settle_on": {"cover": "cover", "title": "title", "artist": "by-line", "arm": "record arm",
                                   "ground": "ground", "mask": "painted places"},
                "snow_layer": {"behind": "Behind the cover", "front": "In front of the cover", "top": "Over everything"},
                "pulse_on": {"bass": "Bass", "kicks": "Kick drum"},
                "vignette_layer": {"background": "The background only", "picture": "All but the text",
                                   "all": "Everything"},
                "beats_layer": {"behind": "Behind the cover", "front": "In front of the cover",
                                "top": "Over everything"},
                "rain_layer": {"behind": "Behind the cover", "front": "In front of the cover",
                               "top": "Over everything"},
                "lightning_layer": {"behind": "The background", "front": "The cover too",
                                    "top": "Everything"},
                "lightning_on": {"random": "At random", "beats": "On loud drum hits"},
                "beats_fade": {"life": "All through its life", "end": "Only at its end"},
                "beats_keys_ease": {"smooth": "Smooth, through them", "ease": "Easing into and out of each",
                                     "straight": "Straight"},
                "beats_pace": {"depth": "As the depth", "even": "Even", "faster": "Faster and faster",
                               "ease": "Slow at both ends"},
                "panel": {"vinyl": "record", "visualizer": "spectrum"},
                "living_lights_cool": {"kick": "Kick", "snare": "Snare", "hat": "Hi-hat", "bass": "Bass",
                                       "none": "Nothing"},
                "living_lights_warm": {"kick": "Kick", "snare": "Snare", "hat": "Hi-hat", "bass": "Bass",
                                       "none": "Nothing"}}

# What the choice of leaving a choice open is called, where auto says too
# little
BLANK = {"camera_zoom_to": "same", "camera_push_at": "all awake at", "title_for": "whole song", "carvings_color_2": "same", "wake_start": "after the title"}

# The fog's width and height at its path's ends: times, the height as the
# width unless said
for _lead in ("fog_", "fog_cover_"):

    for _end in ("from", "to"):
        UNITS[_lead + _end + "_size"] = "x"
        UNITS[_lead + _end + "_height"] = "x"
        BLANK[_lead + _end + "_height"] = "same"

UNITS["fog_lights_soft"] = "x"
UNITS["beats_keys_loop_from"] = "s"
UNITS["fog_turbulence"] = "x"
UNITS["fog_soft"] = "x"
UNITS["spores_blur"] = "px"
UNITS["background_saturation"] = "x"
UNITS["stars_speed"] = "x"
UNITS["wave_blur"] = "px"
UNITS["intro_saturation"] = "x"
UNITS["wave_progress_blur"] = "px"
UNITS["bokeh_speed"] = "x"
BLANK["spores_blur"] = "same"
BLANK["wave_progress_blur"] = "same"
BLANK["wave_fill_opacity"] = "usual"
BLANK["intro_saturation"] = "same"
BLANK["intro_blur"] = "same"
UNITS.update({"snow_speed": "x", "snow_size": "x", "snow_sway": "x", "snow_build": "s", "snow_depth": "px",
              "snow_wave_blur": "px"})
UNITS.update({"rain_splash_size": "x", "rain_splash_height": "x", "rain_splash_drops": "x",
              "rain_splash_brightness": "x", "rain_wave_blur": "px", "rain_speed": "x", "rain_length": "x", "rain_size": "x", "rain_angle": "\u00b0",
              "lightning_strength": "x"})
UNITS.update({"bars_shadow_blur": "px", "bars_shadow_x": "px", "bars_shadow_y": "px", "bars_mirror_length": "x",
              "bars_mirror_tilt": "\u00b0"})
UNITS.update({"beats_tune_brightness": "x", "beats_tune_size": "x"})

# The shadow and the outline of the title and of the creator's name
for _text, _name in (("title", "Title"), ("artist", "Name")):
    LABELS.update({_text + "_shadow": _name + ", shadow", _text + "_shadow_size": _name + ", shadow's softness",
                   _text + "_shadow_x": _name + ", shadow to the right", _text + "_shadow_y": _name + ", shadow down",
                   _text + "_shadow_color": _name + ", shadow's colour", _text + "_outline": _name + ", outline",
                   _text + "_outline_color": _name + ", outline's colour"})
    RANGES.update({_text + "_shadow": (0, 1, 0.05), _text + "_shadow_size": (0, 80, 1),
                   _text + "_shadow_x": (-60, 60, 1), _text + "_shadow_y": (-60, 60, 1),
                   _text + "_outline": (0, 20, 0.5)})

    for _what in ("shadow_size", "shadow_x", "shadow_y", "outline"):
        UNITS[_text + "_" + _what] = "px"

    for _what in ("shadow_size", "shadow_x", "shadow_y", "shadow_color"):
        SHOWN[_text + "_" + _what] = when([(_text + "_shadow", "gt", 0)])

    SHOWN[_text + "_outline_color"] = when([(_text + "_outline", "gt", 0)])

UNITS.update({"title_scale": "x", "artist_scale": "x", "lyrics_scale": "x", "lyrics_width": "x", "lyrics_x": "px",
              "lyrics_y": "px"})
BLANK["intro_darken"] = "same"
UNITS["intro_blur"] = "px"
BLANK["intro_vibrance"] = "same"
BLANK["fog_lights_reach"] = "same"
BLANK.update({_dest: "same" for _dest in ("rain_on_cover", "rain_on_title", "rain_on_artist", "rain_on_wave",
                                          "rain_on_mask")})

# The cover's fog: as the background's, each left open the background's
for _set in FOG_LOOK:

    for _what in _set:
        _dest = "fog_cover_" + _what

        if "fog_" + _what in RANGES:
            RANGES[_dest] = RANGES["fog_" + _what]

        if "fog_" + _what in UNITS:
            UNITS[_dest] = UNITS["fog_" + _what]

        LABELS[_dest] = LABELS["fog_" + _what]
        BLANK[_dest] = "same"

# Each time stamp's options are named and ranged alike
for _part, _side, _what in mvg_drum.STAMPS:
    BLANK[_part + "_position"] = "shared"
    BLANK[_part + "_size"] = "same"
    LABELS.update({_part + "_position": "Row", _part + "_align": "On its row", _part + "_x": "To the right",
                   _part + "_y": "Down", _part + "_size": "Text size"})
    RANGES.update({_part + "_x": (-1900, 1900, 1), _part + "_y": (-1000, 1000, 1), _part + "_size": (12, 96, 1)})
    UNITS.update({_part + "_x": "px", _part + "_y": "px", _part + "_size": "px"})

# The layers' rows, alike for each
for _n, (_follow, _does) in mvg_drum.LAYER_KINDS.items():
    LABELS.update({"layer_%d" % _n: "Layer %d" % _n, "layer_%d_follow" % _n: "%d follows" % _n,
                   "layer_%d_does" % _n: "%d does" % _n, "layer_%d_color" % _n: "%d colour" % _n})
    UNITS["layer_%d" % _n] = "x"
    CHOICE_NAMES["layer_%d_follow" % _n] = HEARD_NAMES
    CHOICE_NAMES["layer_%d_does" % _n] = {"light": "Lights up", "sway": "Sways, as in water", "swell": "Swells",
                                          "sparks": "Throws sparks"}
    BLANK["layer_%d_color" % _n] = "the picture's"

# The things in the weather, alike for each; their parts of it in percent
LABELS["weather_objects"] = "How many objects"
LABELS["lightning_behind_objects"] = "Bolts behind them"
RANGES["weather_objects"] = (0, mvg_drum.WEATHER_THINGS, 1)

for _n in WEATHER_THINGS:
    _of, _rain, _snow = "weather_object_%d_" % _n, "rain_object_%d_" % _n, "snow_object_%d_" % _n
    CHOICE_NAMES[_of + "shape"] = {"auto": "Automatic", "cut": "Cut out by its colours", "painted": "As I paint it"}
    LABELS.update({_of + "shape": "%d: its shape" % _n, _of + "through": "%d: see-through" % _n, _rain + "front": "%d: rain in front" % _n,
                   _rain + "splashes": "%d: splashes on it" % _n, _rain + "where": "%d: splashes land" % _n,
                   _snow + "front": "%d: snow in front" % _n, _snow + "stays": "%d: snow stays" % _n,
                   _snow + "amount": "%d: how much stays" % _n})
    PERCENT |= {_of + "through", _rain + "front", _rain + "splashes", _snow + "front", _snow + "amount"}
    CHOICE_NAMES[_rain + "where"] = {"top": "On its top edges", "all": "All over it", "painted": "Where I paint it"}
    CHOICE_NAMES[_snow + "stays"] = {"none": "Nowhere", "top": "On its top edges", "all": "All over it",
                                     "painted": "Where I paint it"}

RANGES.update({_dest: (0, 1, 0.05) for _dest in PERCENT})
UNITS.update({_dest: "%" for _dest in PERCENT})

# How the beat lights grow as they are born
LABELS.update({"beats_grow": "Born as a dot", "beats_grow_from": "Size when born",
               "beats_from_mask_swell": "Grow past their size by", "beats_grow_time": "Growing takes",
               "beats_grow_jelly": "Jelly wobble after"})
PERCENT |= {"beats_grow_from", "beats_from_mask_swell", "beats_grow_jelly"}
RANGES.update({"beats_grow_from": (0.02, 1, 0.01), "beats_from_mask_swell": (0, 3, 0.05),
               "beats_grow_time": (0.05, 2, 0.05), "beats_grow_jelly": (0, 1, 0.05)})
UNITS.update({"beats_grow_from": "%", "beats_from_mask_swell": "%", "beats_grow_time": "s", "beats_grow_jelly": "%"})
CHOICE_NAMES["beats_grow"] = {"painted": "From behind a shape", "all": "All"}

SCHEMA = make_schema()

# Mureka's details of a song the page shows by name: the name, and the
# fields it may be in. Mureka's answers differ between songs and over time,
# so several names are tried and whatever is not named here is listed as it
# came (see Library.info)
INFO_STYLE = ("description", "prompt", "style_prompt", "style", "desc")
INFO_FACTS = (("Genres", ("genres",)), ("Moods", ("moods",)), ("Model", ("model",)), ("Voice", ("vocal_gender", "gender")),
              ("Tempo", ("bpm",)), ("Length", ("duration_milliseconds",)), ("Made", ("generate_at", "created_at")),
              ("Published on Mureka", ("publish_at",)), ("Remixing by others", ("allow_remix",)),
              ("Mureka's number", ("song_id", "id")))

# Words in a field's name that tell of where a song comes from
INFO_SOURCE = re.compile(r"remix|origin|source|parent|refer|ref_|cover_from|extend|control_type|generation_method")

# Fields that are of no use to read: links to files, the waveform
INFO_SKIP = re.compile(r"(^|\.)(lyrics|wave_list|rows|words)($|\.)|url$|(^|\.)(cover|mp3|flac|wav|profile_image)")


# What the beat lights had by default before 0.9.40, where their defaults
# changed (the boxes, two kinds lit with a colour each, larger, slower)
SETTINGS_GEN = 2
LIGHTS_BEFORE = {"beats_size": 1.0, "beats_life": 2.4, "beats_depth": 0.4}
BOXES_BEFORE = {"beats_from_box": "0.42,0.6,0.54,0.3", "beats_to_box": "0.78,0.36,0.12,0.12",
                "beats_to_point": "0.5,0.5", "beats_follow": 0.0}


def as_before(settings):
    """Settings kept before the beat lights' defaults changed, with what
    they left to the defaults of then written out, so a song, a preset or
    a template of then still gives the video it gave. Only where it has
    beat lights: one without gets the new defaults when they are turned
    on."""

    out = dict(settings or {})
    boxes = bool(out.pop("beats_boxes", False))

    if not (out.get("beats") or "notes" in (out.get("panel") or "")):
        return out

    for key, value in LIGHTS_BEFORE.items():
        out.setdefault(key, value)

    if "beats_leave_out" not in out:
        out.setdefault("beats_kinds", list(MULTI["beats_kinds"]))

    if boxes:

        for key, value in BOXES_BEFORE.items():
            out.setdefault(key, value)
    else:
        out.setdefault("beats_no_boxes", True)

    # No colour of its own for a kind then, and half of its lights for one
    # that was set
    for kind in ("kick", "snare", "hat"):

        if out.get("beats_%s_color_1" % kind):
            out.setdefault("beats_%s_chance_1" % kind, 0.5)
        elif (kind, "1") in mvg_drum.BEATS_COLOURS:
            out["beats_%s_color_1" % kind] = "auto"

    return out


def song_state(path):
    """What is remembered for a song (its mvg.json), settings of before
    the lights' defaults changed made into what they meant then."""

    saved = read_json(os.path.join(path, "mvg.json"), {})

    if not isinstance(saved, dict):
        return {}

    if saved and saved.get("gen", 1) < SETTINGS_GEN:
        saved["settings"] = as_before(saved.get("settings"))

    return saved


def keep_state(path, saved):
    """Write what is remembered for a song, marked as of now: its settings
    mean what they say with the defaults of now."""

    saved["gen"] = SETTINGS_GEN
    write_json(os.path.join(path, "mvg.json"), saved)


def update_kept():
    """Once, when the program is first run after the lights' defaults
    changed: the kept presets, templates and last settings made into what
    they meant before (the songs' own are, each when it is read)."""

    mark = os.path.join(CONFIG, "generation")

    try:

        with open(mark, encoding="utf-8") as fh:
            gen = int(fh.read().strip() or 1)
    except (OSError, ValueError):
        gen = 1

    if gen >= SETTINGS_GEN:
        return

    presets = read_json(os.path.join(CONFIG, "presets.json"), None)

    if isinstance(presets, dict):
        write_json(os.path.join(CONFIG, "presets.json"),
                   {name: as_before(kept) if isinstance(kept, dict) else kept for name, kept in presets.items()})

    last = read_json(os.path.join(CONFIG, "last.json"), None)

    if isinstance(last, dict):
        write_json(os.path.join(CONFIG, "last.json"), as_before(last))

    kept = read_json(TEMPLATES, None)

    if isinstance(kept, dict):

        for template in kept.values():

            if isinstance(template, dict) and isinstance(template.get("video"), dict):
                template["video"] = as_before(template["video"])

        write_json(TEMPLATES, kept)

    os.makedirs(CONFIG, exist_ok=True)

    with open(mark, "w", encoding="utf-8") as fh:
        fh.write("%d\n" % SETTINGS_GEN)


def video_presets():
    """The kept video presets, name: settings. Read through clean_settings,
    so a setting that has changed its name or its meaning since a preset
    was kept comes to the page as it is now, and shows there as it will
    be used."""

    kept = read_json(os.path.join(CONFIG, "presets.json"), {})

    if not isinstance(kept, dict):
        return {}

    return {name: clean_settings(settings, True) for name, settings in kept.items() if isinstance(settings, dict)}


def default_of(item, settings):
    """What a setting is unless said, as the settings around it are."""

    return item["fullDefault"] if "fullDefault" in item and settings.get("full_picture") else item["default"]


def clean_settings(settings, preset=False):
    """Only settings the schema knows, of the right kind and not at their
    default; for a preset also none that belong to one song."""

    out = {}
    settings = {mvg_drum.option_now(dest): value for dest, value in (settings or {}).items()}

    # Random spread, the one setting the beat lights' two random starts
    # took over from: kept settings with it become those two
    if isinstance(settings.get("beats_spread"), (int, float)):
        spread = max(0.0, min(1.0, settings["beats_spread"]))
        settings.setdefault("beats_random_x", round(288 * spread))
        settings.setdefault("beats_random_y", round(466 * spread))

    # Where the snow falls, one layer for all the flakes before it was parts
    # of them in front of the cover and of the record player
    layer = settings.pop("snow_layer", None)

    if layer in ("behind", "top"):
        settings.setdefault("snow_front_cover", 0.0 if layer == "behind" else 1.0)
        settings.setdefault("snow_front_player", 1.0 if layer == "top" else 0.0)

    # The fog, one of the moving backgrounds before it was weather with a
    # switch of its own: on where it was one
    fx = settings.get("fx")

    if isinstance(fx, list) and "fog" in fx:
        settings["fx"] = [kind for kind in fx if kind != "fog"]
        settings["fog"] = True

        if not settings["fx"]:
            del settings["fx"]

    # Splashes on the wave, a setting of its own before the wave was one of
    # the things the rain splashes on: it becomes that
    wave = settings.pop("rain_wave_splashes", None)

    if isinstance(wave, (int, float)) and not isinstance(wave, bool) and wave > 0:
        on = settings.get("rain_splash_on")
        on = [kind for kind in on if isinstance(kind, str)] if isinstance(on, list) else []
        settings["rain_splash_on"] = on + ([] if "wave" in on else ["wave"])
        settings.setdefault("rain_on_wave", round(max(0.0, min(1.0, wave)), 3))

    # Speed, the one for all the moving backgrounds together: each has its
    # own now. Kept settings with it become those, each as fast as it was
    # (the fog's by its trip time, the spores' by how fast they rise; how
    # fast the fog churns in itself went by it too, and is as unless said)
    together = settings.pop("fx_speed", None)

    if isinstance(together, (int, float)) and not isinstance(together, bool) and together > 0 and together != 1:

        for dest, usual, least, most in (("stars_speed", 1.0, 0.1, 3.0), ("bokeh_speed", 1.0, 0.1, 3.0),
                                         ("spores_rise", 1.0, 0.0, 4.0)):
            own = settings.get(dest)
            own = own if isinstance(own, (int, float)) and not isinstance(own, bool) else usual
            settings[dest] = round(max(least, min(most, own * together)), 3)

        trip = settings.get("fog_travel")
        trip = trip if isinstance(trip, (int, float)) and not isinstance(trip, bool) else 14.0
        settings["fog_travel"] = round(max(3.0, min(60.0, trip / together)), 2)

    # The dark area behind the title, from before there were boxes: a box
    # that follows the title, put with the others
    shade = {dest: settings.pop(dest) for dest in TITLE_SHADE if dest in settings}

    if isinstance(shade.get("title_shade"), (int, float)) and shade["title_shade"] > 0:

        try:
            boxes = json.loads(settings.get("boxes") or "[]")
        except ValueError:
            boxes = []

        fade = shade.get("title_shade_fade") or []
        boxes = boxes if isinstance(boxes, list) else []
        boxes.append({"follow": "title", "dark": shade["title_shade"], "soft": shade.get("title_shade_soft", 0.6),
                      "w": shade.get("title_shade_width", 1), "h": shade.get("title_shade_height", 1),
                      "x": shade.get("title_shade_x", 0), "y": shade.get("title_shade_y", 0), "round": -1,
                      "fade": fade.split(",") if isinstance(fade, str) else list(fade),
                      "fade_length": shade.get("title_shade_fade_length", 0.5)})
        settings["boxes"] = json.dumps(boxes)

    # Leave out, the beat lights' kinds without a light: now Lights for,
    # the kinds with one. Kept settings are turned round
    left_out = settings.pop("beats_leave_out", None)

    if isinstance(left_out, str):
        left_out = left_out.split(",")

    if isinstance(left_out, list) and "beats_kinds" not in settings:
        settings["beats_kinds"] = [k for k in MULTI["beats_kinds"] if k not in left_out]

    for item in SCHEMA:
        dest = item["dest"]
        value = settings.get(dest)

        if value is None or (preset and item["perSong"]):
            continue

        if item["kind"] == "bool":
            value = bool(value)
        elif item["kind"] == "multi":

            # One word, from when the option took a single choice, and
            # remaining under the name it had then
            if isinstance(value, str):
                value = value.replace("both", "elapsed,left").split(",")

            if dest == "time" and isinstance(value, list):
                value = ["remaining" if v == "left" else v for v in value]

            # What was one of several words before it was any of them: the
            # moving background (none: none of them) and what is there
            # instead of lyrics (auto: the record, which is what it is
            # unless said; lyrics and nothing: none of them)
            if dest == "panel" and value == ["auto"]:
                continue

            # Mixed, the stars' fourth shape of before: all three of them
            if dest == "stars_shape" and isinstance(value, list) and "mixed" in value:
                value = list(item["choices"])

            value = [c for c in item["choices"] if isinstance(value, list) and c in value]
        elif item["kind"] == "choice":
            value = str(value) if str(value) in item["choices"] else default_of(item, settings)
        elif item["kind"] in ("number", "switch"):

            try:
                value = int(float(value)) if item["whole"] else round(float(value), 4)
            except (TypeError, ValueError):
                continue
        else:
            value = str(value).strip()

        # A preset is for any song: its scenes are where the music has them
        if preset and dest == "scenes" and value:
            value = "auto"

        if value != default_of(item, settings) and value != "":
            out[dest] = value

    return out


def setting_args(settings, scale=1.0):
    """Settings as mvg_drum.py arguments. scale: a preview is rendered
    smaller, sizes given in px of the frame shrink with it."""

    args = []

    for item in SCHEMA:
        dest = item["dest"]

        if dest not in settings or dest == "size":
            continue

        value = settings[dest]

        if item["kind"] == "bool":
            args.append(item["flag"])
        elif item["kind"] == "multi":
            args.append("%s=%s" % (item["flag"], ",".join(value)))
        else:

            if dest == "lyric_size" and scale != 1.0:
                value = max(8, round(value * scale))

            args.append("%s=%s" % (item["flag"], value))

    return args


def frame_size(settings):
    """Width and height of the video's frame."""

    m = re.fullmatch(r"(\d{2,5})x(\d{2,5})", str(settings.get("size") or "1920x1080"))

    return (int(m.group(1)), int(m.group(2))) if m else (1920, 1080)


def read_json(path, default):
    """A JSON file's content, the default when it is not there or broken."""

    try:

        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    """Write JSON through a temporary file, so a crash never leaves half."""

    os.makedirs(os.path.dirname(path), exist_ok=True)

    with open(path + ".part", "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

    os.replace(path + ".part", path)


# ---------------------------------------------------------------- avatars

def avatars():
    """The pictures of one's own for the creator's picture, and which
    creator gets which."""

    pictures = []

    if os.path.isdir(mvg_drum.AVATARS):

        for name in sorted(os.listdir(mvg_drum.AVATARS)):
            path = os.path.join(mvg_drum.AVATARS, name)

            if os.path.isfile(path) and not name.startswith(".") and name.lower().endswith(PICTURES):
                pictures.append({"name": name, "size": os.path.getsize(path), "at": os.path.getmtime(path)})

    rules = read_json(mvg_drum.AVATAR_RULES, {})
    rules = {k: v for k, v in rules.items() if isinstance(v, str) and any(p["name"] == v for p in pictures)}

    return {"pictures": pictures, "rules": rules}


def clean_avatar(value):
    """A song's choice of creator's picture: "", "mureka" or a picture of
    one's own by name."""

    value = os.path.basename(str(value or ""))

    if value in ("", "mureka"):
        return value

    return value if os.path.isfile(os.path.join(mvg_drum.AVATARS, value)) else ""


def pinned_avatar(folder, choice):
    """A song's choice made fixed: "" (by the creator's rule) becomes the
    picture the rule gives now, or Mureka's. Kept once a video or a
    thumbnail is made, so a rule set later for the creator, in another
    song, does not change a song already made."""

    choice = clean_avatar(choice)

    if choice:
        return choice

    own = mvg_drum.own_avatar(mvg_drum.song_info(os.path.join(folder, "song.json"))[1])

    return os.path.basename(own) if own else "mureka"


def avatar_file(folder, choice):
    """The picture a song's choice means, for --avatar; nothing when the
    renderer's own order decides (the creator's rule, then Mureka's)."""

    choice = clean_avatar(choice)

    if choice == "mureka":
        return mvg_drum.first_file(folder, "avatar")

    return os.path.join(mvg_drum.AVATARS, choice) if choice else ""


def add_avatar(name, read, size):
    """A picture of one's own into the avatar folder, under a name of its
    own. Only what ffprobe reads as a picture stays."""

    stem, ext = os.path.splitext(os.path.basename(name.replace("\\", "/")))
    ext = ext.lower().replace(".jpeg", ".jpg")

    if ext not in PICTURES:
        raise Fault("A picture is %s" % " ".join(PICTURES))

    if not 0 < size <= 30 * 1024 * 1024:
        raise Fault("A picture of up to 30 MB")

    os.makedirs(mvg_drum.AVATARS, exist_ok=True)
    stem = mvg_song.safe_name(stem) or "picture"
    path = os.path.join(mvg_drum.AVATARS, stem + ext)
    n = 2

    while os.path.exists(path):
        path = os.path.join(mvg_drum.AVATARS, "%s-%d%s" % (stem, n, ext))
        n += 1

    left = size

    with open(path + ".part", "wb") as fh:

        while left > 0:
            chunk = read(min(left, 1024 * 1024))

            if not chunk:
                break

            fh.write(chunk)
            left -= len(chunk)

    try:

        if left:
            raise Fault("The upload was cut short")

        # media_info ends the program on a file without a picture: here
        # that only means this file is refused
        try:
            info = mvg_drum.media_info(path + ".part")
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError, SystemExit):
            info = None

        if not info:
            raise Fault("%s is no picture that can be read" % os.path.basename(name))
    except Fault:
        os.remove(path + ".part")
        raise

    os.replace(path + ".part", path)

    return os.path.basename(path)


def remove_avatar(name):
    """A picture of one's own deleted, and the rules that named it."""

    name = clean_avatar(name)

    if name in ("", "mureka"):
        raise Fault("No such picture", 404)

    os.remove(os.path.join(mvg_drum.AVATARS, name))
    rules = read_json(mvg_drum.AVATAR_RULES, {})
    write_json(mvg_drum.AVATAR_RULES, {k: v for k, v in rules.items() if v != name})


def set_avatar_rule(creator, name):
    """The picture every song by a creator gets, or none (back to
    Mureka's)."""

    creator = " ".join(creator.split())[:100]
    name = clean_avatar(name)

    if not creator:
        raise Fault("Which creator?")

    rules = read_json(mvg_drum.AVATAR_RULES, {})

    if name and name != "mureka":
        rules[creator] = name
    else:
        rules.pop(creator, None)

    write_json(mvg_drum.AVATAR_RULES, rules)


# A thumbnail's settings as the page keeps them, with their defaults
POSTER = {"layout": "full", "style": "bold", "text": "", "line": "", "caps": False, "color": "", "font": "",
          "picture": "", "at": 0.0, "x": 0.5, "y": 0.5, "zoom": 1.0, "dim": 0.45, "textPosition": "top", "align": "auto",
          "artist": True, "avatar": True, "arch": 0.0, "lines": 0, "rows": 0, "textScale": 1.0, "textX": 0.0, "textY": 0.0,
          "artistPosition": "below", "artistSize": 0.0, "artistX": 0.0, "artistY": 0.0, "avatarSize": 122.0,
          "avatarPosition": "auto", "ringStyle": "glow", "ringColor": "", "ringWidth": 5.0, "light": 315.0,
          "artistName": "", "artistFont": "", "avatarZoom": 1.0, "avatarX": 0.0, "avatarY": 0.0,
          "avatarRight": 0.0, "avatarDown": 0.0, "coverRight": 0.0, "coverDown": 0.0, "coverSize": 0.76,
          "avatarMirror": False, "avatarBack": "", "ringLight": 0.7, "coverShadow": 0.6, "coverShadowSize": 30.0,
          "coverShadowDistance": 10.0, "fillColor": "", "edgeColor": "", "titleLight": 0.0,
          "avatarPick": "", "coverRadius": 10.0, "artistWeight": 700, "artistCaps": False, "artistColor": "",
          "artistShadow": 0.85, "artistShadowColor": "", "artistShadowSize": 0.0, "artistShadowDistance": 0.0}


# What each of the thumbnail's settings does, for the page to show when it
# is pointed at: the help of mvg_poster.py's option of the same name, or of
# the option the setting is made from where the names differ
POSTER_OPTION = {"artistName": "artist", "picture": "cover"}
POSTER_SAYS = {"artist": "the 'by' line with the creator's name, as Place has it",
               "avatar": "the creator's round picture, in the corner Corner has",
               "fillColor": "the letters' own colour where the look has one: neon's tube core, glow's and clean's "
                            "letters; bold's letters are the words' colour"}


def poster_help():
    """Each thumbnail setting's help, by its key."""

    helps = {a.dest: " ".join((a.help or "").split()).replace("%%", "%")
             for a in mvg_poster.build_parser()._actions}
    out = {}

    for key in POSTER:
        dest = POSTER_OPTION.get(key) or re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), key)

        says = POSTER_SAYS.get(key) or helps.get(dest)

        if says:
            out[key] = says[0].upper() + says[1:]

    return out


def clean_poster(given, folder):
    """A thumbnail's settings, each of the right kind and in its range; a
    picture only when it is a file in the song's folder."""

    given = given if isinstance(given, dict) else {}
    out = dict(POSTER)

    def number(key, lo, hi):
        try:
            out[key] = round(max(lo, min(hi, float(given.get(key, out[key])))), 3)
        except (TypeError, ValueError):
            pass

    for key, choices in (("layout", mvg_poster.LAYOUTS), ("style", mvg_poster.STYLES),
                         ("textPosition", ("top", "bottom")), ("align", ("auto", "left", "center", "right")), ("artistPosition", mvg_poster.BYLINE),
                         ("avatarPosition", mvg_poster.CORNERS), ("ringStyle", mvg_poster.RINGS)):

        if given.get(key) in choices:
            out[key] = given[key]

    for key, most in (("text", 80), ("line", 60), ("font", 80), ("artistName", 60), ("artistFont", 80)):
        out[key] = " ".join(str(given.get(key) or "").split())[:most]

    for key in ("caps", "artist", "avatar", "avatarMirror", "artistCaps"):

        if key in given:
            out[key] = bool(given[key])

    for key in ("color", "fillColor", "edgeColor", "ringColor", "avatarBack", "artistColor", "artistShadowColor"):

        if re.fullmatch(r"#[0-9a-fA-F]{6}", str(given.get(key) or "")):
            out[key] = given[key].lower()

    # The thumbnail's own creator's picture: "" the video's, else as a
    # song's choice is
    out["avatarPick"] = clean_avatar(given.get("avatarPick"))
    picture = os.path.basename(str(given.get("picture") or ""))

    if picture and os.path.isfile(os.path.join(folder, picture)):
        out["picture"] = picture

    number("at", 0, 36000)
    number("x", 0, 1)
    number("y", 0, 1)
    number("zoom", 1, 3)
    number("dim", 0, 1)
    number("arch", -1, 1)
    number("lines", 0, 4)
    number("rows", 0, 4)
    number("textScale", 0.3, 2)
    number("coverSize", 0.2, 1.2)
    number("textX", -1280, 1280)
    number("textY", -720, 720)
    number("artistSize", 0, 120)
    number("artistX", -1280, 1280)
    number("artistY", -720, 720)
    number("avatarSize", 30, 400)
    number("avatarRight", -1280, 1280)
    number("avatarDown", -720, 720)
    number("coverRight", -1280, 1280)
    number("coverDown", -720, 720)
    number("ringWidth", 0, 40)
    number("light", 0, 359)
    number("avatarZoom", 0.4, 3)
    number("avatarX", -100, 100)
    number("avatarY", -100, 100)
    number("ringLight", 0, 1)
    number("coverShadow", 0, 1)
    number("coverRadius", 0, 280)
    number("titleLight", 0, 1)
    number("artistWeight", 100, 900)
    number("artistShadow", 0, 1)
    number("artistShadowSize", 0, 120)
    number("artistShadowDistance", 0, 120)
    out["artistWeight"] = int(round(out["artistWeight"] / 100.0)) * 100
    number("coverShadowSize", 0, 200)
    number("coverShadowDistance", 0, 200)
    out["lines"] = int(out["lines"])
    out["rows"] = int(out["rows"])

    return out


# ---------------------------------------------------------------- templates

# A template is a song's look kept under a name, to give to other songs:
# its video settings, its thumbnail's look, its creator's pictures, any of
# them. What belongs to one song stays with it: for the video the settings
# a preset leaves out too, for the thumbnail its words and its picture
TEMPLATES = os.path.join(CONFIG, "templates.json")
TEMPLATE_PARTS = ("video", "thumbnail", "pictures")
POSTER_PER_SONG = ("text", "line", "picture", "at", "x", "y", "zoom")


# Presets of the thumbnail's look, by name: its settings without what
# belongs to one song (its words, its picture and the part of it shown, its
# own creator's picture)
POSTER_PRESETS = os.path.join(CONFIG, "poster-presets.json")


def poster_presets():
    """The thumbnail presets kept, by name."""

    found = read_json(POSTER_PRESETS, {})

    return {name: p for name, p in found.items() if isinstance(p, dict)}


def poster_look(poster):
    """A thumbnail's settings without what belongs to its song."""

    return {k: v for k, v in clean_poster(poster, "").items() if k not in POSTER_PER_SONG and k != "avatarPick"}


def clean_template(body):
    """A template from the page: the parts asked for, of the song's state."""

    parts = [p for p in body.get("parts") or [] if p in TEMPLATE_PARTS]
    out = {"made": time.time()}

    if "video" in parts:
        out["video"] = clean_settings(body.get("settings"), True)

    poster = clean_poster(body.get("poster"), "")

    if "thumbnail" in parts:
        out["thumbnail"] = poster_look(poster)

    if "pictures" in parts:
        out["pictures"] = {"avatar": clean_avatar(body.get("avatar")), "avatarPick": poster["avatarPick"]}

    if len(out) == 1:
        raise Fault("Choose at least one part for the template")

    return out


def templates():
    """The templates kept, by name; parts no longer known left out."""

    found = read_json(TEMPLATES, {})

    return {name: t for name, t in found.items() if isinstance(t, dict) and any(p in t for p in TEMPLATE_PARTS)}


def poster_command(folder, poster, badge="", layouts=None):
    """The mvg_poster.py command for a song's thumbnail settings."""

    cmd = [sys.executable, os.path.join(HERE, "mvg_poster.py"), folder,
           "--layout=" + ",".join(layouts or [poster["layout"]]), "--style=" + poster["style"],
           "--dim=%g" % poster["dim"], "--x=%g" % poster["x"], "--y=%g" % poster["y"], "--zoom=%g" % poster["zoom"],
           "--text-position=" + poster["textPosition"], "--align=" + poster["align"], "--arch=%g" % poster["arch"],
           "--text-scale=%g" % poster["textScale"], "--text-x=%g" % poster["textX"], "--text-y=%g" % poster["textY"],
           "--artist-position=" + poster["artistPosition"], "--artist-size=%g" % poster["artistSize"],
           "--artist-x=%g" % poster["artistX"], "--artist-y=%g" % poster["artistY"],
           "--avatar-size=%g" % poster["avatarSize"], "--avatar-position=" + poster["avatarPosition"],
           "--ring-style=" + poster["ringStyle"], "--ring-width=%g" % poster["ringWidth"],
           "--light=%g" % poster["light"]]

    if poster["lines"]:
        cmd.append("--lines=%d" % poster["lines"])

    if poster["rows"]:
        cmd.append("--rows=%d" % poster["rows"])

    if poster["ringColor"]:
        cmd.append("--ring-color=" + poster["ringColor"])

    cmd += ["--avatar-zoom=%g" % poster["avatarZoom"], "--avatar-x=%g" % poster["avatarX"],
            "--avatar-y=%g" % poster["avatarY"], "--ring-light=%g" % poster["ringLight"],
            "--title-light=%g" % poster["titleLight"],
            "--avatar-right=%g" % poster["avatarRight"], "--avatar-down=%g" % poster["avatarDown"],
            "--cover-right=%g" % poster["coverRight"], "--cover-down=%g" % poster["coverDown"],
            "--cover-size=%g" % poster["coverSize"],
            "--cover-radius=%g" % poster["coverRadius"], "--cover-shadow=%g" % poster["coverShadow"], "--cover-shadow-size=%g" % poster["coverShadowSize"],
            "--cover-shadow-distance=%g" % poster["coverShadowDistance"]]

    for key, flag in (("artistName", "--artist="), ("artistFont", "--artist-font="), ("avatarBack", "--avatar-back=")):

        if poster[key]:
            cmd.append(flag + poster[key])

    if poster["avatarMirror"]:
        cmd.append("--avatar-mirror")

    if poster["text"]:
        cmd.append("--text=" + poster["text"])

    if poster["line"]:
        cmd.append("--line=" + poster["line"])

    if poster["font"]:
        cmd.append("--font=" + poster["font"])

    cmd += ["--artist-weight=%d" % poster["artistWeight"], "--artist-shadow=%g" % poster["artistShadow"],
            "--artist-shadow-size=%g" % poster["artistShadowSize"],
            "--artist-shadow-distance=%g" % poster["artistShadowDistance"]]

    if poster["artistCaps"]:
        cmd.append("--artist-caps")

    for key, flag in (("color", "--color="), ("fillColor", "--fill-color="), ("edgeColor", "--edge-color="),
                      ("artistColor", "--artist-color="), ("artistShadowColor", "--artist-shadow-color=")):

        if poster[key]:
            cmd.append(flag + poster[key])

    if poster["picture"]:
        cmd += ["--cover=" + os.path.join(folder, poster["picture"]), "--at=%g" % poster["at"]]

    for key, flag in (("caps", "--caps"), ("artist", "--no-artist"), ("avatar", "--no-avatar")):

        if poster[key] == (key == "caps"):
            cmd.append(flag)

    if badge:
        cmd.append("--badge=" + badge)

    return cmd


# The font files the page may load, by their number in the last list;
# only these are served, nothing else of the disk
FONTS = {"list": [], "files": [], "version": 0}

# Font files of one's own go where fontconfig looks for a user's fonts, so
# every program finds them by name, the video's lyrics and the thumbnail
OWN_FONTS = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "fonts", "mvg")

# What a browser can load as a web font; Type 1 and collections it cannot
WEB_FONTS = (".ttf", ".otf", ".woff", ".woff2")


# The typefaces marked as favourites, by family name; kept when a font is
# gone, so it is a favourite again once it is back
FAVOURITE_FONTS = os.path.join(CONFIG, "fonts.json")

# Two stars clicked at once are two requests: one at a time reads and writes
FAVOURITE_LOCK = threading.Lock()


def favourite_fonts():
    """The favourite typefaces' names, in the order they were marked."""

    names = read_json(FAVOURITE_FONTS, {}).get("favourites")

    return [n for n in names if isinstance(n, str)] if isinstance(names, list) else []


def favourite_font(name, on):
    """Mark a typeface as a favourite, or no longer."""

    name = " ".join(str(name or "").split())[:120]

    if not name:
        raise Fault("Which typeface?")

    with FAVOURITE_LOCK:
        names = [n for n in favourite_fonts() if n != name]

        if on:
            names.append(name)

        write_json(FAVOURITE_FONTS, {"favourites": names})

    return names


def fonts(fresh=False):
    """The installed font families from fontconfig, read once: each with
    its styles, whether it has heavy weights, a condensed width, Thai, and
    the files to show a sample in, at its regular and its heaviest."""

    if FONTS["list"] and not fresh:
        return FONTS["list"]

    form = "%{family[0]}\t%{style[0]}\t%{weight}\t%{width}\t%{slant}\t%{spacing}\t%{lang}\t%{file}\n"

    try:
        out = subprocess.run(["fc-list", "--format", form], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""

    families = {}

    for row in out.splitlines():
        cols = row.split("\t")

        if len(cols) != 8 or not cols[0].strip():
            continue

        name, style, weight, width, slant, spacing, langs, path = cols

        def num(text, default):
            try:
                return float(text.split()[0].strip("[]"))
            except (ValueError, IndexError):
                return default

        fam = families.setdefault(name.strip(), {"name": name.strip(), "styles": [], "thai": False, "mono": False,
                                                 "yours": False})
        fam["styles"].append({"style": style.strip(), "weight": num(weight, 80), "width": num(width, 100),
                              "italic": num(slant, 0) > 0, "path": path})
        fam["thai"] = fam["thai"] or "th" in langs.split("|")
        fam["mono"] = fam["mono"] or num(spacing, 0) >= 100
        fam["yours"] = fam["yours"] or path.startswith(OWN_FONTS + os.sep)

    files = []
    out = []

    def file_id(style):
        """A style's file as a number the page can ask for, when a browser
        can load it."""

        if not style or not style["path"].lower().endswith(WEB_FONTS):
            return -1

        files.append(style["path"])

        return len(files) - 1

    for fam in sorted(families.values(), key=lambda f: f["name"].lower()):
        upright = [s for s in fam["styles"] if not s["italic"]] or fam["styles"]
        heaviest = max(upright, key=lambda s: (s["weight"], -abs(s["width"] - 100)))
        regular = min(upright, key=lambda s: (abs(s["weight"] - 80), abs(s["width"] - 100)))
        names = sorted({s["style"] for s in fam["styles"]}, key=lambda n: (n.lower() != "regular", n))

        # fontconfig's weights: 80 regular, 200 bold, 205 extra bold, 210
        # black; widths below 100 are condensed
        # A family of one upright style is most often display type made
        # for headlines, like Anton, whatever weight its file gives
        out.append({"name": fam["name"], "styles": names, "count": len(names), "heaviest": heaviest["style"],
                    "heavy": heaviest["weight"] >= 205, "condensed": any(s["width"] < 100 for s in fam["styles"]),
                    "display": len({s["style"] for s in upright}) == 1 and not fam["mono"],
                    "thai": fam["thai"], "mono": fam["mono"], "yours": fam["yours"],
                    "regularFile": file_id(regular), "heavyFile": file_id(heaviest)})

    # The numbers change with each reading: the version keeps a browser
    # from showing a file it kept under the same number before
    FONTS["list"] = out
    FONTS["files"] = files
    FONTS["version"] = int(time.time() * 1000)

    return out


def add_font(name, read, size):
    """A font file of one's own into the user's font folder, made known to
    fontconfig at once. Returns the family names it brought."""

    stem, ext = os.path.splitext(os.path.basename(name.replace("\\", "/")))
    ext = ext.lower()

    if ext not in (".ttf", ".otf"):
        raise Fault("A font is a .ttf or .otf file")

    if not 0 < size <= 40 * 1024 * 1024:
        raise Fault("A font file of up to 40 MB")

    os.makedirs(OWN_FONTS, exist_ok=True)
    path = os.path.join(OWN_FONTS, (mvg_song.safe_name(stem) or "font") + ext)
    left = size

    with open(path + ".part", "wb") as fh:

        while left > 0:
            chunk = read(min(left, 1024 * 1024))

            if not chunk:
                break

            fh.write(chunk)
            left -= len(chunk)

    if left:
        os.remove(path + ".part")
        raise Fault("The upload was cut short")

    # Only what fontconfig reads as a font stays
    found = subprocess.run(["fc-scan", "--format", "%{family[0]}\n", path + ".part"], capture_output=True,
                           text=True).stdout.split()

    if not found:
        os.remove(path + ".part")
        raise Fault("%s is no font fontconfig can read" % os.path.basename(name))

    os.replace(path + ".part", path)
    subprocess.run(["fc-cache", "-f", OWN_FONTS], capture_output=True)
    fonts(fresh=True)

    return sorted(set(subprocess.run(["fc-scan", "--format", "%{family[0]}\n", path], capture_output=True,
                                     text=True).stdout.splitlines()))


def mureka_link(data, folder):
    """A song's page at Mureka: by its share key when the details have one,
    else by its number, which the song's folder starts with."""

    about = data.get("song") if isinstance(data, dict) and isinstance(data.get("song"), dict) else data
    about = about if isinstance(about, dict) else {}
    key = about.get("share_key")

    if not (isinstance(key, str) and key.isalnum()):
        number = re.match(r"\d{6,}", str(about.get("song_id") or "")) or re.match(r"\d{6,}", folder)
        key = number.group(0) if number else ""

    return "https://www.mureka.ai/song-detail/" + key if key else ""


class Fault(Exception):
    """Something to tell the page, with an HTTP status."""

    def __init__(self, text, status=400):
        """Keep the status beside the text."""

        super().__init__(text)
        self.status = status


# Where a video's address on YouTube may be: the site under its names
YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be")


class Library:
    """The songs folder: its songs, their files, settings and lyrics."""

    def __init__(self, root):
        """root: the folder the song folders are in."""

        self.root = os.path.abspath(root)
        self.lengths = {}
        self.tidy()

    def tidy(self):
        """Song folders named <id>-<title>: a folder made before it had its
        title in the name (songs/<id>), or named for a title the song has
        changed since, is renamed from its own song.json, as a fetch would
        rename it. Only folders whose name starts with the song's id."""

        for name in sorted(os.listdir(self.root)):
            m = re.match(r"(\d{6,})(?:-|$)", name)
            path = os.path.join(self.root, name)

            if not m or not os.path.isfile(os.path.join(path, "song.json")):
                continue

            try:
                title = mvg_drum.song_info(os.path.join(path, "song.json"))[0]
            except (OSError, ValueError, AttributeError):
                continue

            want = m.group(1) + ("-" + mvg_song.safe_name(title) if mvg_song.safe_name(title) else "")

            if want != name and not os.path.exists(os.path.join(self.root, want)):
                os.rename(path, os.path.join(self.root, want))
                print("renamed %s -> %s" % (name, want), file=sys.stderr)

    def folder(self, song):
        """A song's folder from its name, refused unless it is a song folder
        right inside the songs folder."""

        name = str(song or "")

        if not name or name != os.path.basename(name) or name.startswith("."):
            raise Fault("No such song")

        path = os.path.join(self.root, name)

        if not os.path.isfile(os.path.join(path, "song.json")):
            raise Fault("No such song: " + name, 404)

        return path

    def file(self, song, name):
        """A file right inside a song's folder."""

        name = str(name or "")

        if not name or name != os.path.basename(name) or name.startswith("."):
            raise Fault("No such file")

        path = os.path.join(self.folder(song), name)

        if not os.path.isfile(path):
            raise Fault("No such file: " + name, 404)

        return path

    def summary(self, name):
        """What the list of songs shows of one."""

        path = os.path.join(self.root, name)

        try:
            title, artist, _ = mvg_drum.song_info(os.path.join(path, "song.json"))
        except (OSError, ValueError, AttributeError):
            title, artist = name, ""

        picture = mvg_drum.cover_file(path, True)
        saved = song_state(path)

        return {"id": name, "title": title or name, "artist": artist, "added": self.added(path, saved),
                "picture": os.path.basename(picture) if picture else "",
                "moving": os.path.exists(os.path.join(path, mvg_song.MUREKA_VIDEO)),
                "published": bool(saved.get("published")), "published_at": float(saved.get("published_at") or 0),
                "youtube": str(saved.get("youtube") or "")}

    def added(self, path, saved):
        """When a song came here: as noted in its folder, else the age of
        its song.json, which a later fetch from Mureka writes anew."""

        try:
            return float(saved.get("added") or os.path.getmtime(os.path.join(path, "song.json")))
        except (OSError, TypeError, ValueError):
            return 0.0

    def info(self, song):
        """What Mureka told of a song, for reading and copying: the style it
        was made with, where it comes from, facts by name, the lyrics as
        plain text and, as it came, everything else."""

        path = self.folder(song)

        with open(os.path.join(path, "song.json"), encoding="utf-8") as fh:
            data = json.load(fh)

        data = data if isinstance(data, dict) else {}
        about = data.get("song") if isinstance(data.get("song"), dict) else data
        flat = []

        def said(value):
            """A value as text: a list joined, a time as a date."""

            if isinstance(value, bool):
                return "yes" if value else "no"

            if isinstance(value, list):
                return ", ".join(said(v) for v in value)

            return str(value).strip()

        def walk(node, name):
            """Every field with a plain value, by its full name."""

            if isinstance(node, dict):

                for key, value in node.items():
                    walk(value, (name + "." if name else "") + str(key))
            elif isinstance(node, list) and any(isinstance(v, (dict, list)) for v in node):

                for i, value in enumerate(node[:20]):
                    walk(value, "%s.%d" % (name, i + 1))
            elif node not in (None, "", [], {}) and not INFO_SKIP.search(name) and len(said(node)) < 4000:
                flat.append((name, node))

        walk(data, "")
        used = set()

        def first(names):
            """The first of some fields that says something, of the song
            itself before the rest of the answer."""

            for where in ("song.", ""):

                for wanted in names:

                    for name, value in flat:

                        if name in (where + wanted, where + wanted + ".content") and said(value):
                            used.add(name)

                            return value

            return None

        def when(value):
            """Seconds or milliseconds since 1970 as a day and time."""

            try:
                stamp = float(value)

                return time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp / 1000 if stamp > 1e11 else stamp))
            except (TypeError, ValueError, OverflowError, OSError):
                return said(value)

        style = first(INFO_STYLE)
        facts = []

        for label, names in INFO_FACTS:
            value = first(names)

            if value is None:
                continue

            if label == "Tempo":
                value = "%s BPM" % said(value)
            elif label == "Length":
                value = mvg_song.clock(float(value)).split(".")[0] if isinstance(value, (int, float)) else said(value)
            elif label in ("Made", "Published on Mureka"):
                value = when(value)
            elif label == "Remixing by others":
                value = {"1": "allowed", "2": "not allowed"}.get(said(value), said(value))

            facts.append([label, said(value)])

        # Where the song comes from: every field whose name tells of it.
        # Mureka marks a remix with the number 11 among its control types
        source = [[name, when(value) if name.endswith("_at") else said(value)] for name, value in flat
                  if name not in used and INFO_SOURCE.search(name.lower())]
        kinds = about.get("control_types")
        remix = about.get("remixed") is True or (isinstance(kinds, list) and any(str(k) == "11" for k in kinds))
        rest = [[name, when(value) if name.endswith("_at") else said(value)] for name, value in flat
                if name not in used and not INFO_SOURCE.search(name.lower())]

        # The lyrics the video shows, without their times
        lines = []
        txt = os.path.join(path, "lyrics.txt")

        if os.path.exists(txt):

            with open(txt, encoding="utf-8") as fh:

                for line in fh.read().splitlines():
                    timed = mvg_drum.TXT_LINE.match(line)

                    if line.lstrip().startswith("#"):
                        continue

                    lines.append(timed.group(3) if timed else line.strip())

        out = self.summary(song)
        out.update(style=said(style) if style is not None else "", facts=facts, remix=remix, source=source, rest=rest,
                   lyrics=re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip(),
                   link=mureka_link(data, song))

        return out

    def publish(self, song, flag):
        """Mark a song as published, or not: a note of one's own of which
        videos are out, with the time it was made."""

        path = self.folder(song)
        saved = song_state(path)
        saved["published"] = bool(flag)
        saved.setdefault("added", self.added(path, saved))

        if flag:
            saved["published_at"] = time.time()
        else:
            saved.pop("published_at", None)

        keep_state(path, saved)

        return self.summary(song)

    def youtube(self, song, link):
        """The address of a song's video on YouTube, a note of one's own
        kept with the song as its Published mark is; an empty one takes it
        away. Only an address at YouTube is taken (youtube.com with its
        www, m and music, and youtu.be), with https in front where it came
        without. A song that gets one counts as published: it is marked
        so, if it was not."""

        path = self.folder(song)
        link = "".join(str(link or "").split())
        saved = song_state(path)

        if not link:
            saved.pop("youtube", None)
            keep_state(path, saved)

            return self.summary(song)

        if "://" not in link:
            link = "https://" + link

        parts = urllib.parse.urlsplit(link)
        host = (parts.hostname or "").lower()

        if parts.scheme not in ("http", "https") or host not in YOUTUBE_HOSTS or len(link) > 300 \
                or not (parts.path.strip("/") or parts.query):
            raise Fault("That is not the address of a video on YouTube: one at youtube.com or youtu.be is taken")

        saved["youtube"] = link
        saved.setdefault("added", self.added(path, saved))

        if not saved.get("published"):
            saved["published"] = True
            saved["published_at"] = time.time()

        keep_state(path, saved)

        return self.summary(song)

    def weight(self, path):
        """How much a song's folder holds: (files, bytes), all of it."""

        files = 0
        size = 0

        for top, _, names in os.walk(path):

            for name in names:

                try:
                    size += os.lstat(os.path.join(top, name)).st_size
                    files += 1
                except OSError:
                    pass

        return files, size

    def remove(self, song):
        """Take a song off this computer: its folder with all that is in it
        (what was fetched, what was added, corrected and set, every video
        and thumbnail made) and the small pictures kept of it. Nothing at
        Mureka is touched. Refused while a video of it is rendered or it is
        being fetched; a look for its notes and beats under way is stopped."""

        path = self.folder(song)

        for job in list(Job.jobs.values()):

            if job.song != song or job.state not in ("running", "stopping"):
                continue

            if job.kind != "analyse":
                raise Fault("%s is being %s: stop that first" % (self.summary(song)["title"], DOING[job.kind]), 409)

            job.stop()

            try:
                job.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                job.proc.kill()

        # A folder that is a link to one elsewhere: the link goes, not what
        # it points at
        if os.path.islink(path):
            os.unlink(path)
        else:
            shutil.rmtree(path)

        ANALYSES.pop(song, None)
        thumbs = os.path.join(CACHE, "thumbs")

        try:
            kept = os.listdir(thumbs)
        except OSError:
            kept = []

        for name in kept:

            if name.startswith(song[:40] + "-"):

                try:
                    os.unlink(os.path.join(thumbs, name))
                except OSError:
                    pass

        return {"songs": self.songs()}

    def rename(self, song, title):
        """A song under a name of one's own, in place of the one it has at
        Mureka. The name is the song's title wherever it is shown: in the
        list, in its video unless that has a title set, in the names of
        new video files. It is written into song.json with a note of the
        title it replaces (renamed), by which a later fetch from Mureka
        keeps it (see mvg_song.fetch); the name Mureka has, given again,
        takes the note away. The folder is named for the title like any
        other, so the song's id for the page changes with it. Refused
        while a video of it is rendered or it is being fetched; a look for
        its notes and beats under way is stopped. Returns the new id and
        the songs."""

        path = self.folder(song)
        title = " ".join(str(title or "").split())

        if not title:
            raise Fault("A song needs a name")

        if len(title) > 200:
            raise Fault("That name is too long: 200 characters at most")

        for job in list(Job.jobs.values()):

            if job.song != song or job.state not in ("running", "stopping"):
                continue

            if job.kind != "analyse":
                raise Fault("%s is being %s: stop that first" % (self.summary(song)["title"], DOING[job.kind]), 409)

            job.stop()

            try:
                job.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                job.proc.kill()

        with open(os.path.join(path, "song.json"), encoding="utf-8") as fh:
            data = json.load(fh)

        if not isinstance(data, dict):
            raise Fault("The song's details are not understood")

        part = data.get("song") if isinstance(data.get("song"), dict) else data
        note = data.get("renamed") if isinstance(data.get("renamed"), dict) else {}
        first = str(note.get("from") if "from" in note else part.get("title") or "")
        part["title"] = title

        if title == first:
            data.pop("renamed", None)
        else:
            data["renamed"] = {"title": title, "from": first}

        # The title it had till now is remembered with the song: a video
        # rendered under it has its name from it (see old_videos)
        was = str(self.summary(song)["title"])
        saved = song_state(path)
        former = [t for t in saved.get("former_titles", []) if isinstance(t, str) and t not in (title, was)]

        if was != title:
            former.append(was)

        saved["former_titles"] = former[-20:]
        keep_state(path, saved)

        # (written beside and moved into place, so a write cut short
        # leaves the song as it was)
        aside = os.path.join(path, ".song.json.new")

        with open(aside, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)

        os.replace(aside, os.path.join(path, "song.json"))

        # The folder by its title, as a fetch names it: only one that has
        # the song's id in front, and not onto another folder
        name = song
        m = re.match(r"(\d{6,})(?:-|$)", song)
        safe = mvg_song.safe_name(title)
        want = m.group(1) + ("-" + safe if safe else "") if m else song

        if want != song and not os.path.lexists(os.path.join(self.root, want)):
            os.rename(path, os.path.join(self.root, want))
            name = want
            ANALYSES.pop(song, None)

        return {"id": name, "was": song, "title": title, "songs": self.songs(),
                "old_videos": self.old_videos(os.path.join(self.root, name))}

    def old_videos(self, path):
        """The videos in a song's folder that are still named for a title
        the song had before: what a render is called unless it is given a
        name, <title>.mp4, of each earlier title (the ones a Rename left
        behind, and the one Mureka has where the song has one of its own).
        A video given a name of its own is not among them. Each with its
        size, what it would be called by the song's title of now, and
        whether that name is taken (by a video rendered since, or by an
        earlier one of these)."""

        saved = song_state(path)

        try:

            with open(os.path.join(path, "song.json"), encoding="utf-8") as fh:
                data = json.load(fh)

            title = mvg_drum.song_info(os.path.join(path, "song.json"))[0]
        except (OSError, ValueError, AttributeError):
            return []

        note = data.get("renamed") if isinstance(data, dict) and isinstance(data.get("renamed"), dict) else {}
        titles = [t for t in saved.get("former_titles", []) if isinstance(t, str)] + [str(note.get("from") or "")]
        own = mvg_drum.slug(title) + ".mp4"
        found = []

        for earlier in titles:
            name = mvg_drum.slug(earlier) + ".mp4" if earlier.strip() else ""

            if name and name != own and name not in [f["name"] for f in found] and os.path.isfile(os.path.join(path, name)):
                found.append({"name": name, "size": os.path.getsize(os.path.join(path, name)), "to": own,
                              "taken": bool(found) or os.path.lexists(os.path.join(path, own))})

        return found

    def old_videos_do(self, song, what):
        """The videos still named for an earlier title of the song (see
        old_videos) given the name of now (what: rename), or deleted
        (delete). One is not renamed onto a video that has that name
        already, nor two onto one name: those stay and are told. The notes
        of the renders follow. Refused while a video of the song is
        rendered. Returns what was done and what is left."""

        path = self.folder(song)

        if what not in ("rename", "delete"):
            raise Fault("Rename or delete, nothing else")

        for job in list(Job.jobs.values()):

            if job.song == song and job.kind == "render" and job.state in ("running", "stopping"):
                raise Fault("%s is being rendered: stop that first" % self.summary(song)["title"], 409)

        saved = song_state(path)
        renders = [r for r in saved.get("renders", []) if isinstance(r, str)]
        log = saved.get("render_log") if isinstance(saved.get("render_log"), dict) else {}
        done = []
        left = []

        for video in self.old_videos(path):
            name = video["name"]

            if what == "delete":
                os.unlink(os.path.join(path, name))
                renders = [r for r in renders if r != name]
                log.pop(name, None)
                done.append(name)
            elif os.path.lexists(os.path.join(path, video["to"])):
                left.append(name)
            else:
                os.rename(os.path.join(path, name), os.path.join(path, video["to"]))
                renders = [video["to"] if r == name else r for r in renders]

                if name in log:
                    log[video["to"]] = log.pop(name)

                done.append(name)

        saved["renders"] = renders
        saved["render_log"] = {r: log[r] for r in renders if r in log}
        keep_state(path, saved)

        return {"done": done, "left": left, "to": mvg_drum.slug(self.summary(song)["title"]) + ".mp4",
                "old_videos": self.old_videos(path)}

    def songs(self):
        """Every song folder, by title; the page sorts them its own way."""

        found = []

        if os.path.isdir(self.root):

            for name in os.listdir(self.root):

                if os.path.isfile(os.path.join(self.root, name, "song.json")):
                    found.append(self.summary(name))

        return sorted(found, key=lambda s: (s["title"].lower(), s["id"]))

    def length(self, path):
        """Length of a song's audio in seconds, measured once per file."""

        audio = mvg_drum.first_file(path, "audio")

        if not audio:
            return 0.0

        stamp = (audio, os.path.getmtime(audio))

        if stamp not in self.lengths:

            try:
                self.lengths[stamp] = mvg_drum.probe_duration(audio)
            except (subprocess.CalledProcessError, ValueError, OSError):
                self.lengths[stamp] = 0.0

        return self.lengths[stamp]

    def files(self, path, title, renders):
        """The files of a song folder: what each is, where it came from and
        whether it can be the cover."""

        out = []
        auto = os.path.basename(mvg_drum.cover_file(path))
        old = {video["name"] for video in self.old_videos(path)}
        made = set(renders) | {mvg_drum.slug(title) + ".mp4"} | old

        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            stem, ext = os.path.splitext(name.lower())

            if not os.path.isfile(full) or name.startswith(".") or name.endswith(".part"):
                continue

            item = {"name": name, "size": os.path.getsize(full), "cover": "", "what": KNOWN.get(name, ""),
                    "origin": "mureka", "auto": name == auto}

            if name == mvg_song.MUREKA_VIDEO:
                item["cover"] = "video"
            elif name in ("lyrics.txt", "mvg.json"):
                item["origin"] = "yours"
            elif re.fullmatch(r"poster(-\w+)?\.(jpg|png)", name):
                item.update(origin="made", what="YouTube thumbnail")
            elif name in old:
                item.update(origin="made", what="A rendered video, still named for the song's earlier title")
            elif name in ("snapshot.png", "chrome.log") or name in made:
                item.update(origin="made", what=item["what"] or "A rendered video")
            elif stem == "cover" and ext in PICTURES:
                item.update(cover="picture", what="Cover picture")
            elif stem == "avatar":
                item["what"] = "The creator's picture"
            elif stem == "audio":
                item["what"] = "The song"
            elif name not in KNOWN:
                item["origin"] = "yours"

                if ext in PICTURES:
                    item.update(cover="picture", what="A picture of yours")
                elif ext in VIDEOS:
                    item.update(cover="video", what="A video of yours")
                else:
                    item["what"] = "A file of yours"

            out.append(item)

        return out

    def detail(self, song):
        """Everything the page shows of one song."""

        path = self.folder(song)
        out = self.summary(song)
        saved = song_state(path)
        txt = os.path.join(path, "lyrics.txt")

        # A folder from before lyrics.txt existed gets one now
        if not os.path.exists(txt):

            with open(os.path.join(path, "song.json"), encoding="utf-8") as fh:
                mvg_song.write_lyrics_txt(json.load(fh), txt)

        with open(txt, encoding="utf-8") as fh:
            lyrics = fh.read()

        audio = mvg_drum.first_file(path, "audio")
        renders = self.renders(path, saved, out["title"])

        out.update(folder=path, length=self.length(path), audio=os.path.basename(audio) if audio else "",
                   files=self.files(path, out["title"], renders), lyrics=lyrics, renders=renders,
                   saved="settings" in saved,
                   settings=clean_settings(saved.get("settings")), cover=str(saved.get("cover") or ""),
                   background=str(saved.get("background") or ""),
                   start=float(saved.get("start") or 0), duration=float(saved.get("duration") or 0),
                   output=str(saved.get("output") or ""), preset=str(saved.get("preset") or ""),
                   poster=clean_poster(saved.get("poster"), path), avatar=str(saved.get("avatar") or ""),
                   creator=mvg_drum.song_info(os.path.join(path, "song.json"))[1],
                   mureka_avatar=os.path.basename(mvg_drum.first_file(path, "avatar")),
                   tempo=mvg_drum.song_bpm(os.path.join(path, "song.json")),
                   analysis=analysis_state(song, path, audio), stems=stems_state(song, path),
                   cleaned=cleaned_state(song, path, audio),
                   found=((mvg_drum.load_analysis(path, audio) if audio else None) or {}).get("sections") or [])

        # A cover or background chosen earlier and deleted since is forgotten
        for key in ("cover", "background"):

            if out[key] and not os.path.isfile(os.path.join(path, out[key])):
                out[key] = ""

        return out

    def remember(self, song, body):
        """Keep a song's settings in its folder, and as the last ones used."""

        path = self.folder(song)
        saved = song_state(path)
        settings = clean_settings(body.get("settings"))

        # The thumbnail's settings come along only from its own tab
        if "poster" in body:
            saved["poster"] = clean_poster(body.get("poster"), path)

        # Which creator's picture the song has: "" by the creator's rule,
        # "mureka" Mureka's, else a picture of one's own by name
        if "avatar" in body:
            saved["avatar"] = clean_avatar(body.get("avatar"))

        # Noted with the first thing kept for a song, before a fetch anew
        # can make its song.json look younger
        saved.setdefault("added", self.added(path, saved))
        saved.update(settings=settings, cover=os.path.basename(str(body.get("cover") or "")),
                     background=os.path.basename(str(body.get("background") or "")),
                     start=max(0.0, float(body.get("start") or 0)), duration=max(0.0, float(body.get("duration") or 0)),
                     output=os.path.basename(str(body.get("output") or "")),
                     preset=" ".join(str(body.get("preset") or "").split())[:70])
        keep_state(path, saved)
        write_json(os.path.join(CONFIG, "last.json"), clean_settings(settings, True))

    def apply_template(self, song, template, parts):
        """Give a song the parts of a template asked for. What it had before
        is kept in its mvg.json, for taking it back."""

        path = self.folder(song)
        saved = song_state(path)
        saved["before_template"] = {k: saved.get(k) for k in ("settings", "poster", "avatar", "preset")}
        poster = clean_poster(saved.get("poster"), path)

        # The video: the template's settings, the song's own ones kept
        if "video" in parts and "video" in template:
            mine = {k: v for k, v in clean_settings(saved.get("settings")).items() if k in PER_SONG}
            saved["settings"] = clean_settings(dict(template["video"], **mine))
            saved["preset"] = ""

        # The thumbnail: the template's look, the song's words and picture
        if "thumbnail" in parts and "thumbnail" in template:
            mine = {k: poster[k] for k in POSTER_PER_SONG + ("avatarPick",)}
            poster = clean_poster(dict(template["thumbnail"], **mine), path)

        if "pictures" in parts and "pictures" in template:
            saved["avatar"] = clean_avatar(template["pictures"].get("avatar"))
            poster["avatarPick"] = clean_avatar(template["pictures"].get("avatarPick"))

        saved["poster"] = poster
        saved.setdefault("added", self.added(path, saved))
        keep_state(path, saved)

    def undo_template(self, song):
        """A song as it was before the last template given to it; False
        when there is nothing to take back."""

        path = self.folder(song)
        saved = song_state(path)
        before = saved.pop("before_template", None)

        if not isinstance(before, dict):
            return False

        for key, value in before.items():

            if value is None:
                saved.pop(key, None)
            else:
                saved[key] = value

        keep_state(path, saved)

        return True

    def pin_avatar(self, song, choice):
        """Keep a song's creator's picture as chosen, nothing else."""

        path = self.folder(song)
        saved = song_state(path)
        saved["avatar"] = clean_avatar(choice)
        keep_state(path, saved)

    def note_render(self, song, name, job=None, start=0.0, duration=0.0):
        """Remember a rendered video's name, so the page lists it, and of
        the render that made it when it ended, how long it took and which
        part of the song it is."""

        path = self.folder(song)
        saved = song_state(path)
        saved["renders"] = [r for r in saved.get("renders", []) if r != name] + [name]

        if job:
            log = saved.get("render_log") if isinstance(saved.get("render_log"), dict) else {}
            log[name] = {"at": job.ended, "seconds": round(job.ended - job.started, 1), "start": start,
                         "duration": duration}
            saved["render_log"] = {r: log[r] for r in saved["renders"] if r in log}

        keep_state(path, saved)

    def renders(self, path, saved, title):
        """The rendered videos there are in a song's folder, oldest first:
        the ones noted, and one under the song's own name made by
        mvg_drum.py on the command line."""

        found = [r for r in saved.get("renders", []) if os.path.isfile(os.path.join(path, r))]
        own = mvg_drum.slug(title) + ".mp4"

        if own not in found and os.path.isfile(os.path.join(path, own)):
            found.append(own)

        return found

    def brief(self, song):
        """A song at a glance, for its menu in the list: its link to
        Mureka, its length and what has been rendered of it."""

        path = self.folder(song)
        out = self.summary(song)
        saved = song_state(path)
        log = saved.get("render_log") if isinstance(saved.get("render_log"), dict) else {}
        videos = []

        for name in reversed(self.renders(path, saved, out["title"])):
            note = log.get(name) if isinstance(log.get(name), dict) else {}
            made = os.stat(os.path.join(path, name))

            # A video made on the command line, or before renders were
            # noted, has only what its file tells
            videos.append({"name": name, "size": made.st_size, "at": float(note.get("at") or made.st_mtime),
                           "seconds": float(note.get("seconds") or 0), "start": float(note.get("start") or 0),
                           "duration": float(note.get("duration") or 0), "noted": bool(note)})

        try:

            with open(os.path.join(path, "song.json"), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}

        # The cover's addresses at Mureka, the picture and the moving one
        about = data.get("song") if isinstance(data, dict) and isinstance(data.get("song"), dict) else {}
        picture = mvg_song.full_url(str(about.get("cover") or ""))
        moving = mvg_song.full_url(mvg_song.cover_video_path(data)) if isinstance(data, dict) else ""
        files, size = self.weight(path)
        out.update(link=mureka_link(data, song), length=self.length(path), videos=videos, folder=path,
                   files=files, bytes=size,
                   cover_link=picture if picture.startswith("http") else "",
                   moving_link=moving if moving.startswith("http") else "")

        # The title it has at Mureka, where it was given another here
        note = data.get("renamed") if isinstance(data, dict) and isinstance(data.get("renamed"), dict) else {}
        out["mureka_title"] = str(note.get("from") or "")
        out["old_videos"] = self.old_videos(path)

        return out

    def command(self, song, body, extra=(), scale=1.0):
        """The mvg_drum.py command for a song with the page's settings."""

        path = self.folder(song)
        settings = clean_settings(body.get("settings"))
        cmd = [sys.executable, os.path.join(HERE, "mvg_drum.py"), path] + setting_args(settings, scale)
        cover = os.path.basename(str(body.get("cover") or ""))
        background = os.path.basename(str(body.get("background") or ""))
        avatar = avatar_file(path, body.get("avatar"))

        if cover:
            cmd.append("--cover=" + self.file(song, cover))

        # A picture or video of the background's own, from the song's folder
        if background:
            cmd.append("--background=" + self.file(song, background))

        if avatar:
            cmd.append("--avatar=" + avatar)

        return cmd + list(extra), settings


def say(cmd):
    """A command as one would type it."""

    def quote(word):
        return word if re.fullmatch(r"[\w./:=,+-]+", word) else "'" + word.replace("'", "'\\''") + "'"

    # The script as it is reached from here, the song's folder likewise
    def near(path):
        rel = os.path.relpath(path)

        return path if rel.startswith("..") else rel

    words = ["python3", near(cmd[1]), near(cmd[2])] + cmd[3:]

    return " ".join(quote(w) for w in words)


# The music's notes and beats are found once a song (mvg_drum.py --analyse,
# kept in analysis.json); the jobs doing it, by song
ANALYSES = {}


def analysis_state(song, path, audio):
    """none (no audio), running, done, or missing."""

    job = ANALYSES.get(song)

    if job and job.state in ("running", "stopping"):
        return "running"

    if not audio:
        return "none"

    return "done" if mvg_drum.load_analysis(path, audio) else "missing"


def start_analysis(song, path):
    """Find the song's notes and beats anew, unless that runs already."""

    job = ANALYSES.get(song)

    if not job or job.state not in ("running", "stopping"):
        job = Job("analyse", song, [sys.executable, os.path.join(HERE, "mvg_drum.py"), path, "--analyse"])
        ANALYSES[song] = job

    return job


# What a song under a job is being, in words
DOING = {"render": "rendered", "fetch": "fetched", "stems": "split into stems", "clean": "cleaned up"}


def job_of(song, kind):
    """The job of a kind a song is under, if there is one."""

    return next((job for job in list(Job.jobs.values())
                 if job.song == song and job.kind == kind and job.state in ("running", "stopping")), None)


def stems_job(song):
    """The job splitting a song into its stems, if there is one."""

    return job_of(song, "stems")


def cleaned_state(song, path, audio):
    """A song's cleaned sound: how it was made, version (its address changes
    with it; "" without one), and the job making it now."""

    file = mvg_clean.cleaned_file(path, audio)
    about = mvg_clean.about_cleaned(path) if file else {}
    job = job_of(song, "clean")

    return {"version": str(os.stat(file).st_mtime_ns) if file else "", "preset": str(about.get("preset") or ""),
            "amount": about.get("amount", 1), "removed": about.get("removed"), "job": job.report() if job else None}


# The cleaner's presets, asked for once while it stays the same program
CLEANER = {"key": None, "presets": []}


def cleaner():
    """What a sound can be cleaned with here: where it is, and its presets."""

    path = mvg_clean.find_command()
    key = (path, os.stat(path).st_mtime_ns) if path else None

    if key != CLEANER["key"]:
        CLEANER.update(presets=mvg_clean.presets(path), key=key)

    return {"path": path, "presets": CLEANER["presets"], "usual": mvg_clean.PRESET}


def start_clean(song, path, body):
    """Clean a song's sound, unless that runs already."""

    preset = str(body.get("preset") or mvg_clean.PRESET)
    amount = max(0.01, min(1.0, float(body.get("amount") or 1)))

    if preset not in cleaner()["presets"]:
        raise Fault("No such preset")

    return job_of(song, "clean") or Job("clean", song, [sys.executable, os.path.join(HERE, "mvg_clean.py"), path,
                                                        "--preset=" + preset, "--amount=%.2f" % amount])


def remove_cleaned(song, path):
    """Take a song's cleaned sound away; its own stays."""

    if job_of(song, "clean"):
        raise Fault("The song's sound is being cleaned: stop that first", 409)

    shutil.rmtree(os.path.join(path, mvg_clean.FOLDER), ignore_errors=True)

    return cleaned_state(song, path, mvg_drum.first_file(path, "audio"))


def stems_state(song, path):
    """A song's stems: those there are, each with its file and how loud it
    is against the song (dB, None where that is not known), what made them,
    and the job making them now."""

    about = mvg_stems.stems_about(path)
    levels = about.get("levels") if isinstance(about.get("levels"), dict) else {}
    made = about.get("files") or []
    have = [{"name": name, "file": os.path.basename(file), "version": str(os.stat(file).st_mtime_ns),
             "level": levels.get(name) if os.path.basename(file) in made else None}
            for name, file in mvg_stems.stem_files(path).items()]
    known = mvg_stems.PROGRAMS.get(about.get("program"))
    job = stems_job(song)

    return {"have": have, "program": known["name"] if known and have else "", "model": str(about.get("model") or ""),
            "job": job.report() if job else None}


# One stem at a time is made ready to be listened to
LISTEN = threading.Lock()


def stem_sound(path):
    """A stem as a browser plays it from any place at once: a WAV file, kept
    in the cache. The stems are FLAC files, in which a player has to look
    for the place it is to start at, and not every browser finds it in a
    stem that is all but silent for long. Those of the last few stems
    listened to are kept."""

    st = os.stat(path)
    place = os.path.join(CACHE, "stems")
    key = hashlib.sha256(("%s:%d:%d" % (os.path.realpath(path), st.st_size, st.st_mtime_ns)).encode()).hexdigest()
    sound = os.path.join(place, key[:24] + ".wav")

    with LISTEN:

        if os.path.exists(sound):
            os.utime(sound)

            return sound

        os.makedirs(place, exist_ok=True)
        part = sound + ".part"

        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "2", "-ar", "44100",
                            "-c:a", "pcm_s16le", "-f", "wav", part], check=True, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError) as err:

            if os.path.exists(part):
                os.unlink(part)

            raise Fault("%s cannot be read as sound" % os.path.basename(path), 500) from err

        os.replace(part, sound)
        kept = sorted((os.path.join(place, name) for name in os.listdir(place)), key=os.path.getmtime, reverse=True)

        for old in kept[8:]:
            os.unlink(old)

    return sound


def start_stems(song, path):
    """Split a song into its stems with the program chosen for it, unless
    that runs already. One song at a time, as each takes all there is of
    the processor or the graphics card."""

    job = stems_job(song)

    if job:
        return job

    if any(other.kind == "stems" and other.state in ("running", "stopping") for other in list(Job.jobs.values())):
        raise Fault("Another song is being split into its stems: wait for that, or stop it first", 409)

    return Job("stems", song, [sys.executable, os.path.join(HERE, "mvg_stems.py"), path])


def use_stems_program(body):
    """Keep which program and which model split songs from now on. The
    command of one's own is set in the file, not from a page."""

    config = mvg_stems.read_config()
    program = str(body.get("program") or "auto")
    model = str(body.get("model") or "")

    if program != "auto" and program not in mvg_stems.PROGRAMS:
        raise Fault("No such program")

    if model and not any(model in known["models"] for known in mvg_stems.PROGRAMS.values()):
        raise Fault("No such model")

    config.update(program=program, model=model or config["model"])
    mvg_stems.write_config(config)

    return mvg_stems.programs(config)


def remove_stems(song, path):
    """Take a song's stems away."""

    if stems_job(song):
        raise Fault("The song is being split into its stems: stop that first", 409)

    shutil.rmtree(os.path.join(path, mvg_stems.FOLDER), ignore_errors=True)

    return stems_state(song, path)


def analysis_wait(song):
    """A preview waits for the song's analysis under way, rather than run
    one of its own beside it."""

    job = ANALYSES.get(song)

    if job and job.state in ("running", "stopping"):

        try:
            job.proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            pass


class Job:
    """A fetch or a render running as its own process, with what it says."""

    jobs = {}
    lock = threading.Lock()

    def __init__(self, kind, song, cmd, done=None):
        """Start the command, and a thread reading its output."""

        self.id = secrets.token_hex(6)
        self.kind = kind
        self.song = song
        self.done = done
        self.lines = collections.deque(maxlen=200)
        self.now = ""
        self.percent = 0
        self.state = "running"
        self.result = ""
        self.started = time.time()
        self.ended = 0.0
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                     stdin=subprocess.DEVNULL)

        with Job.lock:
            Job.jobs[self.id] = self

        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        """Follow the process: lines end in a newline, progress in a return."""

        buf = b""

        while True:
            chunk = self.proc.stderr.read1(4096)

            if not chunk:
                break

            buf += chunk
            parts = re.split(rb"[\r\n]", buf)
            buf = parts.pop()

            for raw in parts:
                self.take(raw.decode("utf-8", "replace"))

        if buf:
            self.take(buf.decode("utf-8", "replace"))

        code = self.proc.wait()
        self.ended = time.time()

        if self.state == "stopping" or code == 130:
            self.state = "stopped"
        elif code:
            self.state = "failed"
        else:
            self.state = "done"
            self.percent = 100

            if self.done:
                self.done(self)

    def take(self, line):
        """One line of output: progress lines only move the bar."""

        line = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line).rstrip()

        if not line.strip():
            return

        m = re.match(r"\[[#-]+\]\s+(\d+)%\s+(.*)", line)

        if m:
            self.percent = int(m.group(1))
            self.now = m.group(2)
            return

        self.now = line.strip()

        # A line that only updates (a download's progress) replaces the
        # one before it of the same file
        head = line.split("downloading")[0]

        if "downloading" in line and self.lines and self.lines[-1].startswith(head):
            self.lines[-1] = line
        else:
            self.lines.append(line)

        m = re.match(r"wrote (.+?)(, the frame at .*)?$", line) or re.match(r"\d+: .* -> (.+)$", line)

        if m:
            self.result = m.group(1)

    def stop(self):
        """Ask the process to stop: it cleans up after itself. SIGTERM and
        not Ctrl+C's signal, which a process started in the background does
        not hear."""

        if self.proc.poll() is None:
            self.state = "stopping"
            self.proc.terminate()

    def report(self):
        """The job as the page shows it."""

        return {"id": self.id, "kind": self.kind, "song": self.song, "state": self.state, "percent": self.percent,
                "now": self.now, "lines": list(self.lines), "result": self.result,
                "seconds": (self.ended or time.time()) - self.started}


class Preview:
    """One snapshot at a time: a newer request stops the one under way."""

    def __init__(self):
        """A folder of its own for the pictures."""

        self.lock = threading.Lock()
        self.count = 0
        self.proc = None
        self.folder = tempfile.mkdtemp(prefix="mvg-gui-")

    def make(self, cmd, said=None):
        """Run the snapshot command, return the PNG's bytes; what it wrote
        to stderr goes into the list said, when given. Raises Fault when it
        fails or a newer preview took its place."""

        with self.lock:
            self.count += 1
            mine = self.count
            out = os.path.join(self.folder, "preview-%d.png" % mine)

            if self.proc and self.proc.poll() is None:
                self.proc.terminate()

            proc = subprocess.Popen(cmd + ["-o", out], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    stdin=subprocess.DEVNULL)
            in_the_back(proc)
            self.proc = proc

        err = proc.communicate()[1].decode("utf-8", "replace")

        if said is not None:
            said.append(err)

        try:

            if mine != self.count:
                raise Fault("A newer preview took its place", 409)

            if proc.returncode != 0 or not os.path.exists(out):
                lines = [ln for ln in re.split(r"[\r\n]+", err) if ln.strip()]

                # Of a refused option only what is wrong with it, not the
                # list of all options before it
                said = [ln.split("error: ", 1)[1] for ln in lines if re.match(r"\S+\.py: error: ", ln)]
                raise Fault("\n".join(said or lines[-6:]) or "The preview failed", 500)

            with open(out, "rb") as fh:
                return fh.read()
        finally:

            if os.path.exists(out):
                os.remove(out)


class LiveView:
    """The whole video's page for the view that follows the song as it
    plays (Video live): mvg_drum.py --live writes the frame page and what
    it shows into a folder, which is served under an address of its own
    that nobody can guess. One at a time is made: a newer request stops
    the one under way. The two before the newest are kept too, as the page
    shows an earlier one until the newest is loaded."""

    def __init__(self):
        """A folder of its own for the views' folders."""

        self.lock = threading.Lock()
        self.count = 0
        self.proc = None
        self.folder = tempfile.mkdtemp(prefix="mvg-live-")
        self.views = {}

    def make(self, cmd):
        """Run the command with --live, return the view's name and what
        mvg_drum.py says of it (frame rate, frames, size). Raises Fault
        when it fails or a newer view took its place."""

        with self.lock:
            self.count += 1
            mine = self.count
            name = secrets.token_urlsafe(12)
            out = os.path.join(self.folder, name)

            if self.proc and self.proc.poll() is None:
                self.proc.terminate()

            proc = subprocess.Popen(cmd + ["--live", out], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    stdin=subprocess.DEVNULL)
            in_the_back(proc)
            self.proc = proc

        err = proc.communicate()[1].decode("utf-8", "replace")
        said = read_json(os.path.join(out, "live.json"), None)

        if mine != self.count or proc.returncode != 0 or not said:
            shutil.rmtree(out, ignore_errors=True)

            if mine != self.count:
                raise Fault("A newer view took its place", 409)

            lines = [ln for ln in re.split(r"[\r\n]+", err) if ln.strip()]
            wrong = [ln.split("error: ", 1)[1] for ln in lines if re.match(r"\S+\.py: error: ", ln)]
            raise Fault("\n".join(wrong or lines[-6:]) or "The live view failed", 500)

        with self.lock:
            self.views[name] = {"folder": out, "roots": [str(root) for root in said.pop("roots", [])]}

            # All but the newest three go: the page may still show the one
            # before the one it is loading, which asks for a moving cover's
            # pictures as it comes to them
            for old in list(self.views)[:-3]:
                shutil.rmtree(self.views.pop(old)["folder"], ignore_errors=True)

        return name, said

    def file(self, name, parts):
        """The file a view's page asks for: the page itself, a scene's
        page (mvg_scenes.html has one for each look), or a file
        right in one of the folders the page was written for, by the
        folder's number."""

        view = self.views.get(name)
        path = ""

        if view and len(parts) == 1 and re.fullmatch(r"frame\.html|scene-\d+\.html", parts[0]):
            path = os.path.join(view["folder"], parts[0])
        elif view and len(parts) == 3 and parts[0] == "r" and parts[1].isdigit() and int(parts[1]) < len(view["roots"]):
            leaf = os.path.basename(parts[2])

            if leaf == parts[2] and not leaf.startswith("."):
                path = os.path.join(view["roots"][int(parts[1])], leaf)

        if not path or not os.path.isfile(path):
            raise Fault("Nothing here", 404)

        return path


class Server(ThreadingHTTPServer):
    """The web server, quiet about a browser that hangs up mid-answer."""

    daemon_threads = True

    def handle_error(self, request, client_address):
        """Only what is not a dropped connection is worth a traceback."""

        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    """The page, its data and the songs' files."""

    protocol_version = "HTTP/1.1"
    library = None
    preview = None
    picker_preview = None
    live = None
    picker_live = None
    local = True

    def log_message(self, *args):
        """Quiet: the terminal is for what goes wrong."""

    def reply(self, status, body, kind="application/json"):
        """Send a whole answer."""

        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def events(self):
        """A line held open to the page, on which it hears which run of the
        program it talks to and which version of the page is on disk, at
        once and whenever that changes. A page from an earlier run or an
        older file loads itself anew on that, so a tab left open is never
        an old version. The browser connects again by itself when the line
        drops, also to a program started later: that is how the program
        learns at its start that the page is open already."""

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        self.server.seen.set()
        sent = None
        quiet = 0

        while True:
            now = {"run": RUN, "page": page_stamp(), "stale": stale()}

            # A line with nothing on it for long is taken for dead, and a
            # page that left is only noticed when writing to it
            if now != sent:
                self.wfile.write(("retry: 1000\ndata: %s\n\n" % json.dumps(now)).encode("ascii"))
                sent = now
                quiet = 0
            elif quiet >= 15:
                self.wfile.write(b": still here\n\n")
                quiet = 0

            self.wfile.flush()
            time.sleep(1)
            quiet += 1

    def allowed(self, query):
        """The run's key, in a header from the page's scripts or in the
        address from its pictures and players. On this computer the request
        must also be meant for it: a page elsewhere whose name was made to
        point here does not get in."""

        if not self.meant():
            return False

        given = self.headers.get("X-MVG-Key") or (query.get("k") or [""])[0]

        return secrets.compare_digest(given, KEY)

    def meant(self):
        """On this computer a request must be meant for it: a page
        elsewhere whose name was made to point here does not get in."""

        if not self.local:
            return True

        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")

        return host in ("127.0.0.1", "localhost", "::1")

    def other_names(self):
        """Other names this program may be reached by than the one the page
        was opened with. A frame opened by another name is another site to
        the browser, which gives it a process of its own (see mvg_live.js).
        Tried by the page, as not every name is known where it is open."""

        if self.local:
            return ["localhost", "127.0.0.1"]

        address = self.connection.getsockname()[0]
        name = socket.gethostname()

        return ["[%s]" % address if ":" in address else address, name, name + ".local"]

    def here(self):
        """The answer to a page of this program that asks whether another
        name leads here too: which run it talks to. Only for one on the
        same port, as others are not to learn that the program runs."""

        # (the port as the browser has it, which a tunnel can make another)
        origin = self.headers.get("Origin") or ""
        port = (self.headers.get("Host") or "").rpartition(":")[2]
        body = json.dumps({"run": RUN}).encode("utf-8")

        if not port.isdigit() or not origin.endswith(":" + port):
            raise Fault("Not from this program's page", 403)

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", origin)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        """A request's JSON body."""

        size = int(self.headers.get("Content-Length") or 0)

        # Unread, the rest would be taken for the next request
        if size > 4 * 1024 * 1024:
            self.close_connection = True
            raise Fault("Too much", 413)

        try:
            data = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            raise Fault("Not JSON")

        if not isinstance(data, dict):
            raise Fault("Not an object")

        return data

    def do_GET(self):
        """The page, state, a job, a file or a small picture of one."""

        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        parts = [urllib.parse.unquote(p) for p in url.path.split("/") if p]

        try:

            # The page itself carries the key. Served to this computer
            # freely, to others only with the key in the address
            if not parts:

                if not self.local and not self.allowed(query):
                    raise Fault("Open the address mvg_gui.py printed, with its key", 403)

                stamp = page_stamp()

                with open(PAGE, encoding="utf-8") as fh:
                    page = fh.read().replace("/*KEY*/", KEY).replace("/*RUN*/", RUN).replace("/*PAGE*/", stamp)
                    page = page.replace("/*VERSION*/", mvg_version.VERSION)
                    page = page.replace("/*POSTER_HELP*/{}", json.dumps(poster_help()).replace("</", "<\\/"))

                self.reply(200, page.encode("utf-8"), "text/html; charset=utf-8")
            elif parts == ["live", "here"] and self.meant():
                self.here()
            elif len(parts) >= 3 and parts[0] == "live" and self.meant():

                # A live view's page and its files: the view's name in the
                # address is what lets in, as the page's own requests for
                # its files carry no key
                # (the picker's views are kept apart from the preview's)
                views = self.picker_live if parts[1] in self.picker_live.views else self.live
                self.send_file(views.file(parts[1], parts[2:]))
            elif not self.allowed(query):
                raise Fault("Not from this program's page", 403)
            elif parts == ["check"]:

                # The lyric drum alone, for the lyrics check: the page with
                # the player's drum code in it
                with open(os.path.join(HERE, "mvg_check.html"), encoding="utf-8") as fh:
                    page = fh.read()

                with open(mvg_drum.find_lyrics_js(None), encoding="utf-8") as fh:
                    page = page.replace("/*LYRICS_JS*/", fh.read())

                self.reply(200, page.encode("utf-8"), "text/html; charset=utf-8")
            elif parts == ["lights"]:

                # The beat lights alone, live with the song: the page with
                # what draws the lights in the video in it
                with open(os.path.join(HERE, "mvg_lights.html"), encoding="utf-8") as fh:
                    page = fh.read().replace("/*LIGHTS_JS*/", mvg_drum.lights_js())

                self.reply(200, page.encode("utf-8"), "text/html; charset=utf-8")
            elif parts == ["api", "state"]:
                self.reply(200, {"songs": self.library.songs(), "schema": SCHEMA,
                                 "sceneLooks": mvg_drum.SCENE_LOOKS, "names": self.other_names(),
                                 "groups": [{"name": n, "when": rule} for n, rule, _ in GROUPS] +
                                           [{"name": "Advanced", "when": None}],
                                 "builtin": BUILTIN, "presets": video_presets(),
                                 "posterPresets": poster_presets(),
                                 "last": clean_settings(read_json(os.path.join(CONFIG, "last.json"), {}), True),
                                 "root": self.library.root, "templates": templates(),
                                 "stale": stale()})
            elif parts == ["api", "events"]:
                self.events()
            elif parts == ["api", "avatars"]:
                self.reply(200, avatars())
            elif len(parts) == 2 and parts[0] == "avatarfile":
                name = os.path.basename(parts[1])
                path = os.path.join(mvg_drum.AVATARS, name)

                if not name or name.startswith(".") or not os.path.isfile(path):
                    raise Fault("No such picture", 404)

                self.send_file(path)
            elif parts == ["api", "fonts"]:
                fresh = bool((query.get("fresh") or [""])[0])
                self.reply(200, {"fonts": fonts(fresh), "version": FONTS["version"],
                                 "favourites": favourite_fonts()})
            elif parts == ["api", "brief"]:
                self.reply(200, self.library.brief((query.get("id") or [""])[0]))
            elif parts == ["api", "info"]:
                self.reply(200, self.library.info((query.get("id") or [""])[0]))
            elif parts == ["api", "song"]:
                self.reply(200, self.library.detail((query.get("id") or [""])[0]))
            elif parts == ["api", "job"]:
                job = Job.jobs.get((query.get("id") or [""])[0])

                if not job:
                    raise Fault("No such job", 404)

                self.reply(200, job.report())
            elif parts == ["api", "stems"]:
                self.reply(200, mvg_stems.programs())
            elif parts == ["api", "clean"]:
                self.reply(200, cleaner())
            elif len(parts) == 3 and parts[0] == "cleaned":
                folder = self.library.folder(parts[1])
                name = mvg_clean.REMOVED if parts[2] == "removed" else mvg_clean.CLEANED
                path = mvg_clean.cleaned_file(folder, mvg_drum.first_file(folder, "audio"), name)

                if not path:
                    raise Fault("No cleaned sound", 404)

                self.send_file(stem_sound(path))
            elif len(parts) == 3 and parts[0] == "stem":
                path = mvg_stems.stem_files(self.library.folder(parts[1])).get(parts[2])

                if not path:
                    raise Fault("No such stem", 404)

                self.send_file(stem_sound(path))
            elif len(parts) == 3 and parts[0] == "media":
                self.send_file(self.library.file(parts[1], parts[2]))
            elif len(parts) == 3 and parts[0] == "thumb":
                self.send_file(self.thumb(parts[1], parts[2]))
            elif len(parts) == 2 and parts[0] == "fontfile" and parts[1].isdigit():

                # Only a file of the font list, by its number there
                number = int(parts[1])

                if number >= len(FONTS["files"]) or not os.path.isfile(FONTS["files"][number]):
                    raise Fault("No such font file", 404)

                self.send_file(FONTS["files"][number])
            else:
                raise Fault("Nothing here", 404)
        except Fault as err:
            self.reply(err.status, {"error": str(err)})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        """Everything that changes or starts something."""

        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        what = url.path
        lib = self.library

        try:

            if not self.allowed(query):

                # The body unread would be taken for the next request
                self.close_connection = True
                raise Fault("Not from this program's page", 403)

            if what == "/api/avatar-add":
                size = int(self.headers.get("Content-Length") or 0)
                self.close_connection = True
                name = add_avatar((query.get("name") or [""])[0], self.rfile.read, size)
                self.close_connection = False
                self.reply(200, dict(avatars(), added=name))

                return

            if what == "/api/font":
                size = int(self.headers.get("Content-Length") or 0)
                self.close_connection = True
                added = add_font((query.get("name") or [""])[0], self.rfile.read, size)
                self.close_connection = False
                self.reply(200, {"added": added, "fonts": fonts(), "version": FONTS["version"],
                                 "favourites": favourite_fonts()})

                return

            if what == "/api/upload":
                self.reply(200, self.upload(query))
                return

            body = self.body()
            song = body.get("song")

            if what == "/api/fetch":
                link = str(body.get("link") or "").strip()

                if not link:
                    raise Fault("Paste a Mureka song link first")

                cmd = [sys.executable, os.path.join(HERE, "mvg_song.py"), link, "--songs", lib.root]

                if body.get("refresh"):
                    cmd.append("--refresh")

                self.reply(200, Job("fetch", "", cmd).report())
            elif what == "/api/analyse":
                self.reply(200, start_analysis(song, lib.folder(song)).report())
            elif what == "/api/stems":
                self.reply(200, start_stems(song, lib.folder(song)).report())
            elif what == "/api/clean":
                self.reply(200, start_clean(song, lib.folder(song), body).report())
            elif what == "/api/clean-delete":
                self.reply(200, remove_cleaned(song, lib.folder(song)))
            elif what == "/api/stems-use":
                self.reply(200, use_stems_program(body))
            elif what == "/api/stems-delete":
                self.reply(200, remove_stems(song, lib.folder(song)))
            elif what == "/api/remember":
                lib.remember(song, body)
                self.reply(200, {"ok": True})
            elif what == "/api/avatar-delete":
                remove_avatar(str(body.get("name") or ""))
                self.reply(200, avatars())
            elif what == "/api/avatar-rule":
                set_avatar_rule(str(body.get("creator") or ""), str(body.get("name") or ""))
                self.reply(200, avatars())
            elif what == "/api/published":
                self.reply(200, lib.publish(song, body.get("published")))
            elif what == "/api/youtube":
                self.reply(200, lib.youtube(song, body.get("link")))
            elif what == "/api/delete":
                self.reply(200, lib.remove(song))
            elif what == "/api/rename":
                self.reply(200, lib.rename(song, body.get("title")))
            elif what == "/api/oldvideos":
                self.reply(200, lib.old_videos_do(song, body.get("do")))
            elif what == "/api/command":
                cmd, _ = lib.command(song, body, self.render_extra(song, body))
                self.reply(200, {"command": say(cmd)})
            elif what == "/api/poster":
                self.make_poster(song, body)
            elif what == "/api/poster-save":
                body["avatar"] = pinned_avatar(lib.folder(song), body.get("avatar"))
                done = self.save_poster(song, body)
                lib.pin_avatar(song, body["avatar"])
                self.reply(200, dict(done, avatar=body["avatar"]))
            elif what == "/api/lights":
                self.reply(200, self.lights(song, body))
            elif what == "/api/preview":
                self.make_preview(song, body)
            elif what == "/api/live":
                self.reply(200, self.make_live(song, body))
            elif what == "/api/render":
                body["avatar"] = pinned_avatar(lib.folder(song), body.get("avatar"))
                extra = self.render_extra(song, body)
                cmd, _ = lib.command(song, body, extra)
                name = os.path.basename(extra[-1])
                lib.remember(song, body)
                start = max(0.0, float(body.get("start") or 0))
                duration = max(0.0, float(body.get("duration") or 0))
                job = Job("render", song, cmd, lambda job: lib.note_render(song, name, job, start, duration))
                self.reply(200, dict(job.report(), avatar=body["avatar"]))
            elif what == "/api/stop":
                job = Job.jobs.get(str(body.get("id") or ""))

                if job:
                    job.stop()

                self.reply(200, {"ok": True})
            elif what == "/api/lyrics":
                path = os.path.join(lib.folder(song), "lyrics.txt")

                if body.get("reset"):

                    with open(os.path.join(lib.folder(song), "song.json"), encoding="utf-8") as fh:
                        mvg_song.write_lyrics_txt(json.load(fh), path)
                else:

                    with open(path + ".part", "w", encoding="utf-8") as fh:
                        fh.write(str(body.get("text") or "").replace("\r\n", "\n").rstrip("\n") + "\n")

                    os.replace(path + ".part", path)

                with open(path, encoding="utf-8") as fh:
                    self.reply(200, {"lyrics": fh.read()})
            elif what == "/api/delete":
                path = lib.file(song, body.get("name"))
                mine = [f for f in lib.detail(song)["files"] if f["name"] == os.path.basename(path)]

                # Mureka's files and the song's own stay
                if not mine or mine[0]["origin"] == "mureka" or mine[0]["name"] in ("lyrics.txt", "mvg.json"):
                    raise Fault("That file belongs to the song and stays")

                os.remove(path)
                self.reply(200, {"ok": True})
            elif what == "/api/font-favourite":
                self.reply(200, {"favourites": favourite_font(body.get("name"), bool(body.get("on")))})
            elif what == "/api/template":
                name = " ".join(str(body.get("name") or "").split())[:60]
                kept = templates()

                if not name:
                    raise Fault("Give the template a name")

                if body.get("delete"):
                    kept.pop(name, None)
                else:
                    kept[name] = clean_template(body)

                write_json(TEMPLATES, kept)
                self.reply(200, {"templates": kept})
            elif what == "/api/template-apply":
                template = templates().get(str(body.get("name") or ""))
                parts = [p for p in body.get("parts") or [] if p in TEMPLATE_PARTS]

                if not template:
                    raise Fault("No such template", 404)

                ids = [str(i) for i in body.get("songs") or []]

                # Every song checked before any is changed
                for one in ids:
                    lib.folder(one)

                for one in ids:
                    lib.apply_template(one, template, parts)

                self.reply(200, {"songs": ids})
            elif what == "/api/template-undo":
                back = [str(i) for i in body.get("songs") or [] if lib.undo_template(str(i))]
                self.reply(200, {"songs": back})
            elif what == "/api/poster-preset":
                name = " ".join(str(body.get("name") or "").split())[:60]
                kept = poster_presets()

                if not name:
                    raise Fault("Give the preset a name")

                if body.get("delete"):
                    kept.pop(name, None)
                else:
                    kept[name] = poster_look(body.get("poster"))

                write_json(POSTER_PRESETS, kept)
                self.reply(200, {"posterPresets": kept})
            elif what == "/api/preset":
                name = " ".join(str(body.get("name") or "").split())[:60]
                presets = read_json(os.path.join(CONFIG, "presets.json"), {})

                if not name or name in BUILTIN:
                    raise Fault("Give the preset a name of its own")

                if body.get("delete"):
                    presets.pop(name, None)
                else:
                    presets[name] = clean_settings(body.get("settings"), True)

                write_json(os.path.join(CONFIG, "presets.json"), presets)
                self.reply(200, {"presets": presets})
            else:
                raise Fault("Nothing here", 404)
        except Fault as err:
            self.reply(err.status, {"error": str(err)})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def render_extra(self, song, body):
        """The arguments of a render beyond the settings: its part of the
        song and the file it makes, the last one."""

        lib = self.library
        info = lib.summary(song)
        name = os.path.basename(str(body.get("output") or "")).strip() or mvg_drum.slug(info["title"]) + ".mp4"
        name = re.sub(r"[^\w .()+,-]", "", name, flags=re.UNICODE).strip() or "video.mp4"

        if not name.lower().endswith(".mp4"):
            name = os.path.splitext(name)[0] + ".mp4"

        # Never over the song's own files
        if name in KNOWN or os.path.splitext(name)[0] in ("cover", "audio", "avatar"):
            raise Fault("Choose another name for the video than " + name)

        extra = []
        start = max(0.0, float(body.get("start") or 0))
        duration = max(0.0, float(body.get("duration") or 0))

        if start:
            extra.append("--start=%g" % start)

        if duration:
            extra.append("--duration=%g" % duration)

        settings = clean_settings(body.get("settings"))

        if "size" in settings:
            extra.append("--size=%dx%d" % frame_size(settings))

        return extra + ["-o", os.path.join(lib.folder(song), name)]

    def make_poster(self, song, body):
        """The song's thumbnail as its settings make it, as a PNG, with
        YouTube's length badge over it when asked for."""

        path = self.library.folder(song)
        badge = re.sub(r"[^0-9:]", "", str(body.get("badge") or ""))[:8]
        poster = clean_poster(body.get("poster"), path)
        cmd = poster_command(path, poster, badge)
        avatar = avatar_file(path, poster["avatarPick"] or body.get("avatar"))
        cmd += ["--avatar=" + avatar] if avatar else []
        started = time.time()
        said = []
        png = self.poster_preview.make(cmd, said)

        # The colours it was drawn in, the worked out ones for the page to
        # show in the colour wells left to the program
        used = re.findall(r"^colours (\{.*\})$", "".join(said), re.M)
        parts = re.findall(r"^parts (\{.*\})$", "".join(said), re.M)
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(png)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-MVG-Seconds", "%.1f" % (time.time() - started))
        self.send_header("X-MVG-Colours", used[-1] if used else "{}")
        self.send_header("X-MVG-Parts", parts[-1] if parts else "{}")
        self.end_headers()
        self.wfile.write(png)

    def save_poster(self, song, body):
        """The thumbnail into the song's folder: poster.jpg, or with
        variants one file per layout for YouTube's thumbnail test."""

        path = self.library.folder(song)
        poster = clean_poster(body.get("poster"), path)
        layouts = list(mvg_poster.LAYOUTS) if body.get("variants") else [poster["layout"]]
        cmd = poster_command(path, poster, "", layouts) + ["-o", os.path.join(path, "poster.jpg")]
        avatar = avatar_file(path, poster["avatarPick"] or body.get("avatar"))
        cmd += ["--avatar=" + avatar] if avatar else []
        done = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)

        if done.returncode:
            lines = [ln for ln in done.stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
            raise Fault("\n".join(lines[-4:]) or "The thumbnail failed", 500)

        names = ["poster.jpg"] if len(layouts) == 1 else ["poster-%s.jpg" % name for name in layouts]

        return {"files": [{"name": n, "size": os.path.getsize(os.path.join(path, n))} for n in names]}

    def make_preview(self, song, body):
        """One frame of the video as the settings make it, as a PNG. For
        the picker of a picture's part (picker in the request) it is made
        apart from the preview's own: the two are asked for at the same
        time, and neither is to stop the other."""

        maker = self.picker_preview if body.get("picker") else self.preview
        settings = clean_settings(body.get("settings"))
        w, h = frame_size(settings)
        height = max(180, min(h, int(body.get("height") or 720)))
        width = max(2, round(w * height / h / 2) * 2)
        at = max(0.0, float(body.get("time") or 0))

        # Where the beat lights are in this frame, for the live view of
        # the lights alone: written beside the picture and sent with it
        places = tempfile.NamedTemporaryFile(prefix="lights-", suffix=".json", dir=maker.folder, delete=False)
        places.close()
        cmd, _ = self.library.command(song, body, ["--snapshot=%.3f" % at, "--size=%dx%d" % (width, height),
                                                   "--layout=" + places.name]
                                      + (["--no-camera"] if body.get("still") else []), height / h)
        started = time.time()
        analysis_wait(song)

        try:
            png = maker.make(cmd)
            layout = read_json(places.name, None)
        finally:
            os.unlink(places.name)

        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(png)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-MVG-Seconds", "%.1f" % (time.time() - started))
        self.send_header("X-MVG-Lights", json.dumps(layout))
        self.end_headers()
        self.wfile.write(png)

    def make_live(self, song, body):
        """The whole video's page for the view that follows the song, at
        the preview's size: its address and the video's frame rate. For the
        picker of a picture's part (picker in the request) it is made apart
        from the preview's own, as the two are asked for at the same time
        and neither is to stop the other."""

        maker = self.picker_live if body.get("picker") else self.live
        settings = clean_settings(body.get("settings"))
        w, h = frame_size(settings)
        height = max(180, min(h, int(body.get("height") or 720)))
        width = max(2, round(w * height / h / 2) * 2)
        cmd, _ = self.library.command(song, body, ["--size=%dx%d" % (width, height)], height / h)
        started = time.time()
        analysis_wait(song)
        name, said = maker.make(cmd)

        return dict(said, url="/live/%s/frame.html" % name, seconds=round(time.time() - started, 1))

    def lights(self, song, body):
        """For the live view of the beat lights alone: their settings as
        the video's page gets them, and the song's kept beats (None while
        they are not found: the next preview finds them)."""

        path = self.library.folder(song)
        cmd, _ = self.library.command(song, body, [], 1.0)

        try:
            opts = mvg_drum.build_parser().parse_args(cmd[2:])
        except SystemExit:
            raise Fault("The settings are not understood", 400)

        audio = mvg_drum.first_file(path, "audio")
        kept = mvg_drum.load_analysis(path, audio) if audio else None

        # The cover as the video takes it, for keyframes that go round
        # with its video (--beats-keys-loop video)
        try:
            opts.cover = opts.cover or mvg_drum.cover_file(path, opts.still_cover)
        except SystemExit:
            opts.cover = None

        opts.stems_missed = []
        heard = mvg_drum.heard_track(opts, path, kept, False) if kept else None

        return {"beats": mvg_drum.beats_cfg(opts), "track": heard["beats"] if heard else None,
                "tune": heard["tune"] if heard else []}

    def upload(self, query):
        """A picture or video of one's own into the song's folder. The body
        is the file itself, written as it comes."""

        size = int(self.headers.get("Content-Length") or 0)
        self.close_connection = True
        folder = self.library.folder((query.get("song") or [""])[0])
        name = os.path.basename((query.get("name") or [""])[0].replace("\\", "/"))
        stem, ext = os.path.splitext(name)
        stem = mvg_song.safe_name(stem) or "cover"
        ext = ext.lower()

        if ext not in PICTURES + VIDEOS:
            raise Fault("A cover is a picture (%s) or a video (%s)" % (" ".join(PICTURES), " ".join(VIDEOS)))

        if size <= 0:
            raise Fault("The file is empty")

        # Mureka's own file names stay Mureka's
        if stem in ("cover", "cover-mureka", "avatar", "audio", "snapshot") or stem.startswith("poster"):
            stem = "my-" + stem

        name = stem + ext
        path = os.path.join(folder, name)
        left = size

        with open(path + ".part", "wb") as fh:

            while left > 0:
                chunk = self.rfile.read(min(left, 1024 * 1024))

                if not chunk:
                    break

                fh.write(chunk)
                left -= len(chunk)

        if left:
            os.remove(path + ".part")
            raise Fault("The upload was cut short")

        os.replace(path + ".part", path)
        self.close_connection = False

        return {"name": name}

    def thumb(self, song, name):
        """A small picture of a picture or of a video's first frame, made
        once and kept in the cache."""

        path = self.library.file(song, name)
        mark = "%s-%s-%d-%d.jpg" % (song[:40], mvg_song.safe_name(name), os.path.getmtime(path),
                                    os.path.getsize(path))
        small = os.path.join(CACHE, "thumbs", mark)

        if not os.path.exists(small):
            os.makedirs(os.path.dirname(small), exist_ok=True)
            done = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-frames:v", "1", "-vf",
                                   "scale=-2:240:flags=area", "-q:v", "4", small + ".part.jpg"],
                                  stdin=subprocess.DEVNULL)

            if done.returncode != 0 or not os.path.exists(small + ".part.jpg"):
                raise Fault("No picture in " + name, 404)

            os.replace(small + ".part.jpg", small)

        return small

    def send_file(self, path):
        """A file, or the part of it a player asks for when seeking."""

        size = os.path.getsize(path)
        start, end, status = 0, size - 1, 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")

        if m and (m.group(1) or m.group(2)):

            if m.group(1):
                start = int(m.group(1))
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))

            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            status = 206

        self.send_response(status)
        self.send_header("Content-Type", mimetypes.guess_type(path)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "private, max-age=3600")

        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))

        self.end_headers()
        left = end - start + 1

        with open(path, "rb") as fh:
            fh.seek(start)

            while left > 0:
                chunk = fh.read(min(left, 256 * 1024))

                if not chunk:
                    break

                self.wfile.write(chunk)
                left -= len(chunk)


def show_page(url, seen):
    """Open the page in the browser, unless a tab from an earlier run has
    it open: that one connects again within a second or two and loads
    itself anew, and a second tab beside it would only invite working in
    the wrong one."""

    if seen.wait(2.5):
        print("the page is open in the browser already: that tab has loaded itself anew", file=sys.stderr)
    else:
        webbrowser.open(url)


def main():
    """Command line entry point."""

    p = argparse.ArgumentParser(description="Graphical front end to mvg_drum.py, in the browser")
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("--songs", default="songs", metavar="DIR",
                   help="the folder the song folders are in and fetched into (default songs)")
    p.add_argument("--port", type=int, default=8765, help="port to serve on (default 8765, the next free one if taken)")
    p.add_argument("--host", default="127.0.0.1",
                   help="address to serve on (default 127.0.0.1: this computer only). On another address the "
                        "page opens only with the key in the address that is printed")
    p.add_argument("--no-browser", action="store_true", help="only print the address, open no browser")
    args = p.parse_args()

    for tool in ("ffmpeg", "ffprobe"):

        if not shutil.which(tool):
            sys.exit("%s is needed, see the README for what to install" % tool)

    os.makedirs(args.songs, exist_ok=True)

    if not os.path.exists(PAGE):
        sys.exit("mvg_gui.html must be next to mvg_gui.py")

    update_kept()
    Handler.library = Library(args.songs)
    Handler.preview = Preview()
    Handler.picker_preview = Preview()
    Handler.poster_preview = Preview()
    Handler.live = LiveView()
    Handler.picker_live = LiveView()
    Handler.local = args.host in ("127.0.0.1", "localhost", "::1")
    server = None

    for port in list(range(args.port, args.port + 20)) + [0]:

        try:
            server = Server((args.host, port), Handler)
            break
        except OSError:
            continue

    if not server:
        sys.exit("No free port from %d on" % args.port)

    url = "http://%s:%d/" % ("127.0.0.1" if Handler.local else args.host, server.server_address[1])

    if not Handler.local:
        url += "?k=" + KEY

    print("mvg is at %s\nsongs in %s\nCtrl+C here stops it" % (url, Handler.library.root), file=sys.stderr)

    server.seen = threading.Event()

    if not args.no_browser:
        threading.Thread(target=show_page, args=(url, server.seen), daemon=True).start()

    try:
        server.serve_forever()
    finally:

        # Renders and fetches under way stop with the program
        for job in list(Job.jobs.values()):
            job.stop()

        shutil.rmtree(Handler.preview.folder, ignore_errors=True)
        shutil.rmtree(Handler.picker_preview.folder, ignore_errors=True)
        shutil.rmtree(Handler.live.folder, ignore_errors=True)
        shutil.rmtree(Handler.picker_live.folder, ignore_errors=True)


if __name__ == "__main__":

    # Ctrl+C and kill: a short note instead of a traceback, and what is
    # running is stopped
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
        sys.exit(130)
