# MusicVideoCreator

Turns songs made with [Mureka](https://www.mureka.ai) into lyric videos for YouTube: the song's cover,
title and creator, timed lyrics on the lyric drum of
[MurekaPlayer](https://github.com/EvTheFuture/MurekaPlayer), and optional effects that follow the music.
Made for Linux (Alpine and Ubuntu), with Python's standard library, ffmpeg and Chromium.

Scripts, Python stdlib only:

- `mvg_drum.py` + `mvg_drum.html` + `mvg_scenes.html` + `mvg_lights.js` + `mvg_live.js`  lyric video with MurekaPlayer's lyric drum (web view
  landscape look): real cover, title, the creator's round picture and name, optional effects (keep the files
  together)
- `mvg_gui.py` + `mvg_gui.html` + `mvg_check.html` + `mvg_lights.html`  the same with a graphical front end in the browser:
  songs, files, settings, presets and templates, the lyrics editor with a live check on the drum,
  preview, thumbnail and rendering
- `mvg_poster.py` + `mvg_poster.html`  the YouTube thumbnail of a song: cover, title in large type and the
  creator's picture, 1280x720 under 2 MB
- `mvg_cost.py`  what each effect of a render costs on this machine: a stretch rendered as it is and
  with one thing left out at a time
- `mvg_song.py`  fetch a song from its Mureka link: song.json, lyrics.lrc, cover, audio
- `mvg_stems.py`  split a song into its stems (drums, bass, vocals, guitar, piano, the rest) with a stem
  separator installed on this computer
- `mvg_clean.py`  clean up a song's sound with EasyAudio, where that is installed on this computer (`extra/`
  tells how to build the command it takes)
- `mvg_render.py` fallback lyric video with libass karaoke (no browser needed)
- `mvg_version.py`  the version, one for all of them: each script tells it with `--version`

Version 1.0.52, see [CHANGELOG.md](CHANGELOG.md). Keep the files together in one folder: the scripts
find each other there.

## Alpine

```sh
doas apk add python3 ffmpeg chromium font-noto font-noto-thai

git clone https://github.com/EvTheFuture/MusicVideoCreator.git
cd MusicVideoCreator

# Quick check: 30 s from 0:20
python3 mvg_drum.py https://www.mureka.ai/song-detail/<share key> --start 20 --duration 30

# The whole song
python3 mvg_drum.py https://www.mureka.ai/song-detail/<share key>

# With effects, from the folder the first run made
python3 mvg_drum.py songs/<id>-<title> --fx stars --glow --spectrum
```

## The graphical front end

```sh
python3 mvg_gui.py
```

starts a small web server on this computer only and opens its page in the browser (`--no-browser`
only prints the address, `--port N` takes another port than 8765, `--songs DIR` another folder than
`songs`). It needs nothing more than `mvg_drum.py` does: Python's standard library serves the page
and any browser shows it, so it runs the same on every Linux.

A tab left open from an earlier run is used again: it loads itself anew when the program is started
again, or when `mvg_gui.html` has changed, and no second tab is opened then. So the page showing is
always the current one.

- **Songs** on the left: the ones fetched so far, and a field to paste a Mureka song link into and
  fetch it, with the download's progress. The list is sorted by title, by when a song was added or
  by when it was marked published, and can leave the published ones out.
  A right click on a song opens its menu: rename it (a name of its own here, in the list, in its
  video unless that has a title set, and in the names of new video files; its folder is named for it,
  the song on Mureka keeps its name and fetching it again keeps this one), see and settle the videos still named for a title it had before (give them the name of now, or delete them), copy its link to Mureka or open it there, copy the link to
  its cover (and moving cover) at Mureka, copy the cover picture itself to the clipboard to paste
  elsewhere, More info, the Published mark, Delete from this computer (the song's folder with everything in it, after a warning; the song on Mureka stays), and at a glance whether and when it was rendered, how long that took, which part
  of the song the video is, and when the song was added.
- **Published**, beside the open song's title: a tick box of your own for the songs whose video is
  out, with the day it was ticked. Ticking it asks for the video's address on YouTube, which is
  kept with the song (the question can be left; the mark stays). With a link the row shows
  On YouTube, which opens it, and Edit to change it or take it away; the song's menu in the list
  opens, copies and changes it too. Only an address at youtube.com or youtu.be is taken, and a
  song given one counts as published. **More info** there shows what Mureka told of the song: the style
  prompt and the lyrics, each with a Copy button, whether it is a remix and of what as far as Mureka
  says, genres, moods, model and dates, and every other field as it came.
- **Preview** in the middle: a still of the video at the playhead, drawn by `mvg_drum.py --snapshot`
  in a few seconds after every change (or on request, with "Preview after changes" off). Under it
  the song in time: its sections as blocks, a tick per lyric line, and the playhead to click or
  drag. Play plays the song; the preview is drawn where it is paused. The left and right arrow keys
  move the playhead half a second back and on, the preview following (not while a text, a slider
  or a list has the keys). With "Use start and end boxes" on (as it is unless turned off)
  under Beat lights, the two boxes the beat lights go between are drawn over the preview: green
  where they start, copper where they end. Drag a box (or its name) to move it, an edge or a corner
  to size it, down to a line or a point, and past the frame's edges; the round point in each says
  where most lights are (half of them to each side of it; a double click puts it back in the
  middle). Arrows from the one to the other show the ways the lights will take, as the boxes are
  moved. "Lights live" under the preview (shown while the video has beat lights) puts the lights
  alone in the preview's place, moving with the song as it plays: how they go with the music is
  seen and heard at once, without rendering. They are drawn by the same code as in the video, at
  the places the last preview had them, with only the cover's place drawn besides, as they pass
  under it, and the lyric drum over them where the video has lyrics (the drum of the lyrics
  check, at the place and width the video has it); a change of their settings, their sensitivities or the boxes shows at once.
  "Show the boxes" under the preview takes the drawing away to see the picture alone: the
  lights keep to the boxes, shown or not. "Add a pair" beside it gives one more start box
  and end box, four pairs at most, and "Remove pair" takes away the pair touched last; which
  kinds of beat a pair is for ("Pair 1 is for" and on) is under Beat lights, Where they start
  and go, so the bass drum's lights can go one way and the snare's another. "Gravity" beside them
  has the lights of the pair touched last thrown out of their start box and pulled to their end
  in a bow, where they otherwise go straight. "Like the ground" then makes the pull that of
  the whole end box: up or down for a wide box, and no light turns back sideways. "Video live" under the preview puts the whole video
  in the preview's place, moving with the song as it plays: the bars, the wave, the ring, the
  glow and the pulse, a moving cover, the lyrics and the beat lights, as the video has them and
  without rendering. It is the page the video's frames are drawn in, made for the settings as
  they are and run by the browser at the preview's size, frame by frame at the video's own
  pace; a frame the browser has no time for is left out, so how smoothly it runs is the
  browser's doing and not the video's. While the song plays, the note under the preview tells how
  it keeps up, once a second: "Live: 29.9 of 30 frames a second drawn", and how many were left
  out. (A browser on a desktop draws and puts the page together on the GPU, which is why this can
  run at the video's pace where a render, drawing in software and keeping every frame as a
  picture, takes many times longer for the same frames.) A changed setting shows after a moment (a second or
  two, more with a moving cover, whose pictures are made anew), the view of before staying
  until then; paused, it shows the frame at the playhead. With it on, "Lights live" is off.
- **Video** (the first tab): the video's cover, background and creator's picture, and what is in
  the song's folder and where each file came from (Mureka, you, rendered here). The cover to choose:
  Mureka's picture, its moving cover, or a picture or video of your own, added with a click,
  dropped onto the page, or pasted: Ctrl+V on the Video tab, or Paste (a picture copied from a page
  or program is named `pasted-<date>-<time>`, a file copied in a file manager keeps its name).
- **Background**: on the Video tab the background is the cover's picture (the default) or any picture
  or video in the song's folder, chosen or added there; a video plays looped at its own length.
  Blur and Darken among the Background settings say how much of the usual look it gets: both at 0
  show it as it is. "Copy the part shown" puts the part the video shows on the clipboard, at the
  video's size and before Blur and Darken (of a video, its frame at the playhead), to touch it up in
  another program; "Copy the whole picture" the whole of it. The message after says which was copied
  and its size. Where the clipboard will not take it, it is saved as a file. Paste on the backgrounds' last card (or Ctrl+V after a click among them)
  adds a picture as the background; one of the frame's shape pasted after the part shown was copied
  fills the background as it is, Part shown set back to all of it. "Choose the part shown" there (or under the backgrounds on the Video tab) opens
  its picture in the middle of the page, with a frame in the video's shape over it. The part inside
  the frame becomes the background: drag the frame to move it, pull its corner, scroll or use Zoom
  to make it smaller. Beside the picture is what comes of it: the video's frame at the playhead
  with the part as the frame has it now, so the choice is seen where it is made. For the
  background it follows the frame as it is moved, without waiting: the video's own page runs
  there, as in Video live, and the browser itself cuts, blurs and colours the part for it. That
  drawing is close to the program's, not the same to the last level (no grain, the vibrance only
  roughly); when the frame is let go, the page is made anew with the program's own background.
  The cover's picker gets pictures from the program one after the other while its frame is
  moved, the thumbnail's shows the thumbnail a moment after the frame is let go. The bar under
  the frame is the place in the song it is of: it starts at the playhead and is moved to see
  the choice elsewhere in the song, without leaving the window and without moving the playhead.
  A video plays there; with "One still frame as the background" it stands on
  the frame its slider chooses and follows the slider as it moves.
- **The cover's shape and part**: Aspect ratio among the Cover settings is the cover's shape, from a
  list (the picture's own, 1:1, 4:5, 16:9 and others) or typed as width:height. "Choose the part
  shown" under the covers, or among the Cover settings, opens the cover's picture or video with a
  frame in that shape, and the same list to change it there: a 16:9 video becomes a 1:1 cover of
  the part the frame is dragged to.
- **Lyrics**: `lyrics.txt` to edit, with buttons to move the playhead to the cursor's line and to
  set that line's start or end to the playhead. Ctrl+S saves. With "Check on the drum" (on by
  default) the video above becomes the lyric drum alone while this tab is open, turned live by the
  song, without background, spectrum or effects; the line being sung is lit in the text and a line
  not understood is marked red. Every change shows on the drum at once, saved or not, with the
  video's drum settings (size, radius, lines rolling in early, tempo, lyrics offset). For timing:
  Ctrl+Space plays and pauses, wherever the focus is (also a keyboard's play key); Shift+Space
  plays on from the cursor's line (from a second before it); Ctrl+Enter sets the cursor line's start to now and moves on to the
  next line, so the lines can be tapped in as the song plays; Ctrl+Shift+Enter sets its end;
  Alt+Enter plays the line from a second before it and stops after it; Alt+Left and Alt+Right move
  it 0.1 s (with Shift the lines after it too, for lyrics that drift). The speed can be lowered to
  0.75x or 0.5x. Drag the lines on the drum up or down to turn it, as in MurekaPlayer: let go, and
  the song moves to the line in the middle.
- **Thumbnail**: the YouTube picture of the video, made by `mvg_poster.py` (see Thumbnail below), in
  four parts: the words (layout, look, other words, colour, typeface, bend, lines, size and place),
  the by-line (name, typeface, where it goes, size, place; the name is the video's Artist setting, or
  the song's creator at Mureka, unless given), the creator's picture (size, zoom and place in its
  circle, mirrored, corner, ring style, colour, width and light strength, where the light comes from) and the picture (any picture or video in the folder, at a
  moment of the video, and which part shows, chosen with a frame on the picture as for the video's
  background). The pictures to choose from are shown small right under the thumbnail: the video's
  cover first, then every picture and video the song has been given, as a cover or as a
  background; a click takes one. Its look can be kept as a thumbnail preset (above its settings) and given to other
  songs' thumbnails, their words and pictures kept; presets are in `~/.config/mvg/poster-presets.json`.
  The thumbnail presets work as the video's: the list to use one, Update and Delete beside it for
  the one in use. The round arrow at the end of a setting's name puts that setting back to its default; pointing at
  a setting for a moment shows what it does in a popup.
  A warning says when something is placed under
  YouTube's length badge. Drawn anew after each change, also
  at the size of a phone's feed with YouTube's length badge over it, to see whether it still reads.
  The words, the by-line, the creator's picture and (in "Cover beside") the cover are dragged on
  the large thumbnail itself, as the video's things are in the preview: a frame shows over the one
  pointed at, and a double click puts it back. Moving one leaves the others where they are.
  The square at a frame's corner sizes the thing (as in the preview: from the top left corner, with Ctrl about its middle): the words (30 % to 200 % of
  the largest that fits, on the lines they have), the by-line's text, the creator's picture and
  the cover. A larger creator's picture takes more room from the words, as its Size always did.
- The bars under the cover are dragged and sized in the preview like the large spectrum.
- The wave and the ring round the cover are sized in the preview too: each has a small square on its
  edge, the wave's on its top (pull it up or down: its height), the ring's on the side its bars reach
  to (pull it out or in: how far they reach). A double click on the square puts the size back.
- A click (not a drag) on a thing in the preview, such as the cover, the title, the bars, a size
  handle, a box, a light box or a pull point, brings up its settings in a panel floating beside
  it, not over it, to try them with the picture in view; they change in the settings pane too.
  Drag the panel by its head (it opens there again next time for the same thing); Esc closes it. "All settings" opens the thing's group in the pane.
  While the panel is open the thing stays chosen: its frame and corner square stay shown and it
  lies over the others, which no longer light up under the pointer, so it can be sized at its
  corner where other things are in the way. A click on another thing chooses that one instead.
- Sizing by the corner square, in the preview and on the thumbnail: only the corner pulled moves,
  the top left corner stays where it is. With Ctrl (Cmd on a Mac) held the thing grows and
  shrinks about its middle instead. With Shift held it keeps its shape (the spectrum, the bars,
  the lyrics' drum, a box, the fog's ends; the rest keep it always). Both can be held together.
- Snapping: what is dragged in the preview or on the thumbnail lines up with what else is there.
  When its left edge, middle or right edge comes within a few pixels of the left edge, middle or
  right edge of another thing, or of the picture itself, it goes there, and so up and down with
  tops, middles and bottoms: any of the three with any of the three, so a left edge can sit at a
  right edge. A line shows where things line up, through all of them, with a mark on each and
  what met what in words ("Left edge to left edge of the title"). It holds for moving, for
  sizing by the corner square, and for the beat lights' boxes and their edges. "Snap" under the
  preview turns it off; Alt held while dragging leaves it out for that once. Dragging the
  title takes the by-line with it, frame and all; the by-line's own frame moves it alone.
- Loop: with "Loop" beside the player's clock on, playing starts over when it comes to the end
  of the song, and goes on until it is paused: for watching the live video or the lights while
  settings are tried. A part of the song is played over and over instead when one is marked:
  drag over the timeline with Shift held, or press I and O to put the part's start and end
  where the playhead is. The part shows as a band on the timeline and as its times beside Loop,
  where a click takes it away again; its two edges are dragged to move its start and its end.
  Marking a part turns Loop on.
  "Save thumbnail" writes `poster.jpg` in the song's folder, "Save three layouts to test" one file per
  layout for YouTube Studio's thumbnail test. The settings are kept with the song.
- **Templates** (beside the list of songs, or "Give a template" in a song's menu): keep the open
  song's look under a name, its video settings, its thumbnail's look and its creator's pictures, any
  of them, and give it to any number of songs at once (All, None, Not published to tick them). What
  belongs to one song stays with each: the video's title, artist, tempo, lyrics offset and title
  card line, the thumbnail's words and its picture. "Take it back" undoes the last one given; each
  song also keeps what it had before in its `mvg.json` until another template is given to it.
  Templates are kept in `~/.config/mvg/templates.json`.
- **Render**: the whole song or a part, the video's name, progress with the renderer's own output,
  Stop, the rendered videos to watch, and the command line that does the same. "Render video" at
  the top of the song starts a render as this tab has it set and shows the tab.
- **Settings** on the right: every option of `mvg_drum.py`, read from its own parser, in groups,
  with a search field. Within a group the settings that belong together stand together, with a
  faint line between one such set and the next. Only settings that have an effect as the others are set are shown: the
  lyrics' settings only with the lyrics shown (the Lyrics switch in Title and lyrics, for a song
  with timed lyrics), Instead of lyrics only without them, the record's, the notes' and the beat
  lights' or the words' only with those chosen there, a cover video's only with
  a video as the cover, the ring's and the wave's only with those spectrum styles, a time stamp's
  only when it is shown, an effect's speed only with an effect, and so on; the thumbnail's form
  likewise (the by-line's settings only with the by-line, the cover's corners and shadow only in
  the Cover beside layout). Settings that belong together within a group are in parts of it that fold away under a heading of their own (the beat lights' Kick, Snare, Hat, Colours for all kinds, Where they start and go): shut until opened, each telling how many of its settings are changed. What is set by dragging on the picture is in such parts too, as the numbers are seldom set by hand: Placement (where the cover, the title and by-line, the record and the large spectrum are and how large, the stars' point, and the fog's path on the background and on the cover, each inside its effect's own part) and Part shown (the part of the cover's and the background's picture, set with Choose the part shown). A copper dot marks a changed setting, and the round arrow at the end of
  each setting's row puts its default back (faint while it has it);
  pointing at a setting shows its option and help at the bottom, and after a moment what it does in
  a popup beside it. Presets keep a look under a name
  (in `~/.config/mvg/presets.json`); a few starting points come with the program. The list only holds
  the presets to use; while one of your own is in use, "Update" under it overwrites it with the
  settings as they are (it stands out once they have changed) and "Delete" deletes it, each after a
  question. Saving under a preset's name again overwrites it too. The line under the list names the
  preset in use and says when the settings have changed since.
- **Creator's picture**, in Video and in Thumbnail: the round picture beside the name, in
  the video and on the thumbnail. Automatic (your own picture for this creator, else Mureka's),
  Mureka's, or one of your own: added by Upload, by dropping a file, or from the clipboard (click
  among the pictures and press Ctrl+V, or Paste, which the browser may ask about first). The first
  one added for a creator becomes that creator's picture for every song; the tick under the
  pictures sets or lets go of that. Your pictures are kept in `~/.config/mvg/avatars/`.
  A song left on Automatic keeps the picture it had once its video is rendered or its thumbnail
  saved, so a creator's picture set later, in another song, does not change a song already made.
  The thumbnail has a picture of its own to choose: "As the video" by default, or any other.
- **Typefaces**: "Browse" beside the video's Font setting and beside the thumbnail's Typeface opens
  every installed typeface as a sample of the song's own words (a lyric line, or the thumbnail's
  words), at its regular weight or its heaviest. Find by name, or show only heavy ones, condensed
  ones, display type (one style only, like Anton), ones with Thai, or your own; a click uses it.
  "Add a font file" takes a .ttf or .otf into `~/.local/share/fonts/mvg`, where fontconfig finds it,
  so the video and the thumbnail can use it by name too. The star on a sample marks it as a
  favourite: favourites come first in the list, under their own heading, and first among the names
  the typeface fields suggest; "Favourites" shows only them. They are kept in
  `~/.config/mvg/fonts.json`.
- **Paint the masks** (under the preview, for the effects that go by a painted place): the brush
  paints, or erases with Erase or X. Ctrl held as a stroke is begun turns it round for that stroke.
  Shift shows a line from where the brush was last, and a click paints or erases it, with Ctrl too in
  steps of 15 degrees. The scroll wheel zooms; close up it
  moves the picture sideways with Shift held and up and down with Alt, and so does dragging with the right button.
  When the part of the background shown is moved or zoomed the paint goes with it (Moving with it, by
  the background's settings: Painted masks), and is all there again when it is moved back
- **Refine it** in the window with the background's part (Choose the part shown): Save the picture or
  Copy it gives the part inside the frame at the video's size, without the effects. Worked on in
  another program it comes back with Use the refined picture, dropped or pasted there, fills the
  frame as the new background, and the masks stay where they are
- **Undo** and **Redo** above the settings (Ctrl+Z, Ctrl+Shift+Z) take back and bring again one
  change at a time, of a setting, the cover or the preset.

Settings are remembered per song (`mvg.json` in its folder), and a song opened for the first time
starts with the look last used. A preset holds the look only: title, artist, tempo and lyric timing
stay with the song.

The server listens on 127.0.0.1 and takes requests only from its own page (a key kept in
`~/.config/mvg/key`, readable by its owner only), so other pages open in the browser cannot drive it. `--host` serves on another address, for
a browser on another computer; the page then opens only with the key in the address that is printed.

## Song folders

Songs are fetched into `songs/<id>-<title>`, e.g. `songs/123456789012345-my-song`. A folder named
only by the id (from an older version) or by a title the song has changed since is renamed when the
GUI starts, from its own `song.json`, and on a fetch:

| File | |
|---|---|
| `song.json` | Mureka's song detail: title, creator, style, timed lyrics |
| `lyrics.txt` | the lyrics to edit, written once and never overwritten (see Editing the lyrics) |
| `lyrics.lrc` | the lyrics as LRC, for other players |
| `words.txt` | yours, if wanted: the words `--panel words` shows, one a line |
| `analysis.json` | the music's notes and beats, found once (`--panel notes`, `--analyse`, or the GUI when the song is first opened), found anew when the audio changes |
| `cover.jpg` / `cover.png` | the cover picture |
| `cover-mureka.mp4` | the moving cover, a looped video, when the song was made with one on Mureka |
| `avatar.*` | the creator's picture at Mureka |
| `audio.mp3` | the song |
| `mvg.json` | the settings the graphical front end remembers for the song |

To prepare a song before rendering, fetch it alone, then change or add files in its folder (edit
`lyrics.txt`, put a video of your own there as `cover.mp4`) and render from the folder:

```sh
python3 mvg_drum.py https://www.mureka.ai/song-detail/<share key> --fetch-only
python3 mvg_drum.py songs/<id>-<title>
```

`--fetch-only` lists the folder and says which cover and audio a render takes. Given a folder, it
fetches the song again (song.json and missing files; `--refresh` downloads cover, video and audio
anew) and keeps `lyrics.txt` and everything added. `mvg_song.py LINK` does the same fetch.

The creator's round picture is, in this order: `--avatar FILE`; a picture of your own set for the
song's creator (its name at Mureka) in `~/.config/mvg/avatars.json`, which maps a name to a picture
in `~/.config/mvg/avatars/`; `avatar.*` in the song's folder. The front end fills both (see Creator's
picture there), so your own picture is on every song of yours and other creators keep theirs.

The title is made safe for file names: lower case, letters and digits of any language
(å, ä, ö and Thai are kept), every other run of characters turns into one `-`, and it is
cut to 60 characters. A folder of the same song under another name (`songs/<id>` alone,
or an earlier title) is renamed on the next fetch, so `lyrics.txt` and
renders come along. A folder path, with or without the title, also works as the song
argument.

## Cover: picture or video, any shape

`--cover FILE` takes a picture or a video. Without it the song folder decides, in this order:

1. a video of your own named `cover.*` (`cover.mp4`, `.mov`, `.webm`, `.mkv`, `.m4v`, `.gif`)
2. `cover-mureka.mp4`, the moving cover Mureka made for the song. It is fetched with the song, or on
   the first render of a folder fetched before it was saved; MurekaPlayer plays the same video. It
   is made to loop, so it needs no `--cover-fade`
3. the cover picture

`--still-cover` takes the picture even when there is a video.

A video plays looped as the cover and, blurred, as the background, in step with each other. Before
rendering, ffmpeg writes its frames as pictures (the cover in its shape and size, the background
blurred at frame size) at the video's frame rate, and each frame of the lyric video shows the
pictures of its time in the loop. A `<video>` element in the page would not do: it cannot be put on an
exact frame, and every parallel worker must show the same one. The ring and the bars take their
colours from the edge of the cover frame showing, so they follow the video.

| Option | |
|---|---|
| `--cover-loop repeat\|pingpong` | `repeat` (default) starts over at the end; `pingpong` plays forwards then backwards, so there is no jump whatever the video (odd for motion with a direction, such as rain) |
| `--cover-fade SECONDS` | with `repeat`: crossfades the video's last seconds into its first, hiding the jump of a video that does not loop by itself; the loop gets that much shorter (default 0) |
| `--background FILE` | a picture or video of its own for the background, in place of the cover's: a video plays looped behind everything at its own length, whatever the cover is, and one in the frame's shape (16:9) fills it as it is. It gets the background's look, as much as the next two say |
| `--background-blur PX`, `--background-darken N` | how much the background is blurred (px at 1080p, 0 - 100, default 40) and darkened, its colours a little deeper with it (0 - 1, default 0.28). Both 0: the picture or video as it is, sharp; the cover's too |
| `--background-saturation N`, `--background-vibrance N` | how strong the background's colours are. Saturation takes all of them alike, 0 (grey) - 3 times (default 1: under 1 paler, over 1 stronger). Vibrance, -2 - 2 (default 0), takes the dull colours more than the strong: over 0 it lifts what is pale without overdoing what is already strong, under 0 it takes colour away from the dull parts first. The two together: saturation down and vibrance up keeps the picture's strong colours and quietens the rest. In the GUI "Saturation" and "Vibrance" in Background. Needs ffmpeg 4.1 or newer for the vibrance |
| `--background-loop repeat\|pingpong`, `--background-fade SECONDS` | how a `--background` video goes on at its end, as `--cover-loop` and `--cover-fade` for the cover's |
| `--still-background [SECONDS]` | the background is one still frame of its video, the cover's or `--background`'s (the one at SECONDS, default the first), while the cover plays: calmer behind the lyrics, and faster to render |
| `--background-x`, `--background-y` | which part of its picture (the cover, or `--background`) the background is cut from: 0 the left or top end, 0.5 the middle (default), 1 the right or bottom end. There is room to move only where the cover is larger than the frame: up and down for a square cover in a 16:9 frame, both ways with a zoom |
| `--background-zoom` | enlarges the cover before the background is cut from it, 1 (default: it just fills the frame) to 8: a smaller part fills the background, and it can be moved both ways. In the GUI, "Moving with it" under Part shown (and in its picker) chooses what is moved and sized along when the part shown changes, so it stays on the same place in the picture: the beat lights' boxes, pull points and their keyframes, the boxes placed in the frame, and the fog's path (the first and the last by default; kept by the browser) |
| `--background-opacity N` | how much of the blurred background shows over the base colour, 0 - 1 (default 1): lower dims a background that is too bright. Only the background: cover, spectrum and text keep their strength |
| `--background-color #rrggbb` | the base colour under the background, which it is dimmed towards (default black) |
| `--rain N`, `--rain-speed`, `--rain-angle`, `--rain-length`, `--rain-size`, `--rain-opacity`, `--rain-color`, `--rain-splashes`, `--rain-ground`, `--rain-wave-blur`, `--rain-splash-on`, `--rain-on-objects`, `--rain-on-cover`, `--rain-on-title`, `--rain-on-artist`, `--rain-on-wave`, `--rain-on-mask`, `--rain-splash-mask`, `--rain-splash-size`, `--rain-splash-height`, `--rain-splash-drops`, `--rain-splash-brightness`, `--rain-layer` | rain over the picture: how much, 0 (none, the default) - 1 a downpour; how fast it falls, how long the streaks are and how thick the drops are, 0.3 - 3 times (1); the wind's lean, -60 - 60 degrees, more than 0 falling to the right (8); how much it shows, 0 - 1 (0.5); its colour (#d2dce8); drops splashing and rippling on the ground, 0 - 1 (0.5), on the ground from `--rain-ground` down, a part of the frame's height (0.78), smaller towards its top as further away; with `--spectrum wave`, the rain where the wave is out of focus as behind its glass, `--rain-wave-blur` px at 1080p (0 - 60, default 0); drops splashing on what `--rain-splash-on` names, `cover` (its top edge), `title` and `artist` (the tops of the letters' own ink, the creator's round picture with the name), `wave` (its top edge wherever it is), `mask` (the places `--rain-splash-mask` paints: a picture light where they splash, or as the GUI paints it), as many on each as its own `--rain-on-cover`, `-title`, `-artist`, `-wave` or `-mask` says, 0 - 1, else `--rain-on-objects` (0.5), each showing as much as its thing does (the older `--rain-wave-splashes N` is `wave` with that many); how strong every splash is: `--rain-splash-size` and `--rain-splash-height` (how high and far the droplets fly, and so how long a splash lasts), 0.3 - 4 times, `--rain-splash-drops`, 0.3 - 3 times, `--rain-splash-brightness`, 0 - 3 times (each 1); and where it falls: `behind` the cover, `front` of it under the text (default), or over everything (`top`). Drops near the camera are longer, faster, brighter and out of focus, far ones short and faint; lightning lights them up. In the GUI: Weather, Rain; the places are painted with the brush of the preview's masks, Rain splashes here, in blue |
| `--weather-objects N`, and for each `--weather-object-1-mask`, `--weather-object-1-shape`, `--weather-object-1-through`; `--rain-object-1-front`, `--rain-object-1-splashes`, `--rain-object-1-where`; `--snow-object-1-front`, `--snow-object-1-stays`, `--snow-object-1-amount`, `--snow-object-1-mask`, and the same with 2 - 6 | with `--rain` or `--snow`: up to six things in the picture that stand in the weather, a person, a car, a tree, each painted for itself (`-mask`, as `--rain-splash-mask`). How much of the rain and of the snow falls in front of it (`-front`), 0 (it stands in front of all of it) - 1 (behind all of it; default 0.3): the nearest drops and flakes, the rest falls behind it and is hidden, as far as it is not see-through (`-through`, 0 solid, the default, - 1, for smoke or glass). How many drops splash on it, 0 - 1 (default 0.5), and where: `top`, along its edges that face up, as on a head and shoulders (default), `all`, all over it, or `painted`, where `--rain-object-1-splash-mask` is painted. Where the snow stays on it (`-stays`): `none`, `top` (default), `all`, or `painted`, where `--snow-object-1-mask` is painted; and how much in the end (`-amount`, default 0.75), of `--snow-depth` on its top edges, else of the place. The snow on the ground lies behind it. Of things that overlap the one with the least in front of it is the nearest, for the rain and for the snow each by its own `-front`, and hides all that falls, splashes and lies behind it (what splashes on the ground and with `--rain-splash-on mask` is behind them all); with as much in front of both it is the one with the higher number. The paint may be rough: in a picture that stands still the thing is cut out of its surroundings by its colours where it stands out from them, else taken as painted and pulled in to the edges close by; `-shape` `cut` or `painted` asks for one of the two. In the GUI: Weather, Objects in the weather, their parts in percent; each is painted with the brush of the preview's masks in a colour of its own (the older `--rain-objects`, `--rain-object-1-mask` and `--rain-object-1-through` are the same) |
| `--lightning-behind-objects` | with `--lightning` and `--weather-objects`: its bolts strike behind those things, as far as they are not see-through, and its light falls on everything, whatever `--lightning-layer` says of the bolts. In the GUI: Weather, Objects in the weather, Bolts behind them |
| `--snow N`, `--snow-speed`, `--snow-size`, `--snow-opacity`, `--snow-wind`, `--snow-sway`, `--snow-color`, `--snow-wave-blur`, `--snow-front-cover`, `--snow-front-player`, `--snow-settle-on`, `--snow-build`, `--snow-depth`, `--snow-cover`, `--snow-ground`, `--snow-mask`, `--snow-keep-off` | snow: how much falls, 0 (none, the default) - 1 a blizzard; how fast and how large the flakes are, 0.3 - 3 times (1), how much they show, 0 - 1 (0.85), how much the wind carries them sideways, -1 - 1 (0.15), how far they sway, 0 - 3 times (1), their colour (#f4f8ff), and how many of them fall in front of the cover, 0 - 1 (default 1, all; the rest behind it) and in front of the record player, the title and the lyrics too, 0 - 1 (default 0); the older `--snow-layer behind|front|top` is 0 and 0, 1 and 0, or 1 and 1. Near flakes are large, quicker and out of focus, far ones small faint specks; each has a shape of its own, a lumpy clump or a six-armed crystal, and turns and tumbles as it falls. With `--spectrum wave`, `--snow-wave-blur` px at 1080p (0 - 60, default 0) blurs the flakes where the wave is, as behind its glass. It settles and builds up where `--snow-settle-on` says: `cover` (its top edge, from corner to corner), `title` and `arm` (the record player's arm, seen from above: snow along the tube, and on the pivot), `artist` (snow along the letters' own outline, deep where they are flat and none where they are steep, and a crescent on the creator's round picture, over the text), `ground` (all of the picture from `--snow-ground` down, a part of the frame's height, 0.75, whatever stands there; patches smaller and flatter towards its top, as further away; settling first where the picture is light, so it follows what is in it; `--snow-keep-off` paints where none lies, as on a person standing there), `mask` (places painted with `--snow-mask`), several together (default `ground`). Nothing has settled while the intro's title card shows; it builds up over `--snow-build` seconds from the layout coming in, quickly at first (5 - 600, 60), the caps up to `--snow-depth` px at 1080p (1 - 60, 12; a letter holds no more than its width lets it), the ground and the painted places in patches that grow together up to `--snow-cover` of them (0 - 1, 0.75). How much has settled goes by the time alone, so every frame is the same whichever were drawn before. In the GUI: Weather, Snow; the places are painted with the brush of the preview's masks, Snow settles here, and where it is kept off, Keep snow off here |
| `--lightning N`, `--lightning-on`, `--lightning-strength`, `--lightning-bolts`, `--lightning-x`, `--lightning-spread`, `--lightning-reach`, `--lightning-color`, `--lightning-layer` | lightning: strikes a minute on average, 0 (none, the default) - 30; when: `random` (default, never two within 1.5 s) or `beats`, on the loudest kicks and snares the music has; how bright, 0 - 2 times (1); how many of the strikes show a branching bolt, 0 - 1, the others lighting the clouds only as sheet lightning (0.7); where across the bolts come down, 0 left - 1 right (0.5), how far from there, 0 - 1 of the width (0.8), and how far down they reach, 0.1 - 1 of the height (0.6); the light's colour (#dce4ff); and what the flash lies over: the `behind` background (default), the cover too (`front`), or everything (`top`). Each strike flickers in one to four return strokes. In the GUI: Weather, Lightning |
| `--vignette N`, `--vignette-size`, `--vignette-soft`, `--vignette-round`, `--vignette-color`, `--vignette-layer` | the frame darker (or of `--vignette-color`) towards its edges: how dark at the corners, 0 (none, the default) - 1; how far in it reaches, 0 - 1 (where it is half as dark, default 0.5, halfway from the corners to the middle); how gradually it comes in, 0 a sharp edge - 1 (default 0.7); its shape, 0 an oval of the frame's shape (default) - 1 a circle; and what it lies over: `background` only the background picture, `picture` (default) all but the title, the lyrics and the time, `all` everything. Drawn once, it costs a frame nothing. In the GUI: Vignette |
| `--boxes JSON` | boxes of colour over the picture, as many as wanted, each anywhere and as large as wanted, darkening (or colouring) what is behind them, for text to read on. A JSON list of objects; each key left out takes its default: `follow` frame (default) or title; `layer`, its depth: background (over the background, under all else), cover (over the spectrum and the beat lights behind, under the cover), front (over the cover and what is drawn on it, under the title and the lyrics) or top (over all, the text too); back (default) is background for a box in the frame and front for one with the title, which there lies in the title's own place; `x`, `y`, `w`, `h`, px at 1080p (default 760, 340, 400, 220), or for one with the title how far it is moved from the title and the by-line and times what they need (0, 0, 1, 1); `dark` 0 - 1 (0.6); `color` #rrggbb (black); `soft`, how its edge ends, 0 a plate - 1 a cloud (0.4); `round`, its corners, px at 1080p (24); `fade`, the sides it fades out to, a list of top, bottom, left, right; `fade_length` 0.1 - 1 (0.5), how far in a fade reaches; `fade_lengths`, a side's own, like `{"top": 0.2, "left": 0.8}` (the others `fade_length`). In the GUI each side ticked under Fades to has its own fade length. Example: `--boxes '[{"x": 60, "y": 700, "w": 900, "h": 300, "fade": ["top"]}, {"follow": "title", "w": 1.3}]'`. In the GUI: the Boxes row under the preview adds, chooses, changes and removes them (Place: in the picture or with the title; Depth: the layer), and each is dragged and sized in the preview |
| `--title-shade N`, `--title-shade-soft`, `--title-shade-width`, `--title-shade-height`, `--title-shade-x`, `--title-shade-y`, `--title-shade-fade`, `--title-shade-fade-length` | the way a dark area behind the title was said before there were boxes: one box that follows the title, kept for commands that have them. Settings kept in the GUI with them become such a box |
| `--title-scale`, `--artist-scale` | the title's and the by-line's text sizes, 0.3 - 3 times what `--lyric-size` gives them (default 1; a long title is still made smaller to fit its row). In the GUI each has a square at its corner in the preview to size it by; the top left corner stays where it is (with Ctrl the middle) |
| `--title-shadow`, `--title-shadow-size`, `--title-shadow-x`, `--title-shadow-y`, `--title-shadow-color` | the shadow behind the title (default 0.6, 12, 0, 2, black): how strong (0 none - 1), how soft, how far right and down it falls, px at 1080p, and its colour, a bright one for a glow. On the title card too, grown with it. `--artist-shadow` and the like: the creator's name's (0.6, 8, 0, 1) |
| `--title-outline`, `--title-outline-color` | a line round the title's letters, 0 - 20 px wide at 1080p (default 0: none), and its colour (default black). `--artist-outline`, `--artist-outline-color`: the creator's name's |
| `--title-x`, `--title-y` | move the title and the by-line under it right and down, px at 1080p (less than 0: left and up), such as to line the title up with the cover's top; what is under them keeps its place (default 0) |
| `--avatar-mirror` | the creator's picture beside the name (and on the title card) mirrored, facing the other way; the thumbnail has its own |
| `--cover-aspect W:H` | the cover's shape: `auto` (default) the picture's or video's own, or e.g. `1:1`, `16:9`, `4:5`, cut from its middle or where the next say |
| `--full-picture` | the picture fills the frame, with no cover beside the rest: sharp and as bright as it is (`--background-blur` and `--background-darken` are 0 unless said), without the record (unless `--panel` says something), and the title goes with the title card. What is around the cover (the glow, the ring) is left out. Made for instrumentals; lyrics, where there are any, stay where they are |
| `--title-stays` | with `--full-picture`: the title and the by-line stay the whole song, whatever `--title-for` is, down to the left above the wave; `--title-x`, `--title-y` and `--title-scale` move and size them |
| `--title-for SECONDS` | how long the title and the by-line stay after the title card, before they fade away: 0 not at all, the card fades out where it is (default: the whole song; 0 with `--full-picture`, where a title that stays is low at the left) |
| `--camera-drift`, `--camera-drift-speed` | the background is filmed by a camera that wanders slowly over it: how far, 0 (stands still, the default) - 3 times, and how fast (0.1 - 5 times, default 1). What lives in the picture moves with it, and so do the rain, the snow, the lightning and the fog; the cover, the title and the wave do not, nor what splashes and settles on them. With `--full-picture` the whole picture moves. The picture's edges never show: the camera is a little closer to have room |
| `--camera-zoom`, `--camera-zoom-to` | how close the camera is, 1 (all of the background, default) - 4 times, and where it has come to at the song's end, evenly from the first (default: it stays) |
| `--camera-x`, `--camera-y` | what it closes in on, 0 - 1 across and down the frame (default 0.5 and 0.5, the middle) |
| `--camera-push`, `--camera-push-at`, `--camera-push-length` | the camera closes in, faster and faster, towards a time where the song breaks loose and lets go there, on the kick close to it: how far, 0 (not, the default) - 3 times; where, one time or several like `36.4,1:24` (default: where `--wake` has all of the picture awake); and how long before it starts (0.5 - 120 s, default 8) |
| `--camera-punch`, `--camera-shake`, `--camera-sensitivity` | the camera jumps a little closer on each kick (0 - 4 times, default 0), and shakes for a moment on it, more where a push lets go (0 - 4 times, default 0); which kicks count, 0 - 1 (default 0.4) |
| `--scenes` | the video in scenes, each kind with a look of its own: `auto`, found in the music (`intro`, `calm`, `build`, `drop`, `break`, `end`), or said as time=kind: `0=calm,34.1=drop,77.5=break`. Any other word is a kind of your own. In the GUI Scenes under the timeline |
| `--scene-looks` | what is other in each kind of scene than in the rest of the video, any options by their names: `'{"drop": {"camera-punch": 2, "rain": 0.5}}'`, or a file with that. A kind named there has only that; the others have the usual look for their kind. In the GUI "Change its look" |
| `--scene-change`, `--scene-change-length` | how a scene comes in: `fade` (default), `cut`, `flash` or `black`, and how long that takes, 0.05 - 10 seconds (default 1.5). In a look: for that kind; a drop comes with a flash unless its look says other |
| `--scene-camera` | how long the camera takes to go over from the view of the scene before to that of one that fades in, 0 - 20 seconds (default 3), from where that starts to fade in: a zoom, where it would else be one picture fading into a larger one. 0: it does not. In a look: for that kind |
| `--cover-x`, `--cover-y`, `--cover-zoom` | which part of its picture or video the cover is cut from: 0 the left or top end, 0.5 the middle (default), 1 the right or bottom end, and how much it is enlarged first (1, the default: as much as the shape takes, to 8). A 16:9 video as a 1:1 cover of its right end: `--cover-aspect 1:1 --cover-x 1`. Ring colours, the record's label and the edge colours follow the part shown; the background is made from the whole picture |
| `--cover-size` | the tallest the cover gets, as part of the frame's height (default 0.62) |
| `--cover-width` | the widest it gets, as part of the frame's width (default 0.44), so a wide cover leaves room for the lyrics |
| `--cover-shadow N` | darkness of the shadow under the cover, 0 (none) - 1 (default 0.55) |
| `--cover-shadow-size PX`, `--cover-shadow-y PX` | how far the shadow spreads (60) and how far below the cover it falls (18; below 0 above it), px at 1080p, grown with the frame |

The cover is as large as fits both limits: a 16:9 video is 845 x 475 px at 1080p, a 9:16 one
377 x 670 (`--cover-size 0.8` makes a tall one larger). Ring, bars, glow and shadow follow the shape;
the ring keeps the spacing of its bars, so a wide or tall cover gets a few more than the 4 per band of
a square one.

```sh
python3 mvg_drum.py songs/<id>-<title> --cover clip.mp4 --cover-fade 0.5 --glow --spectrum ring
python3 mvg_drum.py songs/<id>-<title> --cover clip.mp4 --cover-aspect 1:1 --cover-loop pingpong
python3 mvg_drum.py songs/<id>-<title> --cover clip.mp4 --cover-aspect 1:1 --cover-x 0.8 --cover-zoom 1.3
python3 mvg_drum.py songs/<id>-<title> --background loop.mp4 --background-blur 0 --background-darken 0.1
```

A background video of its own (`--background`) is written as pictures the same way, in the frame's
size: sharp ones (`--background-blur 0`) take about 0.2 - 0.5 MB per frame of its loop, blurred ones
a fifth of that, and no more of it is written than the song is long.

Costs of a cover video: the pictures take about 0.2 MB per frame of the loop in the temporary folder
(60 MB for 10 s at 30 fps; no more of the video is used than the song is long; `TMPDIR=/path` puts
them elsewhere), and a moving background means every frame is drawn anew in full, which made
rendering about a third slower in a test. Glow, stars and bokeh keep the colours of the video's first
frame.

## Editing the lyrics

The first run writes `songs/<id>-<title>/lyrics.txt` from Mureka's lyrics; while it is there it is used
instead of them, and later fetches never overwrite it. One line per lyric line:

```
[Verse 1]
0:26.84 - 0:29.60    The first line of the verse
0:31.20              The end may be left out, the drum works it out
[Pre-Chorus]
0:44.48 - 0:47.36    ...
```

Times as `m:ss.cc` (or plain seconds), `[Section]` lines start sections (a little more turn and the
break dots), `#` lines are comments. Lines it cannot read are named and left out. Delete the file to
go back to Mureka's lyrics, or use `--mureka-lyrics` once. `--lyrics FILE` takes another file (this
format or `.lrc`), `--lyrics-offset 250` moves every line 250 ms later (minus: earlier).

The `;` Mureka puts in lyrics as pause marks is left out on screen, like MurekaPlayer's setting: a
`;` and the spaces around it become one space (`lyrics.txt` keeps them). `--keep-semicolons` shows
them.

Lines wider than the panel shrink to fit, down to `--fit-min` (default 0.6) of the size; a line still
too long ends in "...", better split it into two timed lines. The title wraps to two lines and then
shrinks.

## Opening and end

Viewers decide in the first seconds whether to stay, and YouTube's retention report looks at the first
30 seconds, so the opening stays short and the song starts at once:

- `--fade-in` (default 1 s): in from black, the music plays from the first frame
- Intro card, on by default (`--no-intro` turns it off): a title card over the song's first seconds
  while the music plays (title, the creator's round picture and name; `--intro "Lyric video"` adds a
  small line under it). In its last 1.4 s the title and artist slide and shrink to their places in
  the layout (cubic ease in and out) while the small line fades and the cover, spectrum and lyrics
  fade in. The card breaks a long title at the same words as the layout, so the layout's own title
  and artist take over in one frame when the slide lands, without a visible change. A crossfade
  there would dim the title: two half transparent copies of the same text add up to less than one.
  `--intro-length` (default 4 s); it always ends 1.5 s before the first sung line and is left out
  when that leaves less than 2 s. `--intro-saturation` (0 - 3 times) and `--intro-vibrance` (-2 - 2)
  give the background other colours under the card than it has after it, each as
  `--background-saturation` and `--background-vibrance` unless said: a grey or pale picture under
  the title that takes colour as the song's layout comes in, or the other way. `--intro-blur`
  (px at 1080p, 0 - 100) and `--intro-darken` (0 - 1) do the same for its blur and darkening,
  each as `--background-blur` and `--background-darken` unless said: the picture sharp and bright
  under the title, going soft and dark behind the cover and lyrics. Where any differs, the look
  goes over to the background's own in that same last stretch, with the same ease in and out (the
  two pictures are mixed, so a blur comes in as a mix of sharp and soft rather than growing). The background is then made twice, with each set of colours, and the two are
  mixed: for a still picture that is one more picture, for a moving background a second set of
  its pictures. "Title card blur", "Title card darken", "Title card saturation" and "Title card vibrance" under Opening and end in the GUI
- `--fade-out` (default 3 s): picture to black and the song faded out at the end

`--time` shows the song's time as up to three stamps, comma separated: `elapsed` (1:23), `remaining`
(-2:20) and `total`, the song's length (3:43). `--time elapsed,remaining,total` shows all three: elapsed
at the left end of a row, the total in its middle and remaining at its right end.

For all stamps together: `--time-position bottom|top|cover` is the row they are on, along the frame's
bottom (default) or top edge, or under the cover; `--time-size` is the text size in px at 1080p (default
28); `--time-x PX` moves the stamps at the row's ends in from the sides (both towards the middle; less
than 0: towards the edges) and `--time-y PX` moves all of them down (less than 0: up).

Each stamp can also be placed by itself, with the same five options under its own name, here for
`elapsed` (`--remaining-...` and `--total-...` work alike):

- `--elapsed-position bottom|top|cover`: a row of its own, when another than `--time-position`
- `--elapsed-align left|center|right`: where on its row it is (default: elapsed left, total center,
  remaining right)
- `--elapsed-x PX`, `--elapsed-y PX`: moved right and down from there, px at 1080p (less than 0: left, up)
- `--elapsed-size PX`: a text size of its own, when another than `--time-size`

So `--time elapsed,total --total-position cover --total-size 40` keeps elapsed in the bottom corner and
puts a larger total under the cover. With `--spectrum wave --wave-progress`, elapsed and remaining make
a progress bar with its times at the ends.

There is no silent pre-roll before the music on purpose. Fades apply whenever a render starts at the
song's start or ends at its end, so `--duration 8` shows the opening as it will be.

## A quick look: snapshots

`--snapshot SECONDS` writes the one frame at that time into the song as a PNG and stops, in a few
seconds, to try settings without rendering:

```sh
python3 mvg_drum.py songs/<id>-<title> --glow --spectrum ring,wave --snapshot 75 -o look.png
python3 mvg_drum.py songs/<id>-<title> --snapshot 75 --size 1280x720
```

Without `-o` it is `snapshot.png` in the song folder. The analyser and the stars are run through
every earlier frame without drawing, so levels, auto gain and stars are where the full render has
them. The drum is shown at rest (a roll that would be under way is finished), and of a cover video
only the picture of that frame is read, without a `--cover-fade` blend. A smaller `--size` is
quicker and shows the same layout: everything scales with the frame.

## Thumbnail

```sh
python3 mvg_poster.py songs/<id>-<title>
python3 mvg_poster.py songs/<id>-<title> --layout full,split,title
```

writes `poster.jpg` in the song's folder: 1280x720, a JPEG at the best quality under YouTube's 2 MB.
Several layouts write `poster-<layout>.jpg` each, ready for YouTube Studio's thumbnail test, which
shows up to three to different viewers and keeps the one that brings the most watch time.

What it is made to follow, from YouTube's own tips and thumbnail designers:

- one subject and one block of large text, few colours, strong contrast
- a few words: the title by default, `--text` for other words (3 to 5 read best)
- nothing that matters in the bottom right corner, where YouTube shows the video's length; the
  creator's picture sits at the bottom left, the same place on every thumbnail of the channel
- readable on a phone, where a thumbnail is about 168x94 pixels

| Option | What it does |
|---|---|
| `--align auto|left|center|right` | the words' lines, wrapped, lined up on the left, in the middle or on the right; auto (default) as the layout has them |
| `--layout full` | the picture fills the frame, the title over it at the top (`--text-position bottom`: along the bottom, clear of the length) |
| `--layout split` | the sharp cover on the right, the title on the left, the blurred cover behind |
| `--cover-radius PX` | split layout: how round the cover's corners are, 0 square - 270 a circle (10) |
| `--cover-size PART` | split layout: the cover's side as part of the picture's height, 0.2 - 1.2 (0.76). It grows and shrinks around its middle; the words stay as they are |
| `--cover-right PX`, `--cover-down PX` | split layout: the cover moved from its place, px of 1280x720 (less than 0: left, up). The words stay where they are |
| `--cover-shadow N`, `--cover-shadow-size PX`, `--cover-shadow-distance PX` | split layout: the cover's shadow, its darkness 0 - 1 (0.6), spread (30) and how far it falls (10), away from `--light` |
| `--layout title` | the title alone, as large as it goes, over the blurred cover |
| `--style bold` | solid colour, thick outline and a block shadow (default); `neon` a glowing tube, `glow` warm white in a coloured halo, `clean` white with a soft shadow |
| `--color #rrggbb` | the title's colour; by default the cover's most colourful patch made vivid (for neon and glow the opposite hue when that patch is the colour of the whole picture) |
| `--fill-color #rrggbb` | the letters' own colour where the look has one: neon's tube core, glow's letters, clean's letters (bold's letters are `--color`) |
| `--edge-color #rrggbb` | bold: the outline and block shadow (default the letters' colour, darker); clean: the shadow (black) |
| `--text`, `--line`, `--caps` | other big words, a short line above them such as "Lyric video", capitals |
| `--arch BEND` | the big words along an arc: 0 - 1 like a rainbow, the ends lower (0.4 is gentle), 0 - -1 like a smile. With `--lines 1` the title stays one arched line |
| `--lines N` | at most this many lines of big words, 1 - 4 |
| `--rows N` | the big words on exactly this many rows, 1 - 4: the breaks fall between the words where the rows come out most alike in width, so the words are as large as that many rows let them be. A title of fewer words has a row for each word. Without it the words take as few lines as they fit best in, `--lines` at most. In the GUI "Rows" |
| `--text-scale PART`, `--text-x PX`, `--text-y PX` | the big words' size as part of the largest that fits (0.3 - 2), on the lines they have at their largest; above 1 they reach past the room the layout has for them. And moved right and down from their place, px of 1280x720. In the GUI "Move right" and "Move down" reach across the whole picture (1200 px either way, 700 px up or down), and the words are dragged and sized on the thumbnail itself; for the title along the bottom of a full picture `--text-position bottom` ("Words at: Bottom", with the other settings of the words) is the nearer way, as the darkening behind the words goes with it |
| `--artist NAME`, `--no-artist` | the "by" line's name, or none |
| `--artist-position` | where the "by" line goes: `below` or `above` the big words (default below), `avatar` beside the creator's picture, or a corner (`top-left`, `top-right`, `bottom-left`, `bottom-right`; bottom-right is under YouTube's length badge) |
| `--artist-size PX`, `--artist-x PX`, `--artist-y PX` | its text size, and moved from its place (over or under the big words it moves alone) |
| `--artist-weight N`, `--artist-caps`, `--artist-color #rrggbb` | the "by" line's weight (700, bold), in capitals, its colour (white) |
| `--artist-shadow N`, `--artist-shadow-color`, `--artist-shadow-size PX`, `--artist-shadow-distance PX` | its shadow: darkness (0.85), colour (black), softness and how far it falls away from `--light` (by default as soft as the text is large, a little straight down) |
| `--artist-font NAME` | the "by" line's typeface (Noto Sans). The name itself is the song's creator at Mureka unless given with `--artist` |
| `--no-avatar`, `--avatar-size PX`, `--avatar-position` | the creator's round picture: none, its size (122), its corner (`auto`: bottom left, top left when the words take the bottom) |
| `--avatar-right PX`, `--avatar-down PX` | the creator's picture moved from its corner, px of 1280x720. The words keep the room they have with it in its corner; a by-line beside it goes with it |
| `--avatar-zoom ZOOM`, `--avatar-x %`, `--avatar-y %`, `--avatar-mirror` | the picture in its circle: below 1 shows more of it (its edge fades into `--avatar-back #rrggbb`, by default the colour of its edges), above 1 comes closer; moved, and mirrored to face the other way |
| `--ring-style`, `--ring-color #rrggbb`, `--ring-width PX` | the ring around it: `glow` (default), `solid`, `metal` (shaded as lit), `none`; its colour (the words' colour or the cover's) and width (5) |
| `--ring-light STRENGTH` | a metal ring's light, 0 flat - 1 dark against bright (0.7) |
| `--title-light STRENGTH` | the big words lit from `--light`, a hint of depth: a highlight on the letters' edges facing it and a shade on the far ones, 0 (none, default) - 1 |
| `--light DEGREES` | where the light comes from, 0 top, 90 right (315, top left): shades a metal ring, and shadows of the ring and of the bold look fall the other way |
| `--cover FILE`, `--at SECONDS` | another picture, or a picture from a video at a moment (default the song's cover picture). A picture made for the thumbnail in 16:9 fills the full layout without being cut |
| `--x`, `--y`, `--zoom` | full layout: which part of the picture shows, and how close |
| `--dim` | how much the picture behind the text is darkened, 0 - 1 (0.45) |
| `--font NAME`, `--font-file FILE` | the title's typeface: an installed one by name, or a font file of your own |
| `--size 1920x1080` | larger, still 16:9. Sizes and moves in px are always px of 1280x720 and grow with the frame |
| `--badge 3:43` | draws YouTube's length badge, to see what it covers; for checking, not for upload |

The title is set in tall, heavy type: the first installed of Anton, Barlow Condensed, Archivo Black,
Barlow and Noto Sans. On Alpine `doas apk add font-barlow font-noto-extra` gives Barlow and Noto's
heavy weights; any other font works with `--font` or `--font-file`, and the front end shows them
all as samples to choose from.

## Quality and codec

`-q low|normal|high|max` (default `max`) sets the frames handed from Chromium to the encoder (JPEG
88 / 92 / 97, lossless PNG at `max`), the encoder's quality and a little grain on the background
against banding. `--codec hevc|av1|h264` (default `hevc`) picks the codec; each uses the GPU's encoder
(VAAPI) when a one-frame test encode works, else the CPU's:

| Codec | GPU (VAAPI) | CPU | Bits | Size at the same quality (measured, 10 s at `max`) |
|---|---|---|---|---|
| `hevc` (default) | hevc_vaapi, Main10 | x265 | 10 | 6.6 MB, 43 % of h264 |
| `av1` | av1_vaapi | SVT-AV1 | 10 | 5.1 MB, 33 % of h264 |
| `h264` | h264_vaapi | x264 | 8 | 15.3 MB, plays everywhere |

HEVC and AV1 measured SSIM 0.994 against the h264 render: no visible difference. 10 bit keeps the
dark gradients free of banding. YouTube takes all three. For a file to send around, `h264` plays on
anything; HEVC does not play in every browser (Firefox and Chromium on Linux often not).

Settings per level (CPU: CRF / preset, GPU: QP; AV1 on the GPU: quantiser index 0 - 255):

| | h264 | hevc | av1 |
|---|---|---|---|
| low | 23 veryfast / QP 26 | 26 fast / QP 27 | 40 p10 / 150 |
| normal | 18 veryfast / QP 21 | 22 fast / QP 22 | 34 p9 / 120 |
| high | 15 medium / QP 17 | 19 medium / QP 18 | 29 p8 / 95 |
| max | 11 slow / QP 13 | 16 medium / QP 14 | 24 p7 / 70 |

`--crf`, `--qp`, `--preset` and `--bits 8|10` override single values; `--encoder cpu|vaapi` forces one.

The workers' parts are MPEG-TS for h264 and hevc (MP4 for av1), so every part carries its encoder's
parameter sets in the stream. With MP4 parts only the first part's sets survived the join, and the
GPU's HEVC parts decoded as garbage after each join ("CABAC_MAX_BIN" errors about every 28 s on a
3:44 song with 8 workers). Check a file with `ffmpeg -v error -i video.mp4 -f null -`: no output, no
errors.
A codec the GPU and the ffmpeg build cannot encode falls back to h264.

## Clean the sound

A song's sound can be cleaned of the metallic shimmer and harsh tones that AI made and strongly compressed
music can have, with [EasyAudio](https://github.com/lichess12345/EasyAudio) as the command `easyaudio-cli`:
[extra/README.md](extra/README.md) tells how to build it.

- **In the GUI**: Video tab, The music, Clean the sound. Choose a preset and how much of it, press Clean the
  sound; a song takes less than half a minute. The video and the player have the cleaned sound then. Untick Use
  the cleaned sound, also while it plays, to compare. Hear what was removed plays only the difference: cymbals
  or voice in it mean that too much is taken.
- **On the command line**: `python3 mvg_clean.py songs/12345-my-song`, with `--preset NAME` and `--amount 0.6`
  for a part of it, then `mvg_drum.py` with `--sound cleaned`. `mvg_clean.py --presets` lists the presets,
  `mvg_clean.py --use COMMAND` keeps where `easyaudio-cli` is when it is not on the PATH.

The usual preset is Full Mix Gentle, a light touch. The song's own audio stays as it is, the cleaned one is
kept beside it in `cleaned/`, as long and in time with it. The picture goes by the song's own in both cases:
the lyrics, the beats and the stems need not be found anew. A song whose audio is replaced has to be cleaned
again.

## Stems

A song can be split into its stems, the drums, the bass, the vocals, the guitar, the piano and all the rest,
by a stem separator installed on this computer. They are kept in `stems/` in the song's folder.

- **In the GUI**: Video tab, The music, Stems. Choose the program and its model, press Split into stems. The
  bar tells how far it is and about how long is left; the page can be closed meanwhile. Each stem has a
  button to listen to it, and one with next to nothing in it says so.
- **On the command line**: `python3 mvg_stems.py songs/12345-my-song`, with `--with PROGRAM` and `--model
  MODEL` for this once. `mvg_stems.py --programs` lists what there is here, `mvg_stems.py --use PROGRAM
  --model MODEL` chooses for all songs from now on.

| Program | What it is |
|---|---|
| `demucs-rs-cpu` | [demucs-rs](https://github.com/nikhilunni/demucs-rs) built with `--features cpu`, as the command `demucs-cpu` |
| `demucs` | [Demucs](https://pypi.org/project/demucs/), the Python one |
| `audio-separator` | [audio-separator](https://pypi.org/project/audio-separator/) |
| `demucs-rs` | demucs-rs as it is, on the graphics card (Vulkan) |
| `own` | any other: `mvg_stems.py --own "my-separator {in} {out} {model}"` |

`auto`, the default, takes the first of them there is. The models are `htdemucs_6s` (all six stems, the
default), `htdemucs` (without guitar and piano) and `htdemucs_ft` (the same, better and slower). The choice is
kept in `~/.config/mvg/stems.json`, where `commands` can say where a program is, for one that is not on the
PATH or has another name: `{"commands": {"demucs-rs": "/opt/demucs/bin/demucs"}}`.

What a program makes is checked before it is kept: some graphics cards and drivers count wrong and give loud
noise in place of stems, without an error. The song's old stems stay then. Stems made elsewhere can be put in
`stems/` by hand, as files with `drums`, `bass`, `vocals`, `guitar`, `piano` or `other` in their names.

What goes by the stems, each `mix` (the whole song) unless said. In the GUI they are in the settings' group
Stems, and Melody of beside a pair of the beat lights' boxes:

| Option | What it is for |
|---|---|
| `--drums-from drums` | the kicks, snares and hi-hats are found in the drums alone, for all that goes by them: what else is in the song is not taken for a drum |
| `--beats-tune-from guitar`, `--beats-2-tune-from vocals` ... | the melody the beat lights and the music notes among them go by, for each pair of boxes: the guitar's notes come out of the guitar in the picture, the singer's out of the singer |
| `--notes-from piano` | the music notes on the staff (`--panel notes`) |
| `--spectrum-from vocals` | what the spectrum shows, with `--spectrum` and `--panel visualizer` |
| `--glow-from vocals` | the glow, the pulse on the bass and the stars go by how loud a stem is, not by the song's bass |
| `--carvings-follow stem-other`, and `--layer-1-follow` ..., `--strands-cool`, `--strands-warm`, `--living-lights-cool`, `--living-lights-warm` | the parts of the picture move or light up by how loud a stem is |

The notes, the beats and the loudness of each stem are found when the song is split, and kept beside it. For a
song without the stem that is asked for, the whole song is used and a line says so, so presets work for both.

## Effects (all optional, off by default)

| Option | |
|---|---|
| `--fx stars` | slow warp of stars out from behind the cover, a little faster with the bass |
| `--fx bokeh` | soft out of focus lights in the cover's colours drifting up, brighter with the music |
| `--fx spores` | motes of light that leave the picture's own lights, rise, sway and fade out, each in the colour of the place it left; every kick of the music pushes them on and lights them up for a moment. They come from the bright, strongly coloured parts of the background as it is shown (the ones `--living-lights` lights up: how much counts is `--living-lights-reach`, kept out what `--living-lights-mask` covers; of a background video, those of its first picture) |
| `--fog` (or `--fx fog`) | fog that drifts into the picture along a path: large and near where the path starts, it follows the path getting smaller and slower, as what moves away does, and thins out where it ends. It is one flowing whole, thick in places and thin in others, that billows and runs together as it goes, and it is where the path's ends are shown to be, from within the start's ring to the end's. The picture's own lights show through it, so it seems to pass behind and around what glows. In the GUI under Weather, Fog (its settings below say `--fx fog`, which `--fog` is too) |
| `--fx stars,bokeh` | several together: the fog lowest, then the bokeh and the spores, the stars on top (the cover's own fog and spores are over the cover). In the GUI "Moving background" has a button for each |
| `--glow` | halo behind the cover breathing with the bass, a 1-2 % pulse of the cover on kicks. The halo is the cover's own square blurred (two Gaussian passes, a short bright one and a long faint tail), so it fades out evenly all round with no edge. It is light added over what is behind the cover, the cover's shadows included: the shadows darken the spectrum and the background, not the halo |
| `--glow-smooth` | with `--glow`: 0 lively to 1 calm (default 0.75): how slowly the halo and the pulse follow the music; the halo swells in about 0.25 s and fades over about 0.5 s at the default |
| `--glow-react` | with `--glow`: how much the halo breathes with the bass's ups and downs, 0 - 1 (default 0.7). What is shown is where the halo's strength is between the least and the most it has been in the last seconds, so it moves also through a song whose bass never lets up, where it kept to one strength. 0: by how strong the bass is, as before |
| `--glow-opacity`, `--glow-size`, `--glow-color` | with `--glow`: how strong the halo is (0 - 3 times), how far it reaches (0.2 - 4 times) and its colour (default: the cover's strongest) |
| `--glow-colors` | with `--glow`: the halo's colours. `one` (default): `--glow-color` all round. `cover`: each part of the halo the colour the cover has at its edge there, made vivid, so the halo carries the picture on outwards, with other colours on every side, and changes with a moving cover. `own`: several colours of one's own. In the GUI "Glow colours": One, Cover (from the cover's edges), Own (colours of one's own) |
| `--glow-color-2`, `--glow-color-3`, `--glow-color-4`, `--glow-turn` | with `--glow-colors own`: more colours besides `--glow-color`. Those given go round the halo in turn, clockwise from the top, each running into the next: two are above and below, four above, to the right, below and to the left. `--glow-turn` turns them round, degrees |
| `--no-pulse` | with `--glow`: the cover stays still, only the halo moves |
| `--pulse` | the cover pulses on kicks without `--glow` as well. In the GUI the pulse is the part "Cover pulse" under Background effects, with one switch, "Cover pulses on kicks": on with the glow unless turned off, off without it unless turned on |
| `--pulse-size` | with `--glow`: how far the cover grows on a kick, 0 - 10 times (default 1: 1.6 % at the strongest kick; 3 is clearly seen) |
| `--pulse-on` | with `--glow`: what the cover's pulse follows. `bass` (default): every jump of the bass over where it has been of late; in a song whose bass never lets up the cover then rather stays a little larger than it pulses. `kicks`: the kick drum's beats as found in the music, the ones the beat lights show: a clear jump on each kick and nothing between. The music is gone through for them once (kept in `analysis.json`). In the GUI "Cover pulse, follows": Bass, Kick drum |
| `--pulse-sensitivity` | with `--glow`: 0 - 1 (default 0.5). With `--pulse-on kicks` which kicks count, as `--beats-kick-sensitivity`: lower only the clear ones. With `bass` how large a jump counts: lower only the largest, higher smaller ones too |
| `--pulse-smooth` | with `--glow`: how slowly the pulse follows, 0 a quick jump - 1 calm (default: as `--glow-smooth`) |
| `--living-lights` | the picture's own lights come alive. What is bright and strong in colour in the picture and stands out from what is around it (lamps, neon, a fire, anything that glows; not a bright sky or haze, which is bright all over) is found once, and lit up further in time with the music, with light spreading around it: the lights of the picture itself flare on the beats and sink back. Nothing is laid over the picture but light where it has light already. In the GUI "The picture's lights come alive" under Background effects, with the part "Living lights" |
| `--living-lights-on` | with `--living-lights`: `background`, `cover` or both as `background,cover` (default both). The background goes by how it is shown: blurred, as it is unless said, its lights are soft swells of colour; shown sharp (`--background-blur 0 --background-darken 0`) each light is lit for itself. Light added over the whole frame costs render time, as the glow does: with the background's lights a render takes nearly half again as long, with the cover's alone hardly longer. A video's pictures are looked at one by one as they come, which takes longer still |
| `--living-lights-cool`, `--living-lights-warm` | with `--living-lights`: what the cool lights (green, blue, violet) and the warm ones (red, orange, yellow) each follow: how loud a stem of the song is (`stem-vocals` and the others, see Stems), `kick`, `snare` or `hat`, that drum's beats as found in the music (the ones the beat lights show; kept in `analysis.json`), `bass`, how strong the bass is, or `none`. Default: cool on the kick, warm on the snare. A picture whose lights are all of one kind follows one of them only: set both to the same for all its lights on one drum |
| `--living-lights-strength`, `--living-lights-glow` | with `--living-lights`: how much light a beat adds, 0 - 3 times (default 1; from about 2 the lights burn out to white on strong beats), and how far the light of a strong beat spreads around a lit part, 0 - 3 times (default 1; 0: only the part itself) |
| `--living-lights-reach` | with `--living-lights`: how much of the picture counts as its lights, 0 - 1 (default 0.5): lower only the brightest, strongest colours, higher dimmer and paler parts too |
| `--living-lights-sensitivity`, `--living-lights-fade` | with `--living-lights`: which of a drum's beats count, 0 - 1 (default 0.5, as `--beats-kick-sensitivity`), and how slowly a light sinks back after a beat, 0 a flash - 1 a slow afterglow (default 0.5, about a third of a second) |
| `--living-lights-mask` | where in the frame the picture's lights are left alone: a picture of any size, stretched over the frame, dark where bright parts are not to count (black painted over them on a white copy of the frame). A bright spot under the dark is then no light of the picture's, and what is left decides how bright a light has to be. In the GUI "Paint the lights' mask" under the preview: a brush (fine, medium, wide) paints over the preview, Erase or Shift takes paint away, Invert turns the mask round (on an empty one: everything painted out, to then erase only the places whose lights are to count), "Clear the mask" takes all of it away; the mask is kept with the song, not in presets, as `COLSxROWS:BASE64`, a bit for each place row by row, which the option takes as well |
| `--living-lights-add` | where in the frame there is light whatever the picture shows: a picture of any size, stretched over the frame, black where nothing is added and the brighter the more light a place gets on top of what was found there (white: a full light, like the picture's strongest). For a part that is to glow, send out spores and show through the fog but is too dim, or too large and even, to count by itself: a big dim cap among small bright ones. It comes on top after `--living-lights-mask`, so with everything masked out only what is painted here is light. In the GUI the same brush under "Paint the lights' mask": "Paints" chooses between Keep lights out (red) and Add light (green), "Light" how much the brush adds (15 - 100 %; a place gets what the brush has, so painting over with less takes it down), Erase or Shift takes it away, "Clear the added light" all of it. Kept with the song as `COLSxROWS:BASE64`, a byte for each place row by row, which the option takes as well |
| `--wake SECONDS` | the picture is all but black as the song starts and wakes up part by part, and at this time of the song all of it is there at once, with a flash: where the song breaks loose (a kick within 0.3 s of it is what it comes on). 0 (default): there from the start. In the GUI under Living picture, Waking up |
| `--wake-1-mask` ... `--wake-4-mask` | with `--wake`: where in the frame the parts are that wake first, second, third and fourth: pictures of any size, stretched over the frame, light there and dark elsewhere. What is bright under the paint comes alight, and it fades out towards the paint's edge. With none given the parts are found by how bright they are, the brightest first. In the GUI "Paint what wakes" under the preview. While painting any mask there, the scroll wheel zooms in on the picture about the pointer (up to 8 times), and dragging with the middle or the right button, or with Alt held, moves it |
| `--wake-1-at` ... `--wake-4-at` | with each part's mask: when it wakes, in seconds (default: the parts spread evenly from `--wake-start` to `--wake`) |
| `--wake-start`, `--wake-fade` | with `--wake`: when the first part wakes (default: when the opening is over, the title card gone or, without one, the fade in from black) and how long a part takes to come alight (0.1 - 30 s, default 2.5) |
| `--wake-dark`, `--wake-flare` | with `--wake`: how dark what still sleeps is, 0 - 1 (default 0.94), and how much brighter than itself a part is as it has come alight, and all of the picture as it is all there, 0 (no flash) - 3 times (default 0.6) |
| `--wake-on` | with `--wake`: `background`, `cover` or both as `background,cover` (default both) |
| `--carvings` | the lines cut in a thing in the picture (a carved staff, runes, an engraving) glow like embers, and the glow runs along the thing with the sound, as if the sound went through it: how strongly, 0 (off, the default) - 3 times. It needs `--carvings-mask`, and a picture with lines to be seen: a blurred background has none. In the GUI under Living picture |
| `--carvings-mask` | where in the frame the thing is: a picture of any size, stretched over the frame, light there and dark elsewhere. Roughly is enough, the paint is pulled in to the edges in the picture. What is painted over the cover counts for the cover, the rest for the background. In the GUI "Paint the carved thing" under the preview |
| `--carvings-on` | with `--carvings`: `background`, `cover` or both as `background,cover` (default both) |
| `--carvings-follow`, `--carvings-sensitivity` | with `--carvings`: what the glow follows: `drone` (120 - 400 Hz, where a didgeridoo's or another low instrument's drone is, the default), how loud a stem of the song is (`stem-drums`, `stem-bass`, `stem-vocals`, `stem-guitar`, `stem-piano`, `stem-other`, see Stems), `bass`, `mids`, `highs`, a drum's beats (`kick`, `snare`, `hat`; which of them count is the sensitivity, 0 - 1) or `none`, always lit. A band is shown by where it is between the quiet and the loud it has in the seconds around, so a drone that never stops still moves |
| `--carvings-way`, `--carvings-travel` | with `--carvings`: which way the glow runs along the thing, the way it is longest: `forward` (left to right, the default), `back`, `out` from the middle or `in` from the ends; and how many seconds it takes from end to end, 0 (all at once) - 10 (default 0.8) |
| `--carvings-lines` | with `--carvings`: what glows, the `ridges`, brighter than what is close around them (default), or the `grooves`, darker, which lights more of the thing |
| `--carvings-rest`, `--carvings-glow` | with `--carvings`: how much the lines glow when nothing is heard, 0 - 1 (default 0.12), and how far the light spreads around them, 0 - 4 times (default 1) |
| `--carvings-color`, `--carvings-color-2` | with `--carvings`: the glow's colour (default #ff7a1e) and its colour at the thing's other end, one running into the other along it (default: the same) |
| `--echoes` | a figure in the picture throws ghosts of itself on the beats: copies of its shape in light that slide out from behind it to both sides, a colour for each side, and fade: how bright, 0 (off, the default) - 3 times. It needs `--echoes-mask`. In the GUI under Living picture, Ghosts on the beat |
| `--echoes-mask` | where in the frame the figure is: a picture of any size, stretched over the frame, light there and dark elsewhere. All of the figure and a little around it: it is cut out of that by its colours against those close around it. What is painted over the cover counts for the cover, the rest for the background. In the GUI "Paint the figure with ghosts" under the preview |
| `--echoes-on` | with `--echoes`: `background`, `cover` or both as `background,cover` (default both) |
| `--echoes-follow`, `--echoes-sensitivity` | with `--echoes`: the drum whose beats throw them, `kick` (default), `snare` or `hat`, and which of its beats count, 0 - 1 (default 0.5): lower only the clear ones |
| `--echoes-copies`, `--echoes-distance`, `--echoes-life`, `--echoes-grow` | with `--echoes`: how many ghosts to each side on a beat (1 - 6, default 2), how far they go in heights of the figure (0.05 - 4, default 0.6), how many seconds each is seen (0.1 - 5, default 0.8), and how much larger it has become by then (-0.5 - 2, default 0.1) |
| `--echoes-sides`, `--echoes-angle` | with `--echoes`: to `both` sides (default), only `back` (to the left) or only `forward` (to the right); and the direction in degrees, 0 straight to the sides (default), 90 up and down |
| `--echoes-color`, `--echoes-color-2` | with `--echoes`: the colours of the ghosts to the left (default #28b8ff) and to the right (default #ff4a2a) |
| `--strands` | lines of light in the picture (sound waves, strings, a net) move with the music: a wave runs along them, as high as what is heard is loud, and the picture behind them stays: how far, 0 (off, the default) - 4 times. It needs `--strands-mask`, and a picture that stands still, not a video. In the GUI under Living picture, Living sound waves |
| `--strands-mask` | where in the frame they are: a picture of any size, stretched over the frame, light there and dark elsewhere. What is thin and bright under the paint moves: not at all at the paint's edge, more the further in it is, so nothing is cut off there. More room about them lets them move further; keep off what is to stand still. In the GUI "Paint the sound waves" under the preview |
| `--strands-on` | with `--strands`: `background`, `cover` or both as `background,cover` (default both) |
| `--strands-cool`, `--strands-warm`, `--strands-sensitivity` | with `--strands`: what the blue and green ones follow (default `bass`) and the red and yellow ones (default `mids`), as `--carvings-follow`; and for those that follow a drum which of its beats count, 0 - 1 (default 0.5) |
| `--strands-way`, `--strands-length`, `--strands-speed` | with `--strands`: which way the wave runs: `out` from the picture's middle (default), `in`, `forward` (left to right) or `back`; how long it is, in parts of the picture's width (0.02 - 2, default 0.22); and how fast, in widths a second (0.02 - 4, default 0.3) |
| `--strands-glow`, `--strands-thick` | with `--strands`: how much brighter they are where the sound is (0 - 3 times, default 0.5), and how thick a line may be to count as one (0.3 - 5 times the usual, default 1): less where too much of the picture moves |
| `--layer-1` ... `--layer-5` | the layers of the music, each with a part of the picture that shows it: how much, 0 (off, the default) - 4 times. Each needs its mask, and a picture that stands still, not a video. In the GUI under Living picture, Layers of the music |
| `--layer-1-mask` ... `--layer-5-mask` | where in the frame each layer's part is: a picture of any size, stretched over the frame, light there and dark elsewhere; it fades out towards the paint's edge. In the GUI "Paint the parts of the layers" under the preview |
| `--layer-1-follow` ... | what each follows, as `--carvings-follow`. Unless said: 1 `bass`, 2 `drone`, 3 `mids`, 4 `highs`, 5 `kick`. These are bands of the sound and drums, not instruments: what sounds in the same band moves the same part. An instrument of its own is a stem: `stem-guitar` and the others (see Stems) |
| `--layer-1-does` ... | what each part does: `light` up, `sway` as seen in water, `swell`, or throw `sparks` from its bright places. Unless said: 1 `sway`, 2 and 3 `light`, 4 `sparks`, 5 `swell` |
| `--layer-1-color` ... | the colour of a part that lights up or sparks (default: the picture's own there) |
| `--layers-on`, `--layers-sensitivity` | with any of them: `background`, `cover` or both as `background,cover` (default both); and for those that follow a drum which of its beats count, 0 - 1 (default 0.5) |
| `--spectrum [bars\|wave\|ring]`, or several: `ring,wave` | `bars` under the cover (default), `wave` a mirrored glowing curve along the bottom (bass in the middle), `ring` bars radiating out of the cover's outline in stereo: the left channel on the left half (top middle round the left side to the bottom middle), the right channel on the right half, bass at the bottom middle, highs at the top middle, one gain for both so a louder channel looks louder. Several styles at once each get their own layer (wave at the back, then stars and ring, then bars); with `ring` the bars move below its reach |
| `--ring-mirror right\|left\|none` | which channel's half of the ring runs mirrored: `right` (default) bass at the bottom middle on both sides, `left` bass at the top middle on both sides, `none` both halves run the same way clockwise (left: bass at the bottom, right: bass at the top) |
| `--stars-speed`, `--bokeh-speed` | each moving background has its own speed: how fast the stars fly and how fast the bokeh's lights drift up, 0.1 - 3 times (default 1, calm). The spores' is `--spores-rise` and the fog's `--fog-travel`. In the GUI "Speed" in each effect's own part of Background effects |
| `--fx-speed` | the speed of all of them together, on top of each one's own (default 1): from before each had its own. Not in the GUI, where kept settings with it are turned into each effect's own speed |
| `--stars-count`, `--stars-size`, `--stars-size-random`, `--stars-opacity` | with `--fx stars`: how many stars (10 - 3000, default 360), how large (0.2 - 6 times), how unlike in size (0 all alike - 1 from a quarter to four times) and how much they show (0 - 1, default 0.75) |
| `--stars-react` | how much the stars' speed follows the music, 0 - 1 (default 1): they fly faster with the bass, nearly stand still where it is quiet, and jump ahead on each kick, which long trails show as trails growing and shrinking with the beat. 0: one even speed, set by `--fx-speed`, whatever the music does. In the GUI "Speed follows music" |
| `--stars-trail`, `--stars-trail-fade`, `--stars-shape` | a star's trail, 0 (a point) - 30 times the way it comes in a frame (default 1), how much it fades towards its end, 0 (as strong all along, default) - 1 (down to nothing), and the stars' shapes: `streak` (default), `round`, `spark` (four rays), or several of them comma separated, like `streak,round`: each star is then one of those, at random (`mixed` is all three). A round star and a spark have a tail behind them, a point at its end widening to the star, as long as `--stars-trail` says and fading as `--stars-trail-fade` says; none at a trail of 0. In the GUI "Shapes", a button for each |
| `--stars-x`, `--stars-y` | where the stars come from, moved right and down from the cover's middle, in parts of the frame's width and height (default 0, 0). In the GUI a ring named Stars marks the place in the preview and is dragged anywhere on the picture (a double click puts it back); "Show the stars' point" under the preview takes the ring away, the stars stay |
| `--stars-spread`, `--stars-spread-y`, `--stars-hole` | how wide they spread out from there, 0.2 - 4 times (default 1); how far up and down against across, 0.1 a flat band - 3 a tall one (default 0.75); and how far out the nearest begin, 0 - 1.5 (default 0.08) |
| `--stars-arc`, `--stars-direction` | out all around (360, default) or in a fan this many degrees wide, and where the fan's middle points: 0 to the right, 90 up (default), 180 to the left, 270 down |
| `--stars-color-1`, `--stars-color-2`, `--stars-color-mix`, `--stars-color-random` | the stars' two colours (default: white and the cover's light colour), how many have the second (0 - 1, default 0.25) and how far each may be towards the other one (0 the two only - 1 anything between) |
| `--spores-count`, `--spores-size`, `--spores-opacity`, `--spores-life` | with `--fx spores`: how many motes are in the air at a time (10 - 1500, default 140), how large (0.2 - 6 times), how bright (0 - 1, default 0.9) and how long each is in the air (1 - 30 s, default 6, each a little shorter or longer) |
| `--spores-on` | with `--fx spores`: where the motes are, `background`, `cover` or both as `background,cover` (default both). On the cover they leave the cover's own lights and stay within its picture, as many again. In each place they are as large and rise as far as the picture is shown large there, so they keep their size against the picture's things: small and short on the cover, which shows the whole picture small, and larger and further on a background zoomed in on (`--background-zoom`) |
| `--spores-rise`, `--spores-drift`, `--spores-push` | with `--fx spores`: how fast they rise (0 - 4 times: the spores' speed, "Speed, rising"), how far they sway and wander sideways (0 - 4 times) and how far each kick pushes them on upwards (0 - 4 times; 0: an even rise whatever the music does, and the music is not gone through for its kicks) |
| `--spores-blur` | with `--fx spores`: how blurred the background's motes are, in the px `--background-blur` is in, 0 - 100 (default: as the background is). Over a blurred background they are out of focus with it: larger, an even glow with no bright point, and fainter, so at the background's usual blur of 40 they are large and faint; `--spores-blur 0` keeps them sharp, as they were. The cover's motes are sharp, as the cover is. In the GUI "Blur on the background" |
| `--fog-amount`, `--fog-turbulence` | with `--fx fog`: how fine the fog is, 4 - 80 (default 22): low, a few large soft banks; high, many small wisps. And how much it billows, 0 - 3 times (default 1): how far it is pushed about as it goes and how fast it changes shape; 0 lets it slide along the path as it is. In the GUI "Fine wisps" and "Turbulence" |
| `--fog-soft` | with `--fx fog`: how soft the fog is, 0 - 6 times (default 1): how much it is blurred, so its wisps have no edges and run into each other. 0 leaves the fine lines that fine, wild or flat fog has; higher gives an even haze. In the GUI "Softness" |
| `--fog-mask` | with `--fx fog`: where in the frame the fog is, painted (a picture stretched over the frame, light where it is, or as the GUI paints it): there and nowhere else, however far from its path, soft at the edges; the path then says only which way it flows, how fast and where it thins out. So it can follow a puddle, a valley or a river in the picture. For the background and the cover alike, each where the paint is over it. In the GUI with the brush of the preview's masks, Fog goes here, in pale lilac |
| `--fog-opacity`, `--fog-travel`, `--fog-color`, `--fog-fade-end` | with `--fx fog`: how thick it is (0 - 3, default 0.5; more than 1 makes its thin parts thick too), how long it takes from the path's start to its end (3 - 60 s, default 14: the fog's speed), "Trip time" in the GUI, its colour (default: a pale tone of the picture's own light), and over how much of its path's end it thins out to nothing, 0 (thick to its very end) - 1 (default 0.25), "Thins out over its end" in the GUI |
| `--fog-from-x`, `--fog-from-y`, `--fog-to-x`, `--fog-to-y`, `--fog-bend-x`, `--fog-bend-y` | with `--fx fog`: the path, in parts of the frame's width and height. Its start, moved right and down from the middle of the frame a little above its bottom edge; its end, moved from the frame's middle; and its bend: where the path's middle is, moved from halfway between start and end (0, 0: a straight path). In the GUI "Show the fog's path" under the preview draws the path with a ring at each end and a point at its bend, to drag on the picture; a double click puts one back |
| `--fog-from-size`, `--fog-to-size`, `--fog-from-height`, `--fog-to-height` | with `--fx fog`: how large the fog is at the path's start and at its end, 0.3 - 10 times (default 1 each: half the frame's height across at the start, an eighth at the end; about 3.6 at the start is a 16:9 frame's width), and how high against that, 0.1 - 10 times (default: as high as wide, a circle; lower a flat bank, higher a tall one). Smaller at the end the fog goes away into the picture; the other way round it comes out of it. In the GUI the square at a ring's corner makes it wider and higher, each for itself: a circle stays one while the pointer goes out about as far across as up and down, and becomes an ellipse when pulled one way |
| `--fog-on` | with `--fx fog`: where the fog is, `background`, `cover` or both as `background,cover` (default both). On the cover it is in the cover's picture, cut off at its edges, goes by the cover's own lights and has a path of its own |
| `--fog-cover-amount`, `--fog-cover-turbulence`, `--fog-cover-soft`, `--fog-cover-opacity`, `--fog-cover-travel`, `--fog-cover-color`, `--fog-cover-fade-end`, `--fog-cover-behind-lights`, `--fog-cover-lights-soft`, `--fog-cover-lights-reach` | with `--fx fog` on the cover: how the cover's fog looks, each as the option without `cover` has the background's, and that unless given (the colour: `--fog-color`, else a pale tone of the cover's own light). In the GUI the Fog part has Background and Cover parts, a cover's setting left open showing same |
| `--fog-cover-from-x`, `--fog-cover-from-y`, `--fog-cover-from-size`, `--fog-cover-from-height`, `--fog-cover-to-x`, `--fog-cover-to-y`, `--fog-cover-to-size`, `--fog-cover-to-height`, `--fog-cover-bend-x`, `--fog-cover-bend-y` | with `--fx fog` on the cover: the path of the cover's fog, as the options without `cover` are the background's, in parts of the cover's width and height, the sizes against the cover's height. In the GUI it has rings and a bend of its own, on the cover |
| `--fog-behind-lights` | with `--fx fog`: how much the picture's lights show through, 0 - 1 (default 1: the fog is cut out where they are; 0: it lies over them like over all else). The lights are those `--living-lights` goes by (`--living-lights-reach`, `--living-lights-mask`; of a background video, those of its first picture) |
| `--fog-lights-soft`, `--fog-lights-reach` | with `--fx fog` and `--fog-behind-lights`: how the fog is cut out around the lights. How soft the edge is, 0 - 12 times (default 1; 0 a hard edge): softer, the fog thins out towards a light from further away and a glowing thing sits in the fog instead of in a hole in it, while small lights only show faintly through. And how much of the picture the fog stays clear of, 0 - 1 (default: what `--living-lights-reach` says): higher takes in the dimmer, paler parts around a light too, the whole of a glowing thing and not only its brightest part, without changing what the living lights light up or where the spores come from. In the GUI "Lights, soft edge" and "Lights, how much is kept clear" in the part Fog |
| `--fx-over-text` | effect strength over the lyrics, default 0.3 |
| `--fx-over-spectrum` | effect strength where the spectrum is drawn, 0 - 1 (default 1): how much of the stars or the bokeh shows through the ring around the cover, the bars and the wave. Below 1 the effect is cut out where the spectrum is, as it moves, all of it at 0, however see-through the spectrum itself is (`--spectrum-opacity`, the soft parts of the bars, the wave's filling): the ring as one band as far out as its bars reach, the bars and the wave by their shapes. In the GUI "Strength over spectrum" |
| `--ring-from edge\|center` | ring bars straight out from the cover's edge (default), or `center`: 3D beams in perspective, from deep behind the cover's centre, at the cover's depth where they leave its edge and coming nearer the viewer further out, so they widen, stretch and brighten outwards |
| `--ring-depth` | with `center`: strength of the perspective, 0.5 subtle to 2 strong (default 1) |
| `--ring-rest` | px at 1080p (default 5): how far a silent bar's tip sticks out past the cover's edge, so in silence the ring just peeks out from behind the cover; 0 hides silent bars completely. The bars start behind the cover, which hides their root |
| `--ring-offset` | with `--ring-from center`: px at 1080p (default 19) past the cover's edge where the 3D beams are at the cover's depth (nearer the viewer beyond it) |
| `--ring-shadow` | 0 - 1 (default 0.6): a soft shadow of the cover all round, darkening the bars where they come out from under it |
| `--ring-length` | how much a ring bar grows past its rest position at full level, px at 1080p (default 80); bars towards the lyrics stop short of them. With `--ring-from center` the perspective stretches them further (`--ring-depth`) |
| `--bands` | spectrum bands, 8 to 128 (default 48, 64 for the wave alone): bars under the cover, points of the wave; the ring has 4 bars per band. Few bands: wide calm bars, many: fine detail (the lowest bands of a 2048 point FFT are only 11 Hz wide, so past about 80 the bass bands repeat) |
| `--spectrum-color edge\|background\|gradient\|custom`, `--spectrum-color-1`, `--spectrum-color-2` | `edge` (default): ring and bars take the cover's colour where they leave it (192 samples per edge from a thin strip), made vivid (same hue, more saturation, a brightness that reads on the dark frame), so they read as the artwork carried on outwards; `background`: they take the background's colour where it shows just outside the cover instead (a strip round it, 96 samples per edge, dimmed with `--background-opacity`, made vivid the same way but only as far as there is colour in it: where the background is black or grey the bars are grey, not in a hue that a few levels between the channels happen to give), read from the picture the frame shows, so they follow a background that moves; with a `--background` of its own they then belong to it and not to the cover; `custom`: from `--spectrum-color-1` at the low bands to `--spectrum-color-2` at the high ones (the second unset: all in the first); `gradient`: the accent colour gradient. The wave keeps the gradient |
| `--spectrum-opacity` | opacity of the bars and the ring, 0 - 1, default 0.7; lower is more subtle |
| `--wave-height` | the wave's tallest peak, px at 1080p (default 236) |
| `--wave-progress [OPACITY]` | with `wave`: a lighter fill of the wave's area from the left showing how far the song has played, a progress bar with a line at its end; a strip of it stays visible under a silent wave. OPACITY 0 - 1, 0.35 when given without a value |
| `--no-wave-head` | no line at the end of the progress fill |
| `--wave-head-width PX`, `--wave-head-opacity N`, `--wave-head-height PX`, `--wave-head-color #rrggbb` | that line's width (3), opacity (twice the fill's), a height of its own instead of as tall as the wave where it stands, and its colour (a light tint of the wave's) |
| `--wave-color #rrggbb`, `--wave-color-2 #rrggbb` | the wave's colour, in place of the three colours made from the cover's strongest one: its line, the filling under it and the part played. With the second, the line runs from the first in the middle to the second at its two ends; the first alone gives a wave all in one colour |
| `--wave-fill-color`, `--wave-fill-opacity` | a colour of its own for the filling under the wave's line, with `--wave-progress` for the part not played yet, and how strong it is, 0 - 1, 1 solid (default: 0.35 where it has a colour, else a hint of the wave's own colour close to the line) |
| `--wave-progress-color` | with `--wave-progress`: a colour of its own for the part played so far (default: a light tint of the wave's colour) |
| `--wave-opacity` | opacity of the wave, 0 - 1, default as `--spectrum-opacity` |
| `--wave-blur` | how much what is behind the wave's area is out of focus, as through frosted glass: px at 1080p, 0 - 60 (default 0, as sharp as the rest). It takes the background and its living lights under the curve, up to the wave's line, on top of `--background-blur`, and the moving background (`--fx`: stars, bokeh, spores, fog) where it is in that area, a star or mote sharp above the line and soft below it, and is not faded by the wave's opacity; for a wave that is to stand clear of a sharp or busy picture. "Blur behind the wave" under Wave in the GUI |
| `--wave-progress-blur` | with `--wave-progress`: the same blur for the part of the wave played so far, px at 1080p, 0 - 60 (default: as `--wave-blur`, the same all along). It takes that blur's place there, so it can be more or less: more and the picture goes out of focus as the song is played, less (or 0) and it clears, and with `--wave-blur` 0 only the played part is blurred. The moving background goes by it the same way. "Blur behind the fill" under Wave in the GUI, shown with a progress fill |
| `--gain` | spectrum height on top of the auto gain, below 1 for shorter bars |
| `--smooth` | spectrum smoothing, 0 lively to 1 calm, default 0.7 (slower rise and fall, neighbouring bands blended) |

The analyser runs in the page on the decoded song (2048 point FFT at 22 kHz, log bands 45 Hz to
10 kHz, +4.5 dB/octave tilt), at each frame's time, so effects follow the music exactly.
Stars, bokeh, spores and fog use a fixed seed: the same render twice looks the same.

## Speed and hardware

Per 1080p frame about 6 ms go to updating the page and 90 ms to Chromium's screenshot, of which about
50 ms is a fixed cost even for an empty page (making the frame, reading it back, JPEG). Encoding is not
the bottleneck. So:

- `-j/--jobs N` (default: half the CPU threads that may be used where the processor also encodes,
  three quarters of them where the GPU does, a worker then being little more than its Chromium;
  a cpuset, `taskset` or a container's quota can make the threads fewer than the machine has; at
  most 16, and no more than there is about
  1 GB of free memory for each at 1080p, a container's memory limit counted) gives each of N Chromium workers a stretch of the song, a second of
  video or more; the parts are joined without re-encoding. Every worker first runs the earlier frames
  without drawing them (and the last 2 s fully, but with its canvases not shown, which is most of a
  frame's work), so stars, spectrum and drum rolls continue exactly across the cut: the result
  matches a single worker, frame for frame. 2 workers on 2 cores: 1.4x; more cores, more gain. About
  600 MB of memory per worker at 1080p.
- After a render a line tells where the workers' time went, per frame: drawing (the page's scripts),
  capturing (Chromium painting the page and handing over the picture) and encoding (waiting for
  ffmpeg to take it, long only when the encoder is what holds the render up), and how long the
  workers took to be ready for their first frame.
- A second line tells how much of the machine the render kept busy: `processor: 7.4 of 16 threads
  busy on average (Chromium 6.1, ffmpeg 1.2)`. Close to all of them, the render is as quick as the
  machine is, and only a cheaper frame or fewer effects make it quicker. Far fewer, with the workers'
  time per frame long all the same, the workers are waiting for something else than the processor:
  the line also says if the program may only use some of the threads, how much of the machine's
  time went to others on the same host (a virtual machine), how much was spent waiting for a
  disk, and how much of the time work stood still for want of memory, the disk or a processor (the
  kernel's pressure figures, the container's own where it has them).
- **In a container, give it a /dev/shm to hold Chromium's shared memory**: about 512 MB for each
  worker at 1080p (`docker run --shm-size=4g`, the same for podman, for 8 workers). Drawing in
  software, every picture on its way through Chromium is shared memory, well over 100 MB of it new
  for each frame. A Chromium that keeps shared memory as files (those before it took to `memfd`)
  has them in /dev/shm, which is memory; where that has no room, as with a container's usual 64 MB,
  it is told to put them under /tmp so it does not crash, and all of it then goes through the
  container's filesystem on disk, which can hold the whole render to a few frames a second whatever
  the number of workers. The render warns when it sees that, and the `processor:` line ends with
  where the files are.
- **What holds a render up on this machine**: `python3 mvg_cost.py <the render's arguments>` (the
  GUI shows them as its command) renders ten seconds from 1:00 of the song as it is, then once more
  for every effect and spectrum it has with that one left out, with JPEG frames, with Chromium
  drawing on the GPU (each of the two ways), and with fewer and more workers, and tells each time how long a frame took,
  the frames a second that comes to, and the threads kept busy. The same effect can be next to free
  on one machine and half the time on another (Chromium draws in software: another processor,
  another Chromium build). `--cost-at SECONDS` and `--cost-seconds N` choose the stretch; the last
  row is the render as it is once more, for how much two runs of the same differ. A row comes when
  its render is done; on a terminal the render under way and how far it is show in the row's place
  meanwhile.
- A frame's picture is handed to the encoder while Chromium is already at work on the next frame.
  And where a frame is drawn in one go (a still cover and background), it is drawn in the same
  round of Chromium's painting as its picture is made in: asked for a picture, Chromium paints the
  page and puts it together twice, and a frame drawn before that has been through it once more,
  for nothing. That is a third less of the costliest part of a frame, most felt with what is
  costly to put together (the living lights, the glow). The pictures are the same
  ones, byte for byte.
- `--gpu` lets Chromium draw on the GPU, and `--gpu-api` names the way there. `gl` (the default) is
  ANGLE on the system's OpenGL through EGL; on AMD Mesa radeonsi. `vulkan` is Vulkan through ANGLE,
  which Chromium's docs name for headless Linux without X11; on AMD Mesa RADV. The two differ in
  what ends up on the GPU, and that decides whether a render gains at all: most of a frame's time
  is Chromium putting the page's layers together (the compositing), far more than the page's own
  drawing. With `gl`, a headless Chromium composites on the GPU as well. With `vulkan` it drew the
  canvases and did the raster there, and kept the compositing in software: no frame the sooner
  (numbers below).
  The `drawing:` line says what was used: the device's name (llvmpipe / SwiftShader when it fell
  back to software), and then what Chromium itself says it does there:
  `[compositing GPU, canvas GPU, raster GPU]` (putting the page's layers together, drawing its
  canvases, turning its content into pixels), each `software` where Chromium keeps that part on the
  processor. With the compositing in software the render warns, names the other way to try, and
  adds what Chromium's log holds against its GPU.
  Frames drawn on the GPU are not the software ones bit for bit: edges and scaled pictures are
  smoothed a little differently (under one level of 255 on average, a few tenths of a percent of a
  frame by more than eight). Two renders the same way give the same frames.
- The encoder is `auto` by default: the codec's GPU encoder through VAAPI when a one-frame test encode
  works (`--vaapi-device`, default `/dev/dri/renderD128`), else its CPU encoder. VAAPI frees the CPU
  for the workers; `--encoder cpu` gives a bit better quality per size.
- A part whose encoder stops before its end (a GPU driver that reset the card with many VAAPI
  encoders at once, seen as "context is lost" from the driver) is rendered again by its worker, up
  to three times, the other parts going on meanwhile. If it keeps happening: `--encoder cpu`, or
  fewer workers (`-j`).

Measured on a Ryzen 7 (16 threads) with a Radeon 780M, 60 s at 1080p with stars, glow and spectrum,
VAAPI encoding: 4 workers 37 fps, 6 workers 45, 8 workers 50, 12 workers 52. So the defaults: half the
threads as workers (three quarters with the GPU's encoder), VAAPI when it works, software drawing.
The glowing music notes (`--panel notes`) are the heaviest to draw: several times a frame of the
lyric drum.

`--gpu`, same machine, 10 s at 1080p with much to put together (living lights, glow, fog, spores,
bokeh, ring and wave spectrum with the blur behind the wave), 10 workers, PNG frames, VAAPI
encoding: software drawing 689 ms a frame for a worker (14.5 fps), `--gpu-api vulkan` 688 ms
(compositing left in software), `--gpu-api gl` 312 ms (32.1 fps, all three parts on the GPU). With
little to put together the picture's way out of Chromium is most of a frame and the GPU gains
less. `mvg_cost.py` measures it for a render's own settings.

Alpine, for `--gpu` and `--encoder vaapi`:

```sh
doas apk add mesa-dri-gallium mesa-egl mesa-gles mesa-va-gallium libva-utils

# Access to the GPU's render node: join the group that owns it (Alpine has
# no render group by default, usually it is video)
ls -l /dev/dri/

# Takes effect at the next login, check with id
doas addgroup $USER video

# VAEntrypointEncSlice should be listed for H264, HEVC and (newer GPUs) AV1
vainfo

# The settings line then says "GPU qp ..."
python3 mvg_drum.py songs/<id>-<title> --start 20 --duration 20
```

`--gpu-api vulkan` needs Mesa's Vulkan driver instead of its OpenGL and EGL: `doas apk add
mesa-vulkan-ati`.

If `renderD128` is `root root` with mode 0660, create the group and let eudev assign it:
`doas addgroup -S render && doas addgroup $USER render && doas udevadm trigger --subsystem-match=drm
--action=change`, then log in again.

A render fades in when it starts at 0 and out when it reaches the song's end (see Opening and end).

## Ubuntu

```sh
sudo apt install python3 ffmpeg chromium fonts-noto-core fonts-thai-tlwg
```

(`chromium` is a snap on Ubuntu; Google Chrome works too, or pass any binary with `--chrome`.)

## Options (mvg_drum.py)

| Option | Default | |
|---|---|---|
| `--bpm` | from the song ("112 BPM" in the style), else none | breaks, line ends, dot pulse |
| `--size` | 1920x1080 | |
| `--fps` | 30 | |
| `--lyric-size` | height / 22 | the text size in px: the lyrics, the title (1.6 times), the creator's name and the words under the title; Text size in the GUI |
| `--no-lyrics` | | no lyrics in the video, also for a song with timed lyrics: drawn as an instrumental, under the title what `--panel` says (auto: the record). In the GUI the Lyrics switch in Title and lyrics, shown for a song with timed lyrics |
| `--panel` | auto | what is under the title and the creator where no lyrics are shown (an instrumental, or `--no-lyrics`): `vinyl` (a record turning with the cover as its label, its arm moving in as the song goes, its grooves the song's: the ring the head is at when a part plays is as light as that part is loud and bright in sound, a quiet part nearly black, its sheen brighter with the music), `visualizer` (a large spectrum, mirrored, in the cover's colours), `notes` (the lead's notes flowing along a five line staff that waves like a flag, found by pitch with the drums taken out, as two voices, a lower (D3 to B4) and an upper (C5 to E6), each a line through the song: the way that holds the most of its pitches' strength for the least leaping, so a voice's notes stay with one instrument and do not jump between a picked chord's tones, and a guitar under an electric piano both have theirs. Where tones start clearly at a moment and neither voice has a note there (a line stays where it is strongest), the strongest of them is a note too, so something moves on the staff whenever something is plainly heard. Each voice is put on the staff as a whole, the lower in its lower half and the upper in its upper; under it the beats as lights going into the screen, as large and bright as the beat is strong), `words` (lines fading in one after another) or `none`; auto: the record. A song with timed lyrics shows them on the drum whatever this says, unless `--no-lyrics` Several comma separated, like `vinyl,notes` or `vinyl,visualizer,words`, are there together: all in the one place under the title, over each other with their middles at one height, so the record and the large spectrum are then moved and sized to where they shall be (dragged in the GUI's preview, or `--vinyl-x` and the like). In the GUI "Instead of lyrics" has a button for each; none on is nothing |
| `--vinyl-rpm` | 33.3 | how fast the record turns |
| `--cover-right`, `--cover-down` | 0, 0 | the cover moved from its place at the left, in parts of the frame's width and height (negative: left, up). What is drawn around it (the bars, the ring, the glow) goes with it; the title and the lyrics stay. In the GUI the cover is dragged in the preview |
| `--artist-x`, `--artist-y` | 0, 0 | the by-line moved for itself, px at 1080p, besides what `--title-x` and `--title-y` move it with the title. In the GUI the title (with the by-line) and the by-line are dragged in the preview; a double click puts a thing back |
| `--lyrics-x`, `--lyrics-y`, `--lyrics-scale`, `--lyrics-width` | 0, 0, 1, 1 | the lyrics' drum moved from its place under the title, px at 1080p (default 0); its text size, 0.3 - 3 times `--lyric-size` (default 1), the drum as much higher; and its width, 0.3 - 3 times its room (default 1), lines wider shrinking to fit. The title stays put when the drum grows. In the GUI the drum is dragged in the preview, and the square at its corner sets width (sideways) and text size (up and down) each for itself, its top left corner held (with Ctrl its middle, with Shift both alike) |
| `--viz-style`, `--viz-bar` | mirror, 0.62 | the large spectrum (`--panel visualizer`): its bars mirrored above and below a middle line, or `up` from its lower edge; how much of its room a bar fills, 0.1 - 1. How many bars it has is `--bands` |
| `--bars-shadow N`, `--bars-shadow-blur PX`, `--bars-shadow-x PX`, `--bars-shadow-y PX` | 0, 8, 0, 4 | a shadow under each band of the bars: how dark, 0 none - 1 black; how soft; how far right and down it falls, px at 1080p |
| `--bars-mirror N`, `--bars-mirror-length`, `--bars-mirror-fade`, `--bars-mirror-tilt` | 0.12 | the faint mirror image of the bars under them: how strong, 0 none - 1 (default 0.12); how long, 0.05 - 1.5 times each bar's height (default 0.3; the bars' picture grows down to hold a long one); how it fades away down its length, 0 even (default) - 1 to nothing; and leaning, -70 - 70 degrees, more than 0 to the right (default 0). In the GUI under Bars |
| `--bars-layer under\|over` | under | `under`: the bars are drawn under the cover, so where they are moved onto it they are hidden; `over`: in front of the cover and of what is drawn on it (its lights, spores, fog), under the title and the lyrics |
| `--bars-width`, `--bars-height`, `--bars-x`, `--bars-y` | 1, 1, 0, 0 | the bars under the cover (`--spectrum bars`): 0.2 - 3 times as wide as the cover and as high as the room under it gives them, growing about their middle, and moved right and down, px at 1080p. Their colours stay those of the cover's bottom edge, spread over them. In the GUI they are dragged in the preview, the square at their corner sizes them, and a double click puts them back |
| `--viz-width`, `--viz-height`, `--viz-x`, `--viz-y` | 1, 1, 0, 0 | its size, 0.2 - 3 times its place's width and a third of the frame's height (about its middle), and how far it is moved right and down, in parts of the frame. In the GUI it is dragged in the preview and made wider and higher by the square at its corner; a double click puts it back |
| `--viz-color-1`, `--viz-color-2`, `--viz-opacity` | the cover's, 1 | the bars' colour at the spectrum's low and high end, going from the one to the other (one alone: all bars), and how much it shows, 0 - 1 |
| `--vinyl-size`, `--vinyl-x`, `--vinyl-y` | 1, 0, 0 | the record's size, 0.3 - 3 times what its place under the title gives it (it grows about its middle, the title stays where it is), and how far it is moved right and down, in parts of the frame's width and height (negative: left, up). In the GUI the record is dragged in the preview and sized by the square at its corner; a double click puts it back |
| `--vinyl-warp` | 0.5 | how far the record is from flat and from true, 0 - 1: it goes a little round its spindle as it turns, the arm's head rides up and down and in and out on it, a gleam goes round with it and the light on it sways. 0: a flat record, still but for its label |
| `--notes-sensitivity` | 0.5 | how many of the notes found are shown, 0 - 1: at 0.5 the two voices' notes, at most 4 a second; under it fewer, the strongest of each voice, a quarter of them at 0; over it the softer starts between them too, all there are at 1. Changing it does not go through the music again |
| `--notes-early` | 1 | seconds before it is heard that a note comes onto the staff, 0 - 5: it is on its line, faded in, when its sound comes, and comes out of the staff a little just then (`--notes-pop`), back on its line a third of a second after. 0: it appears as it is heard |
| `--notes-travel`, `--notes-wave` | 6, 0.5 | seconds a note takes along the staff; how much the staff waves, 0 - 1 |
| `--notes-opacity`, `--notes-pop` | 0.9, 0.5 | how much the notes and the staff show (opacity); how far a note comes out of the staff when heard; each 0 - 1 |
| `--notes-depth-start`, `--notes-depth-middle`, `--notes-depth` | 0, 0.1, 0.4 | how far into the screen the staff is at its start (left), its middle and its end (right), each 0 (at the screen) - 2; at 1 a fifth of its size. It bends along a smooth curve through the three, seen in perspective: 0, 0.25, 1 bends the end away strongly, 1, 0, 1 has both ends far and the middle near, 0, 1, 0 the middle sinking away. The end's depth also sets how fast the beat lights go in |
| `--notes-no-rhythm` | | no beat lights under the staff |
| `--beats` | | the beat lights behind the lyrics too, or whatever else is under the title (the record, the spectrum, the words, nothing): the same lights, set by the `--beats-...` options below, from where the lyrics start. In the GUI the Beat lights switch of the Beat lights settings |
| `--beats-kinds` | kick,snare | the beats that get a light: one or several of `kick` (the bass drum, the largest), `snare`, `hat`, `tune` (the notes of the melody, as an instrument or a voice has them), comma separated; `none` for no lights. Each is found by what its sound is like, not only by its pitch: a kick is a jump deep down (40 - 130 Hz); a snare and a hi-hat a burst of noise in their ranges (500 - 4500 Hz, 6500 - 11000 Hz), a rise that is even over the range, which a voice, a guitar, an organ or a woodblock is not (those rise at their pitches only); the snare's also wide (in all parts of its range, which a woodblock is not) and more than what the song's kicks bring into its range. A beat is a jump against what its range holds between hits (the lower of what it holds in the second and in the five seconds around), about as strong as the strong ones of the seconds around it, so the hits of a roll each count, also in a roll going on for seconds over a wall of guitars, and a soft passage keeps its beats. The hits of a fast roll in a full mix are no even rise (what else sounds rises and falls at its own pitches in the same moment) and are found by what a roll is: quick bursts at an even pace, sixteenths and faster, each making most of the range's pitches louder. They count although uneven, and at half the jump, as a roll's hits are softer than the beat's. A clap is such a burst too and counts as a snare, a tambourine as a hi-hat. A song without a snare gets few snare lights or none. In the GUI "Lights for", the chosen ones lit. (`--beats-leave-out`, which named the kinds without a light, is still taken) |
| `--sound original\|cleaned` | what is heard: the song as it is (default), or cleaned up by `mvg_clean.py`; the picture goes by the song as it is in both |
| `--beats-from-mask PICTURE` | A painted shape the beat lights or notes start behind, in the part of it that is in the start box (`--beats-2-from-mask` to `-4-` for the other pairs) |
| `--beats-from-mask-soft PX` | How soft the edge is they come into sight at, 0 (cut off) - 100 px at 1080p (default 24) |
| `--beats-to-mask PICTURE` | A painted shape the beat lights or notes go in behind, in the part of it that is in the end box (`--beats-2-to-mask` to `-4-` for the other pairs) |
| `--beats-mask-all-over` | Anywhere behind the painted shapes, whatever the boxes have of them (`--beats-2-mask-all-over` to `-4-` for the other pairs) |
| `--beats-grow NAME` | Which lights and notes are born as a dot and grow: `painted`, those from behind a painted shape (default), or `all` |
| `--beats-grow-from PART` | How large they are born, in parts of their size, 0.02 - 1 (default 0.08) |
| `--beats-grow-past PART` | How much past their size they grow before they settle at it, 0 - 3 (default 0.5) |
| `--beats-grow-time SECONDS` | How long they grow, 0.05 - 2 (default 0.2); they settle in about three times that |
| `--beats-grow-jelly PART` | How much they wobble as jelly while they settle, 0 - 1 (default 0.6) |
| `--beats-shape`, `--beats-2-shape` to `--beats-4-shape` | lights | what goes out on the beats, for the first pair of boxes (and for all without boxes) and for pairs 2 to 4: `lights`, or `notes`, music notes with a glow of the lights' colours. A melody's notes (`--beats-kinds tune`) are halves, quarters and eighths by how long they are, coloured by how high they are unless they have colours of their own; a drum's are any. They take the lights' ways, so a small start box on an instrument in the picture has them come out of it: `--beats --beats-kinds tune --beats-shape notes --beats-from-box 0.4,0.4,0.06,0.06 --beats-to-box 0.2,0.02,0.6,0.12` |
| `--beats-sway` | 0.5 | how much those notes sway from side to side on their way, 0 not at all - 1 |
| `--beats-kick-sensitivity`, `--beats-snare-sensitivity`, `--beats-hat-sensitivity`, `--beats-tune-sensitivity` | 0.5 | how easily a sound counts as that kind of beat and gets its light, 0 - 1 in steps of 0.05: higher finds more, the weaker and the closer ones too (up to about three times as many a second), lower keeps only the clearest. Lower it for a kind whose lights come at sounds that are no such beat, raise it for one that misses beats that are heard. The beats are found at every sensitivity when the music is analysed and kept in `analysis.json`, so changing this does not analyse again |
| `--beats-snare-short` | 0 | only snare beats that die away fast, 0 - 1: 0 all found; higher keeps fewer of those still sounding 0.15 s after the hit. A snare's skin and wires leave little by then, while a synth's chord or stab in the snare's range (as noisy and as wide as a snare) holds on, so a synth found as the snare is left out. 0.5 keeps those with up to about half left, 0.8 only dry ones; too high leaves out snares with a long reverb. For everything that goes by the snare. In the GUI "Only short hits" under Beat lights, Snare. Songs analysed before 0.9.176 are analysed again once for it |
| `--beats-kick-size`, `--beats-snare-size`, `--beats-hat-size`, `--beats-tune-size` | 1 | how large each kind's lights are, times what `--beats-size` makes them, 0.1 - 5. At 1 the kick's are the largest, the snare's about two thirds and the hi-hat's a third of that, a melody's note's a little more than the snare's: `--beats-kick-size=1.5 --beats-hat-size=0.6` makes the difference larger still |
| `--beats-kick-brightness`, `--beats-snare-brightness`, `--beats-hat-brightness`, `--beats-tune-brightness` | 1 | how bright each kind's lights are, times what `--beats-opacity` makes them, 0 - 3 |
| `--beats-strength` | 1 | how much a beat's strength shows in its light, 0 - 3: a strong beat's light is larger and brighter than a weak one's (at 1 up to four times as bright and well over twice as large). 0: all lights alike, as the strongest; above 1 the weaker ones smaller and dimmer still |
| `--beats-color-1`, `--beats-chance-1`, `--beats-color-2`, `--beats-chance-2` | none, 0.5, none, 0.5 | two colours of one's own for the beat lights (`#rrggbb`), and the chance of each light getting each, 0 - 1. What is left of 1 keeps the cover's colours: 0.5 and 0.5 shares the lights between the two, 0.25 for one alone leaves three quarters as they were; chances adding up to more than 1 are shared out as they are set. Which light gets which is the same in every render |
| `--beats-kick-color-1`, `--beats-kick-chance-1`, `--beats-kick-color-2`, `--beats-kick-chance-2`, and the same with `snare`, `hat` and `tune` in place of `kick` | kick: #ff0000, 1, none, 0.5; snare: #2400ff, 1, none, 0.5; hat and tune: none, 1, none, 0.5 | two colours of its own for each kind of beat's lights, and the chance of each: by default every kick red and every snare blue; `auto` as a colour is none, the cover's colours. A kind with one or both of its colours set goes by these and not by `--beats-color-1` and `-2`, which are for the kinds without; what its chances leave of 1 keeps the cover's colours. `--beats-kick-color-1=#ff2020 --beats-kick-chance-1=1` makes every kick red and leaves snare and hat as they were. In the GUI under Beat lights, a kind's rows shown while it is among "Lights for" |
| `--beats-opacity`, `--beats-size` | 0.9, 1.95 | how bright the beat lights are, 0 - 2 (above 1 their cores burn white); how large, times their own size, 0.2 - 4 |
| `--beats-after-intro` | | no beat lights over the title card: the first are those of the beats heard once the card is gone and the layout is there. Without it the lights go from the song's first beat, over the card too. In the GUI "Start after the title card" |
| `--beats-life`, `--beats-depth` | 3.8, 0.21 | seconds a light lasts, sinking away and fading; how fast it goes into the screen, 0 (stays where it flares up, only fading) - 3 |
| `--beats-to-x`, `--beats-to-y` | 0.82, 0 | where the lights go: across the panel, 0 its left - 1 its right; moved down in px at 1080p (less than 0: up) |
| `--beats-from` | places | where the lights flare up: `places` (each kind at its own place under the staff), `left` or `right` (near that edge of the panel, each at a random place, then off to where `--beats-to-x` and `--beats-to-y` send them), `sides` (each from the left or the right at random) |
| `--beats-random-x`, `--beats-random-y` | auto | how far the places the lights flare up at vary at random, across and up and down, px at 1080p: across from the edge inwards with `left`, `right` or `sides`, around each kind's place with `places`; up and down around each kind's height. Auto: 144 and 233 from the sides, 0 and 0 at places |
| `--beats-random-to-x`, `--beats-random-to-y` | 0, 0 | how far the places they go to vary at random around `--beats-to-x` and `--beats-to-y`, px at 1080p: 0 sends them all to one point. All the random places are the same in every render |
| `--beats-x`, `--beats-y` | 0, 0 | where the lights flare up, moved right and down in px at 1080p (less than 0: left and up); a place past the edge of the area beside the cover is turned back in |
| `--beats-no-boxes` | | the beat lights by `--beats-from`, `--beats-x`, `-y`, `--beats-to-x`, `-to-y` and the four `--beats-random-...`, in the area beside the cover, as before there were boxes. Without it the lights go from one box of the frame to another: each flares up at a random place in the start box and goes, over its life, all the way to a random place in the end box, anywhere in the frame and under the cover where its way crosses it. `--beats-depth` then sets how much it shrinks on the way and how early it moves most (0: at an even pace and its full size). In the GUI "Use start and end boxes", on by default, the boxes drawn on the preview, to move and size there |
| `--beats-from-box`, `--beats-to-box` | -0.006,0.85,1.028,0.145 and 0.657,0.621,0.12,0.053 | the box the lights start in and the one they go to: `LEFT,TOP,WIDTH,HEIGHT` in parts of the frame. Any size and place: `0,0.95,1,0` is a line along the frame's bottom, `0.5,0.5,0,0` a single point, `-0.2,0,0.1,1` a strip to the left of the frame |
| `--beats-from-point`, `--beats-to-point` | 0.5,0.5 and 0.511,0.529 | where in its box most lights start, and end: `X,Y` in parts of the box. Half of the lights are to each side of the point, and half above and below it: in the middle they are spread evenly over the box, at `0.2,0.5` half of them are in its left fifth |
| `--beats-pairs` | 1 | how many pairs of a start box and an end box there are, 1 - 4. A light takes one of the pairs that are for its kind of beat, at random where there are several (the same in every render); a kind no pair is for takes any of them. The places the lights take in their boxes do not change with the number of pairs. In the GUI "Add a pair" and "Remove pair" under the preview: a pair's boxes carry its number, the pair touched last is drawn solid and is the one the buttons are about |
| `--beats-box-kinds`, `--beats-2-kinds` to `--beats-4-kinds` | kick,snare,hat | the kinds of beat whose lights go by the first pair and by pairs 2 to 4: one or several of `kick`, `snare`, `hat` and `tune` (the melody). `--beats-pairs 2 --beats-box-kinds kick --beats-2-kinds snare,hat` sends the bass drum one way and the rest another |
| `--beats-2-from-box`, `--beats-2-from-point`, `--beats-2-to-box`, `--beats-2-to-point` (and `-3-`, `-4-`) | | the boxes and points of pairs 2 to 4, as `--beats-from-box` and the others of the first. Unless said the start boxes are a band along the top (2), one down the left edge (3) and one down the right (4), all going to the first pair's default end box |
| `--beats-life-distance` | 0 | how much a light's life goes by how far it has to go between its boxes, 0 - 1. At 0 every light lives `--beats-life`, so one with a short way crawls and one with a long way hurries. At 1 a light with the longest way its pair of boxes has lives `--beats-life` and one with half that way half as long (none less than a fifth): the lights go at about one speed, and each is gone when it is there. In the GUI "Life by distance" |
| `--beats-gravity`, `--beats-2-gravity` to `--beats-4-gravity` | | the lights of the first pair of boxes, and of pairs 2 to 4, thrown and pulled: each is shot out of its start box in a direction of its own and one steady pull has it at its place in the end box when its life is over. Against the throw the pull slows it down, turns it and speeds it up towards its end, like a drop of a fountain. The pull is towards the end all the way, as gravity's: a light is never thrown that way at more than a quarter of the even pace, so every light gets ever faster on its way there. Each pair for itself; without it a pair's lights go straight. In the GUI "Gravity" under the preview, for the pair touched last, whose arrows then show the bows |
| `--beats-gravity-ground`, `--beats-2-gravity-ground` to `--beats-4-gravity-ground` | | with a pair's gravity: the pull is that of the pair's whole end box, as the ground's, where it otherwise is towards each light's own place in it. A wide end box pulls straight up or down (towards itself from the start box), a tall one straight sideways. A light is thrown up from the ground and falls back to it; across it keeps the one pace that has it at its place in the box when it lands, so it never turns back sideways and always lands in the box, however hard it is thrown. A small start box over an end box along the whole bottom, wider than the frame, is a fountain whose drops fall off to both sides. In the GUI "Like the ground" beside "Gravity" |
| `--beats-gravity-throw` | 1.5 | how hard they are thrown: the way they would go in their life at the speed they start with, in parts of the frame's height, 0 - 3; each light somewhat less, at random. 0 lets them fall from where they flare up |
| `--beats-gravity-spread` | 360 | the directions they are thrown in, degrees: a fan this wide around the way straight away from where they end. 360 is any direction; 60 with the end box below the start box is a fountain |
| `--beats-follow` | 0.7 | how much the place a light ends at in the end box follows the place it started at in the start box, 0 (not at all) - 1 (the very same place of the box): higher, a light from the left more likely ends to the left, one from the top at the top, without it being sure before 1. At 0.25 two of three lights from the start box's left quarter end in the end box's left half, at 0.5 nine of ten. The end box is filled the same whatever this is. In the GUI "End follows start", the arrows on the preview showing it |
| `--beats-pace` | depth | how a light without gravity goes over its way between the boxes: `depth` fast at first and slower as `--beats-depth` has it nearing, `even` at one pace, `faster` faster and faster towards its end, `ease` slow at its start and end and fastest between. A light with gravity goes as its pull has it: thrown away it slows, turns and goes faster and faster to its end; with `--beats-gravity-throw 0` it only falls, faster and faster. In the GUI "Pace" in the Light boxes row |
| `--beats-via`, `--beats-2-via` to `--beats-4-via` | | points a pair's lights are pulled towards on their way: `X,Y` in parts of the frame, or `X,Y,PULL` (1, the default, has the way go through the point, 0.5 halfway there from the straight way, up to 3 past it), several separated by `;` in the order the lights pass them, up to 8. The way is a smooth curve through them, with or without gravity (with it the bend is added to the thrown way). In the GUI "Add pull point" puts one halfway from the pair's last one (or its start) to its end; a point is dragged in the preview, double clicked to remove, and "Pull" sets the pull of the point chosen. A point that moves is given by its keyframes, `SECONDS:X,Y[,PULL]` separated by `\|`, like `0.5,0.2;0:0.7,0.4\|12:0.6,0.1,0.5`: each point has keyframes of its own, which go as the boxes' do (`--beats-keys-ease`, `--beats-keys-loop`), and the lights on their way follow it. A fourth number is the point's own spread, how far about it the lights go by it, as `--beats-via-random` has it for all: `X,Y,PULL,SPREAD`. A fifth is how much faster the lights go as they pass it, 0.2 - 5, as a planet's pull swings a craft by it: faster as they near it, fastest there and slower as they leave (over about a tenth of the way to each side); 1 not at all: `X,Y,PULL,SPREAD,SPEED` (a spread of -1 is that of all). Through points and falling from the last, a light leaves the last as fast as it passes it. In the GUI Alt and the scroll wheel over a point, or "Speed by it" for the point chosen. The preview's arrows take it in, with dots at even steps of the lights' time along ways through points: far apart where the lights are fast. In the GUI right click a point for its keyframes, as a box's; once it has one, dragging it or changing its pull or spread sets its keyframe at the time shown. The scroll wheel over a point changes its spread, 0.05 a notch, and with Shift its pull, 0.1 a notch, shown beside it; the row has Spread for the point chosen. In a pair with keyframes, a box or a point without any that is moved, or whose pull or spread is changed, gets keyframes by itself: where it was at the keyframe in effect, and where it is put now |
| `--beats-gravity-after-via`, `--beats-2-gravity-after-via` to `--beats-4-gravity-after-via` | | with gravity and pull points: a pair's lights go through the pull points first, in order, as up a stem or along a path, and from the last one on as thrown: leaving it the way and as fast as they came (`--beats-gravity-throw` 1.5 keeps that speed, more throws them further, less lets them drop sooner; each somewhat less at random), then falling as a thrown thing does: pulled down only, ever faster, while across they go on at about one pace to their place in the end box. The points' way takes as much of a light's life as it is of the whole way (a fifth to four fifths), gone along at one speed however far apart the points are. With a long way, `--beats-fade end` keeps the light bright until it lands. Without it the pull points only bend the thrown way. In the GUI "Fall from the last pull point" beside Gravity |
| `--beats-fall-from`, `--beats-2-fall-from` to `--beats-4-fall-from` | 0 | with a pair's gravity after its pull points: the point they are thrown from, 1 the first, 0 the last; those after it pull on them as they fall |
| `--beats-fade` | life | how a beat light fades: `life` all through its life (half as bright about a third of the way in), `end` bright until the last fifth of its life and then out. How it grows smaller is `--beats-depth`'s; 0 keeps its size. In the GUI "Fades" |
| `--beats-layer` | behind | where the beat lights going between boxes are: `behind` the cover (over the background, under the cover and all that is written), `front` of the cover and what is drawn on it (under the title, the lyrics and the time), or `top`, over everything. In the GUI "In front or behind" under Beat lights |
| `--beats-keys-loop` | off | the boxes' keyframes (every pair's) going round: `video` for a round as long as one of the background video's (a `--background` video, else the cover's; its crossfade and pingpong counted), or a number of seconds. After the round they start over, the way from the last keyframe going on to the first as smoothly as between the others; keyframes are then at times within the first round, and any later are left out. Without a video, `video` does not loop. In the GUI "Go round" beside the keyframes in the Light boxes row, which shows the round's length |
| `--beats-keys-ease` | smooth | how the boxes go from keyframe to keyframe: `smooth` on a curve through them that keeps its pace at each (as fast as the keyframes either side have it), `ease` slowing into each keyframe and setting off slowly from it, `straight` at one pace from one to the next, turning at each. In the GUI "Between" beside the keyframes |
| `--beats-keys-loop-from` | 0 | where the round of `--beats-keys-loop` starts, seconds into the song. The keyframes before it are an opening, passed once; from it on those of the round go round: from this time up to a round later, the end of the round being its start again (a keyframe at the end is left out, the boxes are where the round's first keyframe has them and go on to its second). Have a keyframe at this time for a smooth way in. With `video` the round keeps to the video where it starts at 0 or a whole number of the video's rounds. In the GUI right click a keyframe in the list (or a box at a keyframe): "Round starts here" (where no round is set it then ends at the last keyframe) and "Round ends here"; the round's keyframes are tinted, its start and end edged |
| `--beats-on-beat`, `--beats-2-on-beat` to `--beats-4-on-beat` | start | where a pair's lights are when their beats are heard: `start`, born then; `N`, passing pull point N (1 the first) on the beat; `end`, landing at their place in the end box on the beat. Not start: each light is born as long before its beat as its way to there takes, as it goes for its pair (its pace, the points that speed it up, the climb through the points before a fall; with gravity alone, where its thrown way comes nearest the point), and flares up on the beat. Landing lights stay bright on their way and go out over 0.3 s after landing. In the GUI On the beat on each pair's line, or the right click menu of a pull point (Lights here on the beat) or of an end box (Lights land here on the beat); the point is ringed in the preview |
| `--beats-via-random` | 0.3 | how far about the pull points the lights go by them, 0 - 1: each light takes a point at a place of its own in a ring about it this wide (at 1 a fifth of the frame's height out; the same in every render), so the lights go as a band along the way and not all through one place; 0 sends them all through the point. A point's own is the fourth number of it in `--beats-via`. In the GUI "Spread about points", the ring drawn dashed about each point |
| `--beats-from-keys`, `--beats-to-keys`, `--beats-2-from-keys` to `--beats-4-to-keys` | | a pair's start box and end box moving through the song: `SECONDS:L,T,W,H;SECONDS:L,T,W,H...`, the box at moments of it. Between them it goes on a smooth curve (no sudden turns at a key: its way through a key is set by the keys either side), setting off and coming to rest slowly at the first and last key, and staying there before the first and after the last. Where there are any keys they place the box and `--beats-from-box` and the others do not. A light starts where the start box is when its beat is heard and goes to where the end box is while it is on its way, so it follows a moving end box. In the GUI "Keyframes" in the Light boxes row gives the pair's boxes a keyframe each where they are; from then dragging a box sets its keyframe at the time the preview is at, With several pairs, "For" in the row ticks the beats the pair touched last is for (kick, snare, hi-hat; `--beats-box-kinds`, `--beats-2-kinds` and so on), so one pair can take the kicks and another the snares. the keyframes are listed by time to go to, and "Remove keyframe" takes away those at that time. "Keyframe here" (or K) gives both boxes of the pair touched last, and its pull points that have keyframes, a keyframe at the time shown, each where it is now. A box or a point with a keyframe at the time shown is red. In the list Ctrl (Cmd on a Mac) click chooses more keyframes and Shift click all between the one chosen before and this one; a right click on one of them, or Delete, removes all those chosen. Keyframes, pull points and the round they go belong to the song: they are kept with it, and stay out of presets, templates and what a new song starts with. Shift with the left or right arrow goes to the keyframe before or after (of the pair touched last, its pull points' too, through every round). Right click a box for its own keyframes: add or remove one at the time shown, go to the previous, next, first or last one, choose how they go round, or remove them all |
| `--analyse` | | only find the music's notes and beats anew, into `analysis.json`; otherwise they are found once, when `--panel notes` first needs them, and kept |
| `--words` | | the words, separated by `\|`; else `words.txt` in the song folder, else genres, moods, tempo and "Instrumental" from Mureka |
| `--words-every` | 6 | seconds each of the words shows |
| `--drum` | 2 | drum radius in rows, 0.6 to 3.5 |
| `--ahead` | 500 | ms each line rolls in before it is sung |
| `--font` | 'Noto Sans' | CSS font family |
| `--cover-size`, `--cover-width` | 0.62, 0.44 | the tallest and widest the cover gets, as parts of the frame |
| `--start`, `--duration` | whole song | seconds, for quick tests |
| `--cover`, `--audio`, `--avatar` | from the song folder | own files instead; the cover may be a video (see Cover) |
| `-q`, `--quality` | max | low, normal, high, max (see Quality and codec) |
| `--codec` | hevc | hevc, av1, h264 (see Quality and codec) |
| `-j`, `--jobs` | half the CPU threads, three quarters with the GPU's encoder, max 16, within free memory | parallel Chromium workers |
| `--gpu` | off | Chromium draws on the GPU |
| `--gpu-api` | gl | with `--gpu`, the way to the GPU: `gl` (OpenGL through EGL, radeonsi on AMD) or `vulkan` (ANGLE, RADV on AMD) |
| `--encoder` | auto | the GPU's encoder (VAAPI) when it works, else the CPU's; or force `vaapi` / `cpu` |
| `-o` | `<folder>/<title>.mp4` | |
| `--chrome`, `--no-sandbox`, `--chrome-flag` | | Chromium binary, sandbox, extra flags |

Speed: about 10 frames/s per worker at 1080p (whole frame rendered by Chromium in software).

## License

GPL-3.0, see [LICENSE](LICENSE). The lyric drum comes from MurekaPlayer's `src/shared/lyrics.js`, also
GPL-3.0, which `mvg_drum.py` loads into every frame page.
