#!/usr/bin/env python3
"""
What each part of a video costs to render on this machine: a short stretch
of the song is rendered as the arguments say, and then again with one
thing left out or changed at a time, each effect, each spectrum, the
frames' format, the number of workers. A table tells how long a frame
took each time, so that what holds a render up here is seen, not guessed:
the same effect can be next to free on one machine and half the time on
another.

  mvg_cost.py <the arguments of a render, as for mvg_drum.py>
  mvg_cost.py --cost-at 90 --cost-seconds 6 <the arguments of a render>

The arguments are those of the render in question (the GUI shows them as
its command). Where it writes to, and --start and --duration, are set
here. Nothing is kept of what is rendered.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

import mvg_drum

HERE = os.path.dirname(os.path.abspath(__file__))


def without(argv, parser, dests):
    """The arguments with every option for one of dests taken out, each
    with its value: given as --option=value, or as the argument after it."""

    by_flag = {flag: action for action in parser._actions for flag in action.option_strings}
    kept = []
    skip = 0

    for i, arg in enumerate(argv):

        if skip:
            skip -= 1
            continue

        action = by_flag.get(arg.split("=", 1)[0]) if arg.startswith("-") else None

        if not action or action.dest not in dests:
            kept.append(arg)
            continue

        # A value of its own after the option: always for an option that
        # needs one, and for one that may have one unless an option follows
        if "=" not in arg and action.nargs != 0:
            follows = i + 1 < len(argv) and not argv[i + 1].startswith("-")
            skip = 1 if action.nargs is None or (action.nargs == "?" and follows) else 0

    return kept


def variants(opts, workers):
    """What is tried: (what it is called, the options taken out, the
    arguments put in their place). Only what the render has."""

    tried = []

    for kind in opts.fx:
        rest = [k for k in opts.fx if k != kind]
        tried.append(("without the %s" % kind, {"fx"}, ["--fx=" + ",".join(rest)] if rest else []))

    if opts.glow:
        tried.append(("without the glow", {"glow"}, []))

    if opts.living_lights:
        tried.append(("without the living lights", {"living_lights"}, []))

    if "wave" in opts.spectrum and (opts.wave_blur > 0 or (opts.wave_progress_blur or 0) > 0):
        tried.append(("without the blur behind the wave", {"wave_blur", "wave_progress_blur"},
                      ["--wave-blur=0", "--wave-progress-blur=0"]))

    for style in opts.spectrum:
        rest = [k for k in opts.spectrum if k != style]
        tried.append(("without the %s spectrum" % style, {"spectrum"},
                      ["--spectrum=" + ",".join(rest)] if rest else []))

    if "ring" in opts.spectrum and opts.ring_shadow > 0:
        tried.append(("the ring without its shadow", {"ring_shadow"}, ["--ring-shadow=0"]))

    if opts.beats:
        tried.append(("without the beat lights", {"beats"}, []))

    if opts.time:
        tried.append(("without the time", {"time"}, []))

    if not opts.no_lyrics:
        tried.append(("without the lyrics", set(), ["--no-lyrics"]))

    if opts.quality == "max":
        tried.append(("frames as JPEG, not PNG (quality high)", {"quality"}, ["--quality=high"]))

    # What draws: the row says what Chromium drew with in the end, as it
    # falls back to software where it finds no GPU to use. Both ways to
    # the GPU, as they differ in what of the drawing ends up there
    for api, name in (("vulkan", "Vulkan"), ("gl", "OpenGL")):

        if not opts.gpu or opts.gpu_api != api:
            tried.append(("Chromium drawing on the GPU, %s" % name, {"gpu_api"}, ["--gpu", "--gpu-api=%s" % api]))

    # Workers: half of what the render has, half as many again, and as many
    # as the threads that may be used, to see which way the number should go
    cpus = int(mvg_drum.usable_cpus())

    for n in sorted({max(1, workers // 2), min(cpus, workers * 3 // 2), min(32, cpus)} - {workers}):
        tried.append(("with %d worker%s" % (n, "" if n == 1 else "s"), {"jobs"}, ["--jobs=%d" % n]))

    return tried


def render(name, argv, at, seconds, out):
    """One stretch rendered: (ms a frame took a worker, the workers, the
    threads kept busy as told, what went wrong). A render takes its time
    and its row only comes when it is done: on a terminal, what is being
    rendered and how far it is shows in the row's place meanwhile."""

    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "mvg_drum.py")] + argv
                            + ["--start=%g" % at, "--duration=%g" % seconds, "-o", out],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    shown = sys.stderr.isatty()
    said = ""

    try:

        for line in proc.stderr:
            said += line

            if shown:
                sys.stderr.write("\r%-42s %s\x1b[K" % (name, line.strip()[:90]))
                sys.stderr.flush()

        proc.wait()
    finally:

        if proc.poll() is None:
            proc.kill()

        if shown:
            sys.stderr.write("\r\x1b[K")
            sys.stderr.flush()

    took = re.search(r"time per frame: (\d+) ms drawing, (\d+) ms capturing, (\d+) ms encoding", said)
    workers = re.search(r"starting (\d+) Chromium worker", said)
    busy = re.search(r"processor: ([\d.]+ of \d+) threads busy", said)
    drew = re.search(r"drawing: (.*?), quality ", said)

    if proc.returncode != 0 or not took or not workers:
        lines = [line for line in said.splitlines() if line.strip()]

        return None, 0, "", lines[-1][:200] if lines else "nothing said"

    told = busy.group(1) if busy else ""

    # (with what, where the row is about that: first what of the drawing
    # the GPU really did, as that decides whether the row can gain at all,
    # then the device's name)
    if "--gpu" in argv and drew:
        parts = re.search(r"^(.*) \[(compositing \w+, canvas \w+, raster \w+)\]$", drew.group(1))
        told += "   drew with: " + ((parts.group(2) + "; " + parts.group(1)[:60]) if parts else drew.group(1)[:60])

    return sum(int(v) for v in took.groups()), int(workers.group(1)), told, ""


def main(argv=None):
    """Command line entry point."""

    own = argparse.ArgumentParser(add_help=False)
    own.add_argument("--cost-at", type=float, default=60.0, metavar="SECONDS",
                     help="where in the song the stretch starts (default 60)")
    own.add_argument("--cost-seconds", type=float, default=10.0, metavar="SECONDS",
                     help="how long the stretch is (default 10: a shorter one is quicker to try, and less sure)")
    mine, rest = own.parse_known_args(argv)

    if not rest or rest[0] in ("-h", "--help"):
        print(__doc__.strip() + "\n\n" + own.format_help().split("\n", 1)[1].strip())
        return

    parser = mvg_drum.build_parser()
    rest = without(rest, parser, {"output", "start", "duration", "snapshot"})
    opts = parser.parse_args(rest)
    work = tempfile.mkdtemp(prefix="mvg-cost-")
    out = os.path.join(work, "stretch.mp4")

    def row(name, took, workers, busy, base):
        """A line of the table: a frame's time for a worker, the frames a
        second that comes to with its workers, and that against the
        render as it is."""

        rate = workers * 1000.0 / took
        change = ""

        if base:
            change = "%+.0f %%" % (100 * (rate / base - 1))

        print("%-42s %7d ms %9.1f %10s   %s" % (name, took, rate, change, busy), flush=True)

        return rate

    try:
        print("%g s from %d:%02d of the song, rendered as it is and with one thing changed at a time"
              % (mine.cost_seconds, mine.cost_at // 60, mine.cost_at % 60))
        print("a row comes when its render is done, the first after about as long as such a stretch takes")
        print("%-42s %10s %9s %10s   %s" % ("", "a frame", "frames/s", "change", "threads busy"), flush=True)
        took, workers, busy, wrong = render("as it is", rest, mine.cost_at, mine.cost_seconds, out)

        if took is None:
            sys.exit("the render as it is failed: " + wrong)

        first = "as it is (%d worker%s)" % (workers, "" if workers == 1 else "s")
        base = row(first, took, workers, busy, 0)

        for name, dests, put in variants(opts, workers):

            # A worker needs a second of video or more for itself: a
            # stretch long enough for as many as are tried
            wanted = [int(arg.split("=")[1]) for arg in put if arg.startswith("--jobs=")]
            took, count, busy, wrong = render(name, without(rest, parser, dests) + put, mine.cost_at,
                                              max([mine.cost_seconds] + wanted), out)

            if took is None:
                print("%-42s failed: %s" % (name, wrong), flush=True)
            elif wanted and count != wanted[0]:
                row("%s (it took %d)" % (name, count), took, count, busy, base)
            else:
                row(name, took, count, busy, base)

        # Once more, to tell how much two renders of the same differ
        took, count, busy, wrong = render("as it is, once more", rest, mine.cost_at, mine.cost_seconds, out)

        if took is not None:
            row("as it is, once more", took, count, busy, base)
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
    finally:

        for name in os.listdir(work):
            os.remove(os.path.join(work, name))

        os.rmdir(work)


if __name__ == "__main__":
    main()
