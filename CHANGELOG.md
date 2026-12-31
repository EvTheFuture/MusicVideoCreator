# Changelog

Versions: the third number goes up by one with each new feature.

## 1.0.52 (2026-12-31)

- A song's sound can be cleaned of the metallic shimmer and harsh tones of
  AI made and strongly compressed music with EasyAudio: `mvg_clean.py`, and
  in the GUI under The music, Clean the sound, with its presets, how much
  of them, switching between the two sounds while the song plays, and what
  was removed to listen to. `--sound cleaned` gives it to the video. The
  song's own audio is kept. `extra/` has what builds the command it takes,
  `easyaudio-cli`, from EasyAudio's source.

## 1.0.51 (2026-12-29)

- The beat lights' boxes and pull points on the preview move and grow with
  the background where a camera zooms or drifts, as the lights themselves
  do, in the still preview and in the live video, and are dragged there as
  they are seen.

## 1.0.50 (2026-12-29)

- Which pull point the beat lights fall from is a choice: `--beats-fall-from`
  (and one for each other pair), the last unless said; in the GUI in the
  list beside "Fall from". They go through the points before it in order,
  and pass those after it as they fall.

## 1.0.49 (2026-12-29)

- Beat lights and notes that are born behind a painted shape stay small
  until there is room for them beside it, and only then grow to their
  largest, so none is cut off large at the shape's edge.

## 1.0.48 (2026-12-29)

- Beat lights and notes that come out from behind a painted shape are born
  as a dot, grow past their size and wobble as jelly while they settle at
  it: `--beats-grow-from` (how large they are born), `--beats-grow-past`
  (was `--beats-from-mask-swell`, which still works), `--beats-grow-time`
  and `--beats-grow-jelly`. `--beats-grow all` has all of them born so, with
  or without a shape. In the GUI: Beat lights, "How they grow".

## 1.0.47 (2026-12-29)

- Settings changed for one kind of scene can be given to the whole video:
  "Use for the whole video" beside "Settings of", with a list to choose
  from (what was set by hand is ticked), and if wanted for the scenes that
  have a value of their own too.

## 1.0.46 (2026-12-29)

- Beat lights and notes that start behind a painted shape start in their
  start box again, in the part of the shape that the box has, so the box
  says where: the bell of a saxophone, not all of it. All over the shape,
  with no box, is a choice of its own (`--beats-mask-all-over`, the GUI:
  "All over the shape" beside each pair).
- They can go in behind a shape as well (`--beats-to-mask` and one for each
  pair; the GUI: Paint the masks, "Lights and notes end behind this"): they
  stay bright on the way and go out of sight at its edge.
- "Swap start and end" takes what is painted along, so lights that shoot
  out of a shape fly into it, and the other way round.

## 1.0.45 (2026-12-29)

- Beat lights and notes that start behind a painted shape swell just after
  they have come out from behind it: small at its edge, past their size
  once clear of it, then settling (`--beats-from-mask-swell`, 0 - 2,
  default 0.5; the GUI: Beat lights, "Swell as they come out").
- "Swap start and end" is only there for pairs of boxes that have a start
  box.

## 1.0.44 (2026-12-29)

- The beat lights and notes can start behind a painted shape in place of
  their start box: they are born all over it, out of sight, and shoot out
  from behind it, as notes from an instrument in the picture. Each pair of
  boxes has its own (`--beats-from-mask`, `--beats-2-from-mask` and on; the
  GUI: Paint the masks, "Lights and notes start behind this"). The shape is
  pulled in to the edges in the picture, and `--beats-from-mask-soft` says
  how softly they come into sight at it.

## 1.0.43 (2026-12-29)

- The settings' group Stems says plainer what each one is: which sound the
  kick, the snare and the hi-hat are found in, and so on.

## 1.0.42 (2026-12-29)

- While a mask is painted close up the scroll wheel moves the picture:
  sideways with Shift held, up and down with Alt.

## 1.0.41 (2026-12-29)

- With `--lightning-behind-objects` only the bolts are behind the things
  that stand in the weather: the light falls on everything, on them as
  well, and a bolt's glow reaches a little way in over their edges. In the
  GUI it is called "Bolts behind them".

## 1.0.40 (2026-12-29)

- The lightning can strike behind the things that stand in the weather
  (`--lightning-behind-objects`, in the GUI "Lightning behind them"): they
  stand dark before its bolts and its light. The things can be painted for
  it without rain or snow.

## 1.0.39 (2026-12-29)

- Where a scene fades in the camera goes over from the view it had to the
  one it has there (`--scene-camera`, 3 seconds, in the GUI "Camera moves
  over in"), so a drop that ends in a closer scene is a zoom and not two
  pictures of different sizes fading into each other.

## 1.0.38 (2026-12-29)

- The stems are played as WAV files when listened to in the GUI, so they
  start at once from any place of the song in every browser, also one that
  is silent for long as a bass can be. One split anew is not mixed up with
  what the browser kept of the one before, and one that cannot be played
  says why.

## 1.0.37 (2026-12-29)

- Nothing of the splashes behind a thing that stands in the rain is seen
  before it any more: not the droplets and the rings that reach in over it
  from beside it, nor those of the places painted for the whole picture
  (`--rain-splash-on mask`), which are behind all the things. What is to
  splash on a thing itself is painted for that thing.

## 1.0.36 (2026-12-29)

- Where the rain splashes on a thing that stands in it can be painted, as
  where the snow stays on it: `--rain-object-1-where painted` with
  `--rain-object-1-splash-mask`, in the GUI "Where I paint it" and Rain
  splashes here on object 1.
- Splashes on a thing are hidden where a nearer one stands before it.

## 1.0.35 (2026-12-29)

- The things that stand in the rain stand in the snow too, painted once for
  both (`--weather-objects`, `--weather-object-1-mask`; the names they had
  for the rain alone still work). For each: how much of the snow falls in
  front of it (`--snow-object-1-front`), where the snow stays on it
  (`-stays`: on its top edges, all over it, where it is painted, or
  nowhere) and how much (`-amount`). Snow on the ground lies behind them.
- Their shapes are cut out of the picture by their colours where they stand
  out from what is behind them, so paint round hair and arms may be rough;
  `--weather-object-1-shape` says which way.
- The GUI has these parts in percent.

## 1.0.34 (2026-12-29)

- Things in the picture can stand in the rain, up to six, each painted for
  itself: `--rain-objects` and `--rain-object-1-mask` and so on, with how
  much of the rain falls in front of it and how much behind it
  (`-front`), whether that behind it is seen through it (`-through`), and
  how many drops splash on it (`-splashes`), along its top edges or all
  over it (`-where`). In the GUI under Weather, Objects in the rain.

## 1.0.33 (2026-12-29)

- The rain, the snow, the lightning and the fog go with the camera as the
  background does, as it closes in, wanders, shakes and jumps on the
  kicks: the drops and the flakes grow with the picture, and drops splash
  on the same places of it. What splashes and settles on the cover, the
  words and the wave stays on them.

## 1.0.32 (2026-12-29)

- A video's effects can go by the song's stems in place of the whole song:
  the drums (`--drums-from`), the melody of each pair of the beat lights'
  boxes, so that a guitar's notes come out of the guitar
  (`--beats-tune-from`, `--beats-2-tune-from`...), the music notes
  (`--notes-from`), the spectrum (`--spectrum-from`) and the glow, the
  pulse and the stars (`--glow-from`). The living picture's effects and
  the living lights can follow how loud a stem is (`stem-vocals` and the
  others). In the GUI in the settings' new group Stems, and beside each
  pair of boxes.
- The stems' notes and beats are found when a song is split.

## 1.0.31 (2026-12-29)

- A song can be split into its stems (drums, bass, vocals, guitar, piano
  and the rest) with a stem separator installed on this computer:
  demucs-rs, Demucs, audio-separator or a command of one's own. In the GUI
  under The music, with the program and the model to choose, how far it is
  and how long is left, and each stem to listen to; `mvg_stems.py` on the
  command line. Noise in place of stems, which some graphics cards give,
  is noticed and not kept.

## 1.0.30 (2026-12-29)

- Dragging a scene's edge on the timeline holds on to the kicks near it
  again; it stopped short with the beats of the song loaded.

## 1.0.29 (2026-12-29)

- Music notes in the place of the beat lights, for example out of an
  instrument in the picture: `--beats-shape notes`, and `--beats-2-shape`
  to `-4-shape` for the other pairs of boxes, so that lights and notes can
  be there together. `--beats-sway` is how much they sway. In the GUI "Add
  music notes" beside "Add a box" sets a pair of boxes up for it.
- The beat lights can go by the melody's notes as well as by the drums:
  `tune` in `--beats-kinds` and in the kinds of the pairs of boxes, with a
  sensitivity, a size, a brightness and colours of its own
  (`--beats-tune-...`).

## 1.0.28 (2026-12-29)

- The title and the creator's name can each have a shadow and an outline of their own:
  `--title-shadow`, how soft it is, where it falls and its colour, and `--title-outline` with its
  width and colour; the same with `--artist-`. The title card has them too. In the GUI under Title and
  lyrics, Shadow and outline.

## 1.0.27 (2026-12-29)

- `--title-stays` ("Title stays all the song", under Cover): with the full picture the title and the
  by-line stay the whole song in place of going with the title card.

## 1.0.26 (2026-12-29)

- The wave's filling can have colours of its own: `--wave-progress-color` for the part played so far
  and `--wave-fill-color` for the part not played yet (all of it without `--wave-progress`), with
  `--wave-fill-opacity` for how strong that one is. In the GUI under Wave.

## 1.0.25 (2026-12-29)

- Living sound waves (`--strands`) are no longer cut off where their paint ends. What is at the edge
  of the paint stands still, and what is further in moves more and more, up to as far as it would: the
  waves are stretched and pressed together as a sheet held fast along the edge, and go on into the
  picture beside the paint without a seam.

## 1.0.24 (2026-12-29)

- GUI: Ctrl+Z and Ctrl+Shift+Z also work right after something was chosen in a list, as which mask or
  brush to paint with, where the keys stayed with the list and did nothing.
- GUI: Undo and Redo beside the brush too, among the tools for the masks.

## 1.0.23 (2026-12-26)

- GUI, painting masks: Undo takes the brush back too. A line painted with Shift after it starts where
  the one taken back did, so its end can be put elsewhere at once. Redo takes it on again.

## 1.0.22 (2026-12-26)

- GUI: the background's part shown can be saved as a picture (or copied) in the window where it is
  chosen, worked on in another program, and brought back there as the new background: with Use the
  refined picture, dropped or pasted. It fills the frame as it is and the masks stay where they are.
  Each one brought back is a file of its own, so Undo has the one before.
- GUI: masks moved with the background go on from the paint as it is when the background's picture was
  another meanwhile, or was moved without them.

## 1.0.21 (2026-12-26)

- GUI: the playhead is where it was left, for each song, after the program is started again, the
  page is loaded again or another song was opened in between. Kept by the browser.
- GUI: another song opened while one plays no longer shows as playing.

## 1.0.20 (2026-12-26)

- GUI: the painted masks go along when the part of the background shown is moved or zoomed, so they
  stay on what they were painted on. What goes out of the frame is there again when the background is
  moved back, and paint on the cover stays. "Moving with it: Painted masks", by the background's
  settings and in its picker, leaves them where they are when it is not ticked.

## 1.0.19 (2026-12-25)

- Living sound waves (`--strands`): no more small zigzags where a low tone runs through them. How loud
  the sound is was looked at in too few places in time, so a low tone's own swings showed.

## 1.0.18 (2026-12-25)

- GUI: the live video runs in a process of its own in the browser, so the pointer, the brush and the
  settings do not stand still while it works. Its page is opened by another name of the same
  computer for that (`localhost` for `127.0.0.1`, the address for the name), and by the page's own
  where no other leads to it.
- The previews and the live video are made at a low priority on the computer the program runs on.

## 1.0.17 (2026-12-25)

- GUI: lines and strokes painted on a mask have straight edges. They were round dabs in a row, which
  left them wavy.

## 1.0.16 (2026-12-25)

- GUI: Video live takes new paint for the living sound waves, the carvings, the ghosts, the layers
  and the waking up as it is, without being made anew, within about a second of the last stroke or
  Undo. For the other masks it waits for the last Undo as it does for the brush.

## 1.0.15 (2026-12-25)

- GUI, painting masks: the live video and the preview are not made anew while the brush is at work.
  They wait while a stroke is painted, while Shift is held for a line, and until the brush has rested
  about a second, and are then made once with all the strokes in them.

## 1.0.14 (2026-12-25)

- GUI, painting masks: with Shift held a line is shown from where the brush was last to the pointer,
  and a click paints it, or erases along it. With Ctrl too the line goes in steps of 15 degrees.
- X switches between painting and erasing. Ctrl held as a stroke is begun turns the brush round for
  that stroke, which Shift did before.
- Each stroke is a step of its own for Undo, also when they come quickly after one another.

## 1.0.13 (2026-12-25)

- GUI: the camera stands still while a mask is painted with Video live on too, as it did in the
  preview. The paint lay where it counts, but over a picture that was zoomed in and moved, so it was
  painted in the wrong place.

## 1.0.12 (2026-12-25)

- Living sound waves (`--strands`) stay inside their paint. They faded out up to some 10 pixels
  outside it, and so bent the edge of what they go in behind.

## 1.0.11 (2026-12-24)

- Scenes (`--scenes`): the video in parts that each have a look of their own. They are found in the
  music (intro, calm, build, drop, break and end, where how it sounds changes), or said by their
  times. Each kind has a usual look: the build closes in, the drop comes with a flash and jumps on the
  kicks, the break is drained of colour. Any setting can be another in a kind of scene
  (`--scene-looks`), and a scene fades in, or comes with a cut, a flash or through black
  (`--scene-change`).
- In the GUI: Scenes under the timeline. The scenes are shown on it in colours, can be split, joined
  and made another kind, and their starts dragged, onto a kick close by. "Change its look" makes the
  settings those of one kind of scene until "The whole video" is chosen again. A preset keeps the
  looks, and lets each song have its own times.

## 1.0.10 (2026-12-24)

- Layers of the music (`--layer-1` to `--layer-5`): each a painted part of the picture that shows one
  layer of the sound: the bass, a drone, the mids, the highs and the kick unless said otherwise. The
  part lights up, sways as seen in water, swells or throws sparks. In the GUI under Living picture,
  Layers of the music. The layers are bands of the sound, not instruments: what sounds in the same
  band moves the same part. For pictures that stand still.

## 1.0.9 (2026-12-24)

- Living sound waves (`--strands`): lines of light in the picture, such as sound waves, strings or a
  net, move with the music. A wave runs along them, as high as what is heard is loud, and the picture
  behind them stays. The blue and green ones and the red and yellow ones each follow a sound of their
  own. Which way it runs, how long and fast the wave is and how much brighter the strands get can be
  set. In the GUI under Living picture; where they are is painted. For pictures that stand still.

## 1.0.8 (2026-12-24)

- The camera: the background is filmed by one that moves. It wanders slowly (`--camera-drift`), goes
  from one zoom to another over the song (`--camera-zoom`, `--camera-zoom-to`), closes in towards the
  drop and lets go on its kick (`--camera-push`), and jumps and shakes on the kicks (`--camera-punch`,
  `--camera-shake`). What lives in the picture moves with it, and its edges never show. In the GUI
  under Camera; while a mask is painted the preview stands still.
- A still background that is closed in on is made larger where its picture has more in it.

## 1.0.7 (2026-12-24)

- The full picture (`--full-picture`): the picture fills the frame, sharp and as bright as it is, with
  no cover beside the rest and no record; the title goes with the title card. For instrumentals and
  pictures worth the whole frame. In the GUI under Cover.
- `--title-for`: how long the title and the by-line stay after the title card, before they fade away.

## 1.0.6 (2026-12-23)

- GUI: zoom while a mask is painted, up to 8 times: the scroll wheel (or a pinch on a touchpad) about
  the pointer, or the buttons beside the brush. Dragging with the middle or the right button, or with
  Alt held, moves the picture. Close up the preview is drawn at 1080p. A ring shows how large the
  brush is.

## 1.0.5 (2026-12-23)

- The picture's first part wakes when the opening is over, the title card gone and the layout in, or
  without a card the fade in from black, whatever length those have. `--wake-start` still says
  another time (it was 2 s unless said).

## 1.0.4 (2026-12-23)

- GUI: the times of the picture waking up go as far as the song does, not to 600 s.

## 1.0.3 (2026-12-23)

- The picture wakes up (`--wake`): it is all but black as the song starts, its parts come alight one
  by one, flickering as something that catches, and at the time set (on the kick close to it) all of
  it is there at once, with a flash. Up to four parts can be painted (`--wake-1-mask` to
  `--wake-4-mask`), each with a time of its own if wanted; with none painted the brightest parts wake
  first. Glowing carvings are seen in the dark. In the GUI under Living picture, Waking up.

## 1.0.2 (2026-12-23)

- Ghosts on the beat (`--echoes`): a figure in the picture throws copies of its shape in light on the
  kick, the snare or the hi-hat, which slide out from behind it to both sides, blue and red unless
  said, and fade. How many, how far, for how long, how they grow and which way they go can be set. In
  the GUI under Living picture.
- The figure is painted roughly (`--echoes-mask`) and cut out of what is around it, hair and fingers
  too.

## 1.0.1 (2026-12-23)

- Glowing carvings (`--carvings`): the lines cut in a thing in the picture glow like embers, and the
  glow runs along the thing with the sound. What it follows (`--carvings-follow`: a low drone, the
  bass, mids, highs, a drum or nothing), which way it runs and how fast, its colours at both ends,
  how far the light spreads and how much is left when it is quiet. In the GUI under Living picture.
- The thing is painted roughly (`--carvings-mask`), the paint is pulled in to its edges.
- The GUI's masks are painted on a grid twice as fine, with a very fine brush, and can take the
  paint of another mask. Masks painted before look the same.

## 1.0.0 (2026-12-18)

- The first release on GitHub: everything up to 0.9.208, unchanged. From here the third number
  goes up by one with each new feature, as before.

## 0.9.208 (2026-12-18)

- Snow in layers: `--snow-front-cover` (how many flakes fall in front of the cover, the rest behind
  it) and `--snow-front-player` (how many in front of the record player, the title and the lyrics
  too). `--snow-layer` still works and the GUI turns a kept one into these.

## 0.9.207 (2026-12-18)

- The record player's arm is a round tube bending out in a J to a rounded head shell, with a
  counterweight and a round pivot (was a straight line and a box).
- Snow on the record player's arm (`--snow-settle-on arm`), along the tube and on the pivot.
- Snow on the ground settles first where the picture is light, so it follows what is in it, with a
  grainy edge and a bluer thin rim; `--snow-keep-off` paints where none lies (a person standing
  there), in the GUI with the mask brush, Keep snow off here.
- No settled snow while the intro's title card shows: it comes in with the layout and builds up
  from then.

## 0.9.206 (2026-12-18)

- Snow on the title and the by-line follows the letters' own outline, deep where they are flat and
  none where they are steep; on the cover it reaches from corner to corner.
- Flakes with shapes of their own, lumpy clumps and six-armed crystals, turning and tumbling.
- Snow on the ground on a finer grid with sharper edges, so it reads as snow and not as haze.
- `--snow-wave-blur`, the flakes out of focus behind the wave, as the rain's; the blur is one
  function for both.

## 0.9.205 (2026-12-18)

- Snow: `--snow` falls with flakes at depths, swaying and carried by the wind, and settles where
  `--snow-settle-on` says, building up over `--snow-build` seconds: caps on the cover's top edge,
  on the title's and the by-line's letters and the creator's picture (`--snow-depth`), patches on
  the ground and on painted places (`--snow-ground`, `--snow-mask`, `--snow-cover`). In the GUI
  under Weather, Snow, the places painted with the preview's mask brush (Snow settles here).

## 0.9.204 (2026-12-18)

- The fog's ends can be up to 10 times as large and high (were 3), so the start can be wider than
  the frame; also by the rings' corner squares in the GUI.

## 0.9.203 (2026-12-18)

- The fog is weather: `--fog` turns it on (the same as fog among `--fx`, which still works), and in
  the GUI its part moved from Background effects to Weather with a switch of its own. Kept settings
  with the fog among the moving backgrounds have the switch on instead.

## 0.9.202 (2026-12-18)

- The fog where it is painted: `--fog-mask`, places over the frame where the fog is and nowhere
  else, its path giving the way it flows, its speed and where it thins out, so it can follow a
  puddle or a river in the picture. In the GUI painted with the preview's mask brush (Fog goes here).

## 0.9.201 (2026-12-18)

- The fog thicker and reaching its end: `--fog-opacity` up to 3 (its thin parts thick too), and
  `--fog-fade-end`, how much of its path's end it thins out over (0.25 as before, 0 thick to the
  end); the cover's own `--fog-cover-fade-end`.

## 0.9.200 (2026-12-18)

- How strong the rain's splashes are: `--rain-splash-size`, `--rain-splash-height` (how high and far
  the droplets fly, and so how long a splash lasts), `--rain-splash-drops` and
  `--rain-splash-brightness`, for every splash.
- How many splash on each thing on its own: `--rain-on-cover`, `-title`, `-artist`, `-wave`, `-mask`,
  each `--rain-on-objects` unless set. Splashes on things and painted places more and larger than
  in 0.9.199, which were hard to see.
- The wave is one of `--rain-splash-on`'s things (`wave`, `--rain-on-wave`); `--rain-wave-splashes`
  still works and the GUI turns a kept one into these.

## 0.9.199 (2026-12-18)

- Rain splashing on things: `--rain-splash-on` cover (its top edge), title and artist (the tops of
  their letters' ink and the creator's round picture), mask (places painted with
  `--rain-splash-mask`), as many as `--rain-on-objects`. In the GUI under Rain, the places painted
  with the preview's mask brush (Rain splashes here).

## 0.9.198 (2026-12-18)

- Fog on the cover with a look of its own: `--fog-cover-amount`, `-turbulence`, `-soft`, `-opacity`,
  `-travel`, `-color`, `-behind-lights`, `-lights-soft` and `-lights-reach`, each the background's
  unless given. In the GUI the Fog part has a Background and a Cover part.

## 0.9.197 (2026-12-18)

- GUI: the Weather group has a part for Rain and one for Lightning, each folding away on its own.

## 0.9.196 (2026-12-18)

- Beat lights on the beat at a place of their way: `--beats-on-beat` (and per pair) `N` has each
  light born early enough to pass pull point N exactly on its beat, `end` to land in the end box on
  it; the light flares up there. In the GUI on each pair's line and in the right click menus of the
  pull points and the end box.

## 0.9.195 (2026-12-18)

- Rain with the wave: `--rain-wave-blur` blurs the rain where the wave is, as behind its glass,
  and `--rain-wave-splashes` has drops splash on the wave's top edge wherever it is in the frame.

## 0.9.194 (2026-12-18)

- GUI: copying the background tells which picture was copied and its size, and makes the picture
  while the pointer is on the button, so the clipboard gets it at once after the click (a long
  wait, as for a large video, could leave the clipboard as it was). Reading it gives up after 20 s.

## 0.9.193 (2026-12-18)

- GUI: the background to the clipboard, for touching it up elsewhere: "Copy the part shown" (the
  part the video shows at the video's size, before blur and darkening; of a video the frame at the
  playhead) and "Copy the whole picture", saved as a file where the clipboard will not take it.
  Backgrounds can be pasted (Paste on their last card, or Ctrl+V after a click among them); one of
  the frame's shape pasted after copying the part shown fills the background, Part shown reset.

## 0.9.192 (2026-12-18)

- GUI: moving or zooming the background's part shown can carry things along so they stay on the
  same place in the picture: the beat lights' boxes, pull points and keyframes, the boxes placed in
  the frame, and the fog's path. Chosen by "Moving with it" under Part shown and in its picker.

## 0.9.191 (2026-12-18)

- Weather: `--rain` with drops at depths (near ones longer, faster, brighter and out of focus),
  wind lean, splashes and ripples on the ground, and a layer behind the cover, in front of it or
  over everything. `--lightning` strikes at random or on the loudest drum hits, each flashing the
  sky in a few flickers, most with a branching bolt; the rain lights up with it. GUI group Weather.

## 0.9.190 (2026-12-18)

- Boxes have a depth: `layer` background, cover (under the cover, over the spectrum and the beat
  lights behind), front or top (over everything, the text too), for boxes in the frame and boxes
  with the title alike. The older `back` keeps its meaning. In the GUI the Boxes row has Place
  (in the picture or with the title) and Depth apart.

## 0.9.189 (2026-12-18)

- Sizing by the corner square, in the preview and on the thumbnail, moves only the corner pulled:
  the top left corner stays. Ctrl (Cmd) held sizes about the middle as before, Shift held keeps the
  shape of things sized in width and height each for itself. Snapping while sizing lines up the
  edges that move.
- Snapping is left out for one drag with Alt held, no longer Shift.

## 0.9.188 (2026-12-18)

- A thing clicked in the preview stays chosen while its settings panel is open: its frame and
  corner square stay shown and it lies over the other things, which no longer light up under the
  pointer, so it can be moved and sized where others overlap it. Esc, the panel's close button,
  a click on the empty picture or a click on another thing ends it.

## 0.9.187 (2026-12-18)

- The lyrics' drum changes its aspect ratio: the corner square in the GUI sets its width and its
  text size each for itself, with the top left corner held. The title no longer moves when the
  drum grows or shrinks, the drum keeps the room of its default size below the title.

## 0.9.186 (2026-12-18)

- The lyrics' drum can be moved and sized: `--lyrics-x`, `--lyrics-y`, `--lyrics-scale` (its text,
  the drum with it) and `--lyrics-width`. In the GUI it is dragged in the preview and sized by
  the square at its corner like the title, and a click brings up its settings.

## 0.9.185 (2026-12-18)

- GUI: the preview's arrows take pull points that speed the lights up into account: falling
  from the last point, a light leaves it as fast as it passes it and is thrown as far. Along ways
  through pull points dots mark even steps of the lights' time (with the pace and the speed-up),
  far apart where they are fast and close where they are slow.

## 0.9.184 (2026-12-18)

- GUI: the tools that work on the picture (On the picture, the lights' mask, Light boxes,
  Boxes) are under the Video tab, no longer above the tabs; the Preview row stays with the
  player. The tabs stand out as a bar of their own, the one chosen lit.
- GUI: Light boxes a line for what all pairs share (pace, spread, add a pair), then a line for
  each pair (what it is for, gravity, falling from the last point, keyframes, add a point, swap,
  remove) and under it one for each of its pull points (pull, spread, speed by it, its
  keyframes, remove), so it shows which goes with which. The keyframes' line is under the pair
  chosen.

## 0.9.183 (2026-12-18)

- A pull point can speed the lights up as they pass it, as a planet's pull swings a craft by it:
  a fifth number in `--beats-via` (`X,Y,PULL,SPREAD,SPEED`, 0.2 - 5, 1 not at all; a spread of -1
  is that of all), in keyframes too. Faster as they near it, fastest there, slower as they leave;
  through points and falling from the last, they leave the last as fast as they pass it. In the
  GUI Alt and the scroll wheel over a point, or "Speed by it" for the point chosen.

## 0.9.182 (2026-12-18)

- `--beats-layer behind|front|top`: the beat lights going between boxes behind the cover (as
  before), in front of it (under the title, the lyrics and the time) or over everything. In the
  GUI "In front or behind" under Beat lights.

## 0.9.181 (2026-12-18)

- Beat lights falling from the last pull point fall as a thrown thing does: pulled down only,
  ever faster once they turn down, and across at about one pace to their place. They were pulled
  straight at their place, sideways too, so they looked drawn there more than falling.

## 0.9.180 (2026-12-18)

- Beat lights through pull points and falling from the last (`--beats-gravity-after-via`) go
  along the points' way at one speed: each stretch between two points took a like part of the
  time, so a long first stretch was fast and the short ones after it slow.
- `--beats-fade end`: a beat light bright until the last fifth of its life and then out, so one
  with a long way (a climb and a fall) is still seen where it lands; `life`, the default, fades
  it all its life as before. In the GUI "Fades" by the lights' life.

## 0.9.179 (2026-12-18)

- GUI: "For kick, snare, hi-hat" in the light boxes' row, for the pair touched last, where there
  are several pairs: one pair for the kicks, another for the snares, without going to the
  settings pane (`--beats-box-kinds`, `--beats-2-kinds` and so on).

## 0.9.178 (2026-12-18)

- `--beats-gravity-after-via` (and pairs 2 to 4): with gravity, a pair's lights go through its
  pull points first, as up a stem, and from the last one fly on the way and as fast as they came,
  slowing, turning and falling to the end box. Before, pull points only bent the thrown way, so
  the throw could carry the lights far from them. In the GUI "Fall from the last pull point".

## 0.9.177 (2026-12-17)

- `--bars-mirror` (how strong, 0 none), `--bars-mirror-length`, `--bars-mirror-fade` and
  `--bars-mirror-tilt`: the faint mirror image under the bars can be taken away, made stronger or
  fainter, longer or shorter, fade away down its length and lean. The defaults draw it as before.
  In the GUI under Bars.

## 0.9.176 (2026-12-17)

- `--beats-snare-short`: only snare beats that die away fast. The analysis keeps with each snare
  how much of its sound is still there 0.15 s on (a snare's skin and wires leave little, a
  synth's chord or stab in the snare's range about all of it); the setting leaves out those
  holding on, so a noisy synth is not taken for the snare. In the GUI "Only short hits" under
  Beat lights, Snare. The analysis is made anew once for this (its version is 12).

## 0.9.175 (2026-12-17)

- GUI: a box's fade length sliders stand one under the other on a line of their own, their
  names in a column; they kept to one line, which ran out of the box's panel sideways.

## 0.9.174 (2026-12-17)

- Boxes: each side a box fades out to can have its own fade length (`fade_lengths` in
  `--boxes`, like `{"top": 0.2, "left": 0.8}`; the others keep `fade_length`). In the GUI each
  side ticked under Fades to gets its own slider in place of the one Fade length.

## 0.9.173 (2026-12-17)

- GUI: the panel of a thing clicked in the preview opens where it was last moved to for that
  thing (the cover's where the cover's was left, the title's where the title's was), kept by the
  browser between visits; one never moved opens beside the thing as before.

## 0.9.172 (2026-12-17)

- GUI: a light box or pull point with a keyframe at the time shown is drawn red.
- GUI: "Keyframe here" in the light boxes' row, and K: a keyframe at the time shown for both
  boxes of the pair touched last and its pull points that have keyframes, each where it is now
  (a pair without keyframes starts having them).
- GUI: a right click no longer chooses the text under it, so no popup of a chosen text comes up
  over the right click menus (in fields the system's menu is as it was).

## 0.9.171 (2026-12-17)

- GUI: keyframes chosen in the light boxes' keyframe list: a click chooses one (and goes there),
  Ctrl (Cmd) click adds or takes away one, Shift click chooses all between the one chosen before
  and this one. A right click on one of several chosen offers to delete them all (the pair's
  boxes' and pull points' keyframes at those times); Delete does too.

## 0.9.170 (2026-12-17)

- GUI: the light boxes' keyframes, pull points and the round they go (`--beats-from-keys`,
  `--beats-to-keys`, `--beats-via` and pairs 2 to 4, `--beats-keys-loop`, `--beats-keys-loop-from`)
  belong to the song they were set for: kept with it, never in what a new song starts with, in
  presets or in templates, as the title and the lyrics' timing are. Those kept from before as
  what a new song starts with are left out of it.

## 0.9.169 (2026-12-17)

- GUI: a click on a thing in the preview (the cover, the title, the by-line, the bars, the large
  spectrum, the record, the stars' point, the fog's ends, the wave's and the ring's size handles,
  a box, a light box or a pull point) brings up its settings in a panel floating beside it, not
  over it, to try them with the picture in view. Changes there and in the settings pane show in
  both. The panel moves by its head and closes with Esc, its button or a click on the picture;
  All settings opens the thing's group in the pane and shows it.

## 0.9.168 (2026-12-17)

- Fix: a box with the title (the dark area behind it, `--title-shade` too) came in only when the
  title card's sliding title had landed, all at once. It now comes in with the rest of the
  layout as the title card goes.

## 0.9.167 (2026-12-17)

- `--vignette` with `--vignette-size`, `--vignette-soft`, `--vignette-round`, `--vignette-color`
  and `--vignette-layer`: the frame darker (or tinted) towards its edges, how dark, how far in,
  how gradually, oval or round, and over the background only, all but the text, or everything.
  Drawn once, so it costs no time a frame. In the GUI: a Vignette group under Background.

## 0.9.166 (2026-12-17)

- GUI: Shift and the scroll wheel over a pull point change its pull, 0.1 a notch (0 - 3); the
  wheel alone still changes its spread. A wheel a browser turns sideways with Shift counts too.

## 0.9.165 (2026-12-17)

- A pull point's spread (`--beats-via-random`, a point's own fourth number) is now how far about
  the point the lights go by it: each light takes the point at a place of its own in a ring
  about it (at 1 a fifth of the frame's height out), so they go as a band along the way. It was
  a share of the pull taken more or less at random, which flung the lights far from the way
  where a point is far off it, and the preview's arrows showed that since 0.9.163. The preview
  draws each point's ring dashed. In the GUI "Pull varies" is now "Spread about points".

## 0.9.164 (2026-12-17)

- GUI: Shift with the left or right arrow goes to the light boxes' keyframe before or after (the
  pair touched last, its pull points' too, through every round where they go round). The arrows
  alone still move half a second.

## 0.9.163 (2026-12-17)

- A pull point's own spread: a fourth number in `--beats-via` (`X,Y,PULL,SPREAD`, in keyframes
  too), in place of `--beats-via-random` for that point. In the GUI the scroll wheel over a point
  changes it, 0.05 a notch (a touchpad's small steps added up), shown beside the point; Spread in
  the row for the point chosen. The preview's arrows spread as the lights do.
- GUI: in a pair with keyframes, a box or pull point without any that is moved (or whose pull or
  spread is changed) gets keyframes by itself: one where it was at the keyframe in effect, one
  where it is put now.

## 0.9.162 (2026-12-16)

- Pull points can move, each with keyframes of its own: in `--beats-via` a point is
  `SECONDS:X,Y[,PULL]` keyframes separated by `|`. They go as the boxes' keyframes do (easing,
  going round) and the lights on their way follow the point.
- GUI: right click a pull point for its keyframes (the same menu as a box's, with Remove this
  pull point). A point with keyframes is ringed; dragging it or changing its pull then sets its
  keyframe at the time shown. Its keyframes are in the pair's keyframe list, and Remove keyframe,
  the list's menu and turning Keyframes off take them too (a point stays where it is).

## 0.9.161 (2026-12-16)

- `--beats-keys-ease smooth|ease|straight`: how the light boxes go between keyframes: on a curve
  through them (as before), easing into and out of each, or straight. In the GUI: Between.
- GUI: the keyframe in effect (the last one passed, the box on its way from it) is filled in the
  keyframe list, in the round too. While the song plays the boxes in the preview follow their
  keyframes every screen frame; they moved only when the player said where it was, a few times
  a second, so they went in jumps.

## 0.9.160 (2026-12-16)

- `--beats-keys-loop-from`: the round of the light boxes' keyframes can start later than 0: the
  keyframes before it are an opening passed once, and the end of the round is its start again
  (a keyframe at 3.54 s and a round ending at 18.54 s: at 18.54 the boxes are where they are at
  3.54 and go on to the keyframe after it).
- GUI: right click a keyframe in the list (or a box at a keyframe) for "Round starts here" and
  "Round ends here"; the round's keyframes are tinted, its first and last edged. The list's menu
  also goes there and removes the pair's keyframes at that time. Previous and next keyframe go
  through every round.

## 0.9.159 (2026-12-16)

- Light box keyframes can be as close together as wanted: they are kept to the millisecond (they
  were written to the hundredth), and the GUI takes a keyframe at the time shown only where it is
  that very time (it took any within a twentieth of a second, so a new one near it changed that
  one instead). The list labels them with as many decimals as tell them apart. No more limit of
  64 keyframes a box.

## 0.9.158 (2026-12-16)

- GUI: a right click on a light box opens its menu: add or remove a keyframe at the time shown
  (one box at a time, so only the start box or only the end box can move), go to the previous,
  next, first or last keyframe (into the round before or after where they go round), go round
  with the video or every so many seconds or not, and remove all of the box's keyframes, which
  leaves it where it is.

## 0.9.157 (2026-12-16)

- `--beats-keys-loop`: the light boxes' keyframes go round, every so many seconds or with the
  background video (`video`: one round of it, crossfade and pingpong counted), the last keyframe
  going on smoothly to the first. In the GUI: Go round in the Light boxes row; keyframes are set
  at the time within the round, and those past its end are struck through.

## 0.9.156 (2026-12-16)

- GUI, Light boxes row: Keyframes for the pair touched last. Turned on, each box gets a
  keyframe where it is; dragging a box then sets its keyframe at the time the preview is at, and
  the boxes move with the preview's time. The keyframes are listed by time (click one to go
  there); Remove keyframe takes away those at the time shown. Turned off, after asking, the boxes
  stay where they are.

## 0.9.155 (2026-12-16)

- GUI, Light boxes row: Pace; Add pull point, which puts a point halfway from the pair's last
  one to its end; the points dragged in the preview and double clicked to take them away; Pull
  for the point chosen and Pull varies. The arrows in the preview follow the bent ways. Pull
  points, keyframes and the pace are also in the settings pane under Where they start and go.
  Pairs taken away, added or swapped keep, clear or turn round their points and keyframes.

## 0.9.154 (2026-12-16)

- `--beats-pace`: how a light without gravity goes over its way between the boxes: as the depth
  has it (as before), at one pace, faster and faster, or slow at both ends.
- `--beats-via` (and `--beats-2-via` to `-4-via`): points the lights' way bends towards, each with
  how strongly it pulls, the way a smooth curve through them; `--beats-via-random` gives each
  light more or less of the pull, so they spread around the way. With or without gravity.
- `--beats-from-keys` and `--beats-to-keys` (and pairs 2 to 4): the boxes moving through the
  song, placed at moments of it and going smoothly between them. A light starts where its start
  box is when its beat is heard and follows a moving end box on its way.

## 0.9.153 (2026-12-16)

- Boxes: areas of colour over the picture, as many as wanted, each anywhere and as large as
  wanted (`--boxes`, a JSON list). Each is in the frame, over the background or over the cover
  and the spectrum, or goes with the title; each has its darkness, colour, softness, corners and
  the sides it fades out to. The dark area behind the title is now one of these: `--title-shade`
  and its options still make it, and settings kept in the GUI with them are turned into a box.
- GUI: a Boxes row under the preview adds a box, chooses one (or click it in the preview),
  changes its place and look, and removes it; each box is dragged and sized in the preview like
  the other things. The title's dark area left the settings pane for it.

## 0.9.152 (2026-12-16)

- `--bars-shadow`, `--bars-shadow-blur`, `--bars-shadow-x`, `--bars-shadow-y`: a shadow under
  each band of the bars, how dark, how soft and where it falls. In the GUI: under Bars.
- `--spectrum-color custom` with `--spectrum-color-1` and `--spectrum-color-2`: the bars and the
  ring in colours of one's own, from the first at the low bands to the second at the high ones.
  In the GUI: Colours under Spectrum, then the two colours.

## 0.9.151 (2026-12-16)

- The dark area behind the title can be sized (`--title-shade-width`, `--title-shade-height`,
  about its middle), moved from the text (`--title-shade-x`, `--title-shade-y`; it still goes
  with the text) and faded out to any of its sides (`--title-shade-fade top,bottom,left,right`,
  over `--title-shade-fade-length` of it). In the GUI it is dragged and sized in the preview.
- `--title-scale` and `--artist-scale`: the title's and the by-line's text sizes. In the GUI the
  two have a square at their corner in the preview to size them by, as the other things have.

## 0.9.150 (2026-12-16)

- GUI fix: the help under the settings flickered up and down many times a second with the
  settings scrolled to their end. The box grew with a longer text, the settings over it moved up
  under the pointer, which then pointed at a setting with a shorter text, and back. The box now
  keeps one height, six lines; the few longer texts scroll inside it.

## 0.9.149 (2026-12-16)

- `--bars-layer under|over`: the bars under the cover, as before, or over it. Moved onto the
  cover they were hidden behind it; over, they are in front of the cover and of what is drawn on
  it, and under the title and the lyrics. In the GUI: "Under or over the cover" under Bars.

## 0.9.148 (2026-12-16)

- `--intro-blur` and `--intro-darken`: the background under the title card with its own blur and
  darkening, beside `--intro-saturation` and `--intro-vibrance`. Each is as the background's
  unless set. Where the look differs it goes over to the background's own as the layout comes
  in, with the same ease in and out, for a picture, a background video and a cover video alike.
  In the GUI: "Title card blur" and "Title card darken" under Opening and end.

## 0.9.147 (2026-12-16)

- The bars under the cover can be moved and sized: `--bars-x` and `--bars-y` (px at 1080p),
  `--bars-width` and `--bars-height` (0.2 - 3 times, about their middle). Their colours stay
  those of the cover's bottom edge, spread over the bars wherever they are. In the GUI they are
  dragged in the preview, the square at their corner makes them wider and higher, and a double
  click puts them back; the numbers are under Bars, Placement.

## 0.9.146 (2026-12-16)

- GUI: the wave and the ring round the cover are sized with the mouse on the preview, as the
  large spectrum and the record are. Each has a small square on its edge: the wave's in the
  middle of its top, pulled up or down for its height, the ring's beside the cover where its
  bars end, pulled out or in for how far they reach. The frame follows while the square is
  held, and a double click on it puts the size back. Also in Video live.

## 0.9.145 (2026-12-16)

- `--title-shade` and `--title-shade-soft`: a dark area behind the title and the by-line, for
  backgrounds they are hard to read on. The first is how dark it is (0, the default, is none),
  the second how it ends: a plate with round corners at 0, more and more of a soft cloud up
  to 1. It is as large as the two texts and follows them where they are moved. In the GUI:
  "Dark area behind title and by-line" and "Its edge, how soft", under Title and lyrics.

## 0.9.144 (2026-12-16)

- GUI: a song's menu in the list is in groups with a faint line between them: the song here
  (Rename, More info, Give a template), its links, its cover, its being published, and Delete.
  Copy YouTube link is right under Copy link to Mureka, the two most often used together, with
  Open on Mureka and Open on YouTube after them. Where a song has no YouTube link yet the two
  YouTube items are greyed instead of missing, so every item keeps its place.

## 0.9.143 (2026-12-16)

- GUI: a published song can have its YouTube link. Ticking Published asks for the video's
  address (leaving the question keeps the mark without one). Beside the title the link then
  shows as On YouTube, with Edit to change it or take it away; the song's menu in the list has
  Open on YouTube, Copy YouTube link and Add or Change the YouTube link, and More info shows it.
  Only addresses at youtube.com (also m. and music.) and youtu.be are taken. A song given a
  link is marked published if it was not. Kept in the song's folder with its other notes.

## 0.9.142 (2026-12-16)

- GUI: the thumbnail's picture is chosen by sight. Right under the thumbnail there is a row of
  small pictures: the video's cover, then every picture and video the song has been given, as a
  cover or as a background. A click makes one the thumbnail's picture. The choice was there
  before, as a list of file names at the end of the thumbnail's settings, which stays.

## 0.9.141 (2026-12-16)

- GUI: a video still named for a title the song had before is told. Right after a rename a
  window names it and asks: give it the name of now, delete it, or leave it. Left, it is told
  on in the song's menu ("A video has the old name...", and Old name among what is known of the
  song) and in the song's files. A renamed video keeps what is noted of its render. Where a
  video with the name of now is there already, rendered since, the old one can only be deleted
  or left. A video given a name of its own is not counted. Works for songs renamed with the
  version before this one too.

## 0.9.140 (2026-12-16)

- GUI: Rename in a song's menu in the list. The song gets a name of its own here: in the list,
  in its video (unless the video has a title set) and in the names of new video files, and its
  folder is named for it. The song on Mureka is not touched, and fetching it again keeps the
  name, where a fetch used to write Mureka's title back. The menu then also tells what the
  song is called on Mureka; that name, given again, takes one's own away.

## 0.9.139 (2026-12-16)

- `--wave-color` and `--wave-color-2`: the wave in a colour of one's own. It had the three
  colours made from the cover's strongest one and no way to say otherwise. The first is its
  line, the filling under it and the part played; the second, where given, the line's two ends,
  running into the first in the middle. In the GUI: Colour and Colour at the line's ends, among
  the Wave settings.

## 0.9.138 (2026-12-16)

- GUI: a bar under the frame in "Choose the part shown" moves it through the song, to see what
  the part chosen looks like in other places without closing the window. It starts where the
  playhead is and leaves the playhead alone. For the background's part the frame of another
  place is drawn at once; the cover's picker asks the program for the picture of that place.

## 0.9.137 (2026-12-16)

- GUI: choosing the background's part shows the result at once, while the frame is moved. Each
  picture came from the program, a second or so apart, because a picture means a browser started
  and a background cut and blurred by ffmpeg. Now the video's own page runs in the picker, as in
  Video live, and the browser draws the background for it: the part inside the frame, blurred,
  darkened and coloured as the settings say. That takes a few hundredths of a second. It is
  close to the program's background, not the same to the last level (another kind of blur, no
  grain, the vibrance only roughly), so when the frame is let go the page is made anew and shows
  the program's own. The cover's and the thumbnail's pickers are as they were.

## 0.9.136 (2026-12-16)

- GUI: the window of "Choose the part shown" is as wide as the browser's window lets it be, and
  what comes of the choice gets the room: about 1170 px wide in a 1920 px window, where it had
  under 600. The picture to choose in keeps about a third.

## 0.9.135 (2026-12-16)

- GUI: "Choose the part shown" shows what comes of the choice in its own window, beside the
  picture: the video's frame at the playhead with the part as the frame has it now. It is drawn
  anew while the frame is dragged, sized or zoomed, before it is let go, one picture after the
  other as fast as they are drawn. Before, the result was only in the preview behind the window,
  to be looked at after closing it. For the background's part and the cover's; the thumbnail's
  picker shows the thumbnail a moment after the frame is let go. The program draws these apart
  from the preview's own pictures, so neither stops the other.

## 0.9.134 (2026-12-16)

- `--spectrum-color background`: a black or grey background no longer gives a ring in strong
  colours that are nowhere in the picture (green under a night sky). A dark colour's hue hangs on
  a few levels between its channels, and making it vivid blew that up. The ring now gets only as
  much colour as the background has there: grey bars over black, full colour where it has some.
- The same choice also coloured the glow round the cover (`--glow-colors cover`) by the
  background. The glow is in the cover's colours again, whatever the ring's are.

## 0.9.133 (2026-12-16)

- `--spectrum-color background`: the ring and the bars in the colours of the background where it
  shows just outside the cover, not of the cover's own edge. Read from the background's picture as
  the frame shows it, so the colours follow a background video frame by frame; with a
  `--background` of its own the ring then goes with that picture. In the GUI: Colours, among the
  Spectrum settings.

## 0.9.132 (2026-12-15)

- Stars: a star's trail no longer vanishes when its head leaves the frame. A star started anew
  as soon as its head was past the edge, which took a long trail (`--stars-trail`) away in one
  frame while it still reached far into the picture. It now goes on until all of it, from the
  trail's end to the head, is past the edge. Frames with stars differ from before, as the stars
  start anew at other times.

## 0.9.131 (2026-12-15)

- `--gpu` takes the OpenGL way by default (`--gpu-api gl`; Vulkan is `--gpu-api vulkan`). Measured
  on a Ryzen 7 with a Radeon 780M, 10 workers, a render with much to put together: 689 ms a frame
  in software, 688 ms with Vulkan (the compositing stayed in software), 312 ms with OpenGL
  (compositing, canvases and raster on the GPU): 14.5 to 32.1 frames a second. Software drawing
  stays the default without `--gpu`: its frames are the same on every machine, the GPU's differ a
  little in edges and scaled pictures.

## 0.9.130 (2026-12-14)

- `--gpu-api vulkan|gl`: a second way for Chromium to the GPU. With Vulkan (as `--gpu` was, and
  still is by default) a Radeon 780M drew the canvases and did the raster, but Chromium kept
  putting the page together in software, which is where a frame's time goes: no frame came the
  sooner. With `gl` (ANGLE on the system's OpenGL through EGL) a headless Chromium composites on
  the GPU as well. `mvg_cost.py` tries both and shows for each what ended up on the GPU. In the
  GUI: "GPU through", under Advanced, shown with "Chromium draws on the GPU".
- Where `--gpu` is set and the compositing stays in software, the warning names the other way to
  try and adds what Chromium's log holds against its GPU.

## 0.9.129 (2026-12-14)

- With `--gpu`, the `drawing:` line also says what Chromium really does on the GPU, as Chromium
  tells it itself: `[compositing GPU, canvas software, raster software]`. The device's name, which
  was all the line had, comes from the page's WebGL and only says a GPU can be reached: Chromium
  can still put the page together and draw its canvases in software, and a render is then no
  faster for the GPU. The render warns when the compositing stays in software, and `mvg_cost.py`
  shows the three in its GPU row, before the device's name.

## 0.9.128 (2026-12-14)

- GUI: the live video tells its frame rate. While the song plays, the note under the preview
  says once a second how many of the video's frames were drawn in that second, how many were
  left out, and at what size.

## 0.9.127 (2026-12-14)

- `mvg_cost.py` also tries the render with Chromium drawing on the GPU (`--gpu`), and tells what
  it drew with in the end.

## 0.9.126 (2026-12-14)

- The blur behind the wave is many times cheaper. It was left to the browser (a pane with
  `backdrop-filter`), which blurred what is behind the wave anew every time it put the page
  together, at full size: on one Chromium a tenth of a frame's time, on another (Alpine's) near
  two thirds of it, 1.6 s a frame where 0.57 s without the blur. The background and its living
  lights are now blurred here, only when they change, at a size that goes by the blur (a blur of
  28 px on a picture a quarter the size), and drawn in the wave's shape; the moving background's
  blur behind the wave is made the same way. The picture is the same to the eye (a level or two
  of 255 apart, eight at most on the frames compared).
- The blur behind the wave now fades in with the wave at the title card's end. It came all at once
  when the card was over.

## 0.9.125 (2026-12-14)

- `mvg_cost.py` shows the render under way and how far it is while a row is in the making, where
  it said nothing until the row was done.

## 0.9.124 (2026-12-14)

- `mvg_cost.py`: what each part of a render costs on the machine it runs on. Given a render's
  arguments it renders a short stretch as it is and again with each effect, each spectrum, the
  PNG frames and the number of workers changed one at a time, and prints a frame's time and the
  frames a second for each.

## 0.9.123 (2026-12-14)

- More workers by default where the GPU encodes: three for every four CPU threads, not one for
  every two. A worker is then little more than its Chromium, and half the machine stood idle (8
  workers kept 8.7 of 16 threads busy).

## 0.9.122 (2026-12-14)

- Chromium keeps its shared memory in /dev/shm where that has room (512 MB a worker at 1080p), and
  is only told to use files under /tmp where it has not. It was always told so before, which with
  a Chromium that keeps shared memory as files put every picture of every frame through the disk:
  in a container, through its layered filesystem. The render warns when it sees shared memory in
  files on a disk, with the /dev/shm size to give the container.
- The default number of workers counts a container's memory limit, and the `processor:` line tells
  how much of the time work stood still for want of memory, the disk or a processor.

## 0.9.121 (2026-12-14)

- After a render a line tells how much of the machine was kept busy, by Chromium and by ffmpeg:
  `processor: 7.4 of 16 threads busy on average (...)`, with what held it back where the machine
  says so (a limit on the threads that may be used, time taken by others on the same host,
  waiting for a disk). The default number of workers goes by the threads that may be used, not by
  all the machine has.

## 0.9.120 (2026-12-14)

- Rendering is quicker with the same pictures. A frame's picture is handed to the encoder while
  Chromium works on the next frame, and with a still cover and background a frame is drawn in the
  round of painting its picture is made in, so Chromium puts the page together twice for a frame
  where it did so three times. About a tenth less time for a frame with many effects on two
  cores; the frames are the same byte for byte (checked over 300 frames, also with the machine
  under load). The time line after a render counts the drawing by the page's own clock there.

## 0.9.119 (2026-12-14)

- Title card: the background can have colours of its own under it. `--intro-saturation` and
  `--intro-vibrance` (each as the background's unless said) set them, and where they differ the
  colours go over to the background's own as the layout comes in, with ease in and out. For a
  still background, a cover video's and a background video alike. "Title card saturation" and
  "Title card vibrance" under Opening and end in the GUI.

## 0.9.118 (2026-12-14)

- Fix: the blur behind the wave (`--wave-blur`) showed under the title card, in the wave's shape,
  before the wave itself was there. It now comes in with the wave at the title card's end.

## 0.9.117 (2026-12-14)

- Wave: the blur behind it takes the moving background too. Stars, bokeh, spores and fog are out
  of focus where they are in the wave's area, by as much as the picture is there
  (`--wave-blur`, and `--wave-progress-blur` for the part played), and sharp outside it. The
  cover's glow and the ring stay as they are.

## 0.9.116 (2026-12-14)

- Wave: `--wave-progress-blur` gives the part of the wave played so far a blur of its own behind
  it (px at 1080p, 0 - 60; unless said, as `--wave-blur`), more or less than the rest: the
  progress then shows in how sharp the picture is behind the wave. "Blur behind the fill" under
  Wave in the GUI, with a progress fill.

## 0.9.115 (2026-12-14)

- Wave: `--wave-blur` puts what is behind the wave's area out of focus, as through frosted glass
  (px at 1080p, 0 - 60, default 0): the background under the curve, up to the wave's line.
  "Blur behind the wave" under Wave in the GUI.

## 0.9.114 (2026-12-14)

- The picture's lights: light can be painted in. `--living-lights-add` is a second mask, with a
  level for each place: there is light there whatever the picture shows, as much as painted,
  for the living lights, the spores and the fog alike. For a part the finder leaves out as too
  dim or too large and even. In the GUI the lights' mask brush has "Paints": Keep lights out or
  Add light, with "Light" 15 - 100 % for how much; the two masks are shown in red and green
  and cleared each by itself. Added light counts also where the picture's own is kept out.

## 0.9.113 (2026-12-14)

- Moving backgrounds: each has its own speed. `--stars-speed` and `--bokeh-speed` are new (0.1 - 3
  times); the spores' is `--spores-rise` ("Speed, rising") and the fog's its trip time. "Speed"
  for all of them together is gone from the GUI, and a Bokeh part holds the bokeh's. Songs,
  presets and templates kept with the old speed are turned into each effect's own, as fast as
  they were. `--fx-speed` still works on a command line, on top of the others.

## 0.9.112 (2026-12-14)

- GUI: the settings of what is dragged on the picture fold away. Where the cover, the title and
  by-line, the record and the large spectrum are and how large, the stars' point and the fog's
  two paths are in parts named Placement, and the part of the cover's and the background's
  picture shown in parts named Part shown: shut until opened, as these are set by dragging and
  their numbers seldom by hand. Each still tells how many of its settings are changed, and a
  search looks into them. A part can now be inside another part (the fog's Placement in Fog).
  The time stamps' places stay as they were: those are only set by their numbers.

## 0.9.111 (2026-12-14)

- GUI: the settings stand in sets. Within every group and every part of a group, the settings
  that belong together stand together, with a faint line between one set and the next: the
  background's look, its colours, the part of it shown and its video; the fog's shape, its look,
  how the lights show through, and each end of its path; a drum's sizes and its colours; each
  pair of the beat lights' boxes; and so on through all of them. A few settings moved to stand
  with their own: the spores' blur by their brightness, the large spectrum's bar width by its
  bars, the notes' opacity by their sensitivity. A line is only drawn between settings that
  are showing.

## 0.9.110 (2026-12-14)

- Background: `--background-saturation` and `--background-vibrance` make its colours stronger or
  weaker: saturation all of them alike (0 grey - 3 times), vibrance the dull ones more than the
  strong (-2 - 2), each down as well as up. "Saturation" and "Vibrance" in Background in the GUI.

## 0.9.109 (2026-12-14)

- Spores: the background's motes are blurred with the background. Over a blurred background
  they were sharp points; they are now out of focus as it is: larger, an even glow, fainter.
  `--spores-blur` ("Blur on the background" in the GUI) says how much if not the background's
  own blur; 0 keeps them sharp. Over a background shown sharp nothing changes, nor on the cover.

## 0.9.108 (2026-12-14)

- GUI: the fog's "Takes" is "Trip time": how long the fog takes from its path's start to its
  end.

## 0.9.107 (2026-12-14)

- Spores: as large and as far-going against the picture on the cover as on the background.
  They went by each place's height, so on the cover, which shows the whole picture small, a
  mote was nearly twice as large against a mushroom as on the background, and rose twice as far.
  They now go by how large the picture is shown in each place, the background's zoom counted:
  with the usual square cover the cover's motes are a little over half the size they were, the
  background's as before.

## 0.9.106 (2026-12-14)

- Fog: it is blurred a little, and `--fog-soft` ("Softness" in the GUI) sets how much. Fine,
  wild or flat fog came out as thin lines with edges; blurred, its wisps run into each other.
  0 leaves it as it came, higher gives an even haze.

## 0.9.105 (2026-12-13)

- Fog: one flowing, billowing whole instead of separate drifts. The fog was a number of soft
  shapes going along the path each on its own line, which showed as lumps passing by the same
  way every time. It is now as thick at each place as a field of smooth random numbers says,
  which flows along the path, is pushed about and changes as it goes: thick and thin places
  that run together and never come the same. `--fog-turbulence` sets how much it billows.
  `--fog-amount` is now how fine it is (few large banks to many small wisps), "Fine wisps" in
  the GUI, where "Each takes" is "Takes". The path, its rings, the sizes, the cut around lights
  and the pace along the path are as they were.

## 0.9.104 (2026-12-13)

- Fog: there is fog at the path's start. A drift faded in while already on its way, at its
  fastest, so little of it was seen at the start, least of all at a flat start that the path
  leaves upwards. Each drift now wells up at the start first, lying there for the first seventh
  of its time while it fades in, and then goes, gathering way.

## 0.9.103 (2026-12-13)

- Fog: two settings for how it is cut out around the picture's lights. `--fog-lights-soft`
  sets how soft the edge is (it was fixed and fairly hard), so the fog can thin out towards a
  light from further away. `--fog-lights-reach` sets how much of the picture the fog stays
  clear of, for the fog alone: turned up, the whole of a glowing thing and not only its
  brightest part. In the GUI "Lights, soft edge" and "Lights, how much is kept clear" in the
  part Fog.

## 0.9.102 (2026-12-13)

- Fog: the fog is where the rings of its path show it. It faded in over the first seventh of a
  drift's time, in which a drift, fastest at the start, had gone a quarter of the path: the fog
  first showed well past its start. It now fades in by how far it has come, within the size it
  has at the start. It was also about twice as wide as the ring at each place; a drift now
  keeps within the fog's size there, so for the spread it had the rings have to be made about
  twice as wide.

## 0.9.101 (2026-12-13)

- GUI, the lights' mask: an Invert button turns the mask round, paint where there was none and
  none where there was paint. On an empty mask it paints over everything, so that only the
  places then erased have lights that count.

## 0.9.100 (2026-12-13)

- Spores and fog on the cover: `--spores-on` and `--fog-on` say where each is, `background`,
  `cover` or both (default both). On the cover they are in the cover's own picture, cut off at
  its edges and moving with it: the motes leave the cover's lights, the fog is cut out where
  they are, and all sizes go by the cover's size. The cover's fog has a path of its own
  (`--fog-cover-from-x` and the others, in parts of the cover), with rings and a bend of its
  own on the cover in the GUI.
- Fog: the fog's two ends can be ellipses. `--fog-from-height` and `--fog-to-height` set how
  high the fog is there against its width (as high as wide unless said), a flat bank or a tall
  one. In the GUI the square at a ring's corner makes it wider and higher, each for itself; a
  circle stays one while the pointer goes out about as far across as up and down.

## 0.9.99 (2026-12-13)

- GUI: the square a thing in the preview is sized by stays in reach. Where the thing's right
  bottom corner is past the preview's edge, as with a ring of the fog's path low in the picture
  or the spectrum moved down, the square goes to a corner that is in the preview. A ring whose
  middle is outside it has its middle handle and its name at the edge. Sizing goes by how far
  the pointer is from the thing's middle against where it took hold, so it no longer jumps a
  little when the square is first moved.

## 0.9.98 (2026-12-13)

- GUI: a setting's choice buttons go on a second row where one row is too short for their
  words ("Moving background" with its four, "Instead of lyrics"). They were cut off to their
  first letters.

## 0.9.97 (2026-12-13)

- Fog: `--fx fog`, fog that drifts into the picture along a path. It starts large and near,
  follows the path getting smaller and slower, and thins out where the path ends; the picture's
  own lights show through it (`--fog-behind-lights`), so it passes behind and around what glows.
  The path is its start, its end and a bend (`--fog-from-x/-y`, `--fog-to-x/-y`,
  `--fog-bend-x/-y`) with the fog's size at each end (`--fog-from-size`, `--fog-to-size`); how
  much, how thick, how fast and what colour are `--fog-amount`, `-opacity`, `-travel` and
  `-color`. In the GUI a button under "Moving background", the part "Fog", and "Show the fog's
  path" under the preview: a ring at each end and a point at the bend, dragged and sized on the
  picture, with snapping as for the other things there.

## 0.9.96 (2026-12-13)

- Spores: `--fx spores`, a third moving background. Motes of light leave the picture's own
  lights (the parts the living lights light up, by the same reach and mask), each in the colour
  of the place it left, rise, sway and fade out; every kick pushes them on and lights them up
  for a moment. `--spores-count`, `-size`, `-opacity`, `-life`, `-rise`, `-drift` and `-push`
  set them; in the GUI a button under "Moving background" and the part "Spores".

## 0.9.95 (2026-12-13)

- Living lights: a bright sky or haze no longer counts as one of the picture's lights. A light
  is now what stands out from its surroundings: from how bright and coloured a place is goes
  most of what the places around it are, so a large bright part is left alone and a glowing
  thing against the dark is not. Colour counts for more than brightness, and of what has no
  colour only what is all but pure white, as a white lamp is. The lit parts have a soft edge,
  which also takes the steps out of the lights of a background shown blurred.

## 0.9.94 (2026-12-13)

- Living lights: a mask keeps bright spots out. `--living-lights-mask` takes a picture that is
  dark where the picture's bright parts are not to count as its lights. In the GUI "Paint the
  lights' mask" under the preview paints it over the preview with a brush in three widths, with
  Erase (or Shift) and "Clear the mask"; it is kept with the song.

## 0.9.93 (2026-12-13)

- Living lights: `--living-lights` has the picture's own lights follow the music. What is bright
  and strong in colour in the background and in the cover (glowing things, lamps, neon) is found
  once and lit up further on the beats, with light spreading around it, and sinks back. The cool
  lights and the warm ones each follow a drum of their own (`--living-lights-cool`,
  `--living-lights-warm`: kick, snare, hat, bass or none; default kick and snare). How much,
  how far it spreads, how much of the picture counts and how slow the afterglow is are
  `--living-lights-strength`, `-glow`, `-reach`, `-sensitivity` and `-fade`; where,
  `--living-lights-on background,cover`. In the GUI "The picture's lights come alive" under
  Background effects.

## 0.9.92 (2026-12-12)

- GUI, Loop: the two edges of the part marked on the timeline are taken hold of and moved. The
  part is drawn over the timeline's sections, where they hid all but a strip of it.

## 0.9.91 (2026-12-12)

- GUI: what is under the preview is in rows by what it is for, each with its name: the player
  with the clock and Loop; Preview (Video live, Lights live, Preview after changes, the size,
  Preview now); On the picture (Snap, the stars' point, the boxes); Light boxes (gravity for the
  pair touched last, then Swap, Add and Remove). It was one run of boxes and buttons that broke
  wherever the window had it break.

## 0.9.90 (2026-12-12)

- GUI: Loop. Playing starts over at the end of the song, or of a part of it marked on the
  timeline (Shift and drag, or the I and O keys at the playhead), and so goes on while settings
  are tried in the live video or with the lights live.

## 0.9.89 (2026-12-12)

- Cover pulse: `--pulse` has the cover pulse on kicks without a glow too; it came only with the
  glow. In the GUI its settings are a part of their own, "Cover pulse" under Background effects,
  always there, with the switch "Cover pulses on kicks" (it read "Cover stays still on kicks"
  and showed only with the glow on).

## 0.9.88 (2026-12-12)

- Several things at once: `--fx stars,bokeh` has both moving backgrounds together, and `--panel`
  takes several of the record, the large spectrum, the notes and the words (`vinyl,notes`), all
  in the place under the title, to be moved and sized apart. In the GUI "Moving background" and
  "Instead of lyrics" have a button for each. One of each is as it was; settings kept with the
  old single words carry over.

## 0.9.87 (2026-12-12)

- GUI: snapping. What is dragged in the preview or on the thumbnail lines up with the other
  things and the picture: edges and middles go to edges and middles that are near, any to any,
  and a line with marks and words shows what met what. For moving, for sizing, and for the beat
  lights' boxes and their edges. "Snap" turns it off, Shift while dragging leaves it out once.
- GUI: while the title is dragged the by-line's frame goes with it, as the by-line does.
- GUI: a place set by dragging is kept to a ten thousandth of the frame (it was a thousandth,
  two pixels of a 1080p video), so what lines up in the preview lines up in the video.

## 0.9.86 (2026-12-12)

- Beat lights: `--beats-life-distance` (in the GUI "Life by distance") lets a light live by how
  far it has to go between its boxes: a short way a short life, the pair's longest way all of
  `--beats-life`. Off unless said, where every light lives the same.

## 0.9.85 (2026-12-12)

- Glow behind the cover: the cover's shadows no longer lie over it. They darkened the halo, most
  under the cover's lower edge, as if the light there were put out. The halo is now light added
  over the shadows, which darken the spectrum and the background as before. Videos with a glow
  look a little different for it; those without one are as they were.

## 0.9.84 (2026-12-11)

- Stars: `--stars-react` (in the GUI "Speed follows music") says how much their speed goes with
  the music. It always did in full: faster with the bass and ahead on each kick, which long
  trails make very plain. At 0 they fly at one even speed.

## 0.9.83 (2026-12-11)

- `--fx-over-spectrum`: the stars still showed through a ring drawn from the cover's centre
  (`--ring-from center`), whose bars come nearer and reach further than what was cut out for
  them, and faintly through the wave's filling. The ring is cut out by the bars' own shapes with
  their round ends, and the bars' and the wave's shapes are made fully solid.

## 0.9.82 (2026-12-11)

- Stars: the round ones and the sparks have a tail, as long as `--stars-trail` says and fading
  as `--stars-trail-fade` says, where only the streaks had one. A trail of 0 gives them without
  a tail, as they were.

## 0.9.81 (2026-12-11)

- `--fx-over-spectrum`: the stars no longer show through a see-through spectrum. What it takes
  away went by how solid the spectrum is drawn, so a spectrum of low opacity, the soft glow of
  the ring's bars and the wave's filling let them through. It now goes by the setting alone: the
  ring is one band as far out as its bars reach, the bars and the wave their shapes made solid.

## 0.9.80 (2026-12-11)

- GUI: the stars' point could not be taken hold of where it lay on the record or the large
  spectrum, whose frames were over it. It is now over the other frames.

## 0.9.79 (2026-12-11)

- Moving background: `--fx-over-spectrum` (in the GUI "Strength over spectrum") makes the stars
  or the bokeh fainter where the spectrum is: under the ring around the cover, the bars and the
  wave, in their shape as they move. 1, the default, shows them through it as before.

## 0.9.78 (2026-12-11)

- GUI: the place the stars come from is a clear ring named "Stars" on the preview, to drag
  anywhere (it was a faint ring, at the cover's middle hard to see), and "Show the stars' point"
  under the preview hides it, as "Show the boxes" does the beat lights' boxes.

## 0.9.77 (2026-12-11)

- Stars: the shapes are chosen each for itself, any of streak, round and spark together
  (`--stars-shape streak,round`; in the GUI a button for each under "Shapes"), where it was one
  of them or all three. `mixed` and settings kept with it are all three as before.

## 0.9.76 (2026-12-11)

- Cover pulse: settings of its own. `--pulse-size` says how far the cover grows (it was 1.6 % at
  most, hardly seen), `--pulse-on kicks` has it jump on the kick drum's beats as found in the
  music where it otherwise follows the bass, `--pulse-sensitivity` says which kicks or how large
  a jump of the bass count, and `--pulse-smooth` how quick the pulse is, apart from the halo's
  calmness. In the GUI under "Cover stays still on kicks". Unless said the pulse is as it was.

## 0.9.75 (2026-12-11)

- GUI: the buttons of a choice were cut off where their names are of unlike length ("Glow
  colours"): each is now as wide as its name and its share of the room left, the glow's choices
  are called One, Cover and Own, and a choice whose names do not fit side by side is a list (the
  time stamps' "Row").

## 0.9.74 (2026-12-11)

- Beat lights with gravity: the pull is now towards where a light ends all its life, so every
  light gets faster on its way there, as a thing that falls. A light thrown towards its end
  used to be held back (it came in slowing down, or went past and returned) or, with gravity
  like the ground's, went there at an even pace.
- GUI: what was changed is kept at once when the page is closed or hidden; closing it within a
  moment of a change could lose that change. "Gravity" under the preview names the pair it is
  for where there are several.

## 0.9.73 (2026-12-11)

- Glow behind the cover: several colours. `--glow-colors cover` (in the GUI "Glow colours: From
  the cover") gives each part of the halo the colour the cover has at its edge there, by itself
  and following a moving cover; `--glow-colors own` takes up to four colours of one's own
  (`--glow-color`, `--glow-color-2` to `-4`) round the halo, turned by `--glow-turn`. One colour
  all round stays what it is unless said.

## 0.9.72 (2026-12-11)

- Beat lights: gravity like the ground's, for each pair with gravity by itself
  (`--beats-gravity-ground`, `--beats-2-gravity-ground` to `-4-gravity-ground`; in the GUI "Like
  the ground" beside "Gravity"). The pull is that of the whole end box: straight up or down for a
  wide box, sideways for a tall one. A light keeps its pace across, so it never turns back
  sideways, and it lands at its place in the box. The gravity towards each light's own place
  stays as it was.

## 0.9.71 (2026-12-11)

- Beat lights: `--beats-after-intro` (in the GUI "Start after the title card") leaves the title
  card without lights: they start with the beats heard once the card is gone. Off unless said, as
  the lights were.

## 0.9.70 (2026-12-11)

- Beat lights: gravity, for each pair of boxes by itself (`--beats-gravity`, `--beats-2-gravity`
  to `-4-gravity`; in the GUI "Gravity" under the preview, for the pair touched last). The lights
  are thrown out of their start box in directions of their own and pulled to their place in the
  end box: they slow down, turn and speed up towards it, like drops of a fountain.
  `--beats-gravity-throw` says how hard they are thrown, `--beats-gravity-spread` in which
  directions. The arrows on the preview show the bows.

## 0.9.69 (2026-12-11)

- GUI, thumbnail: the square at the corner of a thing's frame sizes it around its middle: the
  words, the by-line, the creator's picture and the cover beside the words.
- Thumbnail: `--text-scale` goes up to 2, larger than the layout has room for, and keeps the
  lines the words have at their largest at every size (below 1 they used to be fitted anew, which
  could put them on fewer lines; `--rows` or `--lines` say how many there shall be).
  `--cover-size` sizes the split layout's cover.
- GUI, thumbnail: a drawing asked for twice at the same moment could leave the picture as it was;
  the newest asking is now always drawn.

## 0.9.68 (2026-12-11)

- GUI, thumbnail: the words, the by-line, the creator's picture and the cover beside the words are
  dragged on the thumbnail itself, as the video's things are in the preview; a double click puts a
  thing back.
- Thumbnail: `--avatar-right` and `--avatar-down` move the creator's picture from its corner,
  `--cover-right` and `--cover-down` the cover of the split layout.

## 0.9.67 (2026-12-11)

- Thumbnail: `--rows` (in the GUI "Rows") puts the big words on exactly that many rows, 1 - 4,
  where `--lines` only said how many at most. The breaks fall where the rows come out most alike
  in width.

## 0.9.66 (2026-12-11)

- Beat lights: several pairs of a start box and an end box, up to four (`--beats-pairs`), each for
  all kinds of beat or only for some (`--beats-box-kinds`, `--beats-2-kinds` to `-4-kinds`): the
  bass drum can come from the bottom and the snare from the sides. A light takes one of the pairs
  that are for its kind. In the GUI "Add a pair" and "Remove pair" under the preview, the boxes
  numbered, and "Swap start and end" swaps the pair touched last. One pair gives the video it gave.
- GUI: a box being dragged stays held where the pointer goes over other things on the preview.

## 0.9.65 (2026-12-11)

- Stars: where they come from and how they spread. `--stars-x` and `--stars-y` move the place
  from the cover's middle (in the GUI a small ring marks it in the preview, to drag);
  `--stars-spread` and `--stars-spread-y` say how wide and how tall they spread, `--stars-hole` how
  far out the nearest begin, and `--stars-arc` with `--stars-direction` send them out in a fan
  where they went all around.
- GUI: "Swap start and end" beside "Show the boxes" puts the beat lights' start box where the end
  box is and the other way round, each with its point, at once.
- GUI: "Background effects" comes right after "Background".

## 0.9.64 (2026-12-11)

- Stars: a trail can fade towards its end (`--stars-trail-fade`, "Trail fades", 0 as strong all
  along - 1 down to nothing).
- GUI: a choice of several longer words is a list, where its buttons side by side went past the
  panel's edge (the stars' shape; also where the beat lights start, with the boxes off). Buttons
  side by side no longer get wider than their row.

## 0.9.63 (2026-12-11)

- The glow behind the cover breathes again. It followed how strong the bass is, eased calmly, and
  through a song whose bass never lets up that held it at one strength, around four fifths, as if
  it stood still. What is shown is now where its strength is between the least and the most of the
  last seconds (`--glow-react`, "Glow breathes", 0.7 unless said; 0 is the glow of before): in such
  a song it went between 62 and 93 of 100, now between 26 and 97.
- The glow has more settings: its strength (`--glow-opacity`), its reach (`--glow-size`) and its
  colour (`--glow-color`).
- The stars have settings of their own, under "Stars" in Background effects: how many, their size
  and how unlike in size, their opacity, the length of their trail, their shape (a streak, a round
  point, a spark with four rays, or mixed) and two colours with how many have the second and how
  far each may be towards the other.

## 0.9.62 (2026-12-11)

- The large spectrum (`--panel visualizer`) has settings of its own, "Large spectrum" in the GUI:
  its bars mirrored or standing up (`--viz-style`), a bar's width (`--viz-bar`), its colours from
  the low end to the high (`--viz-color-1`, `--viz-color-2`, the cover's unless said), its opacity
  (`--viz-opacity`), its size (`--viz-width`, `--viz-height`) and place (`--viz-x`, `--viz-y`).
  How many bars it has is "Bands" (`--bands`), as before.
- GUI: the large spectrum is dragged in the preview, and made wider and higher, each for itself, by
  the square at its corner; a double click puts it back.

## 0.9.61 (2026-12-11)

- The record's grooves are the song's. The ring the arm's head is at when a part of the song plays
  is as light as that part is loud and bright in sound: full parts with much in the high pitches
  have the fine grey rings the whole record had, quiet parts are nearly black, as the bands
  between a record's tracks are. They were the same rings for every song, with dark bands at
  random.

## 0.9.60 (2026-12-11)

- GUI: the cover, the title and the by-line are dragged in the preview, as the record is: a frame
  shows over each when it is pointed at, and a double click puts it back. The title takes the
  by-line with it, the by-line moves for itself.
- `--cover-right` and `--cover-down` move the cover (parts of the frame; the bars, the ring and the
  glow go with it), `--artist-x` and `--artist-y` the by-line for itself (px at 1080p). "Title, to
  the right" and "Title, down" reach across the whole frame.

## 0.9.59 (2026-12-11)

- Music notes: every moment at which tones start clearly has a note. A voice's line stays where
  it is strongest, so a tone starting plainly somewhere else had none and the staff stood still
  while something was heard. Where neither voice has a note at such a moment, the strongest of
  the tones starting is one. In a song of picked guitar and electric piano three in four clear
  starts now have a note within 0.08 s at the usual sensitivity, where half had.
- Music notes: up to 4 a second are shown at the usual sensitivity (3 before).
- Songs analysed before are analysed again at their next preview or video.

## 0.9.58 (2026-12-11)

- Music notes: a note is on the staff before it is heard, a second unless said (`--notes-early`,
  "Notes come early"), so it sits on its line when its sound comes. It appeared as it was heard
  and was at once lifted out of the staff, back on its line only a third of the way along (1.8 s
  at the usual pace), so a note was off its line for most of the time one looked for it. The lift
  (`--notes-pop`) is now a third of a second, as the note is heard.

## 0.9.57 (2026-12-11)

- Music notes: two voices are followed where there was one line, a lower (D3 to B4) and an upper
  (C5 to E6), each as a line of its own. One line through all pitches stayed with the stronger
  instrument and never showed the other, a guitar under an electric piano say.
- Music notes: more of them and quicker. Notes of a voice may be 0.15 s apart (0.25 before), and
  at the usual sensitivity up to 3 a second are shown (1.6 before). `--notes-sensitivity` shows the
  same part of both voices.
- Music notes: a voice is put on the staff as a whole, by octaves, the lower voice in the staff's
  lower half and the upper in its upper. Each note was folded into the staff for itself, so a line
  that only stepped down past the staff's range leapt up a seventh.
- Songs analysed before are analysed again at their next preview or video.

## 0.9.56 (2026-12-11)

- The record can be moved and sized: `--vinyl-x` and `--vinyl-y` (parts of the frame's width and
  height) and `--vinyl-size` (0.3 - 3 times its usual size, about its middle). In the GUI it is
  dragged in the preview, and sized by the square at its corner, which show when the record is
  pointed at; a double click puts it back. The same as "Record moved right", "Record moved down"
  and "Record size" under Record.

## 0.9.55 (2026-12-11)

- The record (`--panel vinyl`) is no longer flat and true: it goes a little round its spindle as
  it turns, the arm's head rides up and down on it and swings in and out with every turn, a faint
  gleam goes round with the disc and the light on it sways. `--vinyl-warp` ("Record warp", 0 - 1,
  0.5 unless said) says how much; 0 is the record of before, still but for its label.
- GUI: the option the live view is made with (`--live`) is no setting: it was listed under
  Advanced since 0.9.53.

## 0.9.54 (2026-12-11)

- Music notes: the tune is followed as a line. The strongest pitch of each moment was taken for
  itself, so where several voices sound (a guitar's picked chords, a lead over them, a bass's
  overtones) the notes were now the one's and now the other's, true tones an octave or two apart,
  and looked thrown at the staff. Now the way through the song is taken that holds the most of the
  pitches' strength for the least leaping, resting where nothing stands out and picking a line up
  where it was left. In a song of picked guitar over glitchy bass the steps from note to note went
  from 7 semitones in the middle (a third of them an octave or more) to 2 (one in 25); on made-up
  songs with a known tune, 69 of 100 notes found are the tune's, where 31 were.
- `--notes-sensitivity` ("Notes sensitivity" under Music notes): how many of the notes found are
  shown, from a quarter of the usual ones, the strongest, to the softer starts between them as
  well. It changes at once, without the music being gone through again.
- Songs analysed before are analysed again at their next preview or video.

## 0.9.53 (2026-12-10)

- GUI: "Video live" under the preview: the whole video in the preview's place, moving with the
  song as it plays. The bars, the wave, the ring, the glow and the pulse, a moving cover, the
  lyrics and the beat lights, as the video has them, seen and heard without rendering. It is the
  video's own frame page, made for the settings as they are (`mvg_drum.py --live`, for the GUI)
  and run by the browser at the preview's size and the video's frame rate; a setting changed
  shows after a moment, the view of before staying until then. Paused, it shows the frame at the
  playhead. "Preview now" and the preview's size are the live view's while it is on.

## 0.9.52 (2026-12-10)

- GUI: choosing in the colour chooser the very colour it opened with is taken, where the field held
  no colour (`auto`, or nothing set). It was taken for no change: the field then read `#ff0000`
  while the setting stayed `auto`, and a kick's lights kept the colours for all kinds. The same
  for the thumbnail's colours left to the cover. Opening the chooser and closing it without
  choosing still changes nothing.

## 0.9.51 (2026-12-10)

- GUI: the chooser beside a colour's field is faint and dashed where the field holds no colour
  (`auto`, or nothing set), and says so. It showed the colour it would open with as if it were
  in use: red beside a kick's "Colour 1" set to `auto`, where the kick's lights then have the
  colours for all kinds or the cover's, white beside an empty "Colour 2".

## 0.9.50 (2026-12-10)

- Beat lights: the hits of a fast snare roll in a full mix get their lights. Over guitars, a synth
  bass and a voice such a hit is no even rise over the snare's range (the rest of the mix rises and
  falls at its own pitches in the same moment, by more than a soft, fast hit adds), so it was taken
  for no snare, at any sensitivity. A roll is now found by what it is: quick bursts at an even pace
  (sixteenths and faster), each making most of the range's pitches a little louder. Its hits count
  uneven as they are, and at half the jump a beat takes else.
- Songs analysed before are analysed again at their next preview or video.

## 0.9.49 (2026-12-10)

- GUI, thumbnail: "Move right" and "Move down" of the words and of the by-line reach across the
  whole picture (1200 px either way, 700 px up or down), where 400 and 300 px took a title from
  the top to the middle and no further.
- GUI, thumbnail: "Words at" (Top, Bottom) of a full picture is with the other settings of the
  words, above "Move right", where it was among the picture's and not found.

## 0.9.48 (2026-12-10)

- Beat lights: snares are found in a full mix, where a song with hi-hats or cymbals all the way
  through and a wall of guitars got no snare light at all, however sensitive. The snare's rise was
  counted only as far as it was more than what the song's hi-hats bring into its range, and with a
  hi-hat at every beat that was the snare itself. Only what the kicks bring is taken off now.
- Beat lights: a snare roll going on for seconds keeps its lights. A hit is a jump against what
  the range holds between hits in the second around, and a long roll fills its own second; it is
  now set against the five seconds around too, where those hold less.
- Beat lights: fewer snare lights at what is no snare (a kick with a strum and an organ chord at
  the same moment): a snare has to be in more of its range, and nearer to the strong ones around.
- Songs analysed before are analysed again at their next preview or video.

## 0.9.47 (2026-12-10)

- GUI: a lyrics line with a time that cannot be meant is marked red and said above the text, where
  it was read without a word and then never showed: a start or an end after the song's end (a :
  where the . goes makes minutes of seconds, 0:28:00 for 0:28.00, and the note says so), an end
  before the start. `mvg_drum.py` says the same of lines with a time after the song's end.

## 0.9.46 (2026-12-10)

- GUI: "Lights live" shows the lyric drum too, where the video has lyrics: over the lights, at
  the place and width the last preview had it, rolling with the song as it plays.

## 0.9.45 (2026-12-10)

- GUI: "Delete from this computer" in a song's menu (right click on it in the list): after a
  warning naming its folder, how many files and how much, the song's folder is deleted with all
  that is in it (the music and covers, corrected lyrics, settings, thumbnail, what was added, the
  videos rendered) and the small pictures kept of it. Not to be undone; the song on Mureka is not
  touched and can be fetched again. Refused while a video of the song is rendered or it is being
  fetched; the open song is closed when it is the one deleted.

## 0.9.44 (2026-12-10)

- Thumbnail: the creator's line under or over the big words no longer takes room from them. The
  words were made smaller to leave it room, much smaller when they are bent and on one line, as
  the arc takes room too; they are now as large with the line there as with it beside the
  picture or in a corner, and the line is moved by its own offsets (`--artist-x`, `--artist-y`)
  where it would be in the way. Thumbnails with the line under or over words that were held back
  by their height come out with larger words.

## 0.9.43 (2026-12-10)

- Video: a brightness for each kind of beat's lights, `--beats-kick-brightness`,
  `--beats-snare-brightness` and `--beats-hat-brightness`, times `--beats-opacity`; and
  `--beats-strength`, how much a beat's strength shows in its light (a stronger beat's light has
  always been larger and brighter: 1 is that, 0 all lights alike, above 1 the weak ones weaker
  still). In the GUI "Brightness" in each kind's part, and "Beat strength shows".

## 0.9.42 (2026-12-10)

- Video: a size for each kind of beat's lights, `--beats-kick-size`, `--beats-snare-size` and
  `--beats-hat-size`, times what `--beats-size` makes them (default 1). In the GUI "Size" in each
  kind's part of Beat lights.

## 0.9.41 (2026-12-10)

- Video: beats that the new way of finding them (0.9.39) left out. The hits of a snare roll, which
  were no jump against a range still full of the hit before, and too close to be told apart:
  the music is now gone through in steps of 23 ms (were 46), a jump is set against what the range
  holds between hits (not just before), and beats can be 0.09 s apart (the kick's 0.15), up to 4 a
  second. A snare at the same time as a kick or a hi-hat, of which too much was taken off: it now
  counts as far as it is more than those bring, and has to be wide as well as even. Beats of a
  soft passage, which were too weak against the strong ones of the whole song: now against the
  strong ones of the seconds around. On twelve test songs (rolls and soft passages among them):
  snares 444 of 466 with 40 false ones (were 356 with 8), kicks 979 of 1029 with 14 false (were 974
  with 3); a sensitivity of 0.25 has 403 snares with 4 false. The kept analysis of each song is
  made anew once.
- Fixed: "Lights live" showed nothing for a song opened while it was on until the lights or the
  view were turned off and on again: the lights' beats were only asked for when a setting
  changed, and a song whose beats were not found yet was not asked about again once they were.
  Each song opened is now asked for, and again until its beats are there.

## 0.9.40 (2026-12-10)

- Video: new defaults for the beat lights. They go between the two boxes unless `--beats-no-boxes`
  (`--beats-boxes` is still taken and no longer needed): from a strip along the frame's bottom
  (`--beats-from-box` -0.006,0.85,1.028,0.145) to a small box right of the middle (`--beats-to-box`
  0.657,0.621,0.12,0.053, `--beats-to-point` 0.511,0.529), the end following the start
  (`--beats-follow` 0.7). Lights for the kick and the snare (`--beats-kinds`), every kick red and
  every snare blue (`--beats-kick-color-1` #ff0000, `--beats-snare-color-1` #2400ff, each kind's
  first colour with a chance of 1; `auto` as a colour is none, the cover's colours); larger and
  slower (`--beats-size` 1.95, `--beats-life` 3.8, `--beats-depth` 0.21). Whether there are lights
  at all is as before (`--beats`, or the music notes). A command line of before gives other
  lights now unless it names these; in the GUI the songs, presets and templates kept before keep
  the lights they had, the defaults of then written into them where they have lights.

## 0.9.39 (2026-12-10)

- Video: the beats are found by what their sound is like, where they were found by a rise in a
  range of pitches alone, which much else in a song makes too (a snare light at voices, guitars
  and every hi-hat; a kick light at bass notes), and filled up to the most allowed a second. Now a
  snare or a hi-hat is a burst of noise (a rise even over its range, as a skin, a clap or a cymbal
  makes and a note does not), the snare's less what the kicks and hi-hats of the song bring into
  its range; and every beat is a jump against what its range held just before. On test songs with
  known drums among bass, strummed guitar, organ, woodblock and a voice: snares 233 of 254 found
  with 8 false ones (before: all found, with 594 false), kicks 637 of 645 with 3 false (before 609,
  with 458 false). The kept analysis of each song is made anew once, and the lights of existing
  songs change with it.

## 0.9.38 (2026-12-10)

- GUI: parts of a settings group that fold away under a heading of their own, so a group with many
  settings shows a few at a time. Beat lights has them: Kick, Snare and Hat (each kind's
  sensitivity and its two colours), Colours for all kinds, and Where they start and go. Shut until
  opened and kept as left; each tells how many of its settings are changed, and a search looks
  into them.

## 0.9.37 (2026-12-10)

- GUI: "Lights live" under the preview: the beat lights alone in the preview's place, moving with
  the song as it plays, to see and hear how they go with the music without rendering. Drawn by
  the code that draws them in the video (now a file of its own, `mvg_lights.js`, which is to be
  beside the others, with the view's page `mvg_lights.html`), at the places of the last preview;
  settings, sensitivities and the boxes change them at once.

## 0.9.36 (2026-12-10)

- Video: how easily a sound counts as a beat, for each kind: `--beats-kick-sensitivity`,
  `--beats-snare-sensitivity` and `--beats-hat-sensitivity`, 0 - 1 (default 0.5, the beats as they
  were found before). Higher finds more of them, lower keeps the clearest. In the GUI under Beat
  lights. The music's beats are found at all sensitivities at once and kept, so the kept analysis
  of each song is made anew once (a moment at its next preview or render).

## 0.9.35 (2026-12-10)

- Video: `--beats-follow`, with `--beats-boxes`: how much the place a beat light ends at in the end
  box follows the place it started at in the start box, 0 (not at all, as before) to 1 (the same
  place of the box). In between, a light from the left more likely ends to the left, without
  that being sure. "End follows start" in the GUI, where the arrows on the preview show it.

## 0.9.34 (2026-12-10)

- Video: two colours of its own, each with its chance, for each kind of beat's lights:
  `--beats-kick-color-1`, `--beats-kick-chance-1`, `--beats-kick-color-2`, `--beats-kick-chance-2`
  and the same for `snare` and `hat`. A kind with colours of its own goes by them; `--beats-color-1`
  and `-2` are for the kinds without ("All: colour 1" and 2 in the GUI, where each kind's colours
  are under Beat lights while the kind is lit).
- GUI: "Speed into the screen" of the beat lights in steps of 0.01 from 0 to 1, where it went to 3
  in steps of 0.05: the speeds in use are at the low end. Higher ones, up to 3, can still be
  typed in its field or given as `--beats-depth`.

## 0.9.33 (2026-12-10)

- Video: `--beats-kinds`, the beats that get a light (default all three: kick, snare, hat), in
  place of `--beats-leave-out`, which named the ones without and was easy to read the other way
  round. In the GUI "Lights for" in place of "Leave out": the chosen kinds are the lit ones.
  Kept settings and presets are turned round when read, and `--beats-leave-out` on a command line
  still works as it did.

## 0.9.32 (2026-12-10)

- GUI: the left and right arrow keys move the playhead half a second back and on, and the preview
  follows. Not while the keys mean something else: in a text, on a slider, in a list, in a
  rendered video or an open window.

## 0.9.31 (2026-12-10)

- Video: the beat lights from one box of the frame to another, `--beats-boxes` with
  `--beats-from-box`, `--beats-to-box` (left, top, width and height in parts of the frame; any size,
  down to a line or a point, and any place) and `--beats-from-point`, `--beats-to-point` (where in
  its box most lights are: half of them to each side of the point). A light goes all the way from
  its place in the start box to its place in the end box in its life, anywhere in the frame and
  under the cover. In the GUI ("Use start and end boxes" under Beat lights) the two boxes are drawn
  over the preview, to move, to size by their edges and corners and with their points to drag,
  with arrows showing the ways the lights will take; "Show the boxes" under the preview hides
  the drawing alone, the lights keep to them.

## 0.9.30 (2026-12-09)

- Video: two colours of one's own for the beat lights, each with the chance of a light getting it
  (`--beats-color-1`, `--beats-chance-1`, `--beats-color-2`, `--beats-chance-2`); the lights left
  over keep the cover's colours. In the GUI under Beat lights: Colour 1 and 2, each with its chance
  once set.
- Fixed: an encoder that stopped in the middle of a part (a GPU whose driver reset the card under
  the VAAPI encoders: "Broken pipe") ended the whole render. The part is rendered again, up to
  three times, and the video comes out the same; if it keeps stopping the error says to use
  `--encoder cpu` or fewer workers. An unforeseen error in a worker is reported too, where it
  could leave the render waiting.

## 0.9.29 (2026-12-09)

- Video: the beat lights with the lyrics too, `--beats`: behind the lyric drum, or the record, the
  spectrum or the words, with the same settings as under the music notes. In the GUI the Beat
  lights settings are always there, with a Beat lights switch (off by default but with the music
  notes).

## 0.9.28 (2026-12-09)

- Video: the part of its picture or video the cover shows: `--cover-x`, `--cover-y` and
  `--cover-zoom`, where before a cover of another shape than its picture (`--cover-aspect`) was
  always cut from the middle. A 16:9 video as a 1:1 cover of any part of it.
- GUI: "Choose the part shown" under the covers on the Video tab and among the Cover settings: a
  frame in the cover's shape to drag and resize over the cover's picture or video.

- GUI: the cover's shape is called Aspect ratio and chosen from a list (the picture's own, 1:1, 4:5,
  3:4, 9:16, 4:3, 3:2, 16:9, or another typed as width:height), among the Cover settings and in the
  window where the part shown is chosen. It was a text field called Shape.

## 0.9.27 (2026-12-09)

- Video: a background of its own, `--background FILE`: a picture, or a video that plays looped
  behind everything at its own length, whatever the cover is (`--background-loop`,
  `--background-fade` as the cover's). `--background-blur` and `--background-darken` say how much
  of the background's look it gets, also one made from the cover: both 0 show it sharp, as it is.
  `--still-background` and the part shown (`--background-x`, `-y`, `--background-zoom`) work on it
  as on the cover's.
- GUI: the background is chosen on the Video tab, the cover's picture or any picture or video of
  the song's folder, kept with the song; Blur, Darken, Video loop and Loop crossfade among the
  Background settings.

## 0.9.26 (2026-12-09)

- Lyrics on and off: `--no-lyrics` leaves the lyrics out of a song with timed lyrics, which is then
  drawn as an instrumental (under the title the record unless another is chosen, the title card at
  its full length). In the GUI a Lyrics switch in Title and lyrics, above Lyric size, for songs with
  timed lyrics; off, the lyrics' settings are hidden. Kept with each song, not in presets.
- The Lyrics switch decides: a song with timed lyrics shows them on the drum unless `--no-lyrics`,
  whatever `--panel` says; `--panel` (in the GUI Instead of lyrics, shown only without lyrics) is
  what is under the title where no lyrics are shown. Before, a panel chosen there hid the lyrics
  with the switch on.
- GUI: Lyric size is called Text size, as it sizes the title, the creator's name and the words
  under the title too, with or without lyrics; lyrics is no longer among the choices under the title
  where there are none to show.

## 0.9.25 (2026-12-09)

- GUI: only the settings that have an effect are shown. Each setting and group has a rule of when
  it is in effect, kept in mvg_gui.py and followed as settings change: the lyrics' settings only
  with the lyrics, the record's, the notes', the beat lights' and the words' only with those (each
  a group of its own), a cover video's loop, crossfade and still background only with a video as
  the cover, the shadow's spread only with a shadow, the base colour only with a dimmed background,
  the title card's line and length only with a title card, the time's settings only with a time
  shown, an effect's speed only with an effect, the glow's calmness only with the glow, the ring's
  and the wave's settings only with those styles, the progress line's only with a progress fill,
  the encoder's own settings only for that encoder. The thumbnail's form likewise. Groups whose
  feature is off are left out instead of dimmed.
- GUI: what is under the title is chosen in Title and lyrics (Under the title): lyrics, record,
  spectrum, notes, words or nothing, nothing turning the lyrics off for a song with lyrics too.
  Searching the settings for any of these words finds it.
- GUI: the program's --version and --analyse are no longer shown as settings.

## 0.9.24 (2026-12-09)

- GUI: the preset lists (the video's and the thumbnail's) only hold the presets to use, and show
  the one in use. Update and Delete are buttons beside the list for the preset in use, instead of
  entries in the list; Update stands out once the look has changed since the preset was used.
- Video, music notes: where the beat lights flare up can be moved across too (`--beats-x`, px at
  1080p), beside down (`--beats-y`); in the GUI Start, to the right, next to Start, down.

## 0.9.23 (2026-12-09)

Faster renders, every frame the same as before to the last pixel (checked by comparing the captured
frames of renders before and after, with one worker and with several).

- After a render a line tells where the workers' time went: per frame the drawing, the capturing and
  the encoding, and how long the workers took to be ready.
- More workers by default: half the CPU threads up to 16 (8 before), no more than there is about
  1 GB of free memory for each; and a worker for each second of video (4 s before), so a short test
  render uses them too.
- A worker starting in the middle of the song runs the frames before its own with the canvases not
  shown, so Chromium does not fill them in for nobody: about a tenth of the time they took.
- Music notes: each glowing shape cost two layers the size of the whole canvas; now only as far as
  the note reaches. The canvas goes on under the staff only as far as a beat light can get, not half
  a frame always. Together about a fifth off a frame's time with the notes.
- A frame's picture is taken out of Chromium's reply without reading megabytes of it as JSON, a
  third of the time in which Python's workers wait for each other.
- `--beats-spread`, which `--beats-random-x` and `--beats-random-y` took over from in 0.9.22, is
  taken again on the command line and in kept settings, as the two it stands for.
- Fix: beat lights with a wide random start could start outside the area beside the cover, where
  they were cut off along its edge or not seen; they are now turned back in at its edges. The GUI's
  random sliders go to 1100 px, the widest that area gets (a tall cover), instead of 900.
- Fix: the music notes follow the lead (the voice or instrument on top) instead of any sudden
  sound: they were found where the sound between 200 Hz and 2 kHz jumped, which a snare or hi-hat
  does as much as a new note, and missed notes sung or played smoothly. Now the drums are taken
  out of the spectrum first, the lead's pitch is followed with its overtones (not a bass's or a
  chord's an octave under it), and a note is where that pitch starts. On test songs with a known
  melody under drums, bass and chords: 93 % of the lead's notes found instead of 65 %, and 1 %
  of the notes drawn not the lead's instead of 39 %; with a quieter lead or a voice with vibrato
  and a low male voice similar gains. Songs are analysed anew for it (about 6 s for 4 minutes).
- Fix: beat lights near the right side of the area beside the cover were cut off along a straight
  line short of the frame's edge; they now glow on to the frame's edge, and on the left over the gap
  to the cover.

## 0.9.22 (2026-12-09)

- Video, music notes: the beat lights' randomness set apart for where they start and where they go,
  across and up and down each (`--beats-random-x`, `--beats-random-y`, `--beats-random-to-x`,
  `--beats-random-to-y`, px at 1080p), also for lights at their kinds' places. Replaces
  `--beats-spread`. In the GUI under Beat lights.

## 0.9.21 (2026-12-09)

- Video, music notes: beat lights can come from the left, the right or both sides
  (`--beats-from`), each flaring up at a random place near that edge (`--beats-spread`, the same
  in every render) before going into the screen towards their one destination. In the GUI under
  Beat lights, Come from and Random spread.

## 0.9.20 (2026-12-09)

- GUI: only the settings of the panel chosen under the title show: the record's speed with the
  record, the notes' settings and the Beat lights group with the notes, the words' with the words;
  auto as the video has it (the drum with timed lyrics, the record without).
- Fix: large or low beat lights were cut off along a line under them, the panel's edge; they are
  now drawn whole, over the wave along the bottom.

## 0.9.19 (2026-12-09)

- Video, music notes: the beat lights have settings of their own: which kinds show
  (`--beats-leave-out`), brightness (`--beats-opacity`, now apart from the notes' opacity), size
  (`--beats-size`), how long each lasts (`--beats-life`), how fast they go into the screen
  (`--beats-depth`, now apart from the staff's depth), where they go (`--beats-to-x`,
  `--beats-to-y`) and where they flare up (`--beats-y`). The defaults draw them as before. In the
  GUI under Beat lights.

## 0.9.18 (2026-12-09)

- Video: `--title-x` and `--title-y` move the title and the by-line together, px at 1080p, such as
  to line the title up with the cover's top; the lyrics or what is instead of them keep their
  place, and the title card's words slide to where they are moved. In the GUI under Title and
  lyrics.
- Fix: a render with music notes could stop with a page error (a colour with NaN) when a frame
  fell exactly a beat light's life after a beat, as rounding made the light a hair older than its
  life.

## 0.9.17 (2026-12-09)

- GUI: what a setting does in a popup beside it when it is pointed at for a moment, for every
  setting in Settings (its help) and in the thumbnail's form (the help of `mvg_poster.py`'s option
  it is made from). Gone at a click, a key or a scroll.

## 0.9.16 (2026-12-09)

- Video, music notes: the staff's depth into the screen chosen at three places, its start, middle
  and end (`--notes-depth-start`, `--notes-depth-middle`, `--notes-depth`, each 0 - 2), with a
  smooth curve through them seen in perspective: an end far in stays at its edge, a middle far in
  sinks away between them. 0, 0.1 and 0.4 (the defaults) and 0, 0.25 and 1 are the gentle and the
  strong bend of the earlier single setting. Replaces the 3D curve of the staff in 0.9.14, whose
  notes crowded together at strong bends. The GUI calls the notes' opacity Notes opacity.

## 0.9.15 (2026-12-09)

- GUI: a button back to the default (a round arrow) beside every setting, in Settings at the end
  of each row and in the thumbnail's form at the end of each name, faint while the setting has its
  default. In the thumbnail a row resets all it holds (the words and their Capitals, a colour and
  its automatic choice, the part of the picture as its across, up and down and zoom).

## 0.9.14 (2026-12-09)

- Video, music notes: the beats as lights going into the screen instead of a rhythm line. Each
  flares up when heard, as large and bright as the beat is strong, and sinks away towards a point
  far off on the right (as fast as `--notes-depth` sends it): the kick the largest, the snare and
  the hi-hat smaller and lighter. Fewer notes on the staff: the strongest only, a quarter second
  apart at least and 1.6 a second at most on average. Songs are analysed anew for this.
- Video, music notes: `--notes-depth` bends the staff into the screen as a curve in 3D, seen in
  perspective: it turns more and more along its length, up to running almost straight into the
  screen at its free end at 1, shrinking and climbing towards the horizon with the notes on it.

## 0.9.13 (2026-12-09)

- The music's notes and beats found once a song and kept in `analysis.json`, for every preview and
  render after (found anew when the audio changes); `mvg_drum.py --analyse` finds them anew, with
  its progress. The GUI analyses a song when it is first opened, in the background with its
  progress under The music on the Video tab, has a button to analyse it again, and lets a
  preview wait for an analysis under way.

## 0.9.12 (2026-12-09)

- Video, music notes: in 3D, set by `--notes-opacity`, `--notes-pop` (a note coming out of the
  staff when it is heard, then settling back) and `--notes-depth` (the staff's free end bending
  into the screen).

## 0.9.11 (2026-12-09)

- Video, music notes: the rhythm on a line of its own under the staff, the kick under it, the
  snare on it and the hi-hat a cross above it, each where it starts in the song
  (`--notes-no-rhythm` leaves it out).

## 0.9.10 (2026-12-09)

- Video, music notes: the music's own notes. Each is born when a note starts in the song (where
  the sound between 200 Hz and 2 kHz rises clearly), as high on the treble staff as the strongest
  pitch it starts with, a half, quarter, eighth or sixteenth by the time until the next. Found
  once from the whole song, so every worker draws the same notes.

## 0.9.9 (2026-12-09)

- Video: music notes in the lyrics' place (`--panel notes`): a semi-transparent five line staff
  waving like a flag, notes born on the beat while the music plays, as high on it as the music's
  weight is, in the cover's colours, riding the waves out (`--notes-travel`, `--notes-wave`).
  The fading lines of 0.9.8 are `--panel words` now (`--words`, `--words-every`, `words.txt`).

## 0.9.8 (2026-12-09)

- Video: notes in the lyrics' place (`--panel notes`), lines fading in one after another
  (`--notes`, or `notes.txt` in the song folder, else genres, moods, tempo and "Instrumental"
  from Mureka; `--notes-every`).

## 0.9.7 (2026-12-09)

- Video: a large spectrum in the lyrics' place (`--panel visualizer`), bars mirrored above and
  below a middle line in the cover's colours.

## 0.9.6 (2026-12-09)

- Video: a record in the lyrics' place (`--panel vinyl`), the default for an instrumental: the
  cover as its label turning at `--vinyl-rpm`, its arm moving in from the edge as the song goes,
  its sheen brighter with the music. In the GUI under "Instead of the lyrics".

## 0.9.5 (2026-12-09)

- Instrumentals: a song without timed lyrics is drawn without the lyric drum, the title and the
  creator in the middle of its place, where before the video and its preview stopped. The title
  card shows for its whole length.

## 0.9.4 (2026-12-09)

- GUI: thumbnail presets. The thumbnail's look kept under a name, above its settings, and given to
  any song's thumbnail; its words, picture, the part of it shown and its own creator's picture stay
  the song's. Kept in `~/.config/mvg/poster-presets.json`; updated or deleted from the same list.

## 0.9.3 (2026-12-09)

- GUI: the thumbnail's part of its picture chosen on the picture itself, with the frame the video's
  background has (drag it, pull its corner, scroll or zoom; from a video, its moment too). Part
  across, up and down and Zoom are there in every layout now, as they cut the blurred background
  of the other layouts too.

## 0.9.2 (2026-12-09)

- Thumbnail: the words' lines, wrapped, lined up on the left, in the middle or on the right
  (`--align`); auto, the default, as the layout has them. In the GUI as Lines under Words.

## 0.9.1 (2026-12-08)

The first version.

### Fetching songs (`mvg_song.py`)

- Fetches a song from its Mureka link, share key or id: `song.json`, lyrics, cover picture, audio,
  the creator's picture and the moving cover Mureka made for the song.
- Progress while fetching, and a network failure said in one line.

### The video (`mvg_drum.py`)

- A lyric video with MurekaPlayer's lyric drum: the cover, title, the creator's round picture and
  name, and the timed lyrics rolling on the drum.
- Covers of any shape (`--cover-aspect`, `--cover-size`, `--cover-width`), a picture or a video. A
  video plays looped (`--cover-loop repeat|pingpong`, `--cover-fade`) and, blurred, is the
  background too, or one still frame of it (`--still-background`).
- The background: which part of the cover it is cut from and how close (`--background-x`, `-y`,
  `-zoom`), dimmed towards a base colour (`--background-opacity`, `--background-color`), its blur
  growing with the frame.
- Effects that follow the music: moving backgrounds (`--fx`), a glow behind the cover, a pulse on
  kicks, and spectrum styles: bars, a wave along the bottom and a ring around the cover, following
  its shape. The wave can fill as the song plays (`--wave-progress`), with a line at the fill's end
  of its own (`--wave-head-*`).
- The song's time: elapsed, remaining and total, each with its own place and size (`--time`,
  `--elapsed-*`, `--remaining-*`, `--total-*`).
- The shadow under the cover (`--cover-shadow`, `-size`, `-y`) and the creator's picture mirrored
  (`--avatar-mirror`).
- A picture of one's own as a creator's picture, set per creator.
- Quick checks: a part of the song (`--start`, `--duration`), one frame as a PNG (`--snapshot`),
  a folder prepared without rendering (`--fetch-only`).
- Rendered in parallel by several workers; Ctrl+C or kill stops at once and cleans up.

### The thumbnail (`mvg_poster.py`)

- A YouTube thumbnail, 1280x720 under 2 MB, in three layouts (`full`, `split`, `title`); all
  three at once for YouTube Studio's thumbnail test.
- Four looks for the title (`bold`, `neon`, `glow`, `clean`), each with two colours of its own
  (`--color`, `--fill-color`, `--edge-color`), any typeface or a font file of one's own, bent along
  an arc (`--arch`), and lit from the light's side for a hint of depth (`--title-light`).
- The by-line: its place, size, offset, typeface, weight, capitals, colour and shadow.
- The creator's picture: size, zoom, place in its circle, mirrored, its corner, and a ring (glow,
  solid, metal shaded from `--light`, none) with its colour, width and light.
- The cover beside the words: how round its corners are and its shadow.
- YouTube's length badge drawn in a preview, to see what it covers.

### The graphical front end (`mvg_gui.py`)

- Songs in a list, sorted by title, by when they were added or published, published ones hidden;
  a menu on each (copy links and the cover, more info, mark as published, give a template).
  Fetching a song from its link.
- A preview of the video at the playhead, drawn after each change; the song played with its
  sections on a timeline; every setting of the video grouped, with search, undo and redo.
- Presets of the video's settings, and templates: a song's video settings, thumbnail look and
  creator's pictures kept under a name and given to any number of songs, with a way back.
- Video: the cover chosen, added by upload, drop or paste; the background's part chosen on the
  cover itself; the creator's picture, one's own added by upload, drop or paste.
- Lyrics: an editor with a live check on the lyric drum while the song plays, the sung line lit
  and lines not understood marked. Lines tapped in as the song plays, moved by 0.1 s alone or with
  the lines after them, played on their own or from the cursor, at a lower speed if wanted; the
  drum turned by dragging to move in the song.
- Thumbnail: every setting of `mvg_poster.py`, drawn after each change also at the size of a
  phone's feed, the colours left to the program shown as they came out; the thumbnail's own
  creator's picture.
- A font browser with samples in the song's own words, filters, favourites and fonts of one's
  own; a colour chooser that stays inside the window.
- Rendering with progress, the rendered videos played in the page. A song left on the automatic
  creator's picture keeps the one it was made with.
- Served on this computer only, with a key of its own; an open tab is used again and reloads
  itself when the program or the page changes.

### Fallback (`mvg_render.py`)

- A lyric video without a browser: karaoke lyrics by libass over the blurred cover.
