#!/usr/bin/env python3
"""
Clean up a song's sound with EasyAudio (https://github.com/lichess12345/EasyAudio):
the metallic shimmer, harsh tones and holes that AI made and strongly
compressed music has. The song's own audio stays as it is; what comes out is
kept beside it, in cleaned/, and a video has it where that is chosen
(mvg_drum.py --sound cleaned, or in the GUI).

  mvg_clean.py --presets                       what there is to choose from
  mvg_clean.py songs/12345-my-song             clean a song's sound
  mvg_clean.py songs/12345-my-song --preset "AI Vocal Shimmer" --amount 0.6
  mvg_clean.py --use /opt/easyaudio/easyaudio-cli       where it is, from now on

EasyAudio itself is a plugin for music programs. The command used here,
easyaudio-cli, is its processing alone; extra/easyaudio-cli.patch adds it to
EasyAudio's source. It is looked for on the PATH, or where
~/.config/mvg/clean.json says: {"command": "/opt/easyaudio/easyaudio-cli"}

All that is timed to the song (the lyrics, the beats, the stems) stays as it
is: the cleaned sound is as long as the song and in time with it.
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import mvg_stems
import mvg_version

COMMAND = "easyaudio-cli"
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "mvg", "clean.json")

# Where a song's cleaned sound is, in its folder: the sound itself, what was
# taken from the song, to hear what that is, and how it was made
FOLDER = "cleaned"
CLEANED = "cleaned.flac"
REMOVED = "removed.flac"
ABOUT = "cleaned.json"

# A light touch, for a whole song: EasyAudio's own default takes most of
# what is above 15 kHz away
PRESET = "Full Mix Gentle"

Failed = mvg_stems.Failed


def find_command():
    """Where easyaudio-cli is, or "" where it is not."""

    try:

        with open(CONFIG, encoding="utf-8") as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        kept = {}

    given = str(kept.get("command") or "") if isinstance(kept, dict) else ""

    return shutil.which(os.path.expanduser(given or COMMAND)) or ""


def use_command(path):
    """Keep where easyaudio-cli is; "" for on the PATH."""

    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    part = CONFIG + ".part"

    with open(part, "w", encoding="utf-8") as fh:
        json.dump({"command": path}, fh, indent=1)
        fh.write("\n")

    os.replace(part, CONFIG)


def presets(command):
    """The names of its presets, [] where it does not tell."""

    if not command:
        return []

    try:
        text = subprocess.run([command, "--list-presets"], capture_output=True, text=True, errors="replace",
                              timeout=20, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []

    # (a number, a tab and the name on each line)
    return [line.split("\t", 1)[1].strip() for line in text.splitlines() if "\t" in line]


def about_cleaned(folder):
    """How a song's cleaned sound was made: {} without one."""

    try:

        with open(os.path.join(folder, FOLDER, ABOUT), encoding="utf-8") as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        return {}

    return kept if isinstance(kept, dict) else {}


def cleaned_file(folder, audio, name=CLEANED):
    """A song's cleaned sound, or what was taken from it (REMOVED); "" where
    there is none, or one made from another sound than the song has now."""

    import mvg_drum

    path = os.path.join(folder, FOLDER, name)

    if not audio or not os.path.isfile(path) or about_cleaned(folder).get("audio") != mvg_drum.audio_key(audio):
        return ""

    return path


def ffmpeg(*args):
    """Run ffmpeg quietly, over what is there."""

    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, stdin=subprocess.DEVNULL)


def clean(folder, preset, amount, said):
    """Clean a song's sound with a preset. amount: how much of the
    difference it makes is taken, 0 - 1."""

    import mvg_drum

    command = find_command()

    if not command:
        raise Failed("easyaudio-cli is not installed here (see extra/ and https://github.com/lichess12345/EasyAudio)")

    names = presets(command)
    known = next((name for name in names if name.lower() == preset.lower()), "")

    if not known:
        raise Failed("easyaudio-cli has no preset %s: %s" % (preset, ", ".join(names) or "it names none"))

    audio = mvg_drum.first_file(folder, "audio")

    if not audio:
        raise Failed("no audio in %s" % folder)

    place = os.path.join(folder, FOLDER)
    os.makedirs(place, exist_ok=True)

    # In the song's folder, as the files are large and /tmp may be memory
    work = tempfile.mkdtemp(prefix=".work-", dir=place)

    try:
        said.part(0.0, 0.08, "reading the song")
        song = os.path.join(work, "song.wav")
        made = os.path.join(work, "made.wav")
        ffmpeg("-i", audio, "-vn", "-ac", "2", "-c:a", "pcm_f32le", song)
        said.part(0.08, 0.72, "cleaning the sound")
        mvg_stems.run_program([command, "--preset", known, "--bits", "32", song, made], said)
        said.part(0.72, 0.84, "checking it")

        if abs(mvg_drum.probe_duration(made) - mvg_drum.probe_duration(song)) > 0.01:
            raise Failed("what easyaudio-cli made is not as long as the song")

        # As much of it as wanted: the two are in time to the sample, so
        # they can be mixed. As loud as the song, for the two to compare:
        # the few peaks over full scale, which a compressed song has when it
        # is played as well, are cut off here as they are there
        mix = "[0:a]volume=%.4f[a];[1:a]volume=%.4f[b];[a][b]amix=inputs=2:normalize=0" % (1 - amount, amount)
        _, level = mvg_stems.loudness([song, made], mix)
        _, before = mvg_stems.loudness([song])
        said.at(0.6)

        if abs(level - before) > 12:
            raise Failed("what easyaudio-cli made is nothing like the song: %+.0f dB" % (level - before))

        said.part(0.84, 1.0, "keeping it")
        inputs = ["-i", song, "-i", made, "-filter_complex"]
        ffmpeg(*inputs, mix, "-c:a", "flac", "-sample_fmt", "s32",
               "-bits_per_raw_sample", "24", os.path.join(work, CLEANED))
        said.at(0.6)
        ffmpeg(*inputs, "[0:a]volume=%.4f[a];[1:a]volume=%.4f[b];[a][b]amix=inputs=2:normalize=0" % (amount, -amount),
               "-c:a", "flac", "-sample_fmt", "s16", os.path.join(work, REMOVED))
        _, taken = mvg_stems.loudness([os.path.join(work, REMOVED)])

        # (what it is made of last: without that there is none)
        about = {"audio": mvg_drum.audio_key(audio), "preset": known, "amount": round(amount, 3),
                 "removed": round(max(-99.0, taken - before), 1)}

        if os.path.exists(os.path.join(place, ABOUT)):
            os.unlink(os.path.join(place, ABOUT))

        for name in (CLEANED, REMOVED):
            os.replace(os.path.join(work, name), os.path.join(place, name))

        with open(os.path.join(work, ABOUT), "w", encoding="utf-8") as fh:
            json.dump(about, fh, indent=1)
            fh.write("\n")

        os.replace(os.path.join(work, ABOUT), os.path.join(place, ABOUT))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    return about


def part_of_one(text):
    """A number from 0 to 1 on the command line."""

    value = float(text)

    if not 0 < value <= 1:
        raise argparse.ArgumentTypeError("over 0, up to 1")

    return value


def build_parser():
    """The command line."""

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version="%(prog)s " + mvg_version.VERSION)
    p.add_argument("folder", nargs="?", help="the song's folder, as mvg_song.py made it")
    p.add_argument("--preset", default=PRESET, help="the preset it is cleaned with (default: %s)" % PRESET)
    p.add_argument("--amount", type=part_of_one, default=1.0,
                   help="how much of what the preset does is taken, up to 1 (default: 1, all)")
    p.add_argument("--presets", action="store_true", help="list the presets and end")
    p.add_argument("--use", metavar="COMMAND", help="where easyaudio-cli is, kept from now on; '' for on the PATH")

    return p


def main(argv=None):
    """Command line entry point."""

    opts = build_parser().parse_args(argv)

    if opts.use is not None:

        if opts.use and not shutil.which(os.path.expanduser(opts.use)):
            sys.exit("%s is not a program" % opts.use)

        use_command(opts.use)
        print("kept in %s" % CONFIG)

        if not opts.folder:
            return 0

    if opts.presets or not opts.folder:
        command = find_command()

        if not command:
            sys.exit("easyaudio-cli is not installed here (see extra/ and https://github.com/lichess12345/EasyAudio)")

        print("\n".join(presets(command)))

        return 0

    signal.signal(signal.SIGTERM, mvg_stems.stopped)
    said = mvg_stems.Said()

    try:
        os.nice(10)
    except (AttributeError, OSError):
        pass

    try:
        began = time.time()
        about = clean(opts.folder, opts.preset, opts.amount, said)
        said.at(1.0)
        said.say("cleaned with %s in %d:%02d" % ((about["preset"],) + divmod(int(time.time() - began), 60)))
    except Failed as err:
        said.say(str(err))

        return 1
    except subprocess.CalledProcessError as err:
        said.say("%s failed" % os.path.basename(err.cmd[0]))

        return 1
    except KeyboardInterrupt:
        mvg_stems.stopped()

    return 0


if __name__ == "__main__":
    sys.exit(main())
