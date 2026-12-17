---
name: idm-erisim
description: IdM'e katılmış RHEL'de ssh/sudo denetimi, HBAC/sudo, AD grup eşleme, giriş sorunu (SSSD/KCM), IdM/AD port ve FW talebi. "hbac", "sudo kuralı", "ad grubu", "kim girebilir", "giriş yapamıyor", "access denied", "user not known", "permission denied", "sssd", "kcm", "idm port", "ldap/kerberos portu", "fw talebi" isteklerinde tetiklenir. Kurulum/trust `idm-kurulum`.
---

# IdM erişim denetimi — HBAC, sudo, AD grup eşleme

Kaynak: Red Hat *Managing IdM users, groups, hosts and access control rules* (HBAC; "Granting sudo access to an AD user"), *Configuring
authentication and authorization in RHEL* (SSSD sorun giderme) · SSSD kaynak kodu (`sssctl user-checks` varsayılan eylemi `acct`) — indirme
2026-10-24. **(Alp)** kurum · **(genel)** doğrulanmadı.

## 0. Kurum modeli (Alp)

Kullanıcılar MS AD'de. Linux sunucular IdM'e katılır; AD trust ile AD grupları IdM'de eşlenir; **ssh erişimi HBAC kuralıyla, yetki sudo
kuralıyla** verilir. Bu, CIS'in "root ssh kapat" maddesinin (5.1.20) kurumdaki **telafi** düzenidir (`rhel-cis` §0) — denetimde kanıt bu becerinin
çıktısıdır.

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Kim:** kullanıcı (AD adı) ya da AD grubu; hesap türü — **kişisel yönetici** mi, **servis hesabı** mı (ad kalıbı kurumsal bilgide: `grep -il hesap ~/ai/work/opencode/kurumsal/*.md`; §3c).
2. **Nereye:** hangi sunucu(lar) / host grubu.
3. **Ne:** denetim mi ("kim girebilir" — §3, okuma), sorun mu ("giremiyor / sudo çalışmıyor" — hata metni aynen, ne zamandan beri),
   yeni kural mı (§1–§2 — değişiklik, yetki).
4. **Yeni kural ise:** ssh erişimi mi, sudo mu, ikisi mi; sudo'da hangi komutlar; kimin onayıyla.
5. **Denetim kanıtı ise:** hangi madde / hangi dönem için (§4).

Sorma: kural listesi, grup üyeliği, `hbactest` sonucu — §3 okur.

## 1. AD grubu → IdM (RH yordamı; değişiklik — yetki)

1. AD'de grup (güvenlik grubu, kapsamı **global ya da universal**; `Domain users`/`Domain admins` gibi **domain local** gruplar kullanılamaz — RH).
2. IdM'de **external** (POSIX olmayan) grup: `ipa group-add --desc='…' <ad_x_external> --external`
3. AD grubunu/kullanıcısını tam adla ekle: `ipa group-add-member <ad_x_external> --external '<AD-GRUP>@<ad-alan>'` (SID'e çevrilir).
4. POSIX IdM grubu + external grubu üye yap: `ipa group-add <ad_x>` · `ipa group-add-member <ad_x> --groups <ad_x_external>`
5. HBAC ve sudo kuralları **POSIX gruba** bağlanır. RH: AD kullanıcılarının **ID override'ını sudo kuralında kullanma**.

## 2. HBAC (RH)

- Varsayılan `allow_all` kuralı herkese her yere izin verir. **Önce özel kuralları yaz, sonra `allow_all`'u kapat** — tersinde kimse giremez.
- Kural bileşenleri: kimler (kullanıcı/grup) · nereye (host/hostgroup) · hangi servis (`sshd`, `sudo`, …; servis grubu). HBAC yalnız **ek (supplementary)
  grupları** görür; kullanıcının birincil grubu (gidNumber) kurala yazılamaz.
- Sudo'da PAM hesap denetimi de çalışır: `sudo` HBAC servisine izin + sudo kuralı (komut/host/kullanıcı) birlikte gerekir (genel —
  `ipa hbactest --service=sudo` ve istemcide `sssctl user-checks -s sudo` ile doğrula; RH HBAC örneği `--service=sudo` ile sınar).

## 3. Denetim (okuma)

IdM sunucusunda (`ipa` komutları geçerli bir Kerberos bileti ister — bileti kullanıcı kendi oturumunda `kinit` ile alır; ajan parola girmez):
```bash
ssh root@<idm01> 'ipa hbacrule-find --sizelimit=200 | grep -E "Rule name|Enabled|User category|Host category|Service category"'
ssh root@<idm01> 'ipa hbacrule-show allow_all | grep -E "Rule name|Enabled"'
ssh root@<idm01> 'ipa hbactest --user=<kullanıcı>@<ad-alan> --host=<sunucu-fqdn> --service=sshd'     # kural sınaması (değiştirmez)
ssh root@<idm01> 'ipa sudorule-find --sizelimit=200 | grep -E "Rule name|Enabled|User category|Host category|Command category|RunAs"'
ssh root@<idm01> 'ipa group-show <ad_x> ; ipa group-show <ad_x_external>'                           # eşleme zinciri
ssh root@<idm01> 'ipa trust-show <ad-alan>; ipa idrange-find'
```
İstemci sunucuda (IdM'e katılmış — bilet gerekmez):
```bash
ssh root@<sunucu> 'authselect current | head -3; sssctl domain-list; sssctl domain-status idm.<ad-alan>'
ssh root@<sunucu> 'id <kullanıcı>@<ad-alan>; sssctl user-checks -s sshd <kullanıcı>@<ad-alan>'     # PAM acct = HBAC kararı, parola sormaz
ssh root@<sunucu> 'sssctl user-checks -s sudo <kullanıcı>@<ad-alan>; sudo -l -U <kullanıcı>@<ad-alan>'
ssh root@<sunucu> 'grep -E "^(PermitRootLogin|UsePAM|GSSAPIAuthentication)" /etc/ssh/sshd_config /etc/ssh/sshd_config.d/*.conf 2>/dev/null; sshd -T | grep -E "^(permitrootlogin|usepam|authorizedkeyscommand)"'
```
- `sssctl user-checks` eylemi verilmezse `acct` (hesap/HBAC) — `-a auth` parola sorar, kilit onu değişiklik sayar.
- `id` AD kullanıcısını çözemiyorsa sorun trust/SSSD'de (HBAC'a bakmadan önce) — RH "Narrowing the scope": `id` → `sssctl user-checks` → loglar.
- SSSD log düzeyini artırmak (`sssctl debug-level 6`) ve önbelleği silmek (`sssctl cache-expire`) **değişikliktir**; öner.

## 3b. Sorun: "bazı AD kullanıcıları giriyor, bazıları hiç bulunamıyor" — ID aralığı (saha, Alp 2026-12-16)

`ipa-ad-trust` aralığında UID = aralık başı + RID; otomatik aralık 200 000 kimlik → RID'i büyük kullanıcılar `id` ile **hiç çözülmez**.
Okuma: `ipa idrange-find` (AD aralığının boyu) · istemcide `id <kullanıcı>@<ad-alan>` · SSSD logunda "RID that is larger than the
ldap_idmap_range_size" benzeri satır ([RH 659243](https://access.redhat.com/solutions/659243)). Kurum ana ortamında aralık büyütülerek
düzeldi (200 000 / 1 000 000 000). Düzeltme ve riskleri (base değişirse UID'ler değişir): `idm-kurulum` §4 adım 7a — değişiklik, Alp onayı.

## 3a. Sorun: "SSSD sağlıklı ama AD kullanıcısı giremiyor" (Access denied / Permission denied) — saha 2026-12-14

**Saha olayı (Alp):** bir sunucuya ekipten kimse giremedi (ssh keyboard-interactive → `Access denied`); `sssd` servisi active, her şey
normal görünüyordu. `rm -f /etc/krb5.conf.d/kcm_default_ccache` ile düzeldi; RH case açılacak, **kök neden bilinmiyor**. Önceki olaylar
SSSD önbelleği / log katmanındaydı (`rm /var/lib/sss/db/*` / `sss_cache -E`) — bu olay **Kerberos bilet önbelleği** katmanında: o komutlar
`/var/lib/sss/db`'yi temizler, KCM biletleri ayrı yerde (`/var/lib/sss/secrets/`, `man sssd-kcm`) — biri ötekini düzeltmez.

**Neden dosyayı silmek düzeltir (ölçülen, `sssd-kcm-2.13.1`):** dosya `sssd-kcm` paketinin config dosyası (`rpm -qc sssd-kcm`, bayrak
`cn`), tek satırı `default_ccache_name = KCM:`; yorumu "KCM için `sssd-kcm.socket` etkin ve çalışır olmalı". Silinince `/etc/krb5.conf`'taki
`KEYRING:persistent:%{uid}`'e döner → KCM devre dışı ([BZ 1722842](https://bugzilla.redhat.com/show_bug.cgi?id=1722842)). Bu **geçici
çözümdür**; KCM'nin neden hata verdiği ayrı soru.

**Teşhis sırası (hepsi okuma; önce bunlar, `rm` önerme):**
1. `sssctl domain-status <alan>` — online mı, DC/GC'ye bağlı mı · `id <k>@<ad-alan>` · `getent passwd <k>@<ad-alan>` (çözmüyorsa sorun
   kimlik/trust katmanında → §3, ayrıca IdM **sunucusunda** da `id` dene: istemci aramaları sunucunun SSSD'sinden geçer).
2. `sssctl user-checks -s sshd <k>@<ad-alan>` — hesap/HBAC (§3). Geçiyorsa sorun kimlik doğrulama/bilet adımında.
3. Bilet önbelleği:
   ```bash
   grep -r default_ccache_name /etc/krb5.conf /etc/krb5.conf.d/; rpm -V sssd-kcm
   systemctl is-enabled sssd-kcm.socket; systemctl status sssd-kcm.socket sssd-kcm --no-pager | head -20
   ls -la /var/lib/sss/secrets/
   grep -iE "quota|maximum number|secrets|fail|error" /var/log/sssd/sssd_kcm.log* 2>/dev/null | tail -30
   grep -iE "KCM|create_ccache|quota|Matching credential|Connection refused|Permission denied" /var/log/sssd/krb5_child.log* 2>/dev/null | tail -30
   ```
4. Log yetmezse `sssctl debug-level 6` (değişiklik — öner), girişi tekrarlat, `krb5_child.log` + `sssd_<alan>.log` + `sssd_pam.log`.

**Belirtiden nedene (kaynaklı adaylar — hangisi olduğunu 3. adımın satırı söyler):**

| Logda | Neden | Düzeltme (değişiklik — onay) | Kaynak |
|---|---|---|---|
| `sssd_kcm.log`: "maximum number of stored secrets has been reached" / kota | KCM veritabanı kotası doldu, eski biletler silinmiyor (kullanıcı başına sınır; ör. ortak hesap çok oturum) | Etkilenen kullanıcı olarak `kdestroy -A`; kalıcı: `sssd.conf` `[kcm]` kotası (`max_uid_ccaches` 64, `max_ccache_size` 65536 — `man sssd-kcm`) | [RH 7030690](https://access.redhat.com/node/7030690), [BZ 1900973](https://bugzilla.redhat.com/show_bug.cgi?id=1900973) |
| `krb5_child.log`: "Disk quota exceeded" + `create_ccache` | Keyring ya da KCM kotası (disk değil) | Aynı; hangi kota olduğu `sssd_kcm.log`'da | [RH 5064481](https://access.redhat.com/solutions/5064481) |
| "No KCM server found" · "Connection refused" · "Matching credential not found" | `sssd-kcm` etkin değil / çalışmıyor / socket'e bağlanamıyor | `sssd-kcm.socket` etkinleştir/başlat; ya da KCM'yi bilinçli kapat (dosyayı `mv … .yedek-<tarih>` — `rm` değil) | [RH 6957367](https://access.redhat.com/solutions/6957367), [RH 7004156](https://access.redhat.com/node/7004156) |
| `secrets.ldb` bozuk/eski biçim, `kinit` de çalışmıyor | KCM veritabanı | `secrets.ldb`'nin **kopyasını al**, sonra kaldır + sssd-kcm yeniden başlat (bildirilen geçici çözüm) | [BZ 2088901](https://bugzilla.redhat.com/show_bug.cgi?id=2088901) |
| `create_ccache_dir` … "Permission denied" | Bilet dizini yanlış sahipli (`/run/user/<uid>`) | Dizin sahipliği | [BZ 986610](https://bugzilla.redhat.com/show_bug.cgi?id=986610) |
| `create_ccache` [13] Permission denied | Kullanıcı `/etc/krb5.conf`'u okuyamıyor | `chmod 644 /etc/krb5.conf` (önce `ls -l`) | [Citrix CTX695176](https://support.citrix.com/external/article/CTX695176/linux-vda-sssd-failed-to-authenticate-k.html), [RH 4005721](https://access.redhat.com/node/4005721) |
| TGT validation failed | AD bilgisayar nesnesinde eksik SPN / AD'de eski external trust kalıntısı | AD yöneticileri | [RH 2803371](https://access.redhat.com/solutions/2803371) |
| sshd: "Access denied … by PAM account configuration" | Kimlik doğrulama geçti, **hesap/HBAC** reddetti | §3 `hbactest` | (genel) |
| `id` AD kullanıcısını bulmuyor, tek yönlü trust | Tek yönlü trust keytab'ı (`/var/lib/sss/keytabs/`) | IdM sunucusunda keytab | [BZ 1681279](https://bugzilla.redhat.com/show_bug.cgi?id=1681279) |

- KCM'yi kapatmanın yan etkisi: bir RHEL 8 kaydında `kcm_default_ccache`'i KEYRING'e çevirmek **işe yaramadı**, `sssd-kcm`'i paketçe kaldırmak
  parola girişini bozdu ([BZ 2088901](https://bugzilla.redhat.com/show_bug.cgi?id=2088901)) — paketi kaldırma; dosyayı yedekleyerek devre dışı bırak.
- Paket güncellemesinde silinen config dosyası geri gelebilir (tahmin — `rpm -V sssd-kcm` gösterir); geri gelirse sorun tekrarlar →
  kalıcı karar RH case'ine göre. Case için: 3. adım çıktısı + `sos report`; `/var/lib/sss/secrets/`'ı case kapanana kadar silme.
- Filoda aynı risk (öneri, çalıştırma): dosyası olup `sssd-kcm.socket`'i etkin olmayan sunucular — `ansible … -m shell -a 'test -f
  /etc/krb5.conf.d/kcm_default_ccache && systemctl is-enabled sssd-kcm.socket'` (okuma).

## 3c. Sorun: birkaç hesap × birkaç sunucu, karışık sonuç ("User not known" / "Permission denied") — saha 2026-12-17

**Saha olayı (Alp):** başka bir ekibin servis hesabı (tarama aracı) bazı sunuculara giremedi. Ajan KCM düzeltmesini düşündü (o sunucuda
`kcm_default_ccache` yoktu — doğru eledi), sonra **kişisel yönetici hesabı** için "HBAC kuralı ekleyelim mi" diye sordu. Olgular:
servis hesabının "User not known"u `systemctl restart sssd` ile düzeldi (ajan bu adımı bilmiyordu); kişisel hesabın "Permission denied"ı
**arıza değildi** — o kişi o sunucunun sahibi ekipte değil. "User not known"un her iki hesapta da sürdüğü sunucularda sorun ağdı (FW kuralı).

**0. Hangi hesap (saha 2026-12-17, ikinci olay):** aynı oturumda başka biri "X sunucusuna bağlanamıyorum" dedi; ajan önceki işin
hesabını (başka bir kişinin yönetici hesabı) kullanıp "Permission denied" buldu ve o hesaba HBAC kuralı önerdi — yanlış kişi, yanlış çözüm.
Hesap **talep edenin kendi hesabıdır**: cümlede yoksa sor ("hangi hesapla, hangi hata?"); önceki işten, addan ya da sicilden türetme. **Kapsam talepteki sunucudur**: önceki işin sunucu tablosunu genişletme (sahada tek sunucu
sorusu 4 sunuculuk eski tabloya döndü).
Hata metni (ssh çıktısı) de sorulur — "bağlanamıyorum" ağ mı, parola mı, izin mi, bilinmez.
Kişinin gerçek denemesi sunucunun logundadır (okuma): `journalctl -u sshd --since today --no-pager | grep -i <hesap>` (RHEL 7: `/var/log/secure`)
— hata türü ve saati buradan; "kendiliğinden düzeldi" denirse de önce bu satırlar (önbellek kaydının bugün oluşması tek başına neden değildir).
Sunucuda deneme satırı **yoksa** istek sunucuya ulaşmamıştır: sorun erişim yolundadır (ayrıcalıklı erişim aracı/PSM oturumu, atlama sunucusu, ağ).
Kontrol makinesinden `nc`/ssh başarılı olması kullanıcının yolunu kanıtlamaz — "nereden, hangi araçla bağlanıyorsun?" diye sor.

**1. Önce tablo (okuma):** bildirilen her hesap × her sunucu için `sssctl user-checks -s sshd <k>@<ad-alan>` (eylem `acct`, parola sormaz)
+ `sssctl domain-status <alan>`. Birden çok sunucuda tek komut + `filo-tablo.py` (`filo-kontrol` §5); sonucu hesap/sunucu tablosu yap.

**2. Satırı oku:**

| Sonuç | Anlamı | Sonraki adım |
|---|---|---|
| Sunucuda **tüm** hesaplar "User not known" + `domain-status` offline | SSSD AD/IdM'e ulaşamıyor (ağ/FW, DNS, saat) | §3d port denetimi → FW talebi, `chronyc tracking`; SSSD'ye dokunma |
| Bir hesap **bir sunucuda** "User not known", başka sunucularda çözülüyor, domain online | O sunucunun SSSD durumu/önbelleği bayat | `systemctl restart sssd` (değişiklik — onay; sahada düzeltti) → aynı `user-checks`'i tekrar; düzelmezse `sss_cache -E` (önbellek silme — onay) |
| Bir hesap **her sunucuda** "User not known" | Kimlik katmanı: hesap AD'de yok/kilitli, trust, ID aralığı | §3b, `id` IdM sunucusunda |
| `pam_acct_mgmt: Permission denied` | Kimlik doğru, **HBAC izin vermiyor** | Arıza saymadan önce sor: bu hesap bu sunucuya girmeli mi? |
| "User not known" + `/etc/sssd/sssd.conf` yok, `sssd.conf.deleted` var | İstemci IdM'den **çıkarılmış**: `ipa-client-install --uninstall` sssd.conf'u bu ada taşır ve host anahtarlarını `/etc/krb5.keytab`'tan siler (FreeIPA `ipaclient/install/client.py` `uninstall()`) | Dosyayı geri kopyalamak **düzeltmez** (keytab yok). Ne zaman/kim: `/var/log/ipaclient-uninstall.log` başı. Düzeltme yeniden katılım: `idm-kurulum` §5 (`05-ipa`) — değişiklik, onay |
| `Success` ama ssh yine giremiyor | Kimlik doğrulama/bilet adımı | §3a (KCM) |

**3. "Permission denied" bir karar olabilir (kurum modeli, Alp; hesap türü ve ad kalıbı kurumsal bilgide — yukarıdaki `grep`):** servis hesapları erişim gerektirdikleri tüm sunuculara girer; kişisel
yönetici hesapları yalnız **ekibinin sahibi olduğu** sunuculara girer. Kişisel hesabın girmemesi çoğu zaman doğrudur.
- Önerme: kişiye özel HBAC kuralı; `--hostcat=all` / `--usercat=all` (herkese/her yere açar).
- Kişinin hesabı daha önce de birkaç sunucuda giremediyse: hesabın grupları eksik ya da AD'de kilitli olabilir (genel — AD kilidi AD yöneticisinde bakılır). Erişim **grup** üzerinden verilir (§1: AD grubu → external grup → POSIX grup → HBAC kuralı → hostgroup).
- Söyle: `ipa hbactest --user=<k>@<ad-alan> --host=<fqdn> --service=sshd` çıktısı (hangi kural eşleşti/eşleşmedi), hesabın grupları
  (`id <k>@<ad-alan>`); erişim gerekiyorsa hangi grup/hostgroup'a eklenmesi gerektiği — karar sunucunun sahibi ekibin ve Alp'in.

## 3d. Ağ erişimi — istemcinin IdM/AD uçları, güvenlik onayı ve FW talebi (Alp 2026-12-17)

"User not known" + domain offline (§3c) ya da yeni ağ/segment: istemcinin ulaşması gereken uçlar **sunucunun kendi ayarından** çıkar, elle
liste yazılmaz. Kaynak = istemci sunucunun kendisi (kontrol makinesinden yapılan deneme istemcinin yolunu kanıtlamaz).

| Hedef | Port | Kaynak |
|---|---|---|
| Her IdM sunucusu (SSSD'nin bulduğu + `ipa_server` + `/etc/ipa/default.conf`) | 80, 443, 389, 636 /tcp · 88, 464 /tcp+udp | RH *Port requirements for IdM* (istemcide giden yön) |
| AD DC'leri (trust alanı) | 88 /tcp+udp | RH *Ports required for communication between IdM and AD* (istemci tablosu), KB 357673 |
| DNS çözücüler (`/etc/resolv.conf`) | 53 /tcp+udp | RH tablosu (DNS) — SRV keşfi ve ad çözme |

Üç adım, hepsi okuma (`idm-port.py` ansible komutunu basar; IP'leri ve adları betik yazar, sen yazma):
```bash
python3 /root/ai/opencode/knowledge/skills/approved/idm-erisim/idm-port.py kesif <istemci|grup> -i <iş>/hosts.ini --ad <ad-alanı>   # basılan ansible satırını çalıştır
python3 /root/ai/opencode/knowledge/skills/approved/idm-erisim/idm-port.py kurallar          # isler/cikti/idm/kurallar.txt (TCP)
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/erisim-kural.py komut isler/cikti/idm/kurallar.txt -i <iş>/hosts.ini --dizin isler/cikti/idm/kural   # basılanları çalıştır
python3 /root/ai/opencode/knowledge/skills/approved/idm-erisim/idm-port.py talep             # tablo + "FW talebi" bölümü
```
- `--ad`: trust edilen AD alanı (kurumsal bilgi; bilinmiyorsa `kurallar` uyarısı `sssctl domain-list`'ten adı söyler → kesif'i onunla tekrarla).
- UDP ölçülemez (bash `/dev/tcp`): satırda "UDP — ölçülmedi"; talepte TCP ikiziyle birlikte yazılır. NTP kapsam dışı (`rhel-yonetim`).
- Sınıflar: **ZAMAN AŞIMI** → talep · **RED** (ağ açık, servis dinlemiyor) / **DNS YOK** / kaynağa erişilemedi → FW değil, ayrı teşhis ·
  deneme sonucu yok → "önce ölç". "Eksik yok" yalnız betiğin son satırı öyle diyorsa.
- **Kurum akışı (Alp):** `talep` çıktısındaki "FW talebi" bölümü (kaynak · hedef · port) → güvenlik ekibi onayı (e-posta) → FW ekibine
  değişiklik kaydı → FW ekibi uygular → **aynı `erisim-kural komut` + `talep` yeniden** → "eksik yok" görülmeden kapatma. Ajan e-posta/kayıt
  açmaz; tabloyu ve kısa metni verir.

## 4. Puan kartı / denetim kanıtı (CIS 5.1.20 telafisi, BDDK m.11)

```
IdM erişim · <sunucu/hostgroup> · <tarih> · yalnız okuma
allow_all: açık/kapalı (kanıt)
sshd HBAC kuralları: <kural> → <grup> → <hostgroup>   (hbactest sonucu)
sudo kuralları: <kural> → komut kategorisi (all / liste), RunAs
root ssh: PermitRootLogin <değer> — kurum kararı; telafi = yukarıdaki HBAC/sudo + kişisel AD hesabı
ölçülmedi: … (bilet yok vb.)
```
- `allow_all` açık → HBAC fiilen yok (herkes her yere): ⚠️ (karar Alp'in — kapatma sırası §2).
- Sudo kuralında komut kategorisi `all` + geniş hostgroup → ayrıcalıklı yetki geniş: bilgi olarak yaz (BDDK m.11/7 "ayrıcalıklı yetkiler yalnız
  gerekli kullanıcılara" — `bankacilik-uyum`).

## Yapmayacakların

- `ipa hbacrule-disable allow_all`, kural/grup ekleme-silme, `sssctl cache-expire`, `sss_cache -E`, `systemctl restart sssd`, `authselect select` — değişiklik (onay).
- Kişiye özel HBAC kuralı önermek — erişim gruptan verilir (§3c).
- AD tarafında grup/üyelik değişikliği — AD yöneticileri.
- Parola ya da bilet içeriğini ekrana basma.
