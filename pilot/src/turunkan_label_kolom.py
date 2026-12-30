"""Label kolom harga yang tidak terbaca parser -- lapisan turunan (dataset v2 dan parser TIDAK diubah).

Kasus: bila satu baris punya beberapa kolom harga tetapi judul kolomnya tidak terbaca, parser menyimpan tiap angka
dengan label posisi: "kolom 1/2 (judul tak terbaca)", "kolom 2/2 ...", atau "kolom k/n (kelas tak terbaca)".
Pengecekan ke PDF (dokumen pengembangan) menunjukkan isinya bermacam-macam:
- kolom kelas yang judulnya terbaca jelas tetapi terlewat (Demak 9/2009 hlm. 34: "KELAS II | KELAS III");
- komponen + total dengan komponen lain 0 atau "-" (Kalimantan Barat 27/2025: "0 | 60.000 | 60.000");
- kolom kelas dengan judul rusak OCR.

Aturan (tanpa angka karangan):
1. Judul tabel dicari dari baris itu ke atas: di halaman yang sama, lalu paling jauh 3 halaman sebelumnya.
   - Pencarian berhenti bila melewati judul bagian baru ("Y. ASUHAN KEPERAWATAN"), karena itu tabel lain.
   - Baris judul = baris tanpa harga yang punya segmen berlabel. Labelnya: kelas (pengenal kelas parser, ditambah unit
     perawatan seperti Intensif/IGD/ICU), komponen (jasa sarana/pelayanan/BHP/kamar/makan/...), varian
     (cito/elektif/reguler/non eksekutif/...), atau total (jumlah/tarif/total).
   - Bukan baris judul: baris item ("1. Hematologi"), baris nomor kolom ("1 2 3 4 5"), kalimat, dan segmen panjang.
     Angka atau romawi tunggal ("3", "II") hanya dianggap kelas bila ada kata kelas atau >= 2 romawi berjajar.
   - Baris judul yang bertumpuk digabung per posisi kolom. Judul induk yang membentang di atas beberapa kolom
     ("TARIF (Rp.)") tidak ikut digabung.
2. Tiap angka di baris dipasangkan ke kolom judul terdekat menurut posisi karakter keluaran pdftotext -layout.
   - Kolom terdekat itu harus berlabel. Bila angka lebih dekat ke kolom tak berlabel, pemasangan gagal.
   - 0 atau "-" (di luar nama layanan) juga harus jatuh di kolomnya sendiri.
   - Pemasangan menurut urutan hanya bila semua angka di baris pas jumlahnya dengan kolom berlabel, tanpa kolom tak
     berlabel di antaranya.
3. Pemeriksaan:
   - label harus berbeda-beda;
   - urutan harga kelas tidak boleh turun dari III ke VIP (pemeriksaan kelas milik parser);
   - komponen tidak boleh lebih besar dari total;
   - tidak boleh campuran kelas + total atau varian + lainnya;
   - judul yang menyebut lebih banyak komponen daripada kolom komponen yang terbaca dianggap tak lengkap;
   - harga kembar [komponen, komponen] ditolak bila judul punya kolom total.
   - Pola pembulatan ("JS | JP | draft tarif | pembulatan" dengan a + b = jumlah): tarifnya kolom terakhir.
4. Tanpa judul: dua harga kembar yang didahului 0 atau "-" berarti komponen + total dengan komponen lain kosong.
   Tarifnya satu (= total).
5. Selain itu label tetap "tak terbaca" (tidak ditebak).

Keluaran: pilot/out/label_kolom_turunan/
- label_kolom.csv.gz : tarif_id, label_asli, jenis (kelas/komponen/total/varian), label, sumber, catatan
- LAPORAN.md
Pemakaian: python -I pilot/src/turunkan_label_kolom.py
"""
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
import to_standard as P  # noqa: E402  parser beku: hanya fungsi pembaca judul kelasnya yang dipakai
from turunkan_komponen import KALIMAT, KOLOM, TOTAL, cari_pdf, teks_halaman  # noqa: E402

OUT = os.path.join(ROOT, "pilot", "out", "label_kolom_turunan")
RX_LABEL = re.compile(r"^kolom (\d+)/(\d+) \((?:judul|kelas) tak terbaca\)$")
HARGA = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?|\d{4,})(?![\d])")
KOSONG = re.compile(r"(?<!\S)(?:0|-|–|—)(?!\S)")
VARIAN = re.compile(r"\b((?:non[\s-]*)?(?:cito|cyto|biasa|elektif|reguler|regular|eksekutif|umum|bpjs|jkn|asuransi|pagi|"
                    r"sore|malam|luar jam(?: kerja)?|jam kerja|dinas|swasta))\b", re.I)
# judul bagian/tabel baru: "Y. ASUHAN KEPERAWATAN", "C. Tarif Rawat Inap per Hari", "A.1.1.2.3 Visite ..."
JUDUL_BAGIAN = re.compile(r"^\s*(?:[A-Za-z]{1,2}|[IVX]{1,4})(?:\.\d{1,2})*\.?\s+[A-Za-z!][^\d]{5,}$")
BARE = re.compile(r"(?i)\s*(?:iii|ii|i|ill|iv|1|2|3)\s*")
BARE_ROMAWI = re.compile(r"(?i)\s*(?:iii|ii|i|ill|iv)\s*")
BARIS_ITEM = re.compile(r"^\s*(?:(?:\d{1,3}|[A-Za-z]{1,2})[.)]\s+\S|\d{1,3}\s+[A-Za-z])")     # "1. Hematologi", "a. Jasa"
MAKS_MUNDUR = 3


def nilai(t):
    t = re.sub(r"[.,]\d{2}$", "", t) if re.search(r"[.,]\d{3}[.,]\d{2}$", t) else t
    return int(re.sub(r"[.,]", "", t))


def segmen(line):
    return [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"\S+(?: \S+)*", line)]


def ocr(t):
    t = re.sub(r"\bK[I1l]S\b", "Kls", t)
    t = re.sub(r"(?i)\blntensif", "Intensif", t)
    t = re.sub(r"(?i)\bVVlP\b", "VVIP", t)
    return re.sub(r"(?i)\bVlP\b", "VIP", t)


def label_kolom(teks, baris=(), bare=False):
    """(jenis, label) untuk teks satu kolom judul; baris = teks per baris kolom itu (untuk judul bertumpuk).
    bare=False: angka/romawi tunggal ("3", "II") tidak dianggap kelas (bisa nomor urut)."""
    if not bare and BARE.fullmatch(teks):
        return None
    for t in [teks, *baris, *(("Kelas " + b for b in baris) if bare else ())]:
        t = ocr(t)
        c = P.col_label(t)
        if not c:
            hc = P.header_classes(t)
            c = hc[0] if len(hc) == 1 else None
        if c:
            return "kelas", c
    lo = ocr(teks).lower()
    m = re.search(r"\b(intensif(?:\s+dan\s+igd)?|icu|iccu|hcu|nicu|picu|igd|ugd|isolasi|perinatologi)\b", lo)
    if m and not re.search(r"jasa|tarif|jumlah|total", lo):
        return "kelas", m.group(1).upper() if len(m.group(1)) <= 5 else m.group(1).capitalize()
    for lab, pat in KOLOM:
        if re.search(pat, lo):
            return "komponen", lab
    m = VARIAN.search(lo)            # varian sebelum kata total: "Tarif Poli / Eksekutif" = kolom varian
    if m:
        return "varian", " ".join(w.capitalize() for w in re.sub(r"[\s-]+", " ", m.group(1)).split())
    if re.search(r"\b(?:ruangan|kamar)\b", lo):
        return "komponen", "kamar"
    if re.search(r"\bmakan\b", lo):
        return "komponen", "makan"
    if re.search(TOTAL, lo):
        return "total", "total"
    return None


def bukan_judul(line):
    """Baris yang tidak mungkin bagian judul kolom: berharga, persen, kalimat, judul bagian, baris item ("1. ..."),
    baris nomor kolom ("1 2 3 4 5"), atau segmen panjang."""
    seg = segmen(line)
    if seg and all(re.fullmatch(r"\d{1,2}", t) for _, _, t in seg):
        return True
    return (not line.strip() or bool(HARGA.search(line)) or "%" in line or bool(re.search(KALIMAT, line.lower()))
            or bool(BARIS_ITEM.match(line))
            or bool(JUDUL_BAGIAN.match(line) and len(seg) == 1)
            or any(len(t) > 32 or len(t.split()) > 5 for _, _, t in seg))


def baris_judul(line):
    """True bila baris ini bisa jadi bagian judul tabel: ada segmen berlabel (angka/romawi tunggal hanya dihitung
    bila ada >= 2 di baris itu, mis. "II   III")."""
    if bukan_judul(line):
        return False
    seg = segmen(line)
    bare = sum(bool(BARE_ROMAWI.fullmatch(t)) for _, _, t in seg) >= 2
    return any(label_kolom(t, bare=bare) for _, _, t in seg)


def kolom_judul(lines, semua=False):
    """Gabung baris-baris judul per posisi kolom -> [(pusat, (jenis, label))], urut kiri ke kanan.
    semua=True: klaster tanpa label ikut dikembalikan dengan label None."""
    seg = [(a, b, t, i) for i, ln in enumerate(lines) for a, b, t in segmen(ln)]
    bentang = {x for x in seg if sum(1 for y in seg if y[3] != x[3] and y[0] < x[1] and y[1] > x[0]) >= 2
               and not any(y[3] == x[3] and y != x for y in seg if y[0] < x[1] + 3 and y[1] > x[0] - 3)}
    seg = [x for x in seg if x not in bentang]
    klaster = []
    for a, b, t, i in sorted(seg, key=lambda x: (x[3], x[0])):
        for k in klaster:
            if a < k["b"] + 1 and b > k["a"] - 1:
                k["a"], k["b"] = min(k["a"], a), max(k["b"], b)
                k["t"].append((i, t))
                break
        else:
            klaster.append(dict(a=a, b=b, t=[(i, t)]))
    out = []
    bare = sum(all(BARE_ROMAWI.fullmatch(t) for _, t in k["t"]) for k in klaster) >= 2
    for k in sorted(klaster, key=lambda k: k["a"]):
        bag = [t for _, t in sorted(k["t"])]
        lab = label_kolom(" ".join(bag), bag, bare=bare or any(re.search(r"(?i)\bk(?:e)?l(?:a)?s", t) for t in bag))
        if lab or semua:
            out.append(((k["a"] + k["b"]) / 2, lab))
    return out


def cari_judul(hal, p, li):
    """Blok judul tabel untuk baris li di halaman p: (halaman, [baris judul]) atau None."""
    for q in range(p, max(0, p - MAKS_MUNDUR - 1), -1):
        lines = hal[q - 1].splitlines() if 1 <= q <= len(hal) else []
        mulai = li - 1 if q == p else len(lines) - 1
        for i in range(mulai, -1, -1):
            if JUDUL_BAGIAN.match(lines[i]) and len(segmen(lines[i])) == 1 and not HARGA.search(lines[i]):
                return None
            if baris_judul(lines[i]):
                a = i
                while a - 1 >= 0 and i - (a - 1) <= 3 and (not lines[a - 1].strip() or not bukan_judul(lines[a - 1])):
                    a -= 1
                b = i
                while (b + 1 < len(lines) and b + 1 - i <= 2 and (b + 1 < li or q != p)
                       and (not lines[b + 1].strip() or not bukan_judul(lines[b + 1]))):
                    b += 1
                return q, [ln for ln in lines[a:b + 1]]
    return None


def pasangkan(row, harga, kol):
    """Label untuk tiap harga tersimpan. kol = semua klaster judul (berlabel atau tidak). None bila ragu.
    - posisi: tiap angka dipasangkan ke klaster judul terdekat; klaster itu harus berlabel, berbeda-beda, urut.
    - urutan: hanya bila SEMUA token harga di baris (termasuk 0/-) = harga tersimpan (+ kolom kosong), jumlahnya sama
      dengan jumlah kolom berlabel di wilayah harga, dan tidak ada klaster tak berlabel di antara kolom harga."""
    huruf = max((m.end() for m in re.finditer(r"[A-Za-z]", row)), default=0)     # 0/- di dalam nama bukan kolom
    tok = sorted([(m.start(), m.end(), nilai(m.group(0))) for m in HARGA.finditer(row)]
                 + [(m.start(), m.end(), 0) for m in KOSONG.finditer(row) if m.start() >= huruf])
    vals = [v for _, _, v in tok if v]
    j = next((s for s in range(len(vals) - len(harga) + 1) if vals[s:s + len(harga)] == harga), None)
    if j is None or not kol:
        return None, None
    harga_tok = [t for t in tok if t[2]][j:j + len(harga)]
    awal = min(t[0] for t in tok)
    kol = [k for k in kol if k[0] >= awal - 8]               # kolom nama/uraian di kiri angka bukan kolom harga
    if not any(lab for _, lab in kol):
        return None, None
    xs = [c for c, _ in kol]
    gap = min((b - a for a, b in zip(xs, xs[1:])), default=40)
    tol = max(5.0, 0.5 * gap)
    pick = []
    for a, b, _ in harga_tok:
        c = (a + b) / 2
        k = min(range(len(kol)), key=lambda i: abs(xs[i] - c))
        pick.append(k if abs(xs[k] - c) <= tol and kol[k][1] else None)
    lab_kol = [lab for _, lab in kol if lab]
    info = dict(n_kol=len(lab_kol), n_tok=len(tok), kosong=any(not t[2] for t in tok),
                n_komp=sum(1 for lab in lab_kol if lab[0] == "komponen"), ada_total=any(lab[0] == "total" for lab in lab_kol),
                cara="posisi")
    # 0/- juga harus jatuh di kolomnya sendiri (tidak bertumpuk dengan kolom angka)
    kos = []
    for a, b, v in tok:
        if not v:
            c = (a + b) / 2
            kos.append(min(range(len(kol)), key=lambda i: abs(xs[i] - c)))
    if None not in pick and len(set(pick)) == len(pick) and pick == sorted(pick) and not set(kos) & set(pick):
        return [kol[k][1] for k in pick], ("posisi", info)
    tak_berlabel_di_tengah = any(not lab for _, lab in kol[[i for i, (_, l) in enumerate(kol) if l][0]:])
    if vals == harga and len(tok) == len(lab_kol) and not tak_berlabel_di_tengah:
        idx = [i for i, t in enumerate(tok) if t[2]]
        info["cara"] = "urutan"
        return [lab_kol[i] for i in idx], ("urutan", info)
    return None, None


KATA_KOMPONEN = {"sarana": r"sarana|\bjs\b", "pelayanan": r"(?<!jenis )(?<!jenis  )(?<!nama )pela[yi]a?|\bjp\b",
                 "medis": r"\bmedi[sk]\b|dokter", "bhp": r"\bbhp\b|\bbahan\b", "keperawatan": r"keperawatan|perawat\b",
                 "pelaksana": r"pelaksana", "akomodasi": r"akomodasi", "anestesi": r"an[ae]st", "rs": r"rumah\s*sakit"}


def komponen_di(teks):
    """Kata komponen yang muncul di blok judul (termasuk judul bertumpuk "JASA" di atas "PELAYANAN")."""
    lo = re.sub(r"\s+", " ", teks.lower())
    return {k for k, pat in KATA_KOMPONEN.items() if re.search(pat, lo)}


def periksa(labs, harga, info, blok=""):
    if len({lab for _, lab in labs}) != len(labs):
        return False
    # judul tak lengkap: kata komponen di judul lebih banyak dari kolom komponen yang terbaca
    if len(komponen_di(blok)) > info["n_komp"] and any(j == "komponen" for j, _ in labs):
        return False
    # harga kembar: kolom kosong harus terlihat (0/- mengisi semua kolom lain) atau judul memang hanya dua kolom harga
    if len(harga) == 2 and harga[0] == harga[1]:
        jj = [j for j, _ in labs]
        if info["cara"] == "urutan" and not ((info["kosong"] and info["n_tok"] == info["n_kol"]) or info["n_kol"] == 2):
            return False
        if jj == ["komponen", "komponen"] and info["ada_total"]:      # total ada di judul tapi tidak di baris: ragu
            return False
    jen = [j for j, _ in labs]
    if all(j == "kelas" for j in jen) and P.class_order_odd([(lab, h) for (_, lab), h in zip(labs, harga)]):
        return False
    tot = [h for (j, _), h in zip(labs, harga) if j == "total"]
    if tot and any(h > max(tot) for (j, _), h in zip(labs, harga) if j == "komponen"):
        return False
    if "total" in jen and "kelas" in jen:
        return False
    if "varian" in jen and set(jen) != {"varian"}:        # varian hanya sah bila semua kolomnya varian
        return False
    return True


def main():
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "file", "halaman", "baris_mentah", "kelas", "harga"])
    m = T.kelas.astype(str).str.extract(RX_LABEL)
    X = T[m[0].notna()].copy()
    X["k"], X["n"] = m.loc[X.index, 0].astype(int), m.loc[X.index, 1].astype(int)
    X["no"] = X.tarif_id.str.rsplit("-", n=1).str[-1].astype(int)
    X["grup"] = X.dokumen_id + "#" + (X.no - X.k + 1).astype(str)          # satu baris PDF = k 1..n berurutan
    rows, stat = [], dict(grup=0, judul=0, kembar_kosong=0, tak=0, ditolak=0, tanpa_teks=0, baris_tak_ketemu=0,
                          judul_tak_ketemu=0, tak_terpasang=0)
    for (dok, f), G in X.groupby(["dokumen_id", "file"]):
        pdf = cari_pdf(f)
        hal = teks_halaman(pdf) if pdf else []
        for gid, g in G.sort_values("k").groupby("grup"):
            stat["grup"] += 1
            harga = [int(h) for h in g.harga]
            r0 = g.iloc[0]
            p = int(r0.halaman) if pd.notna(r0.halaman) else 0
            labs, sumber, catatan = None, None, ""
            jd_teks, jd_blok, jd_hal = "", [], None
            if 1 <= p <= len(hal) and len(hal[p - 1].strip()) >= 50:
                lines = hal[p - 1].splitlines()
                key = re.sub(r"\s+", " ", str(r0.baris_mentah))[:20]
                li = next((i for i, ln in enumerate(lines) if key and key in re.sub(r"\s+", " ", ln)), None)
                if li is None:
                    stat["baris_tak_ketemu"] += 1
                else:
                    jd = cari_judul(hal, p, li)
                    if jd:
                        jd_hal, jd_blok, jd_teks = jd[0], jd[1], " ".join(jd[1])
                    if not jd:
                        stat["judul_tak_ketemu"] += 1
                    else:
                        kol = kolom_judul(jd[1], semua=True)
                        labs, cara = pasangkan(lines[li], harga, kol)
                        if not labs:
                            stat["tak_terpasang"] += 1
                        if labs and periksa(labs, harga, cara[1], " ".join(jd[1])):
                            sumber = f"judul kolom hlm. {jd[0]} ({cara[0]})"
                        elif labs:
                            stat["ditolak"] += 1
                            labs = None
            else:
                stat["tanpa_teks"] += 1
            if (labs is None and len(harga) == 4 and harga[0] + harga[1] == harga[2] and harga[3] >= harga[2]
                    and jd_teks and re.search(r"bulat", jd_teks.lower())):
                kk = [lab for j, lab in (kolom_judul(jd_blok, semua=False) or []) if j == "komponen"][:2]
                kk = kk if len(kk) == 2 else ["komponen 1", "komponen 2"]
                labs = [("komponen", kk[0]), ("komponen", kk[1]), ("komponen", "jumlah sebelum pembulatan"),
                        ("total", "total (dibulatkan)")]
                sumber = f"judul kolom hlm. {jd_hal} (pola pembulatan: a + b = jumlah, tarif dibulatkan)"
            kosong = bool(re.search(r"(?:^|\s)(?:0|-|–|—)\s+[\d.,]+\s+[\d.,]+\s*$", str(r0.baris_mentah)))
            if labs is None and len(harga) == 2 and harga[0] == harga[1] and kosong:
                labs = [("komponen", "komponen"), ("total", "total")]
                sumber, catatan = "harga kembar dengan 0/- di depannya", "komponen lain 0: tarifnya satu (= total)"
                stat["kembar_kosong"] += 1
            elif labs is not None:
                stat["judul"] += 1
                if [j for j, _ in labs] == ["komponen", "komponen"]:
                    catatan = "dua komponen; totalnya tidak tercatat di baris ini (jumlah " + f"{sum(harga):,}".replace(",", ".") + ")"
            else:
                stat["tak"] += 1
                if len(harga) == 2 and harga[0] == harga[1]:
                    catatan = "harga kembar: kemungkinan komponen = total atau dua komponen sama; cek PDF"
            for (r, (jen, lab)) in zip(g.itertuples(), labs or [(None, None)] * len(g)):
                rows.append(dict(tarif_id=r.tarif_id, dokumen_id=dok, label_asli=r.kelas, jenis=jen, label=lab,
                                 sumber=sumber, catatan=catatan or None))
    L = pd.DataFrame(rows)
    L.to_csv(os.path.join(OUT, "label_kolom.csv.gz"), index=False)
    ok = L[L.jenis.notna()]
    jen = ok.drop_duplicates("tarif_id").jenis.value_counts().to_dict()
    top = (ok.assign(s=ok.label).groupby(["jenis", "s"]).size().reset_index(name="baris")
           .sort_values("baris", ascending=False).head(15))
    md = f"""# Label kolom harga yang tak terbaca parser (lapisan turunan)

Dataset v2 dan parser tidak diubah. Berkas ini memberi arti pada baris berlabel "kolom k/n (judul/kelas tak
terbaca)".

- Baris berlabel posisi: {len(L):,} ({stat['grup']:,} baris PDF) di {L.dokumen_id.nunique()} dokumen.
- Terbaca dari judul kolom tabel di PDF: {stat['judul']:,} baris PDF.
- Harga kembar didahului 0/- (komponen + total, tarifnya satu): {stat['kembar_kosong']:,} baris PDF.
- Tetap tak terbaca: {stat['tak']:,} baris PDF. Rinciannya:
  - {stat['ditolak']:,} ditolak pemeriksaan (label ganda, urutan kelas terbalik, atau komponen > total);
  - {stat['tanpa_teks']:,} halamannya tanpa teks;
  - {stat['baris_tak_ketemu']:,} barisnya tidak ditemukan di teks halaman (teks OCR berbeda dari teks parser);
  - {stat['judul_tak_ketemu']:,} judul kolomnya tidak ditemukan (paling jauh {MAKS_MUNDUR} halaman ke belakang, berhenti di
    judul bagian baru);
  - {stat['tak_terpasang']:,} angkanya tidak bisa dipasangkan ke kolom judul dengan yakin.
- Hasil per jenis (baris dataset): {jen}.

Label terbanyak:

{top.rename(columns=dict(s='label')).to_markdown(index=False)}

Aturan: lihat docstring `pilot/src/turunkan_label_kolom.py`. Penjelajah memakai label ini untuk kolom Kelas dan
Komponen, dengan catatan asalnya.
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
