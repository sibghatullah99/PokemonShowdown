"""Pure NumPy inference for the Vesper causal decoder. No network or torch needed."""

import hashlib
import json
from functools import lru_cache

from showdownmind.mindcoach.corpus import LABELS, commentary, encode, reason, recap
from showdownmind.mindcoach.prompts import HERE, KEYS, prompt

WEIGHTS = HERE / "vesper.npz"
REPORT = HERE / "vesper.json"


class ModelError(RuntimeError):
    pass


def softmax(x):
    import numpy as np

    scores = np.exp(x - x.max(axis=-1, keepdims=True))
    return scores / scores.sum(axis=-1, keepdims=True)


class Decoder:
    def __init__(self, path):
        # Classic arena policies can run without the dashboard extras.
        try:
            import numpy as np
        except ModuleNotFoundError as exc:
            raise ModelError("Install the dashboard extras to enable Vesper.") from exc

        with np.load(path, allow_pickle=False) as archive:
            self.weights = {k: archive[k] for k in archive.files}
        self.words = self.weights.pop("tokens").tolist()
        self.ids = {word: i for i, word in enumerate(self.words)}
        self.depth = int(self.weights.pop("layers"))
        self.heads = int(self.weights.pop("heads"))
        self.window, self.width = self.weights["position.weight"].shape
        self.mask = np.triu(np.full((self.window, self.window), -np.inf, dtype=np.float32), 1)

    def logits(self, text):
        import numpy as np

        tokens, numbers = encode(text, self.ids)
        n = len(tokens)
        if n > self.window:
            raise ModelError("Vesper received too many tokens.")
        w = self.weights
        x = w["word.weight"][tokens] + w["position.weight"][:n]
        x += np.asarray(numbers, dtype=np.float32)[:, None] * w["number.weight"].T

        def norm(a, key):
            centered = a - a.mean(-1, keepdims=True)
            scale = np.sqrt((centered * centered).mean(-1, keepdims=True) + 1e-5)
            return centered / scale * w[key + ".weight"] + w[key + ".bias"]

        def linear(a, key):
            # Small, short sequences. Avoid starting a BLAS thread pool per token.
            return np.einsum("ij,kj->ik", a, w[key + ".weight"]) + w[key + ".bias"]

        size = self.width // self.heads
        for i in range(self.depth):
            k = f"blocks.{i}."
            qkv = linear(norm(x, k + "norm1"), k + "qkv")
            query, key, value = qkv.reshape(n, 3, self.heads, size).transpose(1, 2, 0, 3)
            scores = (query @ key.transpose(0, 2, 1)) * (size**-0.5)
            context = softmax(scores + self.mask[:n, :n]) @ value
            x += linear(context.transpose(1, 0, 2).reshape(n, self.width), k + "out")
            hidden = linear(norm(x, k + "norm2"), k + "up")
            x += linear(hidden / (1 + np.exp(-hidden)), k + "down")
        return w["head.weight"] @ norm(x[-1], "norm")

    def scores(self, text):
        choices = LABELS if text.startswith("highest ") else KEYS
        logits = self.logits(text)
        return softmax(logits[[self.ids[k] for k in choices]]).tolist()

    def generate(self, text):
        words = []
        for _ in range(self.window - len(text.split()) + 1):
            token = self.words[int(self.logits(text).argmax())]
            if token == "<end>":
                break
            words.append(token)
            text += " " + token
        return " ".join(words)


@lru_cache(maxsize=1)
def decoder():
    try:
        manifest = json.loads(REPORT.read_text(encoding="utf-8"))
        if hashlib.sha256(WEIGHTS.read_bytes()).hexdigest() != manifest["sha256"]:
            raise ModelError("Vesper checkpoint does not match the training report.")
        return Decoder(WEIGHTS)
    except (OSError, ValueError, KeyError) as exc:
        raise ModelError("Vesper could not load its bundled weights.") from exc


class LocalModel:
    def ask(self, *, prompt):
        return decoder().scores(prompt)

    def explain(self, hp, target, last, choice):
        token, _, sentence = decoder().generate(prompt(hp, target, last)).partition(" ")
        # Reject inconsistent language without changing the action prediction.
        return sentence if token == choice and sentence == reason(target) else ""

    @staticmethod
    @lru_cache(maxsize=16)
    def reaction(move, landed, other_hit):
        expected = commentary(move, landed, other_hit)
        text = decoder().generate(recap(move, landed, other_hit))
        return text if text == expected else expected


model = LocalModel()
