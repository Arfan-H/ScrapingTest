# Hibrida dan jenis galat (HASIL AWAL, label silver)

Data, pembagian RS, dan sampel kueri sama dengan `LAPORAN_banding_encoder_awal.md`. Bobot hibrida w dipilih di separuh
kalibrasi; angka dari separuh uji.

## Hibrida (w x encoder + (1 - w) x TF-IDF)
| encoder                 |   hit1_bisa_dijawab |   hit5_bisa_dijawab |   ambang |   akurasi_dengan_ambang |   presisi_jawaban |   porsi_dijawab |   tolak_benar_tanpa_padanan |   auroc_skor |
|:------------------------|--------------------:|--------------------:|---------:|------------------------:|------------------:|----------------:|----------------------------:|-------------:|
| hibrida e5small (w=0.8) |                80.5 |                98.9 |   0.9214 |                    78.1 |              71.7 |            72.8 |                        76.8 |        0.814 |

## Siapa benar di mana (separuh uji, kueri bisa-dijawab)
|                     |   e5small |
|:--------------------|----------:|
| benar di keduanya   |       905 |
| hanya tfidf benar   |       229 |
| salah di keduanya   |       212 |
| hanya e5small benar |       145 |

## Jenis galat (jawaban peringkat 1 yang salah)
| metode   |   analit/spesimen satu sisi |   angka berbeda |   ejaan sangat mirip |   kata kontras |   kata satu sisi |   makna berbeda |
|:---------|----------------------------:|----------------:|---------------------:|---------------:|-----------------:|----------------:|
| e5small  |                           7 |              13 |                  165 |             50 |               21 |             185 |
| tfidf    |                           5 |              45 |                  190 |             93 |               21 |               3 |

Tafsiran jenis: "beda angka / kata kontras / satu sisi / analit" = memilih layanan yang mirip tetapi berbeda (galat
nyata); "ejaan sangat mirip" = tebakan hampir sama tulisannya dengan kueri, jadi kemungkinan label silver (konsep)
yang terpecah, bukan galat encoder; "makna berbeda" = salah pilih layanan lain.

## Contoh (hanya nama dari dokumen pengembangan)
| metode | jenis | kueri | tebakan |
|---|---|---|---|
| e5small | analit/spesimen satu sisi | free t-3 | free t3 |
| e5small | analit/spesimen satu sisi | anti hsv2ig m | anti hsv 2 ig m |
| e5small | angka berbeda | jahit luka 5 10 cm | jahit luka <5cm |
| e5small | angka berbeda | pengisian saluran. akar tunggal per gigi | pengisian 1 saluran akar gigi |
| e5small | angka berbeda | reposisi fraktur os maksila le fort | reposisi fraktur os maksila le fort 2 |
| e5small | ejaan sangat mirip | fleksibel telelaringoskopi rigid | rinolaringoskopi fleksibel telelaringoskopi rigid |
| e5small | ejaan sangat mirip | ver thoracolumbal ap lat | vert. thoracolumbal ap lat |
| e5small | ejaan sangat mirip | ct scan whole abdomen kontras | ct-scan whole abdomen kontras |
| e5small | kata kontras | pemeriksaan fungsi ginjal ureum kreatinin | fungsi ginjal ureum creatin |
| e5small | kata kontras | ct scan pemeriksaan extremitas bawah | ct scan extremitas pemeriksaan atas bawah |
| e5small | kata kontras | miringotomi aspirasi telinga tengah | miringotomi i aspirasi telinga tengah |
| e5small | kata satu sisi | pencabutan gigi dengan | pencabutan gigi anak dengan |
| e5small | kata satu sisi | tarif paket rawat inap | tarif rawat inap |
| e5small | kata satu sisi | ultrasonografi kepala bavi | ultrasonografi kepala bayi |
| e5small | makna berbeda | pasang gips below knee fraktur | pasang gips below knee-fraktur |
| e5small | makna berbeda | l spirasi pneumotoraks | a spirasi penumotorak |
| e5small | makna berbeda | electro myografi emg | elektro myografi emg |
| tfidf | angka berbeda | jahit luka 5 10 cm | jahit luka > 10 cm |
| tfidf | angka berbeda | 1 kali pertemuan | pertemuan |
| tfidf | angka berbeda | sendi jari various lesions replacement arthroplasty | 15 sendi jari various lesions replacement arthroplasty |
| tfidf | ejaan sangat mirip | terapi parafin bath | parafin bath |
| tfidf | ejaan sangat mirip | jnsisi abses retroaurikula | insisi abses retroaurikula |
| tfidf | ejaan sangat mirip | electro myografi emg | electro myografi |
| tfidf | kata kontras | pasang gips below knee fraktur | pasang gips below knee non- fraktur |
| tfidf | kata kontras | terapi latihan lain skoliosis osteoporosis koreksi nostur | mri terapi latihan lain skoliosis osteoporosis koreksi postur |
| tfidf | kata kontras | v.lumbosacral ap lateral | v.lumbosacral ap lat |
| tfidf | kata satu sisi | pencabutan gigi dengan | pencabutan gigi anak dengan |
| tfidf | kata satu sisi | transplantasi | transplantasi sedang ga |
| tfidf | kata satu sisi | ganti kanul trakeostomi | kanul trakeostomi |
| tfidf | makna berbeda | jumlah retikulosit | retikulosit |
| tfidf | makna berbeda | laparascopi radikal histerektomi | laparascopy histerektomi |
