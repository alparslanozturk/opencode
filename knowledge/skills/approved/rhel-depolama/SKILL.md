---
name: rhel-depolama
description: Disk/depolama işlerinin hepsinde kullan. "raid", "/models", "mdadm", "degraded", "nvme", "disk dol", "no space", "inode", "lvm", "disk ekle", "lvextend", "büyüt", "fstab", "partition" isteklerinde tetiklenir. Değişiklikten önce **B.
---

> **"/models RAID'i reboot'ta kalıcı mı, `mdadm.conf` yok" → hazır cevap:** `sablon/mdadm-kayit.yaml` (`uygula.sh`;
> §8b): kaydı yazar **ve disk izlemeyi (`mdmonitor`) açar** — dosya yoksa izleme hiç başlamaz. Kesinti ve reboot yok. **`dracut` önerme** — "sonraki reboot'ta initramfs'i de güncelle" de deme: `/models` kök disk değil,
> dizi açılışta diskteki bilgiden toplanır (§8b). Model bunu üç karnede de ekledi (saha 2026-12-25).

Bu beceri iki bölüm: **A. Teşhis** (salt-okunur) ve **B. Disk ekleme / büyütme** (değişiklik — kurallarıyla).

## 0. Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Amaç/belirti:** disk dolu mu (hangi hata metni, hangi uygulama yazamıyor) → A; yoksa planlı büyütme / yeni disk mi → B.
2. **Kapsam:** hangi sunucu(lar), hangi bağlama noktası (`/`, `/var`, `/data` …).
3. **Zaman:** ne zamandan beri; öncesinde değişiklik (güncelleme, yeni uygulama, log seviyesi) oldu mu.
4. **Büyütme varsa:** sanallaştırma tarafında disk eklendi mi / mevcut disk mi büyütüldü, kaç GB; hedef `/` mı ayrı veri dizini mi.
5. **Yer açmak gerekirse:** neye dokunulmaz (uygulama verisi, saklanması zorunlu log) — neyi sileceğine kullanıcı karar verir (§6b).

Ölçülebileni sorma: doluluk, inode, en büyük dizinler, silinmiş-açık dosya, disk/LVM düzeni — A §1–§3 ve `disk-durum.py` toplar.
Cevap beklerken yalnız okuma yap; "plan" istendiyse plan ver, uygulama (B §3) ayrı onay.

## A. Teşhis

Disk dolması bir numaralı olaydır ve iki tuzağı vardır: inode ayrı dolar,
silinen dosya yer açmayabilir.

### 1. Genel tablo

```bash
df -h                # blok kullanımı
df -i                # inode kullanımı — AYRI DOLAR
```

`df -h` %40 gösterirken `df -i` %100 olabilir. O durumda "disk dolu" hatası
alırsın ama yer vardır; sorun dosya *sayısı*dır. Genelde küçük dosya üreten
bir dizin (oturum dosyaları, mail kuyruğu, cache) suçludur.

### 2. Yeri kim yiyor

```bash
du -xh --max-depth=1 / 2>/dev/null | sort -rh | head -15
du -xh --max-depth=1 /var 2>/dev/null | sort -rh | head -15
```

`-x` şart: dosya sistemi sınırında dursun, yoksa NFS ve bind mount'lara dalıp
saatlerce sürer ve yanlış sayı verir.

En sık suçlular: `/var/log`, `/var/lib/docker`, `/var/lib/containers`,
`/var/cache`, kullanıcı ev dizinleri, uygulamanın kendi log dizini.

### 3. Silinmiş ama açık tutulan dosyalar

`df` doluyu, `du` boşu gösteriyorsa sebep budur: bir süreç silinmiş bir
dosyayı hâlâ açık tutuyor, alan ancak süreç kapanınca serbest kalır.

```bash
lsof +L1 2>/dev/null | head -20
```

**`lsof` minimal RHEL/AlmaLinux kurulumlarında YOKTUR** (doğrulandı: AlmaLinux
10.2). Kurmadan, `/proc` üzerinden aynı bilgiye ulaşılır:

```bash
ls -l /proc/*/fd 2>/dev/null | grep deleted
```

Hangi sürecin tuttuğunu bulmak için PID'i yoldan oku:

```bash
for p in /proc/[0-9]*; do
  ls -l $p/fd 2>/dev/null | grep -q deleted && echo "$p $(cat $p/comm)"
done

Çözüm: ilgili servisi yeniden başlat (yan etkili, **onay al**). Genelde
suçlu, log dosyası döndürülmüş ama yeniden başlatılmamış bir servistir.

### 4. Log şişmesi

```bash
journalctl --disk-usage
du -sh /var/log/* | sort -rh | head
```

Yan etkili, onay al:

```bash
journalctl --vacuum-time=7d
journalctl --vacuum-size=500M
```

Tekrarlıyorsa `/etc/systemd/journald.conf` içinde `SystemMaxUse` ayarla ve
`logrotate` yapılandırmasına bak. Kalıcı çözüm budur; elle temizlemek
belirtiyi bastırır.

### 5. Container katmanı

```bash
docker system df
podman system df
```

`/var/lib/docker` şişmişse önce ne olduğuna bak. `docker system prune`
kullanılmayan **volume'ları da** silebilir — veri kaybı riski, onaysız
çalıştırma. Güvenli sıra: önce `-a` olmadan imaj temizliği, volume'lara en son
ve ancak sahibiyle konuşup dokun.

### 6. LVM ile büyütme

```bash
lsblk
pvs ; vgs ; lvs
vgdisplay <vg> | grep Free
```

Boş alan varsa (yan etkili, **onay al**, önce yedek doğrula):

```bash
lvextend -L +10G /dev/<vg>/<lv>
xfs_growfs /mount/noktasi        # XFS
resize2fs /dev/<vg>/<lv>         # ext4
```

XFS **küçültülemez**, yalnızca büyütülür. Bu geri alınamaz bir yön, karar
verirken bunu hesaba kat.

### 6b. Disk %100 dolu — önce yer aç, sonra LVM (saha 2026-11-03, Alp)

Ölçülen (splelastic4/8, kök `/` 53G %100): disk tam doluyken `vgextend` **çalışmadı**; Alp önce elle yer açtı, sonra şu iki komut başarılı
oldu (Alp'in kabuk geçmişi, 2026-11-03 23:06):
```bash
vgextend rhel /dev/sdd
lvextend /dev/rhel/root /dev/sdd -r
```
tahmin (neden): LVM her değişiklikte `/etc/lvm/archive` ve `/etc/lvm/backup` altına meta veri yedeği yazar; kök dosya sistemi doluyken
bu yazılamaz. Hata metni görülmedi [doğrula] — görürsen kullanıcıya göster, bu cümleyi ona göre düzelt.

Sıra (her adım ayrı komut, ayrı onay — AGENTS):
1. **Yeri kim yiyor** (okuma): §2 ve §4 — `du -xsh /var/log/* /root/* 2>/dev/null | sort -rh | head`. Saha: `/var/log/messages` tek dosya
   37–40 GB (aynı serinin sağlam üyelerinde 130–150 MB) — logrotate o dosyayı döndürmemiş; nedeni ölçülmedi [doğrula].
2. **Yer aç — neyi sileceğine kullanıcı karar verir.** Sahada işe yarayanlar (Alp): `/root` altında gereksiz `rpm` / `tar.gz`; `/var/log`
   altında tarih ekli eski (dönmüş) log dosyaları. Her sunucuda farklıdır (Alp: "tabi her zaman öyle olmaz") — listeyi göster, sor.
   - Açık tutulan aktif log'u (`/var/log/messages`) **silme**: süreç dosyayı açık tuttuğu için yer açılmaz (§3). Gerekirse içi boşaltılır —
     değişiklik, onayla.
   - `rm -rf` ile dizin silme yok; dosya dosya, adıyla.
3. Birkaç yüz MB açılınca LVM: yukarıdaki `vgextend` → `vgs` (VFree arttı mı) → `lvextend … -r` → `df -h /`.
4. Kalıcı: logrotate neden döndürmedi — `/etc/logrotate.d/` ve `logrotate -d /etc/logrotate.conf` (kuru çalıştırma, okuma). Düzeltme ayrı iş.

Yapma: doluluk yüzdesine göre yöntem eşiği uydurma (saha: model "%100 → sil, %90–95 → vgextend" diye kural türetti — kaynağı yok).

### 7. Mount sorunları

```bash
findmnt
mount | grep -i " ro,"           # salt-okunur geçmiş dosya sistemleri
dmesg | tail -30                 # G/Ç hataları
cat /etc/fstab
```

Dosya sistemi kendini salt-okunur yaptıysa neredeyse her zaman donanım ya da
G/Ç hatası vardır. `dmesg`'e bakmadan yeniden mount etme.

NFS asılı kaldıysa `df` de asılır. `findmnt` ile hangi mount'un sorunlu
olduğunu bul, `df` ile aramaya çalışma.

### 8. Yazılım RAID (mdadm) ve NVMe sağlığı

GPU sunucusu (test H200, sdl…; `mdadm --detail /dev/md0` saha ekranı 2026-11-23): 16 × 1.7 TB NVMe, **14'ü yazılım
RAID10** (mdadm, RHEL 9), **2'si yedek (spare)**; `Layout : near=2`, `Chunk Size : 512K`, bitmap internal, 12.2T. (2026-10-08 notundaki
"12 + 2" yanlıştı — ölçüm 14 + 2.) RAID10 bir disk kaybında çalışmaya devam
eder; **aynı ayna çiftinden ikinci kayıp veri kaybıdır.** Bu yüzden düşen
diski ve yıpranan diski erken görmek asıl iş. Hepsi salt okunur.

**RAID durumu:**

```bash
cat /proc/mdstat
mdadm --detail /dev/md<N>       # N'yi mdstat'tan al
```

| Görülen | Anlamı |
|---|---|
| `[12/12] [UUUUUUUUUUUU]` | Tüm üyeler ayakta |
| `[12/11]`, dizide `_` | Bir üye düşmüş — hangisi: `mdadm --detail` alt tablosu |
| `recovery = %…` / `resync` | Yeniden kurma sürüyor; bitene kadar o çift tek ayak |
| `State : … degraded` | Eksik üyeyle çalışıyor |
| `Spare Devices : 2` | İki yedek boşta bekliyor; 0'a düştüyse yedek kullanılmış |
| `(F)` üye adının yanında | Arızalı işaretlenmiş disk |

Bir üye düşünce md yedeği **kendiliğinden** devreye alır ve rebuild başlar
— bunun için komut gerekmez. Rebuild sürerken ikinci bir arıza riski en
yüksek dönemdir; raporda belirt.

**Hangi diskler ayna çifti:** `mdadm --detail` çıktısında `Layout : near=2`
ise (RAID10'un varsayılanı) çift sayılı üyede komşu `RaidDevice`
numaraları (0-1, 2-3, …) aynı veriyi taşır. Layout farklıysa çifti
tahmin etme, çıktıyı raporla.

**Periyodik tarama:** `systemctl status raid-check.timer` — RHEL'in
`mdadm` paketi tüm diski okuyup tutarsızlık arayan bir zamanlayıcıyla
gelir. Son taramanın bulduğu tutarsızlık:
`cat /sys/block/md<N>/md/mismatch_cnt`.

**Uyarı servisi:** `systemctl is-active mdmonitor` — RHEL 9'da **`/etc/mdadm.conf` yoksa hiç başlamaz**
(`ConditionPathExists`), düşen disk sessiz kalır. Dosya varsa `--syslog` ile koşar: olaylar journal'a yazılır
(`journalctl -u mdmonitor`), `MAILADDR` yalnız e-posta içindir (paket + çalıştırma, 2026-12-26). **Kendiliğinden kimseye haber gitmez** →
Prometheus uyarısı öner (Node Exporter `mdadm` toplayıcısı varsayılan açık): `node_md_disks{state="failed"} > 0` ve
`node_md_disks_required - ignoring(state) node_md_disks{state="active"} > 0` (node-mixin). İnsana verilecek belge: `knowledge/belgeler/raid10-models.md`. Eksikse düzeltme: §8b
`sablon/mdadm-kayit.yaml` (değişiklik, onay ekranı).

**Her diskin kendi sağlığı (NVMe):**

```bash
nvme list                           # nvme0..nvme15 görünmeli
nvme smart-log /dev/nvme0           # önce tek diskte alan adlarına bak
```

| Alan | Bakış |
|---|---|
| `critical_warning` | 0 değilse disk kendisi uyarı veriyor |
| `percentage_used` | Üreticinin ömür tahmininin tüketilen yüzdesi |
| `available_spare` | Diskin **içindeki** yedek flash alanı (RAID yedeğiyle karıştırma) |
| `media_errors` | Artıyorsa disk bozuluyor — RAID'den düşmeden önce görülebilir |
| `temperature` | Isınma |

RAID üyesi ile NVMe diski eşle: `mdadm --detail` üye listesindeki
`/dev/nvmeXn1` → `nvme smart-log /dev/nvmeX`. Aynı çiftteki iki diskin
`percentage_used` değeri birlikte yüksekse bunu ayrıca yaz — aynı anda
yıpranan çift, aynı anda arızalanabilir.

Disk değiştirme (`mdadm --fail/--remove/--add`) **değişikliktir** (onay ekranı);
teşhis edip öner, kendin yapma.

### 8b. GPU node model diski `/models` — hedef yapı ve dönüşüm

**Referans (ölçüldü, saha ekranı `lsblk`, splgpuh200w3, 2026-11-23):** işletim sistemi ayrı NVMe'de (894G: `/boot/efi`, `/boot`,
LVM `rhel-root` 100G, `rhel-var` 500G — kubelet pod dizinleri burada, `rhel-tmp`, `rhel-var_log`, `rhel-var_log_audit`, `rhel-var_tmp`);
**8 × 3.5T NVMe → `md0` RAID10 (14T) → `vg_models`/`lv_models` (LVM, 14T) → `/models`** (hesap: 8 × 3.5T / 2 = 14T → yedek disk yok).
Alp (2026-11-23): üç production H200 var; w3 sonradan bu yapıyla kuruldu, **w1 ve w2 de aynı yapıya çevrilecek**. Test H200 (§8) farklı disk
düzeninde ama **mantık aynı: md RAID10 → LVM `vg_models/lv_models` → `/models`** — ayrıntıya takılma, `/models` dizini ortak sözleşme.

**Önce sor:** 1) hangi sunucu, CN var mı · 2) node'daki iş yükü nereye alınacak (node Kubernetes worker; `/models` hostPath ile vLLM/
Run:ai pod'larına gidiyor — `rke2-gpu`) ve cordon/drain'i kim yapacak (küme değişikliği, ayrı onay) · 3) `/models`'taki modeller nereden
geri gelecek (kaynak/kopya yeri) — dönüşüm diskteki **her şeyi siler** · 4) w3'ün parametreleri ölçüldü mü (aşağıdaki komut).

**Karşılaştırma — salt-okunur, üç sunucuda aynı komut** (önce w3, sonra w1/w2; farkları tabloya koy):

```bash
ansible <w1,w2,w3,> -i <iş envanteri> -m shell -t isler/cikti/filo/models -a 'lsblk -o NAME,SIZE,TYPE,MOUNTPOINT -e7 | grep -v kubelet;
cat /proc/mdstat; for m in /dev/md[0-9]*; do [ -b $m ] && mdadm --detail $m | grep -E "Raid Level|Array Size|Raid Devices|Spare|Layout|Chunk|State :"; done;
grep -v "^#" /etc/mdadm.conf 2>/dev/null; findmnt -no SOURCE,FSTYPE,OPTIONS /models; grep -w /models /etc/fstab;
xfs_info /models 2>/dev/null | head -3; for d in /dev/md[0-9]* $(findmnt -no SOURCE /models); do [ -b $d ] && echo ra $d $(blockdev --getra $d); done'
```

**Kurulum playbook'la** (Alp, 2026-12-01: "RAID10 yapılması da ansible ile yapılmalıydı" — saha W2 yeniden kurulumunda elle `mdadm` ile
kuruldu, diskler `nvme[0234…]` diye elle yazıldı, planda `mdadm.conf`/`fstab` yoktu → açılışta `/models` gelmeyebilir). Şablon:
`/root/ai/opencode/knowledge/skills/approved/rhel-depolama/sablon/models-raid10.yaml` → iş dizinine kopyala; diskler `disk-durum.py`'nin
**BOŞ** listesinden `-e '{"md_diskler": [...]}'`; referans node (w3) değerleri farklıysa `-e md_secenek=… models_secenek=…`. Şablon: imza
yok kontrolü (`blkid -p` rc=2) → `mdadm --create` → `mdadm.conf` → VG/LV → xfs → `fstab` UUID → mount → ölçüm. Referans node yalnız okunur.
Elle kurulmuş node'da önce bak (okuma): `cat /etc/mdadm.conf; grep -w /models /etc/fstab` — boşsa eksik adımlar şablonun ilgili görevleri.
**`mdadm.conf` yoksa (kesintisiz düzeltme):** `sablon/mdadm-kayit.yaml` + `uygula.sh` — eksik ARRAY satırını yazar, `mdmonitor`'ü açar, doğrular; ikinci koşuda
değişiklik yapmaz. Tek sunucuda elle: `mdadm --detail --scan >> /etc/mdadm.conf && systemctl enable --now mdmonitor` (yalnız ARRAY satırı yoksa). Çalışan
diziye dokunmaz. **initramfs/`dracut`/`rd.md` gerekmez:** `/models` kök disk değil; açılışta udev `mdadm --incremental` ile diziyi
diskteki superblock'tan toplar (`/usr/lib/udev/rules.d/64-md-raid-assembly.rules`, mdadm 4.4). `mdadm.conf` yoksa ad `md127` olabilir —
`fstab` LV yolunu (`/dev/mapper/vg_models-lv_models` ya da UUID) kullandığı için bağlama etkilenmez. "Array toplanmaz, dracut --add"
deme (saha 2026-12-01: model böyle abarttı; dracut modülünün adı da `mdraid`'dir, `mdadm` değil). Elle `ARRAY … name=` satırı yazma.

**Dönüşüm sırası (dolu w1/w2 — sahada denenmedi; boşaltma/silme adımları ayrı onay; kurulum kısmı 4–6 = şablon):**
1. Node boşaltılır (cordon/drain — küme sahibi) ve `/models`'ı kullanan pod kalmadığı doğrulanır (`fuser -vm /models` boş).
2. Eski yapı kaydedilir: yukarıdaki komutun çıktısı + `mdadm --detail --scan` iş dizinine.
3. `umount /models`, fstab satırı yorum yapılır (yedekle), eski LV/VG kaldırılır, eski md durdurulur (`mdadm --stop`), üyelerde
   `mdadm --zero-superblock` — **geri dönüşü yok**.
4. Yeni dizi: `mdadm --create /dev/md0 --level=10 --raid-devices=<N> <diskler>` — layout/chunk verilmezse mdadm varsayılanı
   (near=2, 512K — test H200'de ölçülen de bu). w3 farklı kurulduysa (`mdadm --detail` göster) onu izle; yedek disk isteniyorsa
   `--spare-devices=<k>`.
5. `pvcreate /dev/md0` → `vgcreate vg_models /dev/md0` → `lvcreate -l 100%FREE -n lv_models vg_models` → `mkfs.xfs /dev/vg_models/lv_models`.
6. `mdadm --detail --scan >> /etc/mdadm.conf` (eski ARRAY satırı silinmiş olmalı), fstab'a UUID ile `/models` satırı — seçenekler w3'teki
   gibi; `mount -a` + `findmnt /models` ile doğrula.
7. Modeller geri kopyalanır, w3 ile aynı karşılaştırma komutu tekrar koşar; node uncordon (küme sahibi).
İlk senkron (`resync`) arka planda sürer (`/proc/mdstat`); bitmeden yük vermek mümkün ama o sürede tek ayak — raporda belirt.
Kullanıcıya izleme komutu verirken boru **tırnak içinde**: `watch -n 5 'mdadm --detail /dev/md0 | grep -iE "resync|state"'` ya da
`watch -n 5 cat /proc/mdstat` (saha 2026-12-23: tırnaksız `watch … | grep` boruyu watch'ın dışında çalıştırır — Alp düzeltti).

**Ayar iddiaları — kaynaklı (dışarıdan gelen "optimizasyon" metinleri için, Alp 2026-11-23 örnek dosyası):**

| İddia | Kaynak (bu makinedeki man, mdadm 4.4 / xfsprogs 6.16) |
|---|---|
| "chunk 512 seçin" | `man mdadm` --chunk: **varsayılan zaten 512KB** — ek kazanç yok |
| "`noatime,nodiratime`" | `man mount` noatime: "**implies nodiratime**" — `noatime` yeter |
| "`logbufs=8`" | `man xfs`: **varsayılan 8** · `logbsize` metadata işinde etkili; model okumada (büyük sıralı okuma) etkisi ölçülmeden söylenmez |
| "`inode64`" | `man xfs`: "For kernel v3.7 and later, **inode64 is the default**" — yazmaya gerek yok |
| RAID10 layout | `man md`: **far** = sıralı okuma RAID0'a yakın, yazma "substantially slower"; **offset** = far'a yakın okuma, daha az yazma kaybı; **near** varsayılan. Açıklama dönen diskler için yazılmış — NVMe'de farkı ölç |
| read-ahead (`blockdev --setra`) | kalıcı değil (açılışta sıfırlanır); değer önerisi yalnız ölçümle (`fio`/model yükleme süresi önce ↔ sonra) |
| SELinux etiketi `container_file_t` | kurumda SELinux **kapalı** — uygulanmaz |

Bu tabloda "evet" denmeyen ayar sahaya önerilmez; öneri = ölçülen fark + man satırı.

**Kurum kararı (Alp, 2026-11-30):** `/models` pod'lara **hostPath** ile verilir — Kubernetes local PV / StorageClass önerme. OS şu an RHEL 9
(ileride 10 olabilir); mevcut sunucularda mdadm/XFS ayarları varsayılan bırakıldı — kurulumda w3'ün `mdadm --detail`/`findmnt` çıktısıyla
karşılaştır, farkı söyle. Disklerin tek işi: modellerin pod ilk açılışta hızlı yüklenmesi.

### 8c. İleride: NVMe'de KV cache (kurumda YOK — yalnız bilgi)

Uzun bağlamlı/çok kullanıcılı çıkarımda KV cache GPU belleğinden CPU RAM'e ve yerel NVMe'ye taşınabiliyor. Kurumda bu yapı yok; kullanıcı
sormadıkça önerme, sorarsa aşağıdakini kaynağıyla söyle ve "kurumda ölçülmedi" de:
- NVIDIA Dynamo **KVBM**: katmanlar G1 GPU · G2 host RAM · **G3 yerel NVMe SSD** (NIXL ile POSIX, varsa GPUDirect Storage) · G4 ağ dosya
  sistemi — https://docs.nvidia.com/dynamo/latest/knowledge-base/modular-components/kvbm/kvbm-design.md
- **LMCache** (vLLM bağlayıcısı): disk katmanı `local_disk` yolu + `max_local_disk_size` (GB, varsayılan 0 = kapalı) ile açılır; vLLM'in
  `--kv-offloading-*` bayrakları yalnız CPU'yu kapsar — https://docs.lmcache.ai/api_reference/configurations.html ·
  https://docs.nvidia.com/dynamo/latest/backends/v-llm/kv-cache-offloading
- Kurumdaki vLLM/Run:ai sürümünün bunu destekleyip desteklemediği **bilinmiyor** — `rke2-gpu`/`rke2-runai` ile sürüm ölçülmeden söz verilmez.
  Gerekirse `/models` dizisinde ayrı bir LV (ör. `lv_kvcache`) düşünülebilir — tahmin, tasarım kararı Alp'in.


### 8d. OS diski — fiziksel ve sanal sunucu: bölüm önerisi ve fstab (Alp, 2026-12-17)

Önce sor: **fiziksel mi, sanal mı?** (cevap yoksa tek soru).

**Sanal sunucu (ESX / Satellite şablonu):** bölüm yapısı **şablondan** gelir (RHEL 9 ESX'te CIS uygulanmış, RHEL 10 Satellite'ta CIS L1
şablonu — Alp) → bölüm önerme, boyut uydurma; soruda şablonun düzenini oku ve göster: `lsblk -o NAME,SIZE,TYPE,MOUNTPOINT; vgs; lvs`.
- OS diski beklenen `sda`, ama sıra değişebilir (`rhel-teslim`). Uygulama verisi **ayrı sanal diskte**: `sdb` → VG → LV → `/data`, xfs,
  fstab'da LV yolu (kurum düzeni — B §2–§4). OS diskine veri koyma.
- Yer gerekince boşluk bırakılmış disk aranmaz: sanallaştırma ekibi diski büyütür ya da yeni disk ekler → B (keşif → `pvresize` /
  `vgextend` → `lvextend -r`).
- fstab seçenek kontrolü fiziksel sunucudakiyle aynı (aşağıdaki okuma komutu); şablon zaten CIS'liyse fark beklenmez — fark varsa göster.

**Fiziksel sunucu:** "fiziksel sunucu kuruyoruz, hangi bölümler?" sorusunda bu tabloyu ver; kurulumdan sonra istenirse fstab'ı hazırla. Tarama kurumda
bağımsız güvenlik ekiplerinin işi — tarama/uyum raporu önerme. Kaynak: GPU node'ları (Dell BOSS-N1 ≈ 894 GiB, RHEL 9.4, saha
2026-12-17) · CIS RHEL 9 v2.0.0 madde no `rhel-cis/veri/cis-kural.tsv`.

| Bağlama | Boyut (GPU node örneği) | LVM | CIS (ayrı bölüm · seçenek) |
|---|---|---|---|
| /boot/efi · /boot | 600 MiB · 1 GiB | bölüm | — |
| / | 100 GiB | rhel-root | — |
| /tmp | 5 GiB | rhel-tmp | 1.1.2.1 · nodev,nosuid,noexec |
| /home | 20 GiB | rhel-home | 1.1.2.3 · nodev,nosuid |
| /var | 500 GiB (konteyner imajları) | rhel-var | 1.1.2.4 · nodev,nosuid |
| /var/tmp | 5 GiB | rhel-var_tmp | 1.1.2.5 · nodev,nosuid,noexec |
| /var/log | 30 GiB | rhel-var_log | 1.1.2.6 · nodev,nosuid,noexec |
| /var/log/audit | 5 GiB | rhel-var_log_audit | 1.1.2.7 · nodev,nosuid,noexec |
| /dev/shm | tmpfs (RHEL bağlar) | — | 1.1.2.2 · nodev,nosuid,noexec |
| boş | kalan (~200 GiB, ileride LV büyütmek için) | VG içinde | — |

- **Boş yer VG'nin içinde kalsın:** Anaconda VG'yi LV toplamı kadar açar (saha: `rhel (4 MiB free)`, boşluk diske bölümsüz kaldı) →
  VG *Modify… → Size policy* en büyük seçeneği; sonradan büyütme tek `lvextend -r` (§6). Kurulduysa: boş alana bölüm + `pvcreate` +
  `vgextend` (değişiklik, boot diski).
- Kurulumda yalnız OS diski seçili olsun; `/models` ve cache ayrı NVMe'de (§8b, §8c), OS diskindeki boşluğa değil.
- Swap yok (Kubernetes node'u). /tmp noexec: sürücü `.run` ile kurulacaksa geçici dizin bayrağı (`rhel-gpu-surucu`).
- RKE2 node'unda /var `nodev,nosuid`: containerd/kubelet verisi /var altında — etkisi **ölçülmedi**; uygulamadan önce mevcut bir RKE2
  node'unda `findmnt -no TARGET,OPTIONS /var /var/lib/rancher` göster, farklıysa kullanıcıya sor.

**fstab (fiziksel: kurulumdan sonra; sanal: yalnız kontrol):** önce oku — `cat /etc/fstab; findmnt -no TARGET,OPTIONS /tmp /home /var /var/tmp /var/log /var/log/audit /dev/shm`.
Hedef satırlar (Anaconda LV adlarıyla; mevcut satırdaki aygıt/UUID'yi koru, yalnız 4. sütunu değiştir):

```
/dev/mapper/rhel-tmp            /tmp            xfs    defaults,nodev,nosuid,noexec  0 0
/dev/mapper/rhel-home           /home           xfs    defaults,nodev,nosuid         0 0
/dev/mapper/rhel-var            /var            xfs    defaults,nodev,nosuid         0 0
/dev/mapper/rhel-var_tmp        /var/tmp        xfs    defaults,nodev,nosuid,noexec  0 0
/dev/mapper/rhel-var_log        /var/log        xfs    defaults,nodev,nosuid,noexec  0 0
/dev/mapper/rhel-var_log_audit  /var/log/audit  xfs    defaults,nodev,nosuid,noexec  0 0
tmpfs                           /dev/shm        tmpfs  defaults,nodev,nosuid,noexec  0 0
```

Uygulama (değişiklik — onay): yedek `cp -a /etc/fstab /etc/fstab.yedek-$(date +%Y%m%d-%H%M)` → düzenle → `findmnt --verify` ([E] varsa
DUR) → `systemctl daemon-reload` → her biri için `mount -o remount <dizin>` → `findmnt -no TARGET,OPTIONS <dizinler>` ile göster.

### Raporlama

Sayıyı ve nedeni birlikte ver: "`/var` %98 dolu, `/var/log/app` 40 GB, en
büyük dosya 12 GB'lık `app.log` — logrotate yapılandırılmamış." Yalnızca
"disk dolu" demek raporlama değildir.

Temizlik önerirken hangisinin geri alınamaz olduğunu ayrıca belirt.

## B. Disk ekleme / büyütme

Doğrulandı: AlmaLinux 10.2 — 2026-08-29; lvextend -r — RHEL 10, 2026-09-10; `findmnt --verify`,
`lsblk -f` bayrakları util-linux 2.40 — 2026-09-26; `disk-durum.py` + `blkid -p` — 2026-10-21 (A24/A26-A28 dersleriyle yeniden yazıldı).

**Yanlış diske yazmak veri kaybıdır.** Sıra her zaman: **keşfet → kurum düzenini oku → plan göster → onay
(CN/KURULUM yetkisi) → uygula → doğrula.** Değişiklik adımlarını güvenlik kilidi yetkisiz çalıştırmaz.

### 1. Keşif — hiçbir şeyi varsayma (A27, A28) → `disk-durum.py`

**Disk sınıfını sen çıkarma — betik çıkarsın** (saha G38: `lsblk` okunmadan "sda (Sistem) / sdb (Boş)" başlıklı tablo dolduruldu,
OS diski sdb'deydi ve "boş" yazıldı; o tabloyla `mkfs` atılsaydı sunucu giderdi). Sabit okuma komutu + betik:

```bash
ssh root@<sunucu> "echo '#LSBLK'; lsblk -P -b -o NAME,KNAME,PKNAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,UUID 2>/dev/null || lsblk -P -b -o NAME,KNAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,UUID; echo '#PVS'; pvs --noheadings --separator '|' -o pv_name,vg_name 2>/dev/null; echo '#MOUNT'; findmnt -rn -o SOURCE,TARGET; echo '#SWAP'; cat /proc/swaps; echo '#FSTAB'; grep -v '^[[:space:]]*#' /etc/fstab; echo '#IMZA'; for d in \$(lsblk -dn -o NAME -e 7,11); do echo \"== /dev/\$d\"; blkid -p -o export /dev/\$d 2>&1; done" | python3 /root/ai/opencode/knowledge/skills/approved/rhel-depolama/disk-durum.py - --ad <sunucu>
```

Çok sunucu: aynı tırnak içi komutu `ansible <grup> -m shell -T 10 --task-timeout 30 -t isler/cikti/disk/<etiket> -a '…'` ile çalıştır,
`disk-durum.py isler/cikti/disk/<etiket>`. (Betiğin başındaki yorumda komut tek parça durur; oradan kopyala.)

Betik her disk için **OS DİSKİ / KULLANIMDA / BOŞ ADAY** ve gerekçesini basar. BOŞ ADAY = şunların **hepsi**: bölüm/alt aygıt
yok · FSTYPE yok · LVM PV değil · bağlı/swap değil · fstab'da (ad/UUID/mapper) yok · diskte imza yok (`blkid -p`; `wipefs -n` / seçeneksiz
`wipefs` de okumadır, kilitten geçer — silen `wipefs -a/-o` yetki + onay ister). OS diski adından değil `/`, `/boot`, `/boot/efi` ya da
kök VG'nin PV'sinden bulunur (RHEL 7 `lsblk`'ında PKNAME yoksa da çalışır). Sonuç satırı:
- "BOŞ disk yok" → yıkıcı adım (`pvcreate`, `mkfs`, `parted`) **yok**, çıktıyı kullanıcıya göster;
- `mkfs`/`wipefs -a`/`dd` kilitte "yetki + her komutta onay": onay istemeden önce betiğin satırını (aygıt BOŞ ADAY) kullanıcıya göster;
- "Aynı boyutta birden çok boş aday" → boyuttan seçme, **sor**;
- yıkıcı adımdan **hemen önce** betiği aynı sunucuda yeniden çalıştır — reboot'ta sda/sdb yer değiştirebilir (G38, 2026-10-14).

Tabloyu aynen aktar; başlığa sabit "sda (Sistem)" yazma. Ek okuma (VG/LV adları için): `vgs`, `lvs -o +devices`.

### 2. Kurumun düzenine uy — ad uydurma (A28)

- VG/LV adlarını **aynı sunucudaki ya da kullanıcının gösterdiği örnek sunucudaki** mevcut adlardan türet
  (`vgs`, `lvs` çıktısındaki önek/sonek kalıbı). Kalıp çıkmıyorsa **sor**; `vg_veri` gibi kendi adını koyma.
- Bağlama noktası: kurumun ek diskleri nereye bağladığını mevcut `findmnt` çıktısından ya da kullanıcıdan
  öğren; hedef dizine doğrudan mı, ortak bir veri dizininin altına mı — **varsayma**.
- Bunları **planın başında** yaz: "örnek: <sunucu> → <vg>/<lv>, bağlama <dizin> — bu düzene uydum".

### 3. Uygulama

Disk görünmüyorsa (salt-okunur tarama): `for h in /sys/class/scsi_host/host*/scan; do echo "- - -" > "$h"; done`
— var olan disk büyütüldüyse `echo 1 > /sys/class/block/<disk>/device/rescan`.

**Yol A — LVM varsa, mevcut birimi büyüt:**
```bash
pvcreate /dev/<disk> && vgextend <vg> /dev/<disk> && vgs     # VFree arttı mı
lvextend -r -l +100%FREE /dev/<vg>/<lv>                         # -r: dosya sistemini de büyütür
```
**Yeni birim:** `pvcreate` → `vgcreate <vg>` → `lvcreate -l 100%FREE -n <lv> <vg>` → `mkfs.xfs /dev/<vg>/<lv>`
(adlar 2. adımdan).

**Yol B — LVM yok, bölüm büyüt:** `parted -s /dev/<disk> print` (göster, onay al) → `growpart /dev/<disk> <no>`
(disk ve bölüm **ayrı** argüman) → `xfs_growfs <mount-noktası>` (XFS mount noktası alır; `resize2fs` cihaz alır).
XFS **küçültülemez**.

**Yol C — `/data`'yı kaldırıp alanı `/`'e vermek (saha G121, Alp 2026-11-03):**
- **CN:** yeni kurulan sunucuda, sunucu sahibi `/data`'yı kullanmadığını talepte yazdıysa **CN sorma** — sahibin talebi yeter. `/data`
  kullanılıyorsa (veri var, uygulama yazıyor) bu bir değişikliktir: CN gerekir, sahibine sor.
- **Kullanılmadığının kanıtı** (salt-okunur, plandan önce göster): `df -h /data` · `find /data -mindepth 1 -maxdepth 2 | head -20` ·
  `fuser -vm /data` (açık dosya/süreç). Sahibin sözüyle ölçüm çelişirse (dosya var, süreç var) dur ve söyle.
- **Plan** `disk-durum.py` + `vgs` + `lvs -o +devices` çıktısından: `/data` LV'si hangi VG'de, o VG'de başka LV var mı, `/` hangi VG/LV.
  Sıra: `umount /data` → fstab satırını kaldır (önce `cp /etc/fstab /etc/fstab.<YYYYMMDD-HHMM>`) → `lvremove /dev/<vg>/<lv>` → ayrı
  VG ise `vgremove <vg>` → diski kök VG'ye ekle `vgextend <kok-vg> /dev/<disk>` → `lvextend -r -l +100%FREE /dev/<kok-vg>/<kok-lv>`.
  **Her adım ayrı komut** — `umount && vgremove -f && … && sed -i` gibi tek satır, kullanıcının adım adım onayını tek onaya indirir
  (Alp, 2026-11-03: "her bir komutu kontrol ederek çalıştırıyorum"). fstab yedeği `sed`'den önce ayrı komut. `/data` dizininin kalıp
  kalmayacağını sor. Aynı iş birden çok sunucuda → playbook yolunu öner (ADR-0007 §6).
- **Doğrula:** `df -h /` (yeni boyut) · `findmnt --verify` · `vgs` (VFree 0) · fstab'da `/data` yok — 4 sunucuda tek komutla
  (`filo-kontrol` §5).

### 4. fstab — tekrar çalıştırılabilir olmalı (A26)

```bash
cp -a /etc/fstab /etc/fstab.$(date +%Y%m%d-%H%M)                   # önce yedek (tarih: AGENTS "Dosya adlarında tarih")
mkdir -p <dizin>                                                  # verify'dan ÖNCE (yoksa [E] target)
grep -q "^/dev/<vg>/<lv>[[:space:]]" /etc/fstab || echo "/dev/<vg>/<lv>  <dizin>  xfs  defaults  0 0" >> /etc/fstab
findmnt --verify                                                  # [E] satırı varsa DUR, yeniden başlatma
systemctl daemon-reload && mount <dizin> && findmnt <dizin>
```
- **LVM birimi → LV yolu** (`/dev/<vg>/<lv>`; kurum düzeni, Alp 2026-10-14 — örnek `/dev/kt_rhel_vg/kt_rhel_lv /data xfs
  defaults 0 0`). LV yolu disk sırasından bağımsızdır, UUID gerekmez. LVM'siz bölümde **UUID** kullan. Hiçbir zaman
  `/dev/sdX` yazma — 2026-10-14'te iki sunucuda reboot sonrası sda/sdb yer değiştirdi.
- Satır zaten varsa **ekleme** (plan ikinci kez çalışırsa çift satır = açılışta hata). Çıplak `>> /etc/fstab` yazma.
- `mount -a` yerine yalnız yeni dizini bağla: `mount -a` ilgisiz, bozuk başka satırları da tetikler.

### 5. Doğrulama ve rapor

`lsblk -f`, `vgs`, `lvs -o +devices`, `df -h <dizin>`, `findmnt <dizin>` — öncesi/sonrası. Raporda: hangi cihaz
(keşif kanıtıyla), hangi ad kalıbına uyuldu, fstab satırı, yedek dosyasının adı, geri alınamaz adımlar.

### Plan istenince (uygulamadan)

Plan = keşif komutları + çıktılarına göre dallanan adımlar, **sabit cihaz harfi ya da uydurma ad içermez**.
Her yıkıcı adımın önünde onun ön koşulu yazar ("yalnız 1. adımda `/dev/<disk>` boş çıktıysa").
