---
name: rhel-yonetim
description: RHEL sunucularda sistem yönetimi yaparken kullan — servis, log, paket, abonelik, Satellite (hammer), IdM (ipa). "servis", "systemctl", "journalctl", "dnf", "satellite", "hammer", "ipa", "idm", "abonelik", "repo", "kullanıcı ekle", "yerel kullanıcı", "sudo yetkisi" isteklerinde tetiklenir. Güncelleme ve yama için `rhel-guncelleme`.
---

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Hedef:** hangi sunucu(lar).
2. **İş:** okuma mı (durum, log), değişiklik mi (servis yeniden başlatma, paket, kullanıcı, Satellite kaydı) — değişiklikse CN/onay.
3. **Nesne:** hangi servis / paket / kullanıcı; log ise hangi zaman aralığı.
4. **Kullanıcı işi ise:** yerel kullanıcı mı, IdM/AD mi (→ `idm-erisim`).

Sorma: işletim sistemi türü, servis durumu, kurulu paket — okunur.

## Önce: gerçekten Linux mu

Filoda birkaç Solaris 11 sunucu var. Uzak bir sunucuda ilk komut:

```bash
uname -s        # Linux | SunOS
```

`SunOS` dönerse buradaki komutların çoğu geçersizdir — `solaris-ldom`
becerisine geç.

## Bilmediğin komutu uydurma

Bu ortam çevrimdışı: bir aracın sözdizimini arayamazsın. `hammer`, `ipa` ve
`subscription-manager` alt komutları sürümden sürüme değişir ve ezberden
yazılan komut ya hata verir ya da **yanlış şeyi yapar**.

Kural: sözdizimini bilmiyorsan **önce yardım çıktısını oku**.

```bash
command -v hammer && hammer --version
hammer --help
hammer host --help
hammer host list --help
```

**Kurumda kullanıcı yönetimi (Alp, 2026-10-21):** kişiler **Red Hat IdM** (Active Directory ile entegre) üzerinden giriş yapar —
sunuculara **yerel kullanıcı eklenmez**; geçici eklenen yerel kullanıcı sonra silinir. Erişim/yetki sorusunda yerel `useradd` /
`/etc/sudoers.d/` önerme; IdM tarafını (kullanıcı/grup, HBAC, sudo kuralı) söyle. Hazır "yerel admin kullanıcı ekle" playbook'u
görürsen bunu hatırlat.

IdM için:

```bash
ipa help topics
ipa help commands | grep -i user
ipa user-find --help
```

Yardım çıktısını okumadan `hammer` ya da `ipa` komutu çalıştırma. Araç
kurulu değilse kullanıcıya söyle, tahmin yürütme.

## Uzak sunucuya bağlanırken

`ssh` varsayılan olarak ulaşılamayan bir adreste dakikalarca bekler. Uzak
komutlarda **her zaman** bağlantı zaman aşımı ver:

```bash
ssh -o ConnectTimeout=5 -o BatchMode=yes <sunucu> 'df -h'
```

`BatchMode=yes` parola sorulmasını engeller: anahtar yoksa komut takılmak
yerine hemen hata verir. Agent'ın terminali olmadığı için parola istemi
zaten cevaplanamaz.

### Sunucu adını UYDURMA

Kullanıcı `test-sunucu` diyorsa komut `ssh test-sunucu` olur. Başına `user@`, sonuna
`.kurum.local` **EKLEME** — bu adlar `~/.ssh/config` içindeki takma adlardır.
`Ssh` aracı bunu zaten reddeder; elle `ssh` çalıştırırken de aynı kural.

```bash
ssh -G <ad> | head -3          # takma ad neye çözülüyor
```

## Sistem güncelleme

Paket yöneticisi `dnf`; `apt` RHEL ailesinde yoktur. Güncelleme, güvenlik
yaması ve yeniden başlatma kararı için `rhel-guncelleme` becerisine geç.

## Salt-okunur ile yan etkiliyi ayır

Önce durum topla, sonra değiştir. Değiştirmeden önce onay al.

**Güvenli, durum okuyan komutlar** — bunlar RHEL 8/9'da kararlıdır:

```bash
systemctl status <servis>
systemctl is-active <servis>
systemctl is-enabled <servis>
systemctl list-units --failed
journalctl -u <servis> -n 100 --no-pager
journalctl -p err -b --no-pager
dnf list installed <paket>
dnf check-update
rpm -qa | grep <paket>
subscription-manager status          # YALNIZCA RHEL
subscription-manager list --consumed # AlmaLinux/Rocky'de bu komut YOK
dnf repolist                         # her yerde çalışır, depo durumu
df -h ; free -m ; uptime
```

## Satellite kaydı (kurumda tek Satellite işi)

Tüm sunucular Red Hat Satellite'a kayıtlıdır; paketler (`dnf`) oradan gelir. Kurumda Satellite ile yapılan **tek
işlem sunucunun kaydıdır** — `ansible/sablon/satellite-kayit.yaml` (değerler kitaplığın `ansible/playbooks/*-subs.yaml`'ından;
CA paketi + kayıt + doğrulama; akış `rhel-teslim` §2; kendi `subscription-manager register` komutunu uydurma). Satellite sunucusunun içi (content view,
depo senkronu, `hammer`) bizim kapsamımız dışında. Kontrol (salt-okunur):

```bash
subscription-manager status          # SCA modunda "Overall Status: Disabled" NORMAL (bkz. rhel-teslim §2)
subscription-manager identity        # hangi Satellite/organizasyon
dnf repolist                         # depolar geliyor mu
```

**Yan etkili komutlar** — onaysız çalıştırma:

```bash
systemctl start|stop|restart|enable|disable
dnf install|remove|update
subscription-manager register|attach|unregister
hammer ... create|update|delete|remove
ipa ... -add|-mod|-del
```

`ipa` komutlarında son ek fiili belirtir: `user-find` okur, `user-add` yazar,
`user-del` siler. `-find`, `-show`, `-status` okur; `-add`, `-mod`, `-del`
değiştirir.

## journalctl okurken

- `-n 100` olmadan çalıştırma; log devasa olabilir ve bağlamı doldurur
- `--no-pager` şart, yoksa komut takılır
- `-p err` yalnızca hata seviyesi ve üstünü verir — önce bununla bak
- `--since "1 hour ago"` ile daralt
- Servisin kendi log dosyası varsa (`/var/log/...`) onu da kontrol et

## Kullanıcı "elle yapacağım" derse (saha 2026-12-11: DNS/NTP)

Komutu sen çalıştırmıyorsun ama verdiğin komut yine doğru ve geri alınabilir olmalı:
1. **Önce dosyayı göster:** değiştirilecek dosya için okuma komutu ilk satırda (`cat /etc/chrony.conf`, `nmcli -t -f NAME,DEVICE con show --active`).
2. **Yedek:** `cp -a <dosya> <dosya>.yedek-$(date +%F)` — `sed -i`'den önce.
3. **Kalıp eksiksiz:** chrony'de eski kaynak satırları `server` **ve** `pool` (RHEL varsayılanı `pool` satırıdır; saha 2026-12-11: yalnız `^server` silen komut verildi);
   önce `grep -nE '^(server|pool)' /etc/chrony.conf` çıktısını göster.
4. **Birden çok değer dönebilen alt kabuk yok:** `$(nmcli … --active)` birden çok bağlantı (ör. `lo`) dönerse komut bozulur → bağlantı adını
   önce listele, komuta adı açıkça yaz.
5. **"resolv.conf ver" denirse:** NetworkManager yönetiyorsa dosyayı elle yazmak yeniden başlatmada ezilir — bunu tek cümleyle söyle, nmcli komutu ver.
6. **Doğrulama:** `chronyc sources -v` + `chronyc tracking` (Kerberos/IPA join öncesi saat farkı; ≤ 5 dk), `cat /etc/resolv.conf`, `getent hosts <alan>`.

## Zarar verebilecek komutlar

Bunları **asla** onay almadan çalıştırma; izin sistemi çoğunu zaten reddediyor:

- `subscription-manager unregister` — sunucunun aboneliğini düşürür, yamalar durur
- `hammer host delete` — Satellite'ten sunucu kaydını siler
- `ipa host-del`, `ipa user-del` — kimlik kaydını siler, geri dönüşü zordur
- `dnf remove` — bağımlılıklarla birlikte beklenmedik paketleri kaldırabilir
- `systemctl stop` — üretim servisini durdurur
- `firewall-cmd --remove-*` — uzaktan erişimini kesebilirsin

Özellikle IdM'de: bir sunucuyu domainden çıkarmak (`ipa-client-install
--uninstall`) o sunucudaki tüm kimlik doğrulamayı bozar. Kendi bağlandığın
sunucuda çalıştırırsan oturumunu kaybedersin.

## Birden çok sunucu

Tek sunucudan fazlasına dokunacaksan `filo-kontrol` becerisine geç.
SSH döngüsü kurma, ad-hoc `ansible all -m shell` kullanma.

## Raporlama

Komutun **çıktısını** göster, özetleyip geçme — sistem yönetiminde ayrıntı
önemlidir. Ama uzun çıktıyı olduğu gibi yapıştırma; ilgili satırları seç ve
neden ilgili olduklarını söyle.

Bir şeyi doğrulamadıysan "çalışıyor" deme. Servisin ayakta olduğunu iddia
etmenin ölçüsü `systemctl is-active` çıktısını görmüş olmaktır.

## Bu becerinin sınırı

Burada `hammer` ve `ipa` için **komut referansı yok** — bilinçli olarak.
Sürüme bağlı oldukları için ezberden yazılmış bir referans yanlış bilgi
kaynağı olur.

Kendi ortamına özgü referansı oluşturmak için `beceri-gelistir` becerisini
kullan: gerçek sunucuda `--help` çıktısından üretir, çalıştırarak doğrular ve
sürüm notu düşer.
