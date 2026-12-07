---
name: solaris-ldom
description: Solaris 11 SPARC LDOM host'unda (primary/control domain) disk işleri — yeni LUN bul, etiketle/slice'la, LDOM'a ekle (RAC/tek instance), misafirde yetki; ldom-ozet.py tablo + komut üretir. "ldom", "ldm", "solaris disk", "lun ekle", "asm disk", "vdisk", "vdsdev", "raw disk", "multipath", "mpathadm", "solaris", "sparc" isteklerinde. Solaris NTP `solaris-ntp`.
---

# Solaris LDOM — LUN hazırla, LDOM'a ekle

Kaynak etiketleri: **(Alp)** Alp'in saha notları/anlatımı (2026-12-01) · **(Oracle)** Oracle belgesi (bağlantı satırda) ·
**(man)** host'taki `man` sayfası — sahada ilk kullanımda teyit et · **(genel)** canlı Solaris'te doğrulanmadı.
Kurum düzeni (host adları, `vds` adı, id aralıkları, etiket önekleri) sahadaki `kurum-solaris` becerisinde ve notlar reposundadır;
burada yer tutucu: `<host>`, `<ldom>`, `<lun>`.

## Ana kural — ne serbest, ne onaylı, ne kullanıcının (Alp, 2026-12-01; güvenlik kilidi zorlar)

| Komut | Ajan |
|---|---|
| Okuma: `ldm ls`/`list-*`, `ldm -V`, `echo \| format`, `cfgadm -al`, `mpathadm list lu`, `prtvtoc`, `zpool status`, `pkg list`, `man` | serbest |
| `ldm add-vdsdev`, `ldm add-vdisk`, `ldm add-spconfig`, misafirde `chown`/`chmod` | normal değişiklik akışı: komutu göster, CN/kriz/onay ekranı |
| Etiket/slice (`fmthard`, `format <disk>`), `ldm remove-vdisk`/`rm-vdsdev`/`remove-*`, diske `dd`, `zpool/zfs destroy`, `luxadm -e offline` | **her komutta ayrı onay** — "hep izin ver" kapsamaz |
| `ldm stop` / `start` / `bind` / `unbind` / `remove-domain` / `migrate` (LDOM'u kapatıp açar, taşır, siler) | **çalıştırmaz** — komutu kullanıcıya verir, kullanıcı çalıştırır |

Etkileşimli araç kullanma (`format` menüsü, `telnet 0 500x` konsol, `vi`) — ajan bunları yürütemez; gerekiyorsa adımı kullanıcıya yaz.

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide/notlarda cevabı varsa sorma)

1. **Host:** hangi LDOM host'u (primary domain) — ad ya da IP.
2. **Hedef LDOM(lar):** RAC mı (iki düğüm — aynı LUN iki LDOM'a) yoksa tek instance mı (tek LDOM).
3. **LUN'lar:** SAN'dan bu iş için verilen LUN'lar hangileri (WWN/sayı/boyut) — tablo boş LUN'ları gösterir ama başka host'un
   kullandığını göremez; kullanıcı teyit eder.
4. **Ad/id:** hacim öneki (`asm`, `tidata` …) ve ilk id — biliniyorsa; yoksa tablodaki "sıradaki boş id" önerilir.
5. **İş türü:** CN / kriz / kontrol (normal akış — `ansible` becerisi ve AGENTS "Değişiklik işi").

Sorma: Solaris/ldm sürümü, mevcut diskler, path sayısı, sıradaki id — §1 okur.

## 1. Oku — tek komut, tablo betikten (kafadan birleştirme yok)

```bash
python3 /root/ai/opencode/knowledge/skills/approved/solaris-ldom/ldom-ozet.py komut     # sabit okuma komutunu basar
ssh root@<host> "echo '#LDM'; ldm ls -o disk; echo '#FORMAT'; echo | format 2>&1; echo '#MPATH'; mpathadm list lu 2>&1; echo '#ZPOOL'; zpool status 2>&1" \
  | python3 /root/ai/opencode/knowledge/skills/approved/solaris-ldom/ldom-ozet.py -     # tablo: LUN · ≈GiB · etiket · path · kullanım
ssh root@<host> 'uname -a; head -1 /etc/release; ldm -V'       # sürüm (−f gibi seçenekler sürüme göre değişir)
```

Tablo: her LUN'un etiketi, path sayısı (`mpathadm`, beklenen 4 — Alp: "toplamda 4 path görünmesi gerekmektedir"), hangi
`hacim@vds → LDOM id=` ile kullanıldığı, **BOŞ** adaylar, LDOM başına kullanılan ve sıradaki boş id. Path 4'ten azsa önce onu söyle —
SAN tarafı eksik olabilir (Alp). Yeni LUN `format`'ta görünmüyorsa tarama gerekir: Alp'in notu `cfgadm -alv` ve `devfsadm -Cv`
(`devfsadm` aygıt ağacını değiştirir — değişiklik akışı) (Alp).

## 2. Etiket ve slice (host — her LUN ayrı onay)

Alp'in düzeni: LUN etiketlenir (volname `i_asmNN`, en çok 8 karakter), ASM için **slice 6** silindir 16'dan diskin sonuna (`backup`
slice 2 tüm disk) (Alp, notlardaki partition tablosu). Ajan `format` menüsünü yürütemez; aynı boyutlu, **doğru etiketlenmiş** bir
referans LUN'un VTOC'unu kopyalar:

```bash
ssh root@<host> "<§1 okuma komutu>" | python3 …/ldom-ozet.py - --ekle <ldom>[,<ldom2>] --lun <lun>,… --ilk-id NN --ref-lun <hazır-lun> --etiket i_asm
# üretilen: prtvtoc /dev/rdsk/<ref>s2 | fmthard -s - -n i_asmNN /dev/rdsk/<lun>s2
```

- `fmthard -s -` (VTOC'u stdin'den yazar) ve `-n` (volname) **(man)** — ilk kullanımda `man fmthard` ile teyit et, çıktıyı göster.
- Boyut referanstan farklıysa betik o LUN'u atlar (VTOC kopyalanamaz) — kullanıcıya sor; etiketi kullanıcı `format` ile atar.
- **Önce tek LUN**, sonra `prtvtoc /dev/rdsk/<lun>s2` + `echo | format | grep <lun>` ile ölç; doğruysa kalanlar.
- Neden s6, neden blok 0 değil: RAC için dışa verilen slice fiziksel diskin 0. bloğundan başlamamalı **(Oracle)**
  [VM Server for SPARC 2.1 — Virtual Disk Back End](https://docs.oracle.com/cd/E23120_01/html/821-2854/virtualdiskbackend.html).

## 3. LDOM'a ekle (host — canlı, LDOM kapanmaz)

**LUN adını sen yazma** — uzun hex'i yeniden üretirken harf kayar (saha 2026-12-02: model LUN adına bir harf ekledi; yanlış harf = yanlış
LUN). Tam ad hep `format` çıktısından gelir: `--lun A61` (format'ta tek eşleşen son ek) ya da `--lun-etiket i_asm --adet N` (etiketi `i_asm<sayı>` olan
boş LUN'lardan N tanesi, etiket sırasıyla; host zpool'u ve aynı LUN'un iki kez verilmesi reddedilir). Komutu çalıştırmadan önce `echo | format | grep <lun>` satırının sonunda beklenen
etiketi gör (Alp: "kontrol edip disk adını kullanmak lazım").

`ldom-ozet.py … --ekle <ldom>[,<ldom2>] --lun <lun|son ek>,… --onek asm --ilk-id NN` şu blokları üretir (Alp'in notlarındaki biçim):

```text
ldm add-vdsdev /dev/dsk/<lun>s2 <ldom-taban>_asmNN@primary-vds0
ldm add-vdisk id=NN <ldom-taban>_asmNN <ldom-taban>_asmNN@primary-vds0 <ldom>
```

- `d0s2` yolu `slice` seçeneği olmadan verilince **diskin tamamı** dışa verilir; misafir de s0–s7'yi görür **(Oracle)** (aynı sayfa).
- **RAC:** aynı LUN iki düğüme, **aynı id** ile (misafirde aynı `c1dNN` adı) (Alp). Aynı back end'i aynı servis domain'den ikinci kez
  dışa vermek için Oracle 2.2 kılavuzu ikinci `add-vdsdev`'de `-f` ister; `-f`'nin anlamı sürüme göre değişir **(Oracle)**
  [2.2 Managing Virtual Disks](https://docs.oracle.com/cd/E35434_01/html/E23807/managingvdisks.html) ·
  [3.5 ldm](https://docs.oracle.com/cd/E80106_01/html/E80113/ldm-1m.html). Alp'in notlarında `-f` yok → `ldm -V` + `man ldm` ile teyit;
  hata alırsan dur, sor — başka yazımla deneme.
- Betik dolu id'yi, zaten kullanılan LUN'u, format'ta olmayan LUN'u **üretmez** (çıkış nedeniyle).
- Doğrula: `ldm ls -o disk <ldom>` — yeni `hacim@vds  NN  disk@NN` satırları.

## 4. Misafirde yetki (her LDOM'da)

| Kurulum | Sahip | Kaynak |
|---|---|---|
| RAC (Grid Infrastructure, ASM) | `grid:oinstall` | (Alp) |
| Tek instance | `oracle:dba` | (Alp) |

```bash
chown grid:oinstall /dev/rdsk/c1dNNs6 ; chmod 660 /dev/rdsk/c1dNNs6 ; ls -lL /dev/rdsk/c1d*s6
```

Misafirdeki denetleyici notlarda `c1` (Alp) — önce misafirde `echo | format` ile `c1dNN`'in göründüğünü gör. Kalıcılık (reboot
sonrası sahiplik) kurum uygulamasına göre — bilinmiyorsa `[SAHA]`, sor.

## 5. Kalıcı kayıt (host)

Değişiklikten sonra LDOM yapılandırmasını servis işlemcisine kaydet: `ldm add-spconfig <ad>` (güç döngüsünden sonra bu yapılandırma
açılır) **(Oracle)** [3.6 ldm](https://docs.oracle.com/cd/E93612_01/html/E93621/ldm-8.html). Alp'in notlarında `ldm add-config <tarih>` ve
`ldm list-config` — takma ad olup olmadığını `ldm --help` ile gör. Ad biçimi notlarda `YYYYMMDDHHMM` (Alp).

## 6. Yanlış eklenen disk (nadir — her komut onay)

Misafirde kullanılmadığını gör (ASM/pool), sonra `ldm remove-vdisk <ad> <ldom>` → `ldm remove-vdsdev <hacim>@<vds>`. LDOM'u durdurmak
gerekiyorsa (`ldm stop`/`unbind`) komutu **kullanıcıya ver**.

## Nadir işler — yalnız komut listesi (ajan kendiliğinden önermez; Alp'in notlarından)

- LDOM açma: `ldm create` · `set-core` · `set-domain max-cores=` · `set-mem` · `add-vnet pvid=` · `add-vdisk` · ISO `add-vdsdev options=ro`
  · `bind` · `start` · konsol `telnet 0 500x` · kurulumdan sonra `ldm rm-vdisk cd` (Alp).
- LDOM silme: `stop` · `unbind` · `remove-vdisk` · `remove-vnet` · `remove-vdsdev` · `remove-domain` → hepsi kullanıcı (Alp).
- Misafir ilk kurulumu: `svccfg -s system/identity:node` (ad) · `pkg set-publisher` · `oracle-database-preinstall-19c` · `projadd`/`projmod`
  `project.max-shm-memory` · `ipadm set-prop` anon port · NTP · swap zvol (Alp).
- Sağlık: `fmadm faulty` · `zpool status -v` · `raidconfig list all` · `pkg list -af entire` · `ldm list-constraints -x` (çıktıyı
  host'ta dosyaya değil, buraya al — iz bırakma) (Alp).
- `luxadm -e offline`, ZFS işleri nadir (Alp).

## Linux refleksi — Solaris'te çalışmaz

`uname -s` = `SunOS` ise RHEL becerilerinin (`rhel-depolama`, `rhel-yonetim`) komutları geçersizdir. Karşılıklar **(genel)**:
`systemctl`→`svcs`/`svcadm` · `dnf`→`pkg` · `lsblk`→`echo | format` · `multipath -ll`→`mpathadm list lu` · `ip a`→`ipadm show-addr` ·
`top`→`prstat`. Emin değilsen `man <araç>` oku, çıktıyı göster; ezberden seçenek yazma.
