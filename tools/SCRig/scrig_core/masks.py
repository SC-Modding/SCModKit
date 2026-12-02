"""Masks taken from a picture's alpha only: shapes for a rig scene (the skin over a shaft where it goes in, its
outline), written in one colour. A game picture is never written: `read_alpha` keeps nothing of a picture but its
alpha, and `write_mask` (one colour, the alpha given) is the only thing here that writes an image.

    from scrig_core import masks
    a = masks.read_alpha(game_picture_path)
    edge = masks.top_edge(a, range(1640, 1806), 480, 760)
    m = masks.fill_above(edge, range(1640, 1806), 400, a.shape)
    masks.write_mask("rigs/myscene/fold_mask.png", m, 255)

Needs numpy, Pillow and OpenCV (the outline is OpenCV's anti-aliased line)."""
import cv2
import numpy as np
from PIL import Image


def read_alpha(path):
    # the picture's alpha, 0 to 1 (float32, rows down): its colours are dropped as it's read
    return np.asarray(Image.open(path).convert("RGBA").getchannel("A"), dtype=np.float32) / 255.0


def top_edge(alpha, xs, y0, y1, threshold=0.5, blur=2.0):
    # for each column x, the first row between y0 and y1 where the shape starts (alpha over threshold), smoothed
    # along the columns by a Gaussian of `blur` px (0: as found)
    top = np.array([np.argmax(alpha[y0:y1, x] > threshold) + y0 for x in xs], np.float32)
    if blur:
        top = cv2.GaussianBlur(top.reshape(1, -1), (0, 0), blur).ravel()
    return top


def fill_above(edge, xs, y_top, shape):
    # 1 from row y_top down to the edge in each column (its last row partly, as far as the edge goes into it)
    m = np.zeros(shape, np.float32)
    for x, y in zip(xs, edge):
        m[y_top:int(y) + 1, x] = 1.0
        m[int(y) + 1, x] = y - int(y)
    return m


def fade_x(arr, x0, x1):
    # fades the columns x0 to x1 (not included) out from left to right, in place
    arr[:, x0:x1] *= np.linspace(1, 0, x1 - x0)[None, :]
    return arr


def fade_end(arr, px):
    # fades the last `px` columns that have anything in them out toward their end, in place
    cols = np.nonzero(arr.max(0) > 0.01)[0]
    if len(cols):
        end = cols.max()
        arr *= np.clip((end - np.arange(arr.shape[1])) / float(px), 0, 1)[None, :]
    return arr


def outline(edge, xs, shape, width=2, scale=1.0):
    # the edge drawn as an anti-aliased line `width` px wide, 0 to 1, nothing left of the first column
    xs = np.asarray(list(xs))
    line = np.zeros(shape, np.uint8)
    cv2.polylines(line, [np.stack([xs, edge], 1).astype(np.int32)], False, 255, width, cv2.LINE_AA)
    return (line / 255.0) * (xs.min() <= np.arange(shape[1]))[None, :] * scale


def write_mask(path, alpha, rgb):
    # the only image writer: every pixel the one colour rgb (a grey level or (r, g, b)), its alpha from `alpha`;
    # anything else for rgb (a picture's colours) is refused
    if np.shape(rgb) not in ((), (3,)):
        raise ValueError("write_mask takes one colour (a grey level or (r, g, b)), not {} values".format(np.size(rgb)))
    img = np.zeros(alpha.shape + (4,), np.uint8)
    img[..., :3] = rgb
    img[..., 3] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(img).save(path, optimize=True)
