# GPU sunucularında RAID 10 — /models diski
Yapı, kurulum, kontrol, uyarı ve disk arızası · sürüm 1 · 2026-12-26

> [tamam] **RAID 10 kendisi sağlam.** 3 B300 sunucusunda dizi sağlıklı ölçüldü (2026-12-25). Bir disk bozulursa sunucu ve modeller çalışmaya devam eder.
> [sorun] **Eksik olan: haber.** Aynı 3 sunucuda `/etc/mdadm.conf` yok; bu yüzden disk izleme servisi hiç başlamıyor. Düşen disk fark edilmez. Düzeltme kesintisiz (bölüm 5).
> [not] H200 sunucularında kayıt ve izleme henüz ölçülmedi. Komut bölüm 4'te.

## 1. Yapı
```sekil katman
Diskler: NVMe 1 | NVMe 2 | NVMe 3 | NVMe 4 | … | NVMe N
RAID: [vurgu] md0 // RAID 10, yazılım (mdadm)
LVM: vg_models / lv_models
Dosya sistemi: XFS
Bağlama: [tamam] /models // fstab'da UUID ile
```
Diskler çift çift aynalanır; her çiftteki iki disk aynı veriyi taşır. Kullanılabilir alan toplamın yarısıdır.

| Ölçülen düzen | Üye disk | Yedek disk | Kullanılabilir alan |
|---|---|---|---|
| H200, üretim örneği (2026-11-23) | 8 × 3.5T | yok | 14T |
| H200, test (2026-11-23) | 14 × 1.7T | 2 | 12.2T |

Ayarlar mdadm varsayılanıdır: `near=2`, parça boyu 512K. Başka "hızlandırma" ayarı ölçmeden eklenmez. İşletim sistemi ayrı disktedir. B300'lerin disk düzeni kurulum belgesindedir.

## 2. Hangi arızada ne olur?
```sekil katman
Aynalı çiftler: [tamam] Çift 1 // disk 0 = disk 1 // ikisi de sağlam | [bekliyor] Çift 2 // disk 2 bozuk, disk 3 sağlam // veri disk 3'te duruyor | [tamam] Çift 3 // disk 4 = disk 5 // ikisi de sağlam
```

| Durum | Sonuç |
|---|---|
| Bir disk bozuldu | TAMAM — veri durur, çalışma sürer |
| Farklı çiftlerden iki disk bozuldu | TAMAM — veri durur, hemen değiştirin |
| **Aynı çiftten** iki disk bozuldu | HATA — `/models` verisi gider |
| Yedek disk varsa | TAMAM — dizi kendiliğinden yedeğe kopyalar |

RAID yedekleme değildir: yanlışlıkla silinen dosyayı geri getirmez. Modellerin kaynağı ayrıca saklanmalıdır.

## 3. Kurulum sırası
```sekil akis
Boş diskleri bul | RAID 10 oluştur | [vurgu] mdadm.conf yaz | [vurgu] İzlemeyi aç | LVM + XFS | fstab (UUID) | Bağla | [tamam] Reboot, yeniden bak
```
Kurulum elle değil, playbook ile yapılır: `rhel-depolama/sablon/models-raid10.yaml`. Maviyle işaretli iki adım elle kurulumda atlanmıştı; şablonda ikisi de var.
> [sorun] RAID oluşturma ve biçimlendirme disklerdeki **her şeyi siler**. Disk listesi, işlemden hemen önce aynı sunucuda yeniden kontrol edilir.

## 4. Kontrol (yalnız okur, kesinti yok)
```
cat /proc/mdstat
mdadm --detail /dev/md0
grep ARRAY /etc/mdadm.conf
systemctl is-active mdmonitor
findmnt /models
```

| Bakılan | İyi | Kötü |
|---|---|---|
| `/proc/mdstat` | `[UUUUUUUU]`, hepsi U | `_` var: bir disk düşmüş, **acil** |
| `mdadm --detail` State | `clean` ya da `active` | `degraded` |
| `mdadm.conf` | `ARRAY` satırı var | boş ya da dosya yok |
| `mdmonitor` | `active` | `inactive` |
| `/models` | bağlı | boş çıktı |

`resync` ya da `recovery` görünüyorsa dizi eşitleniyordur. Bitene kadar disk değiştirmeyin.

## 5. Eksik kaydı ve izlemeyi düzeltme
opencode'a yazın: "mdadm-kayit.yaml şablonunu uygula, önce tek sunucuda." Diziye ve veriye dokunmaz, reboot istemez, ikinci kez çalışırsa bir şey değiştirmez. Tek sunucuda elle yapılışı:
```
grep -q '^ARRAY' /etc/mdadm.conf 2>/dev/null || mdadm --detail --scan >> /etc/mdadm.conf
systemctl enable --now mdmonitor
systemctl is-active mdmonitor
```
> [not] İzleme servisi olayı **sistem günlüğüne** yazar (`journalctl -u mdmonitor`), kendiliğinden kimseye mesaj göndermez. Haber gelmesi için izleme sistemine şu iki uyarı eklenmelidir.

Node Exporter RAID bilgisini varsayılan olarak toplar. Prometheus uyarı kuralları:
```
# bir disk düştü
node_md_disks{state="failed"} > 0
# dizi eksik diskle çalışıyor (15 dakikadır)
node_md_disks_required - ignoring(state) node_md_disks{state="active"} > 0
```

## 6. Disk bozulursa
```sekil akis
Dizi ve diski belirle | Seri numarasını yaz | Diziden çıkar | Fiziksel değiştir | Diziye ekle | [tamam] Eşitlemeyi izle
```
- Hangi disk: `mdadm --detail /dev/md0` tablosunda `faulty` ya da `removed` satırı.
- Seri numarası: `nvme list`. Disk adı reboot sonrası değişebilir, **seri numarasıyla** eşleştirin.
- Diskin sağlığı: `nvme smart-log /dev/nvmeX`
```
mdadm /dev/md0 --fail /dev/nvmeXn1 --remove /dev/nvmeXn1
# disk fiziksel olarak değiştirilir, yeni adı lsblk ile doğrulanır
mdadm /dev/md0 --add /dev/nvmeYn1
cat /proc/mdstat
```
> [sorun] Çıkarmadan önce iki kez bakın: yanlışlıkla sağlam eşini çıkarmak o çiftin verisini kaybettirir. Bu komutlar sahada denenmedi; ilk kullanımda donanım ekibiyle birlikte yapın.

## 7. Takip tablosu
| Sunucu grubu | Dizi | `mdadm.conf` | İzleme | Uyarı kuralı |
|---|---|---|---|---|
| B300 (3 sunucu) | TAMAM | EKSİK | EKSİK | ÖLÇÜLMEDİ |
| H200 | ÖLÇÜLMEDİ | ÖLÇÜLMEDİ | ÖLÇÜLMEDİ | ÖLÇÜLMEDİ |

## 8. Kaynaklar
- Dizi sağlığı ve eksik kayıt: saha ölçümü 2026-12-25 · disk düzenleri: saha ölçümü 2026-11-23
- İzleme servisi dosya yoksa başlamaz: mdadm 4.2 (RHEL 9.4) ve 4.4 (RHEL 9.9) paketindeki `mdmonitor.service`; RHEL 9 uyumlu kapta denendi, 2026-12-26
- `near` düzeni ve disk komutları: `man md`, `man mdadm` · Uyarı kuralları: Prometheus node_exporter projesi, node-mixin
