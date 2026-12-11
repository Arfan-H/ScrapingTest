"""Knowledge graph v2 (property graph) untuk SEMUA peraturan di dataset, bukan hanya 9 dokumen pilot.

Node (label):
  Provinsi, KabKota, RS, Dokumen, KategoriStd, Bagian, Layanan (= layanan_kunci), Kode (ICD-9-CM / LOINC)
Relasi:
  RS -DI_WILAYAH-> KabKota -BAGIAN_DARI-> Provinsi
  Dokumen -BERLAKU_UNTUK-> RS
  Dokumen(baru) -<jenis relasi BPK, mis. MENGUBAH/MENCABUT>-> Dokumen(lama)
  Dokumen -MENETAPKAN_TARIF {tarif_id, kelas, varian, komponen, satuan, jenis_rawat, harga, termasuk_bhp, halaman,
                             qc_masalah}-> Layanan          (satu relasi per angka tarif; jejak ke halaman PDF)
  Layanan -KATEGORI-> KategoriStd ; Layanan -DI_BAGIAN-> Bagian
  Layanan -USULAN_KODE {skor_akhir, keputusan}-> Kode      (USULAN otomatis v2, belum divalidasi)
  Layanan -KANDIDAT_PADANAN {sim_teks, n_dok_bersama, label_sementara}-> Layanan   (belum divalidasi)

Format keluaran (pilot/out/graf_v2/): nodes.csv.gz (id, label, nama, props JSON) dan edges.csv.gz (sumber, target,
relasi, props JSON); bisa dimuat ke NetworkX (lihat muat_graf()) atau diubah ke format impor Neo4j.
Pemakaian: python -I pilot/src/bangun_graf_v2.py
"""
import json
import os
import re

import networkx as nx
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
DS = os.path.join(ROOT, "pilot", "out", "dataset")
DS2 = os.path.join(ROOT, "pilot", "out", "dataset_v2")
PM = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2")
OUT = os.path.join(ROOT, "pilot", "out", "graf_v2")


def js(d):
    return json.dumps({k: (None if (isinstance(v, float) and np.isnan(v)) else v) for k, v in d.items()},
                      ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))


def main():
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(os.path.join(DS2, "tarif_v2.csv.gz"), low_memory=False)
    D = pd.read_csv(os.path.join(DS, "dokumen.csv"))
    RS = pd.read_csv(os.path.join(DS, "rumah_sakit.csv"))
    DR = pd.read_csv(os.path.join(DS, "dokumen_rs.csv"))
    REL = pd.read_csv(os.path.join(DS, "relasi.csv"))
    M = pd.read_csv(os.path.join(PM, "pemetaan_kode_v2.csv.gz"), low_memory=False)
    KP = pd.read_csv(os.path.join(PM, "kandidat_padanan_layanan.csv.gz"))
    nodes, edges = [], []

    def node(i, lab, nama, **p):
        nodes.append((i, lab, nama, js(p)))

    def edge(a, b, rel, **p):
        edges.append((a, b, rel, js(p) if p else "{}"))

    # wilayah + RS
    RS["kab_kota"] = RS.kab_kota.fillna("")
    for pv in sorted(RS.provinsi.dropna().unique()):
        node(f"prov:{pv}", "Provinsi", pv)
    for (pv, kb), _ in RS.groupby(["provinsi", "kab_kota"]):
        if kb:
            node(f"kab:{pv}|{kb}", "KabKota", kb)
            edge(f"kab:{pv}|{kb}", f"prov:{pv}", "BAGIAN_DARI")
    for r in RS.itertuples():
        node(f"rs:{r.rs_id}", "RS", r.nama_rs, nama_generik=bool(r.nama_generik), n_dokumen=int(r.n_dokumen))
        if r.kab_kota:
            edge(f"rs:{r.rs_id}", f"kab:{r.provinsi}|{r.kab_kota}", "DI_WILAYAH")
        elif isinstance(r.provinsi, str):
            edge(f"rs:{r.rs_id}", f"prov:{r.provinsi}", "DI_WILAYAH")
    # dokumen
    for r in D.itertuples():
        node(f"dok:{r.dokumen_id}", "Dokumen", r.nama, jenis=r.jenis, nomor=str(r.nomor), tahun=r.tahun, judul=r.judul,
             status_bpk=r.status_bpk, urutan_versi_rs=r.urutan_versi_rs, n_versi_rs=r.n_versi_rs, pdf_url=r.pdf_url)
    for r in DR.itertuples():
        edge(f"dok:{r.dokumen_id}", f"rs:{r.rs_id}", "BERLAKU_UNTUK", cakupan=r.cakupan)
    dok_ids = set(D.dokumen_id)
    for r in REL.itertuples():
        if r.lama_dokumen_id in dok_ids and r.baru_dokumen_id in dok_ids:
            rel = re.sub(r"[^A-Z_]", "", str(r.jenis_relasi).upper().replace(" ", "_")) or "RELASI"
            edge(f"dok:{r.baru_dokumen_id}", f"dok:{r.lama_dokumen_id}", rel)
    # kategori, bagian, layanan
    for k in sorted(T.kategori_std.dropna().unique()):
        node(f"kat:{k}", "KategoriStd", k)
    for b in sorted(x for x in T.bagian_kanonik.dropna().unique() if x):
        node(f"bag:{b}", "Bagian", b)
    Ml = M.set_index("layanan_kunci")
    for r in M.itertuples():
        node(f"lay:{r.layanan_kunci}", "Layanan", r.contoh_nama_asli, nama_norm=r.nama_norm, n_rs=int(r.n_rs),
             n_baris=int(r.n_baris), kode_sistem=r.kode_sistem)
        edge(f"lay:{r.layanan_kunci}", f"kat:{r.kategori_std}", "KATEGORI")
        if isinstance(r.bagian_kanonik, str) and r.bagian_kanonik:
            edge(f"lay:{r.layanan_kunci}", f"bag:{r.bagian_kanonik}", "DI_BAGIAN")
    # kode (usulan top-1)
    C = M[M.usulan_top1.fillna("") != ""]
    seen = set()
    for r in C.itertuples():
        code, name = r.usulan_top1.split(" | ", 1)
        cid = f"kode:{r.kode_sistem}:{code}"
        if cid not in seen:
            node(cid, "Kode", name, sistem=r.kode_sistem, kode=code)
            seen.add(cid)
        edge(f"lay:{r.layanan_kunci}", cid, "USULAN_KODE", skor_akhir=r.skor_akhir, keputusan=r.keputusan, status=r.status)
    # tarif
    T = T[T.layanan_kunci.isin(Ml.index)]
    for r in T[["dokumen_id", "layanan_kunci", "tarif_id", "kelas", "varian", "komponen", "satuan", "jenis_rawat", "harga",
                "termasuk_bhp", "halaman", "qc_masalah"]].itertuples(index=False):
        edge(f"dok:{r.dokumen_id}", f"lay:{r.layanan_kunci}", "MENETAPKAN_TARIF", tarif_id=r.tarif_id, kelas=r.kelas,
             varian=r.varian, komponen=r.komponen, satuan=r.satuan, jenis_rawat=r.jenis_rawat, harga=int(r.harga),
             termasuk_bhp=r.termasuk_bhp, halaman=int(r.halaman), qc_masalah=bool(r.qc_masalah))
    # kandidat padanan (hanya kandidat sinonim; 'kemungkinan_berbeda' tetap di file kandidat)
    for r in KP[KP.label_sementara != "kemungkinan_berbeda"].itertuples():
        edge(f"lay:{r.layanan_a}", f"lay:{r.layanan_b}", "KANDIDAT_PADANAN", sim_teks=r.sim_teks,
             n_dok_bersama=int(r.n_dok_bersama), label_sementara=r.label_sementara)

    N = pd.DataFrame(nodes, columns=["id", "label", "nama", "props"]).drop_duplicates("id")
    Ed = pd.DataFrame(edges, columns=["sumber", "target", "relasi", "props"])
    ids = set(N.id)
    dangling = (~Ed.sumber.isin(ids) | ~Ed.target.isin(ids)).sum()
    assert dangling == 0, f"{dangling} relasi menunjuk node yang tidak ada"
    N.to_csv(os.path.join(OUT, "nodes.csv.gz"), index=False)
    Ed.to_csv(os.path.join(OUT, "edges.csv.gz"), index=False)

    G = muat_graf(OUT, with_props=False)
    wcc = list(nx.weakly_connected_components(G))
    big = max(len(c) for c in wcc)
    md = f"""# Knowledge graph v2 (semua peraturan)

Dibuat oleh `pilot/src/bangun_graf_v2.py` dari `pilot/out/dataset_v2/tarif_v2.csv.gz` dan pemetaan v2.
Graf pilot (9 dokumen) tetap ada di `pilot/out/graf_pilot.graphml`.

| | jumlah |
|---|---|
| node | {len(N):,} |
| relasi | {len(Ed):,} |
| komponen terhubung lemah | {len(wcc):,} (terbesar: {big:,} node) |

Node per label: {N.label.value_counts().to_dict()}

Relasi per jenis: {Ed.relasi.value_counts().to_dict()}

Catatan:
- Relasi `USULAN_KODE` dan `KANDIDAT_PADANAN` adalah keluaran otomatis yang **belum divalidasi**; jangan dipakai
  sebagai fakta. Relasi lain berasal dari dataset (dengan jejak halaman PDF di `MENETAPKAN_TARIF`).
- `Layanan` = layanan_kunci (nama, atau nama | bagian untuk nama pendek); hasil heuristik, lihat
  `pilot/out/dataset_v2/KAMUS_DATA_v2.md`.
- Baris tarif yang nama layanannya < 3 huruf (sisa OCR) tidak masuk graf.
- Memuat graf: `from bangun_graf_v2 import muat_graf; G = muat_graf("pilot/out/graf_v2")` (NetworkX MultiDiGraph).
"""
    open(os.path.join(OUT, "RINGKASAN_graf_v2.md"), "w", encoding="utf-8").write(md)
    print(md)


def muat_graf(folder, with_props=True):
    """Muat nodes/edges CSV ke NetworkX MultiDiGraph."""
    N = pd.read_csv(os.path.join(folder, "nodes.csv.gz"), keep_default_na=False)
    E = pd.read_csv(os.path.join(folder, "edges.csv.gz"), keep_default_na=False)
    G = nx.MultiDiGraph()
    for r in N.itertuples(index=False):
        G.add_node(r.id, label=r.label, nama=r.nama, **(json.loads(r.props) if with_props else {}))
    for r in E.itertuples(index=False):
        # tanpa key eksplisit: satu dokumen bisa punya banyak tarif untuk layanan yang sama (kelas/komponen berbeda)
        G.add_edge(r.sumber, r.target, relasi=r.relasi, **(json.loads(r.props) if with_props else {}))
    return G


if __name__ == "__main__":
    main()
