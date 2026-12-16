---
name: idm-erisim
description: IdM'e katılmış RHEL'de ssh/sudo denetimi, AD grubu eşleme, HBAC/sudo kuralı, giriş sorunu (SSSD/KCM) — ipa hbactest, sssctl. "hbac", "sudo kuralı", "ad grubu", "grup eşleme", "kim girebilir", "giriş yapamıyor", "access denied", "kimse bağlanamıyor", "sssd", "kcm", "ccache", "idm erişim" isteklerinde tetiklenir. Kurulum/trust `idm-kurulum`. Yalnız okur; kural değişikliği yetki ister.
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

1. **Kim:** kullanıcı (AD adı) ya da AD grubu.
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

- `ipa hbacrule-disable allow_all`, kural/grup ekleme-silme, `sssctl cache-expire`, `authselect select` — değişiklik (yetki).
- AD tarafında grup/üyelik değişikliği — AD yöneticileri.
- Parola ya da bilet içeriğini ekrana basma.
