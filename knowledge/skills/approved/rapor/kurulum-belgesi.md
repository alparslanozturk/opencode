# Kurulum belgesi (sunucu kurulumu / teslim)

> Kaynak: saha 2026-12-25, GPU sunucusu kurulum belgesi (Alp: "disk yapısı hakkında hiçbir bilgi yok, bu temel bir bilgi; RAID yok;
> kurulacak paketler daha vurgulu olsun; daha fazla görsel olsun").

## 1. Önce sor (tek mesaj; oturumda cevabı varsa sorma)
1) Hangi sunucular ve envanter dosyası · 2) belgeyi kim okuyacak (kendi ekibimiz mi, başka ekip mi) · 3) sunucu adı ve IP yazılsın mı.

## 2. Ölç → belge → PDF
```bash
B=/root/ai/opencode/knowledge/skills/approved
python3 $B/rapor/kurulum-belgesi.py komut <grup|a,b,> <iş>/hosts.ini          # salt-okunur ansible komutunu basar → onu çalıştır
python3 $B/rapor/kurulum-belgesi.py md isler/cikti/filo/belge --baslik "<başlık>" --ek <iş>/belge-ek.md > isler/cikti/rapor/<ad>-kurulum-<YYYYMMDD>.md
python3 $B/rapor/pdf-rapor.py isler/cikti/rapor/<ad>-kurulum-<YYYYMMDD>.md isler/cikti/rapor/<ad>-kurulum-<YYYYMMDD>.pdf
```
fpdf2 bir venv'deyse son komut `<venv>/bin/python` ile. Belge uzun olduğu için `--tek-sayfa` verme.

Betiğin ürettiği bölümler: Özet · Sunucular · **Disk yapısı ve RAID** (çizim: disk → bölüm → LVM; ayna çiftleri → RAID → `/models`) ·
**Kurulacak paketler** (ne için, hangi depo, kurulu sürüm, eksik olan sunucu, tek `dnf` komutu) · NVIDIA kurulum sırası (akış çizimi) · Durum.
Bu bölümlerdeki değeri **elle değiştirme**; yanlış görünüyorsa sunucuda ölçüp betiğin hatasını kullanıcıya söyle.

## 3. Elle yazılan ek (`belge-ek.md`) — yalnız ölçülemeyen bilgi
`## 6. Kurulum adımları` (playbook sırası ve her birinin sonucu — kaynağı `ansible-playbook` çıktısı), `## 7. Öğrenilenler`, `## 8. Kalan işler`.
- Playbook tablosu: hücreler `TAMAM` / `HATA` / `BEKLİYOR` ile başlar (renklenir). Koşulmamış playbook `BEKLİYOR`'dur, boş bırakma.
- Sıra bir çizimle: ` ```sekil akis ` → `[tamam] 01 ping | [sorun] 05 abonelik | [bekliyor] 09 güncelleme`.
- Komutları ``` bloğuna yaz; Türkçe harfleri düzgün yaz (`Açıklama`, `Aciklama` değil — betik uyarır).

## 4. Teslimden önce çelişki denetimi (saha 2026-12-25'te hepsi yaşandı)
- "TAMAMLANDI" denen sunucunun **bekleyen ya da hatalı** satırı var mı? Varsa tamamlanmamıştır.
- Aynı olgu iki yerde farklı mı? (Fabric Manager paketi bir yerde "NVLSM'i otomatik kurar", başka yerde "kurmaz" deniyordu — paketin
  gerçekte ne istediği: `rpm -qp --requires <dosya>.rpm`.)
- Bölümün başlığındaki sunucular ile tablosundaki sunucular aynı mı? (B300 bölümünde H200 sunucuları vardı.)
- `nvidia-smi -pm 1` "kalıcı" diye yazılmış mı? Yeniden başlatınca kaybolur; kalıcısı `nvidia-persistenced`.
- PDF'i üretince komutları `.md` ile karşılaştır: `--` işaretleri yerinde mi (`pdftotext <pdf> - | grep -- --`).
