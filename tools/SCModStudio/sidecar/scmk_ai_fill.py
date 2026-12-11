"""AI fill (rigs stage 2): the picture behind a cut part, made by the person's own ComfyUI at the address they set.

The window prepares the crop (the picture around the hole over green, the hole pre-filled the built-in way, at least
1024 px on its short side) and the mask (the hole grown a little and softened); this sends both to ComfyUI's HTTP API
as an inpaint job, the 1.1.5 add-on's recipe without its style reference, waits for it (a stop file ends the wait and
interrupts ComfyUI), and brings the picture back. The Studio never downloads a model: the checkpoint is one ComfyUI lists.
Only the standard library.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

WAIT = 1.0                     # seconds between looks at ComfyUI's history (the tests make it short)
TIMEOUT = 60                   # one request's own time


class Failed(Exception):
    pass


def _not_running(address):
    return Failed("ComfyUI isn't running at {}: start it, or set its address.".format(address))


def _odd(address):
    return Failed("ComfyUI's answer wasn't one this Studio can read: is ComfyUI the program at {}?".format(address))


def _call(address, path, data=None, headers=None):
    req = urllib.request.Request(address.rstrip("/") + path, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read()
    except urllib.error.HTTPError:
        raise
    except TimeoutError:
        raise Failed("ComfyUI at {} didn't answer in time: is it busy, or stuck?".format(address))
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise Failed("ComfyUI at {} didn't answer in time: is it busy, or stuck?".format(address))
        raise _not_running(address)
    except (ConnectionError, OSError):
        raise _not_running(address)


def _json(address, path, data=None, headers=None, key=None):
    # the answer as JSON (and its `key`, when given); anything else in plain words
    try:
        out = json.loads(_call(address, path, data, headers).decode("utf-8"))
        return out if key is None else out[key]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise _odd(address)


def models(address):
    """The checkpoints ComfyUI has (its CheckpointLoaderSimple's choices)."""
    try:
        info = _json(address, "/object_info/CheckpointLoaderSimple")
        names = info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]
    except urllib.error.HTTPError as e:
        raise Failed("ComfyUI answered {} to its list of checkpoints.".format(e.code))
    except (KeyError, IndexError, TypeError, ValueError):
        raise Failed("ComfyUI's list of checkpoints isn't as this Studio reads it.")
    if not names:
        raise Failed("ComfyUI has no checkpoints: put one in its models\\checkpoints folder.")
    return list(names)


def words(checkpoint, own):
    """The positive and negative prompts: quality words (NoobAI's own when the checkpoint is one, as 1.1.5), the
    person's words, and a plain green background, which the window keys out."""
    noob = "noob" in checkpoint.lower()
    own = own.strip().strip(",").strip()
    pos = "masterpiece, best quality, " + ("newest, absurdres, highres, " if noob else "") + \
          (own + ", " if own else "") + "simple background, green background"
    neg = ("worst quality, low quality, old, early, " if noob else "") + \
          "lowres, bad anatomy, text, watermark, blurry, sketch, 3d, extra arms"
    return pos, neg


# strength 0.9, over a green background the window keys out: the hole comes pre-filled the built-in way for its colours,
# and the AI draws it anew, sharp (tried on the hero sleeve, tools\SCModKit\check_cuts\ai_trials.py: three seeds drew
# her bare arm under the sleeve; 0.6 kept the pre-fill's blur)
def workflow(checkpoint, own, seed, image_name, mask_name):
    pos, neg = words(checkpoint, own)
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": checkpoint}},
        "2": {"class_type": "DifferentialDiffusion", "inputs": {"model": ["1", 0]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
        "5": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "6": {"class_type": "LoadImageMask", "inputs": {"image": mask_name, "channel": "red"}},
        "7": {"class_type": "InpaintModelConditioning",
              "inputs": {"positive": ["3", 0], "negative": ["4", 0], "vae": ["1", 2], "pixels": ["5", 0],
                         "mask": ["6", 0], "noise_mask": True}},
        "8": {"class_type": "KSampler",
              "inputs": {"model": ["2", 0], "seed": seed, "steps": 32, "cfg": 6.0, "sampler_name": "euler_ancestral",
                         "scheduler": "normal", "positive": ["7", 0], "negative": ["7", 1], "latent_image": ["7", 2],
                         "denoise": 0.9}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["1", 2]}},
        # PreviewImage, not SaveImage: the picture goes to ComfyUI's temp folder (cleared as it starts), so no copy
        # of the game's art stays in its output folder
        "10": {"class_type": "PreviewImage", "inputs": {"images": ["9", 0]}},
    }


def png_size(data):
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _upload(address, name, png):
    boundary = uuid.uuid4().hex
    body = (("--{b}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{n}\"\r\nContent-Type: image/png"
             "\r\n\r\n").format(b=boundary, n=name).encode() + png +
            "\r\n--{b}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{b}--\r\n"
            .format(b=boundary).encode())
    try:
        return _json(address, "/upload/image", body, {"Content-Type": "multipart/form-data; boundary=" + boundary}, "name")
    except urllib.error.HTTPError as e:
        raise Failed("ComfyUI didn't take the picture ({}).".format(e.code))


def _refused(e):
    try:
        body = json.loads(e.read().decode("utf-8"))
    except Exception:
        return "ComfyUI refused the job ({}).".format(e.code)
    for node in (body.get("node_errors") or {}).values():
        for err in node.get("errors") or []:
            msg = err.get("message") or ""
            if msg:
                return "ComfyUI refused the job: {}{}".format(msg, " ({})".format(err["details"]) if err.get("details") else "")
    msg = (body.get("error") or {}).get("message") if isinstance(body.get("error"), dict) else body.get("error")
    return "ComfyUI refused the job: {}".format(msg or e.code)


def _stop(address, pid):
    # ours taken out of the queue; interrupted only if it's the one ComfyUI is drawing (never the person's own job)
    try:
        _call(address, "/queue", json.dumps({"delete": [pid]}).encode(), {"Content-Type": "application/json"})
        running = _json(address, "/queue", key="queue_running")
        if any(isinstance(r, list) and len(r) > 1 and r[1] == pid for r in running):
            _call(address, "/interrupt", b"", {"Content-Type": "application/json"})
    except Exception:
        pass


def fill(address, checkpoint, words, seed, crop, mask, cancel_file, emit):
    """The picture ComfyUI draws for the crop inside the mask (PNG bytes, the crop's size). emit(progress) along the
    way; cancel_file appearing stops it (ComfyUI interrupted, Failed("Stopped."))."""
    own = words
    size = png_size(crop)

    def stopped():
        if os.path.exists(cancel_file):
            raise Failed("Stopped.")
    stopped()
    emit({"step": "upload", "text": "Sending the picture to ComfyUI...", "done": 0, "total": 2})
    image_name = _upload(address, "scmk_fill_crop.png", crop)
    stopped()
    mask_name = _upload(address, "scmk_fill_mask.png", mask)
    stopped()
    job = json.dumps({"prompt": workflow(checkpoint, own, seed, image_name, mask_name)}).encode()
    try:
        pid = _json(address, "/prompt", job, {"Content-Type": "application/json"}, "prompt_id")
    except urllib.error.HTTPError as e:
        raise Failed(_refused(e))
    emit({"step": "queue", "text": "ComfyUI has the job...", "done": 1, "total": 2})
    waited = 0
    while True:
        if os.path.exists(cancel_file):
            _stop(address, pid)
            raise Failed("Stopped.")
        try:
            h = _json(address, "/history/" + urllib.parse.quote(pid))
        except urllib.error.HTTPError as e:
            raise Failed("ComfyUI answered {} while drawing.".format(e.code))
        if pid in h:
            break
        waited += 1
        emit({"step": "draw", "text": "ComfyUI is drawing...", "done": waited, "total": 0})
        time.sleep(WAIT)
    entry = h[pid] if isinstance(h[pid], dict) else {}
    status = entry.get("status") if isinstance(entry.get("status"), dict) else {}
    if status.get("status_str") == "error":
        why = next((m[1].get("exception_message") for m in status.get("messages") or []
                    if isinstance(m, list) and len(m) > 1 and m[0] == "execution_error" and isinstance(m[1], dict)), None)
        raise Failed("ComfyUI stopped with an error: {}".format((why or "it didn't say why").strip()))
    images = [img for out in (entry.get("outputs") or {}).values() if isinstance(out, dict)
              for img in (out.get("images") or [])]
    if not images:
        raise Failed("ComfyUI made no picture.")
    img = images[0]
    q = urllib.parse.urlencode({"filename": img.get("filename", ""), "subfolder": img.get("subfolder", ""),
                                "type": img.get("type", "output")})
    try:
        out = _call(address, "/view?" + q)
    except urllib.error.HTTPError as e:
        raise Failed("ComfyUI answered {} for the picture it made.".format(e.code))
    got = png_size(out)
    if got is None:
        raise Failed("ComfyUI gave something that isn't a PNG picture.")
    if size is not None and got != size:
        raise Failed("ComfyUI gave a picture of {} x {}, not the {} x {} sent.".format(got[0], got[1], size[0], size[1]))
    return out
