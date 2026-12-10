"""Motion generators: a bone's move as a function of the stroke's phase t (0 to 1, looping), and the skeleton keys
they bake into.

    from scrig_core import gen
    chest = gen.push(-10.0, lag=0.08)                     # 10 px left at the deepest moment, a little late
    breast = gen.spring(chest, k=180.0, c=11.0, stroke=0.8)
    anim = gen.bake({"chest": (chest, gen.zero, gen.zero), ...}, stroke=0.8)   # {"bones": {...}} for skeleton.json

Moves are in the picture's pixels, y down, and degrees turning clockwise on the screen (as a picture editor shows
them); `bake` turns them into a Spine-style skeleton's keys (y up, degrees the other way). Every function is plain
Python: the Studio's sidecar and scripts both use it."""
import math


def zero(t):
    return 0.0


def ease(t):
    # 0 out, 1 at the deepest moment (half way), 0 again: one stroke per 1.0
    return 0.5 - 0.5 * math.cos(2 * math.pi * t)


def push(amount, lag=0.0):
    # `amount` at the deepest moment, eased in and out; `lag` (of a stroke) later than the stroke itself
    return lambda t: amount * ease(t - lag)


def pose(up, down, lag=0.0):
    # two poses about the drawing (step 1.3 B): `up` at the deepest moment (half way), `down` at the stroke's start,
    # the drawing a quarter stroke either side; squared, so it eases out of and back into the drawing on both sides
    def f(t):
        s = -math.cos(2 * math.pi * (t - lag))
        return s * s * (up if s >= 0 else down)
    return f


def shift(fn, lag):
    # the same move, `lag` of a stroke later
    return lambda t: fn(t - lag)


def scale(fn, k):
    return lambda t: k * fn(t)


def add(*fns):
    return lambda t: sum(f(t) for f in fns)


def sub(a, b):
    return lambda t: a(t) - b(t)


def manual(points):
    # keys by hand: [(t, value), ...] within one stroke, straight between them, round the loop from the last to the
    # first
    pts = sorted((float(t) % 1.0, float(v)) for t, v in points)
    if len(pts) < 2:
        raise ValueError("manual keys need two points or more")

    def at(t):
        t = t % 1.0
        for (ta, va), (tb, vb) in zip(pts, pts[1:] + [(pts[0][0] + 1.0, pts[0][1])]):
            if ta <= t < tb or (t < pts[0][0] and ta <= t + 1.0 < tb):
                tt = t if ta <= t < tb else t + 1.0
                return va + (vb - va) * (tt - ta) / (tb - ta)
        return pts[0][1]
    return at


def spring(target, k, c, stroke, n=240):
    # something following `target` on a damped spring (stiffness k, damping c), stepped n times a stroke of `stroke`
    # seconds: its steady state over one stroke (the fourth time round), looked up by phase. The kit's live springs
    # at Extreme use the same model, so keys baked from it and the live spring agree at speed 1.
    dt = stroke / n
    x = v = 0.0
    out = []
    for loop in range(4):
        for i in range(n):
            a = k * (target(i / n) - x) - c * v
            v += a * dt
            x += v * dt
            if loop == 3:
                out.append(x)
    return lambda t: out[int((t % 1.0) * n) % n]


def bake(motions, stroke, keys=16, loop=True):
    # {bone: (dx, dy, degrees)} functions of the phase -> a skeleton animation {"bones": {...}}: keys + 1 keys a track,
    # times rounded to 4 places and values to 3, y and degrees turned to Spine's way.
    # loop: the animation loops (a stroke), so its last key is its first one again and the kit's smooth keys wrap round
    # the seam; a move that doesn't come back to where it started (more than 0.001 apart) is an error naming the bone.
    # loop=False: the last key is worked out like the others (an animation that plays once).
    def key(t, fx, fy, fr):
        return ({"time": round(t * stroke, 4), "x": round(fx(t), 3), "y": round(-fy(t), 3)},
                {"time": round(t * stroke, 4), "value": round(-fr(t), 3)})
    out = {}
    for bone, (fx, fy, fr) in motions.items():
        tr, ro = [], []
        for i in range(keys + 1):
            a, b = key(i / float(keys), fx, fy, fr)
            if i == keys and loop:
                ends = [(a["x"], tr[0]["x"]), (a["y"], tr[0]["y"]), (b["value"], ro[0]["value"])]
                if any(abs(p - q) > 0.001 for p, q in ends):
                    raise ValueError('bone "{}" doesn\'t end where it starts ({} against {}): not a loop (bake '
                                     'with loop=False for an animation that plays once)'.format(
                                         bone, [p for p, q in ends], [q for p, q in ends]))
                a, b = dict(tr[0], time=a["time"]), dict(ro[0], time=b["time"])
            tr.append(a)
            ro.append(b)
        out[bone] = {"translate": tr, "rotate": ro}
    return {"bones": out}
