# rhel-teslim — kurum notları (SKILL.md §0'dan 2026-12-22'de ayrıldı)

> Değerler ölçülür/kurumsal bilgiden okunur; buradaki maddeler nerede bakılacağını söyler.

- **İç ağ / DMZ — iki ayrı değer seti (Alp, 2026-11-03):** IPA istemci kurulumu için **iki ayrı betik/playbook** gerekir: ana alan
  (`<kurum>.local`) ve DMZ alanı (`<kurum-dmz>.local`; gerçek adlar kurumsal bilgi §1–§2). DNS sunucuları, NTP havuzu, search domain ve IPA alanı DMZ'de farklıdır. DMZ
  değerlerini ve DMZ playbook'unun adını **dizinden/dosyadan oku ve dosya:satır göster** `[SAHA]` — ezbere ya da "iç ağ adının yerine
  DMZ adını yaz" diye türetme (G119: ajan DMZ DNS IP'lerini kaynaksız tabloya yazdı). DMZ sunucusuna iç ağ playbook'u (ya da tersi)
  çalıştırma; DMZ değişkeni yoksa dur ve sor. Ad kuralı: 3. harf `d` = DMZ (`engine/AGENTS.md` sunucu adı → ortam).
- **DMZ DNS ve NTP — AD'den bulunur (Alp, 2026-11-23):** DMZ'nin DNS sunucuları DMZ AD alanının DC'leridir; listeyi ezberden yazma,
  alanı sorgula: `getent ahostsv4 <kurum-dmz>.local` (AD'de alan adının A kayıtları DC'lerdir) ve varsa
  `dig +short SRV _ldap._tcp.dc._msdcs.<kurum-dmz>.local` (AD DC bulucu kaydı). Sorguyu adı çözebilen bir makineden yap (DMZ'deki
  mevcut bir sunucu — kurumsal bilgi §3 "DNS Çözümleme Notları"nda hangi makineden sorgulanacağı yazılı); DMZ alanı iç ağ DNS'lerinde
  çözülmez (kurumsal bilgi §3). Yeni sunucu daha DNS'siz olabilir. NTP de AD'den: chrony'de `pool <kurum-dmz>.local iburst` — alan adı bütün DC'lerin A kayıtlarına çözülür, chrony bunları havuz
  olarak kullanır; varsayılan **4 kaynak** alır (`man chrony.conf` pool → `maxsources`, varsayılan 4, en çok 16; `chronyc sources` ile gör) (Alp: "pool …
  diyorduk"; kurumsal bilgi §2–§3). **DMZ test alanı ayrıdır** (kurumsal bilgi §3: ayrı alan adı ve ağ) — test DMZ sunucusunda NTP/DNS
  değerini o alandan al; bilgi yoksa sor, ana DMZ değerini yazma.
  Çıkan IP'leri sorgu çıktısıyla göster; kurumsal bilgideki DMZ değerleriyle farklıysa dur, sor.
- **`ansible/group_vars/all.yml` kaynak değildir (saha ekranı 2026-11-23):** içindeki değerler ölçülenle uyuşmuyor — DNS `10.4.x` (iki adres),
  NTP ikinci `10.4.x` (kurumsal bilgide de "[doğrula]"), `sep_service_name: sep-service` (gerçek birim `sisamdagent`, G44),
  `xdr-agent`/`cis-agent` paket adları, `critical_services` içinde `firewalld` (kurumda firewalld kapalı), `satellite_server`
  `satellite.<alan>` (Satellite `srvsatellite`). Tahmin: örnek/şablon değerler. Bu dosyadan değer alma; DNS/NTP kurumsal bilgi + sunucuda
  ölçülen `resolv.conf`/`chronyc sources` ile. Bir playbook bu değişkenleri kullanıyorsa (`grep -rn base_dns_servers ansible/`) çalıştırmadan
  önce göster ve sor.
- **SEP kaynağı:** `07-sep-install` Satellite'taki `pub/SAL/1.4` dizininden kurar (saha ekranı). `SAL/1.4`, Broadcom'un Linux deposundaki
  dizin adıdır; Broadcom KB 222816 bunu 14.3 RU9 ile, başka bir KB 14.3 RU4 ile eşler — **sürüm bundan çıkarılmaz**, kurulu paket
  (`rpm -qa | grep -iE "sdcss|symantec"`) okunur. Alp (2026-11-23): en son kurulan **RU9**; eski sunucularda **RU4** de olabilir — filo
  karışık, sürümü her sunucuda ayrı oku. `08-sep-sinirlama` (kurum ekibinin playbook'u): SEP'in **bütün servisleri** sınırlanır
  (5 daemon: `cafagent`, `sisamdagent`, `sisidsagent`, `sisipsagent`, `sisevtd` — `/usr/lib/symantec/status.sh`, saha 2026-11-23) — sınır `sdcss.slice` + `sdcss-amd.slice` üzerinde (CPU %400,
  MemoryHigh 2G, Max 3G; kurumsal bilgi SEP kurulum akışı); denetim komutu `rke2-edr` §0.
- **Disk:** OS diski **beklenen** `sda`'dır (VM şablonu) ama açılışta sıra değişebilir — hangi diskin OS olduğunu
  adından değil `lsblk` çıktısından oku (altında `/boot`, `/` ya da LVM üyesi olan disk OS'tur), her sunucu için ayrı.
  Tablo başlığına "sda (Sistem) / sdb (Boş)" yazma. Disk işinde playbook kullanılmıyorsa **önce `rhel-depolama`
  becerisini yükle**. Kurum `/data` düzeni LVM'dir (Alp'in örneği, splsplunksh02: `sdb` → `kt_rhel_vg/kt_rhel_lv` →
  `/data`, xfs; fstab'da LV yolu `/dev/kt_rhel_vg/kt_rhel_lv`, UUID değil); diske doğrudan `mkfs` yapılmaz. Ek disklerin (sdb, sdc …) ne olacağı **kurulum talebinde
  sorulur** — `/` büyütme, `/var` büyütme, `/data` ya da proje adıyla yeni dizin (ör. `/genesys/gcti`). Hedefi
  tahmin etme, kullanıcıya sor. Disk adı sabit değildir: sınıfı (OS / kullanımda / boş aday) `rhel-depolama` B §1
  `disk-durum.py` ile çıkar — kendin tablo kurma. OS `sda`'da değilse sunucu yeniden başlatılarak düzeltilir (Alp, 2026-10-14 — beklenen akış):
  1) kullanıcıya açıkça söyle: "<sunucu>'da OS `sdX`'te, `sda` boş — reboot gerekiyor, disk işine geçmiyorum";
  2) onayla yeniden başlat; 3) açılınca `lsblk`'ı **tekrar** çalıştır ve göster; 4) OS `sda`'ya geçtiyse disk adımına
  devam, hâlâ değilse dur ve sor. Bu sunucuda reboot öncesi `lsblk` sonucuyla disk işlemi yapılmaz.
