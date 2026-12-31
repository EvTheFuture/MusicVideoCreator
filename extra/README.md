# easyaudio-cli

[EasyAudio](https://github.com/lichess12345/EasyAudio) is a plugin that cleans up AI made and strongly
compressed audio. `easyaudio-cli.patch` adds a command to its source that runs the same processing over a
sound file, with no window, plugin host or sound card. `mvg_clean.py` and the GUI's Clean the sound use it.
The patch is for EasyAudio 1.0.4 and under its license, AGPL-3.0.

```sh
git clone --depth 1 --branch easyaudio-v1.0.4 https://github.com/lichess12345/EasyAudio
git clone --depth 1 --branch 8.0.4 https://github.com/juce-framework/JUCE EasyAudio/JUCE
cd EasyAudio
patch -p1 < /path/to/MusicVideoCreator/extra/easyaudio-cli.patch
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCLARITY_CLAP=OFF -DEASYAUDIO_CLI=ON
cmake --build build --target EasyAudioCli
install -m755 build/EasyAudioCli_artefacts/Release/easyaudio-cli ~/.local/bin/
```

What it takes to build:

- Alpine: `cmake samurai g++ patch linux-headers freetype-dev fontconfig-dev libx11-dev libxext-dev
  libxrandr-dev libxinerama-dev libxcursor-dev`
- Ubuntu: `cmake ninja-build g++ patch libfreetype-dev libfontconfig-dev libx11-dev libxext-dev libxrandr-dev
  libxinerama-dev libxcursor-dev`

On Alpine, before `cmake`, as musl lacks a header that JUCE wants (`execinfo.h` here stands in for it) and
gives some names only when asked:

```sh
export CFLAGS="-D_LARGEFILE64_SOURCE"
export CXXFLAGS="-D_LARGEFILE64_SOURCE -I/path/to/MusicVideoCreator/extra"
```

The command by itself:

```sh
easyaudio-cli --list-presets
easyaudio-cli --preset "Full Mix Gentle" song.wav cleaned.wav
easyaudio-cli --preset 1 --set strength=0.6 song.flac cleaned.wav
```

It reads WAV, AIFF, FLAC and Ogg Vorbis and writes a WAV file as long as the input and in time with it.
`--list-params` lists what `--set` takes.
