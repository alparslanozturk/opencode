---
name: rhel-teslim
description: Yeni sunucu devralma, Satellite kaydı, güncelleme ve birime teslim akışında kullan. "yeni sunucu", "teslim", "devral", "satellite", "abonelik", "güncelle", "playbook sırası", "sep", "ipa client", "xdr", "2. onay", "açık sistem", "sunucu yapılandır", "yeniden kurulum", "gibi kur", "dmz", "data diski", "disk büyüt" isteklerinde tetiklenir.
---

## Bağlam

Sunucular **CIS uyumlu, kurumsal regülasyona uygun RHEL şablonundan** (RHEL 9 de var — 2026-10-14 splsplunksh kurulumunda `el9` çekirdek görüldü)
kuruluyor. Bu şu anlama gelir:

- Sıkılaştırma ve temel yapılandırma **zaten hazır** — yeniden yapma (DNS ve NTP'yi kurumun
  playbook seti yine de uygular — bölüm 0)
- AD ekibi DNS A kaydını girer, sunucu sana öyle gelir
- **SELinux ve firewalld şablondan kapalı gelir** (kurum kararı; Alp, 2026-10-14; AGENTS.md "Kurum sunucu gerçekleri").
  `Disabled` / `inactive` normaldir — eksik sayma, açmayı önerme, sorun sebebi sayma. Ağ erişim izinlerini
  sunucuda değil ağ tarafında FW ekibi verir — sen açmazsın, **talep edersin**

Şablonun getirdiği bir şeyi "eksik" sanıp yeniden yapılandırma. Bir ayar
beklediğinden farklıysa önce şablonda öyle mi diye sor; CIS gereği bilinçli
olarak öyle bırakılmış olabilir.

Senin işin: devralma kontrolü → kurulum playbook'ları (bölüm 0) → teslim.

## 0a. Önce sor (düstur — cevap gelmeden playbook çalıştırma)

"Açık sistem 2. onay" = bu akış: VM'i sanallaştırma ekibi kurar, IP ve DNS kaydı hazır gelir; Açık Sistemler ekibi (2. onay) kurum
playbook'larıyla yapılandırır (Alp, 2026-11-03). Kullanıcı vermediyse tek mesajda, numaralı sor:
1. **Hangi adımlar?** Playbook'lar **talebe göre tek tek** seçilir, hepsi sırayla koşulmaz (Alp, 2026-11-03): ör. yalnız subs + IPA +
   SEP; disk adımı varsa hangi disk → `/` büyütme mi `/data` mı. Listeyi kullanıcıya göster, seçtir.
2. **Sunucular ve alan:** FQDN'leri ver (alan FQDN'in sonekinden okunur; iç ağ ve DMZ alan adları kurumsal bilgi §1–§2 başlıklarında,
   orada yoksa sor — saha 2026-11-03). Kullanıcının yazdığı alan adı FQDN'deki ile aynı değilse (G119: mesajdaki alan adı FQDN'dekinden bir-iki harf farklıydı) **sor**,
   birini seçme.
3. **Değişiklik kaydı (CN)** ve envanter: sunucu ana envanterde yoksa iş envanteri (`ansible` §1b `is-envanter.py`) — kullanıcı seçer.
   Yeni kurulan, henüz kullanılmayan sunucuda kurulum/düzeltme için CN **gerekmez** — sunucu sahibinin talebi yeter (Alp, 2026-11-03);
   kullanımdaki veriye dokunan iş değişikliktir, CN sorulur.
4. **Talep formu (1. onay, "Sunucu Tanımlama")** değerleri: İşletim Sistemi, Lokal/DMZ, DNS (FQDN), CPU, RAM, Data Disk ve Sistem Disk
   kapasitesi. OS formda yazar — Windows ise bu akış uygulanmaz (G120). Lokal/DMZ → IPA/DNS değer seti; Data Disk → `/data` adayı;
   CPU/RAM/disk teslimde sunucudaki ölçümle karşılaştırılır. Alanlar: `knowledge/sunucu-isimlendirme.md` §2.2–2.3.
Ölçülebilenleri sorma (OS sürümü, diskler, kayıt durumu → §1 ve `filo-kontrol`).

**Bu akışta olmayanlar:** baseline (`site.yml`, CIS/banner/denetim rolleri) **ayrı projede** takip edilir — burada önerme, çalıştırma
(Alp, 2026-11-03).

## 0. Kurumun kurulum playbook seti (Alp, 2026-10-13; 2026-11-03 güncel)

Kurulum elle komutla değil, çalışma dizinindeki `ansible/playbooks/` (kitaplık) ile yapılır — yeniden kurulumda da (Alp, 2026-12-01:
saha W2 yeniden kurulumunda ssh ile tek tek komut, uydurma Satellite URL'si ile chrony, sunucudan sunucuya scp denendi; hazır 03-ntp/04-subs/
05-ipa kullanılmadı). Sıra:
1. `is-envanter.py` → işin `hosts.ini`'si (yalnız kurulan sunucu).
2. Katalog: `python3 /root/ai/opencode/knowledge/skills/approved/ansible/playbook-katalog.py --envanter <iş>/hosts.ini` — adlar değişebilir,
   tablo dizinden okunur; ne yaptığını ve istediği değişkeni tablodan söyle.
3. **Durum özeti (planın üstünde, 3-6 kısa satır, ölçülmüş):** sunucu ne (rol, küme/platform), referansla farkı, açık riskler.
   Sunucu bir **RKE2 node'u**ysa (ya da olacaksa) önce kümenin master'ında `k8s-ozet.py` (`k8s-sorun`) — "küme v…, bu node v… / yok,
   sürüm sapması var/yok" satırı şart; yeniden kurulumda join "başka ekip" olsa da sürüm farkı **söylenir** (saha 2026-12-07: W2
   1.32.6 ile döndü, küme 1.33.13 — kimse söylemedi). Join adımı `rke2-node-ekle` sürüm kapısından geçer.
4. **Plan tablosu (kısa):** adım · playbook (kitaplık `NN-…` / yazılacak / kullanıcı elle / **başka ekip — yapılmaz**, ör. kümeye join) ·
   değişken. Lokal/DMZ önce ölçülür (aşağıda) ve playbook/değer seti ona göre seçilir; emin değilsen sor. Kullanıcının verdiği adımı
   (ör. "toolkit `tar xzf` ile açılır") genişletme — ek komut ekleme.
5. "yap" → playbook **yerinde**, `-i <iş>/hosts.ini … --list-hosts` ile hedef göster → koş → doğrula (`ansible` §1c).

**"X'i Y gibi kur"** = benzer kur, kopyala değil: Y (kurulu, referans) **envantere girmez**, yalnız ssh ile okunur (`lsblk`, `rpm -qa`,
`systemctl list-unit-files --state=enabled`, `mdadm --detail`; k8s node'uysa `rke2 -v`, `containerd --version` ya da
`/var/lib/rancher/rke2/bin/containerd --version`) ve farklar tabloya konur; X'in yapılandırması kitaplıktan gelir. Y'de
değişiklik yok. Y'den dosya gerekiyorsa kontrol makinesi üzerinden (`fetch` → `copy`) ve önce kullanıcıya sor.
Sıra (2026-10-13 itibarıyla):

```
01-ping            erişim
02-dns-nmcli       DNS — önce gelir: NTP, Satellite kaydı ve IPA join adla çözmeye bağlı
03-ntp
04-subs            Satellite kaydı (kurumun abonelik playbook'u)
05-ipa             IdM/IPA'ya katılım (idm-kurulum §5; erişim kuralları idm-erisim)
06-dnf             paket güncellemesi
07-sep-install     SEP (Symantec Endpoint Protection)
08-sep-sinirlama   SEP kaynak sınırı
09-disks-extend-*  ek disk → mevcut LV'yi büyüt (/, /var …)   ┐ disk başına BİRİ seçilir,
10-disks-add-*     ek disk → yeni bağlama noktası (/data …)  ┘ ikisi aynı diske uygulanmaz
11-reboot
```

Ayrıca `12-google-captcha-cert` (belirli bir kök CA — yalnız ilgili sunucularda) ve XDR kurulumu var (saha 2026-11-03 ekranı; adı
dizinden oku). **Numara sıra değil, katalogdur** — talepte olmayan adımı çalıştırma. Bağımlılık sırası yine geçerli: DNS → NTP → subs → IPA.

- **Kitaplık önce — playbook YAZMA (Alp, 2026-12-21; saha B300):** ajan kurumun `03-ntp`/`04-subs`'ını okumadan kitaplığa kendi
  `05-subs`/`07-ntp`'sini yazdı, mevcutların üzerine yazdı, `chrony.conf`'u sıfırdan uydurdu (`allow 10.0.0.0/8`, `local stratum 10` —
  istemciyi saat sunucusu yapar). Her adımdan önce: `python3 $B/ansible/playbook-katalog.py --ara <dns|ntp|subs|ipa> --envanter <iş>/hosts.ini`
  → bulunan playbook'u **oku** (`cat`), değişkenlerini ve değerlerini kurumsal bilgiyle karşılaştır, **yerinde** koş. Uymuyorsa `cp` ile iş
  dizinine al, kopyayı değiştir, `playbook-katalog.py --fark <kopya>` ile farkı göster. Kitaplığa (`ansible/playbooks|roles|group_vars`)
  yazma kilitte onaylıdır — onay isteme, kopyayla çalış. DNS/NTP/Satellite değeri yalnız kurumsal bilgiden ya da kitaplık playbook'undan;
  kullanıcı değer söylerse onu kullan, adından türetme (`ntp.<alan>` gibi ad uydurma). İstemci `chrony.conf`'unda `allow`/`local stratum` olmaz.
- **Yeni sunucu kurulum sırası ve kapılar (Alp, 2026-12-21)** — her adım: plan satırı → **onay** → koş → kontrol → sonucu göster → sonrakini sor.
  Kapı geçmezse dur; sonraki adıma atlama, sırayı kendin değiştirme. "Playbook" = katalogdaki kurum playbook'u.

  | # | Adım | Kontrol (kapı) |
  |---|---|---|
  | 1 | ping | `ansible <adlar> -i <iş>/hosts.ini -m ping -o` — SUCCESS. Yoksa UNREACHABLE metni aynen. |
  | 2 | ssh anahtarı | ping "Permission denied" ise: Satellite'ın **varsayılan** anahtarı parolayla bir kez → `filo-kontrol` §2b. Yeni anahtar üretme, `--private-key` verme (kilit reddeder). Sonra 1'i tekrarla. |
  | 3 | DNS (kitaplık DNS playbook'u, fizikselde yalnız bond0) | `nm-uygula.yaml -e baglanti=bond0 -e test_adi=<satellite FQDN>` — çalışan DNS = profil, resolv.conf, `getent`. |
  | 4 | NTP ön kontrol | `ntp-dogrula.yaml` — chrony kurulu mu. Kurulu değilse 5'e, kuruluysa 6'ya. |
  | 5 | Satellite kaydı (kitaplık subs playbook'u) → chrony paketi | `subscription-manager identity` var, `redhat.repo`'da `cdn.redhat.com` yok, etkin depo > 0 (§2). Geçmezse §2 teşhis → kullanıcı onayıyla `sablon/satellite-kayit.yaml`. Sonra chrony (kitaplık dnf playbook'u). |
  | 6 | NTP (kitaplık NTP playbook'u, değer kurumsal bilgiden) | `ntp-dogrula.yaml` — `^*` seçili kaynak, `Leap status: Normal`, istemcide `allow`/`local stratum` yok. |
  | 7 | sonraki adımlar (IPA, dnf, SEP …) | kullanıcının talebine göre, her biri ayrı onay. |

  Şablonlar: `ansible/sablon/{ssh-anahtar,nm-uygula,ntp-dogrula,satellite-kayit}.yaml`. Kitaplıkta aynı işi gören playbook varsa o koşar,
  şablon yalnız **kontrol** için (nm-uygula, ntp-dogrula) ya da kitaplık playbook'u kapıdan geçemezse, kullanıcı onayıyla. Bir adım zaman aşımına uğrarsa (ör. subs'ta
  `subscription-manager` 120 sn) süreyi kendiliğinden büyütüp yeniden koşma: hangi görev, ne kadar sürdü, aynen göster ve sor.
- **Her playbook ayrı onay (Alp, 2026-12-21):** plan tablosu onaylandı diye sıradakine geçme — bir playbook bitince sonucu (recap +
  `failed` satırları aynen) göster, doğrula, **sonrakini sor** (saha: DNS'te `failed` varken sormadan 04-ntp'ye geçti, kullanıcı durdurdu).
  `failed` varsa "kritik değil" diye geçme: hangi host/görev, hata metni aynen, ne anlama geldiği (ölçülmüşse), sor.
- **Fiziksel sunucuda ağ ayarı yalnız `bond0` (Alp, 2026-12-21):** port/slave (`port1`, `port2` …) ve diğer bağlantılara dokunma; gerekiyorsa
  önce sor. Kitaplık DNS playbook'u tüm bağlantılara döngüyle yazıyorsa slave'lerde "ipv4 ayarı yapılamaz" `failed`'ı beklenir —
  kitaplık dosyasını değiştirme (kitaplık Alp'te); `-e` ile daraltılabiliyorsa daralt, değilse durumu söyle ve sor.
- **DNS (nmcli) sonrası uygula + doğrula (Alp, 2026-12-21):** DNS playbook'u profili değiştirir (`nmcli con mod`); çalışan cihaza geçmesi
  için uygulanmalı, yoksa resolv.conf eski kalır ve sonraki adımlar (NTP, Satellite, IPA) eski DNS'le çalışır. Kitaplıkta uygulayan adım
  yoksa `ansible/sablon/nm-uygula.yaml` (iş dizinine kopya):
  ```bash
  ansible-playbook -i <iş>/hosts.ini <iş>/nm-uygula.yaml -e baglanti=bond0 -e test_adi=<satellite FQDN> --check -l <sunucu>   # önce oku
  ansible-playbook -i <iş>/hosts.ini <iş>/nm-uygula.yaml -e baglanti=bond0 -e test_adi=<satellite FQDN> -l <sunucu>           # onayla, tek sunucu
  ```
  Yaptığı: profil (`ipv4.dns`) ↔ çalışan (`IP4.DNS`) karşılaştırır → farklıysa `nmcli device reapply bond0` (bağlantıyı **düşürmeden**
  uygular, ssh kopmaz) → çalışan DNS + `/etc/resolv.conf` + `getent hosts <test_adi>` doğrular; zaten uygulanmışsa dokunmaz.
  `systemctl restart NetworkManager` ya da `nmcli connection up bond0` **yapma** — uzaktan bağlantıyı koparabilir, yanlış ayarda sunucu
  konsolsuz kalır. reapply hata verirse dur, hata metnini aynen göster, sor (`con up` gerekiyorsa kullanıcı onayı + konsol/iDRAC hazır).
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
- **Ağlar (Alp, 2026-11-23):** `10.13.x.x` = **prod**, `10.14.x.x` = **alt ortamlar**; aralarında **kesin izolasyon** var (birinden
  ötekine erişim beklenmez). Satellite iki tarafa da SSH ile erişir — kurulum/okuma Satellite'tan yapılır. Bu yüzden `02-dns-nmcli`'deki
  `10.13.x` / `10.14.x` çifti çelişki değil, ortama göre seçimdir: sunucunun IP'si hangi ağdaysa o ağın değeri; ikisini karıştırma.
- **`ansible/group_vars/all.yml` kaynak değildir (saha ekranı 2026-11-23):** içindeki değerler ölçülenle uyuşmuyor — DNS `10.4.x` (iki adres),
  NTP ikinci `10.4.x` (kurumsal bilgide de "[doğrula]"), `sep_service_name: sep-service` (gerçek birim `sisamdagent`, G44),
  `xdr-agent`/`cis-agent` paket adları, `critical_services` içinde `firewalld` (kurumda firewalld kapalı), `satellite_server`
  `satellite.<alan>` (Satellite `srvsatellite`). Tahmin: örnek/şablon değerler. Bu dosyadan değer alma; DNS/NTP kurumsal bilgi + sunucuda
  ölçülen `resolv.conf`/`chronyc sources` ile. Bir playbook bu değişkenleri kullanıyorsa (`grep -rn base_dns_servers ansible/`) çalıştırmadan
  önce göster ve sor.
- **Çelişen değer = dur:** aynı ayar iki yerde farklıysa (G119: `group_vars/all.yml` `10.4.x` ↔ `02-dns-nmcli` `10.13.x`/`10.14.x`;
  Satellite `srvsatellite…` / `satellite…`) hangisinin kullanılacağını **sen seçme** —
  iki satırı dosya:satır ile göster, sor.
  Ansible önceliği (playbook `vars` > `group_vars`) hangisinin **uygulanacağını** söyler, hangisinin **doğru** olduğunu söylemez.
- **SEP kaynağı:** `07-sep-install` Satellite'taki `pub/SAL/1.4` dizininden kurar (saha ekranı). `SAL/1.4`, Broadcom'un Linux deposundaki
  dizin adıdır; Broadcom KB 222816 bunu 14.3 RU9 ile, başka bir KB 14.3 RU4 ile eşler — **sürüm bundan çıkarılmaz**, kurulu paket
  (`rpm -qa | grep -iE "sdcss|symantec"`) okunur. Alp (2026-11-23): en son kurulan **RU9**; eski sunucularda **RU4** de olabilir — filo
  karışık, sürümü her sunucuda ayrı oku. `08-sep-sinirlama` (kurum ekibinin playbook'u): SEP'in **bütün servisleri** sınırlanır
  (5 daemon: `cafagent`, `sisamdagent`, `sisidsagent`, `sisipsagent`, `sisevtd` — `/usr/lib/symantec/status.sh`, saha 2026-11-23) — sınır `sdcss.slice` + `sdcss-amd.slice` üzerinde (CPU %400,
  MemoryHigh 2G, Max 3G; kurumsal bilgi SEP kurulum akışı); denetim komutu `rke2-edr` §0.
- **Satellite sunucusunun kendisinde SEP (kurumsal bilgi, 2026-11-04):** Satellite paketleri kilitlidir — SEP kurulum/güncellemesinden
  **önce** `foreman-maintain packages unlock`, sonra SEP güncelleme + sınırlama playbook'u yalnız `-l <satellite sunucusu>`, **bitince**
  `foreman-maintain packages lock`. Kilidi açık bırakma; her adım ayrı komut, ayrı onay.
- **Adım adım, kullanıcı kontrolünde (Alp, 2026-10-14):** her adım bitince dur, sonucu göster, sonraki adımı **sor**.
  Araya başka iş girdiyse (disk düzeltme, reboot) önceki "X ile devam et" onayı düşer — sıradaki adıma yeniden sor.
  "Verilen işi sonuna kadar yap" (AGENTS.md) bu akışta adımın **içi** içindir, adımlar arası geçiş için değil.
- **Her zaman `-l <sunucu>` ile çalıştır** — playbook'ların çoğu `hosts: all`; limitsiz çalıştırma envanterdeki
  tüm sunuculara uygular. Birden çok yeni sunucuda önce birinde bitir, sonra diğerlerine geç.
- **DNS:** yalnız NetworkManager üzerinden (`nmcli`); RHEL'de `/etc/resolv.conf`'u NM yazar, elle düzenleme
  kaybolur (eski `resolv.conf` playbook'ları bu yüzden kaldırıldı). Değerler playbook içinde (2026-10-13'te Alp
  doğruladı): `spl*` bir DNS çifti, `stl*`/`sxl*`/`sdl*` başka bir çift kullanır — IP'leri playbook'tan oku.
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
- **Ön kontrol:** iki sunucu adı aynı IP'ye çözülüyorsa (`getent hosts`) o sunucuya hiçbir playbook çalıştırma —
  ikinci sunucuya giden iş ilkinin üstüne uygulanır. IP tahsisi/DNS kaydını düzeltecek ekibe bildir.

## 1. Devralma kontrolü

Anahtarla giriş henüz yoksa (yeni kurulum) önce ilk anahtar: `filo-kontrol` §2b `anahtar-gonder.py`.

Kendi işine başlamadan önce, önceki ekiplerin işini doğrula. Bir eksik varsa
**o ekibe geri gider**, sen düzeltmezsin.

```bash
hostnamectl                                  # FQDN doğru mu
getent hosts $(hostname -f)                  # DNS A kaydı çözülüyor mu
dig +short $(hostname -f)                    # AD ekibinin kaydı
timedatectl                                  # NTP senkron mu
chronyc sources -v | head                    # kaynak var mı, '^*' satırı
cat /etc/os-release | grep VERSION_ID        # beklenen sürüm mü
```

**Ping var, SSH "Connection refused" (G120):** RST geldi = makine ayakta, 22'de dinleyen yok ya da araya giren REJECT ediyor
(man 2 connect: ECONNREFUSED "No-one listening on the remote address"). "Henüz kurulmadı / firewall / sshd başlamadı" diye sıralama
yapma — ayıran kanıtı topla (salt-okunur, aynı makineden):

```bash
for ip in <ip1> <ip2>; do echo "$ip ttl=$(ping -c1 -W2 $ip | sed -n 's/.*ttl=\([0-9]*\).*/\1/p')"; for p in 22 3389 5985; do timeout 3 bash -c "echo > /dev/tcp/$ip/$p" 2>/dev/null && echo "  $p acik" || echo "  $p kapali"; done; done
```

- TTL: Linux varsayılanı 64 (`net.ipv4.ip_default_ttl`, ölçüldü), Windows 128 (Microsoft'un Windows 2000/XP TCP/IP belgesi; güncel
  Windows için doğrulanmadı). Her yönlendirici 1 düşürür → 60'lar Linux'a, 120'ler Windows'a işaret eder — **tahmin**, kanıt değil.
- 3389 (RDP) / 5985 (WinRM) açık, 22 kapalı → büyük olasılıkla Windows (tahmin); kullanıcıya söyle, talebi teyit ettir.
- Hepsi kapalı → OS'i ve sshd'yi sanallaştırma ekibine/konsola sor (devralma eksiği, onlara geri gider). Sen düzeltmezsin.
- Windows teyit edildiyse bu akış **biter** (saha G120: talep iptal). Özet yalnız ölçülenler: FQDN, IP (nslookup), ping, SSH sonucu,
  iptal sebebi (kullanıcının sözü). Verilmeyen alanı doldurma: CN verilmediyse `CN: verilmedi` — ekip adı ya da "2. onay" CN değildir.
  Dosyaya yazmadıysan "kayda geçti" deme.

Sık çıkan eksikler ve kime ait:

| Eksik | Kime |
|---|---|
| DNS A kaydı yok / yanlış | AD ekibi |
| Ters DNS (PTR) yok | AD ekibi |
| NTP senkron değil | şablon/sanallaştırma |
| Beklenen port kapalı | FW ekibi (talep aç) |

## 2. Satellite kaydı

```bash
subscription-manager status
subscription-manager identity                # zaten kayıtlı mı
```

Zaten kayıtlıysa tekrar kaydetme; şablondan gelen kayıt olabilir.

Kayıt (yan etkili, **onay al**, önce `-l <tek sunucu>`) — **kitaplığın subs playbook'u** (`playbook-katalog.py --ara subs`), yerinde.
Sonra aşağıdaki doğrulama. Doğrulama geçmezse (yarım kayıt, `cdn.redhat.com`) teşhis tablosu → kullanıcı onayıyla
**`ansible/sablon/satellite-kayit.yaml`** (saha 2026-12-21): iş dizinine kopyala, değerleri kitaplığın subs playbook'undan oku
(`grep -nEi 'org|activation|satellite' ansible/playbooks/*subs*`) ya da kurumsal bilgiden al, kullanıcıya göster,
`-e satellite=<FQDN> -e org=<org> -e 'aktivasyon_anahtari=<ad>'` ile koş.
Şablon: Satellite'a erişimi sınar → durumu okur → doğru kayıtlıysa dokunmaz → başka Satellite'a kayıtlıysa durur →
Satellite CA paketini (katello-ca-consumer) kurar → kaydeder (yarım kayıtta `--force`) → **doğrular** (adres = Satellite,
`redhat.repo`'da `cdn.redhat.com` yok, etkin depo > 0). Token/parola gerekmez. Kitaplık playbook'u "ok" dedi diye kayıt oldu
sayma — doğrulamayı yap.
Organizasyon/anahtar adını tahmin etme (yanlış anahtar yanlış yama setine bağlar); `register` komutunu elle yazma.
`katello-ca-consumer` **depoda yoktur** (kayıtsız sunucuda zaten depo yok): Satellite'ın web sunucusunda dosyadır —
`https://<satellite>/pub/katello-ca-consumer-latest.noarch.rpm` (Satellite üzerinde `/var/www/html/pub/`, Satellite 6 standardı; `ls` ile
doğrula). `dnf install katello-ca-consumer…` ile adla arama, kitaplık playbook'una bu adımı ekleme, ad-hoc `curl` ile parça parça kurma —
şablon bu URL'den indirip kurar (saha 2026-12-21).

Doğrulama:

Kurum Satellite'ı **Simple Content Access (SCA)** modunda: bu modda `Overall Status` sürüme göre `Disabled` ya da
`Registered` görünür (saha 2026-10-14: 9.2'de `Disabled`, 9.8'de `Registered`) — ikisi de **normaldir** — çıktının kendisi "This host has access to content, regardless of
subscription status" der (saha, 2026-10-14). Kayıt sorunu sanıp yeniden kayıt (`04-subs`/`register`) önerme;
kayıt kanıtı `identity` + `dnf repolist`'te kurum depolarının (`rhel-9-for-x86_64-baseos-rpms` …) görünmesidir.

```bash
subscription-manager status                  # SCA: "Disabled" + "Simple Content Access" satırı = normal
subscription-manager identity                # kayıtlı mı, hangi organizasyon/ortam
subscription-manager repos --list-enabled | grep -E '^Repo ID'
dnf repolist
```

**"Kayıtlı ama depo gelmiyor" teşhisi (salt-okunur; saha 2026-12-21):**

```bash
subscription-manager config | grep -Ei 'hostname|prefix|baseurl|repo_ca_cert'
grep -E '^\[|^baseurl|^enabled|^sslcacert' /etc/yum.repos.d/redhat.repo | head -20
curl -sS -o /dev/null -w '%{http_code}\n' -k https://<satellite>/pub/katello-server-ca.crt   # 200 değilse DNS/443/FW
```

| Görülen | Anlamı |
|---|---|
| `baseurl` = `cdn.redhat.com/<ORG>/<ortam>/…`, `sslcacert` = `redhat-uep.pem` | İçerik yolu Satellite'tan (org/ortam/content view) ama `rhsm.conf` hâlâ Red Hat CDN'i gösteriyor: Satellite CA'sı/adresi kurulmamış, kayıt yarım. Elle `rhsm.conf` düzeltme — `sablon/satellite-kayit.yaml` `-l <sunucu>` ile koşulur (CA paketini kurar, `--force` ile yeniden kaydeder, doğrular) |
| `enabled = 0` | Depolar kapalı; kayıt düzelince `subscription-manager repos --enable=<id>` (onaylı) |
| `curl` 200 değil | Kayıt sorunu değil, erişim sorunu (DNS/443) — FW/ağ ekibi |

Kayıt playbook'u "ok" dediği hâlde kayıt yoksa playbook'u oku ve şunları **kullanıcıya göster** (kitaplık dosyasını
izinsiz değiştirme): kayıt task'ında `failed_when: false` / `ignore_errors` / `ignore_subman_errors=true` hatayı gizler;
kayıt URL'sinde (global registration `curl … | bash`) aktivasyon anahtarı adında **boşluk** varsa URL bozulur
(Satellite'ın ürettiği komutta `+`/`%20` olur) ve `curl` reddeder; `curl -k` yerine `curl -fsS` hata kodunu gösterir.
Anahtar adını tahmin etme — Satellite arayüzündeki (organizasyon seçili iken) addan alınır. Playbook'ta açık token
görürsen yalnız "Vault'a taşınmalı, ekran görüntüsüne girdiyse yenilenmeli" de; değerini hiçbir yere yazma.
`force=true` gibi yeniden kayıt seçeneği varsa önce yalnız `-l <tek sunucu>`, diğerlerine geçmeden onay.

Kayıt başarısız olursa hata mesajını aynen göster. Satellite sunucusunun içi (content view, `hammer`)
kapsam dışıdır (`rhel-yonetim` → "Satellite kaydı"); sorunu Satellite yöneticisine ilet.

## 3. Güncelleme

**Hedef sürüm (Alp, 2026-10-14):** amaç sunucuyu sorunsuz biçimde **ana sürümünün en son minor'üne** getirmek
(RHEL 8 → 8'in, RHEL 9 → 9'un en sonu). Belirli bir minor'de kalacaksa Alp `subscription-manager release --set 9.4`
gibi sabitler; o zaman 9.4'ü geçmez. `release` boşsa (`Release not set`) en son sürüme gider — Satellite bunu
Content View ile yönetir:

- Kayıt varsayılan olarak ana sürümün CV'sine bağlanır (RHEL8 / RHEL9 / RHEL10); bu CV'ler genelde en son minor'ü
  taşır (2026-10-14 itibarıyla RHEL 9 için **9.8**).
- 9.4 özel durum: o sürümde tutulacak sunucular için ayrı bir CV yapıldı ve `release --set 9.4` ile sabitlendi.
  Kullanıcı istemedikçe sunucuyu bu CV'ye bağlama, `release` ayarına dokunma.
- Güncelleme sonrası `cat /etc/redhat-release` CV'deki minor'ü göstermeli; göstermiyorsa (ör. `release` boş ama 9.2'de
  kaldı) teslim etme, kullanıcıya bildir.

Güncellemeden önce oku, tahmin etme, sonucu kullanıcıya söyle:

```bash
subscription-manager release --show          # sabit minor var mı
cat /etc/redhat-release                      # şu anki minor
```

```bash
dnf check-update                             # önce ne geleceğini gör
dnf update --security --assumeno             # kuru çalıştırma
```

Uygulama (yan etkili, **onay al**): kurumun `06-dnf` playbook'u ile, `-l <sunucu>` vererek — önce playbook'u oku.
Aynı işi `ssh … "dnf update -y"` döngüsüyle yapma; `--skip-broken` ekleme (bozuk bağımlılığı sessizce atlar).
Sonucu playbook çıktısından (`failed=0`) oku; kendi "tamamlandı" mesajını basma — `| tail` çıkış kodunu yutar.

```bash
needs-restarting -r                          # yeniden başlatma gerekiyor mu (okuma)
```

**Güncelleme sırasında bağlantı koptuysa** işlem yarım kalmış olabilir. Hafızadan durum söyleme, sunucudan oku
(hepsi okuma; komutlar dnf 4.20'de denendi):

```bash
pgrep -a dnf                                 # hâlâ çalışıyor mu — çalışıyorsa bekle, ikinci dnf başlatma
dnf history list | head -5                   # son işlem tamamlandı mı ("Altered" sütununda E/EE = hata)
dnf history info last                        # son işlemin ayrıntısı
dnf check                                    # bağımlılık/çift paket sorunu
dnf repoquery --duplicates                   # yarım kalan işlemden çift paket
```

Sorun görürsen düzeltmeyi kendin seçme — çıktıyı göster, kullanıcıya sor.

`needs-restarting -r` sıfırdan farklı dönerse çekirdek ya da temel kütüphane
güncellenmiştir; yeniden başlatma gerekir. Bunu **teslimden önce** yap,
teslim ettiğin birime bırakma.

Yeniden başlatma sonrası:

```bash
uptime                                       # gerçekten yeniden başladı mı
systemctl --failed                           # açılışta düşen servis var mı
journalctl -p err -b --no-pager | tail -20
```

`systemctl --failed` boş olmalı. Değilse teslim etme, önce çöz.

## 4. Teslim öncesi son kontrol

```bash
subscription-manager status
dnf repolist
timedatectl
systemctl --failed
df -h
free -h
```

SELinux ve firewalld şablondan kapalı gelir — açmayı önerme; ama **durumu oku**: `getenforce` → `Disabled`, `systemctl is-active firewalld` → `inactive`/`unknown` beklenir. Aksi (`Enforcing`/`Permissive`, `active`) → raporda "kurum standardından sapma" satırı; düzeltme kararı kullanıcının (Alp, 2026-12-17).

**Birden çok sunucu (ya da teslim raporu) → tek komut + `filo-tablo.py --kv`** (değerleri sunucular arasında kopyalama riskini
kaldırır — saha G22/G36; `filo-kontrol` §5):

```bash
ansible <ad1,ad2,|grup> -i <envanter> -m shell -f 20 -T 10 --task-timeout 30 -t isler/cikti/filo/teslim -a 'echo fqdn=$(hostname -f); echo ip=$(hostname -I | cut -d" " -f1); echo surum=$(cat /etc/redhat-release 2>/dev/null); echo cekirdek=$(uname -r); needs-restarting -r >/dev/null 2>&1; r=$?; [ $r -eq 1 ] && echo reboot_gerekli=EVET; [ $r -eq 0 ] && echo reboot_gerekli=hayir; [ $r -gt 1 ] && echo reboot_gerekli=bilinmiyor-rc$r; echo satellite_org=$(subscription-manager identity 2>/dev/null | sed -n "s/^org name: //p"); echo repo_sayisi=$(dnf repolist --enabled -q 2>/dev/null | tail -n +2 | wc -l); echo saat_senkron=$(timedatectl show -p NTPSynchronized --value 2>/dev/null); echo basarisiz_servis=$(systemctl --failed --no-legend 2>/dev/null | wc -l); echo kok_doluluk=$(df --output=pcent / | tail -1 | tr -d " "); echo data=$(findmnt -n -o SOURCE /data 2>/dev/null || echo yok); echo sep=$(systemctl is-active sisamdagent 2>/dev/null); echo selinux=$(getenforce 2>/dev/null || echo yok); echo firewalld=$(systemctl is-active firewalld 2>/dev/null)'
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/filo-tablo.py isler/cikti/filo/teslim --kv
```

`*` işaretli hücre = diğerlerinden farklı (sapma); `reboot_gerekli EVET` → teslimden önce yeniden başlatma (kararı kullanıcı verir);
`basarisiz_servis` > 0 → `systemctl --failed`; `data yok` → disk adımı yapılmamış ya da gerekmiyor (talebe bak); `sep` = SEP ajanı
(`sisamdagent`, G44) `active` değilse kurulum adımına bak. Ölçüldü: AlmaLinux 10.2, ansible-core 2.16 (2026-10-21; burada
subscription-manager yok → `satellite_org` boş). Teslim raporu (§5) bu tablodan yazılır.

Sunucu bir **RKE2 kümesine node** olacaksa (Alp, 2026-10-21): teslimde sor — firewall/BT-Network erişim izni ve **BT-Storage NFS
izni** (NFSv3, paylaşımlar IP tabanlı kısıtlı → yeni IP paylaşım listesine eklenmeli) alındı mı? Ayrıntı: `rke2-node-ekle` tuzak 7.

## 5. Teslim raporu

Teslim ettiğin birime şunları yaz:

- FQDN ve IP
- RHEL sürümü ve çekirdek sürümü (`uname -r`)
- Satellite kaydı: organizasyon ve içerik görünümü
- Uygulanan güncellemelerin tarihi, yeniden başlatıldı mı
- Ek ağ erişimi gerekiyorsa FW ekibine talep açmaları gerektiğini belirt
- Bilinen eksik ya da beklemede olan bir şey varsa açıkça

Değerleri §4'teki `filo-tablo.py --kv` tablosundan **aynen** al (elle yazma). Rapor `rapor` becerisiyle CSV ya da HTML olarak da üretilebilir.

## Yapmayacakların

- SELinux / firewalld durumunu değiştirme (şablonda kapalı; açmayı da önerme)
- Şablondan gelen sıkılaştırma ayarlarını "kolaylık olsun" diye gevşetme
- Parola politikası, `sshd_config`, `auditd` yapılandırmasına dokunma

Bunların hepsi CIS uyumluluk denetiminde çıkar ve sunucu geri gelir.
