#!/usr/bin/env python3
"""
Lyric video with MurekaPlayer's lyric drum (the web view's landscape look).

The player's own src/shared/lyrics.js runs in headless Chromium, in the
frame page mvg_drum.html (next to this script). Each video frame sets a
virtual clock, calls cylShow() like the web view does, pins every Web
Animation to that clock, draws the optional effects from the audio at that
time, and takes a screenshot. The frames and the song go to ffmpeg, which
encodes on the GPU (VAAPI) when it can, else on the CPU.

Layout: blurred cover background, the cover on the left, title, the
creator's round picture and name, and the drum on the right.

Cover: a picture or a video: --cover, else in the song folder a video of
one's own named cover.*, Mureka's moving cover (cover-mureka.mp4, fetched
when the song has one) or the picture (--still-cover: always it). A
video plays looped as the cover and, blurred, as the background: ffmpeg
writes its frames as pictures once, and every video frame shows those of
its time in the loop (--cover-loop pingpong plays there and back,
--cover-fade crossfades the end into the start; --still-background keeps
the background to one blurred frame of the video). --background-x,
--background-y and --background-zoom choose the part of the cover the
background is cut from. The cover keeps its own
shape, or the one --cover-aspect gives (16:9, 4:5, ...), as large as fits
--cover-size (height) and --cover-width; ring, bars and glow follow it.

Optional, off by default:
  --fx stars    a slow warp of stars out from behind the cover
  --fx bokeh    soft out of focus lights in the cover's colours, drifting up
  --fx spores   motes of light rising from the picture's own lights
  --fx fog      fog drifting into the picture along a path
  --living-lights  the picture's own lights flare with the drums
  --glow        a soft halo of the cover's shape breathing with the bass, a
                small pulse of the cover on kicks (--no-pulse keeps it
                still, --glow-smooth 0 - 1 how calmly both follow)
  --spectrum [bars|wave|ring, several comma separated: ring,wave]
                bars under the cover, a mirrored glowing wave along the
                bottom, or bars radiating around the cover (left channel
                on the left half, right on the right; --ring-mirror right
                (default) bass at the bottom middle on both sides, left
                bass at the top middle, none both run clockwise); colours from
                the cover, peak caps, auto gain (--smooth 0 - 1, --gain)

Lyrics: <folder>/lyrics.txt (written from Mureka's lyrics on the first
run, never overwritten) is used when there: edit the words and the times
there. --lyrics takes another file (that format or .lrc), --mureka-lyrics
ignores the edits, --lyrics-offset moves every line. Lines too wide for the
panel shrink to fit (--fit-min), the title wraps to two lines and shrinks.

Opening and end: in from black (--fade-in, 1 s) and out to black with the
audio (--fade-out, 3 s). A title card (title, the creator's picture and
name, --intro TEXT adds a line) shows over the song's first seconds while
the music plays; at its end the title and artist slide and shrink into
their places in the layout with ease in and out while the rest fades in
(--intro-length, 4 s, ending 1.5 s before the first sung line; --no-intro
for none).

Quality: -q low|normal|high|max (default max) sets the frames from
Chromium (JPEG 88 / 92 / 97, lossless PNG at max), the encoder's quality
and a little grain on the background against banding. --codec hevc
(default, 10 bit, about half the size of h264), av1 (smaller still) or
h264 (plays everywhere), on the GPU (VAAPI) when it works, else the CPU.

Speed: --jobs renders stretches in parallel (one Chromium each, joined
without re-encoding, identical to a straight render), the GPU's video
encoder (VAAPI) is used when it works. On a Ryzen 7 with Radeon 780M:
8 workers + VAAPI about 50 fps at 1080p, faster than real time. --gpu
(Chromium drawing with Vulkan) works but gave no gain there. After a
render a line tells where the workers' time went.

Needs: python3 (stdlib only), ffmpeg, ffprobe, Chromium or Chrome.
Alpine: apk add python3 ffmpeg chromium font-noto font-noto-thai
Ubuntu: apt install python3 ffmpeg chromium fonts-noto-core fonts-thai-tlwg

Usage:
  mvg_drum.py https://www.mureka.ai/song-detail/<share key>
  mvg_drum.py songs/<id>-<title> --snapshot 75 -o look.png
  mvg_drum.py songs/<id>-<title> --start 20 --duration 30
  mvg_drum.py songs/<id>-<title> --fx bokeh --glow --spectrum

A link (or share key or id) is fetched with mvg_song.py into songs/<id>-<title>/:
song.json, lyrics.lrc, the real cover and the audio. A folder is used as it
is. The tempo comes from the song when it names one ("112 BPM" in the style),
lyrics.js from a MurekaPlayer checkout, else from GitHub once into
~/.cache/mvg/.
"""

import argparse
import atexit
import base64
import binascii
import glob
import json
import math
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import mvg_clean
import mvg_stems
import mvg_version

# Chromium binaries tried in order when --chrome is not given
CHROMES = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
           "chrome-headless-shell", "chrome"]

# The drum's code, used when no MurekaPlayer checkout is found
LYRICS_JS_URL = "https://raw.githubusercontent.com/EvTheFuture/MurekaPlayer/master/src/shared/lyrics.js"
HERE = os.path.dirname(os.path.abspath(__file__))

# A cover.* of one of these types in the song folder is used before a picture
VIDEO_TYPES = (".mp4", ".m4v", ".mov", ".webm", ".mkv", ".gif")

# The analyser's audio rate: 11 kHz of spectrum is plenty for the effects
SAMPLE_RATE = 22050

# --quality: frames from Chromium (JPEG quality, or lossless PNG) and grain
# on the blurred background against banding
QUALITY = {
    "low": {"frame": 88, "grain": 0},
    "normal": {"frame": 92, "grain": 0},
    "high": {"frame": 97, "grain": 2},
    "max": {"frame": "png", "grain": 2},
}

# Encoders per codec: the GPU's (VAAPI) and the CPU's, with their settings
# per quality level. CPU: CRF and preset; VAAPI: constant QP (AV1: base
# quantiser index 0 - 255). HEVC and AV1 at the same level look like H.264
# at that level in about half (HEVC) or a quarter (AV1) of the size
CODECS = {
    "h264": {
        "vaapi": "h264_vaapi", "cpu": "libx264", "bits": 8,
        "crf": {"low": 23, "normal": 18, "high": 15, "max": 11},
        "preset": {"low": "veryfast", "normal": "veryfast", "high": "medium", "max": "slow"},
        "qp": {"low": 26, "normal": 21, "high": 17, "max": 13},
    },
    "hevc": {
        "vaapi": "hevc_vaapi", "cpu": "libx265", "bits": 10,
        "crf": {"low": 26, "normal": 22, "high": 19, "max": 16},
        "preset": {"low": "fast", "normal": "fast", "high": "medium", "max": "medium"},
        "qp": {"low": 27, "normal": 22, "high": 18, "max": 14},
    },
    "av1": {
        "vaapi": "av1_vaapi", "cpu": "libsvtav1", "bits": 10,
        "crf": {"low": 40, "normal": 34, "high": 29, "max": 24},
        "preset": {"low": "10", "normal": "9", "high": "8", "max": "7"},
        "qp": {"low": 150, "normal": 120, "high": 95, "max": 70},
    },
}


class Cdp:
    """Minimal Chrome DevTools Protocol client over a plain websocket."""

    def __init__(self, ws_url):
        """Connect to ws://host:port/path with the websocket handshake."""

        rest = ws_url.split("://", 1)[1]
        hostport, path = rest.split("/", 1)
        host, port = hostport.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, hostport, key))
        self.sock.sendall(req.encode())
        head = b""

        while b"\r\n\r\n" not in head:
            head += self.sock.recv(1)

        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise RuntimeError("websocket handshake failed: " + head.decode(errors="replace"))

        self.next_id = 0

    def _recv_exact(self, n):
        """Read exactly n bytes."""

        buf = bytearray()

        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))

            if not chunk:
                raise RuntimeError("devtools connection closed")

            buf += chunk

        return bytes(buf)

    def _send(self, text):
        """Send one masked text frame."""

        data = text.encode()
        head = bytearray([0x81])
        n = len(data)

        if n < 126:
            head.append(0x80 | n)
        elif n < 65536:
            head.append(0x80 | 126)
            head += struct.pack(">H", n)
        else:
            head.append(0x80 | 127)
            head += struct.pack(">Q", n)

        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(head) + mask + body)

    def _recv(self):
        """Receive one whole message, joining fragments: its bytes as they
        came, in a buffer filled straight from the socket (a frame's picture
        is megabytes, read without a copy more than needed)."""

        out = None

        while True:
            b0, b1 = self._recv_exact(2)
            n = b1 & 0x7F

            if n == 126:
                n = struct.unpack(">H", self._recv_exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._recv_exact(8))[0]

            part = bytearray(n)
            view = memoryview(part)
            got = 0

            while got < n:
                more = self.sock.recv_into(view[got:])

                if not more:
                    raise RuntimeError("devtools connection closed")

                got += more

            if out is None:
                out = part
            else:
                out += part

            if b0 & 0x80:
                return out

    def begin(self, method, **params):
        """Send a command without waiting for its result: the number to ask
        for the result by (end, or shot_end for a picture). For work the
        browser can do while something else is done here."""

        self.next_id += 1
        self._send(json.dumps({"id": self.next_id, "method": method, "params": params}))

        return self.next_id

    def call(self, method, **params):
        """Send a command and wait for its result, skipping events."""

        return self.end(self.begin(method, **params), method)

    def end(self, my, method):
        """Wait for the result of a command sent with begin."""

        while True:
            msg = json.loads(self._recv())

            # The page's renderer died: say so rather than wait
            if msg.get("method") == "Inspector.targetCrashed":
                raise RuntimeError("the page's renderer crashed (during %s)" % method)

            if msg.get("id") != my:
                continue

            if "error" in msg:
                raise RuntimeError("%s: %s" % (method, msg["error"]))

            return msg.get("result", {})

    def shot(self, **params):
        """Page.captureScreenshot, returning the picture's bytes.

        The reply is megabytes of base64 in one line of JSON. Where it has
        its usual form the picture is cut out of it as it stands, several
        times quicker than reading it as JSON first: time in which Python
        runs one worker's thread only, so with many workers it is what
        they would end up waiting for each other on."""

        return self.shot_end(self.begin("Page.captureScreenshot", **params))

    def shot_end(self, my):
        """The picture of a Page.captureScreenshot sent with begin."""

        head = b'{"id":%d,"result":{"data":"' % my

        while True:
            raw = self._recv()

            if raw.startswith(head) and raw.endswith(b'"}}'):
                return binascii.a2b_base64(memoryview(raw)[len(head):-3])

            msg = json.loads(raw)

            if msg.get("method") == "Inspector.targetCrashed":
                raise RuntimeError("the page's renderer crashed (during Page.captureScreenshot)")

            if msg.get("id") != my:
                continue

            if "error" in msg:
                raise RuntimeError("Page.captureScreenshot: %s" % msg["error"])

            return base64.b64decode(msg["result"]["data"])

    def eval(self, expr):
        """Evaluate an expression in the page, awaiting promises."""

        return self.eval_end(self.eval_begin(expr))

    def eval_begin(self, expr):
        """Start evaluating an expression in the page: see begin."""

        return self.begin("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)

    def eval_end(self, my):
        """The value of an expression started with eval_begin."""

        res = self.end(my, "Runtime.evaluate")

        if "exceptionDetails" in res:
            raise RuntimeError("page error: %s" % json.dumps(res["exceptionDetails"])[:800])

        return res.get("result", {}).get("value")


def find_chrome(given):
    """The Chromium binary to run."""

    if given:
        return given

    for name in CHROMES:
        path = shutil.which(name)

        if path:
            return path

    sys.exit("No Chromium found, give one with --chrome")


# What one Chromium is given room for in /dev/shm at 1080p, bytes: near
# three times the most one was seen to hold in shared memory while
# rendering a frame with many layers
SHM_EACH = 512 * 1048576


def shm_wanted(together, width, height):
    """The room in /dev/shm, bytes, for as many Chromiums as run together."""

    return int(together * SHM_EACH * max(1.0, width * height / (1920 * 1080)))


def shm_in_memory(together, width, height):
    """Whether Chromium can keep its shared memory in /dev/shm, which is
    memory: there is room for what as many Chromiums as run together hold
    there. Drawing in software, every picture on its way through Chromium
    (each layer, each canvas, the page put together, its copy) is shared
    memory, well over 100 MB of it new for every frame. A Chromium that
    keeps shared memory as files (those before it took to memfd, which
    needs no place) has them in /dev/shm, or told --disable-dev-shm-usage
    under /tmp: on a disk, and in a container on its layered filesystem,
    all of that then goes through the filesystem, and several Chromiums
    together get no further than the disk takes it. That way is only for a
    /dev/shm too small to hold it (a container's 64 MB), where Chromium
    would crash."""

    try:
        room = os.statvfs("/dev/shm")
    except OSError:
        return False

    return os.access("/dev/shm", os.W_OK) and room.f_bavail * room.f_frsize >= shm_wanted(together, width, height)


def start_chrome(binary, width, height, profile, log, no_sandbox=False, gpu=False, extra=(), together=1):
    """Start headless Chromium and return the process and the page's
    websocket. gpu: nothing for drawing in software, else the way to the
    GPU ("gl" or "vulkan", see gpu_way). together: how many are run at a
    time, this one counted."""

    args = [binary, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + profile,
            "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--mute-audio",
            "--force-device-scale-factor=1", "--window-size=%d,%d" % (width, height),
            "--allow-file-access-from-files",
            "--disable-features=Translate,MediaRouter,OptimizationHints",
            "--enable-logging=stderr", "--v=0", "--disable-crash-reporter", "--disable-breakpad"]

    if not shm_in_memory(together, width, height):
        args.append("--disable-dev-shm-usage")

    # Software compositing by default: headless needs no GPU, and the drum's
    # 3D CSS renders the same in software. With gpu, one of two ways there.
    # "vulkan": Vulkan through ANGLE, the way Chromium's docs name for
    # headless Linux without X11 (Mesa RADV on AMD): no surface extension,
    # copies instead of a swapchain. Measured with it on a Radeon 780M:
    # canvases and raster on the GPU, the page still put together in
    # software, and no frame the sooner. Anything else that is set: ANGLE
    # on the system's OpenGL through EGL (Mesa radeonsi on AMD). Headless
    # Chromium then also puts the page together on the GPU, which is where
    # a frame's time goes: the same render took less than half the time
    if gpu == "vulkan":
        args += ["--enable-gpu", "--use-angle=vulkan", "--enable-features=Vulkan", "--disable-vulkan-surface",
                 "--ignore-gpu-blocklist", "--enable-gpu-rasterization"]
    elif gpu:
        args += ["--enable-gpu", "--use-angle=gl-egl", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"]
    else:
        args += ["--disable-gpu", "--disable-gpu-compositing"]

    # The GPU process composites even with --disable-gpu, and its seccomp
    # policy kills it on musl (Alpine): musl writes with pwritev2, which the
    # policy does not allow. The page's own sandbox stays
    args.append("--disable-gpu-sandbox")

    # Chromium's sandbox does not run as root, containers often are
    if no_sandbox or os.geteuid() == 0:
        args.append("--no-sandbox")

    args += list(extra) + ["about:blank"]
    proc = subprocess.Popen(args, stdout=log, stderr=log)
    port_file = os.path.join(profile, "DevToolsActivePort")

    for _ in range(200):

        if os.path.exists(port_file) and os.path.getsize(port_file) > 0:
            break

        time.sleep(0.05)
    else:
        proc.kill()
        sys.exit("Chromium did not start")

    port = open(port_file).read().split()[0]

    for _ in range(100):

        try:
            targets = json.load(urllib.request.urlopen("http://127.0.0.1:%s/json/list" % port))
            pages = [t for t in targets if t.get("type") == "page"]

            if pages:
                return proc, pages[0]["webSocketDebuggerUrl"]
        except OSError:
            pass

        time.sleep(0.05)

    proc.kill()
    sys.exit("No page target in Chromium")


def gpu_way(opts):
    """The way Chromium is to take to the GPU for start_chrome: "" (it
    draws in software), "vulkan" or "gl"."""

    return opts.gpu_api if opts.gpu else ""


def gpu_complaints(log_path, most=4):
    """What Chromium's log holds against its GPU: its error lines about
    the GPU process, the drivers and the compositor, without their stamps
    and each once, the first few. For telling why the GPU was asked for and
    the page is still put together in software."""

    found = []

    try:

        with open(log_path, encoding="utf-8", errors="replace") as fh:

            for line in fh:
                hit = re.match(r"\[[^\]]*:ERROR:([^\]]*)\]\s*(.*)", line.strip())

                if not hit or not re.search(r"(?i)gpu|viz|vulkan|egl|skia|angle|compos|ozone|gl_|/gl/", line):
                    continue

                said = hit.group(2)[:200]

                if said and said not in found:
                    found.append(said)

                if len(found) >= most:
                    break
    except OSError:
        pass

    return found


def gpu_parts(profile):
    """What a Chromium started with gpu really does on the GPU, as it tells
    it itself: {"compositing", "canvas", "raster"}, each True or False, or
    None where it does not tell. The page's WebGL name (renderer) only says
    that a GPU can be reached: Chromium may still put the page together,
    draw its canvases and turn its content into pixels in software, where
    it does not trust the driver or counts the device as a software one,
    and a render is then no faster for the GPU. Asked of the browser, not
    the page: the page's connection does not answer this."""

    try:
        port = open(os.path.join(profile, "DevToolsActivePort")).read().split()[0]
        whole = json.load(urllib.request.urlopen("http://127.0.0.1:%s/json/version" % port, timeout=10))
        cdp = Cdp(whole["webSocketDebuggerUrl"])

        try:
            status = cdp.call("SystemInfo.getInfo")["gpu"]["featureStatus"]
        finally:
            cdp.sock.close()

        return {name: str(status.get(key, "")).startswith("enabled")
                for name, key in (("compositing", "gpu_compositing"), ("canvas", "2d_canvas"),
                                  ("raster", "rasterization"))}
    except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None


def lyric_rows(path):
    """Rows as the player builds them: {t, text, s, e}, sorted, in ms."""

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    for key in ("data", "song"):

        if isinstance(data, dict) and not isinstance(data.get("lyrics"), list) and isinstance(data.get(key), dict):
            data = data[key]

    segs = data.get("lyrics") if isinstance(data, dict) else data
    rows = []

    for n, seg in enumerate(segs or []):

        for r in (seg or {}).get("rows") or []:
            text = r.get("text") if isinstance(r, dict) else None
            t = r.get("start") if isinstance(r, dict) else None

            if not isinstance(text, str) or not text or not isinstance(t, (int, float)):
                continue

            row = {"t": t, "text": text, "s": n}
            e = r.get("end")

            if isinstance(e, (int, float)) and e > t:
                row["e"] = e

            rows.append(row)

    rows.sort(key=lambda x: x["t"])

    # Timestamps in seconds when far too small to be ms, like the player
    if rows and rows[-1]["t"] < 600:

        for r in rows:
            r["t"] *= 1000

            if "e" in r:
                r["e"] *= 1000

    return rows


# One lyrics.txt line: start, optional end, the text
TXT_LINE = re.compile(r"^\s*(\d+(?::\d+){0,2}(?:\.\d+)?)\s*(?:-\s*(\d+(?::\d+){0,2}(?:\.\d+)?))?\s+(\S.*?)\s*$")
TXT_SECTION = re.compile(r"^\s*\[([^\]]*)\]\s*$")
LRC_TAG = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def parse_time(text):
    """m:ss.cc, h:mm:ss.cc or plain seconds to milliseconds."""

    sec = 0.0

    for part in text.split(":"):
        sec = sec * 60 + float(part)

    return sec * 1000


def txt_rows(path):
    """Rows from an edited lyrics.txt: [Section] lines and timed lines."""

    rows = []
    sec = -1
    bad = []

    with open(path, encoding="utf-8") as fh:

        for n, line in enumerate(fh, 1):

            if not line.strip() or line.lstrip().startswith("#"):
                continue

            if TXT_SECTION.match(line):
                sec += 1
                continue

            m = TXT_LINE.match(line)

            if not m:
                bad.append(n)
                continue

            row = {"t": parse_time(m.group(1)), "text": m.group(3), "s": max(0, sec)}

            if m.group(2):
                e = parse_time(m.group(2))

                if e > row["t"]:
                    row["e"] = e
                else:
                    bad.append(n)

            rows.append(row)

    if bad:
        print("%s: lines %s not understood (start - end  text), left out"
              % (path, ", ".join(str(n) for n in bad)), file=sys.stderr)

    return sorted(rows, key=lambda r: r["t"])


def lrc_rows(path):
    """Rows from a plain LRC file, a blank line or # comment starts a section."""

    rows = []
    sec = 0

    with open(path, encoding="utf-8") as fh:

        for line in fh:
            text = LRC_TAG.sub("", line).strip()

            if not LRC_TAG.search(line):

                if rows and (not line.strip() or line.lstrip().startswith("#")):
                    sec += 1 if rows[-1]["s"] == sec else 0

                continue

            for mm, ss in LRC_TAG.findall(line):

                if text:
                    rows.append({"t": (int(mm) * 60 + float(ss)) * 1000, "text": text, "s": sec})

    return sorted(rows, key=lambda r: r["t"])


def load_rows(opts, folder):
    """The lyric rows: --lyrics, else an edited lyrics.txt, else Mureka's."""

    path = opts.lyrics or ("" if opts.mureka_lyrics else os.path.join(folder, "lyrics.txt"))

    # A song folder from before lyrics.txt existed gets one now
    if not opts.lyrics and not opts.mureka_lyrics and not os.path.exists(path):
        sys.path.insert(0, HERE)
        import mvg_song

        with open(opts.song, encoding="utf-8") as fh:
            mvg_song.write_lyrics_txt(json.load(fh), path)

        print("wrote %s: edit it to change the words or the timing" % path, file=sys.stderr)

    if path and os.path.exists(path):
        rows = lrc_rows(path) if path.lower().endswith(".lrc") else txt_rows(path)
        source = path
    else:
        rows = lyric_rows(opts.song)
        source = "Mureka"

    # Mureka marks pauses with ;, left out as the player's "no ;" setting
    # does: a ; and the spaces around it become one space
    if not opts.keep_semicolons:

        for r in rows:
            r["text"] = re.sub(r"\s{2,}", " ", re.sub(r"\s*;\s*", " ", r["text"])).strip()

        rows = [r for r in rows if r["text"]]

    # Everything earlier or later by the offset
    if opts.lyrics_offset:

        for r in rows:
            r["t"] += opts.lyrics_offset

            if "e" in r:
                r["e"] += opts.lyrics_offset

    return [r for r in rows if r["t"] >= 0], source


def song_info(path):
    """Title, artist's stage name and avatar path from song.json."""

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    song = data.get("song") if isinstance(data.get("song"), dict) else data
    user = data.get("user") if isinstance(data.get("user"), dict) else {}
    artist = user.get("stage_name") or user.get("nickname") or song.get("username") or ""

    return song.get("title", ""), artist, user.get("profile_image") or ""


# Pictures of one's own for the creator's round picture, kept for every
# song, and which creator gets which: avatars.json maps a creator's name
# at Mureka to a picture there. The front end fills both
AVATARS = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "mvg", "avatars")
AVATAR_RULES = AVATARS + ".json"


def own_avatar(artist):
    """The picture of one's own set for a creator, when there is one."""

    try:

        with open(AVATAR_RULES, encoding="utf-8") as fh:
            name = json.load(fh).get(artist) or ""
    except (OSError, ValueError, AttributeError):
        return ""

    path = os.path.join(AVATARS, os.path.basename(str(name)))

    return path if name and os.path.isfile(path) else ""


def ensure_avatar(folder, remote):
    """avatar.* in the folder, downloaded from Mureka when missing."""

    have = first_file(folder, "avatar")

    if have or not remote:
        return have

    sys.path.insert(0, HERE)
    import mvg_song

    # The original picture, not the resized webp the query asks for
    url = mvg_song.full_url(remote.split("?", 1)[0])

    try:
        return mvg_song.save_file(url, os.path.join(folder, "avatar" + mvg_song.ext_of(url, ".jpg")), True)
    except OSError as err:
        print("no avatar: %s" % err, file=sys.stderr)
        return ""


def media_info(path):
    """A picture's or video's width and height as shown, and whether it is a
    video."""

    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height:stream_side_data=rotation:format=format_name",
                                   "-of", "json", path])
    data = json.loads(out)

    if not data.get("streams"):
        sys.exit("No picture in " + path)

    stream = data["streams"][0]
    w, h = stream["width"], stream["height"]

    # A phone's video lying on its side: ffmpeg turns it when decoding
    for side in stream.get("side_data_list") or []:

        if abs(int(side.get("rotation") or 0)) % 180 == 90:
            w, h = h, w

    # Stills come through ffmpeg's image readers (image2, png_pipe, ...)
    name = data.get("format", {}).get("format_name", "")

    return w, h, not (name == "image2" or name.endswith("_pipe"))


# The shadow behind the title and the creator's name and the line round
# their letters: how dark, how soft (px at 1080p), where it falls, and how
# wide the line is
TEXT_LOOKS = {"title": {"shadow": 0.6, "shadow_size": 12.0, "shadow_x": 0.0, "shadow_y": 2.0, "shadow_color": None,
                        "outline": 0.0, "outline_color": None},
              "artist": {"shadow": 0.6, "shadow_size": 8.0, "shadow_x": 0.0, "shadow_y": 1.0, "shadow_color": None,
                         "outline": 0.0, "outline_color": None}}


def text_look(opts, text):
    """What the page needs for the shadow and the outline of one of the
    texts, None for the usual look."""

    own = {what: getattr(opts, text + "_" + what) for what in TEXT_LOOKS[text]}

    if own == TEXT_LOOKS[text]:
        return None

    return {"shadow": max(0.0, min(1.0, own["shadow"])), "size": max(0.0, min(200.0, own["shadow_size"])),
            "x": max(-200.0, min(200.0, own["shadow_x"])), "y": max(-200.0, min(200.0, own["shadow_y"])),
            "color": own["shadow_color"] or [0, 0, 0], "outline": max(0.0, min(20.0, own["outline"])),
            "outlineColor": own["outline_color"] or [0, 0, 0]}


def colour(text):
    """A colour as #rrggbb or #rgb: its red, green and blue, or nothing
    for auto."""

    text = text.strip().lower()

    if text in ("", "auto"):
        return None

    m = re.fullmatch(r"#?([0-9a-f]{3}|[0-9a-f]{6})", text)

    if not m:
        raise argparse.ArgumentTypeError("%r: give a colour as #rrggbb or #rgb, or auto" % text)

    code = m.group(1) if len(m.group(1)) == 6 else "".join(c * 2 for c in m.group(1))

    return [int(code[i:i + 2], 16) for i in (0, 2, 4)]


def cover_aspect(text):
    """--cover-aspect: auto, or a shape like 16:9, 4x5 or 1.5."""

    if text == "auto":
        return 0.0

    m = re.fullmatch(r"(\d+(?:\.\d+)?)(?:[:x/](\d+(?:\.\d+)?))?", text)
    value = float(m.group(1)) / float(m.group(2) or 1) if m and float(m.group(2) or 1) > 0 else 0

    if not 0.2 <= value <= 5:
        raise argparse.ArgumentTypeError("%r: use auto or width:height, like 16:9, 1:1 or 4:5" % text)

    return value


def cover_layout(opts):
    """The cover's shape and place in the frame: sets opts.cover_video,
    opts.cover_crop (an ffmpeg filter cutting the cover to its shape, with
    a trailing comma, or empty), opts.cover_part (whether that cut is one
    chosen with --cover-x, --cover-y and --cover-zoom, not the middle) and
    opts.cover_w and opts.cover_h, the box it is shown in."""

    w, h, opts.cover_video = media_info(opts.cover)
    aspect = opts.cover_aspect or w / h

    # The largest cut of that shape out of the middle
    cw = min(w, round(h * aspect))
    ch = min(h, round(w / aspect))
    opts.cover_crop = "crop=%d:%d," % (cw, ch) if (cw, ch) != (w, h) else ""

    # A part of one's choosing: smaller by the zoom, and where x and y put
    # it in the room that leaves (0 the left or top end, 1 the right or
    # bottom)
    zoom = max(1.0, min(8.0, opts.cover_zoom))
    x = max(0.0, min(1.0, opts.cover_x))
    y = max(0.0, min(1.0, opts.cover_y))
    cw = max(2, round(cw / zoom))
    ch = max(2, round(ch / zoom))
    opts.cover_part = (x, y, zoom) != (0.5, 0.5, 1.0) and (cw, ch) != (w, h)

    if opts.cover_part:
        opts.cover_crop = "crop=%d:%d:%d:%d," % (cw, ch, round((w - cw) * x), round((h - ch) * y))

    # As large as fits both the height and the width it may take; the width
    # keeps a wide cover from pushing the lyrics off the frame
    box_h = min(opts.height * opts.cover_size, opts.width * opts.cover_width / aspect)
    opts.cover_h = max(2, round(box_h))
    opts.cover_w = max(2, round(box_h * aspect))

    # The picture's own size, and how wide the whole of it would be at the
    # size its part is shown at in the cover, for what goes by how large
    # the picture is shown (picture_sizes)
    opts.cover_source = (w, h)
    opts.cover_whole = w * opts.cover_w / cw


def camera_cfg(opts):
    """How the background is filmed as the frame page takes it, None for
    a picture that stands still (--camera-...)."""

    zoom = max(1.0, min(4.0, opts.camera_zoom))
    zoom_to = zoom if opts.camera_zoom_to is None else max(1.0, min(4.0, opts.camera_zoom_to))
    drift = max(0.0, min(3.0, opts.camera_drift))
    push = max(0.0, min(3.0, opts.camera_push))
    punch = max(0.0, min(4.0, opts.camera_punch))
    shake = max(0.0, min(4.0, opts.camera_shake))

    if opts.no_camera or (max(zoom, zoom_to) <= 1 and max(drift, push, punch, shake) <= 0):
        return None

    # Where it lets go: as said, else where the picture is all awake
    at = opts.camera_push_at or ([opts.wake] if opts.wake > 0 else [])

    return {"zoom": zoom, "zoomTo": zoom_to, "drift": drift,
            "driftSpeed": max(0.1, min(5.0, opts.camera_drift_speed)), "x": max(0.0, min(1.0, opts.camera_x)),
            "y": max(0.0, min(1.0, opts.camera_y)), "push": push if at else 0.0, "pushAt": at,
            "pushLength": max(0.5, min(120.0, opts.camera_push_length)), "punch": punch, "shake": shake,
            "sense": max(0.0, min(1.0, opts.camera_sensitivity))}


# A camera that stands still, for a scene without one next to a scene with
# one, from or to whose view it goes over
CAMERA_STILL = {"zoom": 1.0, "zoomTo": 1.0, "drift": 0.0, "driftSpeed": 1.0, "x": 0.5, "y": 0.5, "push": 0.0,
                "pushAt": [], "pushLength": 1.0, "punch": 0.0, "shake": 0.0, "sense": 0.5}


def cameras_seen(opts):
    """All the cameras that a page of the video has to know: its own, and
    those of the scenes beside it that it goes over from and to."""

    turns = getattr(opts, "camera_turns", None) or []

    return [camera for camera in [camera_cfg(opts)] + [turn[side]["camera"] for turn in turns for side in ("a", "b")]
            if camera]


def camera_turns(marks, owns):
    """Where the camera goes over from one scene's view to the next one's:
    at every scene that fades in (--scene-camera), as two views of the
    picture fading into each other are seen as two pictures. Kept with the
    looks of the scenes on both sides."""

    for own in owns.values():
        own.camera_turns = []

    for k, mark in enumerate(marks[1:], 1):
        before, after = owns[marks[k - 1]["kind"]], owns[mark["kind"]]
        cameras = [camera_cfg(before), camera_cfg(after)]
        takes = max(0.0, min(20.0, after.scene_camera))

        if mark["change"] != "fade" or takes <= 0 or not any(cameras):
            continue

        # From where the next one is first seen, and done before the one
        # after that comes in
        until = mark["from"] + max(takes, mark["length"])
        until = max(mark["at"], min(until, marks[k + 1]["from"] if k + 1 < len(marks) else until))
        turn = {"from": mark["from"], "to": until, "at": mark["at"],
                "a": {"camera": cameras[0] or CAMERA_STILL, "parts": before.parts},
                "b": {"camera": cameras[1] or CAMERA_STILL, "parts": after.parts}}

        for own in {id(one): one for one in (before, after)}.values():
            own.camera_turns.append(turn)


def camera_grow(opts):
    """How much larger than the frame a still background is made, for the
    camera to have something to show as it closes in: 1 without it, for a
    blurred picture and for one with no more in it than the frame."""

    cameras = cameras_seen(opts)

    if not cameras or opts.background_blur > 6:
        return 1.0

    most = max(max(camera["zoom"], camera["zoomTo"]) * (1 + 0.1 * camera["drift"]) * (1 + 0.2 * camera["push"])
               for camera in cameras)
    w, h = media_info(opts.background)[:2] if opts.background else opts.cover_source
    shown = min(w, h * opts.width / opts.height) / max(1.0, min(8.0, opts.background_zoom))

    return max(1.0, min(2.0, most, shown / opts.width))


def times_list(text):
    """argparse type of a list of times, seconds or minutes:seconds, comma
    separated."""

    out = []

    for part in text.replace(";", ",").split(","):
        part = part.strip()

        if not part:
            continue

        m = re.fullmatch(r"(?:(\d+):)?(\d+(?:\.\d+)?)", part)

        if not m:
            raise argparse.ArgumentTypeError("no time: %r (seconds, or minutes:seconds)" % part)

        out.append(int(m.group(1) or 0) * 60 + float(m.group(2)))

    return sorted(out)


def full_picture(opts):
    """Without a cover (--full-picture): what is drawn around it, on it or
    by it is left out, and what would live in both pictures lives in the
    background's alone."""

    if not opts.full_picture:
        return

    opts.glow = opts.pulse = False
    opts.spectrum = [kind for kind in opts.spectrum if kind != "ring"]

    for dest in ("living_lights_on", "carvings_on", "echoes_on", "wake_on", "strands_on", "layers_on",
                 "spores_on", "fog_on"):
        setattr(opts, dest, ["background"])

    for dest in ("rain_splash_on", "snow_settle_on"):
        setattr(opts, dest, [place for place in getattr(opts, dest) or [] if place != "cover"])


def picture_sizes(opts):
    """How large the picture is shown in the background and in the cover:
    for each, how wide the whole picture would be at the size it is shown
    at there, in parts of the frame's width. 1 for a background made from
    a picture that just fills the frame's width, more when it is zoomed
    in on or is wider than the frame; the cover's usually a third or so,
    as it shows the whole picture small. What moves in a picture (the
    spores) goes by it, so it is as large and comes as far against the
    picture's things in the one as in the other."""

    zoom = max(1.0, min(8.0, opts.background_zoom))
    w, h = media_info(opts.background)[:2] if opts.background else opts.cover_source

    return {"background": zoom * max(1.0, opts.height * w / (h * opts.width)),
            "cover": opts.cover_whole / opts.width}


def palette(cover, crop=""):
    """The cover's average colour, a bright accent and a light colour."""

    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", cover, "-vf", crop + "scale=4:4:flags=area",
                                   "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    px = [tuple(raw[i:i + 3]) for i in range(0, len(raw) - 2, 3)]
    avg = [round(sum(p[c] for p in px) / len(px)) for c in range(3)]

    def sat(p):
        return max(p) - min(p) + max(p) * 0.25

    # Accent: the most colourful patch, lifted so it reads on a dark frame
    acc = list(max(px, key=sat))
    top = max(acc) or 1
    acc = [min(255, round(v * 230 / top)) for v in acc] if top < 230 else acc
    lit = list(max(px, key=lambda p: sum(p)))

    return {"avg": avg, "accent": acc, "light": lit}


def edges_of(raw, n, depth=2):
    """The colours along the four edges of an n x n RGB picture, n each, a
    few pixels deep averaged: top and bottom left to right, left and right
    top to bottom."""

    def px(x, y):
        i = (y * n + x) * 3
        return raw[i:i + 3]

    def strip(points):
        cols = [px(x, y) for x, y in points]
        return [round(sum(c[k] for c in cols) / len(cols)) for k in range(3)]

    return {
        "top": [strip([(i, d) for d in range(depth)]) for i in range(n)],
        "bottom": [strip([(i, n - 1 - d) for d in range(depth)]) for i in range(n)],
        "left": [strip([(d, i) for d in range(depth)]) for i in range(n)],
        "right": [strip([(n - 1 - d, i) for d in range(depth)]) for i in range(n)],
    }


def edge_colours(cover, crop="", n=192):
    """The colours along the edges of the cover (a video's first frame), cut
    to its shape. Whatever that shape, each edge is n colours long."""

    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", cover, "-vf",
                                   crop + "scale=%d:%d:flags=area" % (n, n), "-frames:v", "1",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])

    return edges_of(raw, n)


def chain(*filters):
    """ffmpeg filters one after another, those that are empty left out."""

    return ",".join(f for f in filters if f)


def backdrop_blur(opts, blur=None):
    """The background out of focus, as an ffmpeg filter after scaling to
    the frame (--background-blur, px at 1080p, scaled with the frame so
    every size shows the same picture; blur: another amount, the title
    card's). Empty for none."""

    blur = max(0.0, min(100.0, opts.background_blur if blur is None else blur))

    return "boxblur=%d:2" % max(2, round(blur * opts.height / 1080)) if blur > 0 else ""


def backdrop_colours(opts, colours=None):
    """The background darkened, its colours a little deeper with it
    (--background-darken), and its colours made stronger or weaker
    (--background-saturation, --background-vibrance), as an ffmpeg filter.
    colours: the title card's look in their place (see intro_look: its
    darkening, saturation and vibrance are used here). Empty where none is
    asked for."""

    dark = max(0.0, min(1.0, colours[1] if colours else opts.background_darken))

    # How strong its colours are: all of them alike (--background-saturation)
    # or the dull ones more than the strong (--background-vibrance), each
    # down as well as up. The darkening's own deepening counts in with the
    # first. (The red and blue weights are said in full: the filter's own
    # have been the wrong way round)
    strong, vivid = colours[2:] if colours else (opts.background_saturation, opts.background_vibrance)
    strong = max(0.0, min(3.0, strong))
    vivid = max(-2.0, min(2.0, vivid))
    eq = []

    if dark > 0:
        eq.append("brightness=%.4g" % -dark)

    if dark > 0 or strong != 1:
        eq.append("saturation=%.4g" % min(3.0, (1 + 0.15 * dark / 0.28) * strong))

    return chain("vibrance=intensity=%.4g:rlum=0.2126:glum=0.7152:blum=0.0722" % vivid if vivid else "",
                 "eq=" + ":".join(eq) if eq else "")


def backdrop(opts, colours=None):
    """The look of the background, as an ffmpeg filter after scaling to the
    frame: blurred, then its colours (colours: the title card's look, see
    intro_look, in their place). Empty where none is asked for: the
    picture as it is."""

    return chain(backdrop_blur(opts, colours[0] if colours else None), backdrop_colours(opts, colours))


def intro_look(opts, intro):
    """The background's look under the title card where it is another
    than its own: its blur, darkening, saturation and vibrance
    (--intro-blur, --intro-darken, --intro-saturation, --intro-vibrance;
    each as the background's unless said), None where all are the same or
    there is no title card: no pictures of their own are made then."""

    if intro <= 0:
        return None

    own = (max(0.0, min(100.0, opts.background_blur)), max(0.0, min(1.0, opts.background_darken)),
           max(0.0, min(3.0, opts.background_saturation)), max(-2.0, min(2.0, opts.background_vibrance)))
    card = (own[0] if opts.intro_blur is None else max(0.0, min(100.0, opts.intro_blur)),
            own[1] if opts.intro_darken is None else max(0.0, min(1.0, opts.intro_darken)),
            own[2] if opts.intro_saturation is None else max(0.0, min(3.0, opts.intro_saturation)),
            own[3] if opts.intro_vibrance is None else max(-2.0, min(2.0, opts.intro_vibrance)))

    return None if card == own else card


def backdrop_both(opts, moving):
    """A filter graph's end that makes the background twice from one
    stream, [b]: as it is, [g], and with the title card's look, [h]. Cut
    once; blurred once too where the two are blurred alike, the colours
    apart."""

    look = opts.intro_colours
    cut = backdrop_cut(opts, "format=yuv444p,")
    end = chain(backdrop_grain(opts, moving), "scale=out_range=pc")
    card = chain(backdrop_grain(opts, moving, look[0]), "scale=out_range=pc")

    if look[0] == max(0.0, min(100.0, opts.background_blur)):
        return ("[b]%s,split[b1][b2];[b1]%s[g];[b2]%s[h]"
                % (chain(cut, backdrop_blur(opts)), chain(backdrop_colours(opts), end),
                   chain(backdrop_colours(opts, look), card)))

    return ("[b]%s,split[b1][b2];[b1]%s[g];[b2]%s[h]"
            % (cut, chain(backdrop(opts), end), chain(backdrop(opts, look), card)))


def backdrop_grain(opts, moving, blur=None):
    """Grain over a blurred background, where the quality asks for it: it
    hides the bands a soft gradient gets when encoded. It changes with each
    frame of a moving one (still grain over a moving picture looks like
    dirt on the glass). None over a background shown sharp. blur: the
    title card's, for its pictures."""

    if not opts.grain or (opts.background_blur if blur is None else blur) <= 0:
        return ""

    return "noise=alls=%d:allf=%s" % (opts.grain, "t+u" if moving else "u")


def backdrop_cut(opts, between="", grow=1.0):
    """The part of its picture (the cover, or --background) the background
    is made from, as an ffmpeg filter: the picture scaled to fill the frame
    (--background-zoom times larger than that), then a frame sized piece cut
    out of it, the middle one or where --background-x and --background-y
    put it. between: a filter to run after the scaling. grow: how many
    times as large as the frame the piece is."""

    w, h = (round(side * grow / 2) * 2 for side in (opts.width, opts.height))
    zoom = max(1.0, min(8.0, opts.background_zoom))
    x = max(0.0, min(1.0, opts.background_x))
    y = max(0.0, min(1.0, opts.background_y))
    cut = "crop=%d:%d" % (w, h)

    # 0 the left or top end of the room there is, 1 the right or bottom
    if (x, y) != (0.5, 0.5):
        cut += ":(iw-%d)*%.4f:(ih-%d)*%.4f" % (w, x, h, y)

    return "scale=%d:%d:force_original_aspect_ratio=increase,%s%s" % (
        round(w * zoom / 2) * 2, round(h * zoom / 2) * 2, between, cut)


def prepare(opts, work):
    """The background as one picture, where it is one, the same with the
    title card's colours where those are others, and the audio as raw
    floats for the analyser."""

    bg = ""
    under = ""

    # The background is made from the cover, or from a picture or video of
    # its own (--background). A video brings its frames, see prepare_loop
    # and prepare_backdrop, unless one still frame of it is asked for
    # (--still-background)
    source = opts.background or opts.cover
    video = opts.background_video if opts.background else opts.cover_video

    if not video or opts.still_background is not None:
        bg = os.path.join(work, "bg.jpg")
        seek = []
        grow = camera_grow(opts)

        # The frame at that time into the video, its last when past the end
        if video and opts.still_background > 0:

            try:
                seek = ["-ss", "%.3f" % max(0, min(opts.still_background, probe_duration(source) - 0.1))]
            except (subprocess.CalledProcessError, ValueError):
                seek = []

        subprocess.run(["ffmpeg", "-v", "error", "-y"] + seek + ["-i", source, "-vf",
                        chain(backdrop_cut(opts, grow=grow), backdrop(opts), backdrop_grain(opts, False)),
                        "-frames:v", "1", "-q:v", "1", bg], check=True)

        if not os.path.exists(bg):
            sys.exit("No frame for the background in " + source)

        # The same picture with the title card's colours
        if opts.intro_colours:
            under = os.path.join(work, "bg_intro.jpg")
            subprocess.run(["ffmpeg", "-v", "error", "-y"] + seek + ["-i", source, "-vf",
                            chain(backdrop_cut(opts, grow=grow), backdrop(opts, opts.intro_colours),
                                  backdrop_grain(opts, False, opts.intro_colours[0])),
                            "-frames:v", "1", "-q:v", "1", under], check=True)

    pcm = ""

    if opts.fx or opts.glow or opts.spectrum or set(opts.panels) & {"vinyl", "visualizer", "notes"} or \
            opts.analyse or opts.beats or opts.pulse or opts.living_lights or struck_on_beats(opts) or \
            art_heard(opts):
        # Two channels, interleaved, for the ring's left and right halves
        pcm = os.path.join(work, "audio.f32")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", opts.audio, "-ac", str(opts.channels),
                        "-ar", str(SAMPLE_RATE), "-f", "f32le", pcm], check=True)

        # The stem the spectrum shows, as the song is
        if opts.spectrum_audio:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", opts.spectrum_audio, "-ac", str(opts.channels),
                            "-ar", str(SAMPLE_RATE), "-f", "f32le", pcm + ".stem"], check=True)

    return bg, under, pcm


def prepare_backdrop(opts, work, total, snap):
    """A background video of its own (--background) as numbered pictures at
    the video's frame rate in bg/, with the background's look, as
    prepare_loop writes a cover video's. Its loop is its own: as long as
    the video, whatever the cover is. For a snapshot only the picture that
    frame shows is written, as a loop of one (and without the crossfade of
    --background-fade, as prepare_shot). Returns what the frame page needs
    to show them."""

    bdir = os.path.join(work, "bg")
    idir = os.path.join(work, "bg_intro")
    os.makedirs(bdir)
    name = os.path.basename(opts.background)
    look = chain(backdrop_cut(opts, "format=yuv444p,"), backdrop(opts), backdrop_grain(opts, True),
                 "scale=out_range=pc")

    # With the title card's own colours every picture is written twice, the
    # second time with those, from the one reading of the video
    both = None

    if opts.intro_colours:
        os.makedirs(idir)
        both = backdrop_both(opts, True)

    # A sharp picture shows what JPEG does to it sooner than a blurred one
    quality = 2 if opts.background_blur <= 0 else 3

    try:
        length = min(probe_duration(opts.background), total)
    except (subprocess.CalledProcessError, ValueError):
        length = 0

    fade = opts.background_fade if opts.background_loop == "repeat" else 0

    if snap:
        # The picture's place in the loop, worked out as the frame page does
        count = max(1, round(length * opts.fps))
        n = count - min(int(fade * opts.fps + 0.5), count // 3)
        i = int(opts.snapshot * opts.fps + 0.5)

        if opts.background_loop == "pingpong" and n > 1:
            i = i % (2 * n - 2)
            i = i if i < n else 2 * n - 2 - i
        else:
            i = i % n

        made = ["-vf", look, "-frames:v", "1", "-q:v", str(quality), os.path.join(bdir, "000000.jpg")]

        if both:
            made = ["-filter_complex", "[0:v]null[b];" + both,
                    "-map", "[g]", "-frames:v", "1", "-q:v", str(quality), os.path.join(bdir, "000000.jpg"),
                    "-map", "[h]", "-frames:v", "1", "-q:v", str(quality), os.path.join(idir, "000000.jpg")]

        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (i / opts.fps), "-i", opts.background]
                       + made, check=True)

        if not os.path.exists(os.path.join(bdir, "000000.jpg")):
            sys.exit("No frame at %.2f s in the background video %s" % (i / opts.fps, opts.background))

        return {"count": 1, "mode": "repeat", "dir": page_url(bdir, True),
                "intro": page_url(idir, True) if both else ""}

    # No more of the video than the song is long
    made = ["-vf", "fps=%d,%s" % (opts.fps, look), "-q:v", str(quality), "-start_number", "0",
            os.path.join(bdir, "%06d.jpg")]

    if both:
        made = ["-filter_complex", "[0:v]fps=%d[b];%s" % (opts.fps, both),
                "-map", "[g]", "-q:v", str(quality), "-start_number", "0", os.path.join(bdir, "%06d.jpg"),
                "-map", "[h]", "-q:v", str(quality), "-start_number", "0", os.path.join(idir, "%06d.jpg")]

    run_counted(["ffmpeg", "-v", "error", "-y", "-t", "%.3f" % total, "-i", opts.background] + made,
                "background video %s: writing" % name, round(length * opts.fps))
    count = len(glob.glob(os.path.join(bdir, "*.jpg")))

    if not count:
        sys.exit("No frames in the background video " + opts.background)

    # A crossfade from the end into the start, at most a third of the loop
    k = min(int(fade * opts.fps + 0.5), count // 3)

    if k > 0:
        status("background video: crossfading the last %d frames into the first" % k)

        if both:
            fade_loop(idir, count, k, quality)

        count = fade_loop(bdir, count, k, quality)

    size = sum(os.path.getsize(f) for f in glob.glob(os.path.join(bdir, "*.jpg")))
    there = opts.background_loop == "pingpong" and count > 1
    status("background video: %d frames, a loop of %.1f s%s, %d MB of pictures in %s"
           % (count, (2 * count - 2 if there else count) / opts.fps, " there and back" if there else "",
              size // 1000000, work), True)

    return {"count": count, "mode": opts.background_loop, "dir": page_url(bdir, True),
            "intro": page_url(idir, True) if both else ""}


def status(text, end=False):
    """A progress line that updates in place on a terminal; elsewhere only
    the finished line (end) is printed, so logs stay short."""

    if sys.stderr.isatty():
        sys.stderr.write("\r" + text + "\x1b[K" + ("\n" if end else ""))
        sys.stderr.flush()
    elif end:
        print(text, file=sys.stderr)


def run_counted(cmd, label, frames):
    """Run ffmpeg showing how many of the frames it has written so far, from
    its -progress report on stdout: writing a long cover video's pictures
    takes a while and would otherwise look like a hang."""

    proc = subprocess.Popen(cmd[:1] + ["-nostats", "-progress", "pipe:1"] + cmd[1:], stdout=subprocess.PIPE,
                            text=True)

    for line in proc.stdout:

        if line.startswith("frame="):
            n = int(line[6:].strip() or 0)
            status("%s %d of %d frames  %3d%%" % (label, n, frames, min(100, n * 100 // max(1, frames))))

    if proc.wait() != 0:
        status("%s failed" % label, True)
        raise subprocess.CalledProcessError(proc.returncode, cmd)


def fade_loop(folder, count, k, quality):
    """Blend the last k frames of a loop into its first k and drop the last
    k: the loop then ends on the frame before the one it starts with, and
    runs round without a jump. Returns the new frame count."""

    names = os.path.join(folder, "%06d.jpg")
    mixed = os.path.join(folder, "x%06d.jpg")

    # Frame N of k goes from all end (A) to all start (B)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-start_number", str(count - k), "-i", names,
                    "-start_number", "0", "-i", names, "-filter_complex",
                    "[0:v][1:v]blend=all_expr=A*(1-(N+0.5)/%d)+B*(N+0.5)/%d" % (k, k),
                    "-frames:v", str(k), "-q:v", str(quality), "-start_number", "0", mixed], check=True)

    for j in range(k):
        os.replace(mixed % j, names % j)
        os.remove(names % (count - k + j))

    return count - k


def prepare_loop(opts, work, total):
    """A cover video as numbered pictures at the video's frame rate: cover/
    in the cover's shape and size, bg/ blurred for the background (not with
    --still-background, the background is one picture then, nor with a
    --background of its own), and edges.u8 with the colours along each
    cover picture's edges. Returns what the frame page needs to show
    them."""

    moving = opts.still_background is None and not opts.background
    both = moving and bool(opts.intro_colours)
    cdir = os.path.join(work, "cover")
    bdir = os.path.join(work, "bg")
    idir = os.path.join(work, "bg_intro")
    os.makedirs(cdir)

    # Written in full range, as JPEG has it and the browser reads it. The
    # backdrop is blurred and darkened before that the way a still cover's
    # is (colour at full resolution, video range), so both come out alike.
    # No more of the video than the song is long
    graph = ("[0:v]fps=%d,split[a][b];"
             "[a]%sscale=%d:%d:flags=lanczos:out_range=pc[c];"
             "[b]%s[g]"
             % (opts.fps, opts.cover_crop, opts.cover_w, opts.cover_h,
                chain(backdrop_cut(opts, "format=yuv444p,"), backdrop(opts), backdrop_grain(opts, True),
                      "scale=out_range=pc")))
    outputs = ["-map", "[c]", "-q:v", "2", "-start_number", "0", os.path.join(cdir, "%06d.jpg")]

    if moving:
        os.makedirs(bdir)
        outputs += ["-map", "[g]", "-q:v", "3", "-start_number", "0", os.path.join(bdir, "%06d.jpg")]
    else:
        graph = ("[0:v]fps=%d,%sscale=%d:%d:flags=lanczos:out_range=pc[c]"
                 % (opts.fps, opts.cover_crop, opts.cover_w, opts.cover_h))

    # The background's pictures a second time, with the title card's colours
    if both:
        os.makedirs(idir)
        graph = ("[0:v]fps=%d,split[a][b];[a]%sscale=%d:%d:flags=lanczos:out_range=pc[c];%s"
                 % (opts.fps, opts.cover_crop, opts.cover_w, opts.cover_h, backdrop_both(opts, True)))
        outputs += ["-map", "[h]", "-q:v", "3", "-start_number", "0", os.path.join(idir, "%06d.jpg")]

    try:
        expect = round(min(probe_duration(opts.cover), total) * opts.fps)
    except (subprocess.CalledProcessError, ValueError):
        expect = 0

    run_counted(["ffmpeg", "-v", "error", "-y", "-t", "%.3f" % total, "-i", opts.cover,
                 "-filter_complex", graph] + outputs,
                "cover video %s: writing" % os.path.basename(opts.cover), expect)
    count = len(glob.glob(os.path.join(cdir, "*.jpg")))

    if not count:
        sys.exit("No frames in the cover video " + opts.cover)

    # A crossfade from the end into the start, at most a third of the loop
    k = min(int(opts.cover_fade * opts.fps + 0.5), count // 3)

    if k > 0 and opts.cover_loop == "repeat":
        status("cover video: crossfading the last %d frames into the first" % k)
        kept = fade_loop(cdir, count, k, 2)

        if moving:
            fade_loop(bdir, count, k, 3)

        if both:
            fade_loop(idir, count, k, 3)

        count = kept

    # The edge colours of every cover picture, for the ring and the bars
    n = 96
    edges = os.path.join(work, "edges.u8")
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-start_number", "0", "-i", os.path.join(cdir, "%06d.jpg"),
                            "-vf", "scale=%d:%d:flags=area" % (n, n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)

    with open(edges, "wb") as fh:

        for i in range(count):
            raw = dec.stdout.read(n * n * 3)

            if i % 10 == 0:
                status("cover video: reading the edge colours, %d of %d frames" % (i, count))

            if len(raw) < n * n * 3:
                dec.kill()
                sys.exit("Could not read the cover video's frames back")

            e = edges_of(raw, n)
            fh.write(bytes(v for side in ("top", "bottom", "left", "right") for c in e[side] for v in c))

    dec.stdout.close()
    dec.wait()
    size = sum(os.path.getsize(f) for d in (cdir, bdir) for f in glob.glob(os.path.join(d, "*.jpg")))
    status("cover video: %d frames, a loop of %.1f s%s, %d MB of pictures in %s"
           % (count, (2 * count - 2 if opts.cover_loop == "pingpong" and count > 1 else count) / opts.fps,
              " there and back" if opts.cover_loop == "pingpong" else "", size // 1000000, work), True)

    return {"count": count, "mode": opts.cover_loop, "cover": page_url(cdir, True),
            "bg": page_url(bdir, True) if moving else "", "bgIntro": page_url(idir, True) if both else "",
            "edges": page_url(edges), "edgeN": n}


def prepare_shot(opts, work, total):
    """For a snapshot: of a cover video only the picture the frame shows is
    written (and its background, when that moves), as a loop of one. A
    crossfade of the loop's end (--cover-fade) is left out here, so a frame
    inside the crossfade shows the video's own picture."""

    moving = opts.still_background is None and not opts.background
    both = moving and bool(opts.intro_colours)
    cdir = os.path.join(work, "cover")
    bdir = os.path.join(work, "bg")
    idir = os.path.join(work, "bg_intro")
    os.makedirs(cdir)

    try:
        length = min(probe_duration(opts.cover), total)
    except (subprocess.CalledProcessError, ValueError):
        length = 0

    # The picture's place in the loop, worked out as the frame page does
    count = max(1, round(length * opts.fps))
    k = min(int(opts.cover_fade * opts.fps + 0.5), count // 3) if opts.cover_loop == "repeat" else 0
    n = count - k
    i = int(opts.snapshot * opts.fps + 0.5)

    if opts.cover_loop == "pingpong" and n > 1:
        span = 2 * n - 2
        i = i % span
        i = i if i < n else span - i
    else:
        i = i % n

    graph = "[0:v]%sscale=%d:%d:flags=lanczos:out_range=pc[c]" % (opts.cover_crop, opts.cover_w, opts.cover_h)
    outputs = ["-map", "[c]", "-frames:v", "1", "-q:v", "2", os.path.join(cdir, "000000.jpg")]

    if moving:
        os.makedirs(bdir)
        graph = ("[0:v]split[a][b];[a]%sscale=%d:%d:flags=lanczos:out_range=pc[c];"
                 "[b]%s[g]"
                 % (opts.cover_crop, opts.cover_w, opts.cover_h,
                    chain(backdrop_cut(opts, "format=yuv444p,"), backdrop(opts), backdrop_grain(opts, True),
                          "scale=out_range=pc")))
        outputs += ["-map", "[g]", "-frames:v", "1", "-q:v", "3", os.path.join(bdir, "000000.jpg")]

    if both:
        os.makedirs(idir)
        graph = ("[0:v]split[a][b];[a]%sscale=%d:%d:flags=lanczos:out_range=pc[c];%s"
                 % (opts.cover_crop, opts.cover_w, opts.cover_h, backdrop_both(opts, True)))
        outputs += ["-map", "[h]", "-frames:v", "1", "-q:v", "3", os.path.join(idir, "000000.jpg")]

    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (i / opts.fps), "-i", opts.cover,
                    "-filter_complex", graph] + outputs, check=True)

    if not os.path.exists(os.path.join(cdir, "000000.jpg")):
        sys.exit("No frame at %.2f s in the cover video %s" % (i / opts.fps, opts.cover))

    # The edge colours of that picture, in the layout of prepare_loop's file
    side = 96
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", os.path.join(cdir, "000000.jpg"), "-vf",
                                   "scale=%d:%d:flags=area" % (side, side), "-f", "rawvideo", "-pix_fmt", "rgb24",
                                   "-"])
    e = edges_of(raw, side)
    edges = os.path.join(work, "edges.u8")

    with open(edges, "wb") as fh:
        fh.write(bytes(v for name in ("top", "bottom", "left", "right") for c in e[name] for v in c))

    return {"count": 1, "mode": "repeat", "cover": page_url(cdir, True),
            "bg": page_url(bdir, True) if moving else "", "bgIntro": page_url(idir, True) if both else "",
            "edges": page_url(edges), "edgeN": side}


def page_html(template, lyrics_js, cfg):
    """The frame page with its config and the player's lyrics.js filled in."""

    # A </script> inside the data would end the script early
    data = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")

    return template.replace("/*LYRICS_JS*/", lyrics_js).replace("/*LIGHTS_JS*/", lights_js()).replace("/*CFG*/", data)


def lights_js():
    """What draws the beat lights (mvg_lights.js, beside this file): a part
    of the video's page, and of the GUI's live view of the lights."""

    try:

        with open(os.path.join(HERE, "mvg_lights.js"), encoding="utf-8") as fh:
            return fh.read()
    except OSError as err:
        sys.exit("error: mvg_lights.js is to be beside mvg_drum.py (%s)" % err)


class Progress:
    """Frames done, speed and time left: one updating line on a terminal."""

    def __init__(self, total, fps):
        """Start the clock."""

        self.total = total
        self.fps = fps
        self.tty = sys.stderr.isatty()
        self.t0 = time.time()
        self.shown = -1
        self.said = 0.0
        self.first = None

    @staticmethod
    def clock(s):
        """Seconds as m:ss or h:mm:ss."""

        s = int(max(0, s))
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)

        return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)

    def update(self, done):
        """Report after a frame; often on a terminal, otherwise every 5 % and
        at least every 10 s."""

        now = time.time()
        pct = done * 100 // max(1, self.total)

        # The speed is counted from the first frame: before it the workers
        # start their browsers and run the song up to their parts, which
        # would make the speed look far lower and the time left far longer
        if self.first is None:
            self.first = (now, done)

        if self.tty:

            if done % 5 and done != self.total:
                return
        elif pct // 5 == self.shown // 5 and now - self.said < 10 and done != self.total:
            return

        self.shown = pct
        self.said = now
        spent = now - self.t0
        since = now - self.first[0]
        bar = "#" * (pct // 4) + "-" * (25 - pct // 4)
        line = "[%s] %3d%%  %d/%d frames  video %s/%s  " % (
            bar, pct, done, self.total, self.clock(done / self.fps), self.clock(self.total / self.fps))

        # A speed only once there are a few seconds of frames to count
        if since >= 5 and done > self.first[1]:
            rate = (done - self.first[1]) / since
            line += "%.1f fps  %s spent  %s left" % (rate, self.clock(spent), self.clock((self.total - done) / rate))
        else:
            line += "starting, %s spent" % self.clock(spent)

        if self.tty:
            sys.stderr.write("\r" + line + "\x1b[K")
        else:
            sys.stderr.write(line + "\n")

        sys.stderr.flush()

    def end(self):
        """Close the line and give the total time."""

        if self.tty:
            sys.stderr.write("\n")

        spent = time.time() - self.t0
        print("rendered %d frames in %s (%.1f fps)" % (self.total, self.clock(spent), self.total / max(spent, 1e-6)),
              file=sys.stderr)


# The time stamps of --time, with the end of its row each starts at and
# what it shows
STAMPS = (("elapsed", "left", "the time played (1:23)"), ("remaining", "right", "the time left (-2:20)"),
          ("total", "center", "the song's length (3:43)"))


# The beat lights' boxes when none are given: from a strip along the frame's
# bottom, all of its width, to a small one right of the middle, and where
# in that one most lights go
BEATS_FROM_BOX = (-0.006, 0.85, 1.028, 0.145)
BEATS_TO_BOX = (0.657, 0.621, 0.12, 0.053)
BEATS_TO_POINT = (0.511, 0.529)

# The start boxes of the pairs of boxes after the first (--beats-pairs): a
# band along the top, one down the left edge and one down the right. Each
# goes to the first pair's end box unless said
BEATS_MORE_FROM = {2: (-0.006, 0.005, 1.028, 0.145), 3: (0.0, 0.1, 0.08, 0.8), 4: (0.92, 0.1, 0.08, 0.8)}

# The colours of their own the kinds of beat have when none are given, by
# kind and which of its two: the kick red, the snare blue
BEATS_COLOURS = {("kick", "1"): "#ff0000", ("snare", "1"): "#2400ff"}


# What the beat lights go by: the drums found in the music, and the notes of
# its melody
LIGHT_KINDS = ("kick", "snare", "hat", "tune")


def beat_kinds(text):
    """--beats-kinds (and --beats-leave-out, its opposite of before): none,
    or one or several of kick, snare, hat and tune, comma separated."""

    kinds = []

    for kind in text.replace(" ", "").split(","):

        if kind in ("", "none"):
            continue

        if kind not in LIGHT_KINDS:
            raise argparse.ArgumentTypeError("%r: use none, or kick, snare, hat, tune or several of them, like "
                                             "snare,hat" % kind)

        if kind not in kinds:
            kinds.append(kind)

    return kinds


def light_colours(opts, kind):
    """The beat lights' colours of one's own with their chances, [[colour,
    chance], ...]: the two for all kinds (kind ""), or a kind's own two
    ("kick_", "snare_", "hat_"). A colour not set, or without a chance, is
    not among them."""

    out = []

    for n in ("1", "2"):
        value = getattr(opts, "beats_%scolor_%s" % (kind, n))
        chance = max(0.0, min(1.0, getattr(opts, "beats_%schance_%s" % (kind, n))))

        if value and chance > 0:
            out.append([value, chance])

    return out


def beats_cfg(opts):
    """The beat lights' settings as the page takes them (CFG.beats), each
    within what it may be. For the video's page and for the GUI's live view
    of the lights alone."""

    # How far apart beat lights from the sides flare up, as the earlier
    # --beats-spread gave it; 0.5 is what they have when nothing is said
    spread = 0.5 if opts.beats_spread is None else max(0.0, min(1.0, opts.beats_spread))

    return {"leaveOut": [k for k in LIGHT_KINDS
                         if k not in opts.beats_kinds or k in opts.beats_leave_out],
            "opacity": max(0.0, min(2.0, opts.beats_opacity)), "fade": opts.beats_fade, "layer": opts.beats_layer,
            "size": max(0.2, min(4.0, opts.beats_size)), "life": max(0.3, min(10.0, opts.beats_life)),
            "depth": max(0.0, min(3.0, opts.beats_depth)), "toX": max(-0.5, min(1.5, opts.beats_to_x)),
            "toY": max(-1000.0, min(1000.0, opts.beats_to_y)),
            "from": opts.beats_from,
            "randomX": max(0.0, min(2000.0, opts.beats_random_x if opts.beats_random_x is not None
                                    else 0.0 if opts.beats_from == "places" else 288.0 * spread)),
            "randomY": max(0.0, min(2000.0, opts.beats_random_y if opts.beats_random_y is not None
                                    else 0.0 if opts.beats_from == "places" else 466.0 * spread)),
            "randomToX": max(0.0, min(2000.0, opts.beats_random_to_x)),
            "randomToY": max(0.0, min(2000.0, opts.beats_random_to_y)), "y": max(-1000.0, min(1000.0, opts.beats_y)),
            "x": max(-2000.0, min(2000.0, opts.beats_x)),
            "boxes": {"from": opts.beats_from_box, "fromAt": opts.beats_from_point,
                      "to": opts.beats_to_box, "toAt": opts.beats_to_point,
                      "follow": max(0.0, min(1.0, opts.beats_follow)),
                      "byWay": max(0.0, min(1.0, opts.beats_life_distance)),
                      "throw": max(0.0, min(3.0, opts.beats_gravity_throw)),
                      "spread": max(0.0, min(360.0, opts.beats_gravity_spread)),
                      "viaRandom": max(0.0, min(1.0, opts.beats_via_random)), "pace": opts.beats_pace,
                      "keysLoop": keys_loop_seconds(opts), "keysFrom": max(0.0, opts.beats_keys_loop_from),
                      "keysEase": opts.beats_keys_ease,
                      "bornSoft": max(0.0, min(100.0, opts.beats_from_mask_soft)),
                      "pairs": box_pairs(opts)} if not opts.beats_no_boxes else None,
            "colours": light_colours(opts, ""),
            "kindColours": {kind: light_colours(opts, kind + "_") for kind in LIGHT_KINDS},
            "grow": {"all": opts.beats_grow == "all", "from": max(0.02, min(1.0, opts.beats_grow_from)),
                     "past": max(0.0, min(3.0, opts.beats_from_mask_swell)),
                     "time": max(0.05, min(2.0, opts.beats_grow_time)),
                     "jelly": max(0.0, min(1.0, opts.beats_grow_jelly))},
            "shape": opts.beats_shape, "sway": max(0.0, min(1.0, opts.beats_sway)),
            "sense": {kind: round(max(0.0, min(1.0, getattr(opts, "beats_%s_sensitivity" % kind))) * 20)
                      for kind in LIGHT_KINDS},
            "kindSize": {kind: max(0.1, min(5.0, getattr(opts, "beats_%s_size" % kind)))
                         for kind in LIGHT_KINDS},
            "kindBright": {kind: max(0.0, min(3.0, getattr(opts, "beats_%s_brightness" % kind)))
                           for kind in LIGHT_KINDS},
            "strength": max(0.0, min(3.0, opts.beats_strength)), "afterIntro": opts.beats_after_intro}


def on_beat(text):
    """--beats-on-beat: where a pair's light is when its beat is heard:
    start (born then), end (at its place in the end box) or the number of a
    pull point (1 - 8) it passes then."""

    text = (text or "").strip().lower()

    if text in ("", "start"):
        return "start"

    if text == "end":
        return "end"

    try:
        n = int(text)
    except ValueError:
        n = 0

    if not 1 <= n <= 8:
        raise argparse.ArgumentTypeError("%r: use start, end or a pull point's number, 1 - 8" % text)

    return n


def box_pairs(opts):
    """The pairs of boxes the lights go by, --beats-pairs of them: each its
    start box and point, its end box and point, and the kinds of beat it
    is for. The first is --beats-from-box and the others of that name."""

    pairs = [{"from": opts.beats_from_box, "fromAt": opts.beats_from_point, "to": opts.beats_to_box,
              "toAt": opts.beats_to_point, "kinds": opts.beats_box_kinds, "gravity": opts.beats_gravity,
              "ground": opts.beats_gravity_ground, "via": opts.beats_via, "fromKeys": opts.beats_from_keys,
              "toKeys": opts.beats_to_keys, "fall": opts.beats_gravity_after_via,
              "fallFrom": opts.beats_fall_from, "onBeat": opts.beats_on_beat,
              "shape": opts.beats_shape, "tuneFrom": opts.beats_tune_from,
              "born": painted_bits(opts.beats_from_mask, "--beats-from-mask", opts),
              "gone": painted_bits(opts.beats_to_mask, "--beats-to-mask", opts),
              "allOver": opts.beats_mask_all_over}]

    for n in range(2, max(1, min(4, opts.beats_pairs)) + 1):
        mine = {what: getattr(opts, "beats_%d_%s" % (n, what))
                for what in ("from_box", "from_point", "to_box", "to_point", "kinds", "gravity", "gravity_ground",
                             "via", "from_keys", "to_keys", "gravity_after_via", "on_beat", "shape", "tune_from", "from_mask",
                             "to_mask", "mask_all_over", "fall_from")}
        pairs.append({"from": mine["from_box"], "fromAt": mine["from_point"], "to": mine["to_box"],
                      "toAt": mine["to_point"], "kinds": mine["kinds"], "gravity": mine["gravity"],
                      "ground": mine["gravity_ground"], "via": mine["via"], "fromKeys": mine["from_keys"],
                      "toKeys": mine["to_keys"], "fall": mine["gravity_after_via"],
                      "fallFrom": mine["fall_from"], "onBeat": mine["on_beat"],
                      "shape": mine["shape"], "tuneFrom": mine["tune_from"],
                      "born": painted_bits(mine["from_mask"], "--beats-%d-from-mask" % n, opts),
                      "gone": painted_bits(mine["to_mask"], "--beats-%d-to-mask" % n, opts),
                      "allOver": mine["mask_all_over"]})

    # A moving pull point's keyframes all of one length: where some say
    # the spread and some do not, those that do not have --beats-via-random,
    # and where some say how much faster, those that do not 1. A spread
    # less than 0 in one is --beats-via-random too
    spread = max(0.0, min(1.0, opts.beats_via_random))

    for pair in pairs:

        for point in pair["via"]:

            if isinstance(point, dict):
                most = max(len(k) for k in point["keys"])
                point["keys"] = [(k + [spread, 1.0])[:most] if len(k) < most else k for k in point["keys"]]

                for k in point["keys"]:

                    if len(k) > 4 and k[4] < 0:
                        k[4] = spread

    return pairs


def frame_box(text):
    """--beats-from-box and --beats-to-box: LEFT,TOP,WIDTH,HEIGHT in parts of
    the frame. Any size, none at all too (a line or a point), and any place,
    past the frame's edges as well."""

    try:
        left, top, width, height = [float(v) for v in text.replace(" ", "").split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("%r: use LEFT,TOP,WIDTH,HEIGHT in parts of the frame, like "
                                         "0.4,0.6,0.55,0.3" % text)

    if width < 0 or height < 0:
        raise argparse.ArgumentTypeError("%r: the width and the height cannot be less than 0" % text)

    return [max(-2.0, min(3.0, left)), max(-2.0, min(3.0, top)), min(5.0, width), min(5.0, height)]


def keys_loop(text):
    """--beats-keys-loop: off (or 0), video, or seconds."""

    word = (text or "").strip().lower()

    if word in ("", "off", "none", "no"):
        return 0.0

    if word == "video":
        return "video"

    try:
        sec = float(word)
    except ValueError:
        raise argparse.ArgumentTypeError("%r: use off, video or a number of seconds" % text)

    if sec < 0:
        raise argparse.ArgumentTypeError("%r: the seconds a round of the keyframes takes, 0 for none" % text)

    return sec


def video_round(path, mode, fade, fps):
    """How long one round of a looping video takes in the video, seconds, as
    the frame page plays it: its frames at the video's rate less those a
    crossfade of its end into its start takes (--background-fade, with
    repeat), or there and back with pingpong."""

    count = max(1, round(probe_duration(path) * fps))
    n = count - (min(int(fade * fps + 0.5), count // 3) if mode == "repeat" else 0)

    return (2 * n - 2 if mode == "pingpong" and n > 1 else n) / fps


def keys_loop_seconds(opts):
    """--beats-keys-loop as seconds, 0 for none. video: one round of what
    moves behind the lights: a --background video, else the cover's video
    (which the background is made from unless it is a still frame of it).
    Without a video there is no round and the keyframes do not loop."""

    if opts.beats_keys_loop != "video":
        return float(opts.beats_keys_loop or 0)

    def is_video(path):
        return bool(path) and os.path.isfile(path) and os.path.splitext(path)[1].lower() in VIDEO_TYPES

    try:

        if is_video(opts.background):
            return round(video_round(opts.background, opts.background_loop, opts.background_fade, opts.fps), 4)

        if is_video(opts.cover):
            return round(video_round(opts.cover, opts.cover_loop, opts.cover_fade, opts.fps), 4)
    except (subprocess.CalledProcessError, ValueError, OSError):
        pass

    print("--beats-keys-loop video: there is no video to loop with, the keyframes do not loop", file=sys.stderr)

    return 0.0


def via_points(text):
    """--beats-via: points the lights' way bends towards on its way to the
    end box, none or several, semicolon separated, each X,Y in parts of
    the frame with how strongly it pulls after them, X,Y,PULL (1 unless
    said: the way goes through it; 0.5 halfway there; up to 3), and after
    that how far about it the lights go by it, X,Y,PULL,SPREAD (0 - 1;
    unless said, or less than 0, --beats-via-random), and then how much
    faster the lights go as they pass it, X,Y,PULL,SPREAD,SPEED (0.2 - 5;
    1, as unless said, not at all). A point that moves: its keyframes,
    SECONDS:X,Y[,PULL[,SPREAD[,SPEED]]] separated by |, which go as the boxes'
    keyframes do (--beats-keys-ease, --beats-keys-loop)."""

    def one(part):
        try:
            nums = [float(v) for v in part.split(",")]
        except ValueError:
            nums = []

        if len(nums) not in (2, 3, 4, 5):
            raise argparse.ArgumentTypeError("%r: use X,Y, X,Y,PULL, X,Y,PULL,SPREAD or X,Y,PULL,SPREAD,SPEED in parts of the frame, "
                                             "points separated by semicolons, like 0.5,0.2;0.7,0.4,0.6, a moving "
                                             "one as keyframes SECONDS:X,Y[,PULL[,SPREAD[,SPEED]]] separated by |, like "
                                             "0:0.5,0.2|8:0.6,0.4" % part)

        point = [max(-2.0, min(3.0, nums[0])), max(-2.0, min(3.0, nums[1])),
                 max(0.0, min(3.0, nums[2] if len(nums) >= 3 else 1.0))]

        if len(nums) >= 4:
            point.append(-1.0 if nums[3] < 0 else max(0.0, min(1.0, nums[3])))

        if len(nums) == 5:
            point.append(max(0.2, min(5.0, nums[4])))

        return point

    points = []

    for part in (text or "").replace(" ", "").split(";"):

        if part in ("", "none"):
            continue

        # A point with keyframes: kept in time order, as the boxes' are
        if ":" in part:
            keys = []

            for key in part.split("|"):

                if not key:
                    continue

                at, _, rest = key.partition(":")

                try:
                    sec = max(0.0, float(at))
                except ValueError:
                    raise argparse.ArgumentTypeError("%r: a keyframe of a pull point is SECONDS:X,Y[,PULL]" % key)

                keys.append([sec] + one(rest))

            if keys:
                points.append({"keys": sorted(keys, key=lambda k: k[0])})

            continue

        points.append(one(part))

    return points[:8]


def box_keys(text):
    """--beats-from-keys and --beats-to-keys: where a box is at moments of
    the song, none or several, semicolon separated, each SECONDS:L,T,W,H
    (the box as --beats-from-box has it). Between them the box goes there
    on a smooth way, setting off and coming to rest slowly at the first
    and last; before the first and after the last it stays there."""

    keys = []

    for part in (text or "").replace(" ", "").split(";"):

        if part in ("", "none"):
            continue

        try:
            at, box = part.split(":", 1)
            keys.append([max(0.0, float(at))] + frame_box(box))
        except (ValueError, argparse.ArgumentTypeError):
            raise argparse.ArgumentTypeError("%r: use SECONDS:LEFT,TOP,WIDTH,HEIGHT, moments separated by "
                                             "semicolons, like 12:0.1,0.6,0.3,0.2;30:0.5,0.6,0.3,0.2" % part)

    keys.sort(key=lambda key: key[0])

    return keys


def box_point(text):
    """--beats-from-point and --beats-to-point: X,Y in parts of the box,
    0,0 its top left corner and 1,1 its bottom right one."""

    try:
        x, y = [float(v) for v in text.replace(" ", "").split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("%r: use X,Y in parts of the box, like 0.5,0.5 for its middle" % text)

    return [max(0.0, min(1.0, x)), max(0.0, min(1.0, y))]


# What a box (--boxes) is unless said: where it is, how large, how it looks
BOX_DEFAULT = {"follow": "frame", "layer": "back", "x": 760.0, "y": 340.0, "w": 400.0, "h": 220.0, "dark": 0.6,
               "soft": 0.4, "color": "#000000", "round": 24.0, "fade": [], "fade_length": 0.5, "fade_lengths": {}}


def box_list(text):
    """--boxes: a JSON list of boxes, each an object with any of the keys
    of BOX_DEFAULT; the others take their defaults. follow: frame (x, y,
    w, h are its left, top, width and height, px at 1080p) or title (x, y
    move it from the title and the by-line, px at 1080p, and w, h are
    times what they need, as --title-shade-width and -height). layer:
    background (over the background, under all else), cover (over the
    spectrum and the lights behind, under the cover), front (over the cover
    and the spectrum, under the title and the lyrics) or top (over all, the
    text too); back is the older word for background, or for front where
    the box follows the title. fade: the sides it fades out to,
    each as far in as fade_length, or as fade_lengths has it for that side
    ({"top": 0.3, "left": 0.8}). Each value is kept within its range."""

    text = (text or "").strip()

    if text in ("", "none", "[]"):
        return []

    try:
        given = json.loads(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError("--boxes is a JSON list of boxes: %s" % err)

    if not isinstance(given, list):
        raise argparse.ArgumentTypeError("--boxes is a JSON list of boxes, like [{\"x\": 100, \"y\": 80}]")

    boxes = []

    for one in given[:40]:

        if not isinstance(one, dict):
            raise argparse.ArgumentTypeError("each box in --boxes is a JSON object")

        box = dict(BOX_DEFAULT)
        title = one.get("follow") == "title"

        if title:
            box.update(w=1.0, h=1.0, x=0.0, y=0.0)

        for key, value in one.items():

            if key not in BOX_DEFAULT:
                continue

            if key in ("follow", "layer", "color"):
                box[key] = str(value)
            elif key == "fade":
                box[key] = shade_sides(",".join(value) if isinstance(value, list) else str(value))
            elif key == "fade_lengths":

                if not isinstance(value, dict):
                    raise argparse.ArgumentTypeError("box fade_lengths: a JSON object of sides, like {\"top\": 0.3}")

                box[key] = {}

                for side, length in value.items():

                    if side not in ("top", "bottom", "left", "right"):
                        continue

                    try:
                        box[key][side] = max(0.1, min(1.0, float(length)))
                    except (TypeError, ValueError):
                        raise argparse.ArgumentTypeError("box fade_lengths %s: %r is not a number" % (side, length))
            else:

                try:
                    box[key] = float(value)
                except (TypeError, ValueError):
                    raise argparse.ArgumentTypeError("box %s: %r is not a number" % (key, value))

        box["follow"] = "title" if title else "frame"
        box["layer"] = box["layer"] if box["layer"] in ("back", "background", "cover", "front", "top") else "back"
        box["color"] = "#%02x%02x%02x" % tuple(colour(box["color"]) or (0, 0, 0))
        top = 4.0 if title else 4000.0
        low = 0.3 if title else 4.0
        box["w"] = max(low, min(top, box["w"]))
        box["h"] = max(low, min(top, box["h"]))
        box["x"] = max(-4000.0, min(4000.0, box["x"]))
        box["y"] = max(-4000.0, min(4000.0, box["y"]))
        box["dark"] = max(0.0, min(1.0, box["dark"]))
        box["soft"] = max(0.0, min(1.0, box["soft"]))
        box["round"] = max(0.0, min(500.0, box["round"]))
        box["fade_length"] = max(0.1, min(1.0, box["fade_length"]))
        box["fade_lengths"] = dict(box["fade_lengths"])
        boxes.append(box)

    return boxes


def all_boxes(opts):
    """The boxes to draw: those of --boxes, and the dark area behind the
    title of --title-shade where that is set, as a box that follows the
    title (the way the two were said before there were boxes)."""

    boxes = list(opts.boxes)

    if opts.title_shade > 0:
        boxes.append(dict(BOX_DEFAULT, follow="title", layer="back", dark=max(0.0, min(1.0, opts.title_shade)),
                          soft=max(0.0, min(1.0, opts.title_shade_soft)), round=-1.0,
                          w=max(0.3, min(4.0, opts.title_shade_width)), h=max(0.3, min(4.0, opts.title_shade_height)),
                          x=max(-2000.0, min(2000.0, opts.title_shade_x)),
                          y=max(-2000.0, min(2000.0, opts.title_shade_y)), fade=list(opts.title_shade_fade),
                          fade_length=max(0.1, min(1.0, opts.title_shade_fade_length))))

    return boxes


def shade_sides(text):
    """--title-shade-fade: none, or one or several of top, bottom, left and
    right, comma separated."""

    sides = []

    for part in text.replace(" ", "").split(","):

        if part in ("", "none"):
            continue

        if part not in ("top", "bottom", "left", "right"):
            raise argparse.ArgumentTypeError("%r: use none, or top, bottom, left, right or several of them, "
                                             "like bottom,right" % part)

        if part not in sides:
            sides.append(part)

    return sides


def time_parts(text):
    """--time: none, or one or several of elapsed, remaining and total,
    comma separated. Earlier names are taken too: left for remaining, both
    for elapsed,remaining."""

    parts = []

    for part in text.replace(" ", "").replace("both", "elapsed,remaining").split(","):
        part = "remaining" if part == "left" else part

        if part in ("", "none"):
            continue

        if part not in [name for name, _, _ in STAMPS]:
            raise argparse.ArgumentTypeError("%r: use none, or elapsed, remaining, total or several of them, "
                                             "like elapsed,remaining,total" % part)

        if part not in parts:
            parts.append(part)

    return parts


STAR_SHAPES = ("streak", "round", "spark")
FX_KINDS = ("fog", "bokeh", "spores", "stars")
PANEL_KINDS = ("vinyl", "visualizer", "notes", "words")


def fx_kinds(text):
    """--fx: none, one moving background or several, comma separated."""

    kinds = []

    for part in text.replace(" ", "").split(","):

        if not part or part == "none":
            continue

        if part not in FX_KINDS:
            raise argparse.ArgumentTypeError("%r: use none, stars, bokeh, spores, fog, or several like "
                                             "stars,bokeh" % part)

        kinds.append(part)

    return [kind for kind in FX_KINDS if kind in kinds]


def panel_kinds(text):
    """--panel: what is there instead of lyrics, one thing or several,
    comma separated. auto is the record; none, and drum (lyrics, which are
    not there to show), nothing."""

    kinds = []

    for part in text.replace(" ", "").split(","):

        if not part or part in ("none", "drum"):
            continue

        if part == "auto":
            part = "vinyl"

        if part not in PANEL_KINDS:
            raise argparse.ArgumentTypeError("%r: use auto, vinyl, visualizer, notes, words, none, or several "
                                             "like vinyl,notes" % part)

        kinds.append(part)

    return [kind for kind in PANEL_KINDS if kind in kinds]


LIVING_PLACES = ("background", "cover")
LIVING_FOLLOWS = ("kick", "snare", "hat", "bass") + tuple("stem-" + stem for stem in mvg_stems.STEMS) + ("none",)


def living_places(text):
    """--living-lights-on: the background, the cover or both, comma
    separated."""

    places = []

    for part in text.replace(" ", "").split(","):

        if not part:
            continue

        if part not in LIVING_PLACES:
            raise argparse.ArgumentTypeError("%r: use background, cover, or both as background,cover" % part)

        places.append(part)

    return [place for place in LIVING_PLACES if place in places]


def fog_path(opts, lead):
    """The fog's path in one place as the frame page takes it: its two
    ends, its bend and the fog's width and height at each end (a height
    not given: as wide, a circle). lead: fog_ for the background's path,
    fog_cover_ for the cover's."""

    def of(name, low, high):
        value = getattr(opts, lead + name)

        return None if value is None else max(low, min(high, value))

    return {"fromX": of("from_x", -2.0, 2.0), "fromY": of("from_y", -2.0, 2.0),
            "fromSize": of("from_size", 0.3, 10.0), "fromHeight": of("from_height", 0.1, 10.0),
            "toX": of("to_x", -2.0, 2.0), "toY": of("to_y", -2.0, 2.0),
            "toSize": of("to_size", 0.3, 10.0), "toHeight": of("to_height", 0.1, 10.0),
            "bendX": of("bend_x", -2.0, 2.0), "bendY": of("bend_y", -2.0, 2.0)}


FOG_LOOK = ("amount", "turbulence", "soft", "opacity", "travel", "color", "behind_lights", "lights_soft",
            "lights_reach", "fade_end")


def fog_look(opts, lead):
    """How the fog looks in one place, as the frame page takes it. lead:
    fog_ for the background's, fog_cover_ for the cover's, each of which
    not given is the background's."""

    def of(name):
        own = getattr(opts, lead + name, None)

        return getattr(opts, "fog_" + name) if own is None else own

    reach = of("lights_reach")

    return {"amount": max(4, min(80, of("amount"))), "opacity": max(0.0, min(3.0, of("opacity"))),
            "fadeEnd": max(0.0, min(1.0, of("fade_end"))),
            "travel": max(3.0, min(60.0, of("travel"))), "color": of("color"),
            "behind": max(0.0, min(1.0, of("behind_lights"))), "soft": max(0.0, min(12.0, of("lights_soft"))),
            "turbulence": max(0.0, min(3.0, of("turbulence"))), "blur": max(0.0, min(6.0, of("soft"))),
            "reach": None if reach is None else max(0.0, min(1.0, reach))}


def spores_blur(opts):
    """How blurred the background's motes are, as the spread of a blur in
    px of the frame: the background's own blur unless --spores-blur says
    another. The background is blurred by a box of so many px each way,
    twice over (see backdrop_blur), which spreads a point about as a
    blur of four fifths of that does."""

    blur = opts.background_blur if opts.spores_blur is None else opts.spores_blur
    blur = max(0.0, min(100.0, blur))

    if blur <= 0:
        return 0

    reach = max(2, round(blur * opts.height / 1080))

    return math.sqrt(((2 * reach + 1) ** 2 - 1) / 6)


def living_cfg(opts):
    """The picture's own lights as the frame page takes them, None without
    them (--living-lights)."""

    if not opts.living_lights or not opts.living_lights_on:
        return None

    return {"on": opts.living_lights_on, "strength": max(0.0, min(3.0, opts.living_lights_strength)),
            "glow": max(0.0, min(3.0, opts.living_lights_glow)),
            "cool": opts.living_lights_cool, "warm": opts.living_lights_warm,
            "sense": max(0.0, min(1.0, opts.living_lights_sensitivity)),
            "fade": max(0.0, min(1.0, opts.living_lights_fade))}


# What the effects painted in the picture can follow: a band of the song,
# a drum's beats found in it, or nothing
HEARD_BANDS = ("drone", "bass", "mids", "highs")
DRUMS = ("kick", "snare", "hat")
FOLLOWED_STEMS = tuple("stem-" + stem for stem in mvg_stems.STEMS)
HEARD = HEARD_BANDS + DRUMS + FOLLOWED_STEMS + ("none",)

# Where something is heard: in the whole song, or in one of its stems
SOURCES = ("mix",) + mvg_stems.STEMS


def carvings_cfg(opts):
    """The glowing carvings as the frame page takes them, None without them
    (--carvings) or with nothing painted for them."""

    mask = painted_bits(opts.carvings_mask, "--carvings-mask", opts) if opts.carvings > 0 else None

    if not mask or not opts.carvings_on:
        return None

    first = list(opts.carvings_color or CARVINGS_COLOUR)

    return {"strength": min(3.0, opts.carvings), "on": opts.carvings_on, "mask": mask, "lines": opts.carvings_lines,
            "follow": opts.carvings_follow, "way": opts.carvings_way,
            "travel": max(0.0, min(10.0, opts.carvings_travel)), "rest": max(0.0, min(1.0, opts.carvings_rest)),
            "glow": max(0.0, min(4.0, opts.carvings_glow)), "sense": max(0.0, min(1.0, opts.carvings_sensitivity)),
            "colors": [first, list(opts.carvings_color_2 or first)]}


CARVINGS_COLOUR = (255, 122, 30)


# The layers of the music that can each have a part of the picture, and
# what each follows and does unless said
LAYER_KINDS = {1: ("bass", "sway"), 2: ("drone", "light"), 3: ("mids", "light"), 4: ("highs", "sparks"),
               5: ("kick", "swell")}
LAYER_DOES = ("light", "sway", "swell", "sparks")


def layers_cfg(opts):
    """The layers of the music as the frame page takes them, None without
    any (--layer-1 to --layer-5) that has a part of the picture painted."""

    out = []

    for n in LAYER_KINDS:
        much = getattr(opts, "layer_%d" % n)
        mask = painted_bits(getattr(opts, "layer_%d_mask" % n), "--layer-%d-mask" % n, opts) if much > 0 else None

        if mask:
            tint = getattr(opts, "layer_%d_color" % n)
            out.append({"n": n, "much": min(4.0, much), "mask": mask, "follow": getattr(opts, "layer_%d_follow" % n),
                        "does": getattr(opts, "layer_%d_does" % n), "color": list(tint) if tint else None})

    if not out or not opts.layers_on:
        return None

    return {"on": opts.layers_on, "sense": max(0.0, min(1.0, opts.layers_sensitivity)), "list": out}


def strands_cfg(opts):
    """The strands that move with the music as the frame page takes them,
    None without them (--strands) or with nothing painted for them."""

    mask = painted_bits(opts.strands_mask, "--strands-mask", opts) if opts.strands > 0 else None

    if not mask or not opts.strands_on:
        return None

    return {"much": min(4.0, opts.strands), "on": opts.strands_on, "mask": mask, "cool": opts.strands_cool,
            "warm": opts.strands_warm, "way": opts.strands_way, "length": max(0.02, min(2.0, opts.strands_length)),
            "speed": max(0.02, min(4.0, opts.strands_speed)), "glow": max(0.0, min(3.0, opts.strands_glow)),
            "thick": max(0.3, min(5.0, opts.strands_thick)), "sense": max(0.0, min(1.0, opts.strands_sensitivity))}


def echoes_cfg(opts):
    """The ghosts of a painted figure as the frame page takes them, None
    without them (--echoes) or with nothing painted for them."""

    mask = painted_bits(opts.echoes_mask, "--echoes-mask", opts) if opts.echoes > 0 else None

    if not mask or not opts.echoes_on:
        return None

    return {"strength": min(3.0, opts.echoes), "on": opts.echoes_on, "mask": mask, "follow": opts.echoes_follow,
            "sense": max(0.0, min(1.0, opts.echoes_sensitivity)), "copies": max(1, min(6, opts.echoes_copies)),
            "distance": max(0.05, min(4.0, opts.echoes_distance)), "life": max(0.1, min(5.0, opts.echoes_life)),
            "grow": max(-0.5, min(2.0, opts.echoes_grow)), "angle": math.radians(opts.echoes_angle % 360),
            "sides": {"both": [-1, 1], "back": [-1], "forward": [1]}[opts.echoes_sides],
            "colors": [list(opts.echoes_color), list(opts.echoes_color_2)]}


def wake_cfg(opts):
    """How the picture wakes up as the frame page takes it, None where it
    is there from the start (--wake)."""

    if opts.wake <= 0 or not opts.wake_on:
        return None

    parts = []

    for n in WAKE_PARTS:
        mask = painted_bits(getattr(opts, "wake_%d_mask" % n), "--wake-%d-mask" % n, opts)

        if mask:
            at = getattr(opts, "wake_%d_at" % n)
            parts.append({"n": n, "mask": mask, "at": None if at is None else max(0.0, at)})

    # (the first part once the opening is over, unless said)
    start = getattr(opts, "opening", 0.0) if opts.wake_start is None else opts.wake_start

    return {"end": opts.wake, "start": max(0.0, min(opts.wake, start)), "on": opts.wake_on,
            "dark": max(0.0, min(1.0, opts.wake_dark)), "fade": max(0.1, min(30.0, opts.wake_fade)),
            "flare": max(0.0, min(3.0, opts.wake_flare)), "parts": parts}


# How many parts can be painted that wake up one by one
WAKE_PARTS = (1, 2, 3, 4)


def camera_beats(opts):
    """Whether the camera goes by the kicks, which it lets go of a push on
    as well."""

    return any(camera["punch"] or camera["shake"] or camera["push"] for camera in cameras_seen(opts))


def art_heard(opts):
    """Whether something painted in the picture goes by how the song
    sounds, which then takes its samples."""

    return bool(carvings_cfg(opts) or echoes_cfg(opts) or wake_cfg(opts) or camera_beats(opts)
                or strands_cfg(opts) or layers_cfg(opts))


def art_beats(opts):
    """Whether something painted in the picture follows a drum, whose beats
    are then found in the music."""

    return bool(echoes_cfg(opts) or wake_cfg(opts) or camera_beats(opts)) \
        or (bool(carvings_cfg(opts)) and opts.carvings_follow in DRUMS) \
        or any(own["follow"] in DRUMS for own in (layers_cfg(opts) or {"list": []})["list"]) \
        or (bool(strands_cfg(opts)) and bool({opts.strands_cool, opts.strands_warm} & set(DRUMS)))


# How many places across the frame a mask from a picture is kept in
MASK_COLS = 192


def painted_places(text, flag, opts, levels):
    """A mask painted over the frame, as the frame page takes it: how many
    places across and down the frame, and what is painted on each, row by
    row, as base64. Without levels a bit a place, set where there is
    paint, the first place in a byte's highest bit; with levels a byte a
    place, how much paint (0 - 255). Given so, as COLSxROWS:BASE64 (how
    the GUI keeps what is painted on its preview), or as a picture,
    stretched over the frame, whose grey is read by the one that asks.
    None for no text; for a picture its grey, a byte a place."""

    text = (text or "").strip()

    if not text:
        return None

    given = re.fullmatch(r"(\d{1,3})x(\d{1,3}):([A-Za-z0-9+/]*=*)", text)

    if given:
        cols, rows = int(given.group(1)), int(given.group(2))

        try:
            packed = base64.b64decode(given.group(3), validate=True)
        except (binascii.Error, ValueError):
            packed = b""

        if (not 1 <= cols <= 256 or not 1 <= rows <= 256
                or len(packed) != (cols * rows if levels else (cols * rows + 7) // 8)):
            sys.exit("%s: not a mask, %s" % (flag, text[:40]))

        return {"cols": cols, "rows": rows, "packed": given.group(3)}

    if not os.path.isfile(text):
        sys.exit("%s: no such picture, and not a mask as COLSxROWS:BASE64: %s" % (flag, text[:80]))

    cols = MASK_COLS
    rows = max(1, min(256, round(cols * opts.height / opts.width)))
    grey = subprocess.run(["ffmpeg", "-v", "error", "-i", text, "-frames:v", "1",
                           "-vf", "scale=%d:%d:flags=area,format=gray" % (cols, rows), "-f", "rawvideo", "-"],
                          stdout=subprocess.PIPE).stdout

    if len(grey) != cols * rows:
        sys.exit("%s: cannot read the picture %s" % (flag, text))

    return {"cols": cols, "rows": rows, "grey": grey}


def light_mask(opts):
    """--living-lights-mask as the frame page takes it: a bit for each
    place of the frame, set where the picture's lights are kept out. Of a
    picture, where it is dark. None without a mask."""

    found = painted_places(opts.living_lights_mask, "--living-lights-mask", opts, False)

    if not found:
        return None

    if "grey" not in found:
        return {"cols": found["cols"], "rows": found["rows"], "bits": found["packed"]}

    bits = bytearray((found["cols"] * found["rows"] + 7) // 8)

    for i, value in enumerate(found["grey"]):

        if value < 128:
            bits[i >> 3] |= 0x80 >> (i & 7)

    return {"cols": found["cols"], "rows": found["rows"], "bits": base64.b64encode(bytes(bits)).decode("ascii")}


def rain_mask(opts):
    """--rain-splash-mask as the frame page takes it: a bit for each place
    of the frame, set where drops splash. Of a picture, where it is light.
    None without a mask."""

    return painted_bits(opts.rain_splash_mask, "--rain-splash-mask", opts)


# How many things in the picture can stand in the rain, each painted
WEATHER_THINGS = 6


def weather_things(opts):
    """The things in the picture that stand in the rain and the snow
    (--weather-objects), as the frame page takes them: those that are
    painted."""

    out = []

    def part(name):
        """A setting that is a part of something, 0 - 1."""

        return max(0.0, min(1.0, getattr(opts, name)))

    for n in range(1, max(0, min(WEATHER_THINGS, opts.weather_objects)) + 1):
        mask = painted_bits(getattr(opts, "weather_object_%d_mask" % n), "--weather-object-%d-mask" % n, opts)

        if not mask:
            continue

        rain, snow = "rain_object_%d_" % n, "snow_object_%d_" % n
        where, stays = getattr(opts, rain + "where"), getattr(opts, snow + "stays")
        out.append({"n": n, "mask": mask, "shape": getattr(opts, "weather_object_%d_shape" % n), "through": part("weather_object_%d_through" % n),
                    "rain": {"front": part(rain + "front"), "splashes": part(rain + "splashes"),
                             "where": where,
                             "mask": painted_bits(getattr(opts, rain + "splash_mask"),
                                                  "--rain-object-%d-splash-mask" % n, opts)
                             if where == "painted" else None},
                    "snow": {"front": part(snow + "front"), "stays": stays, "amount": part(snow + "amount"),
                             "mask": painted_bits(getattr(opts, snow + "mask"), "--snow-object-%d-mask" % n, opts)
                             if stays == "painted" else None}})

    return out


def option_now(dest):
    """An option's name now, of one it had before: the things that stood in
    the rain alone, before they stood in the snow too."""

    return re.sub(r"^rain_(objects$|object_\d_(?:mask|through)$)", r"weather_\1", dest)


def painted_bits(text, name, opts):
    """A mask of places painted over the frame (as the GUI paints them, or
    a picture light where they are) as the frame page takes it: a bit for
    each. None without one."""

    found = painted_places(text, name, opts, False)

    if not found:
        return None

    if "grey" not in found:
        return {"cols": found["cols"], "rows": found["rows"], "bits": found["packed"]}

    bits = bytearray((found["cols"] * found["rows"] + 7) // 8)

    for i, value in enumerate(found["grey"]):

        if value >= 128:
            bits[i >> 3] |= 0x80 >> (i & 7)

    return {"cols": found["cols"], "rows": found["rows"], "bits": base64.b64encode(bytes(bits)).decode("ascii")}


def settle_places(text):
    """--snow-settle-on: none, or one or several of cover, title, artist,
    arm, ground and mask, comma separated."""

    kinds = []

    for part in (text or "").replace(" ", "").split(","):

        if not part or part == "none":
            continue

        if part not in SETTLE_PLACES:
            raise argparse.ArgumentTypeError("%r: use none, or cover, title, artist, arm, ground, mask, several like "
                                             "title,ground" % part)

        kinds.append(part)

    return [kind for kind in SETTLE_PLACES if kind in kinds]


SETTLE_PLACES = ("cover", "title", "artist", "arm", "ground", "mask")


def splash_places(text):
    """--rain-splash-on: none, or one or several of cover, title, artist,
    wave and mask, comma separated."""

    kinds = []

    for part in (text or "").replace(" ", "").split(","):

        if not part or part == "none":
            continue

        if part not in SPLASH_PLACES:
            raise argparse.ArgumentTypeError("%r: use none, or cover, title, artist, wave, mask, several like "
                                             "cover,title" % part)

        kinds.append(part)

    return [kind for kind in SPLASH_PLACES if kind in kinds]


SPLASH_PLACES = ("cover", "title", "artist", "wave", "mask")


def light_added(opts):
    """--living-lights-add as the frame page takes it: a byte for each
    place of the frame, how much light is added there to what the picture
    has (0 none - 255 a full light). Of a picture, how bright it is. None
    with nothing added."""

    found = painted_places(opts.living_lights_add, "--living-lights-add", opts, True)

    if not found:
        return None

    levels = found["packed"] if "grey" not in found else base64.b64encode(found["grey"]).decode("ascii")

    return {"cols": found["cols"], "rows": found["rows"], "levels": levels}


def weather_cfg(opts):
    """The rain and the lightning for the page, each where it is set."""

    rain = None
    lightning = None

    if opts.rain > 0:

        # (the wave splashed on as one of the things, or as it was said
        # before it was one: --rain-wave-splashes)
        on = list(opts.rain_splash_on)
        much = {place: max(0.0, min(1.0, opts.rain_on_objects if getattr(opts, "rain_on_" + place) is None
                                    else getattr(opts, "rain_on_" + place)))
                for place in SPLASH_PLACES}

        if "wave" not in on and opts.rain_wave_splashes > 0:
            on.append("wave")
            much["wave"] = max(0.0, min(1.0, opts.rain_wave_splashes))

        rain = {"amount": min(1.0, opts.rain), "speed": max(0.3, min(3.0, opts.rain_speed)),
                "angle": max(-60.0, min(60.0, opts.rain_angle)), "length": max(0.3, min(3.0, opts.rain_length)),
                "size": max(0.3, min(3.0, opts.rain_size)), "opacity": max(0.0, min(1.0, opts.rain_opacity)),
                "color": list(opts.rain_color or (210, 220, 232)),
                "splashes": max(0.0, min(1.0, opts.rain_splashes)),
                "ground": max(0.2, min(0.98, opts.rain_ground)), "layer": opts.rain_layer,
                "waveBlur": max(0.0, min(60.0, opts.rain_wave_blur)),
                "waveSplashes": much["wave"] if "wave" in on else 0.0, "on": on, "onAmount": much,
                "splashSize": max(0.3, min(4.0, opts.rain_splash_size)),
                "splashHeight": max(0.3, min(4.0, opts.rain_splash_height)),
                "splashDrops": max(0.3, min(3.0, opts.rain_splash_drops)),
                "splashBright": max(0.0, min(3.0, opts.rain_splash_brightness)),
                "mask": rain_mask(opts) if "mask" in opts.rain_splash_on else None}

    if opts.lightning > 0:
        lightning = {"rate": min(30.0, opts.lightning), "on": opts.lightning_on,
                     "strength": max(0.0, min(2.0, opts.lightning_strength)),
                     "bolts": max(0.0, min(1.0, opts.lightning_bolts)), "x": max(0.0, min(1.0, opts.lightning_x)),
                     "spread": max(0.0, min(1.0, opts.lightning_spread)),
                     "reach": max(0.1, min(1.0, opts.lightning_reach)),
                     "color": list(opts.lightning_color or (220, 228, 255)), "layer": opts.lightning_layer,
                     "behind": opts.lightning_behind_objects}

    snow = None

    if opts.snow > 0:

        # (how many flakes are in front of the cover and of the record
        # player; left as they are by default, --snow-layer says)
        front_cover = opts.snow_front_cover
        front_player = opts.snow_front_player

        if (front_cover, front_player) == (1.0, 0.0) and opts.snow_layer != "front":
            front_cover, front_player = (0.0, 0.0) if opts.snow_layer == "behind" else (1.0, 1.0)

        snow = {"amount": min(1.0, opts.snow), "speed": max(0.3, min(3.0, opts.snow_speed)),
                "size": max(0.3, min(3.0, opts.snow_size)), "wind": max(-1.0, min(1.0, opts.snow_wind)),
                "sway": max(0.0, min(3.0, opts.snow_sway)), "opacity": max(0.0, min(1.0, opts.snow_opacity)),
                "color": list(opts.snow_color or (244, 248, 255)),
                "frontCover": max(0.0, min(1.0, front_cover)), "frontPlayer": max(0.0, min(1.0, front_player)),
                "on": opts.snow_settle_on, "build": max(5.0, min(600.0, opts.snow_build)),
                "depth": max(1.0, min(60.0, opts.snow_depth)), "cover": max(0.0, min(1.0, opts.snow_cover)),
                "ground": max(0.2, min(0.98, opts.snow_ground)),
                "waveBlur": max(0.0, min(60.0, opts.snow_wave_blur)),
                "mask": painted_bits(opts.snow_mask, "--snow-mask", opts) if "mask" in opts.snow_settle_on else None,
                "keepOff": painted_bits(opts.snow_keep_off, "--snow-keep-off", opts)}

    return {"rain": rain, "lightning": lightning, "snow": snow,
            "things": weather_things(opts) if rain or snow or opts.lightning_behind_objects else []} if rain or lightning or snow else None


def struck_on_beats(opts):
    """Whether the lightning strikes on the music's drums, which is then
    gone through for them."""

    return opts.lightning > 0 and opts.lightning_on == "beats"


def living_beats(opts):
    """Whether the picture's lights follow drums found in the music, which
    is then gone through for them: the living lights following a drum, or
    spores pushed on by the kicks."""

    return (bool(living_cfg(opts)) and bool({opts.living_lights_cool, opts.living_lights_warm}
                                            & {"kick", "snare", "hat"})) \
        or ("spores" in opts.fx and opts.spores_push > 0)


def pulsing(opts):
    """Whether the cover pulses on kicks: with the glow unless that is
    turned off (--no-pulse), without it when asked for (--pulse)."""

    return (opts.glow and not opts.no_pulse) or (opts.pulse and not opts.glow)


def star_shapes(text):
    """--stars-shape: one shape or several, comma separated; mixed, the
    word for all three from before there was a choice of several."""

    shapes = []

    for part in text.replace(" ", "").split(","):

        if not part:
            continue

        if part == "mixed":
            return list(STAR_SHAPES)

        if part not in STAR_SHAPES:
            raise argparse.ArgumentTypeError("%r: use streak, round, spark or several of them, like streak,round"
                                             % part)

        if part not in shapes:
            shapes.append(part)

    # In one order whatever order they are given in, so the same choice
    # is the same stars
    return [shape for shape in STAR_SHAPES if shape in shapes]


def spectrum_styles(text):
    """--spectrum: one style or several, comma separated."""

    styles = []

    for part in text.replace(" ", "").split(","):

        if part not in ("bars", "wave", "ring"):
            raise argparse.ArgumentTypeError("%r: use bars, wave, ring or several of them, like ring,wave" % part)

        if part not in styles:
            styles.append(part)

    return styles


def song_folder(source, refresh):
    """A folder with song.json: the one given, or the song fetched into one."""

    if os.path.isdir(source) and os.path.exists(os.path.join(source, "song.json")):
        return source

    sys.path.insert(0, HERE)
    import mvg_song

    return mvg_song.fetch(source, keep=not refresh)


def cover_file(folder, still=False):
    """The cover in a song folder: a video of one's own named cover.* first,
    then Mureka's moving cover, then the fetched picture. still: the
    picture only."""

    found = sorted(f for f in glob.glob(os.path.join(folder, "cover.*")) if not f.endswith(".part"))
    videos = [f for f in found if os.path.splitext(f)[1].lower() in VIDEO_TYPES]
    pictures = [f for f in found if f not in videos]
    sys.path.insert(0, HERE)
    import mvg_song

    mureka = os.path.join(folder, mvg_song.MUREKA_VIDEO)

    if still:
        return (pictures or [""])[0]

    return (videos + ([mureka] if os.path.exists(mureka) else []) + pictures + [""])[0]


def ensure_cover_video(folder, song, keep=True):
    """Mureka's moving cover in a folder fetched before it was saved, or
    after a --no-video fetch: downloaded once when the song has one."""

    sys.path.insert(0, HERE)
    import mvg_song

    if os.path.exists(os.path.join(folder, mvg_song.MUREKA_VIDEO)):
        return

    with open(song, encoding="utf-8") as fh:
        data = json.load(fh)

    if mvg_song.cover_video_path(data):
        print("fetching the song's moving cover from Mureka", file=sys.stderr)
        mvg_song.fetch_cover_video(data, folder, keep)


def show_folder(folder):
    """After --fetch-only: what is in the song folder and what a render takes
    from it."""

    print("\n%s:" % folder, file=sys.stderr)

    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)

        if os.path.isfile(path):
            print("  %-28s %8.1f kB" % (name, os.path.getsize(path) / 1000), file=sys.stderr)

    print("\na render takes:\n"
          "  cover     %s\n"
          "  audio     %s\n"
          "  lyrics    lyrics.txt (edit words and times there)\n"
          "a video of your own named cover.mp4 (or another video type) there is used\n"
          "before Mureka's moving cover; --still-cover uses the picture"
          % (os.path.basename(cover_file(folder)) or "none", os.path.basename(first_file(folder, "audio")) or "none"),
          file=sys.stderr)


def first_file(folder, stem):
    """folder/stem.* when there is one."""

    found = sorted(f for f in glob.glob(os.path.join(folder, stem + ".*")) if not f.endswith(".part"))

    return found[0] if found else ""


def song_words(opts, folder, rows):
    """The words to fade in one after another: --words, else words.txt in
    the song folder, else what Mureka says of the song (genres, moods,
    tempo) and that it is an instrumental."""

    if opts.words:
        return [n.strip() for n in opts.words.split("|") if n.strip()]

    path = os.path.join(folder, "words.txt")

    if os.path.isfile(path):

        with open(path, encoding="utf-8") as fh:
            found = [n.strip() for n in fh if n.strip() and not n.strip().startswith("#")]

        if found:
            return found

    with open(opts.song, encoding="utf-8") as fh:
        data = json.load(fh)

    song = data.get("song") if isinstance(data.get("song"), dict) else data
    out = [] if rows else ["Instrumental"]

    for key in ("genres", "moods"):
        value = song.get(key)
        words = value if isinstance(value, list) else str(value or "").split(",")
        words = [str(w).strip() for w in words if str(w).strip()]

        if words:
            out.append(" \u00b7 ".join(w[:1].upper() + w[1:] for w in words[:4]))

    if opts.bpm:
        out.append("%d BPM" % round(opts.bpm))

    return out + ["Made with Mureka"]


def song_bpm(path):
    """A tempo the song names: a bpm field, or "112 BPM" in its style text."""

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    song = data.get("song") if isinstance(data.get("song"), dict) else data

    for key in ("bpm", "tempo"):
        v = song.get(key)

        if isinstance(v, (int, float)) and 40 <= v <= 240:
            return float(v)

    # Search everything but the lyrics, the style prompt often says it
    rest = {k: v for k, v in song.items() if k != "lyrics"}
    m = re.search(r"\b(\d{2,3}(?:\.\d+)?)\s*bpm\b", json.dumps(rest, ensure_ascii=False), re.I)

    return float(m.group(1)) if m and 40 <= float(m.group(1)) <= 240 else 0


def find_lyrics_js(given):
    """The player's src/shared/lyrics.js: given, nearby checkout, cache or GitHub."""

    places = [given, os.environ.get("MVG_LYRICS_JS")]

    for base in (os.getcwd(), HERE, os.path.expanduser("~"), os.path.expanduser("~/src")):
        places.append(os.path.join(base, "MurekaPlayer", "src", "shared", "lyrics.js"))

    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "mvg", "lyrics.js")
    places.append(cache)

    for path in places:

        if path and os.path.exists(path):
            return path

    os.makedirs(os.path.dirname(cache), exist_ok=True)
    print("fetching lyrics.js from GitHub", file=sys.stderr)
    req = urllib.request.Request(LYRICS_JS_URL, headers={"User-Agent": "mvg/" + mvg_version.VERSION})

    with urllib.request.urlopen(req, timeout=30) as res, open(cache, "wb") as fh:
        fh.write(res.read())

    return cache


def slug(text):
    """A file name from a title."""

    s = re.sub(r"[^\w\s.-]", "", text, flags=re.UNICODE).strip()

    return re.sub(r"\s+", "_", s) or "video"


def probe_duration(audio):
    """Length of the audio in seconds."""

    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", audio])

    return float(out.strip())


def vaapi_works(device, codec, bits):
    """Whether ffmpeg can encode this codec on the GPU: one tiny test frame."""

    if not os.access(device, os.R_OK | os.W_OK):
        return False

    fmt = "p010" if bits == 10 else "nv12"
    profile = ["-profile:v", "main10"] if codec == "hevc" and bits == 10 else []

    try:
        res = subprocess.run(["ffmpeg", "-v", "error", "-vaapi_device", device, "-f", "lavfi",
                              "-i", "color=c=black:s=256x256:d=0.1", "-vf", "format=%s,hwupload" % fmt,
                              "-c:v", CODECS[codec]["vaapi"]] + profile + ["-frames:v", "1", "-f", "null", "-"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False

    return res.returncode == 0


def cpu_encoder_works(codec):
    """Whether this ffmpeg has the codec's CPU encoder."""

    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout

    return (" " + CODECS[codec]["cpu"] + " ") in out


def segment_cmd(opts, frames, path):
    """ffmpeg encoding one worker's frames from stdin to a video only file."""

    head = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    gop = ["-r", str(opts.fps), "-g", str(opts.fps * 2)]
    src = ["-f", "image2pipe", "-c:v", "png" if opts.frame == "png" else "mjpeg",
           "-framerate", str(opts.fps), "-i", "-", "-frames:v", str(frames)]
    ten = opts.bits == 10

    tag = []

    # VAAPI: the GPU's encoder, frames uploaded as NV12 (8 bit) or P010
    if opts.encoder == "vaapi":
        profile = {"h264": ["-profile:v", "high"], "hevc": ["-profile:v", "main10" if ten else "main"]}
        return head + ["-vaapi_device", opts.vaapi_device] + src + [
            "-vf", "scale=out_range=tv,format=%s,hwupload" % ("p010" if ten else "nv12"),
            "-c:v", CODECS[opts.codec]["vaapi"]] + profile.get(opts.codec, []) + [
            "-rc_mode", "CQP", "-qp", str(opts.qp)] + gop + tag + ["-an", path]

    fmt = "yuv420p10le" if ten else "yuv420p"
    vf = ["-vf", "scale=out_range=tv,format=%s" % fmt]

    if opts.codec == "hevc":
        return head + src + vf + ["-c:v", "libx265", "-preset", opts.preset, "-crf", str(opts.crf),
                                  "-x265-params", "log-level=error"] + gop + tag + ["-an", path]

    if opts.codec == "av1":
        return head + src + vf + ["-c:v", "libsvtav1", "-preset", opts.preset, "-crf", str(opts.crf)] + gop + [
            "-an", path]

    return head + src + vf + ["-c:v", "libx264", "-profile:v", "high", "-preset", opts.preset,
                              "-crf", str(opts.crf)] + gop + ["-an", path]


def mux_cmd(opts, parts, length, fade_out):
    """Join the workers' parts without re-encoding and add the song."""

    af = ["-af", "afade=t=out:st=%.3f:d=%.3f" % (max(0, length - fade_out), fade_out)] if fade_out > 0 else []

    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "concat", "-safe", "0", "-i", parts,
            "-ss", "%.3f" % opts.start, "-t", "%.3f" % length, "-i", opts.sound_file,
            "-map", "0:v", "-map", "1:a", "-c:v", "copy"] + (
            # HEVC in MP4 tagged hvc1, so Apple players and browsers take it
            ["-tag:v", "hvc1"] if opts.codec == "hevc" else []) + af + [
            "-c:a", "aac", "-b:a", "320k", "-t", "%.3f" % length, "-movflags", "+faststart", opts.output]


def chrome_tail(path, code):
    """The end of a Chromium log without crashpad's musl noise."""

    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = [ln for ln in fh.read().splitlines() if ln.strip() and "sched_getscheduler" not in ln]

    tail = []

    for ln in lines:

        if not tail or tail[-1] != ln:
            tail.append(ln)

    return "Chromium exited with %s, last lines of its log:\n%s" % (code, "\n".join("  " + ln for ln in tail[-30:]))


# The folders the page of a live view takes its files from (--live), in the
# order the page's addresses count them; None for a page Chromium opens as
# a file, which gets whole file addresses
LIVE_ROOTS = None


def page_url(path, folder=False):
    """A file (or a folder of files) as the frame page asks for it: its
    file address, or for a live view its place under the page's own
    address, r/<number of its folder>/<name>. Only the folders counted in
    LIVE_ROOTS are then served, and only the files right in them."""

    if not path:
        return ""

    path = os.path.abspath(path)

    if LIVE_ROOTS is None:
        return "file://" + path

    root = path if folder else os.path.dirname(path)

    if root not in LIVE_ROOTS:
        LIVE_ROOTS.append(root)

    at = "r/%d" % LIVE_ROOTS.index(root)

    return at if folder else at + "/" + urllib.parse.quote(os.path.basename(path))


def stop_all(procs):
    """On the way out of a run that keeps its folder (--live): Chromium and
    ffmpeg processes still running are stopped."""

    for proc in procs:

        if proc.poll() is None:
            proc.kill()
            proc.wait()


def cleanup(work, procs):
    """On the way out, however it is left: Chromium and ffmpeg processes
    still running are stopped, then the temporary folder goes."""

    for proc in procs:

        if proc.poll() is None:
            proc.kill()
            proc.wait()

    shutil.rmtree(work, ignore_errors=True)


def open_page(cdp, opts, page):
    """Load the frame page in a fresh Chromium and wait until its fonts,
    pictures and audio are in. Returns what the page reports when ready."""

    cdp.call("Emulation.setDeviceMetricsOverride", width=opts.width, height=opts.height,
             deviceScaleFactor=1, mobile=False)
    cdp.call("Inspector.enable")
    cdp.call("Page.enable")
    cdp.call("Page.navigate", url="file://" + page)

    for _ in range(200):

        if cdp.eval("document.readyState") == "complete":
            break

        time.sleep(0.05)

    return cdp.eval("window.ready")


# The music's notes and beats (--panel notes) are found once and kept in
# the song folder, for every preview and render after: analysis.json, with
# the audio file they are of (name, size, time) and the way they were found
ANALYSIS = "analysis.json"
ANALYSIS_VERSION = 13


def audio_key(path):
    """The audio file as the analysis is of it."""

    st = os.stat(path)

    return "%s:%d:%d" % (os.path.basename(path), st.st_size, int(st.st_mtime))


def analysis_file(folder, stem=""):
    """Where the analysis of a song is kept, or of one of its stems: beside
    the stem."""

    return os.path.join(folder, mvg_stems.FOLDER, stem + ".json") if stem else os.path.join(folder, ANALYSIS)


def load_analysis(folder, audio, stem=""):
    """The kept analysis, if it is of this audio and made the current way."""

    try:

        with open(analysis_file(folder, stem), encoding="utf-8") as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        return None

    if not isinstance(kept, dict) or kept.get("version") != ANALYSIS_VERSION or kept.get("audio") != audio_key(audio):
        return None

    return {"notes": kept.get("notes") or [], "beats": kept.get("beats") or [], "tune": kept.get("tune") or [],
            "usual": kept.get("usual") or 0, "sections": kept.get("sections") or [], "loud": kept.get("loud") or []}


def stem_track(opts, folder, stem, find=True):
    """What is found in one of the song's stems, kept as the song's own is.
    None where the song has no such stem, which is told once: what goes by
    it goes by the whole song then, so that settings made for a song with
    stems do for one without. find: found now where it is not yet, else
    False is given for it."""

    path = mvg_stems.stem_files(folder).get(stem)

    if not path:

        if find and stem not in opts.stems_missed:
            opts.stems_missed.append(stem)
            print("no %s stem in %s: going by the whole song (mvg_stems.py splits it)"
                  % (stem, os.path.join(folder, mvg_stems.FOLDER)), file=sys.stderr)

        return None

    kept = load_analysis(folder, path, stem)

    if not kept and find:
        analyse_apart(opts, stem)
        kept = load_analysis(folder, path, stem)

    return kept or False


def stems_followed(opts):
    """The stems whose loudness something in the video follows: those that
    are on, by the stem's name."""

    said = [opts.carvings_follow] if carvings_cfg(opts) else []
    said += [own["follow"] for own in (layers_cfg(opts) or {"list": []})["list"]]
    said += [opts.strands_cool, opts.strands_warm] if strands_cfg(opts) else []
    said += [opts.living_lights_cool, opts.living_lights_warm] if living_cfg(opts) else []
    said += ["stem-" + opts.glow_from] if opts.glow_from != "mix" else []

    return sorted({what[5:] for what in said if what.startswith("stem-")})


def heard_track(opts, folder, mix, find=True):
    """The notes and beats a video goes by, each from where it is to be
    heard: the drums, the music notes and the melody of the beat lights in
    the whole song (mix, its analysis) or in a stem of it. None where a
    stem is not gone through yet and is not to be now (find)."""

    found = {"mix": mix}

    def of(source):
        """The analysis of the song or of a stem, the song's where there is
        no such stem."""

        if source not in found:
            track = stem_track(opts, folder, source, find)
            found[source] = mix if track is None else track

        return found[source]

    drums, notes = of(opts.drums_from), of(opts.notes_from)
    tunes = {source: of(source) for source in tune_sources(opts)}

    if not drums or not notes or not all(tunes.values()):
        return None

    return {"notes": tune_notes(notes, opts.notes_sensitivity), "beats": kept_beats(drums["beats"], opts),
            "tune": light_tune(tunes, opts)}


def kept_beats(beats, opts):
    """The beats a video has of those found: with --beats-snare-short
    above 0 only the snares that die away fast. Each snare found keeps d,
    how much of its sound is still there 0.15 s on (0 - 2): a snare's
    skin and wires leave little, a synth's chord or stab in its range
    about all. Kept are those leaving at most 1.05 less the setting (0.5:
    up to 0.55 of it, 1: next to nothing). One found before d was kept
    with them stays."""

    part = max(0.0, min(1.0, getattr(opts, "beats_snare_short", 0.0) or 0.0))

    if part <= 0:
        return beats

    most = 1.05 - part

    return [b for b in beats if b.get("kind") != "snare" or b.get("d") is None or b["d"] <= most]


def tune_notes(track, sensitivity):
    """The music notes shown, of all the analysis found (its tune, each
    with its voice, line, and its place r, 0 the first to be shown: the
    voices' notes by strength, then the softer starts between them). At
    the sensitivity 0.5 the usual ones: the voices' notes, at most 4 a
    second. Under it fewer, down to a quarter of them at 0, the strongest;
    over it the rest too, all there are at 1. Each with its kind by how
    long it is until its voice's next one shown: 2 a half note from 0.9 s,
    4 a quarter from 0.5 s, 8 an eighth. As tuneNotes in mvg_drum.html."""

    part = max(0.0, min(1.0, sensitivity))
    usual = track["usual"]

    if part <= 0.5:
        keep = round(usual * 4 ** (2 * part - 1))
    else:
        keep = round(usual + (len(track["tune"]) - usual) * (2 * part - 1))

    kept = [o for o in track["tune"] if o["r"] < keep]
    out = []

    for j, o in enumerate(kept):
        gap = next((q["t"] - o["t"] for q in kept[j + 1:] if q["line"] == o["line"]), 1)
        out.append({"t": o["t"], "step": o["step"], "v": o["v"], "kind": 2 if gap >= 0.9 else 4 if gap >= 0.5 else 8,
                    "line": o["line"]})

    return out


def tune_sources(opts):
    """Where the beat lights' melodies are heard: in the whole song (mix) or
    in stems, one or several, as each pair of boxes can have one of its
    own (--beats-tune-from, --beats-2-tune-from...). None where no lights go
    by a melody."""

    if "tune" not in opts.beats_kinds or "tune" in opts.beats_leave_out:
        return []

    if opts.beats_no_boxes:
        return [opts.beats_tune_from]

    pairs = [pair for pair in box_pairs(opts) if "tune" in pair["kinds"]]

    return sorted({pair["tuneFrom"] for pair in pairs}, key=SOURCES.index) or [opts.beats_tune_from]


def light_tune(tracks, opts):
    """The melodies' notes as beats for the beat lights, where they go by
    them (--beats-kinds tune): each when it sounds, how strong it is, how
    long a note it is (2, 4 or 8, a half, a quarter or an eighth), its
    place on the staff, its voice (a number of its own for each voice of
    each source) and the stem it is from, if it is not the whole song.
    tracks: the analyses by their source."""

    out = []

    for source, track in tracks.items():

        for o in tune_notes(track, opts.beats_tune_sensitivity):
            note = {"t": o["t"], "kind": "tune", "v": o["v"], "note": o["kind"], "step": o["step"],
                    "line": o["line"] + 2 * SOURCES.index(source)}

            if source != "mix":
                note["from"] = source

            out.append(note)

    return sorted(out, key=lambda o: o["t"]) if len(tracks) > 1 else out


def analyse(opts, work, page, procs, folder):
    """Find the music's notes and beats in a page of its own, telling the
    progress as a render does, keep them in the song folder and return
    them."""

    log_path = os.path.join(work, "chrome-analysis.log")

    with open(log_path, "wb") as log:
        proc, ws = start_chrome(find_chrome(opts.chrome), 640, 360, os.path.join(work, "profile-analysis"),
                                log, opts.no_sandbox, gpu_way(opts), opts.chrome_flag)
        procs.append(proc)

        try:
            cdp = Cdp(ws)
            open_page(cdp, opts, page)
            cdp.eval("analyseTrack()")
            tty = sys.stderr.isatty()
            said = -1

            # The page works a step a turn; asked here between its turns
            while True:
                job = cdp.eval("[analysisJob.done, analysisJob.total, analysisJob.result !== null]")
                pct = job[0] * 100 // max(1, job[1])

                if job[2] or pct // 10 != said // 10 or tty:
                    said = pct
                    line = "[%s] %3d%%  analysing the music" % ("#" * (pct // 4) + "-" * (25 - pct // 4), pct)
                    sys.stderr.write(("\r" + line + "\x1b[K") if tty else line + "\n")
                    sys.stderr.flush()

                if job[2]:
                    break

                time.sleep(0.2)

            if tty:
                sys.stderr.write("\n")

            track = cdp.eval("analysisJob.result")
        finally:
            proc.terminate()

    kept = {"version": ANALYSIS_VERSION, "audio": audio_key(opts.audio)}
    kept.update(track)

    place = analysis_file(folder, opts.stem)

    with open(place, "w", encoding="utf-8") as fh:
        json.dump(kept, fh, separators=(",", ":"))

    print("found %d notes and %d beats, kept in %s" % (len(track["notes"]), len(track["beats"]),
                                                       os.path.relpath(place, folder)), file=sys.stderr)

    return track


def snapshot(opts, work, page, frame, procs):
    """--snapshot: one frame of the video as a PNG. The analyser and the
    stars are run through every earlier frame without drawing, so levels,
    auto gain and stars are where the full render has them; the drum is
    shown at rest, without a roll that would be under way."""

    log_path = os.path.join(work, "chrome.log")

    with open(log_path, "wb") as log:
        proc, ws = start_chrome(find_chrome(opts.chrome), opts.width, opts.height, os.path.join(work, "profile"),
                                log, opts.no_sandbox, gpu_way(opts), opts.chrome_flag)
        procs.append(proc)

        try:
            cdp = Cdp(ws)
            open_page(cdp, opts, page)
            cdp.eval("warm(%d, 0)" % frame)
            cdp.eval("frameAt(%d)" % frame)
            shot = cdp.call("Page.captureScreenshot", format="png")
            layout = cdp.eval("lightsLayout()") if opts.layout else None
        except (RuntimeError, OSError) as err:
            code = proc.poll()
            log.flush()
            sys.exit("error: %s%s" % (err, "\n" + chrome_tail(log_path, code) if code is not None else ""))
        finally:
            proc.kill()
            proc.wait()

    with open(opts.output, "wb") as fh:
        fh.write(base64.b64decode(shot["data"]))

    if opts.layout:

        with open(opts.layout, "w", encoding="utf-8") as fh:
            json.dump(layout, fh)


class EncoderStopped(Exception):
    """A part's encoder (ffmpeg) ended before the part did; frames: how many
    of the part's frames had been counted as done."""

    def __init__(self, text, frames):
        super().__init__(text)
        self.frames = frames


def render_part(n, i0, i1, ctx):
    """One worker: its own Chromium renders frames i0 up to i1 into a part
    file. A part whose encoder stops is rendered again from its start, twice
    at most: a hardware encoder can lose the GPU under it (the driver
    resetting the card, which ends every session on it) and work again a
    moment later, and one lost part is no reason to lose a whole render."""

    tries = 3

    for attempt in range(1, tries + 1):

        try:
            render_try(n, i0, i1, ctx, attempt)

            return
        except EncoderStopped as err:
            ctx["untick"](err.frames)

            if attempt == tries or ctx["stop"].is_set():
                hint = ""

                if ctx["opts"].encoder == "vaapi":
                    hint = ("\nThe GPU's encoder keeps stopping: render with --encoder cpu, or with fewer "
                            "workers (--jobs), which asks less of the card")

                ctx["errors"].append("part %d: %s, %d times over%s" % (n, err, attempt, hint))
                ctx["stop"].set()

                return

            ctx["say"]("part %d: %s after %d of its %d frames; rendering the part again (try %d of %d)"
                       % (n, err, err.frames, i1 - i0, attempt + 1, tries))

            # A card that was reset needs a moment
            time.sleep(5)

            # Another part gave the render up meanwhile
            if ctx["stop"].is_set():
                return
        except (Exception, SystemExit) as err:
            # Chromium did not start, or something unforeseen: said as the
            # render's error. Ending this thread alone would leave its part
            # missing unseen, and the render waiting for a worker that is
            # gone
            ctx["errors"].append("part %d: %s" % (n, err if isinstance(err, SystemExit) else repr(err)))
            ctx["stop"].set()
            ctx["info_ready"].set()

            return


def render_try(n, i0, i1, ctx, attempt=1):
    """render_part's work, once through. Raises EncoderStopped where the
    encoder ends early; other failures are noted in ctx and stop the
    render."""

    opts = ctx["opts"]
    work = ctx["work"]
    log_path = os.path.join(work, "chrome-%d.log" % n)
    log = open(log_path, "wb")

    # A Chromium of its own for each try, in a folder of its own: one left
    # by an earlier try still names that try's debugging port
    profile = os.path.join(work, "profile-%d" % n if attempt == 1 else "profile-%d-%d" % (n, attempt))
    proc, ws = start_chrome(ctx["chrome"], opts.width, opts.height, profile, log, opts.no_sandbox,
                            gpu_way(opts), opts.chrome_flag, len(ctx["parts"]))
    ctx["procs"].append(proc)
    enc = None

    # Where this worker's time goes, for the summary after the render
    spent = {"ready": 0.0, "draw": 0.0, "shot": 0.0, "encode": 0.0, "frames": 0}
    began = time.perf_counter()

    try:
        cdp = Cdp(ws)
        ready = open_page(cdp, opts, ctx["page"])

        if n == 0:
            ctx["info"] = {"samples": ready["samples"], "steps": ready["steps"], "renderer": cdp.eval("renderer()"),
                           "gpu": gpu_parts(profile) if opts.gpu else None,
                           "gpu_said": gpu_complaints(log_path) if opts.gpu else []}
            ctx["info_ready"].set()

        # Earlier frames first, so this part starts where a straight render would be
        if i0:
            cdp.eval("warm(%d)" % i0)

        # SVT-AV1 prints a banner per encoder unless told to keep to errors
        enc = subprocess.Popen(segment_cmd(opts, i1 - i0, ctx["parts"][n]), stdin=subprocess.PIPE,
                               env=dict(os.environ, SVT_LOG="1"))
        ctx["procs"].append(enc)
        kind = {"format": "png"} if opts.frame == "png" else {"format": "jpeg", "quality": opts.frame}
        clock = time.perf_counter
        spent["ready"] = clock() - began

        # A frame's picture is handed to the encoder while the browser is
        # already at work on the next frame, so the two do not wait for each
        # other. Where a frame is drawn in one go (no video's pictures to
        # wait for) the page is only told which frame comes (arm) and draws
        # it in the round of painting that asking for the picture brings
        # about: Chromium then paints the page and puts it together once
        # less for every frame than when the frame is drawn first and the
        # picture asked for after (see arm in the page for why no picture
        # can be of the frame before). arm says if the frame before failed
        armed = bool(cdp.eval("armable"))
        held = None

        def hand_over():
            """The picture held to the encoder, which is waited for here
            while it has not taken the frames before."""

            try:
                enc.stdin.write(held)
            except OSError as err:
                raise EncoderStopped("the encoder (ffmpeg) stopped", spent["frames"]) from err

            spent["frames"] += 1
            ctx["tick"]()

        for i in range(i0, i1):

            if ctx["stop"].is_set():
                return

            t0 = clock()

            if armed:
                failed = cdp.eval("arm(%d)" % i)

                # This Chromium paints no rounds for the page to draw in:
                # the frames are drawn first and their pictures asked for
                # after, as slow as that is
                if failed == "no rounds":
                    armed = False
                elif failed:
                    raise RuntimeError("page error: %s" % failed[:800])

            if armed:
                asked = cdp.begin("Page.captureScreenshot", optimizeForSpeed=True, **kind)
            else:
                asked = cdp.eval_begin("frameAt(%d)" % i)

            t1 = clock()

            if held is not None:
                hand_over()

            t2 = clock()

            if armed:
                held = cdp.shot_end(asked)
                t3 = t2
            else:
                cdp.eval_end(asked)
                t3 = clock()
                held = cdp.shot(optimizeForSpeed=True, **kind)

            t4 = clock()
            spent["draw"] += t3 - t2
            spent["shot"] += t1 - t0 + t4 - t3
            spent["encode"] += t2 - t1

        if held is not None:

            # The last frame armed: drawn without an error?
            failed = cdp.eval("arm(-1)")

            if failed:
                raise RuntimeError("page error: %s" % failed[:800])

            # An armed frame's drawing is part of the wait for its picture:
            # told apart by the page's own count of it
            drawn = min(spent["shot"], cdp.eval("armSpent()") / 1000)
            spent["draw"] += drawn
            spent["shot"] -= drawn
            t0 = clock()
            hand_over()
            spent["encode"] += clock() - t0

        t0 = clock()

        try:
            enc.stdin.close()
        except OSError as err:
            raise EncoderStopped("the encoder (ffmpeg) stopped", spent["frames"]) from err

        if enc.wait() != 0:
            raise EncoderStopped("the encoder (ffmpeg) failed", spent["frames"])

        spent["encode"] += clock() - t0
        ctx["spent"].append(spent)
        enc = None
    except (RuntimeError, OSError) as err:
        code = proc.poll()
        msg = "part %d: %s" % (n, err)

        if code is not None:
            log.flush()
            msg += "\n" + chrome_tail(log_path, code)
            shutil.copy(log_path, os.path.join(ctx["folder"], "chrome.log"))

        ctx["errors"].append(msg)
        ctx["stop"].set()
    finally:

        if enc:
            enc.kill()

        proc.kill()
        proc.wait()
        log.close()
        ctx["info_ready"].set()


# Where this program's control group tells its limits (cgroup v2)
CGROUP = "/sys/fs/cgroup"


def usable_cpus():
    """The processor threads this program may use, which can be fewer than
    the machine has: those it is allowed on (taskset, a cpuset), and no
    more than its control group's quota of processor time comes to (a
    container given 2 CPUs of a machine with 16). As a number, with a
    fraction for a quota that is one."""

    cpus = float(os.cpu_count() or 2)

    try:
        cpus = min(cpus, float(len(os.sched_getaffinity(0))))
    except (AttributeError, OSError):
        pass

    # cgroup v2: "max 100000" for no quota, else "<quota> <period>"
    try:

        with open(os.path.join(CGROUP, "cpu.max"), encoding="ascii") as fh:
            quota, period = fh.read().split()[:2]

        if quota != "max" and float(period) > 0:
            cpus = min(cpus, float(quota) / float(period))
    except (OSError, ValueError):
        pass

    return max(1.0, cpus)


def default_jobs(width, height, gpu_encoder=False):
    """The workers when --jobs is not given: one for every two CPU threads
    that can be used where the processor also encodes (a worker's Chromium
    and its encoder keep near two busy between them), three for every four
    where the GPU encodes (a worker is then little more than its Chromium,
    which keeps one thread busy and a little of another: with one for
    every two, half the machine stood idle). At most 16, and no more than
    there is memory free for: about 1 GB each at 1080p, more with a larger
    frame."""

    cpus = int(usable_cpus())
    jobs = min(16, cpus * 3 // 4 if gpu_encoder else cpus // 2)
    free = usable_memory()

    if free is not None:
        jobs = min(jobs, int(free / (1073741824 * max(1.0, width * height / (1920 * 1080)))))

    return max(1, jobs)


def usable_memory():
    """The memory free for this program to use, bytes: what the machine has
    available, and no more than is left of its control group's limit (a
    container given 4 GB of a machine with 64, where the machine's own
    figures are the host's). None where it cannot be told."""

    free = None

    try:

        with open("/proc/meminfo", encoding="ascii") as fh:

            for line in fh:

                if line.startswith("MemAvailable:"):
                    free = int(line.split()[1]) * 1024
    except (OSError, ValueError):
        pass

    # cgroup v2: "max" for no limit. What is in use counts without the
    # files kept in memory that can be let go
    try:

        with open(os.path.join(CGROUP, "memory.max"), encoding="ascii") as fh:
            most = fh.read().strip()

        if most != "max":

            with open(os.path.join(CGROUP, "memory.current"), encoding="ascii") as fh:
                used = int(fh.read())

            try:

                with open(os.path.join(CGROUP, "memory.stat"), encoding="ascii") as fh:
                    used -= sum(int(line.split()[1]) for line in fh if line.startswith("inactive_file "))
            except (OSError, ValueError, IndexError):
                pass

            left = max(0, int(most) - used)
            free = left if free is None else min(free, left)
    except (OSError, ValueError):
        pass

    return free


def shared_memory_place(maps):
    """Where a Chromium keeps its shared memory, from what one of its
    processes has mapped (/proc/<pid>/maps): "" for in memory with no place
    (memfd), the folder for files (Chromium's, deleted while in use: under
    /dev/shm, or under /tmp when told not to use that), None where it has
    none mapped yet."""

    if "/memfd:shared-memory-region" in maps:
        return ""

    found = re.search(r" (/\S*?)/\.(?:org\.chromium\.Chromium|com\.google\.Chrome)[^/\s]* \(deleted\)", maps)

    return found.group(1) or "/" if found else None


def filesystem_of(path, mounts):
    """The kind of filesystem a path is on, from /proc/mounts: that of the
    longest mount point the path is under."""

    best = ("", "")

    for line in mounts.splitlines():
        parts = line.split()

        if len(parts) >= 3:
            point = parts[1].replace("\\040", " ")

            if (path == point or path.startswith(point.rstrip("/") + "/")) and len(point) >= len(best[0]):
                best = (point, parts[2])

    return best[1]


class Busy:
    """How much of the machine a render keeps busy: the processor time of
    this program and of everything it started (each Chromium with its
    processes, each encoder), read from /proc once a second, against the
    time that passed. Told after the render, as the other half of where
    the time went: a render that keeps 2 of 16 threads busy is held up by
    something else than what a frame costs, and no cheaper frame would
    make it quicker. With what the machine itself says of the same time:
    how much of it went to others on the same host (a virtual machine's
    stolen time), how much was spent waiting for a disk, and how long work
    stood still for want of memory, a disk or a processor (the kernel's
    pressure figures, the control group's own where it has them).
    It also looks where the Chromiums keep their shared memory, and says
    so at once (say) where that is in files on a disk: see shm_in_memory.
    wanted: the room in /dev/shm that would keep them in memory, bytes."""

    def __init__(self, say=None, wanted=0):
        self.seen = {}
        self.say = say
        self.wanted = wanted
        self.place = None
        self.looks = 0
        self.done = threading.Event()
        self.began = time.monotonic()
        self.own = sum(os.times()[:2])
        self.machine = self.machine_time()
        self.stalled = self.stalls()
        threading.Thread(target=self.watch, daemon=True).start()

    @staticmethod
    def machine_time():
        """The machine's processor time so far, by kind, from /proc/stat:
        user, nice, system, idle, iowait, irq, softirq, steal. None where
        it cannot be read."""

        try:

            with open("/proc/stat", encoding="ascii") as fh:
                return [int(v) for v in fh.readline().split()[1:9]]
        except (OSError, ValueError):
            return None

    @staticmethod
    def stalls():
        """How long some work has stood still so far for want of each of
        memory, the disk and a processor, seconds: the control group's
        pressure figures, or the machine's where it has none."""

        found = {}

        for what, name in (("memory", "memory"), ("the disk", "io"), ("a processor", "cpu")):

            for path in (os.path.join(CGROUP, name + ".pressure"), "/proc/pressure/" + name):

                try:

                    with open(path, encoding="ascii") as fh:
                        some = re.search(r"^some .*total=(\d+)", fh.read(), re.M)
                except OSError:
                    continue

                if some:
                    found[what] = int(some.group(1)) / 1e6
                    break

        return found

    def look(self):
        """The processor time so far of every process started from here,
        however far down: (its name, seconds), by pid. A process that is
        gone keeps what it had when last seen."""

        tick = os.sysconf("SC_CLK_TCK")
        procs = {}

        try:
            pids = [name for name in os.listdir("/proc") if name.isdigit()]
        except OSError:
            return

        for pid in pids:

            try:

                with open("/proc/%s/stat" % pid, encoding="utf-8", errors="replace") as fh:
                    stat = fh.read()

                # The name is in brackets and may hold spaces and brackets
                rest = stat[stat.rindex(")") + 2:].split()
                procs[int(pid)] = (int(rest[1]), stat[stat.index("(") + 1:stat.rindex(")")],
                                   (int(rest[11]) + int(rest[12])) / tick)
            except (OSError, ValueError, IndexError):
                continue

        mine = {os.getpid()}
        grew = True

        while grew:
            grew = False

            for pid, (parent, name, secs) in procs.items():

                if parent in mine and pid not in mine:
                    mine.add(pid)
                    self.seen[pid] = (name, secs)
                    grew = True

        self.looks += 1

        if self.place is None and 3 <= self.looks <= 40:
            self.find_place(pid for pid in mine if pid in procs and self.chromium(procs[pid][1]))

    @staticmethod
    def chromium(name):
        low = name.lower()

        return "chrom" in low or "headless" in low

    def find_place(self, pids):
        """Where the Chromiums keep their shared memory, once one of them
        has some: told at once where it is in files on a disk."""

        for pid in pids:

            try:

                with open("/proc/%d/maps" % pid, encoding="utf-8", errors="replace") as fh:
                    place = shared_memory_place(fh.read())
            except OSError:
                continue

            if place is not None:
                self.place = place
                break

        if not self.place:
            return

        try:

            with open("/proc/mounts", encoding="utf-8", errors="replace") as fh:
                kind = filesystem_of(self.place, fh.read())
        except OSError:
            kind = ""

        if kind in ("tmpfs", "ramfs", "devtmpfs") or not self.say:
            return

        try:
            room = os.statvfs("/dev/shm")
            has = "has room for %d MB" % (room.f_bavail * room.f_frsize / 1048576)
        except OSError:
            has = "is not there"

        need = max(64, round(self.wanted / 1048576 / 512) * 512)
        self.say("warning: this Chromium keeps the pictures it works with as files under %s (%s), not in memory, "
                 "which can hold a render back to a few frames a second however many workers it has. /dev/shm %s "
                 "where %d MB are wanted: give the container a larger one (docker, podman: --shm-size=%dm) or a "
                 "tmpfs on %s" % (self.place, kind or "a disk", has, need, need, self.place))

    def watch(self):

        while not self.done.wait(1.0):
            self.look()

    def line(self):
        """What was kept busy, in a line. Empty where /proc tells nothing."""

        self.done.set()
        self.look()
        took = max(0.001, time.monotonic() - self.began)
        kinds = {"Chromium": 0.0, "ffmpeg": 0.0, "the rest": sum(os.times()[:2]) - self.own}

        for name, secs in self.seen.values():
            kinds["Chromium" if self.chromium(name) else "ffmpeg" if "ffmpeg" in name.lower() else "the rest"] += secs

        if not self.seen:
            return ""

        cpus = os.cpu_count() or 1
        usable = usable_cpus()
        said = "processor: %.1f of %d threads busy on average (%s)" % (
            sum(kinds.values()) / took, cpus,
            ", ".join("%s %.1f" % (kind, secs / took) for kind, secs in kinds.items() if secs / took >= 0.05))

        if usable < cpus:
            said += "; no more than %.3g may be used (affinity or a control group's quota)" % usable

        now = self.machine_time()

        if self.machine and now:
            spent = [b - a for a, b in zip(self.machine, now)]
            total = max(1, sum(spent))

            if len(spent) >= 8 and spent[7] / total >= 0.02:
                said += "; %.0f %% of the machine's time went to others on the same host" % (100 * spent[7] / total)

            if len(spent) >= 5 and spent[4] / total >= 0.05:
                said += "; %.0f %% of it waiting for a disk" % (100 * spent[4] / total)

        # Work standing still: little of it is nothing to tell, and with
        # every thread busy some of it always waits for a processor
        still = []
        after = self.stalls()

        for what, least in (("memory", 0.05), ("the disk", 0.05), ("a processor", 0.5)):

            if what in after and what in self.stalled and (after[what] - self.stalled[what]) / took >= least:
                still.append("%s %.0f %%" % (what, min(100.0, 100 * (after[what] - self.stalled[what]) / took)))

        if still:
            said += "; work stood still for want of " + ", ".join(still) + " of the time"

        if self.place:
            said += "; Chromium's shared memory in files under " + self.place

        return said


def spent_line(spent):
    """Where the workers' time went, in a line: how long until each could
    start on its frames, and then per frame the drawing (the page's
    scripts), the capturing (Chromium painting the page and handing over the
    picture) and the encoding (waiting for ffmpeg to take it: long only
    when the encoder is what holds the render up). The three add up to a
    frame's time, though the work overlaps: the encoder is given a picture
    while the next is being made."""

    frames = max(1, sum(s["frames"] for s in spent))
    ready = [s["ready"] for s in spent] or [0.0]

    return "a worker's time per frame: %.0f ms drawing, %.0f ms capturing, %.0f ms encoding; ready after %s" % (
        1000 * sum(s["draw"] for s in spent) / frames, 1000 * sum(s["shot"] for s in spent) / frames,
        1000 * sum(s["encode"] for s in spent) / frames,
        "%.1f s" % ready[0] if len(ready) == 1 else "%.1f to %.1f s" % (min(ready), max(ready)))


# What is so unless said with --full-picture: the picture sharp and as
# bright as it is, and nothing over it
FULL_PICTURE = {"background_blur": 0.0, "background_darken": 0.0, "panel": [], "title_for": 0.0}


class Parser(argparse.ArgumentParser):
    """The command line's parser, which settles options that say the same
    thing two ways once they are read: --fog is the fog among --fx."""

    def parse_args(self, args=None, namespace=None):
        opts = super().parse_args(args, namespace)

        # The full picture has defaults of its own: read once more with
        # those, so what is said on the command line still counts
        if getattr(opts, "full_picture", False):
            self.set_defaults(**FULL_PICTURE)
            opts = super().parse_args(args, namespace)

        if getattr(opts, "fog", False) and "fog" not in opts.fx:
            opts.fx = [kind for kind in FX_KINDS if kind in opts.fx or kind == "fog"]

        return opts


def build_parser():
    """The command line's options. On its own so that mvg_gui.py can read
    the options, their choices, defaults and help from it."""

    p = Parser(description="Lyric video with MurekaPlayer's lyric drum")
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("source", help="Mureka song link, share key, id, or a folder with song.json")
    p.add_argument("--audio", help="default: audio.* in the song folder")
    p.add_argument("--cover", help="picture or video, default: cover.* in the song folder; a video plays "
                                   "looped as the cover and, blurred, as the background")
    p.add_argument("--full-picture", action="store_true",
                   help="the picture fills the frame, with no cover beside the rest: it is shown sharp and as "
                        "bright as it is (--background-blur and --background-darken are 0 unless said), "
                        "without the record (unless --panel says one), and the title goes with the title card "
                        "(--title-for). What is around the cover (the glow, the ring) is left out")
    p.add_argument("--title-stays", action="store_true",
                   help="with --full-picture: the title and the by-line stay the whole song, whatever "
                        "--title-for is, where they go with the title card otherwise")
    p.add_argument("--title-for", type=float, default=None, metavar="SECONDS",
                   help="how long the title and the by-line stay after the title card, before they fade away: "
                        "0 not at all, the card fades out where it is (default: the whole song; 0 with "
                        "--full-picture)")
    p.add_argument("--cover-aspect", type=cover_aspect, default=0.0, metavar="W:H",
                   help="the cover's shape: auto (default) the picture's or video's own, or e.g. 1:1, 16:9, "
                        "4:5, cut from its middle or where --cover-x and --cover-y say; ring, bars and glow "
                        "follow the shape")
    p.add_argument("--cover-x", type=float, default=0.5,
                   help="which part of its picture or video the cover is cut from, across: 0 its left end, 0.5 "
                        "the middle (default), 1 its right end; has an effect where the picture is wider than "
                        "the cover's shape (a 16:9 video with --cover-aspect 1:1), or with --cover-zoom")
    p.add_argument("--cover-y", type=float, default=0.5,
                   help="the same up and down: 0 the picture's top, 0.5 the middle (default), 1 its bottom")
    p.add_argument("--cover-zoom", type=float, default=1.0,
                   help="enlarge the picture before the cover is cut from it, 1 (default: as much of it as the "
                        "shape takes) to 8; a smaller part of it then is the cover, and there is room to move "
                        "it both ways")
    p.add_argument("--cover-right", type=float, default=0.0, metavar="PART",
                   help="the cover moved right from its place at the left, in parts of the frame's width: 0.1 a "
                        "tenth of it, negative to the left (default 0). What is drawn around it (the bars, the "
                        "ring, the glow) goes with it; the title and the lyrics stay")
    p.add_argument("--cover-down", type=float, default=0.0, metavar="PART",
                   help="the cover moved down from the middle, in parts of the frame's height, negative up "
                        "(default 0)")
    p.add_argument("--cover-width", type=float, default=0.44,
                   help="the widest the cover gets, as part of the frame's width (default 0.44); a wide cover "
                        "is as large as fits this and --cover-size")
    p.add_argument("--cover-shadow", type=float, default=0.55, metavar="DARKNESS",
                   help="darkness of the shadow under the cover, 0 (none) - 1 (default 0.55)")
    p.add_argument("--cover-shadow-size", type=float, default=60.0, metavar="PX",
                   help="how far the shadow spreads, its blur, px at 1080p (default 60)")
    p.add_argument("--cover-shadow-y", type=float, default=18.0, metavar="PX",
                   help="how far below the cover the shadow falls, px at 1080p; below 0 it falls above "
                        "(default 18)")
    p.add_argument("--cover-loop", choices=["repeat", "pingpong"], default="repeat",
                   help="a cover video starts over at its end (default), or pingpong: plays forwards then "
                        "backwards, without a jump whatever the video")
    p.add_argument("--cover-fade", type=float, default=0.0, metavar="SECONDS",
                   help="with --cover-loop repeat: crossfade the video's end into its start over this long, "
                        "hiding the jump of a video that does not loop by itself (default 0: none)")
    p.add_argument("--background", metavar="FILE",
                   help="a picture or video of its own for the background, behind everything, in place of the "
                        "cover's (default: made from the cover). A video plays looped at its own length, "
                        "whatever the cover is; one in the frame's shape (16:9) fills it as it is. It gets the "
                        "background's look: blurred and darkened unless --background-blur and "
                        "--background-darken say otherwise")
    p.add_argument("--background-blur", type=float, default=40.0, metavar="PX",
                   help="how much the background is blurred, px at 1080p, 0 - 100: 0 shows it sharp, as it is "
                        "(default 40)")
    p.add_argument("--background-darken", type=float, default=0.28, metavar="AMOUNT",
                   help="how much the background is darkened, its colours a little deeper with it, so the text "
                        "stands out: 0 (not at all; with --background-blur 0 the picture as it is) - 1 "
                        "(default 0.28)")
    p.add_argument("--background-saturation", type=float, default=1.0, metavar="TIMES",
                   help="how strong the background's colours are, all of them alike: 0 (grey) - 3 times "
                        "(default 1, as they are; under 1 paler, over 1 stronger)")
    p.add_argument("--background-vibrance", type=float, default=0.0, metavar="AMOUNT",
                   help="the background's dull colours made stronger and its strong ones left much as they "
                        "are, -2 - 2 (default 0: none). Over 0 lifts what is pale without overdoing what is "
                        "already strong, as raising the saturation does; under 0 takes colour away, from "
                        "the dull parts first")
    p.add_argument("--background-loop", choices=["repeat", "pingpong"], default="repeat",
                   help="how a --background video goes on when it ends: repeat (default: from its start again, "
                        "for a video made to loop) or pingpong (backwards and forwards, never a jump)")
    p.add_argument("--background-fade", type=float, default=0.0, metavar="SECONDS",
                   help="with --background-loop repeat: crossfade the background video's end into its start "
                        "over this long, hiding the jump of a video that does not loop by itself (default 0: "
                        "none)")
    p.add_argument("--still-background", nargs="?", type=float, const=0.0, default=None, metavar="SECONDS",
                   help="with a video for the background (the cover's, or --background): the background is one "
                        "still frame of it, the one at SECONDS into the video (default 0, the first), while "
                        "the cover itself plays")
    p.add_argument("--background-x", type=float, default=0.5,
                   help="which part of its picture (the cover, or --background) the background is cut from, "
                        "across: 0 its left end, 0.5 the middle (default), 1 its right end; has an effect "
                        "where the picture is wider than the frame, or with --background-zoom")
    p.add_argument("--background-y", type=float, default=0.5,
                   help="the same up and down: 0 the picture's top, 0.5 the middle (default), 1 its bottom")
    p.add_argument("--background-zoom", type=float, default=1.0,
                   help="enlarge the picture before the background is cut from it, 1 (default: it just fills "
                        "the frame) to 8; a smaller part of it then fills the background, and there is room "
                        "to move it both ways")
    p.add_argument("--background-opacity", type=float, default=1.0,
                   help="how much of the background shows over the base colour, 0 - 1: lower dims a "
                        "background that is too bright (default 1, all of it)")
    p.add_argument("--background-color", type=colour, default="#000000", metavar="COLOUR",
                   help="the base colour under the background, as #rrggbb or #rgb: what the background is "
                        "dimmed towards with --background-opacity (default #000000, black)")
    p.add_argument("--vignette", type=float, default=0.0, metavar="AMOUNT",
                   help="the frame darker towards its edges and corners, how dark at the corners: 0 (none, the "
                        "default) - 1 (all --vignette-color there)")
    p.add_argument("--vignette-size", type=float, default=0.5, metavar="PART",
                   help="how far in from the corners the vignette reaches, 0 - 1: where it is half as dark as at "
                        "the corners, 0 at the corners themselves, 1 in the middle (default 0.5, halfway)")
    p.add_argument("--vignette-soft", type=float, default=0.7, metavar="PART",
                   help="how gradually it comes in, 0 - 1: 0 an edge with a sharp line, 1 from the middle all "
                        "the way out (default 0.7)")
    p.add_argument("--vignette-round", type=float, default=0.0, metavar="PART",
                   help="its shape, 0 - 1: 0 an oval of the frame's shape (default), 1 a circle, darker at the "
                        "sides than at the top and bottom of a wide frame")
    p.add_argument("--vignette-color", type=colour, default="#000000", metavar="COLOUR",
                   help="its colour, #rrggbb or #rgb (default #000000, black: it darkens)")
    p.add_argument("--vignette-layer", choices=["background", "picture", "all"], default="picture",
                   help="what it lies over: background, only the background picture; picture (default), all "
                        "but the title, the lyrics and the time, so they stay as clear; all, everything, the "
                        "title card too")
    p.add_argument("--rain", type=float, default=0.0, metavar="AMOUNT",
                   help="rain falling over the picture, how much: 0 (none, the default) - 1 (a downpour). Drops "
                        "near the camera are longer, faster, brighter and out of focus, far ones short and faint")
    p.add_argument("--rain-speed", type=float, default=1.0, metavar="TIMES",
                   help="how fast the rain falls, 0.3 - 3 times (default 1)")
    p.add_argument("--rain-angle", type=float, default=8.0, metavar="DEGREES",
                   help="how much the wind leans the rain, -60 - 60 degrees; more than 0 falls to the right "
                        "(default 8)")
    p.add_argument("--rain-length", type=float, default=1.0, metavar="TIMES",
                   help="how long the drops' streaks are, 0.3 - 3 times (default 1)")
    p.add_argument("--rain-size", type=float, default=1.0, metavar="TIMES",
                   help="how thick the drops are, 0.3 - 3 times (default 1)")
    p.add_argument("--rain-opacity", type=float, default=0.5, metavar="PART",
                   help="how much the drops show, 0 - 1 (default 0.5)")
    p.add_argument("--rain-color", type=colour, default="#d2dce8", metavar="COLOUR",
                   help="the drops' colour, #rrggbb or #rgb (default #d2dce8, a cold grey)")
    p.add_argument("--rain-splashes", type=float, default=0.5, metavar="PART",
                   help="drops splashing and rippling on the ground, how many: 0 (none) - 1 (default 0.5)")
    p.add_argument("--rain-ground", type=float, default=0.78, metavar="PART",
                   help="where the ground the drops splash on starts, as a part of the frame's height from its "
                        "top, 0.2 - 0.98 (default 0.78); the splashes are smaller towards it, as further away")
    p.add_argument("--rain-wave-blur", type=float, default=0.0, metavar="PX",
                   help="with --spectrum wave: the rain where the wave is out of focus, as behind its glass, "
                        "blurred this much, px at 1080p: 0 (none, the default) - 60")
    # Said so before the wave was one of --rain-splash-on's things
    p.add_argument("--rain-wave-splashes", type=float, default=0.0, help=argparse.SUPPRESS)
    p.add_argument("--rain-splash-size", type=float, default=1.0, metavar="TIMES",
                   help="how large every splash's droplets and ring are, 0.3 - 4 times (default 1)")
    p.add_argument("--rain-splash-height", type=float, default=1.0, metavar="TIMES",
                   help="how high and far a splash throws its droplets, 0.3 - 4 times (default 1); they are up "
                        "as much longer, and the splash lasts as long")
    p.add_argument("--rain-splash-drops", type=float, default=1.0, metavar="TIMES",
                   help="how many droplets a splash throws, 0.3 - 3 times its three to five (default 1)")
    p.add_argument("--rain-splash-brightness", type=float, default=1.0, metavar="TIMES",
                   help="how bright the splashes are, 0 - 3 times (default 1)")
    p.add_argument("--rain-splash-on", type=splash_places, default=[], metavar="PLACES",
                   help="what else the drops splash on: none (default), or cover (its top edge), title and "
                        "artist (the tops of their letters, the creator's round picture with the name), wave "
                        "(with --spectrum wave, its top edge wherever it is), mask (the places "
                        "--rain-splash-mask paints, for something in the picture), several like "
                        "cover,title,mask")
    p.add_argument("--rain-on-objects", type=float, default=0.5, metavar="PART",
                   help="how many drops splash on what --rain-splash-on names, 0 - 1 (default 0.5), on each "
                        "unless its own says another: --rain-on-cover, --rain-on-title, --rain-on-artist, "
                        "--rain-on-wave, --rain-on-mask")
    p.add_argument("--rain-on-cover", type=float, default=None, metavar="PART",
                   help="how many drops splash on the cover's top edge, 0 - 1 (default --rain-on-objects)")
    p.add_argument("--rain-on-title", type=float, default=None, metavar="PART",
                   help="how many drops splash on the title's letters, 0 - 1 (default --rain-on-objects)")
    p.add_argument("--rain-on-artist", type=float, default=None, metavar="PART",
                   help="how many drops splash on the by-line and the creator's picture, 0 - 1 (default "
                        "--rain-on-objects)")
    p.add_argument("--rain-on-wave", type=float, default=None, metavar="PART",
                   help="how many drops splash on the wave's top edge, 0 - 1 (default --rain-on-objects)")
    p.add_argument("--rain-on-mask", type=float, default=None, metavar="PART",
                   help="how many drops splash on the painted places, 0 - 1 (default --rain-on-objects)")
    p.add_argument("--rain-splash-mask", default="", metavar="PICTURE",
                   help="where in the frame drops splash with --rain-splash-on mask: a picture stretched over "
                        "the frame, light where they do; or, as the GUI paints it on its preview, "
                        "COLSxROWS:BASE64, a bit a place")
    p.add_argument("--rain-layer", choices=["behind", "front", "top"], default="front",
                   help="where the rain falls: behind the cover; in front of it and of what is drawn on it, "
                        "under the title and the lyrics (default); or over everything")
    p.add_argument("--snow", type=float, default=0.0, metavar="AMOUNT",
                   help="snow falling over the picture, how much: 0 (none, the default) - 1 (a blizzard). Flakes "
                        "near the camera are large, quicker and out of focus, far ones small faint dots; they "
                        "sway as they fall")
    p.add_argument("--snow-speed", type=float, default=1.0, metavar="TIMES",
                   help="how fast the snow falls, 0.3 - 3 times (default 1)")
    p.add_argument("--snow-size", type=float, default=1.0, metavar="TIMES",
                   help="how large the flakes are, 0.3 - 3 times (default 1)")
    p.add_argument("--snow-wind", type=float, default=0.15, metavar="PART",
                   help="how much the wind carries the snow sideways, -1 (to the left) - 1 (to the right) "
                        "(default 0.15)")
    p.add_argument("--snow-sway", type=float, default=1.0, metavar="TIMES",
                   help="how far the flakes sway from side to side as they fall, 0 - 3 times (default 1)")
    p.add_argument("--snow-opacity", type=float, default=0.85, metavar="PART",
                   help="how much the flakes show, 0 - 1 (default 0.85)")
    p.add_argument("--snow-color", type=colour, default="#f4f8ff", metavar="COLOUR",
                   help="the snow's colour, #rrggbb or #rgb (default #f4f8ff, a cold white)")
    p.add_argument("--snow-wave-blur", type=float, default=0.0, metavar="PX",
                   help="with --spectrum wave: the flakes where the wave is out of focus, as behind its glass, "
                        "blurred this much, px at 1080p: 0 (none, the default) - 60")
    p.add_argument("--snow-layer", choices=["behind", "front", "top"], default="front",
                   help="where the flakes fall, all of them: behind the cover; in front of it, behind the record "
                        "player, the title and the lyrics (default); or in front of everything. "
                        "--snow-front-cover and --snow-front-player say it as parts of them instead")
    p.add_argument("--snow-front-cover", type=float, default=1.0, metavar="PART",
                   help="how many of the flakes fall in front of the cover, 0 - 1 (default 1, all); those in "
                        "front of the record player are in front of it too")
    p.add_argument("--snow-front-player", type=float, default=0.0, metavar="PART",
                   help="how many of the flakes fall in front of the record player, the title and the lyrics "
                        "too, 0 - 1 (default 0, none)")
    p.add_argument("--snow-settle-on", type=settle_places, default=["ground"], metavar="PLACES",
                   help="where the snow settles and builds up: none, or cover (on its top edge), title and "
                        "artist (on their letters and the creator's round picture), arm (the record player's "
                        "arm, with --panel vinyl), ground (from --snow-ground "
                        "down), mask (the places --snow-mask paints, something in the picture), several like "
                        "title,ground (default ground)")
    p.add_argument("--snow-build", type=float, default=60.0, metavar="SECONDS",
                   help="how long it takes from the layout coming in after the intro (from the video's start "
                        "without one) for the snow to have settled all it will, 5 - 600 s (default 60); it "
                        "builds up quickly at first, then more slowly")
    p.add_argument("--snow-depth", type=float, default=12.0, metavar="PX",
                   help="how deep the snow on the things gets, px at 1080p, 1 - 60 (default 12); a letter "
                        "holds no more than its width lets it")
    p.add_argument("--snow-cover", type=float, default=0.75, metavar="PART",
                   help="how much of the ground and the painted places the snow covers in the end, 0 - 1 "
                        "(default 0.75): patches that grow and run together")
    p.add_argument("--snow-ground", type=float, default=0.75, metavar="PART",
                   help="where the ground the snow settles on starts, as a part of the frame's height from its "
                        "top, 0.2 - 0.98 (default 0.75); its patches are smaller and flatter towards it, as "
                        "further away")
    p.add_argument("--snow-keep-off", default="", metavar="PICTURE",
                   help="where in the frame no snow lies on the ground or the painted places, as on a person "
                        "standing there: a picture stretched over the frame, light where it is kept off, or as "
                        "the GUI paints it, COLSxROWS:BASE64")
    p.add_argument("--snow-mask", default="", metavar="PICTURE",
                   help="where in the frame the snow settles with --snow-settle-on mask: a picture stretched "
                        "over the frame, light where it does; or, as the GUI paints it on its preview, "
                        "COLSxROWS:BASE64, a bit a place")
    p.add_argument("--weather-objects", "--rain-objects", type=int, default=0, metavar="N",
                   help="things in the picture that stand in the rain and the snow, each for itself, 0 (default) "
                        "- %d: a person, a car, a tree, each painted with --weather-object-1-mask, "
                        "--weather-object-2-mask and so on, and with how much of the rain and of the snow falls "
                        "in front of it, behind it and on it. What is painted is pulled in to the edges the "
                        "picture has there, in a picture that stands still" % WEATHER_THINGS)

    for n in range(1, WEATHER_THINGS + 1):
        p.add_argument("--weather-object-%d-mask" % n, "--rain-object-%d-mask" % n, default="", metavar="PICTURE",
                       help="with --weather-objects %d or more: where in the frame thing %d is, as "
                            "--rain-splash-mask" % (n, n))
        p.add_argument("--weather-object-%d-shape" % n, choices=["auto", "cut", "painted"], default="auto",
                       help="how thing %d's shape is found from its paint, in a picture that stands still: cut out "
                            "of its surroundings by its colours (cut), for a figure that stands out from what is "
                            "behind it, or as painted, pulled in to the edges close by (painted), for a thing with "
                            "a pattern; auto (default) takes the first where it works out" % n)
        p.add_argument("--weather-object-%d-through" % n, "--rain-object-%d-through" % n, type=float, default=0.0,
                       metavar="PART",
                       help="how much of the rain and the snow behind thing %d shows through it, 0 - 1 (default 0, "
                            "none: it is solid), for smoke, glass, light" % n)
        p.add_argument("--rain-object-%d-front" % n, type=float, default=0.3, metavar="PART",
                       help="how much of the rain falls in front of thing %d, 0 - 1 (default 0.3): that part of the "
                            "drops, the nearest ones, the rest falls behind it. 0: it stands in front of all the "
                            "rain, 1: behind all of it" % n)
        p.add_argument("--rain-object-%d-splashes" % n, type=float, default=0.5, metavar="PART",
                       help="how many drops splash on thing %d, 0 - 1 (default 0.5)" % n)
        p.add_argument("--rain-object-%d-where" % n, choices=["top", "all", "painted"], default="top",
                       help="where they splash on thing %d: top, along its edges that face up, as on somebody's "
                            "head and shoulders (default); all, all over it, as on something that lies flat; or "
                            "painted, where --rain-object-%d-splash-mask is painted" % (n, n))
        p.add_argument("--rain-object-%d-splash-mask" % n, default="", metavar="PICTURE",
                       help="with --rain-object-%d-where painted: where on it, as --rain-splash-mask" % n)
        p.add_argument("--snow-object-%d-front" % n, type=float, default=0.3, metavar="PART",
                       help="how much of the snow falls in front of thing %d, 0 - 1 (default 0.3): that part of the "
                            "flakes, the nearest ones, the rest falls behind it" % n)
        p.add_argument("--snow-object-%d-stays" % n, choices=["none", "top", "all", "painted"], default="top",
                       help="where the snow stays on thing %d and builds up: none; top, along its edges that face "
                            "up (default); all, all over it, in patches that grow together; or painted, in such "
                            "patches where --snow-object-%d-mask is painted" % (n, n))
        p.add_argument("--snow-object-%d-amount" % n, type=float, default=0.75, metavar="PART",
                       help="how much of it stays on thing %d in the end, 0 - 1 (default 0.75): on its top edges "
                            "of --snow-depth, else of the place" % n)
        p.add_argument("--snow-object-%d-mask" % n, default="", metavar="PICTURE",
                       help="with --snow-object-%d-stays painted: where on it, as --snow-mask" % n)

    p.add_argument("--lightning", type=float, default=0.0, metavar="PER_MINUTE",
                   help="lightning, how many strikes a minute on average: 0 (none, the default) - 30. Each "
                        "flashes the sky in a few flickers, as the return strokes of a real one do, and most "
                        "show a branching bolt")
    p.add_argument("--lightning-on", choices=["random", "beats"], default="random",
                   help="when it strikes: at random (default), or on the loudest kicks and snares the music has, "
                        "as many as --lightning gives")
    p.add_argument("--lightning-strength", type=float, default=1.0, metavar="TIMES",
                   help="how bright the flashes are, 0 - 2 times (default 1)")
    p.add_argument("--lightning-bolts", type=float, default=0.7, metavar="PART",
                   help="how many of the strikes show a bolt, 0 - 1; the others light the clouds only, as "
                        "sheet lightning (default 0.7)")
    p.add_argument("--lightning-x", type=float, default=0.5, metavar="PART",
                   help="where across the frame the bolts come down, 0 (left) - 1 (right) (default 0.5)")
    p.add_argument("--lightning-spread", type=float, default=0.8, metavar="PART",
                   help="how far across from --lightning-x they can be, 0 (all there) - 1 (the frame's width) "
                        "(default 0.8)")
    p.add_argument("--lightning-reach", type=float, default=0.6, metavar="PART",
                   help="how far down the bolts reach, 0.1 - 1 of the frame's height (default 0.6)")
    p.add_argument("--lightning-color", type=colour, default="#dce4ff", metavar="COLOUR",
                   help="the light's colour, #rrggbb or #rgb (default #dce4ff, a cold white)")
    p.add_argument("--lightning-behind-objects", action="store_true",
                   help="the lightning's bolts strike behind the things that stand in the weather "
                        "(--weather-objects), and its light falls on everything, on them as well")
    p.add_argument("--lightning-layer", choices=["behind", "front", "top"], default="behind",
                   help="what the bolt and its flash lie over: the background, behind the spectrum and the "
                        "cover (default); the cover too, under the title and the lyrics; or everything")
    p.add_argument("--avatar", help="the creator's round picture (default: the picture of your own set for the "
                                    "song's creator in ~/.config/mvg/avatars.json, else avatar.* in the song "
                                    "folder, else the creator's picture at Mureka)")
    p.add_argument("--avatar-mirror", action="store_true",
                   help="the creator's picture mirrored, facing the other way (the thumbnail has its own, "
                        "mvg_poster.py --avatar-mirror)")
    p.add_argument("--lyrics", help="lyrics file: lyrics.txt format or .lrc, default <folder>/lyrics.txt")
    p.add_argument("--mureka-lyrics", action="store_true", help="Mureka's lyrics, not the edited lyrics.txt")
    p.add_argument("--keep-semicolons", action="store_true",
                   help="keep the ; Mureka puts in lyrics as pause marks (left out by default, like the "
                        "player's setting)")
    p.add_argument("--lyrics-offset", type=float, default=0, help="ms added to every lyric time, minus is earlier")
    p.add_argument("--fit-min", type=float, default=0.6, help="smallest size a long line shrinks to, 0.3 - 1")
    p.add_argument("--lyrics-js", help="MurekaPlayer src/shared/lyrics.js")
    p.add_argument("-o", "--output", help="default: <folder>/<title>.mp4")
    p.add_argument("--bpm", type=float, help="tempo, default from the song, 0 for none")
    p.add_argument("--refresh", action="store_true", help="download cover, moving cover and audio again")
    p.add_argument("--fetch-only", action="store_true",
                   help="only fetch the song from Mureka into its folder (song.json, lyrics.txt, cover, moving "
                        "cover, avatar, audio), to change or add files there before rendering; a folder given "
                        "is fetched again, keeping lyrics.txt and the files there")
    p.add_argument("--still-cover", action="store_true",
                   help="the cover picture, even when the folder has a cover video or Mureka's moving cover")
    p.add_argument("--fx", type=fx_kinds, default=[], metavar="KINDS",
                   help="moving background behind the cover: none (default), stars, bokeh, spores (motes of "
                        "light rising from the picture's own lights), fog (drifting into the picture along a "
                        "path, as --fog), or several together as stars,bokeh: the fog lowest, then the bokeh and "
                        "the spores, the stars on top")
    p.add_argument("--spectrum-opacity", type=float, default=0.7,
                   help="opacity of the bars and the ring, 0 - 1, lower is more subtle (default 0.7)")
    p.add_argument("--bars-width", type=float, default=1.0, metavar="TIMES",
                   help="how wide the bars under the cover (--spectrum bars) are, 0.2 - 3 times the cover's width "
                        "(default 1); they grow about their middle, and their colours stay those of the cover's "
                        "bottom edge, spread over them")
    p.add_argument("--bars-height", type=float, default=1.0, metavar="TIMES",
                   help="how high the bars can reach, 0.2 - 3 times what the room under the cover gives them "
                        "(default 1), about their middle")
    p.add_argument("--bars-shadow", type=float, default=0.0, metavar="N",
                   help="a shadow under each band of the bars, how dark: 0 none (default) - 1 black")
    p.add_argument("--bars-shadow-blur", type=float, default=8.0, metavar="PX",
                   help="how soft the bars' shadow is, px at 1080p, 0 sharp - 60 (default 8)")
    p.add_argument("--bars-shadow-x", type=float, default=0.0, metavar="PX",
                   help="how far right the bars' shadow falls, px at 1080p; less than 0 left (default 0)")
    p.add_argument("--bars-shadow-y", type=float, default=4.0, metavar="PX",
                   help="how far down the bars' shadow falls, px at 1080p; less than 0 up (default 4)")
    p.add_argument("--bars-mirror", type=float, default=0.12, metavar="N",
                   help="the faint mirror image of the bars under them, how strong: 0 none - 1 as bright as the "
                        "bars' colour (default 0.12)")
    p.add_argument("--bars-mirror-length", type=float, default=0.3, metavar="TIMES",
                   help="how long each bar's mirror image is, 0.05 - 1.5 times the bar's height (default 0.3); "
                        "the bars' picture grows downwards to hold a long one")
    p.add_argument("--bars-mirror-fade", type=float, default=0.0, metavar="PART",
                   help="how the mirror image fades away down its length: 0 even all the way (default) - 1 to "
                        "nothing at its end")
    p.add_argument("--bars-mirror-tilt", type=float, default=0.0, metavar="DEGREES",
                   help="the mirror image leaning, -70 - 70 degrees from straight down: more than 0 to the "
                        "right, as from a light to the left (default 0)")
    p.add_argument("--bars-layer", choices=["under", "over"], default="under",
                   help="whether the bars are drawn under the cover (default), hidden where they are moved onto "
                        "it, or over it, in front of the cover and what is drawn on it")
    p.add_argument("--bars-x", type=float, default=0.0, metavar="PX",
                   help="move the bars to the right, px at 1080p; less than 0 moves them left (default 0). The "
                        "cover stays, and so does the time where it is under the cover")
    p.add_argument("--bars-y", type=float, default=0.0, metavar="PX",
                   help="move the bars down, px at 1080p; less than 0 moves them up (default 0)")
    p.add_argument("--wave-height", type=float, default=236,
                   help="the wave's tallest peak, px at 1080p (default 236)")
    p.add_argument("--wave-opacity", type=float,
                   help="opacity of the wave, 0 - 1 (default: as --spectrum-opacity)")
    p.add_argument("--wave-blur", type=float, default=0.0, metavar="PX",
                   help="with the wave: how much what is behind the wave's area is out of focus, as through "
                        "frosted glass, px at 1080p, 0 - 60 (default 0: as sharp as the rest). The background "
                        "and its living lights under the curve, up to the wave's line, and the moving "
                        "background (--fx: stars, bokeh, spores, fog) where it is in that area; for a wave "
                        "that is to stand clear of a sharp or busy picture. On top of --background-blur")
    p.add_argument("--wave-progress", nargs="?", type=float, const=0.35, default=0.0, metavar="OPACITY",
                   help="with the wave: a lighter fill of the wave from the left showing how far the song "
                        "has played, a progress bar; OPACITY 0 - 1 (default 0.35 when given)")
    p.add_argument("--wave-progress-blur", type=float, metavar="PX",
                   help="with --wave-progress: how much what is behind the played part of the wave is out of "
                        "focus, px at 1080p, 0 - 60 (default: as --wave-blur, the same all along). More than "
                        "--wave-blur and the picture goes out of focus as the song is played, less and it "
                        "clears; with --wave-blur 0 only the played part is blurred")
    p.add_argument("--no-wave-head", action="store_true",
                   help="with --wave-progress: no line at the end of the fill, where the song is now")
    p.add_argument("--wave-head-width", type=float, default=3.0, metavar="PX",
                   help="width of the line at the end of the progress fill, px at 1080p (default 3)")
    p.add_argument("--wave-head-opacity", type=float, metavar="OPACITY",
                   help="opacity of that line, 0 - 1 (default: twice the fill's, at most 1)")
    p.add_argument("--wave-head-height", type=float, metavar="PX",
                   help="a height of its own for that line, px at 1080p from the wave's foot, at most the "
                        "wave's tallest peak (default: as tall as the wave is where it stands)")
    p.add_argument("--wave-head-color", type=colour, default="auto", metavar="COLOUR",
                   help="colour of that line as #rrggbb or #rgb (default auto: a light tint of the wave's "
                        "colours)")
    p.add_argument("--wave-color", type=colour, default=None, metavar="#rrggbb",
                   help="the wave's colour: its line, the filling under it and the part played (default: three "
                        "colours next to each other, made from the cover's strongest one)")
    p.add_argument("--wave-fill-color", type=colour, default=None, metavar="#rrggbb",
                   help="a colour of its own for the filling under the wave's line; with --wave-progress that of "
                        "the part not played yet (default: as --wave-color)")
    p.add_argument("--wave-fill-opacity", type=float, default=None, metavar="OPACITY",
                   help="how strong that filling is, 0 - 1 (default: 0.35 with --wave-fill-color, else only a hint "
                        "of the wave's colour close to its line)")
    p.add_argument("--wave-progress-color", type=colour, default=None, metavar="#rrggbb",
                   help="with --wave-progress: a colour of its own for the part played so far, just as it is "
                        "given (default: a light tint of the wave's colour, over the filling)")
    p.add_argument("--wave-color-2", type=colour, default=None, metavar="#rrggbb",
                   help="a second colour for the wave's line, at its two ends, running into --wave-color in the "
                        "middle (default: the line all in --wave-color)")
    p.add_argument("--spectrum-color", choices=["edge", "background", "gradient", "custom"], default="edge",
                   help="edge: ring and bars in the colours of the cover's edge where they leave it, an "
                        "extension of the artwork (default); background: in the colours of the background "
                        "where it shows just outside the cover, following a background that moves; gradient: "
                        "the accent colour gradient; custom: --spectrum-color-1 at the low bands going over to "
                        "--spectrum-color-2 at the high ones")
    p.add_argument("--spectrum-color-1", type=colour, default=None, metavar="#rrggbb",
                   help="with --spectrum-color custom: the colour of the low bands, the bass (default: the "
                        "accent gradient's first)")
    p.add_argument("--spectrum-color-2", type=colour, default=None, metavar="#rrggbb",
                   help="with --spectrum-color custom: the colour of the high bands (default: as "
                        "--spectrum-color-1, all in one colour)")
    p.add_argument("--bands", type=int, default=0,
                   help="spectrum bands, 8 - 128 (default 48, 64 for the wave alone); the ring has 4 bars per "
                        "band round the cover")
    p.add_argument("--ring-mirror", choices=["right", "left", "none"], default="right",
                   help="ring: which channel's half runs mirrored; right: bass at the bottom middle on both "
                        "sides, left: bass at the top middle, none: both run clockwise the same way")
    p.add_argument("--ring-from", choices=["edge", "center"], default="edge",
                   help="ring bars: straight out from the cover's edge, or center: 3D beams from deep behind the "
                        "cover's centre, at the cover's depth at its edge and nearer the viewer further out")
    p.add_argument("--ring-depth", type=float, default=1.0,
                   help="with --ring-from center: strength of the perspective, 0.5 subtle - 2 strong (default 1)")
    p.add_argument("--ring-offset", type=float, default=19,
                   help="ring: room between the cover and the bars, px at 1080p (default 19)")
    p.add_argument("--ring-shadow", type=float, default=0.6,
                   help="ring: darkness of the cover's shadow over where the bars come out from under it, 0 - 1 "
                        "(default 0.6)")
    p.add_argument("--ring-rest", type=float, default=5,
                   help="ring: how far a silent bar's tip sticks out past the cover's edge, px at 1080p "
                        "(default 5: just peeking out; 0 hidden behind the cover)")
    p.add_argument("--ring-length", type=float, default=80,
                   help="ring: how much a bar grows past its rest position at full level, px at 1080p (default 80); "
                        "bars towards the lyrics stop short of them")
    p.add_argument("--fx-speed", type=float, default=1.0, metavar="TIMES",
                   help="speed of all the moving backgrounds together, on top of each one's own (--stars-speed, "
                        "--bokeh-speed, --spores-rise, --fog-travel): from before each had its own, and for "
                        "turning them all up or down at once (default 1)")
    p.add_argument("--stars-speed", type=float, default=1.0, metavar="TIMES",
                   help="with --fx stars: how fast the stars fly, 0.1 - 3 times (default 1, calm)")
    p.add_argument("--bokeh-speed", type=float, default=1.0, metavar="TIMES",
                   help="with --fx bokeh: how fast the lights drift up, 0.1 - 3 times (default 1, calm)")
    p.add_argument("--fx-over-text", type=float, default=0.3, help="effect strength over the lyrics, 0 - 1")
    p.add_argument("--fx-over-spectrum", type=float, default=1.0, metavar="PART",
                   help="effect strength where the spectrum is drawn, 0 - 1 (default 1): how much of the stars "
                        "or the bokeh shows through the ring around the cover, the bars and the wave. 1 all "
                        "of it, as before; 0 none: the effect is cut out where the spectrum is, as it moves, "
                        "however see-through the spectrum itself is (--spectrum-opacity), the ring as one "
                        "band as far out as its bars reach")
    p.add_argument("--stars-react", type=float, default=1.0, metavar="PART",
                   help="with --fx stars: how much the stars' speed follows the music, 0 - 1 (default 1): "
                        "they fly faster with the bass and jump ahead on each kick, which long trails "
                        "(--stars-trail) show as trails that grow and shrink with the beat. 0: one even "
                        "speed, that of --stars-speed, whatever the music does")
    p.add_argument("--fog-amount", type=int, default=22, metavar="N",
                   help="with --fx fog: how fine the fog is, 4 - 80 (default 22): low, a few large soft banks; "
                        "high, many small wisps. The fog goes into the picture along a path: it starts "
                        "large and near where the path starts, follows it getting smaller and slower, as "
                        "what moves away does, and thins out to nothing where it ends. It is one flowing "
                        "whole, thick in places and thin in others, that billows and runs together as it "
                        "goes. The picture's own lights (as --living-lights finds them) show through it, "
                        "so it seems to pass behind and around what glows")
    p.add_argument("--fog-turbulence", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog: how much the fog billows, 0 - 3 times (default 1): how far it is "
                        "pushed about as it goes and how fast it changes shape. 0: it slides along the path "
                        "as it is")
    p.add_argument("--fog-soft", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog: how soft the fog is, 0 - 6 times (default 1): how much it is blurred, "
                        "so its wisps have no edges and run into each other. 0: as it comes, with the fine "
                        "lines that fine and wild fog has; higher, an even haze")
    p.add_argument("--fog-opacity", type=float, default=0.5, metavar="PART",
                   help="with --fx fog: how thick the fog is, 0 - 3 (default 0.5); more than 1 makes its thin "
                        "parts thick too, the thickest being as thick as fog gets")
    p.add_argument("--fog", action="store_true",
                   help="fog drifting along a path into the picture, as the weather: the same as fog among --fx")
    p.add_argument("--fog-mask", default="", metavar="PICTURE",
                   help="with --fx fog: where in the frame the fog is, painted: a picture stretched over the "
                        "frame, light where it is (or as the GUI paints it on its preview, COLSxROWS:BASE64, a "
                        "bit a place). The fog is there and nowhere else, as far from its path as it may be, "
                        "softly at the edges; the path says which way it flows, how fast and where it thins "
                        "out. For the background and the cover alike, each where the paint is over it")
    p.add_argument("--fog-fade-end", type=float, default=0.25, metavar="PART",
                   help="with --fx fog: over how much of its path's end the fog thins out to nothing, 0 (thick to "
                        "its very end) - 1 (all the way) (default 0.25)")
    p.add_argument("--fog-travel", type=float, default=14.0, metavar="SECONDS",
                   help="with --fx fog: how long the fog takes from the path's start to its end, 3 - 60 s "
                        "(default 14): the fog's speed")
    p.add_argument("--fog-color", type=colour, default=None, metavar="#rrggbb",
                   help="with --fx fog: the fog's colour (default: a pale tone of the background's own light)")
    p.add_argument("--fog-behind-lights", type=float, default=1.0, metavar="PART",
                   help="with --fx fog: how much the picture's lights show through the fog, 0 - 1 (default 1: "
                        "the fog is cut out where they are; 0: it lies over them like over all else). What "
                        "counts as light is --living-lights-reach, kept out of it what --living-lights-mask "
                        "covers; of a background video, the lights of its first picture")
    p.add_argument("--fog-lights-soft", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog and --fog-behind-lights: how soft the edge is where the fog is cut out "
                        "around the picture's lights, 0 - 12 times (default 1, a 180th of the picture's "
                        "height; 0 a hard edge). Softer, the fog thins out towards a light from further "
                        "away, and small lights only show faintly through it")
    p.add_argument("--fog-lights-reach", type=float, default=None, metavar="PART",
                   help="with --fx fog and --fog-behind-lights: how much of the picture the fog stays clear "
                        "of, 0 - 1, as --living-lights-reach is how much counts as light (default: the "
                        "same as that). Higher takes in the dimmer and paler parts around a light too, so "
                        "the whole of a glowing thing and not only its brightest part")
    p.add_argument("--fog-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --fx fog: where the fog is, background, cover or both as background,cover "
                        "(default both). On the cover it is in the cover's picture, cut off at its edges, "
                        "along a path of its own (--fog-cover-from-x and the others), and goes by the "
                        "cover's own lights")
    p.add_argument("--fog-from-x", type=float, default=0.0, metavar="PART",
                   help="with --fx fog: where the path starts, moved right from the middle of the frame's "
                        "bottom edge, in parts of the frame's width (default 0). In the GUI the path's "
                        "start, bend and end are dragged in the preview")
    p.add_argument("--fog-from-y", type=float, default=0.0, metavar="PART",
                   help="with --fx fog: where the path starts, moved down from a little above the frame's "
                        "bottom edge, in parts of the frame's height (default 0; negative is up)")
    p.add_argument("--fog-from-size", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog: how large the fog is where the path starts, 0.3 - 10 times (default 1: "
                        "half the frame's height across; about 3.6 is a 16:9 frame's width)")
    p.add_argument("--fog-from-height", type=float, default=None, metavar="TIMES",
                   help="with --fx fog: how high the fog is where the path starts, 0.1 - 10 times, against "
                        "--fog-from-size, which is then how wide it is (default: as high as wide). Lower "
                        "than wide it is a flat bank, higher a tall one")
    p.add_argument("--fog-to-x", type=float, default=0.0, metavar="PART",
                   help="with --fx fog: where the path ends, moved right from the frame's middle, in parts of "
                        "the frame's width (default 0)")
    p.add_argument("--fog-to-y", type=float, default=0.0, metavar="PART",
                   help="with --fx fog: where the path ends, moved down from the frame's middle, in parts of "
                        "the frame's height (default 0)")
    p.add_argument("--fog-to-size", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog: how large the fog is where the path ends, 0.3 - 10 times (default 1: an "
                        "eighth of the frame's height across). Smaller than at the start it goes away into "
                        "the picture, larger it comes out of it")
    p.add_argument("--fog-to-height", type=float, default=None, metavar="TIMES",
                   help="with --fx fog: how high the fog is where the path ends, 0.1 - 10 times, as "
                        "--fog-from-height (default: as high as wide)")
    p.add_argument("--fog-bend-x", type=float, default=0.0, metavar="PART",
                   help="with --fx fog: the path's bend: where its middle is, moved right from halfway "
                        "between its start and its end, in parts of the frame's width (default 0: a "
                        "straight path)")
    p.add_argument("--fog-bend-y", type=float, default=0.0, metavar="PART",
                   help="with --fx fog: the path's middle moved down from halfway between its start and its "
                        "end, in parts of the frame's height (default 0)")
    p.add_argument("--fog-cover-amount", type=int, default=None, metavar="N",
                   help="with --fx fog on the cover: how fine the cover's fog is, as --fog-amount (default: the "
                        "background's). Each of the cover's own, --fog-cover-turbulence, -soft, -opacity, "
                        "-travel, -color, -fade-end, -behind-lights, -lights-soft and -lights-reach, is the "
                        "background's unless given")
    p.add_argument("--fog-cover-turbulence", type=float, default=None, metavar="TIMES",
                   help="with --fx fog on the cover: how much its fog billows, as --fog-turbulence")
    p.add_argument("--fog-cover-soft", type=float, default=None, metavar="TIMES",
                   help="with --fx fog on the cover: how soft its fog is, as --fog-soft")
    p.add_argument("--fog-cover-opacity", type=float, default=None, metavar="PART",
                   help="with --fx fog on the cover: how thick its fog is, as --fog-opacity")
    p.add_argument("--fog-cover-travel", type=float, default=None, metavar="SECONDS",
                   help="with --fx fog on the cover: how long its fog takes along its path, as --fog-travel")
    p.add_argument("--fog-cover-color", type=colour, default=None, metavar="#rrggbb",
                   help="with --fx fog on the cover: its fog's colour (default: --fog-color, else a pale tone "
                        "of the cover's own light)")
    p.add_argument("--fog-cover-behind-lights", type=float, default=None, metavar="PART",
                   help="with --fx fog on the cover: how much the cover's lights show through its fog, as "
                        "--fog-behind-lights")
    p.add_argument("--fog-cover-lights-soft", type=float, default=None, metavar="TIMES",
                   help="with --fx fog on the cover: how soft the edge round the cover's lights is, as "
                        "--fog-lights-soft")
    p.add_argument("--fog-cover-fade-end", type=float, default=None, metavar="PART",
                   help="with --fx fog on the cover: over how much of its path's end its fog thins out, as "
                        "--fog-fade-end")
    p.add_argument("--fog-cover-lights-reach", type=float, default=None, metavar="PART",
                   help="with --fx fog on the cover: how much of the cover's picture its fog stays clear of, "
                        "as --fog-lights-reach")
    p.add_argument("--fog-cover-from-x", type=float, default=0.0, metavar="PART",
                   help="with --fx fog on the cover: the path of the cover's fog, as --fog-from-x and the "
                        "others are the background's, in parts of the cover's width and height: its start "
                        "moved right from the middle of the cover a little above its bottom edge")
    p.add_argument("--fog-cover-from-y", type=float, default=0.0, metavar="PART",
                   help="with --fx fog on the cover: the path's start moved down")
    p.add_argument("--fog-cover-from-size", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog on the cover: how large the fog is at the path's start, 0.3 - 3 times "
                        "(default 1: half the cover's height across)")
    p.add_argument("--fog-cover-from-height", type=float, default=None, metavar="TIMES",
                   help="with --fx fog on the cover: how high it is there, as --fog-from-height")
    p.add_argument("--fog-cover-to-x", type=float, default=0.0, metavar="PART",
                   help="with --fx fog on the cover: the path's end moved right from the cover's middle")
    p.add_argument("--fog-cover-to-y", type=float, default=0.0, metavar="PART",
                   help="with --fx fog on the cover: the path's end moved down from the cover's middle")
    p.add_argument("--fog-cover-to-size", type=float, default=1.0, metavar="TIMES",
                   help="with --fx fog on the cover: how large the fog is at the path's end, 0.3 - 3 times "
                        "(default 1: an eighth of the cover's height across)")
    p.add_argument("--fog-cover-to-height", type=float, default=None, metavar="TIMES",
                   help="with --fx fog on the cover: how high it is there, as --fog-from-height")
    p.add_argument("--fog-cover-bend-x", type=float, default=0.0, metavar="PART",
                   help="with --fx fog on the cover: the path's middle moved right from halfway between its "
                        "start and its end")
    p.add_argument("--fog-cover-bend-y", type=float, default=0.0, metavar="PART",
                   help="with --fx fog on the cover: the path's middle moved down from halfway")
    p.add_argument("--spores-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --fx spores: where the motes are, background, cover or both as "
                        "background,cover (default both). On the cover they leave the cover's own lights "
                        "and stay within its picture, as many again. In each they are as large and rise as "
                        "far as the picture is shown large there: small and short on the cover, which "
                        "shows the whole picture small, larger and further on a background zoomed in on")
    p.add_argument("--spores-blur", type=float, default=None, metavar="PX",
                   help="with --fx spores: how blurred the background's motes are, in the px --background-blur "
                        "is in, 0 - 100 (default: as the background is, so they are out of focus with it: "
                        "larger, softer and fainter; 0 keeps them sharp over a blurred background). The "
                        "cover's motes are sharp, as the cover is")
    p.add_argument("--spores-count", type=int, default=140, metavar="N",
                   help="with --fx spores: how many motes are in the air at a time, 10 - 1500 (default 140). "
                        "They leave the bright, strongly coloured parts of the background as it is shown "
                        "(what counts is --living-lights-reach, kept out what --living-lights-mask covers; "
                        "of a background video, those of its first picture), each in the colour of the place "
                        "it left, rise, sway and fade out")
    p.add_argument("--spores-size", type=float, default=1.0, metavar="TIMES",
                   help="with --fx spores: how large the motes are, 0.2 - 6 times (default 1)")
    p.add_argument("--spores-opacity", type=float, default=0.9, metavar="PART",
                   help="with --fx spores: how bright the motes are, 0 - 1 (default 0.9)")
    p.add_argument("--spores-life", type=float, default=6.0, metavar="SECONDS",
                   help="with --fx spores: how long a mote is in the air, 1 - 30 s (default 6), each a little "
                        "shorter or longer")
    p.add_argument("--spores-rise", type=float, default=1.0, metavar="TIMES",
                   help="with --fx spores: how fast the motes rise, 0 - 4 times (default 1): the spores' "
                        "speed")
    p.add_argument("--spores-drift", type=float, default=1.0, metavar="TIMES",
                   help="with --fx spores: how far the motes sway and wander sideways, 0 - 4 times (default 1)")
    p.add_argument("--spores-push", type=float, default=1.0, metavar="TIMES",
                   help="with --fx spores: how far each kick of the music pushes the motes on upwards, 0 - 4 "
                        "times (default 1; 0: they rise evenly whatever the music does, and the music is not "
                        "gone through for its kicks)")
    p.add_argument("--stars-count", type=int, default=360, metavar="N",
                   help="with --fx stars: how many stars there are, 10 - 3000 (default 360)")
    p.add_argument("--stars-size", type=float, default=1.0, metavar="TIMES",
                   help="how large the stars are, 0.2 - 6 times (default 1)")
    p.add_argument("--stars-size-random", type=float, default=0.0, metavar="PART",
                   help="how unlike in size the stars are, 0 (all alike, default) - 1 (from a quarter to four "
                        "times the size)")
    p.add_argument("--stars-opacity", type=float, default=0.75, metavar="OPACITY",
                   help="how much the stars show, 0 - 1 (default 0.75)")
    p.add_argument("--stars-trail", type=float, default=1.0, metavar="TIMES",
                   help="how long a star's trail is, 0 (a point) - 30 times the way it comes in a frame "
                        "(default 1)")
    p.add_argument("--stars-trail-fade", type=float, default=0.0, metavar="PART",
                   help="how much a star's trail fades towards its end, 0 (as strong as the star all along, "
                        "default) - 1 (down to nothing at its end)")
    p.add_argument("--stars-x", type=float, default=0.0, metavar="PART",
                   help="where the stars come from, moved right from the cover's middle, in parts of the "
                        "frame's width, negative to the left (default 0)")
    p.add_argument("--stars-y", type=float, default=0.0, metavar="PART",
                   help="where the stars come from, moved down from the cover's middle, in parts of the "
                        "frame's height, negative up (default 0)")
    p.add_argument("--stars-spread", type=float, default=1.0, metavar="TIMES",
                   help="how wide the stars spread out from there, 0.2 (a narrow stream of them near it) - 4 "
                        "times (default 1)")
    p.add_argument("--stars-spread-y", type=float, default=0.75, metavar="TIMES",
                   help="how far they spread up and down against across, 0.1 (a flat band) - 3 (a tall one), "
                        "default 0.75")
    p.add_argument("--stars-hole", type=float, default=0.08, metavar="PART",
                   help="how far out from where they come the nearest stars begin, 0 - 1.5 (default 0.08): a "
                        "hole in the field's middle")
    p.add_argument("--stars-arc", type=float, default=360.0, metavar="DEGREES",
                   help="the stars go out all around (360, default) or in a fan this wide, 10 - 360 degrees")
    p.add_argument("--stars-direction", type=float, default=90.0, metavar="DEGREES",
                   help="with a fan (--stars-arc under 360): where its middle points, in degrees: 0 to the "
                        "right, 90 up (default), 180 to the left, 270 down")
    p.add_argument("--stars-shape", type=star_shapes, default=["streak"], metavar="SHAPES",
                   help="what a star looks like: a streak along its way (default), a round point, or a spark "
                        "with four rays; several of them comma separated, like streak,round, have each star "
                        "one of those, at random (mixed: all three). A round star and a spark have a tail "
                        "behind them as long as --stars-trail says, none at 0")
    p.add_argument("--stars-color-1", type=colour, default=None, metavar="#rrggbb",
                   help="the stars' colour (default: white)")
    p.add_argument("--stars-color-2", type=colour, default=None, metavar="#rrggbb",
                   help="the colour of some of the stars (default: the cover's light colour)")
    p.add_argument("--stars-color-mix", type=float, default=0.25, metavar="PART",
                   help="how many of the stars have the second colour, 0 - 1 (default 0.25)")
    p.add_argument("--stars-color-random", type=float, default=0.0, metavar="PART",
                   help="how far each star's colour may be towards the other one, 0 (the two colours only, "
                        "default) - 1 (anything between them)")
    p.add_argument("--glow", action="store_true", help="halo behind the cover, breathing with the bass")
    p.add_argument("--glow-opacity", type=float, default=1.0, metavar="TIMES",
                   help="with --glow: how strong the halo is, 0 - 3 times (default 1)")
    p.add_argument("--glow-size", type=float, default=1.0, metavar="TIMES",
                   help="with --glow: how far the halo reaches, 0.2 - 4 times (default 1)")
    p.add_argument("--glow-color", type=colour, default=None, metavar="#rrggbb",
                   help="with --glow: the halo's colour (default: the cover's strongest colour)")
    p.add_argument("--glow-colors", choices=["one", "cover", "own"], default="one",
                   help="with --glow: the halo's colours. one (default): --glow-color all round. cover: each "
                        "part of the halo the colour the cover has at its edge there, made vivid, so the "
                        "halo carries the picture on outwards and changes with a moving cover. own: "
                        "--glow-color and --glow-color-2 to -4 around the halo, running into each other")
    p.add_argument("--glow-color-2", type=colour, default=None, metavar="#rrggbb",
                   help="with --glow-colors own: the halo's second colour. The colours given go round the "
                        "halo in turn, clockwise from the top (--glow-turn): two are above and below, four "
                        "above, to the right, below and to the left")
    p.add_argument("--glow-color-3", type=colour, default=None, metavar="#rrggbb",
                   help="with --glow-colors own: its third colour")
    p.add_argument("--glow-color-4", type=colour, default=None, metavar="#rrggbb",
                   help="with --glow-colors own: its fourth colour")
    p.add_argument("--glow-turn", type=float, default=0.0, metavar="DEGREES",
                   help="with --glow-colors own: the colours turned round the halo, clockwise, 0 - 360 "
                        "(default 0: the first at the top)")
    p.add_argument("--glow-react", type=float, default=0.7, metavar="PART",
                   help="with --glow: how much the halo breathes with the bass's ups and downs, 0 - 1 (default "
                        "0.7): the bass counts by where it is between the least and the most it has been in "
                        "the last seconds, so the halo moves also where the bass never lets up. 0: by how "
                        "strong the bass is, which holds the halo at one strength through such a song")
    p.add_argument("--no-pulse", action="store_true", help="with --glow: keep the cover still on kicks")
    p.add_argument("--pulse", action="store_true",
                   help="the cover pulses on kicks without --glow as well (with --glow it does unless "
                        "--no-pulse). How far, on what and how quickly is --pulse-size and the others")
    p.add_argument("--pulse-size", type=float, default=1.0, metavar="TIMES",
                   help="with --glow: how far the cover grows on a kick, 0 - 10 times (default 1, which is "
                        "1.6 %% at the strongest kick; 3 is clearly seen)")
    p.add_argument("--pulse-on", choices=["bass", "kicks"], default="bass",
                   help="with --glow: what the cover's pulse follows. bass (default): every jump of the bass "
                        "over where it has been of late, a bass note as well as a kick. kicks: the kick drum's "
                        "beats as they are found in the music, the ones the beat lights show, and nothing "
                        "else; the music is gone through for them once, as for the lights")
    p.add_argument("--pulse-sensitivity", type=float, default=0.5, metavar="PART",
                   help="with --glow: how much it takes to move the cover, 0 - 1 (default 0.5). With "
                        "--pulse-on kicks which kicks count, as --beats-kick-sensitivity: lower only the "
                        "clear ones, higher fainter ones too. With bass how large a jump counts: lower only "
                        "the largest, higher smaller ones too, and each moves it further")
    p.add_argument("--pulse-smooth", type=float, default=None, metavar="PART",
                   help="with --glow: how slowly the cover's pulse follows, 0 a quick jump - 1 calm (default: "
                        "as --glow-smooth)")
    p.add_argument("--glow-smooth", type=float, default=0.75,
                   help="with --glow: how slowly the halo and the cover's pulse follow the music, 0 lively - "
                        "1 calm (default 0.75)")
    p.add_argument("--living-lights", action="store_true",
                   help="the picture's own lights come alive: what is bright and strong in colour in it "
                        "against the rest of it (lamps, neon, a fire, glowing things) is found once and lit "
                        "up further in time with the music, with a glow around it, so the lights of the "
                        "picture itself flare on the beats and sink back. The warm lights (red to yellow) and "
                        "the cool ones (green to violet) each follow a drum of their own "
                        "(--living-lights-warm, --living-lights-cool)")
    p.add_argument("--living-lights-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --living-lights: where, background, cover or both as background,cover (default "
                        "both). The background as it is shown: blurred it gives soft swells of colour, shown "
                        "sharp (--background-blur 0) each light of its own")
    p.add_argument("--living-lights-strength", type=float, default=1.0, metavar="TIMES",
                   help="with --living-lights: how much light a beat adds, 0 - 3 times (default 1)")
    p.add_argument("--living-lights-reach", type=float, default=0.5, metavar="PART",
                   help="with --living-lights: how much of the picture counts as its lights, 0 - 1 (default "
                        "0.5): lower only the brightest, strongest colours, higher dimmer and paler parts too")
    p.add_argument("--living-lights-glow", type=float, default=1.0, metavar="TIMES",
                   help="with --living-lights: how far the light of a strong beat spreads around a lit part, "
                        "0 - 3 times (default 1; 0 only the part itself lights up)")
    p.add_argument("--living-lights-cool", choices=LIVING_FOLLOWS, default="kick",
                   help="with --living-lights: what the cool lights (green, blue, violet) follow: kick "
                        "(default), snare or hat, the drum's beats as they are found in the music (the ones "
                        "the beat lights show; the music is gone through for them once), bass, how strong the "
                        "bass is, stem-drums, stem-bass, stem-vocals, stem-guitar, stem-piano or stem-other, "
                        "how loud that stem of the song is (see mvg_stems.py), or none")
    p.add_argument("--living-lights-warm", choices=LIVING_FOLLOWS, default="snare",
                   help="with --living-lights: what the warm lights (red, orange, yellow) follow, as "
                        "--living-lights-cool (default snare)")
    p.add_argument("--living-lights-sensitivity", type=float, default=0.5, metavar="PART",
                   help="with --living-lights: which of a drum's beats count, 0 - 1 (default 0.5), as "
                        "--beats-kick-sensitivity: lower only the clear ones, higher fainter ones too")
    p.add_argument("--living-lights-fade", type=float, default=0.5, metavar="PART",
                   help="with --living-lights: how slowly a light sinks back after a beat, 0 a flash - 1 a "
                        "slow afterglow (default 0.5, about a third of a second)")
    p.add_argument("--living-lights-mask", default="", metavar="PICTURE",
                   help="where in the frame the picture's lights are left alone: a picture (of any size, "
                        "stretched over the frame) that is dark where bright parts are not to count, as "
                        "black painted over them on a white copy of the frame. For --living-lights. The GUI "
                        "paints it on the preview and keeps it as COLSxROWS:BASE64, a bit for each place, "
                        "row by row, which is taken here as well")
    p.add_argument("--living-lights-add", default="", metavar="PICTURE",
                   help="where in the frame there is light whatever the picture shows: a picture (of any size, "
                        "stretched over the frame) that is black where nothing is added and the brighter the "
                        "more light a place gets on top of what was found there, white a full light. For a "
                        "part that is to glow, send out spores and show through the fog but is too dim or "
                        "too large and even to count by itself. Added after --living-lights-mask, so what is "
                        "painted here counts also where that keeps the picture's own lights out. The GUI "
                        "paints it on the preview and keeps it as COLSxROWS:BASE64, a byte for each place, "
                        "row by row, which is taken here as well")
    p.add_argument("--scenes", type=scene_text, default="", metavar="SCENES",
                   help="the video in scenes, each with a look of its own: auto, found in the music (intro, calm, "
                        "build, drop, break and end, where how it sounds changes), or said as time=kind, comma "
                        "separated, like 0=intro,36.4=drop,1:18=break; kinds may be any words. Scenes of one "
                        "kind look the same. Empty (default) or off: none")
    p.add_argument("--scene-looks", default="", metavar="JSON",
                   help="with --scenes: what is other in each kind of scene than in the rest of the video, any "
                        "options of this program by their names: "
                        '\'{"drop": {"camera-punch": 2, "rain": 0.5}, "break": {"background-saturation": 0}}\', or '
                        "a file with it. A kind left out has a look of its own that suits any picture; {} is one "
                        "that looks as the rest")
    p.add_argument("--scene-change", choices=["fade", "cut", "flash", "black"], default="fade",
                   help="with --scenes: how a scene comes in: fading in over the one before, done where it "
                        "starts (default), with a cut, a flash, or through black. In a look: for that kind; a "
                        "drop comes with a flash unless its look says otherwise")
    p.add_argument("--scene-change-length", type=float, default=1.5, metavar="SECONDS",
                   help="with --scenes: how long the change takes, 0.05 - 10 (default 1.5)")
    p.add_argument("--scene-camera", type=float, default=3.0, metavar="SECONDS",
                   help="with --scenes: how long the camera takes to go over from the view it had in the scene "
                        "before to the one it has in a scene that fades in, 0 - 20 (default 3), from where that "
                        "starts to fade in: a zoom, not one picture fading into a larger one. 0: it does not. In a "
                        "look: for that kind")
    p.add_argument("--camera-drift", type=float, default=0.0, metavar="TIMES",
                   help="the background is filmed by a camera that wanders slowly over it: how far, 0 (stands "
                        "still, the default) - 3 times. What lives in the picture and the weather move with it; "
                        "the cover, the title and the wave do not. With --full-picture the whole picture moves")
    p.add_argument("--camera-drift-speed", type=float, default=1.0, metavar="TIMES",
                   help="with --camera-drift: how fast it wanders, 0.1 - 5 times (default 1)")
    p.add_argument("--camera-zoom", type=float, default=1.0, metavar="TIMES",
                   help="how close the camera is, 1 (all of the background, default) - 4 times; with "
                        "--camera-zoom-to where it starts from")
    p.add_argument("--camera-zoom-to", type=float, default=None, metavar="TIMES",
                   help="the camera goes evenly from --camera-zoom to this over the song, 1 - 4 (default: it "
                        "stays where it is)")
    p.add_argument("--camera-x", type=float, default=0.5, metavar="PART",
                   help="what the camera closes in on, across the frame: 0 its left edge, 0.5 the middle "
                        "(default), 1 its right edge")
    p.add_argument("--camera-y", type=float, default=0.5, metavar="PART",
                   help="the same up and down: 0 the top, 0.5 the middle (default), 1 the bottom")
    p.add_argument("--camera-push", type=float, default=0.0, metavar="TIMES",
                   help="the camera closes in, faster and faster, towards a time where the song breaks loose "
                        "and lets go there (on the kick close to it): how far, 0 (not, the default) - 3 times")
    p.add_argument("--camera-push-at", type=times_list, default=None, metavar="TIMES",
                   help="with --camera-push: where it lets go, one time or several, comma separated, seconds or "
                        "minutes:seconds (default: where --wake has all of the picture awake)")
    p.add_argument("--camera-push-length", type=float, default=8.0, metavar="SECONDS",
                   help="with --camera-push: how long before that it starts closing in, 0.5 - 120 (default 8)")
    p.add_argument("--camera-punch", type=float, default=0.0, metavar="TIMES",
                   help="the camera jumps a little closer on each kick and sinks back: how far, 0 (not, the "
                        "default) - 4 times")
    p.add_argument("--camera-shake", type=float, default=0.0, metavar="TIMES",
                   help="the camera shakes for a moment on each kick, and more where a push lets go: how much, 0 "
                        "(not, the default) - 4 times")
    p.add_argument("--camera-sensitivity", type=float, default=0.4, metavar="PART",
                   help="with --camera-punch and --camera-shake: which kicks count, 0 - 1 (default 0.4): lower "
                        "only the clear ones, higher fainter ones too")

    # For the GUI while something is painted on the preview: the picture as
    # it lies in the frame
    p.add_argument("--no-camera", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--carvings", type=float, default=0.0, metavar="TIMES",
                   help="the lines cut in a thing in the picture glow like embers, and the glow runs along the "
                        "thing with the sound, as if the sound went through it: how strongly, 0 (off, the "
                        "default) - 3 times. Where the thing is is painted: --carvings-mask")
    p.add_argument("--carvings-mask", default="", metavar="PICTURE",
                   help="with --carvings: where in the frame the thing is, on the background, the cover or "
                        "both: a picture (of any size, stretched over the frame) that is light there and dark "
                        "elsewhere. Roughly is enough, it is pulled in to the edges in the picture. The GUI "
                        "paints it on the preview and keeps it as COLSxROWS:BASE64, a bit for each place, row "
                        "by row, which is taken here as well")
    p.add_argument("--carvings-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --carvings: in which picture, background, cover or both as background,cover "
                        "(default both). A blurred background has no lines to light up")
    p.add_argument("--carvings-lines", choices=["ridges", "grooves"], default="ridges",
                   help="with --carvings: what glows: the ridges, what is brighter than what is close around "
                        "it (default), or the grooves, what is darker, which lights more of the thing")
    p.add_argument("--carvings-follow", choices=HEARD, default="drone",
                   help="with --carvings: what the glow follows: stem-drums, stem-bass, stem-vocals, stem-guitar, "
                        "stem-piano or stem-other, how loud that stem of the song is (see mvg_stems.py), or of "
                        "the whole song drone (120 - 400 Hz, where a didgeridoo's or "
                        "another low instrument's drone is, default), bass (35 - 120 Hz), mids (400 - 2500 Hz), "
                        "highs (over 5 kHz), a drum's beats as they are found in the music (kick, snare, hat), "
                        "or none, always lit")
    p.add_argument("--carvings-way", choices=["forward", "back", "out", "in"], default="forward",
                   help="with --carvings: which way the glow runs along the thing: forward, left to right "
                        "(default; for something upright from its top down), back, out from its middle, or in "
                        "from its ends")
    p.add_argument("--carvings-travel", type=float, default=0.8, metavar="SECONDS",
                   help="with --carvings: how long the glow takes from one end to the other, 0 (all at once) - "
                        "10 (default 0.8)")
    p.add_argument("--carvings-rest", type=float, default=0.12, metavar="PART",
                   help="with --carvings: how much the lines glow when nothing is heard, 0 (out) - 1 (default "
                        "0.12, embers)")
    p.add_argument("--carvings-glow", type=float, default=1.0, metavar="TIMES",
                   help="with --carvings: how far the light spreads around the lines, 0 (the lines alone) - 4 "
                        "times (default 1)")
    p.add_argument("--carvings-color", type=colour, default=None, metavar="COLOUR",
                   help="with --carvings: the glow's colour (default #ff7a1e, embers); on its way to white "
                        "where it is strong")
    p.add_argument("--carvings-color-2", type=colour, default=None, metavar="COLOUR",
                   help="with --carvings: its colour at the thing's other end, the glow going from one to the "
                        "other along it (default: the same)")
    p.add_argument("--carvings-sensitivity", type=float, default=0.5, metavar="PART",
                   help="with --carvings-follow a drum: which of its beats count, 0 - 1 (default 0.5), as "
                        "--beats-kick-sensitivity: lower only the clear ones, higher fainter ones too")
    p.add_argument("--wake", type=float, default=0.0, metavar="SECONDS",
                   help="the picture is all but black as the song starts and wakes up part by part, and at this "
                        "time of the song all of it is there at once, with a flash: where the song breaks "
                        "loose. A kick within 0.3 s of it is what it comes on. 0 (default): there from the "
                        "start. The parts are painted (--wake-1-mask to --wake-4-mask) or, with none painted, "
                        "found by how bright they are, the brightest first")
    p.add_argument("--wake-start", type=float, default=None, metavar="SECONDS",
                   help="with --wake: when the first part wakes (default: when the opening is over, the title "
                        "card gone and the layout in, or without a card the fade in from black)")
    p.add_argument("--wake-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --wake: which picture, background, cover or both as background,cover (default "
                        "both)")
    p.add_argument("--wake-dark", type=float, default=0.94, metavar="PART",
                   help="with --wake: how dark what still sleeps is, 0 (not at all) - 1 (black; default 0.94)")
    p.add_argument("--wake-fade", type=float, default=2.5, metavar="SECONDS",
                   help="with --wake: how long a part takes to come alight, 0.1 - 30 (default 2.5)")
    p.add_argument("--wake-flare", type=float, default=0.6, metavar="TIMES",
                   help="with --wake: how much brighter than itself a part is as it has come alight, and all of "
                        "the picture as it is all there, 0 (no flash) - 3 times (default 0.6)")

    for n in WAKE_PARTS:
        p.add_argument("--wake-%d-mask" % n, default="", metavar="PICTURE",
                       help="with --wake: where in the frame the part is that wakes %s, as --carvings-mask"
                            % ("first", "second", "third", "fourth")[n - 1])
        p.add_argument("--wake-%d-at" % n, type=float, default=None, metavar="SECONDS",
                       help="with --wake-%d-mask: when it wakes (default: the parts spread evenly from "
                            "--wake-start to --wake)" % n)

    p.add_argument("--layers-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --layer-1 to --layer-5: in which picture, background, cover or both as "
                        "background,cover (default both)")
    p.add_argument("--layers-sensitivity", type=float, default=0.5, metavar="PART",
                   help="with a layer that follows a drum: which of its beats count, 0 - 1 (default 0.5)")

    for n, (follow, does) in LAYER_KINDS.items():
        p.add_argument("--layer-%d" % n, type=float, default=0.0, metavar="TIMES",
                       help="a layer of the music with a part of the picture of its own that shows it, painted "
                            "with --layer-%d-mask: how much, 0 (off, the default) - 4 times. Layer %d is the %s "
                            "unless said" % (n, n, follow))
        p.add_argument("--layer-%d-mask" % n, default="", metavar="PICTURE",
                       help="with --layer-%d: where in the frame its part is, as --carvings-mask" % n)
        p.add_argument("--layer-%d-follow" % n, choices=HEARD, default=follow,
                       help="with --layer-%d: what it follows, as --carvings-follow (default %s)" % (n, follow))
        p.add_argument("--layer-%d-does" % n, choices=LAYER_DOES, default=does,
                       help="with --layer-%d: what its part does: light up, sway as seen in water, swell, or throw "
                            "sparks from its bright places (default %s)" % (n, does))
        p.add_argument("--layer-%d-color" % n, type=colour, default=None, metavar="COLOUR",
                       help="with --layer-%d that lights up or sparks: in this colour (default: the picture's own "
                            "there)" % n)

    p.add_argument("--strands", type=float, default=0.0, metavar="TIMES",
                   help="lines of light in the picture (sound waves, strings, a net) move with the music: a wave "
                        "runs along them, as high as what is heard is loud: how far, 0 (off, the default) - 4 "
                        "times. Where they are is painted: --strands-mask. For a picture that stands still")
    p.add_argument("--strands-mask", default="", metavar="PICTURE",
                   help="with --strands: where in the frame they are, as --carvings-mask. What is thin and "
                        "bright under the paint moves, more the further from the paint's edge it is and not at "
                        "all at the edge; the ground behind it stays")
    p.add_argument("--strands-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --strands: in which picture, background, cover or both as background,cover "
                        "(default both)")
    p.add_argument("--strands-cool", choices=HEARD, default="bass",
                   help="with --strands: what the blue and green ones follow (default bass), as "
                        "--carvings-follow")
    p.add_argument("--strands-warm", choices=HEARD, default="mids",
                   help="with --strands: what the red and yellow ones follow (default mids)")
    p.add_argument("--strands-way", choices=["out", "in", "forward", "back"], default="out",
                   help="with --strands: which way the wave runs: out from the picture's middle to both sides "
                        "(default), in from them, forward, left to right, or back")
    p.add_argument("--strands-length", type=float, default=0.22, metavar="PART",
                   help="with --strands: how long the wave is, in parts of the picture's width, 0.02 - 2 "
                        "(default 0.22)")
    p.add_argument("--strands-speed", type=float, default=0.3, metavar="PART",
                   help="with --strands: how fast it runs, in picture widths a second, 0.02 - 4 (default 0.3)")
    p.add_argument("--strands-glow", type=float, default=0.5, metavar="TIMES",
                   help="with --strands: how much brighter they are where the sound is, 0 - 3 times (default "
                        "0.5)")
    p.add_argument("--strands-thick", type=float, default=1.0, metavar="TIMES",
                   help="with --strands: how thick a line may be to count as one of them, 0.3 - 5 times the "
                        "usual (default 1): more for broad ones, less where too much of the picture moves")
    p.add_argument("--strands-sensitivity", type=float, default=0.5, metavar="PART",
                   help="with --strands that follow a drum: which of its beats count, 0 - 1 (default 0.5)")
    p.add_argument("--echoes", type=float, default=0.0, metavar="TIMES",
                   help="a figure in the picture throws ghosts of itself on the beats: copies of its shape in "
                        "light that slide out from behind it to both sides, a colour for each side, and fade: "
                        "how bright, 0 (off, the default) - 3 times. Where the figure is is painted: "
                        "--echoes-mask")
    p.add_argument("--echoes-mask", default="", metavar="PICTURE",
                   help="with --echoes: where in the frame the figure is, as --carvings-mask")
    p.add_argument("--echoes-on", type=living_places, default=list(LIVING_PLACES), metavar="PLACES",
                   help="with --echoes: in which picture, background, cover or both as background,cover "
                        "(default both)")
    p.add_argument("--echoes-follow", choices=["kick", "snare", "hat"], default="kick",
                   help="with --echoes: the drum whose beats throw them, as they are found in the music "
                        "(default kick)")
    p.add_argument("--echoes-sensitivity", type=float, default=0.5, metavar="PART",
                   help="with --echoes: which of its beats count, 0 - 1 (default 0.5), as "
                        "--beats-kick-sensitivity: lower only the clear ones, higher fainter ones too")
    p.add_argument("--echoes-copies", type=int, default=2, metavar="N",
                   help="with --echoes: how many ghosts to each side on a beat, one behind the other, 1 - 6 "
                        "(default 2)")
    p.add_argument("--echoes-distance", type=float, default=0.6, metavar="TIMES",
                   help="with --echoes: how far the ghosts go, in heights of the figure, 0.05 - 4 (default 0.6)")
    p.add_argument("--echoes-life", type=float, default=0.8, metavar="SECONDS",
                   help="with --echoes: how long a ghost is seen, 0.1 - 5 (default 0.8)")
    p.add_argument("--echoes-grow", type=float, default=0.1, metavar="PART",
                   help="with --echoes: how much larger a ghost is when it is gone than the figure, -0.5 "
                        "(half as large) - 2 (default 0.1)")
    p.add_argument("--echoes-angle", type=float, default=0.0, metavar="DEGREES",
                   help="with --echoes: which way the ghosts go: 0 straight to the sides (default), 90 up and "
                        "down")
    p.add_argument("--echoes-sides", choices=["both", "back", "forward"], default="both",
                   help="with --echoes: to both sides (default), or only back, to the left, or forward, to the "
                        "right")
    p.add_argument("--echoes-color", type=colour, default=[40, 184, 255], metavar="COLOUR",
                   help="with --echoes: the colour of the ghosts to the left (default #28b8ff)")
    p.add_argument("--echoes-color-2", type=colour, default=[255, 74, 42], metavar="COLOUR",
                   help="with --echoes: the colour of the ghosts to the right (default #ff4a2a)")
    p.add_argument("--spectrum", nargs="?", const=["bars"], type=spectrum_styles, default=[],
                   help="spectrum styles, one or several comma separated: bars (under the cover, the default), "
                        "wave (along the bottom), ring (around the cover, stereo)")
    p.add_argument("--gain", type=float, default=1.0, help="spectrum height")
    p.add_argument("--smooth", type=float, default=0.7, help="spectrum smoothing, 0 lively - 1 calm")
    p.add_argument("--intro", nargs="?", const="", default="", metavar="TEXT",
                   help="title card over the song's first seconds (on by default), whose title and artist then "
                        "slide into the layout; TEXT adds a small line under it, e.g. --intro 'Lyric video'")
    p.add_argument("--no-lyrics", action="store_true",
                   help="no lyrics in the video, also for a song with timed lyrics: it is drawn as an "
                        "instrumental, with what --panel says under the title")
    p.add_argument("--no-intro", action="store_true", help="no title card at the start")
    p.add_argument("--intro-length", type=float, default=4, help="intro card seconds (default 4)")
    p.add_argument("--intro-saturation", type=float, metavar="TIMES",
                   help="the background's saturation while the title card shows, 0 - 3 times (default: as "
                        "--background-saturation). Where it, --intro-vibrance, --intro-blur or --intro-darken "
                        "is another than the background's own, the look goes over to the background's as the "
                        "layout comes in at the title card's end, slowly at first and at last")
    p.add_argument("--intro-blur", type=float, metavar="PX",
                   help="the background's blur while the title card shows, px at 1080p, 0 - 100 (default: as "
                        "--background-blur); see --intro-saturation")
    p.add_argument("--intro-darken", type=float, metavar="N",
                   help="how much the background is darkened while the title card shows, 0 - 1 (default: as "
                        "--background-darken); see --intro-saturation")
    p.add_argument("--intro-vibrance", type=float, metavar="AMOUNT",
                   help="the background's vibrance while the title card shows, -2 - 2 (default: as "
                        "--background-vibrance); see --intro-saturation")
    p.add_argument("--fade-in", type=float, default=1.0, help="seconds in from black at the start (0: none)")
    p.add_argument("--fade-out", type=float, default=3.0, help="seconds out to black, audio too, at the end")
    p.add_argument("--time", type=time_parts, default=[], metavar="STAMPS",
                   help="show the song's time, one or several of these stamps comma separated: elapsed (1:23, "
                        "at the left end), remaining (-2:20, at the right end), total (the song's length, 3:43, "
                        "in the middle); each can be placed by itself with the --elapsed-, --remaining- and "
                        "--total- options; default none")
    p.add_argument("--time-position", choices=["bottom", "top", "cover"], default="bottom",
                   help="the row the time stamps are on: along the frame's bottom (default) or top edge, or "
                        "under the cover")
    p.add_argument("--time-size", type=float, default=28,
                   help="size of the time stamps' text, px at 1080p (default 28)")
    p.add_argument("--time-x", type=float, default=0.0, metavar="PX",
                   help="move the stamps at the row's ends in from the sides, px at 1080p: more than 0 towards "
                        "the middle (the left end to the right, the right end to the left), less than 0 "
                        "towards the edges (default 0)")
    p.add_argument("--time-y", type=float, default=0.0, metavar="PX",
                   help="move all time stamps down, px at 1080p; less than 0 moves them up (default 0)")

    # Each stamp's own place and size
    for part, side, what in STAMPS:
        p.add_argument("--%s-position" % part, choices=["bottom", "top", "cover"], default=None,
                       help="the row of %s, when another than --time-position" % what)
        p.add_argument("--%s-align" % part, choices=["left", "center", "right"], default=side,
                       help="where on its row %s is: at its left end, in its middle or at its right end "
                            "(default %s)" % (what, side))
        p.add_argument("--%s-x" % part, type=float, default=0.0, metavar="PX",
                       help="move %s to the right, px at 1080p; less than 0 moves it left (default 0)" % what)
        p.add_argument("--%s-y" % part, type=float, default=0.0, metavar="PX",
                       help="move %s down, px at 1080p; less than 0 moves it up (default 0)" % what)
        p.add_argument("--%s-size" % part, type=float, default=None, metavar="PX",
                       help="text size of %s, px at 1080p, when another than --time-size" % what)

    p.add_argument("--title")
    p.add_argument("--artist")
    p.add_argument("--title-x", type=float, default=0.0, metavar="PX",
                   help="move the title and the by-line under it to the right, px at 1080p; less than 0 moves "
                        "them left (default 0)")
    p.add_argument("--title-y", type=float, default=0.0, metavar="PX",
                   help="move the title and the by-line down, px at 1080p; less than 0 moves them up, such as "
                        "to line the title up with the cover's top (default 0)")
    p.add_argument("--boxes", type=box_list, default=[], metavar="JSON",
                   help="boxes of colour laid over the picture, as many as wanted, each anywhere and as large as "
                        "wanted, darkening (or colouring) what is behind them, for text to read on: a JSON list "
                        "of objects with the keys follow (frame, or title: it goes with the title and the "
                        "by-line), layer (background: over the background; cover: over the spectrum, under "
                        "the cover; front: over the cover and the spectrum, under the text; top: over all; "
                        "back: background, or front with the title), x, y, w, h (px at 1080p; for follow title, x and y move it from the text and "
                        "w and h are times what the text needs), dark (0 - 1), soft (0 - 1), color (#rrggbb), "
                        "round (corners, px at 1080p), fade (sides it fades out to: top, bottom, left, right) "
                        "and fade_length (0.1 - 1). Unset keys take their defaults")
    p.add_argument("--title-shade", type=float, default=0.0, metavar="N",
                   help="a dark area behind the title and the by-line, for a background they are hard to read "
                        "on: how dark it is, 0 none (default) to 1 black")
    p.add_argument("--title-shade-soft", type=float, default=0.6, metavar="N",
                   help="how softly that area ends: 0 a plate with round corners, 1 a cloud that fades out with "
                        "no edge to see (default 0.6)")
    p.add_argument("--title-shade-width", type=float, default=1.0, metavar="TIMES",
                   help="how wide the dark area is, 0.3 - 4 times what the title and the by-line need "
                        "(default 1), about its middle")
    p.add_argument("--title-shade-height", type=float, default=1.0, metavar="TIMES",
                   help="how high the dark area is, 0.3 - 4 times what the title and the by-line need "
                        "(default 1), about its middle")
    p.add_argument("--title-shade-x", type=float, default=0.0, metavar="PX",
                   help="move the dark area right from where the title and the by-line are, px at 1080p; less "
                        "than 0 moves it left (default 0). It goes with them where they are moved")
    p.add_argument("--title-shade-y", type=float, default=0.0, metavar="PX",
                   help="move the dark area down from where the title and the by-line are, px at 1080p "
                        "(default 0)")
    p.add_argument("--title-shade-fade", type=shade_sides, default=[], metavar="SIDES",
                   help="the sides the dark area fades out to, none (default) or one or several of top, bottom, "
                        "left and right, comma separated: dark at the other side, clear at these")
    p.add_argument("--title-shade-fade-length", type=float, default=0.5, metavar="N",
                   help="how far into the dark area a fade reaches from its side, 0.1 - 1 of it (default 0.5: "
                        "from its middle)")
    p.add_argument("--title-scale", type=float, default=1.0, metavar="TIMES",
                   help="the title's text size, 0.3 - 3 times what --lyric-size gives it (default 1). A long "
                        "title is still made smaller to fit its row")
    p.add_argument("--artist-scale", type=float, default=1.0, metavar="TIMES",
                   help="the by-line's text size (the creator's name and picture), 0.3 - 3 times what "
                        "--lyric-size gives it (default 1)")

    for text, called in (("title", "the title"), ("artist", "the creator's name")):
        usual = TEXT_LOOKS[text]
        p.add_argument("--%s-shadow" % text, type=float, default=usual["shadow"], metavar="DARKNESS",
                       help="how strong the shadow behind %s is, 0 none - 1 (default %g), on the title card too"
                            % (called, usual["shadow"]))
        p.add_argument("--%s-shadow-size" % text, type=float, default=usual["shadow_size"], metavar="PX",
                       help="how softly that shadow spreads, px at 1080p, 0 a sharp one (default %g)"
                            % usual["shadow_size"])
        p.add_argument("--%s-shadow-x" % text, type=float, default=usual["shadow_x"], metavar="PX",
                       help="how far right that shadow falls, px at 1080p; less than 0 to the left (default %g)"
                            % usual["shadow_x"])
        p.add_argument("--%s-shadow-y" % text, type=float, default=usual["shadow_y"], metavar="PX",
                       help="how far down that shadow falls, px at 1080p; less than 0 up (default %g)"
                            % usual["shadow_y"])
        p.add_argument("--%s-shadow-color" % text, type=colour, default=None, metavar="#rrggbb",
                       help="that shadow's colour (default: black); a bright one makes a glow of it")
        p.add_argument("--%s-outline" % text, type=float, default=usual["outline"], metavar="PX",
                       help="a line round the letters of %s, so many px wide at 1080p, 0 - 20 (default 0: none)"
                            % called)
        p.add_argument("--%s-outline-color" % text, type=colour, default=None, metavar="#rrggbb",
                       help="that line's colour (default: black)")

    p.add_argument("--artist-x", type=float, default=0.0, metavar="PX",
                   help="move the by-line (the creator's picture and name) to the right for itself, px at 1080p, "
                        "besides what --title-x moves it with the title (default 0)")
    p.add_argument("--artist-y", type=float, default=0.0, metavar="PX",
                   help="move the by-line down for itself, px at 1080p (default 0)")
    p.add_argument("--lyrics-x", type=float, default=0.0, metavar="PX",
                   help="move the lyrics' drum to the right, px at 1080p, besides what --title-x moves the "
                        "title with; less than 0 moves it left (default 0)")
    p.add_argument("--lyrics-y", type=float, default=0.0, metavar="PX",
                   help="move the lyrics' drum down, px at 1080p; less than 0 moves it up (default 0)")
    p.add_argument("--lyrics-scale", type=float, default=1.0, metavar="TIMES",
                   help="the lyrics' text size on the drum, 0.3 - 3 times --lyric-size (default 1); the drum is "
                        "as much higher. Lines still shrink to fit its width")
    p.add_argument("--lyrics-width", type=float, default=1.0, metavar="TIMES",
                   help="the drum's width, 0.3 - 3 times the room it has under the title (default 1), from its "
                        "left; lines wider shrink to fit it")
    p.add_argument("--size", default="1920x1080")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--lyric-size", type=int, default=0,
                   help="the size of the text, px: the lyrics', the title's (1.6 times) and the creator's name's "
                        "(0.85 times) and of the words under the title; default height / 22")
    p.add_argument("--panel", type=panel_kinds, default=["vinyl"], metavar="KINDS",
                   help="what is under the title and the creator where no lyrics are shown (an instrumental, or "
                        "--no-lyrics): vinyl, a spinning record with the cover as its label; visualizer, a large "
                        "spectrum; notes, music notes flowing along a staff that waves like a flag; words, words "
                        "fading in one after another; none, nothing; auto (default): the record. Several comma "
                        "separated, like vinyl,notes, are there together, in the one place under the title, "
                        "over each other: the record and the large spectrum are then moved and sized to where "
                        "they shall be (--vinyl-x and the like). A song with timed lyrics shows them on the "
                        "drum, whatever this says, unless --no-lyrics")
    p.add_argument("--vinyl-rpm", type=float, default=33.3, metavar="RPM",
                   help="how fast the record turns, turns a minute (default 33.3)")
    p.add_argument("--viz-width", type=float, default=1.0, metavar="TIMES",
                   help="how wide the large spectrum (--panel visualizer) is, 0.2 - 3 times its place's width "
                        "(default 1); it grows about its middle. How many bars it has is --bands")
    p.add_argument("--viz-height", type=float, default=1.0, metavar="TIMES",
                   help="how high the large spectrum is, 0.2 - 3 times a third of the frame's height (default 1)")
    p.add_argument("--viz-x", type=float, default=0.0, metavar="PART",
                   help="the large spectrum moved right, in parts of the frame's width, negative to the left "
                        "(default 0)")
    p.add_argument("--viz-y", type=float, default=0.0, metavar="PART",
                   help="the large spectrum moved down, in parts of the frame's height, negative up (default 0)")
    p.add_argument("--viz-color-1", type=colour, default=None, metavar="#rrggbb",
                   help="the colour of the large spectrum's bars at its low end (default: the cover's colours); "
                        "with --viz-color-2 the bars go from the one to the other")
    p.add_argument("--viz-color-2", type=colour, default=None, metavar="#rrggbb",
                   help="the colour of the large spectrum's bars at its high end")
    p.add_argument("--viz-opacity", type=float, default=1.0, metavar="OPACITY",
                   help="how much the large spectrum shows, 0 - 1 (default 1)")
    p.add_argument("--viz-bar", type=float, default=0.62, metavar="PART",
                   help="how much of its room a bar of the large spectrum fills, 0.1 (thin, wide apart) - 1 "
                        "(side by side), default 0.62")
    p.add_argument("--viz-style", choices=["mirror", "up"], default="mirror",
                   help="the large spectrum's bars mirrored above and below a middle line (default) or "
                        "standing up from its lower edge")
    p.add_argument("--vinyl-size", type=float, default=1.0, metavar="TIMES",
                   help="how large the record is, 0.3 - 3 times what its place under the title gives it (default 1)")
    p.add_argument("--vinyl-x", type=float, default=0.0, metavar="PART",
                   help="the record moved right, in parts of the frame's width: 0.1 a tenth of it, negative to "
                        "the left (default 0)")
    p.add_argument("--vinyl-y", type=float, default=0.0, metavar="PART",
                   help="the record moved down, in parts of the frame's height, negative up (default 0)")
    p.add_argument("--vinyl-warp", type=float, default=0.5, metavar="STRENGTH",
                   help="how far the record is from flat and from true, 0 - 1 (default 0.5): it goes a little "
                        "round its spindle as it turns, the arm's head rides up and down and in and out on it, "
                        "and the light on it sways. 0: a flat record, still but for its label")
    p.add_argument("--notes-sensitivity", type=float, default=0.5, metavar="PART",
                   help="how many of the notes found in the music are shown, 0 - 1 (default 0.5): at 0.5 the two "
                        "voices' notes, at most 4 a second; under it fewer, the strongest, a quarter of them "
                        "at 0; over it the softer starts between them too, all there are at 1. The music is "
                        "not gone through again for it")
    p.add_argument("--notes-from", choices=SOURCES, default="mix", metavar="SOURCE",
                   help="where the music notes are heard: mix, the whole song (default), or one of its stems (see "
                        "mvg_stems.py): " + ", ".join(mvg_stems.STEMS))
    p.add_argument("--notes-travel", type=float, default=6.0, metavar="SECONDS",
                   help="how long a music note takes along the staff (default 6)")
    p.add_argument("--notes-wave", type=float, default=0.5, metavar="STRENGTH",
                   help="how much the staff waves, 0 (flat) - 1 (default 0.5)")
    p.add_argument("--notes-opacity", type=float, default=0.9, metavar="OPACITY",
                   help="how much the notes and the staff show, 0 - 1 (default 0.9)")
    p.add_argument("--notes-early", type=float, default=1.0, metavar="SECONDS",
                   help="how long before it is heard a note comes onto the staff, 0 - 5 (default 1): it is on its "
                        "line, faded in, when its sound comes. 0: it appears as it is heard")
    p.add_argument("--notes-pop", type=float, default=0.5, metavar="STRENGTH",
                   help="how far a note comes out of the staff as it is heard, 0 - 1 (default 0.5); it is back on "
                        "its line a third of a second after")
    p.add_argument("--notes-depth-start", type=float, default=0.0, metavar="DEPTH",
                   help="how far into the screen the staff is where it starts, on the left: 0 at the screen "
                        "(default) - 2 far in; 1 is a fifth of its size")
    p.add_argument("--notes-depth-middle", type=float, default=0.1, metavar="DEPTH",
                   help="how far into the screen the staff is in its middle, 0 - 2 (default 0.1); with the "
                        "start and the end it bends along a smooth curve through the three")
    p.add_argument("--notes-depth", type=float, default=0.4, metavar="DEPTH",
                   help="how far into the screen the staff's free end, on the right, is, 0 - 2 (default 0.4), "
                        "and how fast the beat lights go into it. 0, 0.25 and 1 for start, middle and end "
                        "bend it strongly")
    p.add_argument("--notes-no-rhythm", action="store_true",
                   help="no beat lights under the staff (the kick, the snare and the hi-hat as lights going "
                        "into the screen)")
    p.add_argument("--beats", action="store_true",
                   help="the beat lights behind the lyrics too, or whatever else is under the title: the kick, the "
                        "snare and the hi-hat as lights going into the screen, set by the --beats-... options. "
                        "With the music notes (--panel notes) they are there without this, unless "
                        "--notes-no-rhythm")
    p.add_argument("--drums-from", choices=SOURCES, default="mix", metavar="SOURCE",
                   help="where the kicks, the snares and the hi-hats are heard: mix, the whole song (default), or "
                        "one of its stems (see mvg_stems.py), drums above all: what else is in the song is not "
                        "taken for a drum there. For all that goes by the drums: the beat lights, the cover's "
                        "pulse on the kicks, the living lights, the lightning, the camera, the echoes")
    p.add_argument("--glow-from", choices=SOURCES, default="mix", metavar="SOURCE",
                   help="what the glow, the pulse on the bass and the stars go by: mix, the whole song's bass "
                        "(default), or how loud one of its stems is (see mvg_stems.py): the vocals, for a glow "
                        "that swells with the singing")
    p.add_argument("--spectrum-from", choices=SOURCES, default="mix", metavar="SOURCE",
                   help="what the spectrum shows, of --spectrum and of --panel visualizer: mix, the whole song "
                        "(default), or one of its stems (see mvg_stems.py)")
    p.add_argument("--beats-snare-short", type=float, default=0.0, metavar="PART",
                   help="only snare beats that die away fast, 0 - 1: 0 (default) all found; higher keeps fewer "
                        "of those still sounding 0.15 s on. A snare's skin and wires leave little of it by "
                        "then, while a synth's chord or stab in the snare's range (as noisy and as wide) "
                        "holds on, so this keeps such a synth from counting as the snare. 0.5 keeps those "
                        "with up to about half left, 0.8 only dry ones; too high leaves out snares played "
                        "with a long reverb. For the beat lights, the living lights and all that goes by the "
                        "snare")
    p.add_argument("--beats-kinds", type=beat_kinds, default=["kick", "snare"], metavar="KINDS",
                   help="the beats that get a light, one or several of kick (the bass drum, the largest), "
                        "snare, hat (the hi-hat) and tune (the notes of the melody, as an instrument or a "
                        "voice plays or sings them), comma separated; default kick,snare. None of them, "
                        "--beats-kinds=none, is no lights at all")
    p.add_argument("--beats-shape", choices=["lights", "notes"], default="lights",
                   help="what goes out on the beats: lights (default), or music notes in the lights' colours, a "
                        "melody's as long as they are played. They come up, sway and fade towards the end of "
                        "their life, and go the way the lights do. For the first pair of boxes, and for all "
                        "without boxes; each other pair has its own (--beats-2-shape to -4-shape)")
    p.add_argument("--beats-tune-from", choices=SOURCES, default="mix", metavar="SOURCE",
                   help="where the melody of --beats-kinds tune is heard: mix, the whole song (default), or one of "
                        "its stems (see mvg_stems.py), " + ", ".join(mvg_stems.STEMS) + ", so that the notes that "
                        "come out of a guitar in the picture are the guitar's. For the first pair of boxes, and "
                        "for all without boxes; each other pair has its own (--beats-2-tune-from to -4-tune-from)")
    p.add_argument("--beats-sway", type=float, default=0.5, metavar="PART",
                   help="how much the notes of --beats-shape sway on their way, 0 (not at all) - 1 (default 0.5)")

    # The same said the other way round, as it was before --beats-kinds:
    # the kinds without a light. Still taken, so a command line kept from
    # then gives the video it gave
    p.add_argument("--beats-leave-out", type=beat_kinds, default=[], metavar="KINDS", help=argparse.SUPPRESS)
    p.add_argument("--beats-color-1", type=colour, default=None, metavar="#rrggbb",
                   help="a colour of one's own for some of the beat lights, in place of the cover's colours "
                        "(default: none, all from the cover): each light has the chance --beats-chance-1 of "
                        "getting it. For the lights of every kind of beat that has no colours of its own "
                        "(--beats-kick-color-1 and the like)")
    p.add_argument("--beats-chance-1", type=float, default=0.5, metavar="PART",
                   help="how large a part of the beat lights get --beats-color-1, 0 - 1 (default 0.5). The two "
                        "chances together are at most all of the lights: what is left of 1 keeps the cover's "
                        "colours")
    p.add_argument("--beats-color-2", type=colour, default=None, metavar="#rrggbb",
                   help="a second colour of one's own for the beat lights, as --beats-color-1")
    p.add_argument("--beats-chance-2", type=float, default=0.5, metavar="PART",
                   help="how large a part of the beat lights get --beats-color-2, 0 - 1 (default 0.5)")

    for kind, name in (("kick", "a kick (a bass drum's beat)"), ("snare", "a snare's beat"),
                       ("hat", "a hi-hat's beat"), ("tune", "a note of the melody")):
        p.add_argument("--beats-%s-sensitivity" % kind, type=float, default=0.5, metavar="PART",
                       help="how easily a sound counts as %s and gets its light, 0 - 1 in steps of 0.05 "
                            "(default 0.5). Higher finds more of them, the weaker and the closer ones too; "
                            "lower keeps only the clearest. For music where the lights come at sounds that "
                            "are no such beat (lower), or miss beats that are heard (higher)" % name)
        p.add_argument("--beats-%s-brightness" % kind, type=float, default=1.0, metavar="TIMES",
                       help="how bright the lights of that kind are, times what --beats-opacity makes them, "
                            "0 - 3 (default 1)")
        p.add_argument("--beats-%s-size" % kind, type=float, default=1.0, metavar="TIMES",
                       help="how large the lights of %s are, times what --beats-size makes them, 0.1 - 5 "
                            "(default 1: the kick's the largest, the snare's about two thirds and the "
                            "hi-hat's a third of that, a melody's near the snare's)"
                            % name.replace("a kick (a bass drum's beat)", "the kick")
                            .replace("a note of the melody", "the melody")
                            .replace("a snare's beat", "the snare").replace("a hi-hat's beat", "the hi-hat"))

    # Two colours and their chances for each kind of beat, as the two for
    # all of them
    for kind, name in (("kick", "the kick's (the bass drum's)"), ("snare", "the snare's"),
                       ("hat", "the hi-hat's"), ("tune", "the melody's")):

        for n in ("1", "2"):
            own = BEATS_COLOURS.get((kind, n))
            p.add_argument("--beats-%s-color-%s" % (kind, n), type=colour, default=colour(own) if own else None,
                           metavar="#rrggbb",
                           help="a colour of one's own for some of %s lights (default: %s; auto for none, "
                                "the cover's colours). With one or both of its colours set, a kind's lights "
                                "go by these and their chances (--beats-%s-chance-1, -2) and not by "
                                "--beats-color-1 and -2; what the chances leave of 1 keeps the cover's "
                                "colours" % (name, own or "none", kind))
            p.add_argument("--beats-%s-chance-%s" % (kind, n), type=float, default=1.0 if n == "1" else 0.5,
                           metavar="PART",
                           help="how large a part of %s lights get --beats-%s-color-%s, 0 - 1 (default %s)"
                                % (name, kind, n, "1, all of them" if n == "1" else "0.5"))

    p.add_argument("--beats-opacity", type=float, default=0.9, metavar="STRENGTH",
                   help="how bright the beat lights are, 0 - 2 (default 0.9); above 1 their cores burn white")
    p.add_argument("--beats-strength", type=float, default=1.0, metavar="PART",
                   help="how much a beat's strength shows in its light, 0 - 3 (default 1): a strong beat's "
                        "light is larger and brighter than a weak one's, at 1 up to four times as bright "
                        "and well over twice as large. 0: all alike, as the strongest; above 1 the weaker "
                        "ones are smaller and dimmer still")
    p.add_argument("--beats-size", type=float, default=1.95, metavar="TIMES",
                   help="how large the beat lights are, times their own size, 0.2 - 4 (default 1.95)")
    p.add_argument("--beats-life", type=float, default=3.8, metavar="SECONDS",
                   help="how long a beat light lasts, sinking away and fading, 0.3 - 10 s (default 3.8)")
    p.add_argument("--beats-layer", choices=["behind", "front", "top"], default="behind",
                   help="where the beat lights going between boxes are among the rest: behind the cover "
                        "(default), over the background and under the cover and all that is written; front, over "
                        "the cover and what is drawn on it, under the title, the lyrics and the time; top, over "
                        "all of them")
    p.add_argument("--beats-after-intro", action="store_true",
                   help="no beat lights over the title card: the first are those of the beats heard once the "
                        "card is gone and the layout is there. Without it the lights go from the song's first "
                        "beat, over the card too. Nothing changes where there is no card (--no-intro)")
    p.add_argument("--beats-depth", type=float, default=0.21, metavar="SPEED",
                   help="how fast the beat lights go into the screen towards where they go, 0 (they stay "
                        "where they flare up, only fading) - 3 (default 0.21)")
    p.add_argument("--beats-to-x", type=float, default=0.82, metavar="PART",
                   help="where the beat lights go, across the panel: 0 its left, 1 its right (default 0.82)")
    p.add_argument("--beats-to-y", type=float, default=0.0, metavar="PX",
                   help="where they go moved down, px at 1080p; less than 0 up (default 0: a little above "
                        "where they start)")
    p.add_argument("--beats-from", choices=["places", "left", "right", "sides"], default="places",
                   help="where the beat lights flare up: places (each kind at its own place under the staff; "
                        "default), left or right (near that edge of the panel, each at a random place, then off "
                        "to where --beats-to-x and --beats-to-y send them), sides (each from the left or the "
                        "right at random)")
    # The one setting --beats-random-x and --beats-random-y took over from:
    # still taken, as the part of 288 and 466 px they then are
    p.add_argument("--beats-spread", type=float, default=None, help=argparse.SUPPRESS)
    p.add_argument("--beats-random-x", type=float, default=None, metavar="PX",
                   help="how far across the beat lights' places to flare up vary at random, px at 1080p: from "
                        "the edge inwards with --beats-from left, right or sides, around each kind's place with "
                        "places (default 144 from the sides, 0 at places)")
    p.add_argument("--beats-random-y", type=float, default=None, metavar="PX",
                   help="how far up and down their places to flare up vary at random, px at 1080p, around each "
                        "kind's height (default 233 from the sides, 0 at places)")
    p.add_argument("--beats-random-to-x", type=float, default=0.0, metavar="PX",
                   help="how far across the places they go to vary at random, px at 1080p, around "
                        "--beats-to-x (default 0: all to the same point)")
    p.add_argument("--beats-random-to-y", type=float, default=0.0, metavar="PX",
                   help="how far up and down the places they go to vary at random, px at 1080p, around "
                        "--beats-to-y (default 0)")
    p.add_argument("--beats-x", type=float, default=0.0, metavar="PX",
                   help="where the beat lights flare up moved right, px at 1080p; less than 0 left (default 0). "
                        "A place past the edge of the area beside the cover is turned back in")
    p.add_argument("--beats-y", type=float, default=0.0, metavar="PX",
                   help="where the beat lights flare up moved down, px at 1080p; less than 0 up (default 0: "
                        "under the staff)")
    p.add_argument("--beats-no-boxes", action="store_true",
                   help="the beat lights by --beats-from, --beats-x, -y, --beats-to-x, -to-y and the four "
                        "--beats-random-... options, in the area beside the cover, as before there were "
                        "boxes. Without this they go from one box of the frame to another: each light "
                        "flares up at a random place in --beats-from-box and goes, over its life, to a "
                        "random place in --beats-to-box, under the cover where its way crosses it; "
                        "--beats-depth then sets how much it shrinks on the way and how early it moves "
                        "most (0: evenly, at its full size)")

    # The boxes were asked for with this before they were the usual way
    p.add_argument("--beats-boxes", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--beats-from-box", type=frame_box, default=list(BEATS_FROM_BOX), metavar="L,T,W,H",
                   help="the box the lights flare up in (not with --beats-no-boxes): left, top, width and height in "
                        "parts of the frame (default %s). Any size and place: wide and flat, tall and "
                        "narrow, without width or height (a line, a point), past the frame's edges"
                        % ",".join("%g" % v for v in BEATS_FROM_BOX))
    p.add_argument("--beats-from-mask", default="", metavar="PICTURE",
                   help="a shape in the picture that the first pair's lights or notes start behind: they are born "
                        "out of sight, in the part of it that is in --beats-from-box, and come into sight as they "
                        "leave it (all over it with --beats-mask-all-over). A picture stretched over the frame, light where the shape is, or as the GUI "
                        "paints it, COLSxROWS:BASE64; pulled in to the edges the background has there. Each other "
                        "pair has its own (--beats-2-from-mask to -4-from-mask)")
    p.add_argument("--beats-from-mask-soft", type=float, default=24.0, metavar="PX",
                   help="how soft the edge is they come into sight at, and go out of sight at with "
                        "--beats-to-mask, px at 1080p, 0 (cut off) - 100 (default 24)")
    p.add_argument("--beats-to-mask", default="", metavar="PICTURE",
                   help="a shape in the picture that the first pair's lights or notes end behind, in the part of "
                        "it that is in --beats-to-box, as --beats-from-mask: they stay bright on the way and go in "
                        "behind it. Each other pair has its own (--beats-2-to-mask to -4-to-mask)")
    p.add_argument("--beats-mask-all-over", action="store_true",
                   help="the first pair's lights start and end anywhere behind what is painted for them "
                        "(--beats-from-mask, --beats-to-mask), whatever its boxes have of it. Each other pair has "
                        "its own (--beats-2-mask-all-over to -4-mask-all-over)")
    p.add_argument("--beats-grow", choices=["painted", "all"], default="painted",
                   help="which beat lights and notes are born as a dot, grow past their size and settle at it: "
                        "painted, those that start behind a painted shape, as they come out from it (default); all, "
                        "the others as well, where they are born")
    p.add_argument("--beats-grow-from", type=float, default=0.08, metavar="PART",
                   help="how large they are born, in parts of their size: 0.02 (a dot) - 1 (default 0.08)")
    p.add_argument("--beats-grow-past", "--beats-from-mask-swell", dest="beats_from_mask_swell", type=float,
                   default=0.5, metavar="PART",
                   help="how much past their size they grow before they settle at it: 0 (not at all) - 3, 1 is to "
                        "twice their size (default 0.5)")
    p.add_argument("--beats-grow-time", type=float, default=0.2, metavar="SECONDS",
                   help="how long they take to grow to their largest, 0.05 - 2; they settle in about three times "
                        "that (default 0.2). Those that come out from behind a shape take longer where they are "
                        "slow to leave it, so that they are not cut off large at its edge")
    p.add_argument("--beats-grow-jelly", type=float, default=0.6, metavar="PART",
                   help="how much they wobble as jelly while they settle, 0 (not at all) - 1 (default 0.6)")
    p.add_argument("--beats-from-point", type=box_point, default=[0.5, 0.5], metavar="X,Y",
                   help="where in --beats-from-box most lights flare up, in parts of the box (default "
                        "0.5,0.5: its middle, the lights spread evenly over the box). Half of them start "
                        "to each side of the point, and half above and below it: at 0.2,0.5 half start in "
                        "the left fifth of the box")
    p.add_argument("--beats-to-box", type=frame_box, default=list(BEATS_TO_BOX), metavar="L,T,W,H",
                   help="the box the lights go to, as --beats-from-box (default %s)"
                        % ",".join("%g" % v for v in BEATS_TO_BOX))
    p.add_argument("--beats-to-point", type=box_point, default=list(BEATS_TO_POINT), metavar="X,Y",
                   help="where in --beats-to-box most lights go, as --beats-from-point (default %s)"
                        % ",".join("%g" % v for v in BEATS_TO_POINT))
    p.add_argument("--beats-fade", choices=["life", "end"], default="life",
                   help="how a beat light fades: life (default) all through its life, so it is half as bright "
                        "about a third of the way in; end bright until the last fifth of its life and then out, "
                        "so one with a long way to go (a climb up pull points and a fall, say) is still seen "
                        "where it lands. How it grows smaller is --beats-depth's: 0 keeps its size")
    p.add_argument("--beats-gravity-after-via", action="store_true",
                   help="with --beats-gravity and --beats-via: the first pair's lights go through the pull "
                        "points first, in order, as along a stem or a path, and from the last one on as thrown: "
                        "leaving it the way and as fast as they came (times --beats-gravity-throw over 1.5, "
                        "each somewhat less at random), slowed, turned and pulled to their place in the end "
                        "box. Without it the pull points only bend the thrown way")
    p.add_argument("--beats-fall-from", type=int, default=0, metavar="N",
                   help="with --beats-gravity-after-via: the pull point the first pair's lights are thrown from, 1 "
                        "the first; those after it pull on them as they fall. 0 (default): the last. Each other "
                        "pair has its own (--beats-2-fall-from to -4-fall-from)")
    p.add_argument("--beats-on-beat", type=on_beat, default="start", metavar="start|end|N",
                   help="where the first pair's lights are when their beats are heard: start (default), born "
                        "then; end, at their place in the end box, so they arrive on the beat; or N, passing "
                        "pull point N (--beats-via, 1 the first) on the beat. Not start: each is born as long "
                        "before its beat as its way there takes, as it goes (its pace, the points that speed "
                        "it up, gravity), and flares up again on the beat")
    p.add_argument("--beats-via", type=via_points, default=[], metavar="POINTS",
                   help="points the way of the first pair's lights bends towards between their boxes: X,Y in "
                        "parts of the frame, or X,Y,PULL with how strongly (1, the default, through the point; "
                        "0.5 halfway; up to 3), several separated by semicolons, in the order the lights pass "
                        "them, like 0.5,0.2;0.7,0.4,0.6. A smooth way through them, each light's a little "
                        "other by --beats-via-random. A point that moves is given by its keyframes, "
                        "SECONDS:X,Y[,PULL] separated by |, like 0.5,0.2;0:0.7,0.4|12:0.6,0.1,0.5: it goes "
                        "between them as the boxes go between theirs, and the lights on their way follow it. A "
                        "fourth number is how far about the point the lights go by it, its own "
                        "--beats-via-random: X,Y,PULL,SPREAD (-1 for --beats-via-random), and a fifth how much "
                        "faster they go as they pass it, 0.2 - 5, as a planet's pull swings a craft by it: "
                        "X,Y,PULL,SPREAD,SPEED")
    p.add_argument("--beats-from-keys", type=box_keys, default=[], metavar="KEYS",
                   help="the first pair's start box moving through the song: where it is at moments of it, "
                        "SECONDS:L,T,W,H, several separated by semicolons, like 0:0.05,0.6,0.3,0.3;"
                        "20:0.4,0.1,0.3,0.3. Between them it goes on a smooth way, setting off and coming to "
                        "rest slowly at the first and last; where there are any, they say where it is and "
                        "--beats-from-box does not. A light starts where the box is when its beat is heard")
    p.add_argument("--beats-to-keys", type=box_keys, default=[], metavar="KEYS",
                   help="the first pair's end box moving, as --beats-from-keys. A light goes to where the box "
                        "is while it is on its way, so it follows the box as it moves")
    p.add_argument("--beats-keys-loop", type=keys_loop, default=0.0, metavar="SECONDS|video",
                   help="the boxes' keyframes (--beats-from-keys and the like, every pair's) going round: after "
                        "this many seconds they start over, the way from the last keyframe going on to the "
                        "first, as smoothly as between the others. video: as long as one round of the "
                        "background video (a --background video, else the cover's, its crossfade and "
                        "pingpong counted), so the boxes keep to what the video shows. Keyframes are then "
                        "at times within the first round; any later are left out (default off)")
    p.add_argument("--beats-keys-ease", choices=["smooth", "ease", "straight"], default="smooth",
                   help="how the boxes go from keyframe to keyframe (--beats-from-keys and the like): smooth "
                        "(default) on a curve through them, keeping their pace at each, as slow as their "
                        "neighbours have them; ease slowing down into each keyframe and setting off slowly "
                        "from it; straight at one pace from one to the next, turning at each")
    p.add_argument("--beats-keys-loop-from", type=float, default=0.0, metavar="SECONDS",
                   help="where the round of --beats-keys-loop starts, seconds into the song (default 0). The "
                        "keyframes before it are passed once, as an opening; from it on the keyframes of the "
                        "round go round: those from it up to --beats-keys-loop seconds later, the end of the "
                        "round being the start again (a keyframe there is left out: the box is where the "
                        "round's first keyframe has it). For a smooth way in, have a keyframe at this time. "
                        "With --beats-keys-loop video the round keeps to the video where it starts where one "
                        "of the video's does: at 0 or a whole number of the video's rounds")
    p.add_argument("--beats-via-random", type=float, default=0.3, metavar="PART",
                   help="how far about each --beats-via point the lights go by it, 0 - 1 (default 0.3): each "
                        "light takes the point at a place of its own in a ring about it this wide, at 1 a fifth "
                        "of the frame's height out, so the lights go as a band along the way and not all "
                        "through the one place. 0: all through the point. A point's own is a fourth number of "
                        "it")
    p.add_argument("--beats-pace", choices=["depth", "even", "faster", "ease"], default="depth",
                   help="how a light between boxes goes over its way when it has no gravity: depth (default) "
                        "fast at first and slower as --beats-depth has it nearing, even at one pace, faster "
                        "and faster towards its end, ease slow at its start and end and fastest between. With "
                        "gravity the pull decides: thrown away it slows, turns and goes faster and faster to "
                        "its end, and with --beats-gravity-throw 0 it only falls, faster and faster")
    p.add_argument("--beats-pairs", type=int, default=1, metavar="N",
                   help="how many pairs of a start box and an end box the lights go by, 1 - 4 (default 1). A "
                        "light takes one of the pairs that are for its kind of beat (--beats-box-kinds and "
                        "--beats-2-kinds to -4-kinds), at random where there are several; a kind no pair is "
                        "for takes any of them")
    p.add_argument("--beats-box-kinds", type=beat_kinds, default=["kick", "snare", "hat"], metavar="KINDS",
                   help="the kinds of beat whose lights go by the first pair of boxes, one or several of kick, "
                        "snare and hat (default: all three)")

    for n in (2, 3, 4):
        p.add_argument("--beats-%d-from-box" % n, type=frame_box, default=list(BEATS_MORE_FROM[n]), metavar="L,T,W,H",
                       help="the start box of pair %d of --beats-pairs, as --beats-from-box (default %s)"
                            % (n, ",".join("%g" % v for v in BEATS_MORE_FROM[n])))
        p.add_argument("--beats-%d-from-point" % n, type=box_point, default=[0.5, 0.5], metavar="X,Y",
                       help="where in it most lights flare up, as --beats-from-point (default 0.5,0.5)")
        p.add_argument("--beats-%d-to-box" % n, type=frame_box, default=list(BEATS_TO_BOX), metavar="L,T,W,H",
                       help="the end box of pair %d, as --beats-to-box (default %s)"
                            % (n, ",".join("%g" % v for v in BEATS_TO_BOX)))
        p.add_argument("--beats-%d-to-point" % n, type=box_point, default=list(BEATS_TO_POINT), metavar="X,Y",
                       help="where in it most lights go, as --beats-to-point (default %s)"
                            % ",".join("%g" % v for v in BEATS_TO_POINT))
        p.add_argument("--beats-%d-kinds" % n, type=beat_kinds, default=["kick", "snare", "hat"], metavar="KINDS",
                       help="the kinds of beat whose lights go by pair %d (default: all three)" % n)
        p.add_argument("--beats-%d-shape" % n, choices=["lights", "notes"], default="lights",
                       help="what goes by pair %d, lights or music notes, as --beats-shape" % n)
        p.add_argument("--beats-%d-from-mask" % n, default="", metavar="PICTURE",
                       help="a shape pair %d's lights start behind, as --beats-from-mask" % n)
        p.add_argument("--beats-%d-to-mask" % n, default="", metavar="PICTURE",
                       help="a shape pair %d's lights end behind, as --beats-to-mask" % n)
        p.add_argument("--beats-%d-mask-all-over" % n, action="store_true",
                       help="pair %d's lights anywhere behind its shapes, as --beats-mask-all-over" % n)
        p.add_argument("--beats-%d-tune-from" % n, choices=SOURCES, default="mix", metavar="SOURCE",
                       help="where the melody pair %d goes by is heard, as --beats-tune-from" % n)
        p.add_argument("--beats-%d-gravity" % n, action="store_true",
                       help="the lights of pair %d thrown and pulled to their end, as --beats-gravity" % n)
        p.add_argument("--beats-%d-gravity-ground" % n, action="store_true",
                       help="pair %d's gravity that of its whole end box, as --beats-gravity-ground" % n)
        p.add_argument("--beats-%d-gravity-after-via" % n, action="store_true",
                       help="pair %d's lights through its pull points first and thrown from the last, as "
                            "--beats-gravity-after-via" % n)
        p.add_argument("--beats-%d-fall-from" % n, type=int, default=0, metavar="N",
                       help="the pull point pair %d's lights are thrown from, as --beats-fall-from" % n)
        p.add_argument("--beats-%d-on-beat" % n, type=on_beat, default="start", metavar="start|end|N",
                       help="where pair %d's lights are on their beats, as --beats-on-beat" % n)
        p.add_argument("--beats-%d-via" % n, type=via_points, default=[], metavar="POINTS",
                       help="the points pair %d's way bends towards, as --beats-via" % n)
        p.add_argument("--beats-%d-from-keys" % n, type=box_keys, default=[], metavar="KEYS",
                       help="pair %d's start box moving, as --beats-from-keys" % n)
        p.add_argument("--beats-%d-to-keys" % n, type=box_keys, default=[], metavar="KEYS",
                       help="pair %d's end box moving, as --beats-to-keys" % n)

    p.add_argument("--beats-life-distance", type=float, default=0.0, metavar="PART",
                   help="how much a light's life goes by how far it has to go between its boxes, 0 - 1 "
                        "(default 0: every light lives --beats-life). At 1 a light with the longest way its "
                        "pair of boxes has lives --beats-life, one with half that way half as long, none "
                        "less than a fifth: the lights go at about one speed, and one with a short way does "
                        "not hang about. In between, part of each")
    p.add_argument("--beats-gravity", action="store_true",
                   help="the lights of the first pair of boxes thrown out of their start box and pulled to "
                        "their place in the end box, like drops of a fountain: each is shot off in a direction "
                        "of its own, slows down as the pull works against it, turns and speeds up towards "
                        "where it ends, at the end of its life, ever faster as a thing that falls. Without "
                        "it they go there straight. Each pair has its own (--beats-2-gravity to -4-gravity)")
    p.add_argument("--beats-gravity-ground", action="store_true",
                   help="with --beats-gravity: the pull is that of the whole end box, as the ground's, where "
                        "it otherwise is towards each light's own place in it. A wide end box pulls straight "
                        "up or down (towards itself from the start box), a tall one straight sideways. A light "
                        "is thrown up from the ground and falls back to it, and across it keeps the one pace "
                        "that has it at its place in the box when it lands: it never turns back sideways, and "
                        "it lands in the box however hard it is thrown. Each pair has its own "
                        "(--beats-2-gravity-ground to -4-gravity-ground)")
    p.add_argument("--beats-gravity-throw", type=float, default=1.5, metavar="PART",
                   help="how hard the lights with gravity are thrown: the way they would go in their life "
                        "at the speed they start with, in parts of the frame's height, 0 - 3 (default 1.5). "
                        "Each light somewhat less, at random; 0 lets them fall from where they flare up")
    p.add_argument("--beats-gravity-spread", type=float, default=360.0, metavar="DEGREES",
                   help="the directions they are thrown in: a fan this wide around the way straight away "
                        "from where they end, 0 - 360 (default 360: any direction). 60 is a fountain, shot "
                        "upwards when the end box is below the start box")
    p.add_argument("--beats-follow", type=float, default=0.7, metavar="PART",
                   help="how much the place a light goes to in the end box follows the place it started at "
                        "in the start box, 0 - 1 (default 0.7; 0: not at all, a light from the left of the "
                        "start box ends anywhere in the end box). Higher, a light that "
                        "starts to the left more likely ends to the left, one from the top at the top: at "
                        "0.5 within half the box's width of the same place, at 1 at the very same place of "
                        "the end box. The lights still fill the end box as --beats-to-point has it")
    p.add_argument("--analyse", action="store_true",
                   help="only find the music's notes and beats anew and keep them in analysis.json in the song "
                        "folder (otherwise found once, when --panel notes first needs them)")
    p.add_argument("--sound", choices=["original", "cleaned"], default="original",
                   help="what is heard: the song as it is (default), or cleaned up (see mvg_clean.py). The picture "
                        "goes by the song as it is in both")
    p.add_argument("--stem", choices=mvg_stems.STEMS, default="", metavar="STEM",
                   help="with --analyse: go through this stem of the song, in stems/ in the song folder, and keep "
                        "what is found beside it")
    p.add_argument("--words", metavar="TEXT",
                   help="the words, separated by |; default words.txt in the song folder, one a line, else "
                        "genres, moods, tempo and that it is an instrumental, from Mureka")
    p.add_argument("--words-every", type=float, default=6.0, metavar="SECONDS",
                   help="how long each of the words shows (default 6)")
    p.add_argument("--drum", type=float, default=2, help="drum radius in rows, 0.6 - 3.5")
    p.add_argument("--ahead", type=int, default=500, help="ms each line rolls in early")
    p.add_argument("--font", default="'Noto Sans'")
    p.add_argument("--cover-size", type=float, default=0.62,
                   help="the tallest the cover gets, as part of the frame's height (default 0.62)")
    p.add_argument("--snapshot", type=float, default=None, metavar="SECONDS",
                   help="write one frame of the video, the one at SECONDS into the song, as a PNG (-o, default "
                        "<folder>/snapshot.png) and stop: a quick look at settings without rendering")

    # With --snapshot, for the GUI: where the beat lights are in the frame,
    # as JSON into this file, for its live view of the lights to follow
    p.add_argument("--layout", default=None, metavar="FILE", help=argparse.SUPPRESS)
    # For the GUI's live view of the whole video: nothing is rendered. The
    # frame page is written into this folder (frame.html) with all it
    # shows, its files addressed under the page's own address, and beside
    # it live.json: the folders those addresses stand for (roots) and the
    # video's frame rate and length
    p.add_argument("--live", default=None, metavar="FOLDER", help=argparse.SUPPRESS)
    p.add_argument("--start", type=float, default=0, help="seconds, for quick tests")
    p.add_argument("--duration", type=float, default=0, help="seconds, for quick tests")
    p.add_argument("-q", "--quality", choices=list(QUALITY), default="max",
                   help="output quality: frames, encoder quality and grain together (default max)")
    p.add_argument("--codec", choices=list(CODECS), default="hevc",
                   help="hevc (default): about half the size of h264 at the same quality, 10 bit; av1: smaller "
                        "still; h264: plays everywhere")
    p.add_argument("--bits", type=int, choices=[8, 10],
                   help="colour depth, default 10 for hevc and av1 (no banding), 8 for h264")
    p.add_argument("-j", "--jobs", type=int, default=0,
                   help="Chromium workers rendering in parallel, default half the CPU threads, three quarters "
                        "of them where the GPU encodes (at most 16, and no more than there is about 1 GB of "
                        "free memory for each)")
    p.add_argument("--gpu", action="store_true", help="Chromium draws on the GPU, the way --gpu-api names")
    p.add_argument("--gpu-api", choices=["gl", "vulkan"], default="gl",
                   help="with --gpu, how Chromium reaches the GPU: gl (the system's OpenGL through EGL, Mesa "
                        "radeonsi on AMD) or vulkan (through ANGLE, Mesa RADV on AMD). The drawing: line of a "
                        "render says what each really puts on the GPU")
    p.add_argument("--encoder", choices=["auto", "cpu", "vaapi", "x264"], default="auto",
                   help="auto: the GPU's encoder (VAAPI) when a test encode works, else the CPU's "
                        "(x264, x265, SVT-AV1)")
    p.add_argument("--vaapi-device", default="/dev/dri/renderD128")
    p.add_argument("--chrome")
    p.add_argument("--no-sandbox", action="store_true", help="run Chromium without its sandbox")
    p.add_argument("--chrome-flag", action="append", default=[], help="extra Chromium flag, repeatable")
    p.add_argument("--preset", help="CPU encoder preset, default from --quality")
    p.add_argument("--crf", type=int, help="CPU encoder CRF, default from --quality and --codec")
    p.add_argument("--qp", type=int, help="VAAPI QP (AV1: 0 - 255), default from --quality and --codec")

    return p


# The kinds of parts a song has, as they are found in it (findSections in
# mvg_drum.html), and how each looks unless a look is given for it
# (--scene-looks): the camera and the background's colours, which suit any
# picture. Names of options, without the dashes in front, and their values
SCENE_KINDS = ("intro", "calm", "build", "drop", "break", "end")
SCENE_LOOKS = {
    "intro": {"camera_drift": 0.8, "background_saturation": 0.75, "background_opacity": 0.8},
    "calm": {"camera_drift": 1.0, "background_saturation": 0.85, "background_opacity": 0.92},
    "build": {"camera_drift": 0.6, "camera_push": 1.0},
    "drop": {"camera_drift": 0.6, "camera_punch": 1.0, "camera_shake": 0.6, "background_saturation": 1.2,
             "scene_change": "flash", "scene_change_length": 0.6},
    "break": {"camera_drift": 1.2, "camera_zoom": 1.2, "background_saturation": 0.5, "background_opacity": 0.85},
    "end": {"camera_drift": 0.8, "camera_zoom": 1.2, "camera_zoom_to": 1.0, "background_saturation": 0.75},
}

# What is the whole video's, whatever a look says
SCENE_NOT = {"size", "fps", "codec", "encoder", "quality", "bits", "crf", "qp", "preset", "jobs", "output", "start",
             "duration", "source", "audio", "sound", "song", "lyrics", "lyrics_js", "title", "artist", "avatar", "intro",
             "intro_length", "no_intro", "fade_in", "fade_out", "bpm", "scenes", "scene_looks", "snapshot", "live",
             "layout", "analyse", "refresh", "fetch_only", "chrome", "chrome_flag", "no_sandbox", "no_camera", "gpu"}

# The seconds a scene's page runs unseen before it shows, for what eases
# from frame to frame to be where it settles
SCENE_AHEAD = 3.0


def scene_text(text):
    """argparse type of --scenes: empty (or off), auto, or the scenes as
    time=kind, comma separated."""

    text = text.strip()

    if text in ("", "off", "auto"):
        return "" if text == "off" else text

    out = []

    for part in text.split(","):
        m = re.fullmatch(r"\s*(?:(\d+):)?(\d+(?:\.\d+)?)\s*=\s*([\w -]+?)\s*", part)

        if not m:
            raise argparse.ArgumentTypeError("no scene: %r (like 36.4=drop or 1:24=break)" % part.strip())

        out.append((int(m.group(1) or 0) * 60 + float(m.group(2)), m.group(3)))

    return ",".join("%.6g=%s" % (at, kind) for at, kind in sorted(out))


def scene_marks(opts, folder, total):
    """The video's scenes, in order: each {"at": seconds, "kind": its
    look's name}, the first at 0. None of them where there are no scenes or
    all of the song is one that looks as the rest."""

    if not opts.scenes:
        return []

    if opts.scenes == "auto":
        track = load_analysis(folder, opts.audio)

        if not track:
            analyse_apart(opts)
            track = load_analysis(folder, opts.audio)

        marks = [{"at": float(one["t"]), "kind": one["kind"]} for one in (track or {}).get("sections") or []]
    else:
        marks = []

        for part in opts.scenes.split(","):
            at, _, kind = part.partition("=")
            marks.append({"at": float(at), "kind": kind})

    marks = [mark for mark in marks if mark["at"] < total]

    if marks and marks[0]["at"] > 0.05:
        marks.insert(0, {"at": 0.0, "kind": "intro"})
    elif marks:
        marks[0]["at"] = 0.0

    return [mark for k, mark in enumerate(marks) if not k or mark["kind"] != marks[k - 1]["kind"]]


def scene_looks(opts):
    """Each kind of scene's look, settings that are other than the video's:
    those said (--scene-looks, JSON or a file of it), and for the kinds not
    said the usual ones."""

    text = opts.scene_looks.strip()

    if text and not text.startswith("{"):

        try:

            with open(text, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as err:
            sys.exit("--scene-looks: " + str(err))

    try:
        said = json.loads(text) if text else {}
    except ValueError as err:
        sys.exit("--scene-looks: no JSON (%s)" % err)

    if not isinstance(said, dict) or not all(isinstance(look, dict) for look in said.values()):
        sys.exit('--scene-looks: to be like {"drop": {"camera-punch": 2}, "break": {}}')

    looks = dict(SCENE_LOOKS)
    looks.update({kind: {name.lstrip("-").replace("-", "_"): value for name, value in look.items()}
                  for kind, look in said.items()})

    return looks


def with_look(opts, kind, look):
    """The video's options with a scene's look laid over them."""

    out = argparse.Namespace(**vars(opts))
    actions = {action.dest: action for action in build_parser()._actions}
    fog = getattr(opts, "fog", False)

    # The full picture's own defaults come and go with it, where nothing
    # else is said
    if "full_picture" in look and bool(look["full_picture"]) != opts.full_picture:

        for dest, own in FULL_PICTURE.items():
            usual = actions[dest].default

            if getattr(opts, dest) == (own if opts.full_picture else usual):
                setattr(out, dest, usual if opts.full_picture else own)

    for dest, value in look.items():
        dest = option_now(dest)
        action = actions.get(dest)

        if not action:
            sys.exit("--scene-looks: %s has no option %s" % (kind, dest))

        if dest in SCENE_NOT:
            continue

        if isinstance(action, argparse._StoreTrueAction):
            setattr(out, dest, bool(value))
            continue

        if value is None:
            value = action.default

        if isinstance(value, list) and value and not isinstance(value[0], (int, float)):
            value = ",".join(value)
        elif isinstance(value, list) and not value and action.type:
            setattr(out, dest, [])
            continue

        try:
            value = action.type(str(value)) if action.type and value is not None and not isinstance(value, list) \
                else value
        except (argparse.ArgumentTypeError, TypeError, ValueError) as err:
            sys.exit("--scene-looks: %s, %s: %s" % (kind, dest, err))

        if action.choices and value is not None and value not in action.choices:
            sys.exit("--scene-looks: %s, %s: one of %s" % (kind, dest, ", ".join(map(str, action.choices))))

        setattr(out, dest, value)

    # (the fog is one of --fx as well)
    if out.fog != fog or "fx" in look:
        out.fx = [one for one in FX_KINDS if (one in out.fx and one != "fog") or (one == "fog" and out.fog)]

    return out


def scenes_page(opts, folder, work, snap, total, length, procs, marks):
    """The page of a video with scenes: a page for each look, as the video
    would be if all of it looked so, and one around them that shows the one
    whose scene it is and goes from one to the next. Returns as frame_page
    does."""

    looks = scene_looks(opts)
    kinds = []

    for k, mark in enumerate(marks):

        if mark["kind"] not in kinds:
            kinds.append(mark["kind"])

        mark["to"] = marks[k + 1]["at"] if k + 1 < len(marks) else total + 1

    owns = {}

    for kind in kinds:
        own = owns[kind] = with_look(opts.said, kind, looks.get(kind, {}))
        own.parts = [[mark["at"], min(total, mark["to"])] for mark in marks if mark["kind"] == kind]

        # Closing in, the camera lets go where the next scene starts
        if own.camera_push > 0 and own.camera_push_at is None:
            own.camera_push_at = [part[1] for part in own.parts if part[1] < total]

    # How each comes in, and from when it is seen for that
    for k, mark in enumerate(marks):
        own = owns[mark["kind"]]
        mark["change"] = own.scene_change if k else "cut"
        mark["length"] = max(0.05, min(10.0, own.scene_change_length))
        mark["from"] = mark["at"] - (mark["length"] if mark["change"] == "fade" else 0)

    camera_turns(marks, owns)

    # Only the looks that are seen: of one frame, or of the part rendered
    first = opts.snapshot if snap else opts.start
    last = opts.snapshot if snap else opts.start + length
    names = {}
    fade_out = 0
    print("%d scenes: %s" % (len(marks), ", ".join("%d:%04.1f %s" % (mark["at"] // 60, mark["at"] % 60, mark["kind"])
                                                   for mark in marks)), file=sys.stderr)

    for n, kind in enumerate(kinds):
        seen = any(mark["kind"] == kind and mark["from"] <= last + 0.05 and mark["to"] >= first - 0.05
                   for mark in marks)

        if not seen:
            continue

        own = owns[kind]
        own.scenes = ""
        own.output, own.encoder, own.bits = opts.output, opts.encoder, opts.bits
        song_settings(own, snap)
        names[kind] = "scene-%d.html" % n
        inner = os.path.join(work, "scene-%d" % n)
        os.makedirs(inner, exist_ok=True)
        page, fade_out = frame_page(own, folder, inner, snap, total, length, procs, home=work, name=names[kind],
                                    said="%s: " % kind)
        opts.heard, opts.shown = own.heard, own.shown

    cfg = {"width": opts.width, "height": opts.height, "fps": opts.fps, "start": opts.start, "ahead": SCENE_AHEAD,
           "moving": any(own.background_video or getattr(own, "cover_video", False) for kind, own in owns.items()
                         if kind in names),
           "marks": [{"at": mark["at"], "from": mark["from"], "to": mark["to"], "change": mark["change"],
                      "length": mark["length"], "page": names.get(mark["kind"], "")} for mark in marks]}
    page = os.path.join(work, "frame.html")

    with open(os.path.join(HERE, "mvg_scenes.html"), encoding="utf-8") as fh:
        template = fh.read()

    with open(page, "w", encoding="utf-8") as fh:
        fh.write(template.replace("/*CFG*/", json.dumps(cfg).replace("</", "<\\/")))

    return page, fade_out


def analyse_apart(opts, stem=""):
    """The music, or one of its stems, gone through in a run of its own,
    which keeps what it finds in the song's folder."""

    again = [sys.executable, os.path.abspath(__file__), opts.source, "--analyse"]
    again += ["--stem", stem] if stem else ["--audio", opts.audio]
    again += ["--chrome", opts.chrome] if opts.chrome else []
    again += ["--no-sandbox"] if opts.no_sandbox else []
    subprocess.run(again, check=True)


def song_settings(opts, snap):
    """What goes by the song and by the settings, worked out and put into
    opts. Returns the song's folder and its title."""

    opts.channels = 2 if "ring" in opts.spectrum else 1

    if opts.bands and not 8 <= opts.bands <= 128:
        sys.exit("--bands: 8 - 128")
    level = QUALITY[opts.quality]
    opts.frame = level["frame"]
    opts.grain = level["grain"]

    folder = song_folder(opts.source, opts.refresh)
    opts.song = os.path.join(folder, "song.json")
    opts.audio = opts.audio or first_file(folder, "audio")
    opts.stems_missed = getattr(opts, "stems_missed", None) or []

    # One of the song's stems gone through in place of the song
    if opts.analyse and opts.stem:
        opts.audio = mvg_stems.stem_files(folder).get(opts.stem)

        if not opts.audio:
            sys.exit("no %s stem in %s" % (opts.stem, os.path.join(folder, mvg_stems.FOLDER)))

    # What is heard in the video. All that goes by the music goes by the
    # song itself, whichever of the two that is
    opts.sound_file = opts.audio

    if opts.sound == "cleaned" and opts.audio and not opts.analyse:
        opts.sound_file = mvg_clean.cleaned_file(folder, opts.audio)

        if not opts.sound_file:
            opts.sound_file = opts.audio
            print("no cleaned sound of this song in %s: the video has its own (mvg_clean.py makes it)"
                  % os.path.join(folder, mvg_clean.FOLDER), file=sys.stderr)

    # What the spectrum shows, where that is a stem
    opts.spectrum_audio = ""

    if opts.spectrum_from != "mix" and (opts.spectrum or "visualizer" in opts.panels):
        opts.spectrum_audio = mvg_stems.stem_files(folder).get(opts.spectrum_from) or ""

        if not opts.spectrum_audio:
            print("no %s stem in %s: the spectrum shows the whole song"
                  % (opts.spectrum_from, os.path.join(folder, mvg_stems.FOLDER)), file=sys.stderr)

    # Mureka's moving cover, also for a folder fetched before it was saved
    if not opts.cover and not opts.still_cover:
        ensure_cover_video(folder, opts.song, not opts.refresh)

    opts.cover = opts.cover or cover_file(folder, opts.still_cover)

    if not opts.audio or not opts.cover:
        sys.exit("No audio or cover in %s" % folder)

    if opts.bpm is None:
        opts.bpm = song_bpm(opts.song)

    title, artist, avatar_remote = song_info(opts.song)
    opts.title = opts.title if opts.title is not None else title
    opts.artist = opts.artist if opts.artist is not None else artist
    opts.avatar = opts.avatar or own_avatar(artist) or ensure_avatar(folder, avatar_remote)
    opts.width, opts.height = (int(x) for x in opts.size.split("x"))
    cover_layout(opts)
    full_picture(opts)
    opts.background_video = False

    if opts.background:

        if not os.path.isfile(opts.background):
            sys.exit("No such file for the background: " + opts.background)

        opts.background_video = media_info(opts.background)[2]

    opts.lyric_size = opts.lyric_size or round(opts.height / 22)
    opts.output = opts.output or os.path.join(folder, "snapshot.png" if snap else slug(title) + ".mp4")

    return folder, title


def effects_of(opts):
    """The effects that are on, by name."""

    return [x for x in ("+".join(opts.fx), opts.glow and "glow", living_cfg(opts) and "living lights",
                           opts.spectrum and "+".join(opts.spectrum) + " spectrum", opts.rain > 0 and "rain",
                           opts.snow > 0 and "snow",
                           opts.lightning > 0 and "lightning") if x]


def frame_page(opts, folder, work, snap, total, length, procs, home=None, name="frame.html", said=""):
    """The page that draws the video's frames, written with all it shows
    prepared in the folder work. home, name: the folder and the name of the
    page, frame.html in work unless said; said: what the line about it
    calls it. Returns the page's path and how long the song fades out."""

    home = home or work
    rows, source = load_rows(opts, folder)

    # No timed line at all: an instrumental, drawn without the lyric drum,
    # by default with the record in its place
    if rows and opts.no_lyrics:
        print("lyrics from %s, %d lines, not shown (--no-lyrics)" % (source, len(rows)), file=sys.stderr)
    elif rows:
        print("lyrics from %s, %d lines" % (source, len(rows)), file=sys.stderr)
    else:
        print("no timed lyrics in %s: an instrumental, without the lyric drum" % source, file=sys.stderr)

    # The lines the drum shows: none with --no-lyrics, the song then drawn
    # as an instrumental is. The words under the title still know it has
    # lyrics
    shown = [] if opts.no_lyrics else rows

    # Lyrics shown are on the drum; --panel is what is there without them
    # (panels: all that is there instead of lyrics; panel: the drum, the
    # first of them or none)
    opts.panels = [] if shown else list(opts.panel)
    opts.panel = "drum" if shown else opts.panels[0] if opts.panels else "none"
    words = song_words(opts, folder, rows) if "words" in opts.panels else []

    with open(find_lyrics_js(opts.lyrics_js), encoding="utf-8") as fh:
        lyrics_js = fh.read()

    with open(os.path.join(HERE, "mvg_drum.html"), encoding="utf-8") as fh:
        template = fh.read()

    # Lines with a time after the song's end: one that starts there never
    # shows. Most often a slip: 0:28:00 is 28 minutes, where 0:28.00 is 28
    # seconds
    late = [r for r in rows if max(r["t"], r.get("e", 0)) > (total + 1) * 1000]

    if late:
        at = max(late[0]["t"], late[0].get("e", 0))
        print("lyrics: %d line%s a time after the song's end (%d:%02d), the first %d:%02d (%s). A time with two "
              "colons is hours:minutes:seconds: for 28 seconds write 0:28.00, not 0:28:00"
              % (len(late), " has" if len(late) == 1 else "s have", total // 60, total % 60, at // 60000,
                 at // 1000 % 60, late[0]["text"][:40]), file=sys.stderr)

    # Fade in when the render starts at the song's start, out when it ends at
    # the song's end, so a test stretch from 0 shows the opening as it will be
    fade_in = opts.fade_in if opts.start <= 0 else 0
    fade_out = opts.fade_out if opts.start + length >= total - 0.05 else 0

    # The intro card ends 1.5 s before the first line shown, none if that
    # leaves less than 2 s
    intro = 0.0

    # When the opening is over, for what waits for it: the card gone, or
    # without one the fade in from black. Of the whole song, whichever part
    # of it is rendered
    card = 0.0 if opts.no_intro else min(opts.intro_length, shown[0]["t"] / 1000 - 1.5) if shown \
        else opts.intro_length
    opts.opening = card if card >= 2 else max(0.0, opts.fade_in)

    if not opts.no_intro and opts.start <= 0:
        intro = min(opts.intro_length, shown[0]["t"] / 1000 - 1.5) if shown else opts.intro_length

        if intro < 2:
            print("no intro: the first line is sung at %.1f s" % (shown[0]["t"] / 1000), file=sys.stderr)
            intro = 0.0

    opts.intro_colours = intro_look(opts, intro)

    print("preparing %sbackground%s" % (said, " and audio analysis" if effects_of(opts) else ""), file=sys.stderr)
    bg, bg_intro, pcm = prepare(opts, work)

    # (for what is said of the render: whether the page hears the song, and
    # the lines it shows)
    opts.heard, opts.shown = bool(pcm), shown
    loop = None

    if opts.cover_video:
        loop = prepare_shot(opts, work, total) if snap else prepare_loop(opts, work, total)

    # A still cover is cut to its shape by the page, from the middle; a part
    # of one's choosing is cut here
    still = opts.cover

    if opts.cover_part and not opts.cover_video:
        still = os.path.join(work, "cover.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", opts.cover, "-vf", opts.cover_crop.rstrip(","),
                        "-frames:v", "1", still], check=True)

    # A background video of its own, unless one still frame of it is shown
    back = None

    if opts.background_video and opts.still_background is None:
        back = prepare_backdrop(opts, work, total, snap)

    url = page_url

    # A cover video starts on its first pictures
    first = "/000000.jpg"

    cfg = {
        "width": opts.width, "height": opts.height, "fps": opts.fps, "start": opts.start,
        "end": opts.start + length, "total": total, "fadeIn": fade_in, "fadeOut": fade_out,
        "intro": intro, "introText": opts.intro or "",
        "title": opts.title, "artist": opts.artist,
        "bg": back["dir"] + first if back else loop["bg"] + first if loop and loop["bg"] else url(bg),
        "bgIntro": (back["intro"] + first if back and back["intro"]
                    else loop["bgIntro"] + first if loop and loop["bgIntro"] else url(bg_intro)),
        "cover": loop["cover"] + first if loop else url(still), "loop": loop, "bgLoop": back,
        "avatar": url(opts.avatar), "pcm": url(pcm),
        "pcmSpectrum": url(pcm + ".stem") if pcm and opts.spectrum_audio else "",
        "glowFrom": "stem-" + opts.glow_from if opts.glow_from != "mix" else "",
        "stem": opts.stem if opts.analyse else "",
        "rows": shown, "panel": opts.panel, "panels": opts.panels, "vinylRpm": max(1.0, min(120.0, opts.vinyl_rpm)),
        "barsWidth": max(0.2, min(3.0, opts.bars_width)), "barsHeight": max(0.2, min(3.0, opts.bars_height)),
        "barsMirror": [max(0.0, min(1.0, opts.bars_mirror)), max(0.05, min(1.5, opts.bars_mirror_length)),
                       max(0.0, min(1.0, opts.bars_mirror_fade)), max(-70.0, min(70.0, opts.bars_mirror_tilt))],
        "barsShadow": [max(0.0, min(1.0, opts.bars_shadow)), max(0.0, min(60.0, opts.bars_shadow_blur)),
                       max(-200.0, min(200.0, opts.bars_shadow_x)), max(-200.0, min(200.0, opts.bars_shadow_y))],
        "specCustom": [opts.spectrum_color_1, opts.spectrum_color_2 or opts.spectrum_color_1]
        if opts.spectrum_color == "custom" else None,
        "barsOver": opts.bars_layer == "over", "barsX": max(-2000.0, min(2000.0, opts.bars_x)), "barsY": max(-2000.0, min(2000.0, opts.bars_y)),
        "vizWidth": max(0.2, min(3.0, opts.viz_width)), "vizHeight": max(0.2, min(3.0, opts.viz_height)),
        "vizX": max(-2.0, min(2.0, opts.viz_x)), "vizY": max(-2.0, min(2.0, opts.viz_y)),
        "vizColors": [opts.viz_color_1, opts.viz_color_2], "vizOpacity": max(0.0, min(1.0, opts.viz_opacity)),
        "vizBar": max(0.1, min(1.0, opts.viz_bar)), "vizStyle": opts.viz_style,
        "vinylWarp": max(0.0, min(1.0, opts.vinyl_warp)), "vinylSize": max(0.3, min(3.0, opts.vinyl_size)),
        "vinylX": max(-2.0, min(2.0, opts.vinyl_x)), "vinylY": max(-2.0, min(2.0, opts.vinyl_y)), "words": words,
        "wordsEvery": max(1.0, opts.words_every), "notesTravel": max(1.0, min(30.0, opts.notes_travel)),
        "notesWave": max(0.0, min(1.0, opts.notes_wave)), "notesOpacity": max(0.0, min(1.0, opts.notes_opacity)),
        "notesPop": max(0.0, min(1.0, opts.notes_pop)), "notesEarly": max(0.0, min(5.0, opts.notes_early)),
        "notesDepth": max(0.0, min(2.0, opts.notes_depth)),
        "notesDepthStart": max(0.0, min(2.0, opts.notes_depth_start)),
        "notesDepthMiddle": max(0.0, min(2.0, opts.notes_depth_middle)),
        "notesRhythm": not opts.notes_no_rhythm, "beatsOn": opts.beats and "notes" not in opts.panels,
        "beats": beats_cfg(opts),
        "snareShort": max(0.0, min(1.0, opts.beats_snare_short)),
        "bpm": opts.bpm, "lyricSize": opts.lyric_size, "drum": opts.drum, "ahead": opts.ahead,
        "font": opts.font, "coverW": opts.cover_w, "coverH": opts.cover_h,
        "fx": opts.fx, "fxSpeed": opts.fx_speed, "bokehSpeed": max(0.1, min(3.0, opts.bokeh_speed)),
        "glow": opts.glow, "pulse": pulsing(opts),
        "pulseSize": max(0.0, min(10.0, opts.pulse_size)), "pulseOn": opts.pulse_on,
        "pulseSense": max(0.0, min(1.0, opts.pulse_sensitivity)),
        "pulseSmooth": max(0.0, min(1.0, opts.glow_smooth if opts.pulse_smooth is None else opts.pulse_smooth)),
        "glowSmooth": opts.glow_smooth, "glowOpacity": max(0.0, min(3.0, opts.glow_opacity)),
        "glowSize": max(0.2, min(4.0, opts.glow_size)), "glowColor": opts.glow_color,
        "glowColors": opts.glow_colors, "glowTurn": opts.glow_turn % 360,
        "glowMore": [c for c in (opts.glow_color_2, opts.glow_color_3, opts.glow_color_4) if c],
        "glowReact": max(0.0, min(1.0, opts.glow_react)), "living": living_cfg(opts),
        "full": opts.full_picture,
        "titleFor": None if opts.title_for is None or (opts.full_picture and opts.title_stays)
        else max(0.0, opts.title_for),
        "camera": camera_cfg(opts) or (CAMERA_STILL if getattr(opts, "camera_turns", None) else None),
        "cameraTurns": getattr(opts, "camera_turns", None) or [], "parts": getattr(opts, "parts", None), "carvings": carvings_cfg(opts), "echoes": echoes_cfg(opts),
        "wake": wake_cfg(opts), "strands": strands_cfg(opts), "layers": layers_cfg(opts),
        "litMask": light_mask(opts), "litAdd": light_added(opts),
        "litReach": max(0.0, min(1.0, opts.living_lights_reach)),
        "pictureSize": picture_sizes(opts),
        "spores": {"count": max(10, min(1500, opts.spores_count)), "size": max(0.2, min(6.0, opts.spores_size)),
                   "opacity": max(0.0, min(1.0, opts.spores_opacity)), "life": max(1.0, min(30.0, opts.spores_life)),
                   "rise": max(0.0, min(4.0, opts.spores_rise)), "drift": max(0.0, min(4.0, opts.spores_drift)),
                   "push": max(0.0, min(4.0, opts.spores_push)), "on": opts.spores_on or list(LIVING_PLACES),
                   "blur": spores_blur(opts)},
        "fog": dict(fog_path(opts, "fog_"), **fog_look(opts, "fog_"), on=opts.fog_on or list(LIVING_PLACES),
                    mask=painted_bits(opts.fog_mask, "--fog-mask", opts),
                    cover=fog_path(opts, "fog_cover_"), coverLook=fog_look(opts, "fog_cover_")),
        "stars": {"count": max(10, min(3000, opts.stars_count)), "size": max(0.2, min(6.0, opts.stars_size)),
                  "speed": max(0.1, min(3.0, opts.stars_speed)),
                  "sizeRandom": max(0.0, min(1.0, opts.stars_size_random)),
                  "opacity": max(0.0, min(1.0, opts.stars_opacity)), "trail": max(0.0, min(30.0, opts.stars_trail)),
                  "trailFade": max(0.0, min(1.0, opts.stars_trail_fade)),
                  "x": max(-2.0, min(2.0, opts.stars_x)), "y": max(-2.0, min(2.0, opts.stars_y)),
                  "spread": max(0.2, min(4.0, opts.stars_spread)), "spreadY": max(0.1, min(3.0, opts.stars_spread_y)),
                  "hole": max(0.0, min(1.5, opts.stars_hole)), "arc": max(10.0, min(360.0, opts.stars_arc)),
                  "direction": opts.stars_direction % 360,
                  "react": max(0.0, min(1.0, opts.stars_react)),
                  "shapes": opts.stars_shape or ["streak"], "colors": [opts.stars_color_1, opts.stars_color_2],
                  "mix": max(0.0, min(1.0, opts.stars_color_mix)),
                  "colorRandom": max(0.0, min(1.0, opts.stars_color_random))},
        "spectrum": opts.spectrum, "smooth": opts.smooth, "gain": opts.gain, "fxOverText": opts.fx_over_text,
        "fxOverSpectrum": max(0.0, min(1.0, opts.fx_over_spectrum)),
        "bands": opts.bands or (64 if opts.spectrum == ["wave"] else 48), "floorDb": -70, "sampleRate": SAMPLE_RATE,
        "fitMin": max(0.3, min(1.0, opts.fit_min)), "channels": opts.channels,
        "ringMirror": opts.ring_mirror, "specOpacity": opts.spectrum_opacity,
        "ringFrom": opts.ring_from, "ringOffset": max(0, opts.ring_offset), "ringDepth": opts.ring_depth,
        "ringLength": max(5, opts.ring_length), "ringShadow": max(0.0, min(1.0, opts.ring_shadow)),
        "ringRest": max(0.0, opts.ring_rest),
        "palette": palette(opts.cover, opts.cover_crop), "edge": edge_colours(opts.cover, opts.cover_crop),
        "specColor": opts.spectrum_color,
        "waveOpacity": opts.spectrum_opacity if opts.wave_opacity is None else opts.wave_opacity,
        "waveHeight": max(20.0, opts.wave_height), "waveBlur": max(0.0, min(60.0, opts.wave_blur)),
        "waveProgressBlur": None if opts.wave_progress_blur is None else max(0.0, min(60.0, opts.wave_progress_blur)),
        "waveProgress": max(0.0, min(1.0, opts.wave_progress)),
        "avatarMirror": opts.avatar_mirror,
        "boxes": [dict(b, color=list(colour(b["color"]) or (0, 0, 0))) for b in all_boxes(opts)],
        "weather": weather_cfg(opts),
        "vignette": {"amount": min(1.0, opts.vignette), "size": max(0.0, min(1.0, opts.vignette_size)),
                     "soft": max(0.0, min(1.0, opts.vignette_soft)), "round": max(0.0, min(1.0, opts.vignette_round)),
                     "color": list(opts.vignette_color or (0, 0, 0)),
                     "layer": opts.vignette_layer} if opts.vignette > 0 else None,
        "titleLook": text_look(opts, "title"), "artistLook": text_look(opts, "artist"),
        "titleScale": max(0.3, min(3.0, opts.title_scale)), "artistScale": max(0.3, min(3.0, opts.artist_scale)),
        "titleX": max(-2000.0, min(2000.0, opts.title_x)), "titleY": max(-2000.0, min(2000.0, opts.title_y)),
        "lyricsX": max(-2000.0, min(2000.0, opts.lyrics_x)), "lyricsY": max(-2000.0, min(2000.0, opts.lyrics_y)),
        "lyricsScale": max(0.3, min(3.0, opts.lyrics_scale)), "lyricsWidth": max(0.3, min(3.0, opts.lyrics_width)),
        "artistX": max(-2000.0, min(2000.0, opts.artist_x)), "artistY": max(-2000.0, min(2000.0, opts.artist_y)),
        "coverRight": max(-2.0, min(2.0, opts.cover_right)), "coverDown": max(-2.0, min(2.0, opts.cover_down)),
        "coverShadow": {"darkness": max(0.0, min(1.0, opts.cover_shadow)),
                        "size": max(0.0, opts.cover_shadow_size), "y": opts.cover_shadow_y},
        "bgOpacity": max(0.0, min(1.0, opts.background_opacity)), "bgColor": opts.background_color or [0, 0, 0],
        "waveColor": opts.wave_color, "waveColor2": opts.wave_color_2, "waveFillColor": opts.wave_fill_color,
        "waveFillOpacity": None if opts.wave_fill_opacity is None else max(0.0, min(1.0, opts.wave_fill_opacity)),
        "waveProgressColor": opts.wave_progress_color,
        "waveHead": {"width": 0.0 if opts.no_wave_head else max(0.0, opts.wave_head_width),
                     "opacity": None if opts.wave_head_opacity is None else max(0.0, min(1.0, opts.wave_head_opacity)),
                     "height": None if opts.wave_head_height is None else max(0.0, opts.wave_head_height),
                     "color": opts.wave_head_color},
        "time": opts.time, "timeX": opts.time_x, "timeY": opts.time_y,
        "stamps": {part: {"position": getattr(opts, part + "_position") or opts.time_position,
                          "align": getattr(opts, part + "_align"),
                          "x": getattr(opts, part + "_x"), "y": getattr(opts, part + "_y"),
                          "size": getattr(opts, part + "_size") or opts.time_size}
                   for part, _, _ in STAMPS},
    }
    page = os.path.join(home, name)

    with open(page, "w", encoding="utf-8") as fh:
        fh.write(page_html(template, lyrics_js, cfg))

    # The music's notes: kept from before, else found now (--analyse: found
    # anew, and nothing else done). The page is written again with them
    # (the beats also where the cover pulses on the kicks found, or the
    # picture's own lights follow a drum)
    kicked = pulsing(opts) and opts.pulse_on == "kicks"
    followed = [] if opts.analyse else stems_followed(opts)

    # How loud the stems something follows are, each all through the song
    if followed:
        tracks = {stem: stem_track(opts, folder, stem) for stem in followed}
        cfg["stemLoud"] = {stem: track["loud"] for stem, track in tracks.items() if track}

        with open(page, "w", encoding="utf-8") as fh:
            fh.write(page_html(template, lyrics_js, cfg))

    if opts.analyse or "notes" in opts.panels or opts.beats or kicked or living_beats(opts) or struck_on_beats(opts) \
            or art_beats(opts):
        track = None if opts.analyse else load_analysis(folder, opts.audio)

        # A live view's page is not one Chromium can open as a file: the
        # music is gone through in a run of its own, which keeps what it
        # finds for this one
        if not track and opts.live:
            analyse_apart(opts)
            track = load_analysis(folder, opts.audio)

        track = track or analyse(opts, work, page, procs, folder)

        if opts.analyse:
            return page, fade_out

        cfg["track"] = heard_track(opts, folder, track) or {"notes": [], "beats": [], "tune": []}

        with open(page, "w", encoding="utf-8") as fh:
            fh.write(page_html(template, lyrics_js, cfg))

    return page, fade_out


def main(argv=None):
    """Command line entry point."""

    opts = build_parser().parse_args(argv)

    # Only the song's folder, nothing rendered
    if opts.fetch_only:
        sys.path.insert(0, HERE)
        import mvg_song

        show_folder(mvg_song.fetch(opts.source, keep=not opts.refresh))
        return

    # A snapshot is one frame of the whole song's video
    snap = opts.snapshot is not None

    if snap or opts.live:
        opts.start, opts.duration = 0, 0

    # Codec and encoder: the GPU's when it works, else the CPU's; a codec this
    # ffmpeg cannot encode falls back to H.264
    opts.encoder = "cpu" if opts.encoder == "x264" else opts.encoder
    opts.bits = opts.bits or CODECS[opts.codec]["bits"]

    if opts.codec == "h264":
        opts.bits = 8

    # Nothing is encoded for a snapshot or a live view, so no encoder is
    # tried out
    if snap or opts.live:
        opts.encoder = "cpu"
    elif opts.encoder in ("auto", "vaapi") and vaapi_works(opts.vaapi_device, opts.codec, opts.bits):
        opts.encoder = "vaapi"
    elif opts.encoder == "vaapi" and opts.bits == 10 and vaapi_works(opts.vaapi_device, opts.codec, 8):
        print("the GPU does not encode 10 bit %s, using 8 bit" % opts.codec, file=sys.stderr)
        opts.encoder, opts.bits = "vaapi", 8
    elif opts.encoder == "vaapi":
        sys.exit("the GPU cannot encode %s here (VAAPI test encode failed)" % opts.codec)
    elif cpu_encoder_works(opts.codec):
        opts.encoder = "cpu"
    else:
        print("no %s encoder in this ffmpeg, using h264" % opts.codec, file=sys.stderr)
        opts.codec, opts.bits = "h264", 8
        opts.encoder = "vaapi" if vaapi_works(opts.vaapi_device, "h264", 8) else "cpu"

    # (as they were said, for the scenes' looks to be laid over)
    opts.said = argparse.Namespace(**vars(opts))
    folder, title = song_settings(opts, snap)
    codec = CODECS[opts.codec]
    opts.crf = codec["crf"][opts.quality] if opts.crf is None else opts.crf
    opts.qp = codec["qp"][opts.quality] if opts.qp is None else opts.qp
    opts.preset = opts.preset or codec["preset"][opts.quality]

    effects = effects_of(opts)
    print("song %s by %s, tempo %s, effects: %s" % (title, opts.artist or "?", opts.bpm or "none",
                                                     ", ".join(effects) or "none"), file=sys.stderr)

    total = probe_duration(opts.audio)
    length = min(opts.duration or total, total - opts.start)

    frames = int(length * opts.fps + 0.5)
    # Each worker is a Chromium (a few threads) plus an encoder; parts of
    # at least 4 s so the warm-up does not outweigh the work
    # A worker is worth starting for a second of video or more: what it
    # runs before its first frame is not painted on canvases, so it costs
    # little
    jobs = opts.jobs or default_jobs(opts.width, opts.height, opts.encoder == "vaapi")
    jobs = max(1, min(jobs, frames // opts.fps or 1))
    procs = []

    if opts.live:
        # A live view's folder is kept for the page: whoever asked for it
        # removes it
        global LIVE_ROOTS
        LIVE_ROOTS = []
        work = os.path.abspath(opts.live)
        os.makedirs(work, exist_ok=True)
        atexit.register(stop_all, procs)
    else:
        work = tempfile.mkdtemp(prefix="mvg-drum-")

        # Cleaned up however the program ends, Ctrl+C included: a cover
        # video's pictures alone can be hundreds of MB
        atexit.register(cleanup, work, procs)

    scenes = [] if opts.analyse else scene_marks(opts, folder, total)

    if scenes:
        page, fade_out = scenes_page(opts, folder, work, snap, total, length, procs, scenes)
    else:
        page, fade_out = frame_page(opts, folder, work, snap, total, length, procs)

    # Only the music gone through
    if opts.analyse:
        return

    if opts.live:

        # What lets another page drive it (mvg_live.js), last in it
        with open(os.path.join(HERE, "mvg_live.js"), encoding="utf-8") as fh:
            driven = "<script>\n%s</script>\n" % fh.read()

        with open(page, encoding="utf-8") as fh:
            head, end, tail = fh.read().rpartition("</body>")

        with open(page, "w", encoding="utf-8") as fh:
            fh.write(head + driven + end + tail)

        with open(os.path.join(work, "live.json"), "w", encoding="utf-8") as fh:
            json.dump({"roots": LIVE_ROOTS, "fps": opts.fps, "frames": frames, "width": opts.width,
                       "height": opts.height}, fh)

        print("wrote %s for a live view" % page, file=sys.stderr)
        return

    if snap:
        at = max(0, min(frames - 1, int(opts.snapshot * opts.fps + 0.5)))
        snapshot(opts, work, page, at, procs)
        print("wrote %s, the frame at %s" % (opts.output, Progress.clock(at / opts.fps)), file=sys.stderr)
        return

    # Contiguous stretches, one per worker
    cuts = [round(frames * k / jobs) for k in range(jobs + 1)]
    # H.264 and HEVC parts as MPEG-TS: the encoder's parameter sets travel in
    # the stream at each part's start. In MP4 parts they sit only in each
    # file's header, and joining keeps the first one only: a later part whose
    # sets differ (the GPU's HEVC encoder) then decodes as garbage
    ext = "mp4" if opts.codec == "av1" else "ts"
    parts = [os.path.join(work, "part-%02d.%s" % (k, ext)) for k in range(jobs)]
    progress = Progress(frames, opts.fps)
    lock = threading.Lock()
    done = [0]

    def tick():
        with lock:
            done[0] += 1
            progress.update(done[0])

    # Frames of a part that is rendered again are not done after all
    def untick(count):
        with lock:
            done[0] -= count

    # A line of its own while the progress line is being rewritten
    def say(text):
        with lock:
            sys.stderr.write(("\n" if progress.tty else "") + text + "\n")
            sys.stderr.flush()

    ctx = {"opts": opts, "work": work, "folder": folder, "page": page, "parts": parts,
           "chrome": find_chrome(opts.chrome), "tick": tick, "untick": untick, "say": say, "errors": [],
           "stop": threading.Event(),
           "info": None, "info_ready": threading.Event(), "procs": procs, "spent": []}
    threads = [threading.Thread(target=render_part, args=(k, cuts[k], cuts[k + 1], ctx), daemon=True)
               for k in range(jobs)]

    # Until the first worker has its page ready nothing else is said
    print("starting %d Chromium worker%s" % (jobs, "s" if jobs > 1 else ""), file=sys.stderr)
    busy = Busy(say, shm_wanted(jobs, opts.width, opts.height))

    for t in threads:
        t.start()

    try:
        ctx["info_ready"].wait()
        info = ctx["info"]

        if info:

            if opts.heard and info["samples"] <= 0:
                print("warning: the page could not read the audio, effects stay still", file=sys.stderr)

            enc = "%s %d bit, %s" % (opts.codec, opts.bits, ("GPU qp %d" % opts.qp) if opts.encoder == "vaapi" else
                                     ("%s crf %d preset %s" % (CODECS[opts.codec]["cpu"], opts.crf, opts.preset)))
            # With gpu: what of the drawing the GPU really does, after its name
            on_gpu = info.get("gpu")
            drawn = info["renderer"]

            if on_gpu:
                drawn += " [%s]" % ", ".join("%s %s" % (name, "GPU" if on_gpu[name] else "software")
                                             for name in ("compositing", "canvas", "raster"))

            print("%d lyric rows, %d drum steps, %d frames (%s of video), %d worker%s, drawing: %s, "
                  "quality %s (frames %s, %s)" % (
                      len(opts.shown), info["steps"], frames, Progress.clock(length), jobs, "s" if jobs > 1 else "",
                      drawn, opts.quality, "png" if opts.frame == "png" else "jpeg %d" % opts.frame, enc),
                  file=sys.stderr)

            # The other way to the GPU may do what this one does not, and
            # Chromium's own complaints say why this one did not
            if on_gpu and not on_gpu["compositing"]:
                print("warning: --gpu is set, but Chromium still puts the page together in software, so frames "
                      "come no faster. The other way to the GPU may do it: --gpu-api %s"
                      % ("vulkan" if opts.gpu_api == "gl" else "gl"), file=sys.stderr)

                for said in info.get("gpu_said") or []:
                    print("  Chromium: " + said, file=sys.stderr)

        for t in threads:

            while t.is_alive():
                t.join(0.5)
    except KeyboardInterrupt:

        # Not an error to report. The workers' Chromium and ffmpeg go at
        # once, so a worker in the middle of a long step ends with them
        # instead of finishing it first
        ctx["stop"].set()

        for proc in list(procs):

            if proc.poll() is None:
                proc.kill()

        for t in threads:
            t.join(5)

        raise

    if ctx["errors"]:

        if sys.stderr.isatty():
            sys.stderr.write("\n")

        print("\n".join("error: " + e for e in ctx["errors"]), file=sys.stderr)
        shutil.rmtree(work, ignore_errors=True)
        sys.exit(1)

    progress.end()
    print(spent_line(ctx["spent"]), file=sys.stderr)
    kept = busy.line()

    if kept:
        print(kept, file=sys.stderr)

    print("joining %d part%s and adding the song" % (jobs, "s" if jobs > 1 else ""), file=sys.stderr)
    listing = os.path.join(work, "parts.txt")

    with open(listing, "w") as fh:
        fh.write("".join("file '%s'\n" % pth for pth in parts))

    # Stopped while joining, ffmpeg closes a file that ends early: gone, so
    # it is not taken for the finished video
    try:
        res = subprocess.run(mux_cmd(opts, listing, length, fade_out))
    except KeyboardInterrupt:

        if os.path.exists(opts.output):
            os.remove(opts.output)

        raise

    shutil.rmtree(work, ignore_errors=True)

    if res.returncode != 0:
        sys.exit("ffmpeg failed joining the parts")

    print("wrote " + opts.output, file=sys.stderr)


if __name__ == "__main__":

    # Ctrl+C: a short note instead of a traceback. The programs started from
    # here get the same signal from the terminal, and what is left of them
    # and the temporary files go on the way out
    # kill (SIGTERM) ends it the same way: a program that started this one
    # stops it so, and Ctrl+C may be switched off for a background process
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
        sys.exit(130)
    except urllib.error.URLError as err:

        # No network, or Mureka not answering: said in a line
        sys.exit("No answer from the network: %s" % (err.reason if hasattr(err, "reason") else err))
