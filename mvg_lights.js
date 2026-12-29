// The beat lights: what draws them, shared by the video's page
// (mvg_drum.html, which mvg_drum.py fills this into) and the GUI's live
// view of the lights alone (mvg_lights.html, filled in by mvg_gui.py), so
// the two cannot come apart.
//
// The page it is in gives: CFG.beats (the lights' settings, as mvg_drum.py
// makes them), track (the music's beats), boxed (the pairs of boxes, or null),
// W and H (the frame's size in px) and specColor(u), a colour of the
// cover's, [r, g, b], for 0 - 1.

// The beats as lights going into the screen, under the staff or behind the
// lyrics, on the canvas given (w wide and h tall where they are, tall the
// staff's measure they are sized by, rhythmAt the height they keep to): each
// flares up where it is heard, as large and bright as it is strong,
// then sinks away towards a point far off (--beats-to-x, --beats-to-y),
// smaller and dimmer, as fast as --beats-depth sends it, over its life
// (--beats-life). The kick the largest, in the cover's deep colour, the
// snare and the hi-hat smaller and lighter, each from a place of its
// own (all moved by --beats-y); any of them can be left out
// (--beats-kinds). Between two boxes they go straight, or thrown and pulled
// to their end where their pair has gravity (--beats-gravity). Sizes and
// brightness by --beats-size and --beats-opacity, each kind's own
// (--beats-kick-size, --beats-kick-brightness and the like), and by how
// strong each beat is
function drawLights(ctx, sec, w, h, tall, rhythmAt) {

    const pairs = boxed && boxed.pairs ? boxed.pairs : [];
    const hidden = pairs.filter(function (pair) {
        return paintOf(pair.born) || paintOf(pair.gone);
    });

    if (!hidden.length) {
        drawLightsOf(ctx, sec, w, h, tall, rhythmAt, null);

        return;
    }

    // Those that start or end behind a painted shape, a pair at a time on a canvas
    // of their own, from which what is behind the shape is taken away
    drawLightsOf(ctx, sec, w, h, tall, rhythmAt, function (pair) {
        return !hidden.includes(pair);
    });
    const at = ctx.getTransform();
    const apart = lightsApart;

    if (apart.width !== ctx.canvas.width || apart.height !== ctx.canvas.height) {
        apart.width = ctx.canvas.width;
        apart.height = ctx.canvas.height;
    }

    const own = apart.getContext("2d");

    for (const pair of hidden) {
        own.setTransform(1, 0, 0, 1, 0, 0);
        own.globalCompositeOperation = "source-over";
        own.clearRect(0, 0, apart.width, apart.height);
        own.setTransform(at);
        own.globalCompositeOperation = "lighter";
        drawLightsOf(own, sec, w, h, tall, rhythmAt, function (one) {
            return one === pair;
        });
        own.globalAlpha = 1;
        own.globalCompositeOperation = "destination-out";

        for (const mask of [pair.born, pair.gone]) {

            if (paintOf(mask)) {
                own.drawImage(shapeBefore(mask).picture, 0, 0, W, H);
            }
        }

        ctx.save();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.globalAlpha = 1;
        ctx.drawImage(apart, 0, 0);
        ctx.restore();
    }
}

const lightsApart = document.createElement("canvas");

// --beats-from-mask, --beats-to-mask: a shape painted over the frame that a
// pair's lights start or end behind. What is painted, read once: how many painted places each
// column of its grid has down to each row, and the box round all of them
// (parts of the frame); null with nothing painted. Of a box only, what is
// painted in that
const lightPaints = new Map();

function paintOf(mask, within) {

    if (!mask) {
        return null;
    }

    const key = (within ? within.map(function (v) {
        return v.toFixed(3);
    }).join() : "") + ":" + mask.bits;

    if (lightPaints.has(key)) {
        return lightPaints.get(key);
    }

    if (lightPaints.size > 60) {
        lightPaints.clear();
    }

    const inside = function (x, y) {
        return !within || (x >= within[0] && x <= within[0] + within[2] && y >= within[1] && y <= within[1] + within[3]);
    };

    const cols = mask.cols;
    const rows = mask.rows;
    const bits = atob(mask.bits);
    const down = [];
    const upTo = [0];
    const box = [cols, rows, 0, 0];

    for (let x = 0; x < cols; x++) {
        const mine = [];

        for (let y = 0; y < rows; y++) {
            const i = y * cols + x;

            if ((bits.charCodeAt(i >> 3) >> (7 - (i & 7))) & 1 && inside((x + 0.5) / cols, (y + 0.5) / rows)) {
                mine.push(y);
                box[0] = Math.min(box[0], x);
                box[1] = Math.min(box[1], y);
                box[2] = Math.max(box[2], x + 1);
                box[3] = Math.max(box[3], y + 1);
            }
        }

        down.push(mine);
        upTo.push(upTo[x] + mine.length);
    }

    const paint = upTo[cols] ? { cols: cols, rows: rows, down: down, upTo: upTo,
                                 box: [box[0] / cols, box[1] / rows, (box[2] - box[0]) / cols, (box[3] - box[1]) / rows] }
        : null;
    lightPaints.set(key, paint);

    return paint;
}

// A place in what is painted from two even random numbers, in parts of the
// frame: as even over the paint, from its left to its right by the one and
// from its top to its bottom there by the other
function paintedPlace(paint, u, v) {

    const total = paint.upTo[paint.cols];
    const n = Math.max(0, Math.min(total - 1e-6, u * total));
    let lo = 0;
    let hi = paint.cols - 1;

    while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;

        if (paint.upTo[mid] <= n) {
            lo = mid;
        } else {
            hi = mid - 1;
        }
    }

    // (the last column begun by then can be an empty one)
    while (!paint.down[lo].length) {
        lo--;
    }

    const mine = paint.down[lo];
    const m = Math.max(0, Math.min(mine.length - 1e-6, v * mine.length));

    return [(lo + Math.min(1, (n - paint.upTo[lo]) / mine.length)) / paint.cols,
            (mine[Math.floor(m)] + m % 1) / paint.rows];
}

// The shape lights start behind as it covers them: all of it, and out past
// its edge less and less, so they come into sight softly
// (--beats-from-mask-soft, px at 1080p). The shape itself is what is
// painted; where there is a picture to go by its page finds it there
// (lightShape)
const shapesBefore = new Map();
let lightShape = null;

function shapeBefore(mask) {

    const soft = (boxed.bornSoft === undefined ? 24 : boxed.bornSoft) * H / 1080;
    const key = W + "x" + H + ":" + soft + ":" + mask.bits;

    if (shapesBefore.has(key)) {
        return shapesBefore.get(key);
    }

    if (shapesBefore.size > 7) {
        shapesBefore.clear();
    }

    const c = document.createElement("canvas");
    c.width = W;
    c.height = H;
    const g = c.getContext("2d");
    let shape = lightShape ? lightShape(mask) : null;

    if (!shape) {
        shape = document.createElement("canvas");
        shape.width = mask.cols;
        shape.height = mask.rows;
        const sg = shape.getContext("2d");
        const paint = paintOf(mask);
        paint.down.forEach(function (mine, x) {

            for (const y of mine) {
                sg.fillRect(x, y, 1, 1);
            }
        });
    }

    // (blurred and added up twice, it is whole at the shape's own edge and
    // gone as far outside of it as the blur reaches)
    g.imageSmoothingQuality = "high";
    g.globalCompositeOperation = "lighter";
    g.drawImage(shape, 0, 0, W, H);

    if (soft > 0.5) {
        g.filter = "blur(" + (soft / 1.6).toFixed(2) + "px)";
        g.drawImage(shape, 0, 0, W, H);
        g.drawImage(shape, 0, 0, W, H);
        g.filter = "none";
    }

    // How much of each place is covered, a sixth as fine: for when a light
    // is out from behind it
    const small = document.createElement("canvas");
    small.width = Math.ceil(W / 6);
    small.height = Math.ceil(H / 6);
    const sg = small.getContext("2d");
    sg.drawImage(c, 0, 0, small.width, small.height);
    const made = { picture: c, cols: small.width, rows: small.height,
                   data: sg.getImageData(0, 0, small.width, small.height).data, outs: new Map() };
    shapesBefore.set(key, made);

    return made;
}

// How much of a place of the frame the shape covers, 0 - 1; none past the
// frame's edges
function coveredAt(shape, x, y) {

    const col = Math.floor(x / W * shape.cols);
    const row = Math.floor(y / H * shape.rows);

    if (col < 0 || row < 0 || col >= shape.cols || row >= shape.rows) {
        return 0;
    }

    return shape.data[(row * shape.cols + col) * 4 + 3] / 255;
}

// When each light of a pair came out from behind a shape, as far as looked
// for: kept for as long as the pair, and how lights go, are the same
function shapeOuts(shape, pair) {

    const key = JSON.stringify([Object.assign({}, pair, { born: 0, gone: 0, from: 0, to: 0 }), pair.from, pair.to,
                                Object.assign({}, boxed, { pairs: 0, born: 0, gone: 0 }), CFG.beats.life, CFG.beats.depth]);

    if (!shape.outs.has(key)) {

        if (shape.outs.size > 400) {
            shape.outs.clear();
        }

        shape.outs.set(key, new Map());
    }

    return shape.outs.get(key);
}

// How large a light is for its size, across and up, from when it is born, or
// comes out from behind a shape (out, seconds into its life): a dot
// (--beats-grow-from) until then, growing past its size (--beats-grow-past)
// in --beats-grow-time, or for as long as it is until there is room for it
// beside the shape (clear), so it is not cut off large at the edge; then
// settling at it in three times --beats-grow-time. As jelly
// does (--beats-grow-jelly): swinging past its size and back, less and
// less, wide and low, then narrow and tall. Sooner where little of its life
// is left by then
function growAt(since, out, clear, life) {

    const G = CFG.beats.grow;
    const most = 1 + G.past;
    const grow = Math.max(G.time, clear - out);
    const less = Math.min(1, Math.max(0.1, (life - out) * 0.8) / (grow + 3 * G.time));
    const t = (since - out) / (grow * less);
    const ease = function (u) {
        const v = Math.max(0, Math.min(1, u));

        return v * v * (3 - 2 * v);
    };

    if (t < 1) {
        const size = G.from + (most - G.from) * ease(t);

        return [size, size];
    }

    // (from its largest without a jerk: the swing starts at rest)
    const v = (since - out - grow * less) / (3 * G.time * less);
    const turn = 14;
    const swing = Math.exp(-3.6 * v) * (Math.cos(turn * v) + 3.6 / turn * Math.sin(turn * v));
    const size = 1 + G.past * ((1 - G.jelly) * (1 - ease(v)) + G.jelly * swing);
    const squash = 0.28 * G.jelly * Math.exp(-3.6 * v) * Math.sin(turn * v);

    return [size * (1 + squash), size * (1 - squash)];
}

// The lights at a time, of those pairs of boxes that are wanted (null: all)
function drawLightsOf(ctx, sec, w, h, tall, rhythmAt, wanted) {

    const B = CFG.beats;
    const life = B.life;
    const unit = H / 1080;
    const fx = w * B.toX;
    const fy = rhythmAt - tall * 0.16 + (B.y + B.toY) * unit;
    const down = B.y * unit;
    const kinds = lightKinds();

    // (a pair whose lights are on their way before their beats: beats yet
    // to come have lights already)
    const ahead = !!boxed && (boxed.pairs && boxed.pairs.length ? boxed.pairs : [boxed]).some(function (pair) {
        return pair.onBeat && pair.onBeat !== "start";
    });

    const heardAll = lightBeats();

    for (let i = firstFrom(heardAll, sec - life); i < heardAll.length; i++) {
        const beat = heardAll[i];

        if (beat.t > sec + (ahead ? life : 0)) {
            break;
        }

        // Not a kind with lights, or not a beat at its kind's sensitivity
        if (B.leaveOut.includes(beat.kind) || (beat.s !== undefined && !((beat.s >> B.sense[beat.kind]) & 1))) {
            continue;
        }

        // Heard while the title card was still there, and the lights wait
        // for it to go (--beats-after-intro)
        if (beat.t < lightsFrom()) {
            continue;
        }

        const k = kinds[beat.kind];

        // How strong the beat is, 0 - 1, as far as that is to show
        // (--beats-strength): not at all, every light as the strongest;
        // as it is; or more, the weaker ones smaller and dimmer still
        const heard = beat.v || 0;
        const v = B.strength === 1 ? heard
            : B.strength < 1 ? 1 - B.strength * (1 - heard) : Math.pow(heard, B.strength);

        // Where it flares up: its kind's own place, or (--beats-from)
        // near the left or right edge; then moved at random, as far as
        // --beats-random-x and -y allow (across from the edge inwards
        // at a side, around its place otherwise), and where it goes
        // likewise by --beats-random-to-x and -to-y. The same in every
        // worker and render, as it comes from its time and kind
        const rand = rng(Math.round(beat.t * 1000) * 3 + lightNumber(beat));

        // Between two boxes: from a place in one to a place in the other,
        // each drawn at random around its box's point. And how long this
        // light lives: all --beats-life, or by how far it has to go
        // (--beats-life-distance), the pair's longest way all of it and a
        // shorter way less, down to a fifth, so the lights go at more of
        // one speed and a light with a short way is not left hanging there
        let mine = life;
        let pair = null;
        let sx = 0;
        let sy = 0;
        let tx = 0;
        let ty = 0;

        // (the boxes where they are: the start box when the beat is heard,
        // the end box when it is and now, as boxes with keys move; the
        // light's life and throw go by the first, its way's end by now)
        let then = null;
        let endX = 0;
        let endY = 0;
        let goesBehind = false;

        // (the pull points for this light, and how long before its beat it
        // is born: none where it is born on the beat; whether it lands then)
        let bend = null;
        let lead = 0;
        let landing = false;

        // Where a light thrown and pulled (--beats-gravity) is at part u of
        // its life: off at a speed and in a direction of its own, with one
        // steady pull all its life, the one that has it at its place in the
        // end box when the life is over
        const thrownAt = function (u0) {
            const shot = rng(Math.round(beat.t * 1000) * 5 + 17 + lightNumber(beat));
            const u = bend ? speedWarp(u0, viaCentres(bend), viaBoosts(bend))[0] : u0;
            const dx = tx - sx;
            const dy = ty - sy;
            const turn = (shot() - 0.5) * boxed.spread * Math.PI / 180;
            const v = lightThrow(then, endX - sx, endY - sy, turn, boxed.throw * H * (0.55 + 0.45 * shot()));
            let x = sx + v[0] * u + (dx - v[0]) * u * u;
            let y = sy + v[1] * u + (dy - v[1]) * u * u;

            if (bend) {
                const off = bendAt(bend, u, sx, sy, tx, ty);
                x += off[0];
                y += off[1];
            }

            return [x, y];
        };

        if (boxed) {
            const kept = lightPair(beat);

            if (wanted && !wanted(kept)) {
                continue;
            }

            then = Object.assign({}, kept, { from: keyedBox(kept.from, kept.fromKeys, beat.t, boxed.keysLoop, boxed.keysFrom, boxed.keysEase),
                                             to: keyedBox(kept.to, kept.toKeys, beat.t, boxed.keysLoop, boxed.keysFrom, boxed.keysEase) });
            pair = Object.assign({}, then, { to: keyedBox(kept.to, kept.toKeys, sec, boxed.keysLoop, boxed.keysFrom, boxed.keysEase) });
            const ux = rand();
            const uy = rand();
            const vx = followed(ux, rand(), boxed.follow);
            const vy = followed(uy, rand(), boxed.follow);
            const ex = aroundPoint(vx, pair.toAt[0]);
            const ey = aroundPoint(vy, pair.toAt[1]);
            sx = (pair.from[0] + pair.from[2] * aroundPoint(ux, pair.fromAt[0])) * W;
            sy = (pair.from[1] + pair.from[3] * aroundPoint(uy, pair.fromAt[1])) * H;

            // (behind a painted shape: where the box has some of that, only
            // there, so that none starts beside it; or anywhere in it, box
            // or not)
            const paint = paintOf(kept.born, kept.allOver ? null : then.from);

            if (paint) {
                const place = kept.allOver ? paintedPlace(paint, ux, uy)
                    : paintedPlace(paint, aroundPoint(ux, pair.fromAt[0]), aroundPoint(uy, pair.fromAt[1]));
                sx = place[0] * W;
                sy = place[1] * H;

                if (kept.allOver) {
                    then.from = pair.from = paint.box;
                }
            }

            tx = (pair.to[0] + pair.to[2] * ex) * W;
            ty = (pair.to[1] + pair.to[3] * ey) * H;
            endX = (then.to[0] + then.to[2] * ex) * W;
            endY = (then.to[1] + then.to[3] * ey) * H;
            const paintTo = paintOf(kept.gone, kept.allOver ? null : then.to);

            if (paintTo) {
                const place = kept.allOver ? paintedPlace(paintTo, vx, vy) : paintedPlace(paintTo, ex, ey);
                tx = endX = place[0] * W;
                ty = endY = place[1] * H;
                goesBehind = true;

                if (kept.allOver) {
                    then.to = pair.to = paintTo.box;
                }
            }

            if (boxed.byWay > 0) {
                const part = Math.max(0.2, Math.min(1, Math.hypot(endX - sx, endY - sy) / pairReach(then)));
                mine = life * (1 - boxed.byWay + boxed.byWay * part);
            }

            // The way bent through the points it is pulled to (--beats-via),
            // each point for this light somewhere around where it is, as far
            // out as its spread lets it (--beats-via-random), from numbers
            // of its own so the rest is as without points
            bend = pair.via && pair.via.length ? lightBend(pair, beat, sec) : null;

            // Born before its beat so as to be at a pull point, or at its
            // place in the end box, when the beat is heard (--beats-on-beat)
            if (pair.onBeat && pair.onBeat !== "start") {
                lead = mine * beatShare(pair, bend, mine, sx, sy, tx, ty, pair.gravity ? thrownAt : null);
                landing = lead > 0 && pair.onBeat === "end";
            }

            // (one that lands on its beat is there a moment longer)
            if (landing ? sec >= beat.t + LANDED : (boxed.byWay > 0 || lead > 0) && sec - (beat.t - lead) >= mine) {
                continue;
            }
        }

        // When it is born: on its beat, or as long before it as its way to
        // the place it is to be at on the beat takes
        const born = beat.t - lead;

        if (sec < born) {
            continue;
        }

        // Its age, 0 - 1. A beat just a life ago is still in the list
        // when rounding puts it there, and must not be older than 1
        const age = Math.min(1, (sec - born) / mine);

        // How near it still is, by the seconds since it flared up, so a
        // longer life lets it go further in at the same speed
        const nearAt = function (since) {
            return 1 / (1 + since * B.depth * 25 / 6);
        };
        const since = Math.min(sec - born, mine);
        const near = nearAt(since);
        let x;
        let y;
        let grown = null;

        // Where a light between boxes is, so many seconds after its birth
        const along = function (since) {

            let x;
            let y;

            // All of the way in its life: as the depth has it nearing, with
            // what is left of that way at the end of its life taken out,
            // which without depth is an even pace. Or at a pace of its own
            // (--beats-pace): even, faster and faster, or slow at both ends
            const far = 1 - 1 / (1 + mine * B.depth * 25 / 6);
            const u0 = since / mine;
            const gone = boxed.pace === "even" ? u0 : boxed.pace === "faster" ? u0 * u0
                : boxed.pace === "ease" ? u0 * u0 * (3 - 2 * u0) : far > 1e-6 ? (1 - nearAt(since)) / far : u0;

            if (pair.gravity && pair.fall && bend) {

                // Through the pull points, then thrown from the last one, or
                // from the one said (--beats-fall-from), with those after
                // it pulling on the fall (--beats-gravity-after-via): along a smooth way from
                // its start through each point for as much of its life as
                // that way is of the whole (a fifth to four fifths of it),
                // at one speed all along it (but by points that speed
                // lights up); then on from the last point
                // the way and as fast as it came (times the throw over
                // 1.5, somewhat less at random), and falling: pulled down,
                // ever faster, to its place in the end box
                const shot = rng(Math.round(beat.t * 1000) * 5 + 17 + lightNumber(beat));
                const u = since / mine;
                const climb = bend.slice(0, fallPoint(pair, bend));
                const rest = bend.slice(climb.length);
                const way = [[sx, sy]].concat(climb.map(function (p) {
                    return [p[0], p[1]];
                }));
                const last = way[way.length - 1];
                const even = evenWay(way);
                const share = Math.max(0.2, Math.min(0.8, even.length / (even.length
                                                                       + Math.hypot(tx - last[0], ty - last[1]) + 1e-6)));

                // (faster by the points that speed lights up, as the way
                // is long, and leaving the last as fast as it is there)
                const centres = climb.map(function (p, k) {
                    return even.run[24 * (k + 1)] / Math.max(1e-9, even.length);
                });
                const boosts = viaBoosts(climb);

                if (u <= share) {
                    const at = evenAt(even, speedWarp(u / share, centres, boosts)[0]);
                    x = at[0];
                    y = at[1];
                } else {

                    // (its speed on the way, the way's length in its share
                    // of the life, along the way's last step)
                    const out = evenAt(even, 1);
                    const keep = even.length * (1 - share) / share * boxed.throw / 1.5 * (0.55 + 0.45 * shot())
                        * speedWarp(1, centres, boosts)[1];
                    const vx = out[2] * keep;
                    const vy = out[3] * keep;
                    const g0 = (u - share) / (1 - share);
                    const g = rest.length ? speedWarp(g0, viaCentres(rest), viaBoosts(rest))[0] : g0;

                    // As a thing thrown falls: pulled down only, ever
                    // faster, by as much as lands it at its place; across
                    // it goes on as it came, turned towards its place early
                    // on and then at one pace there, so it drops rather
                    // than being drawn sideways
                    const dx = tx - last[0] - vx;
                    const falling = function (g) {
                        return [last[0] + vx * g + 2 * dx * g * g - dx * g * g * g,
                                last[1] + vy * g + (ty - last[1] - vy) * g * g];
                    };
                    [x, y] = falling(g);

                    if (rest.length) {
                        const off = fallBend(rest, g, falling);
                        x += off[0];
                        y += off[1];
                    }
                }
            } else if (pair.gravity) {

                // Thrown and pulled (--beats-gravity): off at a speed and
                // in a direction of its own, with one steady pull all its
                // life, the one that has it at its place in the end box
                // when the life is over. Against the throw it slows the
                // light down, turns it and speeds it up towards its end,
                // as a drop thrown upwards. At an even pace in time: the
                // pull makes the speed. Numbers of its own, so the places
                // are those it has without gravity
                const at = thrownAt(since / mine);
                x = at[0];
                y = at[1];
            } else {
                const went = bend ? speedWarp(gone, viaCentres(bend), viaBoosts(bend))[0] : gone;
                x = sx + (tx - sx) * went;
                y = sy + (ty - sy) * went;

                if (bend) {
                    const off = bendAt(bend, went, sx, sy, tx, ty);
                    x += off[0];
                    y += off[1];
                }
            }

            return [x, y];
        };

        // How long after its birth it is out from behind the shape its pair
        // starts behind, null where it never is, and has room beside it for
        // all of its largest size (but no later than well before the middle
        // of what is left of its life). By the boxes and points as
        // they are on its beat, so it is the same in all of its frames, and
        // looked for once
        const outOfShape = function () {

            const shape = shapeBefore(pair.born);
            const outs = shapeOuts(shape, then);
            const notes = pair.shape === "notes";
            const widest = (1 + B.grow.past) * tall * B.size * B.kindSize[beat.kind]
                * (notes ? 2.1 * 0.3 * Math.min(0.17, k[2]) * (0.7 + 0.45 * v) : 0.5 * k[2] * (0.45 + 0.75 * v));
            const key = beat.t + ":" + lightNumber(beat) + ":" + widest.toFixed(1);

            if (outs.has(key)) {
                return outs.get(key);
            }

            const kept = [tx, ty, bend];
            tx = endX;
            ty = endY;
            bend = pair.via && pair.via.length ? lightBend(pair, beat, beat.t) : null;
            let out = null;

            for (let k = 0; k <= 60 && out === null; k++) {
                const at = along(mine * k / 60);

                if (coveredAt(shape, at[0], at[1]) < 0.5) {
                    out = mine * k / 60;
                }
            }

            // (between two of the steps, as near as is seen)
            for (let k = 0, step = mine / 120; out && k < 5; k++, step /= 2) {
                const at = along(out - step);

                if (coveredAt(shape, at[0], at[1]) < 0.5) {
                    out -= step;
                }
            }

            let clear = out;

            for (let k = 0; out !== null && k <= 24; k++) {
                clear = out + (mine - out) * 0.4 * k / 24;
                const at = along(clear);
                const far = widest * Math.pow(nearAt(clear), notes ? 0.4 : 1);
                let free = true;

                for (let n = 0; n < 12 && free; n++) {
                    const way = n * Math.PI / 6;
                    free = coveredAt(shape, at[0] + Math.cos(way) * far, at[1] + Math.sin(way) * far) < 0.3;
                }

                if (free) {
                    break;
                }
            }

            [tx, ty, bend] = kept;
            outs.set(key, out === null ? null : [out, clear]);

            return outs.get(key);
        };

        if (boxed) {

            // (a light that starts behind paint grows as it has come out)
            const out = paintOf(pair.born) ? outOfShape() : B.grow.all ? [0, 0] : null;
            grown = out === null ? null : growAt(since, out[0], out[1], mine);
            const at = along(since);
            x = at[0];
            y = at[1];
        } else {
            grown = B.grow.all ? growAt(since, 0, 0, mine) : null;
            const side = B.from === "sides" ? (rand() < 0.5 ? "left" : "right") : B.from;
            const rx = rand();
            let sx = w * k[0] + (rx - 0.5) * B.randomX * unit;
            const sy = h * k[1] + down + (rand() - 0.5) * B.randomY * unit;
            const tx = fx + (rand() - 0.5) * B.randomToX * unit;
            const ty = fy + (rand() - 0.5) * B.randomToY * unit;

            if (side === "left") {
                sx = w * 0.02 + rx * B.randomX * unit;
            } else if (side === "right") {
                sx = w * 0.98 - rx * B.randomX * unit;
            }

            // --beats-x: all of the places moved right (or left)
            sx += B.x * unit;

            // Inside the area beside the cover: a place past its edge is
            // turned back in, as if from a mirror there, so a wide spread
            // fills the area to its edges instead of putting lights where
            // they are cut off along the edge, or not seen at all
            if (sx < 0 || sx > w) {
                const span = 2 * w;
                const m = ((sx % span) + span) % span;
                sx = m > w ? span - m : m;
            }

            x = tx + (sx - tx) * near;
            y = ty + (sy - ty) * near;
        }

        const flare = Math.min(1, (sec - born) / 0.06);

        // Born before its beat: it flares up again as it gets to its place
        // on the beat
        const hit = lead > 0 ? Math.exp(-Math.pow((sec - beat.t) / 0.08, 2)) : 0;
        const r = tall * k[2] * B.size * B.kindSize[beat.kind] * (0.45 + 0.75 * v) * near * (0.6 + 0.4 * flare)
            * (1 + 0.6 * hit);
        // Fading over its life (--beats-fade life), or bright until its
        // last fifth (end), so one with a long way to go is still seen
        // where it lands
        const late = Math.max(0, Math.min(1, (age - 0.8) / 0.2));
        const after = Math.max(0, Math.min(1, (sec - beat.t) / LANDED));

        // (one that goes in behind a painted shape is bright until it is
        // there, and out before it could show at the edge of the paint)
        const behind = Math.max(0, Math.min(1, (age - 0.88) / 0.12));
        const fading = goesBehind ? 1 - behind * behind * (3 - 2 * behind)
            : landing ? (1 - after) * (1 - after)
            : B.fade === "end" ? 1 - late * late * (3 - 2 * late) : Math.pow(1 - age, 1.6);
        const strength = (0.25 + 0.75 * v) * fading * B.opacity * B.kindBright[beat.kind] * (1 + 0.8 * hit);
        const alpha = Math.min(1, strength);
        // Its colour: its kind's among the cover's, or one of the colours
        // of one's own, each with its chance: its kind's two where the
        // kind has any (--beats-kick-color-1 and the like), else the two
        // for all kinds (--beats-color-1 and -2). The two together at most
        // every light, shared out as they are set when they add up to
        // more. Drawn last of its random numbers, so the places are the
        // same with and without colours of one's own
        // (a melody's by how high it is, over all the cover's colours)
        let c = specColor(beat.step === undefined ? k[3] : Math.max(0, Math.min(1, (beat.step + 3) / 14)));
        const own = B.kindColours[beat.kind].length ? B.kindColours[beat.kind] : B.colours;

        if (own.length) {
            const all = Math.max(1, own.reduce(function (sum, one) {
                return sum + one[1];
            }, 0));
            let pick = rand() * all;

            for (const one of own) {

                if (pick < one[1]) {
                    c = one[0];
                    break;
                }

                pick -= one[1];
            }
        }

        if ((pair ? pair.shape : B.shape) === "notes") {
            // (a drum's is no more than a melody's, or it hides the picture,
            // and a soft note is still large enough to be seen as one)
            const size = tall * Math.min(0.17, k[2]) * B.size * B.kindSize[beat.kind] * (0.7 + 0.45 * v) * (1 + 0.35 * hit);
            drawLightNote(ctx, x, y, size, c, beat, sec - born, mine, near,
                          (0.85 + 0.15 * v) * B.opacity * 1.4 * B.kindBright[beat.kind],
                          goesBehind ? fading : landing ? 1 - after : null, grown);
            continue;
        }

        const glow = ctx.createRadialGradient(x, y, 0, x, y, r);
        glow.addColorStop(0, rgba(lighter(c, Math.min(1, 0.7 + Math.max(0, strength - 1) * 0.3)), alpha));
        glow.addColorStop(0.35, rgba(lighter(c, 0.2), Math.min(1, strength * 0.7)));
        glow.addColorStop(1, rgba(c, 0));
        ctx.fillStyle = glow;

        if (grown) {
            ctx.save();
            ctx.translate(x, y);
            ctx.scale(grown[0], grown[1]);
            ctx.translate(-x, -y);
        }

        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();

        if (grown) {
            ctx.restore();
        }
    }
}

// The music's drums and the notes of its melody that have lights
// (--beats-kinds tune), as one list by time, made once for a song's
const lightHeard = { of: null, tune: null, list: null };

function lightBeats() {

    if (!track.tune || !track.tune.length) {
        return track.beats;
    }

    if (lightHeard.of !== track.beats || lightHeard.tune !== track.tune) {
        lightHeard.of = track.beats;
        lightHeard.tune = track.tune;
        lightHeard.list = track.beats.concat(track.tune).sort(function (a, b) {
            return a.t - b.t;
        });
    }

    return lightHeard.list;
}

// What a beat's random numbers start from besides its time, so those heard
// together have others: a melody's notes by their voice as well
function lightNumber(beat) {

    return beat.kind === "kick" ? 0 : beat.kind === "snare" ? 1 : beat.kind === "hat" ? 2
        : 3001 + 3001 * (beat.line || 0);
}

// A music note in the place of a light (--beats-shape notes), at x, y:
// size as a light's radius is, c its colour, since how long it has been
// there of its life in s, near how near it still is, alpha how bright, left
// how much is left of one that has landed on its beat, else null. It comes
// up with a little swing past its size, sways and leans from side to side
// (--beats-sway), grows smaller with the depth by less than a light does,
// as it is to be read, and fades over the last part of its life
function drawLightNote(ctx, x, y, size, c, beat, since, life, near, alpha, left, grown) {

    const own = rng(Math.round(beat.t * 1000) * 11 + 5 + lightNumber(beat));
    const pick = own();
    const lean = (own() - 0.5) * 0.45;
    const phase = own() * Math.PI * 2;

    // Its shape: a melody's by how long it is until its next one, now and
    // then two short ones joined; a drum's at random
    const shape = beat.note === 2 ? "half" : beat.note === 4 ? "quarter"
        : beat.note === 8 ? (pick < 0.3 ? "pair" : "eighth")
        : pick < 0.4 ? "eighth" : pick < 0.65 ? "pair" : pick < 0.85 ? "quarter" : "sixteenths";
    const up = Math.min(1, since / 0.28) - 1;
    const swell = grown ? 1 : 1 + 2.7 * up * up * up + 1.7 * up * up;
    const space = size * 0.3 * Math.pow(near, 0.4) * Math.max(0.05, swell);
    const from = CFG.beats.fade === "end" ? 0.8 : 0.6;
    const late = Math.max(0, Math.min(1, (since / life - from) / (1 - from)));
    const seen = Math.min(1, alpha) * Math.min(1, since / 0.08) * (left === null ? 1 - late * late * (3 - 2 * late) : left);

    if (seen < 0.004 || space < 0.5) {
        return;
    }

    const sway = CFG.beats.sway * Math.min(1, since / 0.8);
    const picture = noteDrawn(shape, c, space);
    ctx.save();
    ctx.globalAlpha = seen;
    ctx.translate(x + Math.sin(since * 2.3 + phase) * space * 1.8 * sway, y);
    ctx.rotate(lean + Math.sin(since * 1.9 + phase * 1.7) * 0.5 * sway);
    ctx.scale(space / picture.space * (grown ? grown[0] : 1), space / picture.space * (grown ? grown[1] : 1));
    ctx.drawImage(picture.canvas, -picture.x, -picture.y);
    ctx.restore();
}

// The notes' shapes with their glow, each drawn once for a colour and a
// size (space: a staff's, in px), as a glow drawn anew for each note in each
// frame would cost far more than all else here
const noteDrawings = new Map();

function noteDrawn(shape, c, space) {

    const sp = Math.max(8, Math.min(160, Math.ceil(space / 8) * 8));
    const key = shape + ":" + c.join() + ":" + sp;

    if (noteDrawings.has(key)) {
        return noteDrawings.get(key);
    }

    if (noteDrawings.size > 400) {
        noteDrawings.clear();
    }

    // The middle of the note, stem and all, is the middle of its picture
    const wide = shape === "pair" || shape === "sixteenths" ? 6.6 : 5;
    const canvas = document.createElement("canvas");
    canvas.width = Math.ceil(wide * sp);
    canvas.height = Math.ceil(7 * sp);
    const g = canvas.getContext("2d");
    const ink = rgba(lighter(c, 0.5), 1);
    g.translate(canvas.width / 2, canvas.height / 2 + 1.5 * sp);
    g.scale(sp, sp);
    g.fillStyle = ink;
    g.strokeStyle = ink;
    g.lineCap = "round";
    g.lineJoin = "round";

    const head = function (x, y, open) {
        g.beginPath();
        g.ellipse(x, y, 0.66, 0.46, -0.38, 0, Math.PI * 2);

        if (open) {
            g.ellipse(x, y, 0.52, 0.24, -0.6, 0, Math.PI * 2, true);
        }

        g.fill("evenodd");
    };
    const stem = function (x, y, top) {
        g.lineWidth = 0.16;
        g.beginPath();
        g.moveTo(x, y - 0.12);
        g.lineTo(x, top);
        g.stroke();
    };
    const all = function () {

        if (shape === "pair" || shape === "sixteenths") {
            head(-1.35, 0.15);
            head(1.05, -0.15);
            stem(-0.77, 0.15, -3.0);
            stem(1.63, -0.15, -3.3);

            for (let n = 0; n < (shape === "pair" ? 1 : 2); n++) {
                g.beginPath();
                g.moveTo(-0.85, -3.08 + n * 0.75);
                g.lineTo(1.71, -3.4 + n * 0.75);
                g.lineTo(1.71, -2.9 + n * 0.75);
                g.lineTo(-0.85, -2.58 + n * 0.75);
                g.closePath();
                g.fill();
            }

            return;
        }

        head(-0.3, 0, shape === "half");
        stem(0.28, 0, -3.2);

        if (shape === "eighth") {
            g.beginPath();
            g.moveTo(0.22, -3.25);
            g.bezierCurveTo(0.4, -2.3, 1.55, -2.1, 1.05, -0.75);
            g.bezierCurveTo(1.2, -1.75, 0.5, -1.95, 0.22, -2.1);
            g.closePath();
            g.fill();
        }
    };

    // The glow of its colour first, then the note on it
    g.shadowColor = rgba(c, 1);
    g.shadowBlur = sp * 0.9;
    all();
    g.shadowBlur = sp * 0.25;
    all();
    const out = { canvas: canvas, space: sp, x: canvas.width / 2, y: canvas.height / 2 };
    noteDrawings.set(key, out);

    return out;
}

// A light that lands on its beat (--beats-on-beat end) stays at its place
// so long after it, flaring up and going out, as one that has arrived: at
// full brightness on its way, not fading as it nears its end
const LANDED = 0.3;

// How far into its life (0 - 1) a light of a pair is where it is to be on
// its beat (--beats-on-beat): at its place in the end box (end), all of
// it; by pull point n, the part of its life it takes to get there, as it
// goes for its pair (its pace, the points that speed it up, or the climb
// through the points before it falls). Found by halving, as how far it has
// come only grows with time. Thrown and pulled (gravity, thrown: where it
// is at a part of its life), the way bends by the points only: the part at
// which it comes nearest to its point. 0 where there is no such point
function beatShare(pair, bend, mine, sx, sy, tx, ty, thrown) {

    if (pair.onBeat === "end") {
        return 1;
    }

    const n = Number(pair.onBeat);

    if (!bend || !(n >= 1) || n > bend.length) {
        return 0;
    }

    if (thrown && !pair.fall) {
        const p = bend[n - 1];
        const off = function (u) {
            const at = thrown(u);

            return Math.hypot(at[0] - p[0], at[1] - p[1]);
        };
        let best = 0;

        for (let k = 1; k <= 120; k++) {

            if (off(k / 120) < off(best)) {
                best = k / 120;
            }
        }

        // (then closer, between its steps either side)
        let lo = Math.max(0, best - 1 / 120);
        let hi = Math.min(1, best + 1 / 120);

        for (let k = 0; k < 24; k++) {
            const a = lo + (hi - lo) / 3;
            const b = hi - (hi - lo) / 3;

            if (off(a) < off(b)) {
                hi = b;
            } else {
                lo = a;
            }
        }

        return (lo + hi) / 2;
    }

    const B = CFG.beats;
    let boosts = viaBoosts(bend);
    let come;
    let want;
    let scale = 1;
    let from = 0;

    if (pair.gravity && pair.fall) {
        const climb = bend.slice(0, fallPoint(pair, bend));
        const rest = bend.slice(climb.length);
        boosts = viaBoosts(climb);
        const way = [[sx, sy]].concat(climb.map(function (p) {
            return [p[0], p[1]];
        }));
        const last = way[way.length - 1];
        const even = evenWay(way);
        const centres = climb.map(function (p, k) {
            return even.run[24 * (k + 1)] / Math.max(1e-9, even.length);
        });
        scale = Math.max(0.2, Math.min(0.8, even.length / (even.length + Math.hypot(tx - last[0], ty - last[1]) + 1e-6)));
        want = centres[n - 1];
        come = function (g) {
            return speedWarp(g, centres, boosts)[0];
        };

        // (one that is passed on the way down)
        if (n > climb.length) {
            from = scale;
            scale = 1 - scale;
            want = viaCentres(rest)[n - climb.length - 1];
            come = function (g) {
                return speedWarp(g, viaCentres(rest), viaBoosts(rest))[0];
            };
        }
    } else {
        const centres = viaCentres(bend);
        const depth = B.depth * 25 / 6;
        const far = 1 - 1 / (1 + mine * depth);
        want = centres[n - 1];
        come = function (u0) {

            if (pair.gravity) {
                return speedWarp(u0, centres, boosts)[0];
            }

            const near = 1 / (1 + u0 * mine * depth);
            const gone = boxed.pace === "even" ? u0 : boxed.pace === "faster" ? u0 * u0
                : boxed.pace === "ease" ? u0 * u0 * (3 - 2 * u0) : far > 1e-6 ? (1 - near) / far : u0;

            return speedWarp(gone, centres, boosts)[0];
        };
    }

    let lo = 0;
    let hi = 1;

    for (let k = 0; k < 30; k++) {
        const mid = (lo + hi) / 2;

        if (come(mid) < want) {
            lo = mid;
        } else {
            hi = mid;
        }
    }

    return from + scale * (lo + hi) / 2;
}

// How many of a pair's pull points its lights go through before they are
// thrown (--beats-fall-from): all, or as many as said
function fallPoint(pair, bend) {

    return pair.fallFrom >= 1 && pair.fallFrom < bend.length ? pair.fallFrom : bend.length;
}

// How far the points after that pull a light off its fall (falling: where
// that is by itself at each part of it), at part g of it: to pass each in
// turn, by as much as its pull. Not at first, so it leaves the way it came
function fallBend(rest, g, falling) {

    const off = bendAt(rest.map(function (p, k) {
        const at = falling((k + 1) / (rest.length + 1));

        return [p[0] - at[0], p[1] - at[1], p[2]];
    }), g, 0, 0, 0, 0);
    const u = Math.min(1, g * (rest.length + 1));
    const much = u * u * (3 - 2 * u);

    return [off[0] * much, off[1] * much];
}

// A box where it is at a moment (t, s) by its keys (--beats-from-keys and
// the like: [seconds, left, top, width, height], in time order), each of
// the four on a smooth curve through the keys: its slope at a key that of
// the line between the keys either side (none at the first and last, so
// it sets off and comes to rest slowly). Before the first key and after
// the last it is there; without keys it is the box as it is set
function keyedBox(box, keys, t, loop, from, ease) {

    const out = keyedValues(keys, t, loop, from, ease);

    if (!out) {
        return box;
    }

    out[2] = Math.max(0, out[2]);
    out[3] = Math.max(0, out[3]);

    return out;
}

// A pull point where it is at a moment: [x, y, pull] as it is set, or by
// its keyframes ({keys: [[seconds, x, y, pull], ...]}), which go as the
// boxes' do; its pull none less than 0
function viaAt(point, t, loop, from, ease) {

    if (Array.isArray(point)) {
        return point;
    }

    const out = keyedValues(point.keys, t, loop, from, ease) || [0.5, 0.5, 0];
    out[2] = Math.max(0, out[2]);

    return out;
}

// The numbers keyframes have at a moment (each key [seconds, numbers...],
// in time order), null where there are none to go by
function keyedValues(keys, t, loop, from, ease) {

    if (!keys || !keys.length) {
        return null;
    }

    // Going round (--beats-keys-loop) from a time (--beats-keys-loop-from):
    // the keys of the round are those from its start up to a round later,
    // its end being its start again. In it: the time within the round, and
    // the round's keys with its last two a round earlier before them and
    // its first two a round later after them, so the way from the last key
    // on to the first is as smooth as the others. Before it: the keys up
    // to the round's end as they are, an opening passed once. Keys past
    // the round's end are left out
    if (loop > 0) {
        const start = from > 0 ? from : 0;
        const end = start + loop;
        const round = keys.filter(function (k) {
            return k[0] >= start && k[0] < end;
        });
        const m = round.length;

        if (t < start || !m) {
            keys = keys.filter(function (k) {
                return k[0] < end;
            });

            if (!keys.length) {
                return null;
            }
        } else if (m === 1) {
            return round[0].slice(1);
        } else {
            const moved = function (k, by) {
                return [k[0] + by].concat(k.slice(1));
            };
            keys = [moved(round[m - 2], -loop), moved(round[m - 1], -loop)].concat(
                round, [moved(round[0], loop), moved(round[1], loop)]);
            t = start + (((t - start) % loop) + loop) % loop;
        }
    }

    const n = keys.length;

    if (n === 1 || t <= keys[0][0]) {
        return keys[0].slice(1);
    }

    if (t >= keys[n - 1][0]) {
        return keys[n - 1].slice(1);
    }

    let i = 0;

    while (i < n - 2 && keys[i + 1][0] <= t) {
        i++;
    }

    const a = keys[i];
    const b = keys[i + 1];
    const span = Math.max(1e-6, b[0] - a[0]);
    const u = (t - a[0]) / span;
    const out = [];

    // Straight (--beats-keys-ease straight): at one pace from key to key
    if (ease === "straight") {

        for (let k = 1; k < a.length; k++) {
            out.push(a[k] + (b[k] - a[k]) * u);
        }

        return out;
    }

    // Smooth: the pace at a key that of the line between the keys either
    // side of it. Ease: still at every key, slowing into it and setting off
    // slowly from it
    for (let k = 1; k < a.length; k++) {
        const slope = function (j) {
            return ease === "ease" || j <= 0 || j >= n - 1 ? 0
                : (keys[j + 1][k] - keys[j - 1][k]) / Math.max(1e-6, keys[j + 1][0] - keys[j - 1][0]);
        };
        const m0 = slope(i) * span;
        const m1 = slope(i + 1) * span;
        const u2 = u * u;
        const u3 = u2 * u;
        out.push((2 * u3 - 3 * u2 + 1) * a[k] + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * b[k]
                 + (u3 - u2) * m1);
    }

    return out;
}

// Where each of its pair's points (--beats-via) is for this light, in px,
// with its pull: somewhere in a ring about the point as wide as the
// point's spread has it (its own, else --beats-via-random; at 1 a fifth
// of the frame's height out), evenly over the ring, so the lights go as a
// band along the way and not all through the one place. A point with
// keyframes where they have it now (sec), so the lights on their way
// follow it
const VIA_SCATTER = 0.2;

function lightBend(pair, beat, sec) {

    const pick = rng(Math.round(beat.t * 1000) * 13 + 29 + (beat.kind === "kick" ? 0 : beat.kind === "snare" ? 1 : 2));

    return pair.via.map(function (point) {
        const p = viaAt(point, sec, boxed.keysLoop, boxed.keysFrom, boxed.keysEase);
        const turn = pick() * Math.PI * 2;
        const out = (p.length > 3 && p[3] >= 0 ? p[3] : boxed.viaRandom) * VIA_SCATTER * H * Math.sqrt(pick());

        // (with how much faster a light goes by it, 1 not at all)
        return [p[0] * W + Math.cos(turn) * out, p[1] * H + Math.sin(turn) * out, p[2], p.length > 4 ? p[4] : 1];
    });
}

// Where along its way a light is at part g of its time there, with pull
// points that speed lights up (their fifth number: 2 twice as fast by the
// point, 0.5 half), as a planet's pull swings a craft by it: faster as it
// nears a point, fastest there and slower again as it leaves, over about
// a tenth of the way to each side. centres: where the points are, parts
// of the way; boosts: how much faster. [the part of the way, how fast it
// goes there in parts of the way a part of the time]. All at 1: as it is
const VIA_REACH = 0.1;

function speedWarp(g, centres, boosts) {

    if (!boosts.some(function (b) {
        return Math.abs(b - 1) > 1e-6;
    })) {
        return [g, 1];
    }

    const speed = function (at) {
        let v = 1;

        centres.forEach(function (c, k) {
            const d = (at - c) / VIA_REACH;
            v += (boosts[k] - 1) * Math.exp(-d * d / 2);
        });

        return Math.max(0.1, v);
    };

    // The time to each small step of the way, as slowly as it goes there
    const steps = 96;
    const time = [0];

    for (let k = 1; k <= steps; k++) {
        time.push(time[k - 1] + 1 / speed((k - 0.5) / steps));
    }

    const want = Math.max(0, Math.min(1, g)) * time[steps];
    let i = 0;

    while (i < steps - 1 && time[i + 1] < want) {
        i++;
    }

    const at = (i + Math.max(0, Math.min(1, (want - time[i]) / Math.max(1e-12, time[i + 1] - time[i])))) / steps;

    return [at, speed(at) * time[steps] / steps];
}

// Where the pull points are along a bent way, evenly, and how much faster
// lights go by each
function viaCentres(bend) {

    return bend.map(function (p, k) {
        return (k + 1) / (bend.length + 1);
    });
}

function viaBoosts(bend) {

    return bend.map(function (p) {
        return p[3];
    });
}

// A smooth way through points made even: where it is at a part of its
// length, not of its stretches, so a light on it goes at one speed however
// long or short the stretches between the points are. Its places at small
// steps and the length up to each
function evenWay(pts) {

    const steps = 24 * (pts.length - 1);
    const at = [pts[0]];
    const run = [0];

    for (let k = 1; k <= steps; k++) {
        const p = alongWay(pts, k / steps);
        run.push(run[k - 1] + Math.hypot(p[0] - at[k - 1][0], p[1] - at[k - 1][1]));
        at.push(p);
    }

    return { at: at, run: run, length: run[steps] };
}

// Where on an even way at part g of its length, and which way it goes
// there ([x, y, dx, dy], the way one long)
function evenAt(way, g) {

    const want = Math.max(0, Math.min(1, g)) * way.length;
    let i = 0;

    while (i < way.run.length - 2 && way.run[i + 1] < want) {
        i++;
    }

    const a = way.at[i];
    const b = way.at[i + 1];
    const step = Math.max(1e-9, way.run[i + 1] - way.run[i]);
    const f = Math.max(0, Math.min(1, (want - way.run[i]) / step));

    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, (b[0] - a[0]) / step, (b[1] - a[1]) / step];
}

// Where a light is at part g (0 - 1) of a smooth way through points in
// order ([x, y] each), each stretch between two a like part of it
function alongWay(pts, g) {

    const n = pts.length - 1;
    const seg = Math.min(n - 1, Math.floor(g * n));
    const u = Math.max(0, Math.min(1, g * n - seg));
    const p0 = pts[Math.max(0, seg - 1)];
    const p1 = pts[seg];
    const p2 = pts[seg + 1];
    const p3 = pts[Math.min(n, seg + 2)];

    return [0, 1].map(function (k) {
        return 0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                      + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u * u * u);
    });
}

// How far off the straight way a light is at part g of it (0 - 1), [across,
// down]: the way is a smooth curve from its start through each point, as
// far towards it from the straight way as the point pulls (1 through it),
// to its end, the points at even parts of the way
function bendAt(bend, g, sx, sy, tx, ty) {

    const n = bend.length;
    const pts = [[sx, sy]];

    bend.forEach(function (point, k) {
        const f = (k + 1) / (n + 1);
        const lx = sx + (tx - sx) * f;
        const ly = sy + (ty - sy) * f;
        pts.push([lx + (point[0] - lx) * point[2], ly + (point[1] - ly) * point[2]]);
    });

    pts.push([tx, ty]);
    const seg = Math.min(n, Math.floor(g * (n + 1)));
    const u = Math.max(0, Math.min(1, g * (n + 1) - seg));
    const p0 = pts[Math.max(0, seg - 1)];
    const p1 = pts[seg];
    const p2 = pts[seg + 1];
    const p3 = pts[Math.min(n + 1, seg + 2)];
    const at = [0, 1].map(function (k) {
        return 0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                      + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u * u * u);
    });

    return [at[0] - (sx + (tx - sx) * g), at[1] - (sy + (ty - sy) * g)];
}

// Each kind of beat's light: [where it flares up without the boxes, across
// and down its area, 0 - 1; its radius in parts of tall; which of the
// cover's colours it has, 0 - 1]. A function, as the page asks for the
// lights' reach before it has come to this part of its script
function lightKinds() {

    return { kick: [0.3, 0.8, 0.22, 0.08], snare: [0.14, 0.74, 0.14, 0.5], hat: [0.46, 0.7, 0.08, 0.92],
             tune: [0.62, 0.72, 0.17, 0.7] };
}

// The largest radius a light can have, for the room the lights are given:
// that of the largest kind as the sizes are set, at its strongest
function lightsReach(tall) {

    const kinds = lightKinds();
    let widest = 0;

    for (const kind in kinds) {
        widest = Math.max(widest, kinds[kind][2] * CFG.beats.kindSize[kind]);
    }

    return tall * widest * CFG.beats.size * 1.2
        * (CFG.beats.grow.all ? (1 + CFG.beats.grow.past) * 1.15 : 1);
}

// The longest way a light of a pair of boxes can have, px: between the
// two corners of its boxes that are furthest from each other
function pairReach(pair) {

    let most = 1;

    for (const a of [0, 1]) {

        for (const b of [0, 1]) {

            for (const c of [0, 1]) {

                for (const d of [0, 1]) {
                    most = Math.max(most, Math.hypot((pair.to[0] + pair.to[2] * c - pair.from[0] - pair.from[2] * a) * W,
                                                     (pair.to[1] + pair.to[3] * d - pair.from[1] - pair.from[3] * b) * H));
                }
            }
        }
    }

    return most;
}

// The speed a light with gravity is thrown off at, [across, down] in px a
// life, for the way to its end (dx, dy), its turn from the straight throw
// (radians) and how hard it is thrown.
// Pulled to its own place (--beats-gravity alone): thrown straight away
// from that place, turned by its turn; the pull then takes it there both
// across and down.
// Pulled by the whole end box, as by the ground (--beats-gravity-ground):
// a wide box pulls up or down, a tall one sideways, towards itself from
// the start box. Only that way is there a throw and a pull: the light is
// thrown away from the box (by its turn less so, or towards it). The
// other way it keeps the one pace that takes it to its place, so it goes
// on the way it set out and lands in the box.
// Either way the pull is towards where the light ends all its life, as
// gravity's is, and the light ever faster on its way there: it is never
// thrown that way at more than a quarter of the pace that has it there
// with no pull at all (LIGHT_FALL), which leaves the pull at least three
// quarters of what a light let go of gets
const LIGHT_FALL = 0.25;

function lightThrow(pair, dx, dy, turn, speed) {

    if (!pair.ground) {
        const angle = Math.atan2(-dy, -dx) + turn;
        const far = Math.hypot(dx, dy);
        let vx = Math.cos(angle) * speed;
        let vy = Math.sin(angle) * speed;
        const along = far > 0 ? (vx * dx + vy * dy) / far : 0;

        if (along > far * LIGHT_FALL) {
            vx -= (along - far * LIGHT_FALL) * dx / far;
            vy -= (along - far * LIGHT_FALL) * dy / far;
        }

        return [vx, vy];
    }

    const down = pair.to[2] * W >= pair.to[3] * H;
    const way = down
        ? Math.sign(pair.to[1] + pair.to[3] / 2 - pair.from[1] - pair.from[3] / 2) || 1
        : Math.sign(pair.to[0] + pair.to[2] / 2 - pair.from[0] - pair.from[2] / 2) || 1;
    const along = way * Math.min(-speed * Math.cos(turn), LIGHT_FALL * Math.max(0, (down ? dy : dx) * way));

    return down ? [dx, along] : [along, dy];
}

// From when in the song there are lights: its start, or the end of the
// title card where they wait for that (--beats-after-intro; CFG.intro is
// the card's length, which a page without a card does not have)
function lightsFrom() {

    return CFG.beats.afterIntro ? CFG.intro || 0 : 0;
}

// The pair of boxes a beat's light goes by: one of those that are for its
// kind, or of all of them where none is. Which of several, from numbers of
// its own by the beat's time and kind, so the places the lights take in
// their boxes are the same however many pairs there are
function lightPair(beat) {

    const all = boxed.pairs && boxed.pairs.length ? boxed.pairs : [boxed];
    const mine = all.filter(function (pair) {
        return (!pair.kinds || pair.kinds.includes(beat.kind))
            && (beat.kind !== "tune" || (pair.tuneFrom || "mix") === (beat.from || "mix"));
    });
    const from = mine.length ? mine : all;

    if (from.length === 1) {
        return from[0];
    }

    const pick = rng(Math.round(beat.t * 1000) * 7 + 11 + lightNumber(beat));

    return from[Math.floor(pick() * from.length) % from.length];
}

// A place along a box's side, 0 - 1, from an even random number: half of
// them to each side of the box's point (--beats-from-point, -to-point),
// evenly over that part. The point in the middle leaves them as even as
// they come; near a side, half of the lights are in the narrow part there
function aroundPoint(u, at) {

    return u < 0.5 ? 2 * u * at : at + (2 * u - 1) * (1 - at);
}

// Where along the end box a light goes, 0 - 1, from where along the start
// box it started (from) and a random number of its own (u), by how much
// the end follows the start (--beats-follow): not at all, its own number
// as it is; else the start's place moved by up to what is left of 1 either
// way, turned back in at the box's ends. That is always even over the
// box, however much it follows, so the end box is filled the same
function followed(from, u, follow) {

    if (!(follow > 0)) {
        return u;
    }

    const at = from + (2 * u - 1) * (1 - follow);

    return at < 0 ? -at : at > 1 ? 2 - at : at;
}

// The first of a sorted list at or after t
function firstFrom(list, t) {

    let lo = 0;
    let hi = list.length;

    while (lo < hi) {
        const m = (lo + hi) >> 1;

        if (list[m].t < t) {
            lo = m + 1;
        } else {
            hi = m;
        }
    }

    return lo;
}

// Seeded, so a render looks the same every time
function rng(seed) {

    let a = seed >>> 0;

    return function () {

        a = (a + 0x6D2B79F5) >>> 0;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);

        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

function rgba(c, a) {

    return "rgba(" + c[0] + "," + c[1] + "," + c[2] + "," + a.toFixed(3) + ")";
}

function lighter(c, f) {

    return c.map(function (v) {
        return Math.round(v + (255 - v) * f);
    });
}
