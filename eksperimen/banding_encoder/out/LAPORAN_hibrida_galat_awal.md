# Hibrida dan jenis galat (HASIL AWAL, label silver)

Data, pembagian RS, dan sampel kueri sama dengan `LAPORAN_banding_encoder_awal.md`. Bobot hibrida w dipilih di separuh
kalibrasi; angka dari separuh uji.

## Hibrida (w x encoder + (1 - w) x TF-IDF)
| encoder                 |   hit1_bisa_dijawab |   hit5_bisa_dijawab |   ambang |   akurasi_dengan_ambang |   presisi_jawaban |   porsi_dijawab |   tolak_benar_tanpa_padanan |   auroc_skor |
|:------------------------|--------------------:|--------------------:|---------:|------------------------:|------------------:|----------------:|----------------------------:|-------------:|
| hibrida e5small (w=0.8) |                80.5 |                98.9 |   0.9214 |                    78.1 |              71.7 |            72.8 |                        76.8 |        0.814 |
| hibrida e5base (w=0.8)  |                80.3 |                98.1 |   0.9208 |                    78   |              72   |            71.8 |                        78   |        0.817 |
| hibrida sapbert (w=0.3) |                78.1 |                97.6 |   0.8201 |                    75.7 |              69.8 |            70.1 |                        79.3 |        0.793 |

## Siapa benar di mana (separuh uji, kueri bisa-dijawab)
|                     |   e5small |   e5base |   sapbert |
|:--------------------|----------:|---------:|----------:|
| benar di keduanya   |       905 |      889 |       772 |
| hanya tfidf benar   |       229 |      245 |       362 |
| salah di keduanya   |       212 |      205 |       240 |
| hanya e5small benar |       145 |        0 |         0 |
| hanya e5base benar  |         0 |      152 |         0 |
| hanya sapbert benar |         0 |        0 |       117 |

## Jenis galat (jawaban peringkat 1 yang salah)
| metode   |   analit/spesimen satu sisi |   angka berbeda |   ejaan agak mirip |   ejaan sangat mirip |   kata kontras |   kata satu sisi |   makna berbeda |
|:---------|----------------------------:|----------------:|-------------------:|---------------------:|---------------:|-----------------:|----------------:|
| e5base   |                           7 |              18 |                124 |                  168 |             51 |               21 |              61 |
| e5small  |                           7 |              13 |                126 |                  165 |             50 |               21 |              59 |
| sapbert  |                           6 |              36 |                171 |                  162 |             99 |               23 |             105 |
| tfidf    |                           5 |              45 |                  3 |                  192 |             91 |               21 |               0 |

Tafsiran jenis: "beda angka / kata kontras / satu sisi / analit" = memilih layanan yang mirip tetapi berbeda (galat
nyata); "ejaan sangat mirip" (kemiripan huruf >= 0,8) = tebakan hampir sama tulisannya dengan kueri, jadi kemungkinan label
silver (konsep) yang terpecah, bukan galat encoder; "ejaan agak mirip" (0,6-0,8) = sering varian ejaan/OCR, perlu dicek;
"makna berbeda" (< 0,6) = salah pilih layanan lain.

## Contoh (hanya nama dari dokumen pengembangan)
| metode | jenis | kueri | tebakan |
|---|---|---|---|
| e5base | analit/spesimen satu sisi | anti hsv2ig m | anti hsv 2 ig m |
| e5base | angka berbeda | jahit luka 5 10 cm | jahit luka 6 < 10 cm |
| e5base | angka berbeda | reposisi fraktur os maksila le fort | reposisi fraktur os maksila le fort 2 |
| e5base | angka berbeda | per hiv pemeriksaan | pemeriksaan hiv per 1 kali |
| e5base | ejaan agak mirip | ostektomi sederhana | mastektomi simple sederhana |
| e5base | ejaan agak mirip | free t-3 | free t 3 |
| e5base | ejaan agak mirip | psikoterapi dasar < 30 menit | konseling psikoterapi <30 menit |
| e5base | ejaan sangat mirip | pasang gips below knee fraktur | pasang gips below knee |
| e5base | ejaan sangat mirip | pemberian tetes mata salep mata | pemberian salep mata tetes telinga |
| e5base | ejaan sangat mirip | tindakan medik operatif operasi khusus | tindakan medik operatif khusus |
| e5base | kata kontras | miringotomi aspirasi telinga tengah | miringotomi i aspirasi telinga tengah |
| e5base | kata kontras | lrigasi sinus unilateral | lrigasi sinus |
| e5base | kata kontras | gigi tiruan lengkap akrilik rahang atas rahang bawah | gigi tiruan lengkap akrilik rahang |
| e5base | kata satu sisi | pencabutan gigi dengan | pencabutan gigi anak dengan |
| e5base | kata satu sisi | gigi tiruan sebagian lepasan akrilik gigi pertama | gigi tiruan lepas akrilik gigi pertama |
| e5base | kata satu sisi | tarif paket rawat inap | tarif rawat inap |
| e5base | makna berbeda | l spirasi pneumotoraks | a spirasi penumotorak |
| e5base | makna berbeda | ekstirpasi kulit | extirpasi permukaan kulit |
| e5base | makna berbeda | feaces lengkap | faeces lengkap |
| e5small | analit/spesimen satu sisi | free t-3 | free t3 |
| e5small | analit/spesimen satu sisi | anti hsv2ig m | anti hsv 2 ig m |
| e5small | angka berbeda | jahit luka 5 10 cm | jahit luka <5cm |
| e5small | angka berbeda | pengisian saluran. akar tunggal per gigi | pengisian 1 saluran akar gigi |
| e5small | angka berbeda | reposisi fraktur os maksila le fort | reposisi fraktur os maksila le fort 2 |
| e5small | ejaan agak mirip | pasang gips below knee fraktur | pasang gips below knee-fraktur |
| e5small | ejaan agak mirip | electro myografi emg | elektro myografi emg |
| e5small | ejaan agak mirip | tindakan medik operatif operasi khusus | tindakan medik operatik khusus |
| e5small | ejaan sangat mirip | fleksibel telelaringoskopi rigid | rinolaringoskopi fleksibel telelaringoskopi rigid |
| e5small | ejaan sangat mirip | ver thoracolumbal ap lat | vert. thoracolumbal ap lat |
| e5small | ejaan sangat mirip | ct scan whole abdomen kontras | ct-scan whole abdomen kontras |
| e5small | kata kontras | pemeriksaan fungsi ginjal ureum kreatinin | fungsi ginjal ureum creatin |
| e5small | kata kontras | ct scan pemeriksaan extremitas bawah | ct scan extremitas pemeriksaan atas bawah |
| e5small | kata kontras | miringotomi aspirasi telinga tengah | miringotomi i aspirasi telinga tengah |
| e5small | kata satu sisi | pencabutan gigi dengan | pencabutan gigi anak dengan |
| e5small | kata satu sisi | tarif paket rawat inap | tarif rawat inap |
| e5small | kata satu sisi | ultrasonografi kepala bavi | ultrasonografi kepala bayi |
| e5small | makna berbeda | l spirasi pneumotoraks | a spirasi penumotorak |
| e5small | makna berbeda | ekstirpasi kulit | extirpasi permukaan kulit |
| e5small | makna berbeda | gigi tiruan lengkap akrilik rahang atas rahang bawah | gigi tirun penuh-akrilik rahang atas bawah |
| sapbert | angka berbeda | ostektomi sederhana | 2 80 ostektomi sederhana |
| sapbert | angka berbeda | jahit luka 5 10 cm | jahit luka 1-5 cm |
| sapbert | angka berbeda | anti hsv2ig m | anti hsv 1ig m |
| sapbert | ejaan agak mirip | pasang gips below knee fraktur | pasang gips below knee-fraktur |
| sapbert | ejaan agak mirip | free t-3 | free t 3 |
| sapbert | ejaan agak mirip | psikoterapi dasar < 30 menit | konseling psikoterapi <30 menit |
| sapbert | ejaan sangat mirip | pencabutan gigi dengan | pencabutan gigi dengan suntik |
| sapbert | ejaan sangat mirip | pemberian tetes mata salep mata | pemberian obat tetes salep mata |
| sapbert | ejaan sangat mirip | transplantasi | transplantasi element |
| sapbert | kata kontras | amputasi dengan anastesi loka 1 ieri | amputasi 1 stel |
| sapbert | kata kontras | tarif asuhan gizi rawat jalan | tarif tindakan asuhan gizi |
| sapbert | kata kontras | ct scan whole abdomen kontras | ct scan abdomen total kontras |
| sapbert | kata satu sisi | ekstraksi gigi susu dengan penyulit | ekstraksi gigi susu |
| sapbert | kata satu sisi | gigi tiruan sebagian lepasan akrilik gigi pertama | gigi tiruan lepas akrilik gigi pertama |
| sapbert | kata satu sisi | pelvis lat | pelvis lat dewasa |
| sapbert | makna berbeda | pemasangan gudel kali | pemasangan infus kali |
| sapbert | makna berbeda | l spirasi pneumotoraks | a spirasi penumotorak |
| sapbert | makna berbeda | ekstirpasi kulit | extirpasi ctibawah kulit |
| tfidf | angka berbeda | jahit luka 5 10 cm | jahit luka > 10 cm |
| tfidf | angka berbeda | 1 kali pertemuan | pertemuan |
| tfidf | angka berbeda | sendi jari various lesions replacement arthroplasty | 15 sendi jari various lesions replacement arthroplasty |
| tfidf | ejaan agak mirip | jumlah retikulosit | retikulosit |
| tfidf | ejaan agak mirip | laparascopi radikal histerektomi | laparascopy histerektomi |
| tfidf | ejaan sangat mirip | terapi parafin bath | parafin bath |
| tfidf | ejaan sangat mirip | jnsisi abses retroaurikula | insisi abses retroaurikula |
| tfidf | ejaan sangat mirip | electro myografi emg | electro myografi |
| tfidf | kata kontras | pasang gips below knee fraktur | pasang gips below knee non- fraktur |
| tfidf | kata kontras | terapi latihan lain skoliosis osteoporosis koreksi nostur | mri terapi latihan lain skoliosis osteoporosis koreksi postur |
| tfidf | kata kontras | ct scan pemeriksaan extremitas bawah | ct scan extremitas pemeriksaan atas bawah |
| tfidf | kata satu sisi | pencabutan gigi dengan | pencabutan gigi anak dengan |
| tfidf | kata satu sisi | transplantasi | transplantasi sedang ga |
| tfidf | kata satu sisi | ganti kanul trakeostomi | kanul trakeostomi |
