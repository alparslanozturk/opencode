---
name: idm-kurulum
description: Red Hat IdM (FreeIPA) sunucu/replika, AD trust kurulumu, IdM sertifikası (MSCA, subCA) yenileme; istemci katılımı ve yeniden kurulan istemciye ssh. "idm kur", "freeipa", "ipa-server-install", "replica", "ad trust", "ldaps sertifika", "subca değişti", "getcert", "ipa-client-install", "force-join", "password authentication is disabled" isteklerinde. Erişim `idm-erisim`. Değişikliktir.
---

# IdM sunucusu + AD trust — AD DNS'li ortam

Kaynak: Red Hat *Installing Identity Management* (RHEL 9: hazırlık §1, entegre DNS'siz kurulum, CA'sız kurulum, replica), *Installing trust
between IdM and AD* (önkoşullar, DNS, portlar, trust kurulumu), *Managing certificates in IdM* (web/LDAP sertifikası değiştirme: süresi dolmadan §15, tümünde dolmuş §16) — indirme
2026-10-24; *Planning IdM* (§3 replika topolojisi, §7 trust denetleyicisi/ajanı), *Preparing for disaster recovery* (§3),
*Managing certificates* §12 (CA yenileme sunucusu), *Migrating to IdM on RHEL 9/10* — 2026-10-25; *Using IdM Healthcheck* (§10 sertifika denetimi), `ipa-server-certinstall(1)`, `ipa-cacert-manage(1)` ve FreeIPA kaynağı
(`ipa_server_certinstall.py`, `ipapython/certdb.py` — PIN/şifresiz anahtar) — 2026-10-25. **(Alp)** kurum politikası (2026-10-24) · **(genel)** doğrulanmadı. Kurum alan/sunucu adları burada yok: `<ad-alan>` (ör. AD alanı),
`idm.<ad-alan>` (IdM alanı) — gerçek adı kullanıcıdan/envanterden al.

## 0. Kurum politikası (Alp, 2026-10-24)

- IdM alanı AD alanının alt alanı: AD `<ad-alan>` → IdM `idm.<ad-alan>` (Red Hat bu düzeni destekler: "example.com for AD and idm.example.com
  for IdM"; Kerberos realm = alanın büyük harfi, ör. `IDM.<AD-ALAN>`).
- **Tüm sunucular DNS ve NTP'yi MS AD'den alır** → IdM **entegre DNS'siz** kurulur; DNS kayıtlarını Alp listeler, **AD yöneticileri AD DNS'e girer**.
- **CA (Alp, 2026-10-25):** IdM **entegre CA ile** kurulur. Kurum (MSCA) sertifikası yalnız **https** (web arayüzü) ve **ldaps** için;
  ldaps'e de MSCA takılıp takılmayacağı **Alp'in kararı** (§3 A/B). Güvenlik birimi key + sertifikayı **base64 PEM** verir, anahtar
  **şifresiz** (PIN yok, PFX/keystore yok). Sertifika adı kalıbı (wildcard mı, sunucu FQDN'i mi) `[SAHA]` — §3.
- MSCA'da kök aynı kalıp **yalnız subCA yenilenebilir**; eski subCA IdM'de **durabilir** (Alp, 2026-10-25) — §6.3.
- Satellite'tan gelen VM'lerde kurum CA + subCA zaten güvenilir (Alp) — istemci tarafında CA dağıtma işi yok.
- **Disk (Alp, 2026-10-27, saha G112):** IdM sunucularına **100 GB disk**; logrotate Red Hat varsayılanında kalır (krb5kdc aylık, 12 ay,
  sıkıştırmasız — ~40 GB). Kurulumda ön kontrol §1'de disk boyutunu da oku; mevcut sunucular için büyütme `rhel-depolama` (değişiklik — onay ekranı).
- Kurulum dokümanı Alp'te var (**v2.0, 2026-12-16** — mevcut kurulum incelemesi + bu becerinin kaynaklı bilgisi); kurum ayrıntısı gerekiyorsa sahada yerelde kaydettirilir (`kurum-bilgisi-yerelde`).
- **Saha incelemesi (Alp ekranları, 2026-12-16):** ana ortamda topoloji **doğrusal** (1. sunucu ↔ 2. sunucu ↔ DRC; 1.–DRC segmenti yok → §2a);
  istemciler **AD DNS alanında** adlandırılmış (§5b); AD ID aralığı 200 000 → 1 000 000 000'a büyütülmüş (§4 adım 7a); DMZ ortamı entegre DNS ile
  kurulmuş (`--setup-dns`) — §0 politikasıyla farkı Alp'e sor, kendin düzeltme.

## 0a. Üretici/topluluk önerileri ↔ kurum seçimi (araştırma 2026-12-15, Alp sorusu)

Alp: "DNS AD'de, IdM alt alan, CA'yı yüklüyoruz — best practice ne?" Kurum seçimi değişmez; fark bilgi olarak söylenir, karar Alp'in.

| Konu | Öneri (kaynak) | Kurum (§0) | Not |
|---|---|---|---|
| Alan/realm | AD'den **farklı** DNS alanı ve realm; aynı alan olursa trust ve SRV ile otomatik sunucu bulma imkânsız ([FreeIPA Deployment Recommendations](https://www.freeipa.org/page/Deployment_Recommendations)) | `idm.<ad-alan>` alt alanı | Uyumlu |
| DNS | Alt alanı IdM'in **entegre DNS'ine yetkilendirmek** önerilen yol (aynı kaynak); RH entegre DNS'siz kurulumu da destekler (kayıtlar dış DNS'e elle) | Entegre DNS yok, kayıtlar AD DNS'te (§4 adım 5) | Sapma: IdM'e sunucu eklenince/çıkınca SRV kayıtlarını AD yöneticileri elle günceller — her değişiklikte `ipa dns-update-system-records --dry-run` listesini yeniden ver |
| Trust | Orman kökü ↔ IdM alanı arasında kurulur, alt alanlar arasında değil (aynı kaynak) | AD orman kökü `<ad-alan>` | AD'nin bir alt alanında **yalnız Linux** host varsa: `ipa realmdomains-mod --add-domain=<alt.ad-alan>` + trust'ı yeniden kur (aynı kaynak) — `[SAHA]` böyle alan var mı |
| CA | Üç seçenek: kendinden imzalı entegre CA · **AD CS'nin imzaladığı alt CA** (`ipa-server-install --external-ca --external-ca-type=ms-cs`, iki adımlı: CSR → MSCA imzalar → kuruluma zincirle devam; sonradan `ipa-ca-install --external-ca`) · CA'sız ([FreeIPA](https://www.freeipa.org/page/Deployment_Recommendations), [F. Tweedale — AD CS alt CA](https://frasertweedale.github.io/blog-redhat/posts/2017-08-14-ad-cs.html)) | Kendinden imzalı entegre CA + https/ldaps'e MSCA yaprağı (§3) | Alt CA seçeneğinde IdM CA zaten MSCA'ya bağlı olur → istemcilere ayrı CA güveni gerekmez; MSCA'nın alt CA vermesine izin vermesi ve varsa **name constraints**'in tüm IdM DNS adlarını (`idm.<ad-alan>`) kapsaması şart ([Name constraints](https://frasertweedale.github.io/blog-redhat/posts/2019-01-29-name-constraints.html)). CA türü **kurulumdan sonra değişimi zahmetli** — yeni kurulumda Alp'e bu seçeneği bir kez sor |
| IPv6 | Samba (trust) için IPv6 yığını açık olmalı (FreeIPA) | §1 tablosu | Uyumlu |
| Replika/DR | §2a (RH: ≥3 CA'lı replika, üçgen bağlantı) | 2+1 | §2a |

Kaynaklar 2017-2019 tarihli bloglar + FreeIPA wiki; komut bayraklarını kurulu sürümde `ipa-server-install --help` ile doğrula.
Sorun giderme (AD kullanıcısı giremiyor, KCM/bilet önbelleği, trust'ta `id` çözmüyor): `idm-erisim` §3a.

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **İş:** yeni IdM sunucusu mu, replika mı, AD trust mı, sertifika işi mi (§6), yalnız ön kontrol/takip mi (§1, §7 — okuma).
2. **Sunucu(lar):** aday sunucu adları ve hangi merkezde (§2a).
3. **Ad planı:** IdM alan adı, realm, NetBIOS adı — geri dönüşsüz; kullanıcıdan/envanterden gelir, uydurulmaz (§2).
4. **Sertifika:** kurum CA'sından alınan sertifika ve şifresiz anahtar hazır mı, dosya yolu (§3).
5. **AD tarafı:** DNS kayıtlarını AD DNS'e kim girecek; trust için AD yöneticisi hazır mı (§0, §4).

Sorma: IPv6, umask, saat, DNS çözümü, portlar — §1 okur. Kurulum komutu "kurulum yapacağım" + sunucu listesi gelmeden çalışmaz (§4).

## 1. Ön kontroller (okuma — her IdM sunucusu adayında)

```bash
ssh root@<idm-aday> 'hostname; getent ahosts $(hostname) | cut -d" " -f1 | sort -u; dig +short -x $(hostname -I | cut -d" " -f1); cat /etc/hosts; sysctl net.ipv6.conf.all.disable_ipv6; grep -o "ipv6.disable=[01]" /proc/cmdline; umask; chronyc sources | head -5; grep ^VERSION_ID= /etc/os-release; rpm -q ipa-server ipa-server-trust-ad 2>/dev/null'
```
| Şart | Kaynak | Not |
|---|---|---|
| **IPv6 çekirdekte açık** (ağda gerekmez) | RH hazırlık §1.3.1; trust önkoşulu | Kapalıysa CLDAP eklentisi açılmaz. **Kurum şablonunda IPv6 kapatılmış olabilir** (AGENTS) → `ipv6.disable=1` / `disable_ipv6=1` görürsen kurulumu durdur, Alp'e sor |
| FQDN, küçük harf, kalıcı; `localhost` değil; tek A + tek PTR | RH §1.5 | Ad kurulumdan sonra **değiştirilemez**; PTR birden çok ad dönerse httpd öngörülemez davranır |
| `/etc/hosts`: ya hiç kayıt yok ya da FQDN kısa addan önce, localhost satırında değil | RH §1.5 | |
| **root umask 0022** (kurulum sırasında) | RH §1.9 | CIS root umask'ı kısıtlar (`rhel-cis` §3) → kurulum oturumunda `umask 0022`; aksi halde ör. replica kurulamaz |
| Saat senkron (Kerberos ≤ 5 dk) | trust önkoşulu | NTP AD'den (Alp) |
| Temiz sistem (DNS/Kerberos/Apache/DS özel ayarı yok); fapolicyd kuralı engellemesin | RH §1.2, §1.10 | Kurulum dosyaları `/var/lib/ipa/sysrestore/`'a yedekler |

**Portlar (kurum firewalld kapalı; ağ güvenlik duvarı için liste):** IdM sunucuları arası ve istemciden: 80/443 TCP, 389/636 TCP, 88/464 TCP+UDP
(DNS 53 yalnız entegre DNS'te) · **AD trust:** 135 TCP, 445 TCP+UDP, 49152–65535 TCP (dinamik RPC), 3268 TCP (GC), 389 TCP+UDP; 138/139 gerekmez
(ipa-adtrust-install özeti listelese de) — RH trust "Ports". İstemci → AD DC Kerberos 88 (SSSD varsayılan TCP).

## 2. Ad planı (geri dönüşsüz — Alp onayı)

- Alan `idm.<ad-alan>`, realm `IDM.<AD-ALAN>`, sunucu FQDN'leri (`<idm01>.idm.<ad-alan>` gibi) — kurulumdan sonra değişmez.
- **NetBIOS adı** (trust): tek kelime, nokta yok, ≤ 15 karakter, AD'ninkinden **farklı** (genelde alanın ilk etiketi — IdM için `IDM`).

## 1a. Varsayılanlar — bayrak yazılmazsa (FreeIPA man + kaynak, master, 2026-12-16; Alp sorusu)

| | `ipa-server-install` | `ipa-replica-install` |
|---|---|---|
| CA | **varsayılan kurulur** (`--setup-ca` bayrağı yok; CA'sız ancak `--http-cert-file`/`--dirsrv-cert-file` ile) | **kurulmaz** — `--setup-ca` şart; yoksa sertifika işleri CA'lı sunucuya gider, sonradan `ipa-ca-install` |
| DNS | kurulmaz (`--setup-dns`) | kurulmaz (`--setup-dns`) |
| Trust | kurulmaz (`--setup-adtrust` / `ipa-adtrust-install`) | kurulmaz (`--setup-adtrust` = denetleyici; ajan için denetleyicide `--add-agents`) |

CA'sız replikada da `ipa-server-certinstall` ve `ipa-cacert-manage install` çalışır (kaynak: `ca_is_enabled` ortam geneli; yerel CA şartı
yalnız `ipa-cacert-manage renew`'da). Kurum: üç sunucu CA'lı → replikada `--setup-ca` her zaman. Okuma: `ipa server-role-find --role 'CA server'` /
`--role 'DNS server'`; eski denemeden named kalmış mı: `systemctl is-active named`.

## 1b. Kurulum parolaları (FreeIPA kaynağı `ipaserver/install/server/install.py` + `kerberos.ldif`, 2026-12-26; Alp: 6 karakterde kurulum takıldı)

İki ayrı parola sorulur: **Directory Manager** (LDAP'ın en yetkili hesabı — "LDAP parolası"; certinstall, `/root/cacert.p12`) ve **IPA admin** (`kinit admin`, web
arayüzü, replika). İkisi de **en az 8 karakter**, yalnız ASCII (Türkçe harf yok), `\` yok; DM en çok 63, başı/sonu boşluksuz. `*` olur, komut satırında tek tırnak
içinde. Aynı olabilir (kurulum karşılaştırmaz), hesaplar yine ayrıdır; üretimde farklı öner. Varsayılan politika: admin ömrü 90 gün, 6 hatalı denemede kilit
(`ipa pwpolicy-show`). Parolayı kullanıcı girer; sen üretme, sorma, dosyaya yazma — yalnız kuralı kurulumdan **önce** söyle.

## 2a. Topoloji — ana merkez 2 + DRC 1 (Alp, 2026-10-25)

Kurum düzeni: ana merkezde (`s…`) 2, DRC'de (`d…`) 1 IdM sunucusu — ad kalıbı `engine/AGENTS.md` "Sunucu adı → ortam".
- **Üçü de CA'lı** — RH (DR §3): "Configure three or more replicas to provide CA services"; tek CA sunucusu bozulursa ortam kaybolur.
  Replikalar `ipa-replica-install --setup-ca` (sonradan: `ipa-ca-install`).
- **Üçgen bağlantı** — RH: her replika en az 2 replikaya bağlı; veri merkezleri en az bir çift anlaşmayla (A1-B1 + A2-B2). Üç sunucuda bu
  her ikilinin bağlı olması demek, hem `domain` hem `ca` son ekinde. Okuma: `ipa topologysegment-find domain` · `ipa topologysegment-find ca`;
  eksik kenar (değişiklik): `ipa topologysegment-add domain <ad> --leftnode=<fqdn1> --rightnode=<fqdn2>` (aynısı `ca` ile).
- **Saha 2026-12-16:** ana ortam doğrusal (1–2–DRC); eksik 1.–DRC segmenti `domain` + `ca` için eklenmeli (değişiklik — Alp onayı). Okuma
  çıktısında her sunucunun ≥ 2 segmenti olmalı; RH: ≥ 2, 4'ten fazlası genelde gereksiz ([RH 9 — Optimizing the replica topology](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/tuning_performance_in_identity_management/optimizing-the-replica-topology_tuning-performance-in-idm)).
- **RH sapması (bilgi):** RH her veri merkezinde en az 2 replika önerir; DRC'de 1 var → o sunucu düşerse DRC'deki istemciler ana merkeze
  gider (tahmin: AD DNS'teki SRV kayıtları üç sunucuyu da listeler). Karar Alp'in; yalnız söyle.
- **CA yenileme sunucusu + CRL yayıncısı tek sunucudur** (RH §12: aynı anda tam bir yenileme sunucusu; varsayılan ilk CA sunucusu).
  Okuma: `ipa config-show | grep 'CA renewal'` · `ipa-crlgen-manage status` · `ipa server-role-find --role 'CA server'`.
  Ana merkez uzun süre kapalıysa (DR) DRC'ye taşı: `ipa config-mod --ca-renewal-master-server <drc-fqdn>`; CRL: eski sunucuda
  (erişilebiliyorsa) `ipa-crlgen-manage disable` → yenide `enable` — aynı anda iki CRL üreticisi olmaz (RH). RH: yenileme sunucusu uzun
  süre çevrimdışı kalırsa yenileme penceresi kaçar, sertifikalar tüm ortamda dolabilir.
- **AD trust:** RH — denetleyici (`ipa-adtrust-install` çalışan) trust kurar/değiştirir, AD'ye katılı makinelerin Kerberos isteklerini
  karşılar; ajan yalnız IdM istemcileri için AD kimliklerini çözer, Kerberos isteği işlemez; denetleyici daha geniş saldırı yüzeyi.
  DRC sunucusu en az **ajan** olmalı (`ipa-adtrust-install --add-agents`, ilk sunucudan); DR'de trust yönetimi de gerekecekse
  denetleyici (`ipa-replica-install … --setup-adtrust`) — hangisi olacağına **Alp karar verir**.
- **Sertifika:** her sunucu kendi FQDN'li MSCA sertifikasını alır (3 sertifika); yenilemeleri aynı güne koyma — RH §15 ön koşulu "başka
  en az bir replikada geçerli sertifika".

## 3. Sertifika (CA'lı kurulum — https/ldaps'e kurum MSCA'sı)

- CA'lı kurulumda IdM CA ana makine/servis sertifikalarını verir; **certmonger** bunları süresi dolmadan kendisi yeniler (RH *Managing
  certificates*). Kurulumda sertifika bayrağı verilmez; MSCA sertifikası kurulumdan **sonra** takılır (§6.1 → §6.2).
- Dış CA'nın imzaladığı web/LDAP sertifikasını IdM **yenilemez** — yenileme elle (§6), takibi §7.
- **Seçenek A — yalnız https MSCA:** LDAP sertifikası IdM CA'dan gelir, certmonger yeniler; elle iş sunucu başına 1 sertifika. IdM'e
  katılmamış ama ldaps'e bağlanan uygulama IdM CA'ya (`/etc/ipa/ca.crt`) güvenmeli (genel — katılmış istemcilere `ipa-client-install` /
  `ipa-certupdate` dağıtır).
- **Seçenek B — https + ldaps MSCA:** tüm VM'ler MSCA'ya zaten güvenir (Satellite); elle iş sunucu başına 2 sertifika; tümünde süresi
  dolarsa §6.4'teki elle NSS adımları LDAP'ı da kapsar.
- **Sertifika adı:** sunucu başına kendi FQDN'i SAN'da — RH: her IdM sunucusunun anahtar çifti ve subject'i farklıdır, ayrı yenilenir.
  ACME açıksa web sertifikasında SAN `ipa-ca.<idm-alan>` şart (`ipa-server-certinstall(1)`). Wildcard için RH belgesinde açık kural
  bulunamadı (2026-10-24) → **bilinmiyor**; FQDN'li iste, wildcard isteniyorsa önce test ortamında dene.
- **Şifresiz anahtar:** `--pin ''` ya da PIN isteminde Enter — FreeIPA kaynağı: PEM `PRIVATE KEY` / `RSA PRIVATE KEY` boş PIN ile
  parolasız okunur, parola yalnız `ENCRYPTED PRIVATE KEY` için. Kabul edilen biçimler: PEM, DER, PKCS#7, PKCS#8, ham anahtar, PKCS#12.
- **Takmadan önce dosyaları denetle:** `sertifika-kontrol.py <crt> <key> <subca.pem> <kok.pem> --ad <fqdn>` (`rancher-sertifika`
  becerisinde) — kalan gün, anahtar eşleşmesi, zincir, verify; özel anahtarı basmaz.
- `ipa-server-certinstall` zinciri IdM'in CA deposunda arar; yoksa durur ("Please run ipa-cacert-manage install and ipa-certupdate",
  FreeIPA kaynağı) → MSCA kök + subCA önce §6.1 ile eklenir.

## 4. Kurulum sırası (değişiklik — "kurulum yapacağım" + `sunucular:`)

1. Paket: `dnf install ipa-server ipa-server-trust-ad` (Satellite reposundan; `dnf install --assumeno` ile önce dene).
2. Sunucu (DNS'siz, entegre CA'lı, NTP'ye dokunmadan): `umask 0022; ipa-server-install --domain idm.<ad-alan> --realm IDM.<AD-ALAN>
   --netbios-name <NB> --no-ntp` — sertifika bayrağı yok (IdM CA kurulur); MSCA sertifikası kurulumdan sonra §6.1 → §6.2. `--no-ntp` chrony'ye dokunmaz (AD NTP'si kalır; RH NTP seçenekleri); parolalar etkileşimli
   girilsin, komut satırına/loga yazdırma. Bayrakları `ipa-server-install --help` ile doğrula (sürüme göre).
3. Kurulum sonunda `/tmp/ipa.system.records.<rastgele>.db` dosyası basılır — "kayıtlar DNS'e eklenmeden kurulum **tamamlanmış sayılmaz**" (RH).
4. **Trust hazırlığı:** `kinit admin` → `ipa-adtrust-install` (DNS'siz kurulumda eklenmesi gereken servis kayıtlarını listeler) — bunu yaptığın
   sunucu "AD trust controller" olur; bir kez çalıştırılır (RH).
5. **AD yöneticilerine gidecek liste (okuma):** `ipa dns-update-system-records --dry-run` — Kerberos/LDAP SRV, `_kerberos` TXT, `_ipa-ca` A ve trust
   kayıtları. Listeyi aynen ilet; IdM sunucularının A + PTR kayıtları ayrıca. AD tarafında koşullu yönlendirme yerine kayıtlar AD DNS'te tutulur (kurum).
6. Kayıtlar girildikten sonra doğrula (okuma, her IdM sunucusundan ve bir istemciden):
   ```bash
   dig +short -t SRV _kerberos._udp.idm.<ad-alan>.; dig +short -t SRV _ldap._tcp.idm.<ad-alan>.; dig +short -t TXT _kerberos.idm.<ad-alan>.
   dig +short -t SRV _kerberos._tcp.dc._msdcs.<ad-alan>.; dig +short -t SRV _ldap._tcp.dc._msdcs.<ad-alan>.
   ```
   RH: `ipa-adtrust-install`'dan sonra (IdM ya da AD entegre DNS kullanmıyorsa özellikle) DNS doğrulamasını her seferinde yap.
7. Trust: `ipa trust-add --type=ad <ad-alan> --admin <ad-yönetici> --password --range-type=ipa-ad-trust` (AD kullanıcılarına IdM ID üretir;
   AD'de POSIX öznitelikleri (uidNumber/gidNumber) tutuluyorsa `ipa-ad-trust-posix`) — AD kullanıcılarının UID/GID'leri bu seçimden gelir;
   hangisi olacağını AD'deki öznitelik durumuna göre **Alp karar verir**. Sonradan özel grup eşlemesi: `ipa idrange-mod --auto-private-groups=hybrid <range>` (RH).
7a. **ID aralığı — trust'tan hemen sonra, kullanıcılar girmeden:** otomatik AD aralığı 200 000 kimlik; RID'i büyük AD kullanıcıları hiç çözülmez
   ("bazıları giriyor, bazıları girmiyor"). RH çözümü: `ipa idrange-mod <AD-ALAN>_id_range --base-id=<b> --range-size=1000000000` + istemcilerde
   SSSD önbelleği temizliği ([RH 659243](https://access.redhat.com/solutions/659243)). Önce `ipa idrange-find` ile çakışma yok mu bak; **başlangıç
   (base-id) değişirse tüm AD UID/GID'leri değişir** (dosya sahipliği) — kullanıcılar girdikten sonra yalnız Alp kararıyla. Kurum ana ortamı:
   base 200 000, boy 1 000 000 000 (saha 2026-12-16). Teşhis: `idm-erisim` §3b.
8. Doğrulama: `kinit <kullanıcı>@<AD-ALAN>` · `ipa trust-show <ad-alan>` · `ipa server-role-find --role 'AD trust controller'` ·
   `smbclient -L <idm01-fqdn> -U <kullanıcı> --use-kerberos=required` (RH) · `id <kullanıcı>@<ad-alan>` · `ipa-healthcheck --failures-only`.
9. Replikalar (ana merkez 2. sunucu + DRC): aynı ön kontroller; `ipa-replica-install --setup-ca` (§2a); üçgeni tamamla (§2a); kendi MSCA sertifikası §6.2; trust ajanı/denetleyicisi gerekiyorsa `ipa-adtrust-install --add-agents` (RH).

## 5. İstemci katılımı (kurum playbook'u `05-ipa` — `rhel-teslim`)

`ipa-client-install --domain idm.<ad-alan> --mkhomedir --no-ntp` (NTP AD'den) — sunucu bulma DNS SRV kayıtlarıyla; kayıtlar yoksa `--server`
verilir (genel). Sonra `authselect current` (sssd profili beklenir) · `id <ad-kullanıcı>@<ad-alan>` · erişim kuralları → `idm-erisim`.
CIS taramasından **önce** katıl (`rhel-cis` §3 authselect notu).

## 5b. İstemci AD DNS alanında (`<ad>.<ad-alan>`) — RH: önerilmez (saha 2026-12-16: mevcut istemciler böyle)

RH *Installing trust between IdM and AD* bölüm 8: istemciyi AD'nin sahip olduğu DNS bölgesine koymak "önerilmeyen, sınırlamaları olan"
yapılandırma — **yalnız parola ile giriş** desteklenir (AD'den Kerberos SSO yok); katılım `--domain idm.<ad-alan>` ile (SRV otomatik bulma
kapanır); `/etc/krb5.conf` `[domain_realm]` eşlemesi istemci adına özel yapılmalı ki AD alanı istekleri IdM KDC'ye gitmesin; kısmi SSO için
AD bölgesinde CNAME + `ignore_acceptor_hostname = true`. RH önerisi: istemcileri ayrı bölgede (`idm.<ad-alan>`) adlandır. Mevcut hostların
adını değiştirmek büyük iş → yeni kurulumlarda hangi model **Alp karar verir**; yalnız söyle.
[RHEL 10 — Configuring IdM clients in an AD DNS domain](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/installing_trust_between_idm_and_ad/configuring-idm-clients-in-an-active-directory-dns-domain)

## 5a. Yeniden kurulan istemciye ssh — "Password authentication is disabled to avoid man-in-the-middle" (Alp, 2026-12-01)

**Neden:** IdM istemcisi olan kontrol makinesinde ssh, host anahtarını SSSD üzerinden IdM'deki host kaydından alır
(`man sss_ssh_knownhosts`: `KnownHostsCommand /usr/bin/sss_ssh_knownhosts %H`; eski kurulumlarda `ProxyCommand sss_ssh_knownhostsproxy` +
`GlobalKnownHostsFile /var/lib/sss/pubconf/known_hosts` — hangisi olduğunu kontrol makinesinde
`grep -rhiE "KnownHostsCommand|ProxyCommand|GlobalKnownHostsFile" /etc/ssh/ssh_config /etc/ssh/ssh_config.d/` gösterir). İşletim sistemi
yeniden kurulunca sunucunun anahtarı değişir, IdM'de **eskisi** durur → ssh anahtarı uyuşmaz der, parolayı da kapatır. Kayıt silinmez;
yeniden katılım `--force-join` ile yapılır (Alp).
[freeipa commit 7d54a6d](https://pagure.io/freeipa/c/7d54a6daaf0ef91d608d67b3c70e2d566868be05) (sss_ssh_knownhosts varsa KnownHostsCommand)

1. **İlk bağlantı (IPA henüz kurulmadı) — tek seferlik, yalnız yeniden kurulan sunucu için:** sistem ssh ayarını (IPA eki dahil) devre dışı
   bırak — `-F none` "no configuration files will be read" (`man ssh`):
   `ssh -F none -o GlobalKnownHostsFile=/dev/null -o UserKnownHostsFile=/dev/null -o StrictHostKeyChecking=no root@<ip> 'hostname'`.
   `-o ProxyCommand=none` yetmeyebilir — kontrol makinesi `KnownHostsCommand` kullanıyorsa o hâlâ çalışır (yukarıdaki grep).
   Ansible'da aynı ayar: `-e "ansible_ssh_common_args='-F none -o GlobalKnownHostsFile=/dev/null -o UserKnownHostsFile=/dev/null -o StrictHostKeyChecking=no'"`
   `[SAHA]` (sahada ölçülmedi — ilk kullanımda sonucu göster).
2. **Yeniden katılım:** `05-ipa` (kurum playbook'u, `--force-join`) — işin `hosts.ini`'si ile. Yeniden katılım yeni SSH anahtarlarını IdM'e
   yazar ([RHEL 10 — Re-enrolling an IdM client](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/installing_identity_management/re-enrolling-an-idm-client)).
   Zorla katılım, kayıt `host-disable` ile kapatılmadıysa ve istemci `--uninstall` ile kaldırılmadıysa çalışır
   ([FreeIPA — Forced client re-enrollment](https://www.freeipa.org/page/V3/Forced_client_re-enrollment)).
3. **Doğrula:** ayarsız `ssh root@<sunucu> hostname` çalışmalı. Hâlâ uyuşmazsa karşılaştır (okuma): sunucuda
   `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` ↔ `ipa host-show <fqdn> --all | grep -i sshpubkeyfp`. IdM'deki eskiyse düzeltme
   `ipa host-mod <fqdn> --sshpubkey="$(cat …pub)"` (değişiklik — onay)
   ([freeipa-users, 2015](https://listman.redhat.com/archives/freeipa-users/2015-November/020098.html)).

## 6. MSCA sertifika işleri (değişiklik — elle; IdM CA'nın verdiklerini certmonger yeniler)

Her adım her IdM sunucusunda ayrı; Directory Manager parolası istenir (etkileşimli gir, komut satırına yazma). Servisler kendiliğinden
yeniden başlamaz (`ipa-server-certinstall(1)`). Realm'in tireli biçimi: `dirsrv@IDM-<AD-ALAN>` (RH örneği `dirsrv@IDM-EXAMPLE-COM`).

**6.1 MSCA kök + subCA'yı IdM'e tanıt** (ilk kurulumdan sonra bir kez; yeni subCA geldiğinde yeniden):
`ipa-cacert-manage install kok.pem` · `ipa-cacert-manage install subca.pem` — dosya başına **tek** sertifika (komut yalnız ilkini okur, RH)
→ `ipa-certupdate` **tüm IdM sunucularında ve istemcilerde** (man) → `ipa-cacert-manage list` (okuma). `install` IdM CA'yı değiştirmez,
bilinen CA ekler (man).

**Saha dersi (Alp notları, 2026-12-16):** başarılı sıra `ipa-cacert-manage install kök` → `install subca` → `ipa-certupdate` →
`ipa-server-certinstall -w -d <key> <fullchain>` → `ipactl restart` (komut çıktısı "Please restart ipa services"); eski notlardaki
`-p <parola> -n <takma ad> -t C,,` gerekmedi — parolayı komut satırına yazma, sorulsun. `ipa-certupdate` atlanınca certinstall zinciri bulamaz.

**6.2 Takma / süresi dolmadan yenileme** (RH §15; ön koşul: başka en az bir replikada sertifika geçerli):
`ipa-server-certinstall -w --pin '' <key> <crt>` (web) · B seçeneğinde ayrıca `-d` (LDAP) → `systemctl restart httpd` (+ B'de
`dirsrv@<REALM-TIRELI>`) → istemcilerde `ipa-certupdate` (RH) → §7 canlı uç kontrolü.

**6.3 Yeni subCA (kök aynı):**
1. Yeni subCA'yı 6.1 ile ekle ve `ipa-certupdate`'i her yerde çalıştır — yeni subCA'nın imzaladığı yaprağı **bundan önce takma**
   (zincir denetimi durdurur).
2. Yeni subCA aynı ada (subject) sahipse: man — aynı subject'li CA'lar birlikte durabilir, NSS takma adı aynı kalır; doğru zincir için
   **AKID/SKID** uzantıları şart → `openssl x509 -noout -ext authorityKeyIdentifier,subjectKeyIdentifier -in subca.pem` (okuma).
3. Yeni yaprakları 6.2 ile tak; §7 ile uçların yeni zinciri gönderdiğini doğrula.
4. Eski subCA **durabilir** (Alp). Temizlik istenirse: `ipa-cacert-manage prune` süresi dolmuş CA'ları siler; tek tek
   `ipa-cacert-manage delete <takma-ad>` (önce zincirin yaprak tarafı) → her yerde `ipa-certupdate` (man). Sürümde varlığını
   `ipa-cacert-manage --help` ile doğrula.
5. Satellite'tan gelen VM'lerin sistem güvenine yeni subCA'nın kimin tarafından eklendiği `[SAHA]` — uç ara CA'yı göndermiyorsa
   (§7 uyarısı) bu belirleyici olur.

**6.4 Süresi dolmuş:** tek sunucuda dolmuş, başka replikada geçerli → 6.2 yeter (RH §15 ön koşulu). **Tüm sunucularda** dolmuş → RH §16
yordamı, adım adım belgeden: önce yedek (`/etc/dirsrv/slapd-<REALM-TIRELI>/`, `/etc/httpd/alias`, `/var/lib/certmonger`,
`/var/lib/ipa/certs/`; isteğe bağlı `/var/lib/ipa/private`, `/var/lib/ipa/passwds`) → farklı CA ise 6.1 → web sertifikasını
`/var/lib/ipa/certs/`'e kopyala → LDAP için NSS'e `certutil`/`pk12util` ile elle → httpd + dirsrv yeniden başlat → her sunucuda
`ipa-server-certinstall -w/-d` ile kayda geçir (`--pin ''`). Tahmin (belgede yazmıyor): A seçeneğinde LDAP sertifikası IdM CA'dan
geldiği ve certmonger yenilediği için §16'nın LDAP adımları gerekmeyebilir — uygulamadan önce `getcert list` ile LDAP sertifikasının
durumuna bak.

## 7. Sertifika takibi (okuma — süresi dolmadan yakala; kurum kararı: otomatik izleme yok, on-demand)

- **Canlı uç:** `sertifika-kontrol.py --uc <fqdn>:443 --uc <fqdn>:636 kok.pem` — sunucunun gönderdiği zincir, kalan gün (❌ < 30,
  ⚠ < 120; `--esik`), SAN, verify (kök dosyasıyla), "uç yalnız yaprağı gönderiyor" uyarısı. Her IdM sunucusu için.
- `getcert list` — certmonger'ın takip ettiği sertifikalar (durum, bitiş). MSCA yapraklarının burada görünüp görünmediği bilinmiyor →
  MSCA için esas kontrol canlı uç.
- `ipa-healthcheck --source=ipahealthcheck.ipa.certs --failures-only` — certmonger süreleri (varsayılan bitişe 28 gün kala uyarı;
  `/etc/ipahealthcheck/ipahealthcheck.conf` → `cert_expiration_days`) ve sertifika dosyaları (RH Healthcheck §10).
- `ipa-cacert-manage list` — IdM'in tanıdığı CA'lar (yeni subCA eklenmiş mi).
- Sonucu kalan güne göre sıralı bildir; ❌ olan sunucu için 6.2'yi öner, uygulamak değişikliktir.

## Yapmayacakların

- IPv6 kapalı sunucuya kurulum; FQDN/realm'i "sonra düzeltiriz" diye geçici adla kurma.
- Entegre DNS (`--setup-dns`) kurma — kurum DNS'i AD'de (Alp).
- AD DNS'e kendin kayıt girme / AD'de değişiklik — listeyi AD yöneticilerine Alp iletir.
- IdM **sunucusunu** leapp ile yükseltme — RH: RHEL 8→9 ve 9→10 yerinde yükseltme desteklenmez (istemciler leapp ile olur). Yol: yeni
  sürümde replika (`--setup-ca`, gerekiyorsa `--setup-adtrust`) → CA yenileme + CRL rolünü taşı (§2a) → eskiyi `ipa-server-install --uninstall`;
  sürüm karışıklığını uzun tutma (RH: veri bozulmasına kadar gidebilir). Kurum şimdilik RHEL 9'da kalıyor (Alp, 2026-10-25).
- Yeni subCA'yı 6.1 + her yerde `ipa-certupdate` yapmadan o subCA'nın imzaladığı yaprağı takma.
- MSCA yaprağı için `ipa-cacert-manage renew` — bu komut IdM CA'nın kendi sertifikası içindir (man); yaprak 6.2 ile değişir.
- `allow_all` HBAC kuralını özel kurallar yazılmadan kapatma (herkesin erişimi kesilir) → `idm-erisim`.
