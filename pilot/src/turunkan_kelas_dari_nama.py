"""Kelas kamar yang "nyasar" ke nama layanan dipindah ke kolom kelas.

Ini lapisan turunan; dataset v2 dan parser TIDAK diubah.

Kasus: baris Non-kelas yang namanya memuat kelas kamar, misalnya:
- "Kelas III": layanannya ada di judul tabel, mis. "SGPT";
- "Visite dokter spesialis kelas I";
- "Kamar VIP";
- "Kelas 3 Pertindakan".

Aturan:
- Hanya baris dengan kelas = Non-kelas. Nama harus memuat TEPAT SATU kelas, berupa kata utuh. Pengenalnya pengenal
  kelas milik parser (III/II/I, VIP, VVIP, Utama, Teladan, Paviliun, ICU, HCU, Isolasi, ...). Contoh yang ditolak:
  "Clavicula" tidak dibaca ICU.
- kelas_turunan = kelas itu. Sisa angka romawi atau kata "Plus" ikut ke label kelas ("Utama III", "Utama Plus").
- nama_layanan_turunan = nama tanpa frasa kelas.
  - Bila sisanya kosong atau hanya kata umum ("per tindakan", "tarif"), judul tabel (judul_bagian) dipakai sebagai nama
    layanan.
  - Bila judul juga kosong, nama layanan tetap kosong; kelasnya tetap dipindah.
- Nama yang sisanya hanya kamar ("Ruang Isolasi", "Kamar VIP") menjadi layanan "Akomodasi (kamar rawat inap)", masuk
  ke konsep Akomodasi. Dengan begitu tarif kamar bisa dibandingkan per kelas antar-RS.
- Nama yang masih memuat kelas lain ("Kelas Utama I, II, III") dilewati karena ragu.
- konsep_turunan = konsep nama baku untuk nama layanan turunan, lewat kunci persis lalu inti fonetik + batas ukuran.
  - Untuk judul tabel: hanya kunci persis, dan hanya judul spesifik (mis. "SGPT"), bukan judul umum seperti "Tarif
    Tindakan Radiologi".
  - Konsep yang namanya sendiri hanya kelas tidak dipakai.
  - Bila tidak ketemu, konsep lama dipertahankan.

Keluaran: pilot/out/kelas_dari_nama/
- kelas_dari_nama.csv.gz: tarif_id, nama_asli, judul_bagian, kelas_turunan, nama_layanan_turunan, sumber_nama,
  konsep_lama, konsep_turunan
- LAPORAN.md
Pemakaian: python -I pilot/src/turunkan_kelas_dari_nama.py
"""
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "nama_baku"))
import to_standard as P  # noqa: E402  parser beku: hanya pengenal kelasnya yang dipakai
from batas_ukuran import tanda_baku  # noqa: E402
from gabung_ejaan import kunci_inti  # noqa: E402
from normalisasi import norm_name_v2  # noqa: E402

OUT = os.path.join(ROOT, "pilot", "out", "kelas_dari_nama")
UMUM = {"per", "tindakan", "pertindakan", "perhari", "hari", "tarif", "biaya", "harga", "rp", "kali", "pasien", "orang",
        "dan", "untuk", "di", "atau", "ke", "dengan", "kelas", "kls", "klas", "tarip", "rupiah", "jumlah", "total",
        "poli", "igd", "ugd", "irj", "ird", "jalan", "ods", "rd", "rj", "ri",
        # penjelas (kelompok pasien, tingkat tindakan, varian), bukan nama layanan
        "anak", "dewasa", "bayi", "neonatus", "neonatal", "khusus", "biasa", "besar", "kecil", "sedang", "standar",
        "standard", "canggih", "sederhana", "cito", "cyto", "elektif", "plus"}
UNIT = re.compile(r"(?i)(?<![A-Za-z])(?:n|p)?icu(?![A-Za-z])|(?<![A-Za-z])i?ccu(?![A-Za-z])|(?<![A-Za-z])hcu(?![A-Za-z])")                    # tempat layanan ("KelasII/Poli/IGD") bukan nama layanan
# sisa nama yang berarti kamar itu sendiri -> layanan akomodasi (kamar rawat inap)
KATA_KAMAR = {"ruang", "ruangan", "kamar", "perawatan", "rawat", "inap", "akomodasi", "bangsal", "bed", "tempat", "tidur"}
ROMAWI = re.compile(r"(?<![A-Za-z])(?:III|II|IV|I)(?![A-Za-z])")
# judul tabel yang terlalu umum untuk dijadikan konsep layanan
JUDUL_UMUM = re.compile(r"(?i)\b(?:tarif|tarip|pelayanan|layanan|instalasi|tindakan|bagian|unit|poli\w*|umum|rawat|jasa|biaya|"
                        r"daftar|jenis|kelompok|laboratorium|radiologi|mikrobiologi|hematologi|kimia|patologi|rehabilitasi|"
                        r"medi[ks]|operatif|operasi|bedah|ruang|kamar|kelas|pemeriksaan|penunjang|klinik|spesialis)\b")


def kelas_di(nama):
    """(label kelas, [rentang frasa]) bila nama memuat tepat satu kelas sebagai kata utuh, selain itu None."""
    found = []
    for m in P.CLASS_TOK.finditer(nama):
        a, b = m.span()
        if (a > 0 and nama[a - 1].isalpha()) or (b < len(nama) and nama[b].isalpha()):
            continue
        hc = P.header_classes(m.group(0))
        if len(hc) == 1:
            found.append((hc[0], (a, b)))
    labs = {lab for lab, _ in found}
    if len(labs) != 1:
        return None
    return found[0][0], [s for _, s in found]


def bersih(s):
    s = re.sub(r"^\s*(?:\d{1,3}|[a-zA-Z])[.)]\s*", "", str(s))           # nomor/huruf urut di depan
    s = re.sub(r"[^\w\s/&().,-]", " ", s)
    return re.sub(r"\s+", " ", s).strip(" .,-/&()")


class Peta:
    def __init__(self):
        A = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out_v2", "anggota_v2.csv.gz"), usecols=["kunci", "konsep_id_v2"])
        C = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out_v2", "konsep_v2.csv.gz"),
                        usecols=["konsep_id_v2", "nama_baku", "nama_tampil", "n_rs"])
        self.nrs = dict(zip(C.konsep_id_v2, C.n_rs))
        self.kelas_saja = {k for k, n in zip(C.konsep_id_v2, C.nama_tampil) if isinstance(n, str) and kelas_di(n)
                           and not re.sub(r"[^a-z]", "", re.sub(r"(?i)kelas|kls|klas|tarif|kamar|ruang", "", P.CLASS_TOK.sub("", n)).lower())}
        self.kmap = dict(zip(A.kunci, A.konsep_id_v2))
        self.imap = {}
        for k, c in self.kmap.items():
            f = kunci_inti(k)
            if f and (f not in self.imap or self.nrs.get(c, 0) > self.nrs.get(self.imap[f], 0)):
                self.imap[f] = c

    def konsep(self, nama, persis=False):
        if not nama:
            return None
        k = norm_name_v2(tanda_baku(nama))[0]
        c = self.kmap.get(k) or (None if persis else self.imap.get(kunci_inti(k)))
        return c if c and c not in self.kelas_saja else None


def main():
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "nama_asli", "kelas", "judul_bagian"])
    V = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out_v2", "varian_v2.csv.gz"), usecols=["tarif_id", "konsep_id_v2"])
    X = T[T.kelas == "Non-kelas"].copy()
    hasil = X.nama_asli.fillna("").map(kelas_di)
    X = X[hasil.notna()].assign(kls=hasil[hasil.notna()])
    pt = Peta()
    akomodasi = pt.konsep("Akomodasi", persis=True)
    rows, n_ganda = [], 0
    for r in X.itertuples():
        lab, spans = r.kls
        nama = str(r.nama_asli)
        sisa = nama
        for a, b in sorted(spans, reverse=True):
            sisa = sisa[:a] + " " + sisa[b:]
        sisa = bersih(sisa)
        kata = re.findall(r"[A-Za-z]+", sisa)
        if kata and all(re.fullmatch(r"(?i)i{1,3}|iv", w) for w in kata):        # "Utama III"
            lab, sisa, kata = f"{lab} {' '.join(w.upper() for w in kata)}", "", []
        elif kata and [w.lower() for w in kata] == ["plus"]:
            lab, sisa, kata = f"{lab} Plus", "", []
        if (ROMAWI.search(sisa) or kelas_di(sisa) or UNIT.search(sisa)       # masih ada kelas/unit lain: ragu
                or re.search(r"(?i)(?:&|/|,|\bdan\b|-)\s*[1-3](?!\d)", sisa)                 # "kelas 2 & 3"
                or (lab.startswith("VIP") and re.search(r"(?<![A-Za-z])[AB](?![A-Za-z])", sisa))):
            n_ganda += 1
            continue
        berarti = [w for w in kata if w.lower() not in UMUM and len(w) >= 2 and not re.fullmatch(r"(?i)o+|l+", w)]
        konsep = None
        if berarti and {w.lower() for w in berarti} <= KATA_KAMAR:
            nama_baru, sumber, konsep = "Akomodasi (kamar rawat inap)", "nama berisi kamar + kelas", akomodasi
        elif berarti:
            nama_baru, sumber = sisa, "nama tanpa kelas"
            konsep = pt.konsep(nama_baru, persis=len(berarti) < 2)     # satu kata: hanya kunci persis
        else:
            jb = bersih(r.judul_bagian) if isinstance(r.judul_bagian, str) else ""
            if jb and not kelas_di(jb):
                nama_baru, sumber = jb, "judul tabel (nama hanya berisi kelas)"
                # judul yang spesifik (mis. "SGPT") boleh menjadi konsep; judul umum ("Tarif Tindakan Radiologi") tidak
                if not JUDUL_UMUM.search(jb) and len(jb.split()) <= 5:
                    konsep = pt.konsep(jb, persis=True)
            else:
                nama_baru, sumber = "", "nama hanya berisi kelas; judul tabel tidak ada"
        rows.append(dict(tarif_id=r.tarif_id, dokumen_id=r.dokumen_id, nama_asli=nama, judul_bagian=r.judul_bagian,
                         kelas_turunan=lab, nama_layanan_turunan=nama_baru or None, sumber_nama=sumber, konsep_turunan=konsep))
    K = pd.DataFrame(rows).merge(V.rename(columns={"konsep_id_v2": "konsep_lama"}), on="tarif_id", how="left")
    K.loc[K.konsep_turunan == K.konsep_lama, "konsep_turunan"] = None
    K.to_csv(os.path.join(OUT, "kelas_dari_nama.csv.gz"), index=False)
    pindah = K.konsep_turunan.notna()
    md = f"""# Kelas kamar yang nyasar ke nama layanan (lapisan turunan)

Dataset v2 dan parser tidak diubah. Baris Non-kelas yang namanya memuat tepat satu kelas (kata utuh) diberi kelas dari
namanya.

- Baris: {len(K):,} di {K.dokumen_id.nunique()} dokumen. Dilewati karena nama memuat lebih dari satu kelas: {n_ganda:,}.
- Kelas yang dipindah: {K.kelas_turunan.value_counts().head(12).to_dict()}.
- Asal nama layanan: {K.sumber_nama.value_counts().to_dict()}.
- Pindah ke konsep layanan yang sesuai: {int(pindah.sum()):,} baris. Ini konsep nama baku untuk nama layanan turunan;
  nama berisi kamar + kelas masuk ke konsep Akomodasi.
  - Judul tabel yang umum ("Tarif Tindakan Radiologi") tidak dipakai sebagai konsep.
  - Sisanya tetap di konsep lama, tetapi kelasnya diperbaiki.

Contoh terbanyak (nama asli -> nama layanan, kelas):

{K.groupby(['nama_asli', 'nama_layanan_turunan', 'kelas_turunan'], dropna=False).size().sort_values(ascending=False).head(15).reset_index(name='baris').to_markdown(index=False)}
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
