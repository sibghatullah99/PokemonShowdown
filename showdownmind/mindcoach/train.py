"""Train Vesper from independent random weights, export a portable NumPy checkpoint."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from showdownmind.mindcoach.corpus import LABELS, corpus, encode
from showdownmind.mindcoach.prompts import HERE, KEYS, examples

WIDTH, HEADS, DEPTH, WINDOW = 128, 4, 3, 24
SEED, STEPS, BATCH = 2026, 1400, 48
WORK = Path("artifacts/vesper")


class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.norm1 = nn.LayerNorm(WIDTH)
        self.qkv = nn.Linear(WIDTH, 3 * WIDTH)
        self.out = nn.Linear(WIDTH, WIDTH)
        self.norm2 = nn.LayerNorm(WIDTH)
        self.up = nn.Linear(WIDTH, WIDTH * 2)
        self.down = nn.Linear(WIDTH * 2, WIDTH)

    def forward(self, x):
        b, t, _ = x.shape
        q, k, v = (
            self.qkv(self.norm1(x)).view(b, t, 3, HEADS, WIDTH // HEADS).permute(2, 0, 3, 1, 4)
        )
        a = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        x = x + self.out(a.transpose(1, 2).reshape(b, t, WIDTH))
        return x + self.down(F.silu(self.up(self.norm2(x))))


class Vesper(nn.Module):
    def __init__(self, size):
        super().__init__()
        self.word = nn.Embedding(size, WIDTH)
        self.position = nn.Embedding(WINDOW, WIDTH)
        self.number = nn.Linear(1, WIDTH, bias=False)
        self.blocks = nn.ModuleList([Block() for _ in range(DEPTH)])
        self.norm = nn.LayerNorm(WIDTH)
        self.head = nn.Linear(WIDTH, size, bias=False)
        nn.init.normal_(self.word.weight, std=0.16)
        nn.init.normal_(self.position.weight, std=0.08)

    def forward(self, words, values):
        x = (
            self.word(words)
            + self.position(torch.arange(words.shape[1]))
            + self.number(values.unsqueeze(-1))
        )
        for block in self.blocks:
            x = block(x)
        return self.head(self.norm(x))


def tensors(rows, ids):
    x = torch.zeros(len(rows), WINDOW, dtype=torch.long)
    values = torch.zeros_like(x, dtype=torch.float)
    y = torch.full_like(x, -100)
    start = []
    for i, (_, _, question, response) in enumerate(rows):
        tokens, nums = encode(question, ids)
        answer = [ids[w] for w in response.split()] + [ids["<end>"]]
        seq = tokens + answer[:-1]
        x[i, : len(seq)] = torch.tensor(seq)
        values[i, : len(nums)] = torch.tensor(nums)
        start.append(len(tokens) - 1)
        y[i, len(tokens) - 1 : len(seq)] = torch.tensor(answer)
    return x, values, y, torch.tensor(start)


@torch.no_grad()
def evaluate(net, rows, ids):
    x, nums, y, start = tensors(rows, ids)
    results = {}
    for group, choices in (("battle", KEYS), ("dex", LABELS)):
        idx = [i for i, row in enumerate(rows) if row[0] == group]
        if not idx:
            continue
        labels = torch.tensor([ids[k] for k in choices])
        correct = 0
        for group_start in range(0, len(idx), 128):
            batch = idx[group_start : group_start + 128]
            n = int(start[batch[0]]) + 1
            logits = net(x[batch, :n], nums[batch, :n])[:, -1, labels]
            correct += int((labels[logits.argmax(1)] == y[batch, n - 1]).sum())
        results[group] = {"correct": correct, "total": len(idx)}
    return results


def run(resume):
    torch.set_num_threads(4)
    torch.manual_seed(SEED)
    WORK.mkdir(parents=True, exist_ok=True)
    rows = list(corpus())
    reference = [
        (g, True, p, (KEYS if g == "battle" else LABELS)[label])
        for g, test, p, label in examples()
        if test
    ]
    test = [r for r in rows if r[1]]
    excluded = {r[2] for r in test + reference}
    train = [r for r in rows if not r[1] and r[2] not in excluded]
    vocabulary = ["<pad>", "<end>"] + sorted(
        {w.split("@")[0] for r in train for w in (r[2] + " " + r[3]).split()}
    )
    ids = {w: i for i, w in enumerate(vocabulary)}
    x, nums, y, starts = tensors(train, ids)
    net = Vesper(len(ids))
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.0018, weight_decay=0.01)
    fingerprint = hashlib.sha256(json.dumps(train).encode()).hexdigest()
    meta = {
        "model": "Vesper",
        "seed": SEED,
        "layers": DEPTH,
        "heads": HEADS,
        "width": WIDTH,
        "window": WINDOW,
        "parameters": sum(p.numel() for p in net.parameters()),
        "steps": STEPS,
        "train": {g: sum(r[0] == g for r in train) for g in ("battle", "dex", "recap")},
        "training_sha256": fingerprint,
    }
    print(meta, flush=True)
    groups = [
        torch.tensor([i for i, r in enumerate(train) if r[0] == g])
        for g in ("battle", "dex", "recap")
    ]
    file = WORK / "resume.pt"
    start = 0
    if resume:
        state = torch.load(file, map_location="cpu", weights_only=True)
        if state["fingerprint"] != fingerprint:
            raise ValueError("Checkpoint was trained on different data")
        net.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        start = state["step"]
    else:
        meta["initial"] = evaluate(net, reference, ids)
        (WORK / "initial.json").write_text(json.dumps(meta["initial"]))
    then = time.perf_counter()
    for step in range(start + 1, STEPS + 1):
        # Short batches for the three tasks avoid computing unused padding.
        group = groups[(0, 1, 1, 0, 1, 2, 1, 0, 1, 1)[(step - 1) % 10]]
        batch = group[torch.randint(len(group), (BATCH,))]
        n = int((y[batch] != -100).sum(-1).max() + starts[batch[0]])
        logits = net(x[batch, :n], nums[batch, :n])
        truth = y[batch, :n]
        loss = F.cross_entropy(logits.flatten(0, 1), truth.flatten())
        first = int(starts[batch[0]])
        loss = loss + F.cross_entropy(logits[:, first], truth[:, first])
        for p in optimizer.param_groups:
            p["lr"] = (
                0.0016
                * min(1, step / 55)
                * (0.08 + 0.92 * (1 + math.cos(math.pi * step / STEPS)) / 2)
            )
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optimizer.step()
        if step % 100 == 0:
            torch.save(
                {
                    "step": step,
                    "model": net.state_dict(),
                    "optimizer": optimizer.state_dict(),
                    "rng": torch.get_rng_state(),
                    "fingerprint": fingerprint,
                },
                WORK / "next.pt",
            )
            (WORK / "next.pt").replace(file)
            print(
                step,
                round(float(loss.detach()), 5),
                round(time.perf_counter() - then, 1),
                "seconds",
                flush=True,
            )
    net.eval()
    meta["initial"] = json.loads((WORK / "initial.json").read_text())
    meta["reference"] = evaluate(net, reference, ids)
    meta["held_out"] = evaluate(net, test, ids)
    weights = {k: v.detach().numpy() for k, v in net.state_dict().items()}
    np.savez_compressed(
        WORK / "export.npz", **weights, tokens=vocabulary, heads=HEADS, layers=DEPTH
    )
    data = (WORK / "export.npz").read_bytes()
    meta["sha256"] = hashlib.sha256(data).hexdigest()
    (HERE / "vesper.npz").write_bytes(data)
    (HERE / "vesper.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(meta, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    run(parser.parse_args().resume)
