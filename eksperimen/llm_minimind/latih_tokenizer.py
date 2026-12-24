"""Latih tokenizer BPE byte-level dengan resep MiniMind (trainer/train_tokenizer.py), pada korpus LATIH saja."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MM = os.environ.get("MINIMIND_DIR", "/home/user/minimind")
sys.path.insert(0, os.path.join(MM, "trainer"))
from train_tokenizer import train_tokenizer  # noqa: E402

D = os.path.join(HERE, "data")
gab = os.path.join(D, "tokenizer_korpus.jsonl")
with open(gab, "w", encoding="utf-8") as f:
    for line in open(os.path.join(D, "pretrain.jsonl"), encoding="utf-8"):
        f.write(line)
    for line in open(os.path.join(D, "sft_latih.jsonl"), encoding="utf-8"):
        f.write(line)
train_tokenizer(gab, os.path.join(HERE, "model", "tokenizer"), 6400)
os.remove(gab)

from transformers import AutoTokenizer  # noqa: E402
tok = AutoTokenizer.from_pretrained(os.path.join(HERE, "model", "tokenizer"))
for s in ["Injeksi IM/IV/SC/IC", "DC Shock / kardioversi", "ultrasonografi abdomen | Radiologi", "Pemeriksaan Gula Darah Sewaktu (GDS)"]:
    ids = tok(s, add_special_tokens=False).input_ids
    print(len(ids), [tok.decode([i]) for i in ids])
print("vocab", len(tok), "bos", tok.bos_token, tok.bos_token_id, "eos", tok.eos_token, tok.eos_token_id, "pad", tok.pad_token_id)
