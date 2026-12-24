"""Latih MiniMind kecil dari nol di CPU: pretrain (LM kausal) lalu SFT (loss hanya pada jawaban asisten).

Model = MiniMindForCausalLM dari repo MiniMind (model/model_minimind.py), tokenizer = latih_tokenizer.py.
Loop latih ditulis ulang ringkas untuk CPU: padding dinamis + batch berkelompok panjang (trainer bawaan memakai
padding ke max_length dan CUDA/DDP).

  python latih.py pretrain --menit 60
  python latih.py sft --menit 70 --dari model/pretrain.pt
"""
import argparse
import json
import math
import os
import random
import sys
import time

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
MM = os.environ.get("MINIMIND_DIR", "/home/user/minimind")
sys.path.insert(0, MM)
from model.model_minimind import MiniMindConfig, MiniMindForCausalLM  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402

D = os.path.join(HERE, "data")
MD = os.path.join(HERE, "model")
KONFIG = dict(hidden_size=256, num_hidden_layers=6, num_attention_heads=8, num_key_value_heads=4,
              vocab_size=6400, max_position_embeddings=512, flash_attn=True, dropout=0.0)


def tok_():
    return AutoTokenizer.from_pretrained(os.path.join(MD, "tokenizer"))


def prompt_user(u):
    return f"<|im_start|>user\n{u}<|im_end|>\n<|im_start|>assistant\n"


def enkode_sft(tok, conv, maxlen):
    u, a = conv[0]["content"], conv[1]["content"]
    p = tok(prompt_user(u), add_special_tokens=False).input_ids
    j = tok(a, add_special_tokens=False).input_ids + [tok.eos_token_id]
    ids = (p + j)[:maxlen]
    lab = ([-100] * len(p) + j)[:maxlen]
    return ids, lab


def enkode_pretrain(tok, text, maxlen):
    ids = [tok.bos_token_id] + tok(text, add_special_tokens=False).input_ids[:maxlen - 2] + [tok.eos_token_id]
    return ids, list(ids)


def muat(mode, sp, tok, maxlen):
    f = os.path.join(D, "pretrain.jsonl" if mode == "pretrain" else f"sft_{sp}.jsonl")
    out = []
    for line in open(f, encoding="utf-8"):
        r = json.loads(line)
        out.append(enkode_pretrain(tok, r["text"], maxlen) if mode == "pretrain" else enkode_sft(tok, r["conversations"], maxlen))
    return out


def batches(data, tok_per_batch, rng):
    idx = sorted(range(len(data)), key=lambda i: len(data[i][0]) + rng.random())
    bs, cur, mx = [], [], 0
    for i in idx:
        L = len(data[i][0])
        if cur and max(mx, L) * (len(cur) + 1) > tok_per_batch:
            bs.append(cur); cur, mx = [], 0
        cur.append(i); mx = max(mx, L)
    if cur:
        bs.append(cur)
    rng.shuffle(bs)
    return bs


def kolasi(data, ids):
    L = max(len(data[i][0]) for i in ids)
    x = torch.zeros(len(ids), L, dtype=torch.long)
    y = torch.full((len(ids), L), -100, dtype=torch.long)
    m = torch.zeros(len(ids), L, dtype=torch.long)
    for k, i in enumerate(ids):
        a, b = data[i]
        x[k, :len(a)] = torch.tensor(a); y[k, :len(b)] = torch.tensor(b); m[k, :len(a)] = 1
    return x, y, m


@torch.no_grad()
def eval_loss(model, data, tok_per_batch, n_maks=3000):
    model.eval()
    sub = data[:n_maks]
    tot, n = 0.0, 0
    for ids in batches(sub, tok_per_batch, random.Random(0)):
        x, y, m = kolasi(sub, ids)
        out = model(x, labels=y)
        k = int((y[:, 1:] != -100).sum())
        tot += float(out.loss) * k; n += k
    model.train()
    return tot / max(n, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["pretrain", "sft"])
    ap.add_argument("--menit", type=float, default=60)
    ap.add_argument("--epoch_maks", type=int, default=20)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--tok_batch", type=int, default=8192)
    ap.add_argument("--maxlen", type=int, default=None)
    ap.add_argument("--dari", default=None)
    ap.add_argument("--keluar", default=None)
    a = ap.parse_args()
    torch.manual_seed(0); rng = random.Random(0)
    torch.set_num_threads(os.cpu_count())
    maxlen = a.maxlen or (384 if a.mode == "pretrain" else 128)
    lr = a.lr or (1e-3 if a.mode == "pretrain" else 5e-4)
    tok = tok_()
    t0 = time.time()
    latih = muat(a.mode, "latih", tok, maxlen)
    if a.mode == "pretrain":
        rng.shuffle(latih); val = latih[:500]; latih = latih[500:]   # val pretrain: segmen RS latih yang ditahan
    else:
        val = muat("sft", "val", tok, maxlen)
    ntok = sum(len(x[0]) for x in latih)
    print(f"[{a.mode}] contoh latih {len(latih):,}  token {ntok:,}  val {len(val):,}  (muat {time.time()-t0:.0f}s)", flush=True)

    cfg = MiniMindConfig(**KONFIG)
    model = MiniMindForCausalLM(cfg)
    if a.dari:
        model.load_state_dict(torch.load(os.path.join(HERE, a.dari), map_location="cpu"))
    print("parameter:", f"{sum(p.numel() for p in model.parameters())/1e6:.2f} M", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01, betas=(0.9, 0.95))

    # perkirakan total langkah dari anggaran waktu (diukur pada 20 langkah pertama)
    n_b_epoch = len(batches(latih, a.tok_batch, random.Random(1)))
    total, step, t_mulai, ep = None, 0, time.time(), 0
    hist = []
    keluar = os.path.join(MD, a.keluar or f"{a.mode}.pt")
    while ep < a.epoch_maks:
        for ids in batches(latih, a.tok_batch, rng):
            if total is None and step == 20:
                dt = (time.time() - t_mulai) / 20
                total = min(int(a.menit * 60 / dt), n_b_epoch * a.epoch_maks)
                print(f"  {dt:.2f} s/langkah -> total {total} langkah (~{total/n_b_epoch:.2f} epoch)", flush=True)
            T = total or 10 ** 9
            warm = 200
            cur_lr = lr * min(1, (step + 1) / warm) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * min(step, T) / T)))
            for g in opt.param_groups:
                g["lr"] = cur_lr
            x, y, m = kolasi(latih, ids)
            loss = model(x, labels=y).loss  # padding kanan + kausal: mask tidak perlu, SDPA dipakai
            opt.zero_grad(set_to_none=True); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step()
            step += 1
            if step % 200 == 0:
                print(f"  langkah {step}/{T} ep {ep} loss {loss.item():.3f} lr {cur_lr:.2e} {time.time()-t_mulai:.0f}s", flush=True)
            if step % 1000 == 0 or (total and step >= total):
                vl = eval_loss(model, val, a.tok_batch)
                hist.append({"langkah": step, "loss_latih": round(loss.item(), 4), "loss_val": round(vl, 4)})
                print(f"  ** val loss {vl:.4f}", flush=True)
                torch.save(model.state_dict(), keluar)
            if total and step >= total:
                break
        ep += 1
        if total and step >= total:
            break
    torch.save(model.state_dict(), keluar)
    json.dump({"mode": a.mode, "konfig": KONFIG, "langkah": step, "epoch_kira": step / n_b_epoch, "detik": time.time() - t_mulai,
               "token_latih": ntok, "contoh_latih": len(latih), "riwayat": hist},
              open(os.path.join(MD, f"log_{a.mode}.json"), "w"), indent=1)
    print("selesai ->", keluar)


if __name__ == "__main__":
    main()
