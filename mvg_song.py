#!/usr/bin/env python3
"""
Fetch a Mureka song from its link: song.json (with timed lyrics), the audio,
the cover, the moving cover when the song has one (cover-mureka.mp4), the
creator's picture, an .lrc of the lyrics and lyrics.txt to edit (kept as it
is on later fetches), into one folder.

Works like MurekaPlayer's songFromLink: a share key is turned into the
numeric song id from the page's canonical link, then the song detail is read
from /api/pgc/song/detail. No login is needed for published songs.

Usage:
  mvg_song.py https://www.mureka.ai/song-detail/<share key> [-o dir]

The default folder is songs/<id>-<title>, e.g. songs/123456789012345-my-song.
A folder of the same song under an older name (songs/<id> or another title)
is renamed to it, so edited lyrics and renders follow along.
"""

import argparse
import glob
import json
import os
import re
import signal
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

import mvg_version

SITE = "https://www.mureka.ai"
FILES = "https://static-cos.mureka.ai/"
UA = "Mozilla/5.0 (X11; Linux x86_64) mvg/" + mvg_version.VERSION

# The moving cover Mureka made for the song, a looped video, is saved under
# this name; cover.* stays free for a picture or a video of one's own
MUREKA_VIDEO = "cover-mureka.mp4"

# Folder names are cut to this many characters after the id
NAME_MAX = 60


def status(text, end=False):
    """A progress line that updates in place on a terminal; elsewhere only
    the finished line (end) is printed, so logs stay short."""

    if sys.stderr.isatty():
        sys.stderr.write("\r" + text + "\x1b[K" + ("\n" if end else ""))
        sys.stderr.flush()
    elif end:
        print(text, file=sys.stderr)


def request(url):
    """A request with a browser like user agent, as Mureka's site expects."""

    return urllib.request.Request(url, headers={"User-Agent": UA, "Referer": SITE + "/"})


def get(url, binary=False):
    """GET a URL with a browser like user agent."""

    with urllib.request.urlopen(request(url), timeout=30) as res:
        data = res.read()

    return data if binary else data.decode("utf-8", "replace")


def song_key(link):
    """The share key or numeric id at the end of a song link."""

    m = re.search(r"song-detail/([A-Za-z0-9]+)", link)

    if m:
        return m.group(1)

    # A song folder (songs/<id> or songs/<id>-<title>) stands for its id
    m = re.fullmatch(r"(?:.*/)?(\d{6,})(?:-[^/]*)?/?", link.strip())

    return m.group(1) if m else link.strip()


def song_id(key):
    """The numeric song id, read from the page's canonical link if needed."""

    if re.fullmatch(r"\d+", key):
        return key

    status("looking up %s on Mureka" % key, True)
    html = get(SITE + "/song-detail/" + urllib.parse.quote(key))

    for pat in (r"<link[^>]*rel=[\"']canonical[\"'][^>]*>", r"<meta[^>]*og:url[^>]*>"):
        tag = re.search(pat, html, re.I)

        if tag:
            m = re.search(r"song-detail/(\d{6,})", tag.group(0))

            if m:
                return m.group(1)

    sys.exit("No song id found on the page of " + key)


def safe_name(title):
    """A title made safe as a file name: lower case letters and digits of any
    language joined by single hyphens, no spaces, quotes, slashes or other
    characters a shell or file system could trip on."""

    text = unicodedata.normalize("NFKC", title or "").lower()

    # Apostrophes vanish inside words (don't -> dont)
    text = re.sub(r"['\u2019`]", "", text)
    out = []

    # Letters, digits and combining marks (Thai vowels and tones) are kept,
    # anything else becomes a single hyphen
    for ch in text:
        out.append(ch if unicodedata.category(ch)[0] in "LMN" else "-")
    name = re.sub(r"-+", "-", "".join(out)).strip("-")

    if len(name) > NAME_MAX:
        cut = name[:NAME_MAX]
        name = cut.rsplit("-", 1)[0] if "-" in cut else cut

    return name


def song_dir(sid, title, root="songs"):
    """root/<id>-<safe title>. A folder of the song under an older name is
    renamed to it, so lyrics.txt and earlier renders are kept."""

    name = safe_name(title)
    target = os.path.join(root, sid + "-" + name if name else sid)

    if os.path.isdir(target):
        return target

    # Older folders of the same id: songs/<id> or songs/<id>-<old title>
    old = [d for d in [os.path.join(root, sid)] + sorted(glob.glob(os.path.join(root, sid + "-*")))
           if os.path.isdir(d) and d != target]

    if old:
        os.rename(old[0], target)
        print("renamed %s -> %s" % (old[0], target), file=sys.stderr)

    return target


def own_title(out, sid, root="songs"):
    """The name of its own a song fetched before was given (the front end's
    Rename), as its song.json notes it (renamed), else nothing. Looked for
    in out, or in the song's folder under root, whatever title that is
    named for."""

    places = [out] if out else [os.path.join(root, sid)] + sorted(glob.glob(os.path.join(root, sid + "-*")))

    for place in places:

        try:

            with open(os.path.join(place, "song.json"), encoding="utf-8") as fh:
                note = json.load(fh).get("renamed")
        except (OSError, ValueError, AttributeError):
            continue

        if isinstance(note, dict) and str(note.get("title") or "").strip():
            return str(note["title"]).strip()

    return ""


def full_url(path):
    """Paths on Mureka's file host become whole addresses."""

    if not path or re.match(r"https?://", path, re.I):
        return path or ""

    return FILES + path.lstrip("/")


def lrc_time(ms):
    """Milliseconds to [mm:ss.xx]."""

    cs = int(round(ms / 10))
    m, cs = divmod(cs, 6000)

    return "[%02d:%05.2f]" % (m, cs / 100)


def write_lrc(data, song, path):
    """Line timed LRC from the lyric segments, section tags as comments."""

    out = ["[ti:%s]" % song.get("title", ""), "[ar:%s]" % song.get("username", song.get("artist", ""))]

    for seg in data.get("lyrics") or song.get("lyrics") or []:

        if not isinstance(seg, dict):
            continue

        tag = seg.get("user_input_tag")

        if tag:
            out.append("")
            out.append("# " + tag)

        for row in seg.get("rows") or []:

            if isinstance(row.get("start"), (int, float)) and row.get("text"):
                out.append(lrc_time(row["start"]) + row["text"])

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


LYRICS_TXT_HEAD = """\
# Lyrics of %s, from Mureka. Edit freely: while this file is here,
# mvg_drum.py uses it instead of Mureka's lyrics (delete it to go back).
#
# One line per lyric line:   start - end  text
#   times as m:ss.cc (or plain seconds), the end may be left out: the drum
#   then ends the line from its syllables and the tempo
# [Section] on a line of its own starts a new section: the drum turns a
#   little further there and shows the break dots when there is time
# Lines starting with # are comments.
"""


def clock(ms):
    """Milliseconds to m:ss.cc."""

    cs = int(round(ms / 10))
    m, cs = divmod(cs, 6000)

    return "%d:%05.2f" % (m, cs / 100)


def song_segments(data):
    """The lyric segments of a song detail, wherever they sit."""

    song = data.get("song") if isinstance(data.get("song"), dict) else data
    segs = data.get("lyrics") if isinstance(data.get("lyrics"), list) else song.get("lyrics")

    return segs if isinstance(segs, list) else []


def write_lyrics_txt(data, path):
    """The song's timed lyrics as an editable text file."""

    song = data.get("song") if isinstance(data.get("song"), dict) else data
    segs = song_segments(data)
    starts = [r.get("start") for seg in segs if isinstance(seg, dict) for r in seg.get("rows") or []
              if isinstance(r, dict) and isinstance(r.get("start"), (int, float))]

    # Seconds when far too small to be ms, like the player
    scale = 1000 if starts and max(starts) < 600 else 1
    out = [LYRICS_TXT_HEAD % song.get("title", "the song")]

    for seg in segs:

        if not isinstance(seg, dict):
            continue

        tag = (seg.get("user_input_tag") or "").strip().strip("[]")
        out.append("[%s]" % (tag or "Section"))

        for r in seg.get("rows") or []:

            if not isinstance(r, dict) or not isinstance(r.get("start"), (int, float)) or not r.get("text"):
                continue

            t = r["start"] * scale
            e = r.get("end")
            span = clock(t) + (" - " + clock(e * scale) if isinstance(e, (int, float)) and e > r["start"] else "")
            out.append("%-20s %s" % (span, r["text"]))

        out.append("")

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))


def ext_of(url, default):
    """File extension from a URL path."""

    e = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()

    return e if e in (".mp3", ".wav", ".flac", ".m4a", ".jpg", ".jpeg", ".png", ".webp") else default


def megabytes(n):
    """Bytes as MB with one decimal, or kB below 1 MB."""

    return "%.1f MB" % (n / 1e6) if n >= 1e6 else "%d kB" % round(n / 1e3)


def save_file(url, path, keep):
    """Download url to path, kept as it is when keep and already there. The
    file comes in pieces with its progress on one line: the song and a
    moving cover are several MB and would otherwise look like a hang. It is
    written as .part first, so a download cut short is never taken for the
    file, and that .part is removed when it fails or is stopped."""

    name = os.path.basename(path)

    if keep and os.path.exists(path) and os.path.getsize(path) > 0:
        status("  %-20s already here" % name, True)
        return path

    t0 = time.time()
    done = 0

    try:

        with urllib.request.urlopen(request(url), timeout=30) as res, open(path + ".part", "wb") as fh:
            size = int(res.headers.get("Content-Length") or 0)

            while True:
                chunk = res.read(256 * 1024)

                if not chunk:
                    break

                fh.write(chunk)
                done += len(chunk)
                got = "%s of %s  %3d%%" % (megabytes(done), megabytes(size), done * 100 // size) if size else \
                    megabytes(done)
                status("  %-20s downloading %s" % (name, got))

        os.replace(path + ".part", path)
    except BaseException:

        if os.path.exists(path + ".part"):
            os.remove(path + ".part")

        status("  %-20s not downloaded" % name, True)
        raise

    status("  %-20s %s in %.1f s" % (name, megabytes(done), time.time() - t0), True)

    return path


def cover_video_path(data):
    """The moving cover of a song detail: Mureka's looped video, a path in its
    storage, kept in song_cover_task_used (MurekaPlayer reads it there too).
    Empty when the song has none."""

    song = data.get("song") if isinstance(data.get("song"), dict) else {}

    for node in (data, song):
        path = str(node.get("song_cover_task_used") or "")

        if re.search(r"\.(mp4|webm|mov)(\?|$)", path, re.I):
            return path

    return ""


def fetch_cover_video(data, out, keep=True):
    """Download the song's moving cover into out as MUREKA_VIDEO. Returns
    its path, or "" when the song has none or it could not be had."""

    path = cover_video_path(data)

    if not path:
        return ""

    try:
        return save_file(full_url(path), os.path.join(out, MUREKA_VIDEO), keep)
    except OSError as err:
        print("no moving cover: %s" % err, file=sys.stderr)

        return ""


def fetch(link, out=None, audio=True, keep=True, video=True, root="songs"):
    """Fetch a song into a folder: song.json, lyrics.lrc, lyrics.txt, cover.*,
    the moving cover when Mureka has one, avatar.* and audio.*. Returns the
    folder: out, or <root>/<id>-<title>. Files already there are kept when
    keep."""

    sid = song_id(song_key(link))
    status("reading song %s from Mureka" % sid, True)
    res = json.loads(get("%s/api/pgc/song/detail?time=%d&song_id=%s" % (SITE, int(time.time() * 1000), sid)))

    if res.get("code") != 0 or not isinstance(res.get("data"), dict):
        sys.exit("Mureka gave no song for %s: %s" % (sid, res.get("msg")))

    data = res["data"]
    song = data.get("song") if isinstance(data.get("song"), dict) else data

    # A name of one's own the song was given here stays through the fetch,
    # with the title Mureka has now noted beside it
    own = own_title(out, sid, root)

    if own:
        data["renamed"] = {"title": own, "from": song.get("title", "")}
        song["title"] = own

    out = out or song_dir(sid, song.get("title", ""), root)
    os.makedirs(out, exist_ok=True)
    print("%s: %s -> %s" % (sid, song.get("title", "?"), out), file=sys.stderr)

    with open(os.path.join(out, "song.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

    write_lrc(data, song, os.path.join(out, "lyrics.lrc"))

    # The editable lyrics, never written over once there
    txt = os.path.join(out, "lyrics.txt")

    if not os.path.exists(txt):
        write_lyrics_txt(data, txt)

    cover = full_url(song.get("cover", ""))

    if cover:
        save_file(cover, os.path.join(out, "cover" + ext_of(cover, ".jpg")), keep)

    # The creator's picture, the original rather than the resized webp
    user = data.get("user") if isinstance(data.get("user"), dict) else {}
    face = full_url((user.get("profile_image") or "").split("?", 1)[0])

    if face:

        try:
            save_file(face, os.path.join(out, "avatar" + ext_of(face, ".jpg")), keep)
        except OSError as err:
            print("no avatar: %s" % err, file=sys.stderr)

    mp3 = full_url(song.get("mp3_url", ""))

    if mp3 and audio:
        save_file(mp3, os.path.join(out, "audio" + ext_of(mp3, ".mp3")), keep)

    # The moving cover, when the song was made with one
    moving = fetch_cover_video(data, out, keep) if video else ""

    if video:
        print("moving cover: %s" % (os.path.basename(moving) if moving else "none on Mureka"), file=sys.stderr)

    return out


def main():
    """Command line entry point."""

    p = argparse.ArgumentParser(description="Fetch a Mureka song for mvg")
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("link", help="song-detail link, share key, numeric id or song folder")
    p.add_argument("-o", "--out", help="output folder, default songs/<id>-<title>")
    p.add_argument("--songs", default="songs", metavar="DIR",
                   help="the folder the song's own folder is made in (default songs)")
    p.add_argument("--no-audio", action="store_true")
    p.add_argument("--no-video", action="store_true", help="leave out the moving cover")
    p.add_argument("--refresh", action="store_true", help="download cover, video and audio again")
    args = p.parse_args()

    fetch(args.link, args.out, audio=not args.no_audio, keep=not args.refresh, video=not args.no_video,
          root=args.songs)


if __name__ == "__main__":

    # Ctrl+C: a short note instead of a traceback; a download cut short
    # leaves nothing behind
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
