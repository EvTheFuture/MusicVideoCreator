#!/usr/bin/env python3
"""
Fallback lyric video renderer, no browser needed.

Turns a Mureka song (audio + cover + timed lyrics) into a lyric video:
blurred cover as background, the sharp cover on top, an audio visualizer
along the bottom and karaoke style lyrics rendered by libass.

Only the Python standard library, ffmpeg and ffprobe are needed, so it runs
the same on Alpine (musl) and Ubuntu (glibc).

Lyrics input can be:
  - the Mureka web song JSON ("lyrics": [{rows: [{start, end, text}]}])
  - the Mureka API result ("lyrics_sections": [{lines: [{words: [...]}]}])
  - a plain .lrc file
"""

import argparse
import atexit
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

import mvg_version

# Fallback time per sung sound when a line has no end time
UNIT_MS = 350

# A gap between two lines at least this long counts as an instrumental break
BREAK_MS = 8000

# How early a line fades in before it is sung
LEAD_MS = 250

# Pattern for one LRC time tag, [mm:ss.xx]
LRC_TAG = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def units(text):
    """Rough count of sung sounds in a line, vowel groups or letters / 2."""

    s = text.lower()
    groups = re.findall(r"[aeiouyåäöàâéèêëîïôûüæø]+", s)

    if groups:
        return len(groups)

    return max(1, len(re.sub(r"\s+", "", s)) // 2)


def to_ms(lines):
    """Convert seconds to milliseconds when times are far too small for ms."""

    if lines and lines[-1]["t"] < 600:

        for ln in lines:
            ln["t"] *= 1000

            if ln.get("e") is not None:
                ln["e"] *= 1000

            for w in ln.get("words") or []:
                w["t"] *= 1000
                w["e"] *= 1000

    return lines


def first_num(obj, keys):
    """The first numeric value among the given keys, or None."""

    for k in keys:
        v = obj.get(k)

        if isinstance(v, (int, float)) and v >= 0:
            return float(v)

    return None


def parse_web(segments):
    """Mureka web shape: segments with rows of {start, end, text}."""

    out = []

    for n, seg in enumerate(segments):

        for r in seg.get("rows") or []:
            text = (r.get("text") or "").strip()
            t = first_num(r, ["start_ms", "start", "begin", "time"])

            if not text or t is None:
                continue

            out.append({"t": t, "e": first_num(r, ["end_ms", "end", "stop"]),
                        "text": text, "sec": n})

    return to_ms(sorted(out, key=lambda x: x["t"]))


def parse_api(sections):
    """Mureka API shape: sections with lines with word level timing in ms."""

    out = []

    for n, sec in enumerate(sections):

        for ln in sec.get("lines") or []:
            text = (ln.get("text") or "").strip()

            if not text or ln.get("start") is None:
                continue

            words = []

            for w in ln.get("words") or []:

                if w.get("start") is None or w.get("end") is None:
                    continue

                words.append({"t": float(w["start"]), "e": float(w["end"]),
                              "text": w.get("text", "")})

            out.append({"t": float(ln["start"]), "e": ln.get("end"),
                        "text": text, "sec": n, "words": words or None})

    return to_ms(sorted(out, key=lambda x: x["t"]))


def parse_lrc(path):
    """Plain LRC: one or more [mm:ss.xx] tags in front of each line."""

    out = []

    with open(path, encoding="utf-8") as fh:

        for raw in fh:
            tags = LRC_TAG.findall(raw)
            text = LRC_TAG.sub("", raw).strip()

            if not tags or not text:
                continue

            for mm, ss in tags:
                out.append({"t": (int(mm) * 60 + float(ss)) * 1000, "e": None,
                            "text": text, "sec": 0})

    return sorted(out, key=lambda x: x["t"])


def load_lyrics(path):
    """Read any of the supported lyric files into a list of timed lines."""

    if path.lower().endswith(".lrc"):
        return parse_lrc(path)

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    # The song may be wrapped in {"song": {...}} or {"data": {...}}, while
    # the detail API keeps the lyrics beside "song", not inside it
    for key in ("data", "song"):

        if isinstance(data, dict) and isinstance(data.get(key), dict):

            if data.get("lyrics") or data.get("lyrics_sections"):
                break

            data = data[key]

    if isinstance(data, dict) and data.get("lyrics_sections"):
        return parse_api(data["lyrics_sections"])

    if isinstance(data, dict) and isinstance(data.get("lyrics"), list):
        return parse_web(data["lyrics"])

    if isinstance(data, list):
        return parse_web(data)

    sys.exit("No timed lyrics found in " + path)


def fill_ends(lines, duration_ms):
    """Give every line a sensible end time."""

    for i, ln in enumerate(lines):
        nxt = lines[i + 1]["t"] if i + 1 < len(lines) else duration_ms
        e = ln.get("e")

        if e is not None and ln["t"] < e <= nxt + 500 and e - ln["t"] < 15000:
            continue

        guess = ln["t"] + units(ln["text"]) * UNIT_MS
        ln["e"] = min(nxt - 50, guess) if nxt - ln["t"] < BREAK_MS else guess

    return lines


def ass_time(ms):
    """Milliseconds to the ASS h:mm:ss.cc format."""

    cs = int(round(max(0, ms) / 10))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)

    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def ass_escape(text):
    """Keep lyric text from being read as ASS override tags."""

    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def karaoke(ln):
    """The line with \\kf tags so libass sweeps the colour as it is sung."""

    start = ln["t"]
    total = max(10, ln["e"] - start)
    parts = []

    # Word timing from the API when there is some
    if ln.get("words"):
        cur = start

        for w in ln["words"]:
            gap = max(0, w["t"] - cur)

            if gap >= 10:
                parts.append("{\\k%d}" % (gap // 10))

            dur = max(1, int((w["e"] - w["t"]) // 10))
            parts.append("{\\kf%d}%s" % (dur, ass_escape(w["text"])))
            cur = w["e"]

        return "".join(parts)

    # Otherwise spread the line's time over its words by their length
    words = ln["text"].split(" ")
    weights = [max(1, units(w)) for w in words]
    scale = total / 10 / sum(weights)

    for i, w in enumerate(words):
        sep = " " if i < len(words) - 1 else ""
        parts.append("{\\kf%d}%s%s" % (max(1, round(weights[i] * scale)),
                                       ass_escape(w), sep))

    return "".join(parts)


def write_ass(lines, path, width, height, font, title, artist):
    """Write the subtitle script with the current and the coming line."""

    big = int(height * 0.065)
    small = int(height * 0.042)
    head = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: %d" % width,
        "PlayResY: %d" % height,
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        # Sung part gold, unsung part white
        "Style: Cur,%s,%d,&H0040D0FF,&H00FFFFFF,&H00101010,&H80000000,"
        "1,0,0,0,100,100,0,0,1,%d,2,2,80,80,%d,1"
        % (font, big, max(2, big // 16), int(height * 0.20)),
        "Style: Next,%s,%d,&H60FFFFFF,&H60FFFFFF,&H00101010,&H80000000,"
        "0,0,0,0,100,100,0,0,1,%d,1,2,80,80,%d,1"
        % (font, small, max(1, small // 18), int(height * 0.13)),
        "Style: Title,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,"
        "1,0,0,0,100,100,0,0,1,3,2,2,80,80,%d,1"
        % (font, int(height * 0.08), int(height * 0.30)),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text",
    ]
    ev = []

    # Title card until shortly before the first line
    first = lines[0]["t"] if lines else 6000
    card_end = max(3000, min(first - 500, 8000))

    if title:
        sub = "\\N{\\fs%d\\b0}%s" % (small, ass_escape(artist)) if artist else ""
        ev.append("Dialogue: 0,%s,%s,Title,,0,0,0,,{\\fad(600,600)}%s%s"
                  % (ass_time(0), ass_time(card_end), ass_escape(title), sub))

    for i, ln in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        show = ln["t"] - LEAD_MS
        prev = lines[i - 1] if i > 0 else None

        # After a break the line appears a little earlier, as the next line
        if prev is None or ln["t"] - prev["e"] > BREAK_MS:
            ev.append("Dialogue: 0,%s,%s,Next,,0,0,0,,{\\fad(400,0)}%s"
                      % (ass_time(ln["t"] - 3000), ass_time(show),
                         ass_escape(ln["text"])))

        end = ln["e"] + 300

        # Keep the line up until the next one starts when they are close
        if nxt and nxt["t"] - ln["e"] < 1500:
            end = nxt["t"] - LEAD_MS

        ev.append("Dialogue: 1,%s,%s,Cur,,0,0,0,,{\\fad(150,200)}%s"
                  % (ass_time(show), ass_time(end), karaoke(ln)))

        # The coming line, shown while this one is sung
        if nxt and nxt["t"] - ln["e"] <= BREAK_MS:
            ev.append("Dialogue: 0,%s,%s,Next,,0,0,0,,%s"
                      % (ass_time(show), ass_time(nxt["t"] - LEAD_MS),
                         ass_escape(nxt["text"])))

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(head + ev) + "\n")


def write_srt(lines, path):
    """Plain SRT of the lines, to upload to YouTube as captions."""

    def ts(ms):
        h, ms = divmod(int(ms), 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return "%02d:%02d:%02d,%03d" % (h, m, s, ms)

    with open(path, "w", encoding="utf-8") as fh:

        for i, ln in enumerate(lines, 1):
            fh.write("%d\n%s --> %s\n%s\n\n" % (i, ts(ln["t"]), ts(ln["e"]), ln["text"]))


def probe_duration(audio):
    """Length of the audio in milliseconds."""

    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                   "format=duration", "-of", "csv=p=0", audio])

    return float(out.strip()) * 1000


def visualizer(kind, width, height, fps):
    """The ffmpeg filter that draws the audio along the bottom."""

    h = int(height * 0.16)

    if kind == "wave":
        return ("showwaves=s=%dx%d:mode=cline:rate=%d:colors=white@0.8"
                % (width, h, fps))

    if kind == "cqt":
        return ("showcqt=s=%dx%d:r=%d:bar_v=8:sono_h=0:axis=0:count=1"
                % (width, h, fps))

    return ("showfreqs=s=%dx%d:r=%d:mode=bar:ascale=log:fscale=log:"
            "win_size=4096:averaging=2:colors=white" % (width, h, fps))


def render(args):
    """Build the filter graph and run ffmpeg."""

    width, height = (int(x) for x in args.size.split("x"))
    duration = probe_duration(args.audio)
    lines = fill_ends(load_lyrics(args.lyrics), duration)

    if not lines:
        sys.exit("The lyrics have no timed lines")

    base = os.path.splitext(args.output)[0]
    write_srt(lines, base + ".srt")

    work = tempfile.mkdtemp(prefix="mvg-")

    # Removed however the program ends, Ctrl+C included
    atexit.register(shutil.rmtree, work, True)
    ass = os.path.join(work, "lyrics.ass")
    write_ass(lines, ass, width, height, args.font, args.title, args.artist)

    if args.keep_ass:
        shutil.copy(ass, base + ".ass")

    cover = int(height * 0.42)
    viz = visualizer(args.viz, width, height, args.fps)

    # ass= needs ':' and '\' escaped inside the filter graph
    ass_arg = ass.replace("\\", "/").replace(":", "\\:")

    graph = ";".join([
        "[1:v]split=2[c1][c2]",
        "[c1]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
        "boxblur=40:2,eq=brightness=-0.22:saturation=1.2,setsar=1[bg]"
        % (width, height, width, height),
        "[c2]scale=%d:%d,setsar=1[fg]" % (cover, cover),
        "[0:a]%s,format=rgba,colorchannelmixer=aa=0.55[vz]" % viz,
        "[bg][fg]overlay=(W-w)/2:H*0.07[t1]",
        "[t1][vz]overlay=0:H-h:shortest=1[t2]",
        "[t2]ass=%s,format=yuv420p[v]" % ass_arg,
    ])
    cmd = [
        "ffmpeg", "-hide_banner", "-y",
        "-i", args.audio,
        "-loop", "1", "-framerate", str(args.fps), "-i", args.cover,
        "-filter_complex", graph,
        "-map", "[v]", "-map", "0:a",
        "-t", "%.3f" % (duration / 1000),
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
        "-pix_fmt", "yuv420p", "-r", str(args.fps), "-g", str(args.fps * 2),
        "-c:a", "aac", "-b:a", "320k",
        "-movflags", "+faststart",
        args.output,
    ]

    if args.dry_run:
        print(" ".join("'%s'" % c if " " in c or ";" in c else c for c in cmd))
        return

    subprocess.run(cmd, check=True)
    shutil.rmtree(work, ignore_errors=True)


def main():
    """Command line entry point."""

    p = argparse.ArgumentParser(description="Mureka song to lyric video")
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("--audio", required=True, help="mp3, wav or flac from Mureka")
    p.add_argument("--lyrics", required=True, help="song JSON or .lrc")
    p.add_argument("--cover", required=True, help="cover image")
    p.add_argument("-o", "--output", default="video.mp4")
    p.add_argument("--title", default="")
    p.add_argument("--artist", default="")
    p.add_argument("--size", default="1920x1080")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--viz", choices=["bars", "wave", "cqt"], default="bars")
    p.add_argument("--font", default="Noto Sans")
    p.add_argument("--preset", default="veryfast")
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--keep-ass", action="store_true", help="keep the .ass file")
    p.add_argument("--dry-run", action="store_true", help="print the ffmpeg command")
    render(p.parse_args())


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
