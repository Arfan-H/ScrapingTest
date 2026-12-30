"""Rincian komponen tarif yang tidak tersimpan di dataset (lapisan turunan; dataset v2 dan parser TIDAK diubah).

Kasus: banyak tabel tarif punya kolom komponen, mis. "JASA SARANA | JASA PELAYANAN | JUMLAH". Parser menyimpan hanya
JUMLAH (komponen = total), sehingga di dataset tampak satu harga "Non-kelas" padahal teks baris PDF memuat beberapa
angka (contoh: Metro 15/2021 hlm. 111 "11 Sectio Caesaria 4,050,000 4,050,000 8,100,000").

Aturan (tanpa angka karangan):
- hanya baris komponen = total dengan >= 2 kolom harga;
- angka di teks baris dibaca; rincian DITERIMA hanya bila ada >= 2 angka berurutan tepat sebelum harga total yang
  tersimpan dan jumlahnya PERSIS sama dengan harga total itu (dicoba juga pembacaan longgar untuk sisa OCR seperti
  "4-0,000" atau "1 .500"; pemeriksaan jumlah tetap wajib);
- nama komponen diambil dari judul kolom TABEL terakhir sebelum baris itu (bukan kalimat pasal), urut kiri ke kanan;
  JS = jasa sarana, JP = jasa pelayanan. Judul berlaku sampai ada batas tabel baru (judul bagian "V. TARIF ..." atau
  baris judul ber-TOTAL/JUMLAH yang tak terbaca). Bila jumlah nama komponen tidak sama dengan jumlah angka, halaman tak
  punya teks, atau posisi baris tak pasti, label "komponen 1..k".

Keluaran: pilot/out/komponen_turunan/
- komponen_dari_baris.csv.gz : tarif_id, urutan, label, harga, sumber_label (judul kolom: hlm. N / tidak terbaca)
- ringkasan_per_dokumen.csv  : baris diperiksa, rincian diterima, judul kolom yang terbaca
- LAPORAN.md
Pemakaian: python -I pilot/src/turunkan_komponen.py
"""
import os
import re
import subprocess

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OUT = os.path.join(ROOT, "pilot", "out", "komponen_turunan")
PDF_DIRS = [os.path.join(ROOT, "bpk_v3", "buku_tarif", d) for d in ("teks", "ocr")]

# nama kolom komponen (urut prioritas pola yang lebih panjang dulu); label kanonik
KOLOM = [
    ("jasa sarana", r"jasa\s*sarana|jasasarana|iasa\s*sarana|iasasarana"),
    ("jasa pelayanan", r"jasa\s*pela[yi]a?|jasapela[yi]|iasa\s*pela[yi]"),
    ("jasa pelaksana", r"jasa\s*pelaksana"),
    ("jasa medis", r"jasa\s*medi[sk]|jasa\s*dokter|jasa\s*profesi"),
    ("jasa keperawatan", r"jasa\s*(?:keperawatan|perawat)"),
    ("jasa rumah sakit", r"jasa\s*(?:rumah\s*sakit|rs)\b"),
    ("bahan dan alat (BHP)", r"\bbhp\b|bahan\s*habis|bahan\s*(?:dan|&)\s*alat|alat\s*(?:dan|&)\s*bahan|\bbahan\b"),
    ("akomodasi", r"akomodasi"),
    ("jasa anestesi", r"jasa\s*an[ae]st"),
    ("jasa sarana", r"(?<![a-z])js(?![a-z])"),         # JS = jasa sarana
    ("jasa pelayanan", r"(?<![a-z])jp(?![a-z])"),      # JP = jasa pelayanan
]
JARAK_MAKS = 40         # pengaman: judul kolom tidak dipakai lebih dari 40 halaman sesudahnya
TOTAL = r"\bjumlah\b|\btotal\b|\btarif\b|\bjml\b"


def angka(s, longgar=False):
    """Angka harga dari teks baris; longgar: rapatkan sisa OCR di dalam angka ('4-0,000', '1 .500')."""
    s = str(s)
    if longgar:
        s = re.sub(r"(?<=\d)[\s\-]+(?=[\d.,])|(?<=[.,])\s+(?=\d)", "", s)
    out = []
    for t in re.findall(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?|\d{4,}", s):
        if re.search(r"[.,]\d{3}[.,]\d{2}$", t):     # 8.100.000,00 -> buang sen
            t = t[:-3]
        v = int(re.sub(r"[.,]", "", t))
        if v >= 100:
            out.append(v)
    return out


def rinci(teks, harga):
    """(komponen,) bila angka berurutan tepat sebelum harga total berjumlah persis = harga total."""
    for longgar in (False, True):
        n = angka(teks, longgar)
        for j in range(len(n) - 1, 0, -1):
            if n[j] != harga:
                continue
            for k in range(min(5, j), 1, -1):           # komponen terpanjang dulu
                if sum(n[j - k:j]) == harga and all(x > 0 for x in n[j - k:j]):
                    return n[j - k:j]
    return None


KALIMAT = r"\b(?:meliputi|terdiri|adalah|sebagaimana|dimaksud|merupakan|yang|ditetapkan|berdasarkan|dihitung|penghitungan|termasuk)\b"


def judul_kolom(baris):
    """Label kolom komponen dari baris judul TABEL (bukan kalimat pasal): harus ada kata total/jumlah/tarif, minimal
    dua celah antar-kolom (3+ spasi pada keluaran pdftotext -layout), tanpa kata kalimat dan tanpa nomor ayat '(1)'."""
    b = baris.lower()
    if not re.search(TOTAL, b):
        return None
    if re.search(KALIMAT, b) or re.match(r"\s*\(\d+\)", b) or len(re.findall(r"\S\s{3,}\S", b)) < 2:
        return None
    # "JASA" tanpa nama di kolomnya = judul terpecah dua baris ("JASA | JASA" di atas "SARANA PELAYANAN"): tidak lengkap
    if re.search(r"\bjasa(?=\s{2,}|\s*$|\s+(?:jasa|tarif|jumlah|total|jml|rp|biaya)\b)", b):
        return None
    pos, terpakai = [], []
    for lab, pat in KOLOM:
        for m in re.finditer(pat, b):
            pos.append((m.start(), lab))
            terpakai.append((m.start(), m.end()))
    for m in re.finditer(r"jasa\s+([a-z]{3,})", b):          # kolom "jasa <apa pun>" yang belum dikenal tetap dihitung
        if not any(a <= m.start() < z for a, z in terpakai):
            pos.append((m.start(), "jasa " + m.group(1)))
    if len(pos) < 2:
        return None
    pos.sort()
    labs = []
    for _, lab in pos:              # sinonim (JS dan jasa sarana) dihitung sekali
        if lab not in labs:
            labs.append(lab)
    return labs


def batas_tabel(baris):
    """Awal tabel/bagian baru yang judul kolomnya tidak terbaca: judul bagian ("V. TARIF ...", "B. KEBIDANAN" tidak)
    atau baris berkolom dengan TOTAL/JUMLAH/TARIF. Menghentikan pemakaian judul kolom sebelumnya."""
    b = baris.strip().lower()
    if re.match(r"^(?:[ivx]+|[a-z]|\d+)[.)]\s+(?:tarif|biaya|jasa)\b", b):
        return True
    return bool(re.search(TOTAL, b) and len(re.findall(r"\S\s{3,}\S", baris.lower())) >= 1 and not re.search(KALIMAT, b)
                and not re.search(r"\d{1,3}(?:[.,]\d{3})+", b))


def teks_halaman(pdf):
    try:
        r = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, timeout=300)
        return r.stdout.decode("utf-8", "replace").split("\f")
    except Exception:
        return []


def cari_pdf(nama):
    for d in PDF_DIRS:
        p = os.path.join(d, str(nama))
        if os.path.exists(p):
            return p
    return None


def main():
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "file", "halaman", "baris_mentah", "harga", "komponen", "n_kolom_harga"])
    X = T[(T.komponen == "total") & (T.n_kolom_harga.fillna(1) >= 2)].copy()
    X["rincian"] = [rinci(t, int(h)) for t, h in zip(X.baris_mentah, X.harga)]
    X = X[X.rincian.notna()]
    rows, ring = [], []
    for (dok, f), g in X.groupby(["dokumen_id", "file"]):
        pdf = cari_pdf(f)
        hal = teks_halaman(pdf) if pdf else []
        # judul kolom per halaman: daftar (indeks baris, label)
        # peristiwa per halaman: judul kolom terbaca (label) atau BATAS tabel (judul bagian baru / judul tak terbaca)
        peristiwa = {}
        for i, page in enumerate(hal, start=1):
            for li, line in enumerate(page.splitlines()):
                labs = judul_kolom(line)
                if labs:
                    peristiwa.setdefault(i, []).append((li, labs))
                elif batas_tabel(line):
                    peristiwa.setdefault(i, []).append((li, None))
        awal_hal, cur = {}, None            # keadaan (label, halaman judul) di awal tiap halaman
        for i in range(1, len(hal) + 1):
            awal_hal[i] = cur
            for _, labs in peristiwa.get(i, []):
                cur = (labs, i) if labs else None
        n_label = 0
        for r in g.itertuples():
            k = len(r.rincian)
            labs, sumber = None, "tidak terbaca"
            p = int(r.halaman) if pd.notna(r.halaman) else None
            if p and 1 <= p <= len(hal) and len(hal[p - 1].strip()) >= 50:
                lines = hal[p - 1].splitlines()
                key = re.sub(r"\s+", " ", str(r.baris_mentah))[:25]
                li_row = next((i for i, l in enumerate(lines) if key and key in re.sub(r"\s+", " ", l)), None)
                ev = peristiwa.get(p, [])
                if li_row is not None:
                    sebelum = [x for x in ev if x[0] < li_row]
                    state = ((sebelum[-1][1], p) if sebelum[-1][1] else None) if sebelum else awal_hal.get(p)
                else:
                    state = awal_hal.get(p) if not ev else None      # posisi baris tak diketahui dan ada batas: jangan menebak
                if state and len(state[0]) == k and p - state[1] <= JARAK_MAKS:
                    labs, sumber = state[0], "judul kolom hlm. %d" % state[1]
            if labs:
                n_label += 1
            for u, v in enumerate(r.rincian):
                rows.append((r.tarif_id, u + 1, labs[u] if labs else "komponen %d" % (u + 1), v, sumber))
        ring.append(dict(dokumen_id=dok, baris_rincian=len(g), baris_berlabel=n_label, pdf_ada=bool(pdf),
                         judul_terbaca=sorted({" + ".join(v[1]) for ev in peristiwa.values() for v in ev if v[1]})[:3]))
    R = pd.DataFrame(rows, columns=["tarif_id", "urutan", "label", "harga", "sumber_label"])
    R.to_csv(os.path.join(OUT, "komponen_dari_baris.csv.gz"), index=False)
    S = pd.DataFrame(ring).sort_values("baris_rincian", ascending=False)
    S.to_csv(os.path.join(OUT, "ringkasan_per_dokumen.csv"), index=False)
    nb = R.tarif_id.nunique()
    nl = R[R.sumber_label != "tidak terbaca"].tarif_id.nunique()
    total_kasus = int(((T.komponen == "total") & (T.n_kolom_harga.fillna(1) >= 2)).sum())
    lab = R[R.sumber_label != "tidak terbaca"].groupby("tarif_id").label.agg(" + ".join).value_counts().head(10)
    md = f"""# Rincian komponen tarif dari teks baris PDF (lapisan turunan)

Dataset v2 dan parser tidak diubah. Berkas ini melengkapi baris yang hanya menyimpan harga total, padahal tabelnya
memuat kolom komponen (mis. jasa sarana + jasa pelayanan = jumlah).

- Baris komponen = total dengan >= 2 kolom harga: {total_kasus:,}.
- Rincian diterima (angka komponen berjumlah PERSIS = harga total tersimpan): **{nb:,} baris** di {X.dokumen_id.nunique():,} dokumen.
- Nama komponen terbaca dari judul kolom PDF: {nl:,} baris ({100 * nl / max(nb, 1):.1f}%); sisanya berlabel "komponen 1..k".

Susunan komponen terbanyak (judul kolom terbaca):

{lab.rename_axis('susunan').to_frame('baris').to_markdown()}

Batasan: judul kolom dibaca dari teks PDF dengan pdftotext; halaman hasil OCR ulang bisa tidak punya teks judul
sehingga berlabel "komponen 1..k". Pembulatan ("33.138 363.786 396.924 400.000") tidak dirinci karena jumlahnya tidak
sama persis dengan harga tersimpan.
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
