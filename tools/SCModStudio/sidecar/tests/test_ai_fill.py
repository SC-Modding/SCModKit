"""AI fill (rigs stage 2): the Studio's client for the person's own ComfyUI (scmk_ai_fill.py), against a fake ComfyUI
on a local port: the checkpoints listed, the inpaint job sent as the 1.1.5 add-on's recipe, the picture brought back,
and every way it can go wrong said in plain words, nothing kept.

    python -I -m unittest discover -s tools/SCModStudio/sidecar/tests -p test_ai_fill.py
"""
import base64
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SIDECAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIDECAR)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (16).to_bytes(4, "big") + (8).to_bytes(4, "big") + b"\x08\x06\x00\x00\x00rest"


class Fake(object):
    """A ComfyUI that answers from a script and keeps what it was sent."""

    def __init__(self):
        self.requests, self.history_calls = [], 0
        self.checkpoints = ["noobaiXL_v10.safetensors", "Illustrious-XL-v0.1.safetensors"]
        self.prompt_status, self.prompt_body = 200, {"prompt_id": "p1"}
        self.history_after = 2                 # /history has the job from this call on
        self.images = [{"filename": "scmk_fill_00001_.png", "subfolder": "", "type": "output"}]
        self.view = PNG
        self.on_wait = None                    # called on each /history call (a test's cancel)
        self.running = [[0, "p1", {}, {}, []]]  # /queue: what ComfyUI is drawing now (ours, at first)
        self.status = None                     # the history entry's "status", when a test gives one
        self.prompt_raw = None                 # /prompt answers these bytes instead (not JSON)
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, code, body, kind="application/json"):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                fake.requests.append(("GET", self.path, b""))
                if self.path == "/object_info/CheckpointLoaderSimple":
                    return self.answer(200, {"CheckpointLoaderSimple": {"input": {"required": {
                        "ckpt_name": [fake.checkpoints, {}]}}}})
                if self.path.startswith("/history/"):
                    fake.history_calls += 1
                    if fake.on_wait:
                        fake.on_wait(fake.history_calls)
                    if fake.history_calls < fake.history_after:
                        return self.answer(200, {})
                    entry = {"outputs": {"10": {"images": fake.images}}}
                    if fake.status is not None:
                        entry["status"] = fake.status
                    return self.answer(200, {"p1": entry})
                if self.path == "/queue":
                    return self.answer(200, {"queue_running": fake.running, "queue_pending": []})
                if self.path.startswith("/view?"):
                    return self.answer(200, fake.view, "image/png")
                self.answer(404, {})

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n)
                fake.requests.append(("POST", self.path, body))
                if self.path == "/upload/image":
                    name = body.split(b'filename="', 1)[1].split(b'"', 1)[0].decode()
                    return self.answer(200, {"name": name, "subfolder": "", "type": "input"})
                if self.path == "/prompt":
                    if fake.prompt_raw is not None:
                        return self.answer(200, fake.prompt_raw, "text/html")
                    return self.answer(fake.prompt_status, fake.prompt_body)
                if self.path in ("/interrupt", "/queue"):
                    return self.answer(200, {})
                self.answer(404, {})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.address = "http://127.0.0.1:{}".format(self.server.server_address[1])
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def prompt(self):
        return next(json.loads(b) for m, p, b in self.requests if p == "/prompt")["prompt"]


class AiFill(unittest.TestCase):
    def setUp(self):
        import scmk_ai_fill
        self.ai = scmk_ai_fill
        self.fake = Fake()
        self.addCleanup(self.fake.close)
        self.stop = os.path.join(tempfile.mkdtemp(), "stop")
        self.ai.WAIT = 0.01

    def fill(self, **kw):
        args = dict(address=self.fake.address, checkpoint="noobaiXL_v10.safetensors", words="a stone wall", seed=7,
                    crop=PNG, mask=PNG, cancel_file=self.stop, emit=self.said.append)
        args.update(kw)
        return self.ai.fill(**args)

    said = []

    def test_models_listed(self):
        self.assertEqual(self.ai.models(self.fake.address), self.fake.checkpoints)
        self.fake.checkpoints = []
        with self.assertRaises(self.ai.Failed) as e:
            self.ai.models(self.fake.address)
        self.assertEqual(str(e.exception), "ComfyUI has no checkpoints: put one in its models\\checkpoints folder.")

    def test_ai_fill_sends_the_recipe_and_returns_the_picture(self):
        self.said = []
        out = self.fill()
        self.assertEqual(out, PNG)
        wf = self.fake.prompt()
        kinds = sorted(n["class_type"] for n in wf.values())
        # the final review: PreviewImage (ComfyUI's temp folder, cleared as it starts), never SaveImage: no copy of the
        # game's art is kept in ComfyUI's output folder
        self.assertEqual(kinds, sorted(["CheckpointLoaderSimple", "DifferentialDiffusion", "CLIPTextEncode", "CLIPTextEncode",
                                        "LoadImage", "LoadImageMask", "InpaintModelConditioning", "KSampler", "VAEDecode",
                                        "PreviewImage"]))
        by = {n["class_type"]: n["inputs"] for n in wf.values()}
        self.assertEqual(by["CheckpointLoaderSimple"]["ckpt_name"], "noobaiXL_v10.safetensors")
        k = by["KSampler"]
        self.assertEqual((k["seed"], k["steps"], k["cfg"], k["sampler_name"], k["scheduler"], k["denoise"]),
                         (7, 32, 6.0, "euler_ancestral", "normal", 0.85))
        self.assertTrue(by["InpaintModelConditioning"]["noise_mask"])
        self.assertEqual(by["LoadImageMask"]["channel"], "red")
        self.assertEqual(by["PreviewImage"]["images"], ["9", 0])
        texts = [n["inputs"]["text"] for n in wf.values() if n["class_type"] == "CLIPTextEncode"]
        self.assertTrue(texts[0].startswith("masterpiece, best quality, newest, absurdres, highres, "), texts[0])   # noob
        self.assertIn("a stone wall, simple background, white background", texts[0])
        self.assertTrue(texts[1].startswith("worst quality, low quality, old, early, lowres"), texts[1])
        uploads = [b for m, p, b in self.fake.requests if p == "/upload/image"]
        self.assertEqual(len(uploads), 2)
        self.assertTrue(all(PNG in u for u in uploads))
        self.assertTrue(any(s.get("step") == "draw" for s in self.said), self.said)

    def test_plain_checkpoint_words(self):
        self.fill(checkpoint="Illustrious-XL-v0.1.safetensors")
        texts = [n["inputs"]["text"] for n in self.fake.prompt().values() if n["class_type"] == "CLIPTextEncode"]
        self.assertTrue(texts[0].startswith("masterpiece, best quality, a stone wall"), texts[0])
        self.assertTrue(texts[1].startswith("lowres, bad anatomy"), texts[1])

    def test_ai_fill_not_running(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        address = "http://127.0.0.1:{}".format(port)
        for call in (lambda: self.ai.models(address), lambda: self.fill(address=address)):
            with self.assertRaises(self.ai.Failed) as e:
                call()
            self.assertEqual(str(e.exception), "ComfyUI isn't running at {}: start it, or set its address.".format(address))

    def test_ai_fill_bad_answers(self):
        self.fake.prompt_status = 400
        self.fake.prompt_body = {"error": {"message": "Prompt outputs failed validation"},
                                 "node_errors": {"1": {"errors": [{"message": "Value not in list", "details": "ckpt_name: 'x'"}]}}}
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "ComfyUI refused the job: Value not in list (ckpt_name: 'x')")
        self.fake.prompt_status, self.fake.prompt_body = 200, {"prompt_id": "p1"}
        self.fake.images = []
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "ComfyUI made no picture.")
        self.fake.images = [{"filename": "a.png", "subfolder": "", "type": "output"}]
        self.fake.view = b"not a picture"
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "ComfyUI gave something that isn't a PNG picture.")
        self.fake.view = PNG.replace((16).to_bytes(4, "big"), (32).to_bytes(4, "big"), 1)
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "ComfyUI gave a picture of 32 x 8, not the 16 x 8 sent.")
        # a stop while it draws: /interrupt posted, "Stopped."
        self.fake.view, self.fake.history_calls, self.fake.history_after = PNG, 0, 99
        self.fake.on_wait = lambda n: n == 2 and open(self.stop, "w").close()
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "Stopped.")
        self.assertIn("/interrupt", [p for m, p, b in self.fake.requests])

    def test_stop_takes_ours_out_of_the_queue_only(self):
        # the final review: a stop while ours waits behind the person's own job takes ours out of the queue and leaves
        # theirs drawing (no /interrupt); while ours draws, it interrupts it
        self.fake.history_after, self.fake.running = 99, [[0, "theirs", {}, {}, []]]
        self.fake.on_wait = lambda n: n == 1 and open(self.stop, "w").close()
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "Stopped.")
        posts = [(p, b) for m, p, b in self.fake.requests if m == "POST"]
        self.assertIn(("/queue", json.dumps({"delete": ["p1"]}).encode()), posts)
        self.assertNotIn("/interrupt", [p for p, b in posts])

    def test_stop_before_it_is_sent(self):
        open(self.stop, "w").close()
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "Stopped.")
        self.assertEqual([p for m, p, b in self.fake.requests if p in ("/prompt", "/upload/image")], [])

    def test_odd_answers_in_plain_words(self):
        # the final review (Review Focus 5): whatever ComfyUI (or something else on its port) answers, plain words
        self.fake.prompt_body = {"queued": True}
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "ComfyUI's answer wasn't one this Studio can read: is ComfyUI the program at {}?".format(self.fake.address))
        self.fake.prompt_body, self.fake.prompt_raw = {"prompt_id": "p1"}, b"<html>not ComfyUI</html>"
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertIn("wasn't one this Studio can read", str(e.exception))
        self.fake.prompt_raw, self.fake.images = None, []
        self.fake.status = {"status_str": "error", "messages": [["execution_error", {"exception_message": "out of memory"}]]}
        with self.assertRaises(self.ai.Failed) as e:
            self.fill()
        self.assertEqual(str(e.exception), "ComfyUI stopped with an error: out of memory")

    def test_through_the_sidecar(self):
        import scmk_sidecar
        out = json.loads(scmk_sidecar.handle(json.dumps({"id": 1, "method": "rig.ai_models",
                                                          "params": {"address": self.fake.address}})))
        self.assertEqual(out["result"], {"checkpoints": self.fake.checkpoints})
        lines = []
        out = json.loads(scmk_sidecar.handle(json.dumps({"id": 2, "method": "rig.ai_fill", "params": {
            "address": self.fake.address, "checkpoint": "x.safetensors", "words": "", "seed": 3,
            "crop_png_b64": base64.b64encode(PNG).decode(), "mask_png_b64": base64.b64encode(PNG).decode(),
            "cancel_file": self.stop}}), lines.append))
        self.assertEqual(out["result"], {"png_b64": base64.b64encode(PNG).decode(), "seed": 3})
        self.assertTrue(lines and all(json.loads(l)["id"] == 2 for l in lines))


if __name__ == "__main__":
    unittest.main()
