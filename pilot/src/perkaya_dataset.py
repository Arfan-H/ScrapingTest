"""Dataset tarif turunan v2: kolom template (satuan, jenis_rawat, kategori bertingkat, jejak sumber, identitas
peraturan) diturunkan dari dataset final TANPA mengubah parser (beku di cb968f4) dan TANPA mengubah
pilot/out/dataset/tarif.csv.gz (hash-nya terkunci di pra-registrasi gold set v3).

Semua kolom baru bersifat TURUNAN HEURISTIK dari kolom yang sudah ada (kategori_asli, nama_asli, baris_mentah,
kelas, metadata dokumen). Setiap kolom heuristik punya kolom *_sumber yang menyebut dari mana nilainya diambil.

Keluaran (pilot/out/dataset_v2/):
  tarif_v2.csv.gz        : semua kolom lama + kolom baru (satu baris = satu angka tarif)
  tarif_template.csv.gz  : tampilan ringkas sesuai template pengguna + kolom yang disarankan
  KAMUS_DATA_v2.md       : arti setiap kolom + cakupan (berapa % baris terisi)

Pemakaian: python -I pilot/src/perkaya_dataset.py
"""
import hashlib
import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
DS = os.path.join(ROOT, "pilot", "out", "dataset")
OUT = os.path.join(ROOT, "pilot", "out", "dataset_v2")
VOCAB = {w.strip() for w in open(os.path.join(ROOT, "pilot", "config", "kosakata_tarif.txt"), encoding="utf-8")
         if w.strip() and not w.startswith("#")}

# kata yang biasa muncul di judul KOLOM (bukan judul bagian) atau terlalu umum untuk menjadi judul bagian
HEADER = set("""kelas kls i ii iii iv v vi vip vvip utama a b c d e jrs japel jasa sarana prasarana pelayanan layanan
total jumlah tarif rp js jp bhp satuan no nomor uraian jenis keterangan biaya harga umum saja komponen rumah sakit sewa
alat bahan habis pakai obat per rupiah unit cost besaran nama item kode dan atau dengan tanpa yang di ke dari untuk
penerimaan negara bukan pajak pnbp pemeriksaan tindakan pasien medik medis paket non standar lainnya lain tabel
lampiran daftar peraturan bupati walikota gubernur daerah tentang nilai retribusi usulan kecil sedang besar khusus
canggih ringan berat sederhana minor mayor golongan kelompok gol""".split())

# label bagian kanonik: urutan = paling spesifik dulu
BAGIAN = [
    ("ct scan", r"\bct\b|ct.?scan|computed tomograph|\bmsct\b"),
    ("mri", r"\bmri\b|magnetic reson"),
    ("usg", r"\busg\b|ultrasono|\becho\b|ekokardio|echocardio|doppler"),
    ("radiologi", r"radiolog|rontgen|r[oö]ntgen|x.?ray|\bfoto\b|radiodiagnos|pencitraan|imaging|mammogra"),
    ("patologi anatomi", r"patologi anatomi|histopatolog|sitolog"),
    ("laboratorium", r"laborat|patologi klinik|hematolog|kimia klinik|kimia darah|serolog|imunolog|mikrobiolog|urinalis"),
    ("bank darah", r"bank darah|transfusi|\butd\b"),
    ("kebidanan", r"kebidanan|obstetri|ginekolog|obgyn|kandungan|bersalin|persalinan|\bvk\b|nifas|\bkb\b|keluarga berencana"),
    ("gigi", r"\bgigi\b|dental|mulut|prostodon|ortodon|konservasi gigi"),
    ("mata", r"\bmata\b|oftalmolog|ophthalm"),
    ("tht", r"\btht\b|telinga|hidung|tenggorok"),
    ("kulit kelamin", r"kulit|kelamin|dermatolog"),
    ("operasi", r"operasi|operatif|\bbedah\b|kamar operasi|\bibs\b|anestesi|pembiusan"),
    ("rehabilitasi medik", r"rehabilit|fisioterapi|rehab medi|terapi wicara|okupasi|ortotik|prostetik"),
    ("igd", r"\bigd\b|\bugd\b|gawat darurat|emergen"),
    ("intensif", r"\bicu\b|\biccu\b|\bnicu\b|\bpicu\b|\bhcu\b|intensif"),
    ("hemodialisa", r"hemodialis|haemodialis|hemodialy|\bhd\b"),
    ("rawat inap", r"rawat inap|akomodasi|ruang perawatan|kamar perawatan|bangsal|ruang rawat"),
    ("rawat jalan", r"rawat jalan|poliklinik|\bpoli\b|\bralan\b"),
    ("keperawatan", r"keperawatan|asuhan kep"),
    ("farmasi", r"farmasi"),
    ("ambulans", r"ambulan"),
    ("pemulasaraan jenazah", r"jenazah|mayat|forensik|kamar mati|pemulasara"),
    ("gizi", r"\bgizi\b|\bdiet\b"),
    ("administrasi", r"administrasi|\bkartu\b|rekam medis|registrasi|pendaftaran|karcis"),
    ("medical check up", r"medical check|\bmcu\b|\bkeur\b|surat keterangan"),
    ("diklat", r"diklat|pendidikan|pelatihan|praktik klinik|magang|penelitian|studi banding"),
    ("kesehatan jiwa", r"\bjiwa\b|psikiatri|psikolog"),
    ("jantung", r"jantung|kardiolog|cathlab|kateterisasi"),
    ("endoskopi", r"endoskop|bronkoskop|kolonoskop|gastroskop"),
]
BAGIAN_RX = [(lab, re.compile(rx)) for lab, rx in BAGIAN]

RAWAT = {"igd": "igd", "rawat jalan": "rawat_jalan", "rawat inap": "rawat_inap", "intensif": "rawat_inap"}
RAWAT_NAMA = [("igd", r"\bigd\b|\bugd\b|gawat darurat"), ("rawat_jalan", r"rawat jalan|poliklinik|\bralan\b"),
              ("rawat_inap", r"rawat inap|\branap\b")]
KELAS_INAP = {"III", "II", "I", "VIP", "VVIP", "Utama"}

SATUAN = [
    ("per tindakan", r"tindakan"), ("per hari", r"hari|24 ?jam"), ("per jam", r"jam"), ("per kali", r"kali"),
    ("per km", r"km|kilometer"), ("per kunjungan", r"kunjungan|visite"), ("per orang", r"orang|pasien|peserta"),
    ("per pemeriksaan", r"pemeriksaan|sampel|spesimen"), ("per lembar", r"lembar|film|foto"),
    ("per paket", r"paket"), ("per sesi", r"sesi|seri"), ("per gigi", r"gigi|elemen"), ("per rahang", r"rahang|regio"),
    ("per lesi", r"lesi"), ("per bulan", r"bulan"), ("per tahun", r"tahun"), ("per minggu", r"minggu"),
    ("per malam", r"malam"), ("per siklus", r"siklus"), ("per kantong", r"kantong|kantung|bag"),
    ("per unit", r"unit|buah|set|alat"), ("per menit", r"menit"), ("per sisi", r"sisi"), ("per mata", r"mata"),
]
SAT_RX = [(lab, re.compile(rf"(?:\bper\s*|/\s*)(?:{rx})\b")) for lab, rx in SATUAN]


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z]+", " ", str(s).lower())).strip()


def judul_bermakna(j):
    """Judul bagian yang bermakna: bukan judul kolom, bukan sampah OCR."""
    if not isinstance(j, str) or not j.strip():
        return False
    raw = j.strip()
    if sum(not (c.isalnum() or c.isspace()) for c in raw) > 0.25 * len(raw):
        return False
    toks = [t for t in norm(raw).split() if not t.isdigit()]
    if not toks:
        return False
    content = [t for t in toks if len(t) >= 4 and t not in HEADER and t in VOCAB]
    return bool(content) and len(set(toks)) / len(toks) >= 0.5


def bagian_dari(teks):
    t = re.sub(r"\bnon\s*(?:operatif|operasi|bedah)\b", " ", norm(teks))
    for lab, rx in BAGIAN_RX:
        if rx.search(t):
            return lab
    return ""


def satuan_dari(*teks):
    for sumber, t in teks:
        t = str(t).lower()
        for lab, rx in SAT_RX:
            if rx.search(t):
                return lab, sumber
    return "", ""


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    os.makedirs(OUT, exist_ok=True)
    tp = os.path.join(DS, "tarif.csv.gz")
    T = pd.read_csv(tp, low_memory=False)
    D = pd.read_csv(os.path.join(DS, "dokumen.csv"))
    RS = pd.read_csv(os.path.join(DS, "rumah_sakit.csv"))
    n0 = len(T)

    # urutan baca: nomor di ujung tarif_id
    T["_urut"] = T.tarif_id.str.extract(r"(\d+)$")[0].astype(int)
    T = T.sort_values(["dokumen_id", "_urut"]).reset_index(drop=True)

    # ---- identitas peraturan + RS + jejak sumber ----
    dcols = {"jenis": "peraturan_jenis", "nomor": "peraturan_nomor", "judul": "peraturan_judul", "diganti_oleh": "diganti_oleh",
             "urutan_versi_rs": "urutan_versi_rs", "n_versi_rs": "n_versi_rs", "detail_url": "detail_url", "pdf_url": "pdf_url"}
    T = T.merge(D[["dokumen_id"] + list(dcols)].rename(columns=dcols), on="dokumen_id", how="left")
    T = T.merge(RS[["rs_id", "nama_rs", "kab_kota", "provinsi"]], on="rs_id", how="left")
    T["peraturan"] = (T.peraturan_jenis.fillna("") + " " + T.dokumen_id.str.extract(r"-(\d+-\d{4})$")[0].fillna("")
                      .str.replace("-", " Tahun ", regex=False)).str.strip()

    # ---- judul bagian: bersih, diteruskan di dalam dokumen, dan label kanonik ----
    ok = T.kategori_asli.map(judul_bermakna)
    T["judul_bersih"] = np.where(ok, T.kategori_asli.str.strip(), "")
    carry = pd.Series(np.where(ok, T.kategori_asli.str.strip(), np.nan), index=T.index).groupby(T.dokumen_id).ffill()
    T["judul_bagian"] = carry.fillna("")
    T["judul_bagian_sumber"] = np.where(ok, "judul_baris", np.where(T.judul_bagian != "", "judul_sebelumnya", ""))
    lab_row = T.judul_bersih.map(bagian_dari)
    # judul bermakna tanpa label kanonik mengosongkan label (tidak meneruskan bagian lama ke bagian baru)
    lab_carry = pd.Series(np.where(ok, lab_row, np.nan), index=T.index).groupby(T.dokumen_id).ffill().fillna("")
    lab_nama = T.nama_norm.fillna("").map(bagian_dari)
    T["bagian_kanonik"] = np.where(lab_carry != "", lab_carry, lab_nama)
    T["bagian_kanonik_sumber"] = np.where(lab_carry != "", "judul", np.where(lab_nama != "", "nama", ""))

    # nama induk (judul butir di atasnya, ditempel parser dengan " - ")
    has_parent = T.flag_qc.fillna("").str.contains("nama_dari_judul") & T.nama_asli.str.contains(" - ", regex=False)
    T["nama_induk"] = np.where(has_parent, T.nama_asli.str.split(" - ", n=1).str[0].str.strip(), "")

    def path(r):
        parts = [r.kategori_std, r.bagian_kanonik, r.judul_bagian, r.nama_induk]
        out = []
        for p in parts:
            if isinstance(p, str) and p and (not out or norm(p) != norm(out[-1])):
                out.append(p)
        return " > ".join(out)
    T["kategori_bertingkat"] = [path(r) for r in T[["kategori_std", "bagian_kanonik", "judul_bagian", "nama_induk"]].itertuples()]

    # ---- jenis rawat ----
    jr_nama = pd.Series("", index=T.index)
    nn = T.nama_norm.fillna("")
    for lab, rx in RAWAT_NAMA[::-1]:
        jr_nama = jr_nama.mask(nn.str.contains(rx), lab)
    jr_judul = T.bagian_kanonik.map(RAWAT).fillna("")
    jr_kelas = np.where(T.kelas.isin(KELAS_INAP), "rawat_inap", "")
    T["jenis_rawat"] = np.where(jr_nama != "", jr_nama, np.where(jr_judul != "", jr_judul, jr_kelas))
    T["jenis_rawat_sumber"] = np.where(jr_nama != "", "nama", np.where(jr_judul != "", "judul", np.where(jr_kelas != "", "kelas", "")))

    # ---- satuan ----
    sat = [satuan_dari(("nama", a), ("baris", b), ("judul", c))
           for a, b, c in zip(T.nama_asli.fillna(""), T.baris_mentah.fillna(""), T.judul_bersih.fillna(""))]
    T["satuan"], T["satuan_sumber"] = [s[0] for s in sat], [s[1] for s in sat]

    # ---- kunci layanan: nama pendek (<= 2 kata) digabung konteks bagian ----
    nkata = nn.str.count(r"[a-z]{2,}")
    konteks = np.where(T.bagian_kanonik != "", T.bagian_kanonik, T.kategori_std.str.lower())
    T["layanan_kunci"] = np.where(nkata <= 2, nn + " | " + konteks, nn)

    T = T.sort_values(["dokumen_id", "_urut"]).drop(columns="_urut")
    assert len(T) == n0, "jumlah baris berubah"
    cols = ["tarif_id", "dokumen_id", "rs_id", "nama_rs", "kab_kota", "provinsi",
            "peraturan", "peraturan_jenis", "peraturan_nomor", "tahun", "peraturan_judul", "status_bpk", "diganti_oleh",
            "urutan_versi_rs", "n_versi_rs", "detail_url", "pdf_url", "file", "halaman", "baris_mentah", "metode_ekstraksi",
            "kategori_std", "kategori_asli", "judul_bersih", "judul_bagian", "judul_bagian_sumber", "bagian_kanonik",
            "bagian_kanonik_sumber", "nama_induk", "kategori_bertingkat",
            "nama_asli", "nama_norm", "layanan_kunci", "kelas", "jenis_rawat", "jenis_rawat_sumber", "varian", "komponen",
            "satuan", "satuan_sumber", "harga", "termasuk_bhp", "sumber_bhp", "n_kolom_harga", "sumber_harga",
            "verifikasi_harga", "flag_qc", "qc_masalah"]
    T[cols].to_csv(os.path.join(OUT, "tarif_v2.csv.gz"), index=False)
    tpl = T.assign(kategori_harga=T.kategori_bertingkat, nama_layanan=T.nama_asli, kelas_kamar=T.kelas, tarif=T.harga,
                   rumah_sakit=T.nama_rs)
    tcols = ["kategori_harga", "nama_layanan", "kelas_kamar", "tarif", "rumah_sakit", "tahun",
             "varian", "jenis_rawat", "komponen", "satuan", "termasuk_bhp", "provinsi", "peraturan", "status_bpk",
             "dokumen_id", "halaman", "tarif_id", "qc_masalah"]
    tpl[tcols].to_csv(os.path.join(OUT, "tarif_template.csv.gz"), index=False)

    cov = lambda c: f"{(T[c].fillna('').astype(str) != '').mean():.1%}"  # noqa: E731
    vc = lambda c: ", ".join(f"{k or '(kosong)'} {v:.1%}" for k, v in T[c].fillna("").value_counts(normalize=True).head(8).items())  # noqa: E731
    md = f"""# Kamus data: dataset tarif v2 (turunan)

Dibuat oleh `pilot/src/perkaya_dataset.py` dari `pilot/out/dataset/tarif.csv.gz` (SHA-256 `{sha(tp)}`, commit cd71555).
Parser tidak diubah (beku di cb968f4); file sumber tidak diubah. {n0:,} baris, sama dengan sumber.

Kolom baru di bawah adalah **turunan heuristik**. Nilainya bisa salah dan belum diukur dengan gold set; kolom
`*_sumber` menyebut dari mana nilai diambil. Gunakan untuk eksplorasi dan pengelompokan, bukan sebagai fakta final.

## Kolom baru
| kolom | arti | terisi | catatan |
|---|---|---|---|
| `peraturan`, `peraturan_jenis`, `peraturan_nomor`, `peraturan_judul`, `status_bpk`, `diganti_oleh`, `urutan_versi_rs`, `n_versi_rs` | identitas peraturan | {cov('peraturan')} | dari dokumen.csv (metadata BPK) |
| `detail_url`, `pdf_url`, `file`, `halaman`, `baris_mentah` | jejak sumber ke PDF | {cov('pdf_url')} (url) | `halaman` + `baris_mentah` sudah ada sejak v1 |
| `nama_rs`, `kab_kota`, `provinsi` | identitas RS | {cov('nama_rs')} | dari rumah_sakit.csv |
| `judul_bersih` | `kategori_asli` bila bermakna (bukan judul kolom/sampah OCR) | {cov('judul_bersih')} | aturan kosakata |
| `judul_bagian` | judul bermakna terakhir di dokumen yang sama (diteruskan) | {cov('judul_bagian')} | sumber: {vc('judul_bagian_sumber')} |
| `bagian_kanonik` | label bagian baku (radiologi, ct scan, operasi, kebidanan, …) | {cov('bagian_kanonik')} | {vc('bagian_kanonik')} |
| `nama_induk` | judul butir induk yang ditempel parser dengan " - " | {cov('nama_induk')} | |
| `kategori_bertingkat` | `kategori_std > bagian_kanonik > judul_bagian > nama_induk` | {cov('kategori_bertingkat')} | hierarki judul lengkap dari PDF belum tersedia (parser beku hanya menyimpan judul terdekat) |
| `jenis_rawat` | rawat_inap / rawat_jalan / igd | {cov('jenis_rawat')} | {vc('jenis_rawat')}; sumber: {vc('jenis_rawat_sumber')}. "rawat_inap" dari kelas = asumsi tarif per kelas berlaku untuk pasien rawat inap |
| `satuan` | per tindakan / per hari / per jam / … | {cov('satuan')} | {vc('satuan')}; kosong = tidak tertulis di nama/baris/judul |
| `layanan_kunci` | kunci pengelompokan layanan: `nama_norm`, atau `nama_norm | bagian` untuk nama <= 2 kata | {cov('layanan_kunci')} | {T.layanan_kunci.nunique():,} kunci unik (vs {T.nama_norm.nunique():,} nama_norm) |

## Tampilan template (`tarif_template.csv.gz`)
`kategori_harga` (= kategori_bertingkat), `nama_layanan` (= nama_asli), `kelas_kamar` (= kelas), `tarif` (= harga),
`rumah_sakit`, `tahun`, ditambah kolom yang disarankan: `varian`, `jenis_rawat`, `komponen`, `satuan`, `termasuk_bhp`,
`provinsi`, `peraturan`, `status_bpk`, `dokumen_id`, `halaman`, `tarif_id`, `qc_masalah`.
"""
    open(os.path.join(OUT, "KAMUS_DATA_v2.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
