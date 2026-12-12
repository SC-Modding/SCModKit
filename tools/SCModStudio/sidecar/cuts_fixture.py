"""The kit's cut maths (rigs stage 2: a painted part cut out of the picture, its hole filled), from
scrig_core.kitmath, for the window's TypeScript port (ui/src/lib/cuts.ts) to match byte for byte.

    python -I tools/SCModStudio/sidecar/cuts_fixture.py       writes ui/src/lib/fixtures/cuts.json

Small made-up pictures: a gradient with alpha that varies and a see-through corner, paintings with soft edges, two
cuts whose holes overlap, a prepared fill, and an odd-sized fill. (1.4.5 part 2) Pieces: a mask for a shape, art of
the piece's own (its shape there its art's mask), a piece over another's hole, and spread points on paintings. tests/test_sidecar.py fails when the file is not what
the kit gives now: run this again after the kit's cut maths changes (and gen_kitmath.py first).
"""
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIG = os.path.normpath(os.path.join(HERE, "..", "..", "SCRig"))
OUT = os.path.normpath(os.path.join(HERE, "..", "ui", "src", "lib", "fixtures", "cuts.json"))
if SCRIG not in sys.path:
    sys.path.insert(0, SCRIG)
from scrig_core import kitmath  # noqa: E402

W, H = 40, 40
PW, PH = 10, 10


def b64(b):
    return base64.b64encode(bytes(b)).decode("ascii")


def picture():
    # a gradient; alpha varying; the top right corner see-through
    out = bytearray()
    for y in range(H):
        for x in range(W):
            if x > 30 and y < 9:
                out += bytes([0, 0, 0, 0])
            else:
                out += bytes([x * 6, y * 6, (x * y) % 256, 150 + (x + 2 * y) % 106])
    return out


def painting(x0, y0, x1, y1):
    # full inside, half on a one-pixel ring around it (a soft edge)
    p = bytearray(PW * PH)
    for y in range(PH):
        for x in range(PW):
            if x0 <= x < x1 and y0 <= y < y1:
                p[y * PW + x] = 255
            elif x0 - 1 <= x <= x1 and y0 - 1 <= y <= y1:
                p[y * PW + x] = 128
    return p


def case(name, rgba, cuts):
    cuts_in = [{"bone": bone, "paint": b64(paint),
                "fill": None if fill is None else {"rgba": b64(fill[0]), "w": fill[1], "h": fill[2], "x": fill[3],
                                                   "y": fill[4]}}
               for bone, paint, fill in cuts]
    boxes, alphas = [], []
    for bone, paint, fill in cuts:
        box = kitmath._scmk_rig_cut_box(paint, PW, PH, W, H)
        boxes.append(list(box))
        alphas.append(b64(kitmath._scmk_rig_cut_alpha(paint, PW, PH, tuple(box))))
    base, parts = kitmath._scmk_rig_cut_pictures(rgba, W, H, [(b, p, PW, PH, f) for b, p, f in cuts])
    return {"name": name, "w": W, "h": H, "pw": PW, "ph": PH, "rgba": b64(rgba), "cuts": cuts_in,
            "boxes": boxes, "boxes_m5": [list(kitmath._scmk_rig_cut_box(p, PW, PH, W, H, 5)) for _, p, _ in cuts],
            "alphas": alphas, "base": b64(base),
            "parts": [{"bone": b, "rgba": b64(r), "box": list(bx)} for b, r, bx in parts]}


def fill_case():
    # 13 x 7, odd both ways: colour on the left, see-through on the right, a hole through the middle
    w, h = 13, 7
    rgba = bytearray()
    hole = bytearray()
    for y in range(h):
        for x in range(w):
            rgba += bytes([200, 40 + 20 * y, 10 * x, 255]) if x < 7 else bytes([0, 0, 0, 0])
            hole.append(1 if 2 <= y <= 4 and 3 <= x <= 10 else 0)
    return {"w": w, "h": h, "rgba": b64(rgba), "hole": b64(hole), "out": b64(kitmath._scmk_rig_fill(rgba, w, h, hole))}


def soft_case():
    # a hole in a uniform half-clear shadow (alpha 102): it fills half-clear (the settle step follows the surround)
    w, h = 12, 9
    rgba = bytearray(bytes([10, 20, 30, 102]) * (w * h))
    hole = bytearray(1 if 3 <= x < 9 and 2 <= y < 7 else 0 for y in range(h) for x in range(w))
    return {"w": w, "h": h, "rgba": b64(rgba), "hole": b64(hole), "out": b64(kitmath._scmk_rig_fill(rgba, w, h, hole))}


def mask(x0, y0, x1, y1, a=255):
    # a shape file's alpha: the picture's size, a soft (a) or hard box
    return bytearray(a if x0 <= x < x1 and y0 <= y < y1 else 0 for y in range(H) for x in range(W))


def art(w, h, x, y):
    # a piece's own drawing: colour that varies, an edge half clear, a see-through corner
    rgba = bytearray()
    for j in range(h):
        for i in range(w):
            a = 0 if (i < 2 and j < 2) else (128 if i == w - 1 else 255)
            rgba += bytes([200 - 9 * i, 30 + 11 * j, 90, a])
    return (rgba, w, h, x, y)


def piece_case(name, rgba, pieces):
    # pieces: [(name, kind, shape or None, fill, art)]: kind "paint" (a PW x PH painting) or "mask" (W x H); a piece
    # with art takes its art's mask as its shape, as the kit does on that picture
    cuts, out = [], []
    for n, kind, shape, fill, a in pieces:
        if a is not None:
            shape, kind = kitmath._scmk_rig_art_mask(a, W, H), "mask"
        sw, sh = (PW, PH) if kind == "paint" else (W, H)
        cuts.append((n, shape, sw, sh, fill, a))
        out.append({"name": n, "shape": {"kind": kind, "data": b64(shape), "w": sw, "h": sh},
                    "fill": None if fill is None else {"rgba": b64(fill[0]), "w": fill[1], "h": fill[2], "x": fill[3],
                                                       "y": fill[4]},
                    "art": None if a is None else {"rgba": b64(a[0]), "w": a[1], "h": a[2], "x": a[3], "y": a[4]}})
    base, parts = kitmath._scmk_rig_cut_pictures(rgba, W, H, cuts)
    return {"name": name, "w": W, "h": H, "rgba": b64(rgba), "cuts": out,
            "boxes": [list(kitmath._scmk_rig_shape_box(c[1], c[2], c[3], W, H) or []) or None for c in cuts],
            "base": b64(base), "parts": [{"name": n, "rgba": b64(r), "box": list(bx)} for n, r, bx in parts]}


def spread_cases():
    # paintings with ties and none, and points all over (outside the picture too), the kit's spread point of each
    one = bytearray(6 * 5)
    for i, j, v in ((1, 1, 200), (3, 1, 127), (3, 3, 200)):
        one[j * 6 + i] = v
    two = bytearray(6 * 5)
    two[2 * 6 + 0], two[2 * 6 + 4] = 128, 255
    cross = bytearray(6 * 5)
    cross[1 * 6 + 3], cross[3 * 6 + 1] = 200, 200          # (3, 1) and (1, 3): a tie the lowest row settles
    arm = painting(4, 4, 7, 8)
    out = []
    for name, paint, pw, ph in (("ties", one, 6, 5), ("row_tie", two, 6, 5), ("cross_tie", cross, 6, 5),
                                ("none", bytearray(30), 6, 5), ("arm", arm, PW, PH)):
        pts = [(x + 0.25 * (y % 3), y + 0.5 * (x % 2)) for y in range(-4, 4 * ph + 5, 3) for x in range(-4, 4 * pw + 5, 3)]
        out.append({"name": name, "pw": pw, "ph": ph, "paint": b64(paint), "points": [list(p) for p in pts],
                    "spread": [list(kitmath._scmk_rig_spread_point(paint, pw, ph, x, y)) for x, y in pts]})
    return out


def fixture():
    rgba = picture()
    fill = bytearray(bytes([9, 8, 7, 255]) * (6 * 14))
    return {"cases": [
        case("square", rgba, [("arm", painting(4, 4, 7, 8), None)]),
        case("overlap", rgba, [("a", painting(2, 3, 5, 7), None), ("b", painting(5, 3, 8, 7), None)]),
        case("prepared", rgba, [("arm", painting(4, 4, 7, 8), (fill, 6, 14, 14, 13))]),
        # (1.4.5) a cut over the see-through corner: its see-through pixels stay so, never filled
        case("see_through", rgba, [("arm", painting(7, 0, 10, 4), None)]),
        case("see_through_prepared", rgba, [("arm", painting(7, 0, 10, 4), (fill, 6, 14, 26, 0))]),
    ], "fill": fill_case(), "fill_soft": soft_case(),
        "pieces": [
        piece_case("mask", rgba, [("torso", "mask", mask(8, 10, 22, 30), None, None)]),
        piece_case("soft_mask", rgba, [("torso", "mask", mask(8, 10, 22, 30, 140), None, None)]),
        piece_case("art", rgba, [("arm", "paint", painting(4, 4, 7, 8), None, art(12, 9, 14, 13))]),
        piece_case("art_and_torso", rgba, [("arm", "paint", None, None, art(12, 9, 14, 13)),
                                           ("torso", "mask", mask(8, 10, 22, 30), None, None)]),
        piece_case("art_prepared", rgba, [("arm", "paint", None, (fill, 6, 14, 14, 13), art(12, 9, 14, 13)),
                                          ("hand", "paint", painting(2, 3, 5, 7), None, None)]),
        piece_case("art_over_see_through", rgba, [("arm", "paint", None, None, art(8, 7, 30, 1))]),
    ], "spread": spread_cases()}


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(fixture(), indent=1) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
