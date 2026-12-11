#!/usr/bin/env python3
"""
A YouTube thumbnail for a song: its cover, its title in large type and the
creator's picture, drawn by headless Chromium from mvg_poster.html and
saved as a JPEG YouTube takes (1280x720, under 2 MB).

  mvg_poster.py songs/<id>-<title>
  mvg_poster.py songs/<id>-<title> --layout full,split,title

Three layouts: full (the picture fills the frame, the title over it),
split (the sharp cover on the right, the title on the left, a blurred
backdrop) and title (the title alone over the blurred cover). Several at
once make one file each, as variants for YouTube's thumbnail test.

The design follows what YouTube and thumbnail designers advise: one
subject, a few words in large bold type with strong contrast, and nothing
that matters in the bottom right corner, where YouTube shows the length of
the video.
"""

import argparse
import atexit
import base64
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error

import mvg_drum
import mvg_version

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "mvg_poster.html")
LAYOUTS = ("full", "split", "title")
STYLES = ("bold", "neon", "glow", "clean")
BYLINE = ("below", "above", "avatar", "top-left", "top-right", "bottom-left", "bottom-right")
CORNERS = ("auto", "bottom-left", "top-left", "top-right", "bottom-right")
RINGS = ("glow", "solid", "metal", "none")

# YouTube refuses a thumbnail of 2 MB or more
MAX_BYTES = 2 * 1024 * 1024 - 16 * 1024

# Work folders and Chromium processes to clean up however the run ends
WORK = []
PROCS = []


def cleanup():
    """Stop Chromium and remove the work folders."""

    for proc in PROCS:

        if proc.poll() is None:
            proc.kill()

    for path in WORK:
        shutil.rmtree(path, ignore_errors=True)


def layouts(text):
    """--layout: one or several of full, split and title, comma separated."""

    out = []

    for part in text.replace(" ", "").split(","):

        if part not in LAYOUTS:
            raise argparse.ArgumentTypeError("%r: use %s, or several of them like full,split" % (part, ", ".join(LAYOUTS)))

        if part not in out:
            out.append(part)

    return out


def frame_size(text):
    """--size: WxH in 16:9, at least 640 wide."""

    try:
        w, h = (int(v) for v in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("%r: give the size as WxH, like 1280x720" % text)

    if w < 640 or abs(w / h - 16 / 9) > 0.01:
        raise argparse.ArgumentTypeError("%r: YouTube wants 16:9, at least 640 wide (1280x720 is best)" % text)

    return w, h


def unit(text):
    """A number from 0 to 1."""

    v = float(text)

    if not 0 <= v <= 1:
        raise argparse.ArgumentTypeError("%s: give a number from 0 to 1" % text)

    return v


def bend_amount(text):
    """--arch: from -1 to 1."""

    v = float(text)

    if not -1 <= v <= 1:
        raise argparse.ArgumentTypeError("%s: give a bend from -1 to 1" % text)

    return v


def build_parser():
    """The command line, also read by the front end."""

    p = argparse.ArgumentParser(description="A YouTube thumbnail for a song folder")
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("folder", help="the song's folder (songs/<id>-<title>)")
    p.add_argument("-o", "--output",
                   help="the file to write, .jpg or .png (default poster.jpg in the folder; with several layouts "
                        "poster-<layout>.jpg)")
    p.add_argument("--layout", type=layouts, default=["full"], metavar="LAYOUTS",
                   help="full: the picture fills the frame, the title over it (default); split: the sharp cover "
                        "on the right, the title on the left; title: the title alone over the blurred cover. "
                        "Several, comma separated, make one file each")
    p.add_argument("--style", choices=STYLES, default="bold",
                   help="the title's look: bold (solid colour, thick outline, block shadow; default), neon "
                        "(glowing tube), glow (warm white with a coloured halo), clean (white, soft shadow)")
    p.add_argument("--text", help="the big text (default the song's title); 3 to 5 words read best")
    p.add_argument("--line", default="", help="a short line above the big text, such as Lyric video")
    p.add_argument("--artist", help="the name after 'by' (default the song's artist)")
    p.add_argument("--no-artist", action="store_true", help="no 'by' line")
    p.add_argument("--avatar", help="the creator's round picture (default: the picture of your own set for the "
                                    "song's creator, else avatar.* in the song folder, else Mureka's)")
    p.add_argument("--no-avatar", action="store_true", help="no round picture of the creator")
    p.add_argument("--avatar-size", type=float, default=122.0, metavar="PX",
                   help="the creator's picture across, px of 1280x720 (default 122)")
    p.add_argument("--avatar-position", choices=CORNERS, default="auto",
                   help="its corner: auto (bottom left, top left when the words take the bottom; default), or "
                        "one named. bottom-right is under YouTube's length badge")
    p.add_argument("--avatar-right", type=float, default=0.0, metavar="PX",
                   help="move the creator's picture right from its corner, px of 1280x720; less than 0 moves it "
                        "left (default 0). The words keep the room they have with it in its corner")
    p.add_argument("--avatar-down", type=float, default=0.0, metavar="PX",
                   help="move it down, px (less than 0: up)")
    p.add_argument("--avatar-zoom", type=float, default=1.0, metavar="ZOOM",
                   help="the picture in its circle: 1 fills it (default), less shows more of the picture with "
                        "the fill colour around it, more comes closer; 0.4 - 3")
    p.add_argument("--avatar-x", type=float, default=0.0, metavar="PERCENT",
                   help="move the picture in its circle right, %% of the circle (less than 0: left)")
    p.add_argument("--avatar-y", type=float, default=0.0, metavar="PERCENT",
                   help="move it down, %% of the circle (less than 0: up)")
    p.add_argument("--avatar-mirror", action="store_true", help="the picture mirrored, facing the other way")
    p.add_argument("--avatar-back", type=mvg_drum.colour, metavar="COLOUR",
                   help="the colour around a zoomed out picture, #rrggbb (default the colour of its edges)")
    p.add_argument("--ring-style", choices=RINGS, default="glow",
                   help="the ring around it: glow (its colour, glowing; default), solid, metal (shaded as lit "
                        "from --light), none")
    p.add_argument("--ring-color", type=mvg_drum.colour, metavar="COLOUR",
                   help="the ring's colour as #rrggbb (default the words' colour, else from the cover)")
    p.add_argument("--ring-width", type=float, default=5.0, metavar="PX",
                   help="the ring's width, px of 1280x720 (default 5)")
    p.add_argument("--ring-light", type=unit, default=0.7, metavar="STRENGTH",
                   help="metal ring: how strongly it is lit, 0 flat - 1 dark against bright (default 0.7)")
    p.add_argument("--title-light", type=unit, default=0.0, metavar="STRENGTH",
                   help="light the big words from --light, a hint of depth: a highlight on the letters' edges "
                        "facing it and a shade on the far ones, 0 (none, default) - 1")
    p.add_argument("--light", type=float, default=315.0, metavar="DEGREES",
                   help="where the light comes from: 0 top, 90 right, 180 bottom, 270 left (default 315, top "
                        "left). Shades a metal ring; shadows fall the other way")
    p.add_argument("--cover-radius", type=float, default=10.0, metavar="PX",
                   help="split layout: how round the cover's corners are, px of 1280x720, 0 square - 270 a "
                        "circle (default 10)")
    p.add_argument("--cover-size", type=float, default=0.76, metavar="PART",
                   help="split layout: the cover's side as part of the picture's height, 0.2 - 1.2 (default "
                        "0.76). It grows and shrinks around its middle, the words stay as they are")
    p.add_argument("--cover-right", type=float, default=0.0, metavar="PX",
                   help="split layout: move the cover right from its place, px of 1280x720; less than 0 moves "
                        "it left (default 0). The words stay where they are")
    p.add_argument("--cover-down", type=float, default=0.0, metavar="PX",
                   help="split layout: move the cover down, px (less than 0: up)")
    p.add_argument("--cover-shadow", type=unit, default=0.6, metavar="DARKNESS",
                   help="split layout: darkness of the shadow under the cover, 0 (none) - 1 (default 0.6)")
    p.add_argument("--cover-shadow-size", type=float, default=30.0, metavar="PX",
                   help="how far that shadow spreads, its blur, px of 1280x720 (default 30)")
    p.add_argument("--cover-shadow-distance", type=float, default=10.0, metavar="PX",
                   help="how far it falls from the cover, away from --light, px of 1280x720 (default 10)")
    p.add_argument("--color", type=mvg_drum.colour, metavar="COLOUR",
                   help="the title's colour as #rrggbb (default: from the cover)")
    p.add_argument("--fill-color", type=mvg_drum.colour, metavar="COLOUR",
                   help="the letters' own colour where the look has one: neon's tube core (near white), glow's "
                        "letters (warm white), clean's letters (white); bold's letters are --color")
    p.add_argument("--edge-color", type=mvg_drum.colour, metavar="COLOUR",
                   help="bold: the outline and block shadow (default the letters' colour, darker); clean: the "
                        "shadow (black)")
    p.add_argument("--font", help="font family, as CSS names it (default the first installed of Anton, Barlow Condensed, "
                        "Archivo Black, Barlow and Noto Sans)")
    p.add_argument("--font-file", help="a font file of your own (.ttf, .otf, .woff2) for the title")
    p.add_argument("--caps", action="store_true", help="the big text in capitals")
    p.add_argument("--arch", type=bend_amount, default=0.0, metavar="BEND",
                   help="bend the big words along an arc, 0 - 1 like a rainbow (the ends lower), 0 - -1 like a "
                        "smile; 0.4 is a gentle arch (default 0, straight)")
    p.add_argument("--lines", type=int, choices=range(1, 5), default=0, metavar="N",
                   help="at most this many lines of big words, 1 - 4 (default: 2, or 3 and 4 where the layout "
                        "has room); 1 keeps the title on one line, as an arch usually wants")
    p.add_argument("--rows", type=int, choices=range(1, 5), default=0, metavar="N",
                   help="the big words on exactly this many rows, 1 - 4 (default: as few as they fit best in, "
                        "--lines at most). The breaks fall between the words where the rows come out most alike "
                        "in width, so the words are as large as that number of rows lets them be; a title of "
                        "fewer words has a row for each word")
    p.add_argument("--text-scale", type=float, default=1.0, metavar="PART",
                   help="the big words' size as part of the largest that fits, 0.3 - 2 (default 1), on the "
                        "lines they have at their largest; above 1 they are larger than the layout has room for "
                        "and reach past it")
    p.add_argument("--text-x", type=float, default=0.0, metavar="PX",
                   help="move the words right, px of 1280x720; less than 0 moves them left (default 0)")
    p.add_argument("--text-y", type=float, default=0.0, metavar="PX",
                   help="move the words down, px of 1280x720; less than 0 moves them up (default 0)")
    p.add_argument("--artist-position", choices=BYLINE, default="below",
                   help="where the 'by' line goes: below or above the big words (default below), beside the "
                        "creator's picture, or in a corner. bottom-right is under YouTube's length badge. It "
                        "takes no room from the big words: --artist-x and --artist-y move it where it is in "
                        "the way of something")
    p.add_argument("--artist-size", type=float, default=0.0, metavar="PX",
                   help="the 'by' line's text size, px of 1280x720 (default: from the big words' size)")
    p.add_argument("--artist-font", help="the 'by' line's font family, as CSS names it (default Noto Sans)")
    p.add_argument("--artist-weight", type=int, choices=range(100, 1000, 100), default=700, metavar="WEIGHT",
                   help="the 'by' line's weight, 100 thin - 900 black (default 700, bold)")
    p.add_argument("--artist-caps", action="store_true", help="the 'by' line in capitals")
    p.add_argument("--artist-color", type=mvg_drum.colour, metavar="COLOUR",
                   help="the 'by' line's colour as #rrggbb (default white)")
    p.add_argument("--artist-shadow", type=unit, default=0.85, metavar="DARKNESS",
                   help="darkness of the 'by' line's shadow, 0 (none) - 1 (default 0.85)")
    p.add_argument("--artist-shadow-color", type=mvg_drum.colour, metavar="COLOUR",
                   help="its shadow's colour as #rrggbb (default black)")
    p.add_argument("--artist-shadow-size", type=float, default=0.0, metavar="PX",
                   help="how soft and wide its shadow is, px of 1280x720 (default: a quarter of the text size)")
    p.add_argument("--artist-shadow-distance", type=float, default=0.0, metavar="PX",
                   help="how far its shadow falls, away from --light, px (default: a little straight down)")
    p.add_argument("--artist-x", type=float, default=0.0, metavar="PX",
                   help="move the 'by' line right from its place, px (less than 0: left); over or under the "
                        "big words it moves alone")
    p.add_argument("--artist-y", type=float, default=0.0, metavar="PX",
                   help="move it down, px (less than 0: up)")
    p.add_argument("--cover", help="the picture (or video) to use, default the song's cover picture")
    p.add_argument("--at", type=float, default=0.0, metavar="SECONDS",
                   help="with a video: the moment to take the picture from (default its start)")
    p.add_argument("--x", type=unit, default=0.5, help="full layout: which part of the picture shows across, 0 "
                   "left, 0.5 middle (default), 1 right")
    p.add_argument("--y", type=unit, default=0.5, help="the same up and down, 0 top, 0.5 middle, 1 bottom")
    p.add_argument("--zoom", type=float, default=1.0, help="enlarge the picture, 1 (default) to 3")
    p.add_argument("--dim", type=unit, default=0.45,
                   help="how much the picture behind the text is darkened, 0 - 1 (default 0.45)")
    p.add_argument("--align", choices=["auto", "left", "center", "right"], default="auto",
                   help="the words' lines, wrapped, lined up on the left, in the middle or on the right; auto "
                        "(default) as the layout has them: on the left beside the cover and along the bottom, "
                        "in the middle across the top and for the words alone")
    p.add_argument("--text-position", choices=["top", "bottom"], default="top",
                   help="full layout: the title across the top (default) or along the bottom")
    p.add_argument("--size", type=frame_size, default=(1280, 720), help="WxH (default 1280x720, YouTube's own)")
    p.add_argument("--badge", default="", metavar="TEXT",
                   help="draw YouTube's length badge, such as 3:43, to see what it covers; for checking only, "
                        "not for upload")
    p.add_argument("--chrome", help="Chromium binary (default: found on PATH)")
    p.add_argument("--no-sandbox", action="store_true", help="run Chromium without its sandbox (as root)")

    return p


def picture_of(path, at, work):
    """The picture to draw from: a still as it is, a video's picture at a
    moment written out as PNG."""

    if os.path.splitext(path)[1].lower() not in mvg_drum.VIDEO_TYPES:
        return path

    out = os.path.join(work, "frame.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % max(0.0, at), "-i", path, "-frames:v", "1",
                    out], check=True)

    if not os.path.exists(out):
        sys.exit("%s has no picture at %.2f s" % (path, at))

    return out


def edge_colour(path):
    """The average colour along a picture's edges: what fills the circle
    around a zoomed out avatar, so it seems to go on."""

    if not path:
        return [0, 0, 0]

    try:
        edges = mvg_drum.edge_colours(path, n=16)
    except (OSError, subprocess.CalledProcessError):
        return [0, 0, 0]

    cols = [c for side in edges.values() for c in side]

    return [round(sum(c[k] for c in cols) / len(cols)) for k in range(3)]


def font_face(path):
    """A font file of one's own as an @font-face the page loads first."""

    if not path:
        return ""

    if not os.path.isfile(path):
        sys.exit("No font file %s" % path)

    return "@font-face { font-family: 'Poster Own'; src: url('file://%s'); font-weight: 100 900; }" % (
        os.path.abspath(path).replace("'", "%27"))


def config(opts, layout, picture, avatar, info):
    """What the page draws."""

    title, artist, _ = info

    def url(path):
        return "file://" + os.path.abspath(path) if path else ""

    font = opts.font

    if opts.font_file:
        font = "'Poster Own', " + (opts.font or "sans-serif")

    return {
        "width": opts.size[0], "height": opts.size[1], "layout": layout, "style": opts.style,
        "text": " ".join((opts.text if opts.text is not None else title or "").split()),
        "line": " ".join(opts.line.split()),
        "artist": "" if opts.no_artist else " ".join((opts.artist if opts.artist is not None else artist).split()),
        "avatar": "" if opts.no_avatar else url(avatar), "cover": url(picture),
        "palette": mvg_drum.palette(picture), "color": opts.color, "fillColor": opts.fill_color,
        "edgeColor": opts.edge_color, "font": font, "caps": opts.caps,
        "x": opts.x, "y": opts.y, "zoom": max(1.0, min(3.0, opts.zoom)), "dim": opts.dim,
        "textPosition": opts.text_position, "align": opts.align, "badge": opts.badge, "arch": opts.arch, "maxLines": opts.lines,
        "rows": opts.rows,
        "textScale": max(0.3, min(2.0, opts.text_scale)), "textX": opts.text_x, "textY": opts.text_y,
        "artistPosition": opts.artist_position, "artistSize": max(0.0, opts.artist_size),
        "artistX": opts.artist_x, "artistY": opts.artist_y, "avatarSize": max(30.0, min(400.0, opts.avatar_size)),
        "avatarPosition": opts.avatar_position, "ringStyle": opts.ring_style, "ringColor": opts.ring_color,
        "ringWidth": max(0.0, min(40.0, opts.ring_width)), "light": opts.light % 360, "ringLight": opts.ring_light,
        "titleLight": opts.title_light,
        "artistFont": opts.artist_font,
        "byline": {"weight": opts.artist_weight, "caps": opts.artist_caps, "color": opts.artist_color,
                   "shadow": opts.artist_shadow, "shadowColor": opts.artist_shadow_color,
                   "shadowSize": max(0.0, min(120.0, opts.artist_shadow_size)),
                   "shadowDistance": max(0.0, min(120.0, opts.artist_shadow_distance))}, "avatarZoom": max(0.4, min(3.0, opts.avatar_zoom)),
        "avatarX": max(-100.0, min(100.0, opts.avatar_x)), "avatarY": max(-100.0, min(100.0, opts.avatar_y)),
        "coverRadius": max(0.0, opts.cover_radius),
        "coverRight": opts.cover_right, "coverDown": opts.cover_down,
        "coverSize": max(0.2, min(1.2, opts.cover_size)),
        "avatarRight": opts.avatar_right, "avatarDown": opts.avatar_down,
        "coverShadow": {"darkness": opts.cover_shadow, "size": max(0.0, min(200.0, opts.cover_shadow_size)),
                        "distance": max(0.0, min(200.0, opts.cover_shadow_distance))},
        "avatarMirror": opts.avatar_mirror, "avatarBack": opts.avatar_back, "avatarEdge": edge_colour(avatar),
    }


def shoot(cdp, html, path, opts):
    """Draw one page and write it as the picture asked for."""

    with open(path + ".html", "w", encoding="utf-8") as fh:
        fh.write(html)

    cdp.call("Page.navigate", url="file://" + path + ".html")

    for _ in range(200):

        if cdp.eval("document.readyState") == "complete":
            break

        time.sleep(0.05)

    report = cdp.eval("window.ready")
    shot = cdp.call("Page.captureScreenshot", format="png",
                    clip={"x": 0, "y": 0, "width": opts.size[0], "height": opts.size[1], "scale": 1})
    os.remove(path + ".html")

    return base64.b64decode(shot["data"]), report


def save(png, out, work):
    """A PNG as asked for; a JPEG at the best quality under YouTube's 2 MB."""

    if out.lower().endswith(".png"):

        with open(out, "wb") as fh:
            fh.write(png)

        if len(png) > MAX_BYTES:
            print("note: %s is over 2 MB, which YouTube refuses; .jpg stays under it" % out, file=sys.stderr)

        return

    src = os.path.join(work, "shot.png")

    with open(src, "wb") as fh:
        fh.write(png)

    for q in (2, 3, 4, 6, 8, 12):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-q:v", str(q), "-pix_fmt", "yuvj444p",
                        out + ".part.jpg"], check=True)

        if os.path.getsize(out + ".part.jpg") <= MAX_BYTES:
            break

    os.replace(out + ".part.jpg", out)


def main(argv=None):
    """Command line entry point."""

    opts = build_parser().parse_args(argv)
    folder = opts.folder.rstrip("/")
    song = os.path.join(folder, "song.json")

    if not os.path.isfile(song):
        sys.exit("%s is no song folder (no song.json); fetch the song first with mvg_song.py" % folder)

    info = mvg_drum.song_info(song)
    cover = opts.cover or mvg_drum.cover_file(folder, still=True) or mvg_drum.cover_file(folder)

    if not cover or not os.path.isfile(cover):
        sys.exit("No cover to draw from in %s; give one with --cover" % folder)

    avatar = "" if opts.no_avatar else (opts.avatar or mvg_drum.own_avatar(info[1]) or
                                        mvg_drum.first_file(folder, "avatar") or mvg_drum.ensure_avatar(folder, info[2]))
    work = tempfile.mkdtemp(prefix="mvg-poster-")
    WORK.append(work)
    picture = picture_of(cover, opts.at, work)

    with open(PAGE, encoding="utf-8") as fh:
        template = fh.read().replace("</style>", font_face(opts.font_file) + "\n</style>", 1)

    # One file per layout; poster.jpg for one, poster-<layout>.jpg for more
    outs = []

    for layout in opts.layout:

        if opts.output and len(opts.layout) == 1:
            outs.append((layout, opts.output))
        else:
            stem, ext = os.path.splitext(opts.output or os.path.join(folder, "poster.jpg"))
            outs.append((layout, stem + ("-" + layout if len(opts.layout) > 1 else "") + (ext or ".jpg")))

    log = open(os.path.join(work, "chrome.log"), "wb")
    proc, ws = mvg_drum.start_chrome(mvg_drum.find_chrome(opts.chrome), opts.size[0], opts.size[1],
                                     os.path.join(work, "profile"), log, opts.no_sandbox)
    PROCS.append(proc)
    cdp = mvg_drum.Cdp(ws)
    cdp.call("Emulation.setDeviceMetricsOverride", width=opts.size[0], height=opts.size[1], deviceScaleFactor=1,
             mobile=False)
    cdp.call("Page.enable")

    for layout, out in outs:
        cfg = config(opts, layout, picture, avatar, info)
        png, report = shoot(cdp, mvg_drum.page_html(template, "", cfg), os.path.join(work, "poster"), opts)
        save(png, out, work)
        print("wrote %s, %s layout, %s look, title %d px in %d line%s"
              % (out, layout, opts.style, round(report["size"]), report["lines"], "" if report["lines"] == 1 else "s"),
              file=sys.stderr)
        print("colours " + json.dumps(report.get("colours") or {}), file=sys.stderr)
        print("parts " + json.dumps(report.get("parts") or {}), file=sys.stderr)

    log.close()


if __name__ == "__main__":

    # Ctrl+C and kill: a short note instead of a traceback
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    atexit.register(cleanup)

    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
        sys.exit(130)
    except urllib.error.URLError as err:
        sys.exit("No answer from the network: %s" % getattr(err, "reason", err))
    except RuntimeError as err:
        sys.exit("Chromium failed: %s" % err)
