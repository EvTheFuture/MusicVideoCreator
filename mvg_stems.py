#!/usr/bin/env python3
"""
Split a song into its stems (drums, bass, vocals, guitar, piano and all
the rest) with a stem separator installed on this computer, and keep them
in the song's folder, in stems/, for a video's effects to go by.

  mvg_stems.py --programs                 what there is here to do it with
  mvg_stems.py songs/12345-my-song        split a song
  mvg_stems.py songs/12345-my-song --with demucs-rs-cpu --model htdemucs_6s
  mvg_stems.py --use demucs-rs-cpu --model htdemucs_6s     from now on

The program and the model used where none is said are kept in
~/.config/mvg/stems.json, which the GUI sets too:

  {"program": "auto", "model": "htdemucs_6s",
   "commands": {"demucs-rs": "/opt/demucs/bin/demucs"},
   "own": "my-separator {in} {out} {model}"}

commands: where a program is when it is not on the PATH or has another
name. own: any other separator, for the program own: {in} is the song as a
WAV file, {out} the folder its files are to go to, {model} the model. The
files it writes are known by their names, one with drums in it is the
drums. It is set in the file or with --own, not in the GUI.

The song is given to the program as a WAV file made by ffmpeg, so that the
stems are in time with the song: programs that read m4a or mp3 themselves
may keep the few hundredths of a second of silence such files begin with.

Stems made elsewhere can be put in stems/ by hand, named for what they are.
"""

import argparse
import json
import os
import re
import select
import shlex
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time

import mvg_version

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "mvg", "stems.json")

# The stems there can be, as the programs call them
STEMS = ("drums", "bass", "vocals", "guitar", "piano", "other")

# Where a song's stems are, in its folder, and what is known of them
FOLDER = "stems"
ABOUT = "stems.json"
SOUNDS = (".flac", ".wav", ".ogg", ".opus", ".mp3", ".m4a", ".aiff", ".aif")

# The programs known, in the order they are looked for when the program is
# auto. Those that count on the processor come first: a graphics card whose
# driver counts wrong gives noise in place of stems, and does so without a
# word (see loud_as_noise). commands: what it may be called; python: whether
# it is a script of Python's, which tells the two programs called demucs
# from each other; args: what it is started with; models: those it has, the
# usual one first
DEMUCS = ("htdemucs_6s", "htdemucs", "htdemucs_ft")
PROGRAMS = {
    "demucs-rs-cpu": {
        "name": "demucs-rs (processor)", "commands": ("demucs-cpu",), "python": False,
        "args": ("{in}", "-m", "{model}", "-o", "{out}"), "models": DEMUCS,
        "about": "https://github.com/nikhilunni/demucs-rs built with --features cpu"},
    "demucs": {
        "name": "Demucs (Python)", "commands": ("demucs",), "python": True,
        "args": ("-n", "{model}", "-o", "{out}", "{in}"), "models": DEMUCS,
        "about": "https://pypi.org/project/demucs/"},
    "audio-separator": {
        "name": "audio-separator (Python)", "commands": ("audio-separator",), "python": True,
        "args": ("{in}", "--model_filename", "{model}", "--output_dir", "{out}", "--output_format", "WAV"),
        "models": ("htdemucs_6s.yaml", "htdemucs.yaml", "htdemucs_ft.yaml"),
        "about": "https://pypi.org/project/audio-separator/"},
    "demucs-rs": {
        "name": "demucs-rs (graphics card)", "commands": ("demucs",), "python": False,
        "args": ("{in}", "-m", "{model}", "-o", "{out}"), "models": DEMUCS,
        "about": "https://github.com/nikhilunni/demucs-rs"},
    "own": {
        "name": "A command of your own", "commands": (), "python": None, "args": (), "models": (),
        "about": "own in ~/.config/mvg/stems.json"},
}


class Failed(Exception):
    """Something the user is told in a line."""


def read_config():
    """What is kept of which program to use."""

    try:

        with open(CONFIG, encoding="utf-8") as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        kept = {}

    kept = kept if isinstance(kept, dict) else {}
    commands = kept.get("commands") if isinstance(kept.get("commands"), dict) else {}

    return {"program": kept.get("program") if kept.get("program") in PROGRAMS else "auto",
            "model": str(kept.get("model") or ""), "own": str(kept.get("own") or ""),
            "commands": {k: str(v) for k, v in commands.items() if k in PROGRAMS and v}}


def write_config(kept):
    """Keep which program to use."""

    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    part = CONFIG + ".part"

    with open(part, "w", encoding="utf-8") as fh:
        json.dump(kept, fh, indent=1)
        fh.write("\n")

    os.replace(part, CONFIG)


def is_python(path):
    """Whether a command is a script run by Python, by its first line."""

    try:

        with open(path, "rb") as fh:
            first = fh.readline(200)
    except OSError:
        return False

    return first.startswith(b"#!") and b"python" in first


def find_program(key, config):
    """Where a program is on this computer, or "" where it is not."""

    if key == "own":
        words = shlex.split(config["own"]) if config["own"] else []

        return (shutil.which(words[0]) or "") if words else ""

    given = config["commands"].get(key)

    if given:
        return shutil.which(os.path.expanduser(given)) or ""

    for name in PROGRAMS[key]["commands"]:

        # Every place on the PATH, as both programs called demucs may be there
        for place in os.environ.get("PATH", "").split(os.pathsep):
            path = os.path.join(place or ".", name)

            if os.path.isfile(path) and os.access(path, os.X_OK) and is_python(path) == PROGRAMS[key]["python"]:
                return path

    return ""


def programs(config=None):
    """All the programs, each with where it is, and which one is used."""

    config = config or read_config()
    out = [{"key": key, "name": known["name"], "path": find_program(key, config), "models": list(known["models"]),
            "about": known["about"]} for key, known in PROGRAMS.items()]
    first = next((one["key"] for one in out if one["path"] and one["key"] != "own"), "")

    return {"programs": out, "program": config["program"], "model": config["model"], "auto": first}


def choose(program, model, config):
    """The program and the model to split with: (key, path, model)."""

    key = program or config["program"]

    if key == "auto":
        key = programs(config)["auto"]

        if not key:
            raise Failed("no stem separator found here: install demucs-rs (%s) or Demucs (%s)"
                         % (PROGRAMS["demucs-rs"]["about"], PROGRAMS["demucs"]["about"]))

    path = find_program(key, config)

    if not path:
        raise Failed("%s is not installed here%s" % (PROGRAMS[key]["name"], "" if key != "own" else
                                                     ": give its command with --own"))

    # A model kept or given for another program than this: the usual one,
    # by the same name where this one has it
    models = PROGRAMS[key]["models"]
    wanted = model or config["model"]

    if models and wanted not in models:
        alike = [m for m in models if m.split(".")[0] == wanted.split(".")[0]]

        if model and not alike:
            raise Failed("%s has no model %s: %s" % (PROGRAMS[key]["name"], model, ", ".join(models)))

        wanted = (alike or models)[0]

    return key, path, wanted


def stem_of(name):
    """Which stem a file is by its name, or "". The name a program gives
    may have the song's in it as well, so the last one named counts."""

    base, ext = os.path.splitext(os.path.basename(name).lower())

    if ext not in SOUNDS:
        return ""

    found = []

    for stem in STEMS:
        word = stem + "?" if stem in ("drums", "vocals") else stem
        found += [(m.start(), stem) for m in re.finditer(r"(?<![a-z])%s(?![a-z])" % word, base)]

    return max(found)[1] if found else ""


def stem_files(folder):
    """A song's stems: the path of each there is, by its name. Of several
    files of one stem the newest."""

    place = os.path.join(folder, FOLDER)

    try:
        names = sorted(os.listdir(place))
    except OSError:
        return {}

    found = {}

    for name in names:
        stem = stem_of(name)
        path = os.path.join(place, name)

        if stem and not name.startswith(".") and os.path.isfile(path):

            if stem not in found or os.path.getmtime(path) >= os.path.getmtime(found[stem]):
                found[stem] = path

    return {stem: found[stem] for stem in STEMS if stem in found}


def stems_about(folder):
    """What is known of a song's stems: by which program and model, and how
    loud each is against the song, in dB."""

    try:

        with open(os.path.join(folder, FOLDER, ABOUT), encoding="utf-8") as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        return {}

    return kept if isinstance(kept, dict) else {}


class Said:
    """The progress: one bar for all of the work, each part of it a stretch
    of the bar. A line that updates on a terminal, elsewhere a new line for
    each percent, which the GUI reads."""

    def __init__(self):
        """Start at nothing."""

        self.tty = sys.stderr.isatty()
        self.last = None
        self.span = (0.0, 1.0)
        self.label = ""
        self.began = time.time()

    def part(self, start, end, label):
        """What is done now, from where to where on the bar."""

        self.span = (start, end)
        self.label = label
        self.began = time.time()
        self.at(0.0)

    def at(self, done, more=""):
        """How far this part is, 0 - 1, and how long it has to go once that
        can be told."""

        done = max(0.0, min(1.0, done))
        gone = time.time() - self.began
        left = gone / done - gone if done >= 0.04 and gone > 3 else 0
        pct = int(100 * (self.span[0] + (self.span[1] - self.span[0]) * done))
        text = self.label + (", " + more if more else "")

        if left >= 1:
            text += ", about %d:%02d left" % divmod(int(left + 0.5), 60)

        line = "[%s] %3d%%  %s" % ("#" * (pct // 4) + "-" * (25 - pct // 4), pct, text)

        # (the time left alone is no news more often than each second)
        if line == self.last:
            return

        self.last = line
        sys.stderr.write(("\r" + line + "\x1b[K") if self.tty else line + "\n")
        sys.stderr.flush()

    def say(self, text):
        """A line of its own, which stays."""

        sys.stderr.write(("\r\x1b[K" if self.tty else "") + text + "\n")
        sys.stderr.flush()


def progress_in(line):
    """How far a program says it is, 0 - 1, or None: the steps its bar
    counts ("] 35/72") or a percentage."""

    m = re.search(r"\]\s*(\d+)/(\d+)(?![\d.])", line)

    if m and int(m.group(2)):
        return min(1.0, int(m.group(1)) / int(m.group(2)))

    m = re.search(r"(\d{1,3}(?:\.\d+)?)\s?%", line)

    return min(1.0, float(m.group(1)) / 100) if m else None


def fetching(line):
    """Whether a program's line is about its model being fetched, not about
    the song: sizes on both sides of a slash, or it says so."""

    return bool(re.search(r"\d\s?[kKMG]i?B?\s?/\s?[\d.]+\s?[kKMG]", line)) or "ownloading" in line


# The program under way, for a stop to reach
RUNNING = []


def run_program(cmd, said):
    """Run the separator, with its progress told. It is given a terminal of
    its own to write to, as the programs show no progress to anything else;
    where there is none to be had (no pty) it is run without. Returns what
    it said last."""

    env = dict(os.environ, TERM="xterm", COLUMNS="160", LINES="24", PYTHONUNBUFFERED="1")

    try:
        import fcntl
        import pty
        import termios

        mine, its = pty.openpty()
        fcntl.ioctl(its, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 160, 0, 0))
    except (ImportError, OSError):
        mine, its = os.pipe()

    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=its, stderr=its, env=env,
                                start_new_session=True)
    except OSError as err:
        os.close(mine)
        raise Failed("%s does not start: %s" % (cmd[0], err.strerror)) from err
    finally:
        os.close(its)

    RUNNING.append(proc)
    lines = []
    buf = b""
    reached = 0.0
    round_no = 1

    while True:

        # It may have left something running that holds the terminal
        if not select.select([mine], [], [], 0.5)[0]:

            if proc.poll() is not None:
                break

            continue

        try:
            chunk = os.read(mine, 4096)
        except OSError:
            break

        if not chunk:
            break

        parts = re.split(rb"[\r\n]|\x1b\[\d*[AG]", buf + chunk)
        buf = parts.pop()

        # (a bar is drawn in place: what is not ended yet counts as well,
        # where it is whole)
        for raw in parts + ([buf] if b"\x1b[K" in buf or b"%|" in buf else []):
            line = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw.decode("utf-8", "replace")).strip()

            if not line:
                continue

            done = progress_in(line)

            if fetching(line):
                said.at(0.0, "fetching its model" + (" %d%%" % (100 * done) if done is not None else ""))
            elif done is not None:

                # Some go through the song once for each stem
                if done < 0.1 and reached > 0.9:
                    round_no += 1
                    said.began = time.time()

                reached = done
                said.at(done, "round %d" % round_no if round_no > 1 else "")
            elif not lines or lines[-1] != line:
                lines.append(line)

    os.close(mine)
    code = proc.wait()
    RUNNING.remove(proc)

    if code:

        for line in lines[-12:]:
            said.say("  " + line[:300])

        raise Failed("%s stopped with an error (%s)" % (os.path.basename(cmd[0]), code))

    return lines


def loudness(inputs, graph=""):
    """How loud a sound is: (its peak, its mean) in dB. inputs: the files,
    graph: a filter that makes one of several."""

    cmd = ["ffmpeg", "-hide_banner", "-nostats"]

    for path in inputs:
        cmd += ["-i", path]

    stats = "astats=measure_perchannel=none:measure_overall=Peak_level+RMS_level"
    cmd += ["-filter_complex", graph + "," + stats] if graph else ["-af", stats]
    text = subprocess.run(cmd + ["-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    out = []

    for what in ("Peak", "RMS"):
        found = re.findall(what + r" level dB: (\S+)", text)

        try:
            out.append(max(-120.0, float(found[-1])))
        except (IndexError, ValueError):
            out.append(-120.0)

    # (a sound that is not a number anywhere is no sound)
    return (float("inf") if value != value else value for value in out)


def loud_as_noise(song, files, levels, song_level):
    """Whether what a program made is noise in place of stems, which a
    graphics card that counts wrong gives with no error: a stem far over
    full scale, or stems that together are nothing like the song, so what is
    left when the song is taken from their sum is louder than the song."""

    if any(peak > 12 for peak, _ in levels.values()):
        return True

    if len(files) < 4:
        return False

    names = list(files)
    graph = "".join("[%d:a]" % (i + 1) for i in range(len(names)))
    graph += "amix=inputs=%d:normalize=0[sum];[0:a]volume=-1[not];[sum][not]amix=inputs=2:normalize=0" % len(names)
    _, left = loudness([song] + [files[name] for name in names], graph)

    return left > song_level + 6


def split(folder, key, path, model, config, said):
    """Split a song: its stems' files by their names, and what is known of
    them kept beside them."""

    import mvg_drum

    audio = mvg_drum.first_file(folder, "audio")

    if not audio:
        raise Failed("no audio in %s" % folder)

    place = os.path.join(folder, FOLDER)
    os.makedirs(place, exist_ok=True)

    # In the song's folder, as the files are large and /tmp may be memory
    work = tempfile.mkdtemp(prefix=".work-", dir=place)

    try:
        said.part(0.0, 0.02, "reading the song")
        song = os.path.join(work, "song.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", audio, "-vn", "-ac", "2", "-ar", "44100",
                        "-c:a", "pcm_s16le", song], check=True)
        made = os.path.join(work, "out")
        os.makedirs(made)

        fill = {"{in}": song, "{out}": made, "{model}": model}
        words = shlex.split(config["own"])[1:] if key == "own" else PROGRAMS[key]["args"]
        cmd = [path] + [re.sub(r"\{(in|out|model)\}", lambda m: fill[m.group(0)], word) for word in words]
        said.part(0.02, 0.78, "splitting the song with %s" % (PROGRAMS[key]["name"] if key != "own" else
                                                              os.path.basename(path)))
        run_program(cmd, said)
        files = {}

        for home, _, names in os.walk(made):

            for name in names:

                if stem_of(name):
                    files[stem_of(name)] = os.path.join(home, name)

        if not files:
            raise Failed("%s ended without an error, but wrote no stems" % os.path.basename(path))

        said.part(0.78, 0.82, "checking the stems")
        _, song_level = loudness([song])
        levels = {}

        for n, (stem, file) in enumerate(files.items()):
            levels[stem] = tuple(loudness([file]))
            said.at((n + 1) / (len(files) + 1))

        if loud_as_noise(song, files, levels, song_level):
            raise Failed("what %s made is noise, not stems%s" % (
                PROGRAMS[key]["name"], ": the graphics card or its driver counts wrong here, so use a program that "
                "counts on the processor" if key == "demucs-rs" else ""))

        # Those of the last time go only now that there are new ones
        before = [name for name in stems_about(folder).get("files") or [] if os.path.basename(name) == name]
        said.part(0.82, 0.85, "keeping the stems")
        kept = []

        for n, (stem, file) in enumerate(files.items()):
            part = os.path.join(work, stem + ".flac")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", file, "-ac", "2", "-ar", "44100",
                            "-sample_fmt", "s16", "-c:a", "flac", part], check=True)
            os.replace(part, os.path.join(place, stem + ".flac"))
            kept.append(stem + ".flac")
            said.at((n + 1) / len(files))

        for name in before:

            if name not in kept and stem_of(name) and os.path.exists(os.path.join(place, name)):
                os.unlink(os.path.join(place, name))

        about = {"audio": mvg_drum.audio_key(audio), "program": key, "model": model, "files": kept,
                 "levels": {stem: round(max(-99.0, rms - song_level), 1) for stem, (_, rms) in levels.items()}}

        with open(os.path.join(place, ABOUT), "w", encoding="utf-8") as fh:
            json.dump(about, fh, indent=1)
            fh.write("\n")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    return stem_files(folder)


def analyse_stems(folder, files, said):
    """Go through each stem for its notes and beats and how loud it is, all
    that a video's effects go by, so the first preview has not to wait for
    it. One that does not work out is found when it is needed."""

    said.part(0.85, 1.0, "listening to the stems")

    for n, stem in enumerate(files):
        proc = subprocess.Popen([sys.executable, os.path.join(HERE, "mvg_drum.py"), folder, "--analyse", "--stem",
                                 stem], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True)
        RUNNING.append(proc)
        lines = []

        for line in proc.stderr:
            done = progress_in(line)

            if line.startswith("[") and done is not None:
                said.at((n + done) / len(files), stem)
            else:
                lines.append(line.rstrip())

        code = proc.wait()
        RUNNING.remove(proc)

        if code:
            said.say("the %s could not be gone through: %s" % (stem, (lines or ["?"])[-1]))


def stopped(*_):
    """Asked to stop: the separator goes too, with all it has started."""

    for proc in RUNNING:

        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass

    raise SystemExit(130)


def build_parser():
    """The command line."""

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("folder", nargs="?", help="the song's folder, as mvg_song.py made it")
    p.add_argument("--with", dest="program", choices=["auto"] + list(PROGRAMS), metavar="PROGRAM",
                   help="what to split it with: auto (the first there is of those below) or %s"
                        % ", ".join(PROGRAMS))
    p.add_argument("--model", default="", help="the program's model: htdemucs_6s (drums, bass, vocals, guitar, "
                                               "piano, other), htdemucs or htdemucs_ft (no guitar and piano, the "
                                               "second one slower and better)")
    p.add_argument("--programs", action="store_true", help="list the programs and where they are, and end")
    p.add_argument("--use", choices=["auto"] + list(PROGRAMS), metavar="PROGRAM",
                   help="use this program from now on, with the --model given, and end")
    p.add_argument("--own", metavar="COMMAND", help="the command of the program own, kept from now on: "
                                                    "\"my-separator {in} {out} {model}\"")

    return p


def main(argv=None):
    """Command line entry point."""

    parser = build_parser()
    opts = parser.parse_args(argv)
    config = read_config()

    if opts.own is not None:
        config["own"] = opts.own

    if opts.use:
        config["program"] = opts.use
        config["model"] = opts.model or config["model"]

    if opts.use or opts.own is not None:
        write_config(config)
        print("kept in %s" % CONFIG)

        if not opts.folder:
            return 0

    if opts.programs or not opts.folder:
        found = programs(config)
        used = found["auto"] if found["program"] == "auto" else found["program"]

        for one in found["programs"]:
            print("%s %-16s %-34s %s" % ("*" if one["key"] == used else " ", one["key"], one["name"],
                                         one["path"] or "not here (%s)" % one["about"]))

        return 0

    signal.signal(signal.SIGTERM, stopped)
    said = Said()

    # It takes all the processor for minutes: after whatever else wants it
    try:
        os.nice(10)
    except (AttributeError, OSError):
        pass

    try:
        key, path, model = choose(opts.program, opts.model, config)
        began = time.time()
        files = split(opts.folder, key, path, model, config, said)
        analyse_stems(opts.folder, files, said)
        said.at(1.0)
        said.say("split into %s in %d:%02d" % ((", ".join(files),) + divmod(int(time.time() - began), 60)))
    except Failed as err:
        said.say(str(err))

        return 1
    except subprocess.CalledProcessError as err:
        said.say("%s failed" % os.path.basename(err.cmd[0]))

        return 1
    except KeyboardInterrupt:
        stopped()

    return 0


if __name__ == "__main__":
    sys.exit(main())
