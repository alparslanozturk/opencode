---
name: filo-kontrol
description: Aynı kontrolü birden çok sunucuda çalıştırıp sorunluları ayıklarken kullan — ansible ad-hoc + `--tree` + `filo-tablo.py` (sunucu başına durum, sapmalar, anahtar=değer tablosu, çıktısı gelmeyenler). "filoda", "hepsinde kontrol et", "kaç sunucuda", "hangi sunucularda", "hepsinde aynı mı", "erişim var mı", "fw talebi", "ip bloğu" isteklerinde tetiklenir. Envanter/playbook için `ansible`.
---

Doğrulandı: ansible-core 2.16.16, AlmaLinux 10.2 — 2026-08-29

**SSH döngüsü kurma.** `for h in ...; do ssh $h ...; done` kalıbı sırayla
çalışır, tek bir ulaşılamayan sunucuda takılır ve çıktısı ayrıştırılamaz.
Ansible ad-hoc bunu tek komutta, paralel ve makine okunur biçimde yapar.

## 0. Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Ne kontrol edilecek:** hangi soru (sürüm, servis, disk, erişim …) — tek cümleyle; "genel bak" ise hangi başlıklar.
2. **Kapsam:** hangi envanter dosyası ve grup / sunucu listesi (serbest yazım olur: ad, kısa ad, aralık).
3. **Komut nereden çalışacak:** bu makineden mi, başka ortamın makinesinden mi (erişilemeyen ortam → §7 son madde, `uzak-envanter`).
4. **Çıktı:** ekranda özet mi, tablo/CSV/rapor mu (`rapor` becerisi).

Ölçülebileni sorma: kimin kapsandığı (`--list-hosts`), erişim, değerler — §1–§7 komutları ve `filo-tablo.py` / `erisim-blok.py` toplar.
Sunucu listesi verilmiş kontrol işi ("bu sunucularda … kontrol edeceğiz"): önce `ansible/is-envanter.py kontrol-<ad> <liste>`
→ `isler/is/<gün>-kontrol-<ad>/hosts.ini`; aşağıdaki komutlar `-i` ile o envanterde. Bu beceri yalnız okur; değişiklik isteniyorsa "Sınır" bölümü.

## 1. Kimi kapsıyorsun — önce bunu gör

```bash
ansible-inventory --graph
ansible <grup> --list-hosts
```

Yanlış envanterle çalıştırılan bir kontrol yanlış sonuç verir; bozuk INI
sessizce boş envanter üretir (bkz. `ansible`).

## 2. Salt-okunur kontrolü çalıştır

```bash
ansible <grup> -m command -a "chronyc tracking" -o
ansible <grup> -m command -a "systemctl is-active splunkforwarder" -o
ansible <grup> -m command -a "df -h /var" -o
```

`-o` her sunucuyu **tek satıra** basar; onlarca sunucunun çıktısını okunur
kılan şey budur. Ölçülen biçim:

```
web01 | CHANGED | rc=0 | (stdout)  20:28:50 up 6 days, load average: 0.00
```

**`-o`'yu yalnızca tek satırlık çıktılarda kullan.** Çok satırlı çıktıda
(`chronyc sources`, `df` tablosu) satır sonları `\n` olarak kaçırılıp tek
satıra sıkışır ve okunmaz hâle gelir — ölçüldü. Çok satırlı çıktı için
`--tree` kullan (aşağıda).

### `CHANGED` seni yanıltmasın

Ölçüldü: `-m command` salt-okunur bir komutta bile **`CHANGED`** yazıyor.
`uptime` çalıştırdın diye hiçbir şey değişmedi. Raporda "34 sunucu
değiştirildi" deme — `command` modülü her zaman böyle davranır.

Gerçekten değişiklik yapıp yapmadığını anlamak için modüle bak, çıktı
etiketine değil.

## 2a. Hazır okuma: ssh + IdM istemcisi + Satellite kaydı (saha 2026-11-28)

Sunucu listesiyle "ssh erişimi, ipa-client kurulu/yapılandırılmış mı, Satellite'a kayıtlı mı" sorusu — önce envanter
(`is-envanter.py kontrol-<ad> <liste>`), sonra tek komut, sonra tablo. Root gerekmez (`-b` yok):

```bash
ansible all -i isler/is/<gün>-kontrol-<ad>/hosts.ini -m shell -f 10 -T 10 -t isler/cikti/filo/kontrol -a 'echo ipa_paket=$(rpm -q ipa-client >/dev/null 2>&1 && echo var || echo yok); echo ipa_yapilandirma=$(test -s /etc/ipa/default.conf && echo var || echo yok); echo ipa_alan=$(awk -F" *= *" "/^domain/{print \$2; exit}" /etc/ipa/default.conf 2>/dev/null); echo sssd=$(systemctl is-active sssd 2>/dev/null); echo rhsm_sunucu=$(awk -F" *= *" "/^hostname/{print \$2; exit}" /etc/rhsm/rhsm.conf 2>/dev/null); echo rhsm_kayit=$(test -s /etc/pki/consumer/cert.pem && echo var || echo yok)'
python3 <filo-kontrol>/filo-tablo.py isler/cikti/filo/kontrol
```

- **ssh erişimi** = sunucunun çıktısı geldi mi; gelmeyen/UNREACHABLE olan tabloda ayrı listelenir (giriş/sudo hatası mesajıyla).
- **Erişim testi yalnız bu komutla ya da `ansible <adlar> -i <hosts.ini> -m ping`** (root + public key). Parola yok: `sshpass`,
  `-o PubkeyAuthentication=no`, `ansible_password` kilitte reddedilir (saha 2026-12-08: ajan tahmin ettiği parolayla denedi, sshpass'ın
  `exit 5`ini — yalnız "verilen parola yanlış" demek — "sunucu parolayı reddediyor" diye raporladı; kullanıcı aynı sunucuya anahtarla
  giriyordu). Anahtarla giriş olmuyorsa ansible'ın hata satırını aynen yaz ve sor; IP/ad/DNS gibi sebep tahmini yapma.
- **ssh hatasının nedenini tahmin etme** (saha 2026-11-28: ajan "Not allowed at this time" için "FW/IDS" dedi, kanıtsız). Hata
  metnini **aynen** yaz; TCP 22 açık + karşıdan metin geliyorsa bağlantı sunucuya/araya ulaşıyor demektir — kaynağı (sshd ayarı, PAM,
  ağ cihazı) ölçülmeden "FW" deme, "neden bilinmiyor — sunucu sahibi/ağ ekibi bakmalı" de. FW talebini yalnız TCP 22 kapalıysa öner.
- **`Not allowed at this time`** (TCP açık, banner yerine bu satır): OpenSSH ≥ 9.8 sshd'nin **PerSourcePenalties** reddidir — sunucu,
  bizim kaynak IP'mizi (başarısız giriş, kimliksiz bağlantı, LoginGraceTime aşımı birikince) bir süre cezalı sayar; FW değil
  (kaynak: OpenSSH srclimit.c; saha 2026-11-28, 6 sunucu). Yapılacak: **denemeyi kes** (her `nc`/ssh denemesi kimliksiz bağlantı
  olarak cezayı uzatabilir), sonucu "sshd kaynak IP cezası — süre dolunca açılır" diye yaz; kalıcıysa sunucu sahibi `sshd -T | grep -i
  penalt` ve `journalctl -u sshd | grep -i penalt` ile bakar, gerekiyorsa yönetim sunucusu `PerSourcePenaltyExemptList`'e girer
  (sunucuda değişiklik — bu işte yapılmaz, kullanıcıya bildir). Erişim testi için `for … nc` döngüsü yazma — ansible ping çıktısı yeter.
- `ipa_paket=var` + `ipa_yapilandirma=yok` → paket kurulu, `ipa-client-install` çalışmamış. `sssd` active değilse giriş yine olmaz.
- `rhsm_kayit=var` → sertifika var (kayıtlı); hangi Satellite'a: `rhsm_sunucu`. Kaydın geçerliliği (iptal/süre) bu okumayla
  kesinleşmez — gerekirse tek sunucuda `subscription-manager status` (root ister).
- Eksikleri düzeltmek **değişikliktir** — bu işte yapma; tabloyu ver, kullanıcıya sor (`rhel-teslim`, `idm-kurulum`).

## 2b. Yeni kurulan sunucuya ilk anahtar — playbook (saha 2026-12-21, Alp)

Yeni kurulmuş (fiziksel/sanal) sunucuda yönetim makinesinin anahtarı henüz yoktur; ilk girişte **bir kez** root parolası gerekir.
Bu kurumun standart işidir (Alp: "ping'den sonra SSH key gönder playbook'umuz var"), engel değildir. Kilit yalnız parolanın komut
satırına/envantere yazılmasını (`ansible_password=`, `--extra-vars`, `sshpass`) reddeder. Sıra:

0. **Hangi anahtar:** yönetim makinesinin (Satellite) **varsayılan** anahtarı (`~/.ssh/id_rsa` vb.) — ssh/ansible kendisi seçer.
   Yeni anahtar **üretme** (`ssh-keygen`), `--private-key`/`-i`/`IdentityFile`/`ansible_ssh_private_key_file` **verme** — kilit reddeder
   (saha 2026-12-21: ajan `id_b300` üretip sunuculara onu yükledi, sonra hep `--private-key` ile bağlanmaya çalıştı).
   **Anahtar değiştirirken eskisini en son sil:** yeni (varsayılan) anahtarı ekle → `-m ping` ile varsayılan anahtarla giriş SUCCESS →
   ancak sonra eski satırı/dosyayı sil. Önce silmek erişimi keser (saha 2026-12-21: ajan `id_b300`'ü id_rsa eklenmeden sildi, parolaya
   dönüldü). `permission.rejected: shell` = o komut (ör. `sshpass`) ayarda yasak — shell aracı kapalı değil; §2b yoluna geç.
1. Kullanıcı parolayı verdiyse **sen** `write` ile `isler/is/<gün>-<ad>/.parola` dosyasına yaz (yalnız parola, tek satır). Vermediyse
   bir kez iste ("root parolası?"). Parolayı cevabına, README'ye, kurumsal bilgiye yazma.
2. **Kitaplıktaki anahtar playbook'u** (`playbook-katalog.py --ara key --envanter <iş>/hosts.ini`; yoksa `--ara anahtar`, `--ara ssh`)
   yerinde koşar; kitaplıkta yoksa `ansible/sablon/ssh-anahtar.yaml` iş dizinine kopyalanır:
   ```bash
   ansible-playbook -i isler/is/<gün>-<ad>/hosts.ini <playbook> --connection-password-file isler/is/<gün>-<ad>/.parola \
     -e "ansible_ssh_common_args='-o StrictHostKeyChecking=accept-new'"
   rm -f isler/is/<gün>-<ad>/.parola
   ansible all -i isler/is/<gün>-<ad>/hosts.ini -m ping -o          # anahtarla giriş doğrulaması
   ```
   Kitaplık playbook'u `-k` istiyorsa aynısı `--connection-password-file` ile verilir (ansible-core ≥ 2.12; `-k` etkileşimlidir, ajan
   yanıtlayamaz).
3. Ansible "to use the 'ssh' connection type with passwords … you must install the sshpass program" derse (parolalı ssh bağlantısı
   kontrol makinesinde `sshpass` paketi ister) ya da kitaplık playbook'u uymazsa: `anahtar-gonder.py` (yalnız openssh, aşağıda).

```bash
python3 <filo-kontrol>/anahtar-gonder.py isler/is/<gün>-<ad>/hosts.ini --parola-dosyasi isler/is/<gün>-<ad>/.parola
```

- **anahtar-gonder.py — ajan yolu** (Alp 2026-12-21: "şifresini veriyorum, root, daha ne istiyor"): parolayı `write` ile
  `isler/is/<gün>-<ad>/.parola` dosyasına yaz (yalnız parola, tek satır) → `python3 <filo-kontrol>/anahtar-gonder.py <hosts.ini>
  --parola-dosyasi isler/is/<gün>-<ad>/.parola` (betik okur okumaz siler) → tabloyu göster → `ansible … -m ping -o` ile doğrula.
  Parolayı komut satırına (`echo`, heredoc, `-e`, `--extra-vars`), README'ye, kurumsal bilgiye, cevabına **yazma**; sor, bekleme.
- Parola verilmediyse: bir kez iste ("root parolası?") ya da kullanıcı kendi terminalinde `--parola-dosyasi` olmadan çalıştırsın
  (betik parolayı görünmeden sorar). Tam yol ver (`cd` ile); göreli yol başka dizinden "could not be found" olur.
- Betik: anahtarla giriş zaten varsa dokunmaz → yoksa `ssh-copy-id` (anahtarı `authorized_keys`'e **ekler**, mevcutları silmez) →
  BatchMode ile yeniden sınar → tablo (EKLENDİ / ZATEN VAR / PAROLA REDDİ / HOST ANAHTARI DEĞİŞMİŞ / ULAŞILAMADI). Anahtar
  varsayılanı `~/.ssh/id_ed25519.pub → id_ecdsa.pub → id_rsa.pub`; envanterdeki `ansible_host`/`ansible_user`/`ansible_port` kullanılır.
- **PAROLA REDDİ** iki şeydir, ayırmadan birini söyleme: parola yanlış **ya da** root'un parolayla ssh girişi kapalı — RHEL 9
  varsayılanı `PermitRootLogin prohibit-password`; kurulumda "Allow root SSH login with password" işaretlenince kurulum
  `/etc/ssh/sshd_config.d/01-permitrootlogin.conf` yazar (kickstart: `rootpw --allow-ssh`). Ayırmak: konsoldan (iDRAC)
  `sshd -T | grep -i permitrootlogin`. Aynı parolayla art arda deneme (hesap kilitlenebilir).
- **HOST ANAHTARI DEĞİŞMİŞ**: aynı ad/IP yeniden kurulduysa beklenir; `ssh-keygen -R <adres>` yerel değişikliktir — kullanıcıya sor.
- **Yapma:** `ansible.builtin.copy` ile `authorized_keys` yazmak (üzerine yazar, diğer anahtarlar silinir — saha 2026-12-21 ajan bunu
  önerdi); parolayı `--extra-vars`/`ansible_password`/`sshpass` ile vermek (Ansible'ın parolalı bağlantısı ayrıca `sshpass` paketi
  ister); "dosya yazma bile kapalı" demek (kilit yalnız parolalı içeriği reddeder). Kurulum aşamasında daha iyisi: kickstart'a
  `sshkey --username=root "<açık anahtar>"` — ilk anahtar kurulumla gelir, parola hiç gerekmez.

## 3. Paralellik — varsayılan 5, filo için az

```bash
ansible-config dump | grep DEFAULT_FORKS      # ölçüldü: 5
ansible <grup> -m command -a "uptime" -o -f 20
```

Varsayılan aynı anda **5 sunucu**. Yüzlerce sunuculu bir filoda bu çok
yavaştır. `-f 20` makul bir başlangıç; kontrol düğümünün kaynağına ve ağa
göre artır. Çok yükseltmek kontrol düğümünü boğar.

## 3b. Zaman aşımı — takılan node tüm komutu düşürmesin (saha G77)

Ajanın komut aracı ~60 sn sonra komutu keser (`Command exceeded timeout of 60000 ms`). Bir node takılıysa (ssh banner timeout,
D-state) ansible ad-hoc o node'u bekler ve **diğer node'ların çıktısı da kaybolur** (G77: wor12/wor13 erişilemezken tüm tur boşa
gitti). Her ad-hoc'ta ikisini de ver:

```bash
ansible <grup> -i <envanter> -m shell -o -f 20 -T 10 --task-timeout 30 -a '<okuma komutu>'
```

`-T 10` bağlantı (ve banner) zaman aşımı, `--task-timeout 30` görev başına üst sınır (ansible-core `ansible --help`). Takılan node
`UNREACHABLE` / timeout satırıyla görünür, gerisi gelir; o node'u listeyle yaz ("ansible takıldı" değil).

**`Command exceeded timeout` gelirse aynı komutu tekrar çalıştırma** (aracın "Retry with a larger timeout" cümlesi talimat
değil — G102'de playbook check iki kez aynı biçimde denendi, ikisi de düştü). Önce bu bölümdeki bayraklar eksik miydi bak;
uzun sürecek iş (çok sunucu, playbook) **arka planda** çalışır (`background: true`, süre sınırı yok, bitince haber gelir) —
playbook için `ansible` §5b.

## 3c. Komut çalışmıyor / disk dolu / takılı node — `-m raw` ilk yardım (saha G102)

Disk dolu sunucuda `command`/`shell` modülü **hiç çalışmaz**: ansible önce modül dosyasını sunucuya kopyalar, yer yoksa düşer
(ölçüldü, ansible-core 2.16: `failed to transfer file … [Errno 28] No space left on device`; ssh'ta geçici dizin açılamazsa
`UNREACHABLE` da görünebilir). Bu "sunucu erişilemez" demek değildir — `filo-tablo.py` bunu `DİSK DOLU` diye ayırır.
`-m raw` dosya kopyalamaz, python istemez; disk dolu sunucuda da çalışır (ölçüldü). Takılı mount/D-state süreçte `df`
asılı kalabilir: her ölçüm kendi `timeout 5`'i içinde, asılırsa değer `takildi` yazılır, gerisi gelir.

```bash
ansible <grup> -i <envanter> -m raw -f 20 -T 10 --task-timeout 30 -t isler/cikti/filo/ilk -a 'echo yuk=$(cut -d" " -f1-3 /proc/loadavg); echo d_surec=$(ps -eo stat= | grep -c "^D"); echo d_ilk=$(ps -eo stat=,comm= | grep "^D" | tr -s " " | cut -d" " -f2 | sort | uniq -c | sort -rn | head -3 | tr -s " " | tr "\n" ","); for m in / /var /tmp; do v=$(timeout 5 df -P -l $m 2>/dev/null | tail -1 | tr -s " " | cut -d" " -f5); echo doluluk$m=${v:-takildi}; done; v=$(timeout 5 df -P -i / 2>/dev/null | tail -1 | tr -s " " | cut -d" " -f5); echo inode/=${v:-takildi}'
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/filo-tablo.py isler/cikti/filo/ilk --kv --grup <grup> -i <envanter>
```

Okuma (kanıt sırası — "tahmin:" ile, kanıt gelince kesinleşir):
- `doluluk…=100%` ya da `inode/=100%` → disk dolu; hangi dizinin doldurduğu `rhel-depolama`.
- `d_surec` > 0 ve `takildi` → takılı mount / G/Ç bekleyen süreçler (`d_ilk` = en çok D-state'teki süreç adları); yük yüksek ama
  CPU boşsa bu kalıp. Kubernetes node'uysa `rke2-denetim` §4 (takılı node, NFS, kubelet); VM tamamen cevapsızsa §5b.
- Bu komut da `ERİŞİLEMEZ` / `ZAMAN AŞIMI` → ssh'ın kendisi çalışmıyor; aşağıdaki konsol yolu.

**ssh hiç yoksa — konsol yolu (sohbetle teşhis):** komutu sen çalıştıramazsın. Kullanıcıdan VM konsolunda (vCenter) aynı
`-a '…'` içeriğini çalıştırıp çıktıyı **yapıştırmasını** iste; yapıştırılanı yukarıdaki okumayla yorumla, bir sonraki tek
komutu yine ona ver. Konsol ekranındaki çekirdek mesajı (hung task, panic) reset'ten **önce** alınırsa en değerli kanıttır.

## 4. Filo envanteri çıkarmak

Hangi sunucu hangi sürümde:

```bash
ansible all -m setup -a "filter=ansible_distribution*" -o
ansible all -m setup -a "filter=ansible_kernel"
```

`setup` modülü salt-okunurdur ve fiilen bir keşif aracıdır: dağıtım, sürüm,
çekirdek, bellek, arayüzler. Ölçülen alanlar arasında
`ansible_distribution: "AlmaLinux"` ve `ansible_distribution_file_path`
bulunuyor.

## 5. Sonucu tabloya dök — `filo-tablo.py` (kafadan tablo YOK — saha G22)

Çok sunuculu çıktıyı **sen tabloya dökme**: G22'de değerler sunucular arasında kopyalandı, G8'de erişilemeyen node'lara
yüzde yazıldı, G77'de zaman aşımında kaybolan node'lar hiç anılmadı. `--tree` ile her sunucunun JSON'unu yaz, betik özetlesin:

```bash
ansible <grup> -i <envanter> -m shell -f 20 -T 10 --task-timeout 30 -a '<okuma komutu>' -t isler/cikti/filo/<etiket>
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/filo-tablo.py isler/cikti/filo/<etiket> --grup <grup> -i <envanter>
```

Betik basar (ölçüldü, ansible-core 2.16):
- **Durum** sayımı: `ok · rc≠0 · ERİŞİLEMEZ · ZAMAN AŞIMI · DİSK DOLU`;
- **Sapmalar**: her sorunlu sunucu ve mesajı; `--grup` verilince beklenip **hiç çıktısı gelmeyen** sunucular (`ÇIKTI YOK`) —
  bu sunucular için değer yazma, durumlarını yaz;
- **Çıktı grupları**: birebir aynı çıktıyı veren sunucular tek satırda ("[31 sunucu] …") — sapanı bulmanın en hızlı yolu;
- `--kv`: komut `anahtar=değer` satırları basıyorsa sütunlu tablo, çoğunluktan farklı hücre `*` ile.
- `--say <anahtar>` (`--kv` ile, tekrarlanabilir): değer başına sunucu sayısı + adları — "kaç sunucu hangi sürümde" sayımını elle yapma (saha 2026-11-02).

`--kv` için komutu öyle kur — her değer kendi satırında, sayı olarak:

```bash
-a 'echo cpu=$(nproc); echo bellek_gb=$(free -g | awk "/^Mem:/{print \$2}"); echo cekirdek=$(uname -r); echo ntp=$(chronyc tracking | awk -F": " "/Leap status/{print \$2}")'
```

Raporda tabloyu **aynen** aktar; birim/başlık ekleyebilirsin, değer değiştiremezsin. CSV/HTML/Excel gerekiyorsa `rapor`
becerisi (girdi yine bu betiğin tablosu). Dizin çalışma dizininde (`isler/cikti/filo/…`) — `/tmp`'ye yazma, dış dizin izni açar.

## 6. Sonucu ayıkla — asıl iş bu

Filo kontrolünün değeri "hepsini listelemek" değil, **sapanı bulmaktır** — betiğin "Sapmalar" ve "Çıktı grupları"
bölümleri tam bunu verir. Cevap biçimi:

```
34 sunucu tarandı, 3 sapma

  db07   ERİŞİLEMEZ   -> ssh anahtarı ya da isim çözümleme
  web12  rc=127       -> "chronyc: command not found", chrony kurulu değil
  app03  Stratum 16   -> saat kaynağıyla senkron değil

diğer 31: Stratum 2-3, senkron
```

`ERİŞİLEMEZ` ile `rc≠0` farkı teşhisin yönünü belirler: birincisi sunucuya ulaşılamadı (ağ, ssh, DNS), ikincisi ulaşıldı
ama komut düştü. `ZAMAN AŞIMI` = bağlandı ama komut `--task-timeout` içinde bitmedi (takılı node — `rke2-denetim` §4).
`DİSK DOLU` = sunucu ayakta ama ansible modülünü yazamadı — §3c `-m raw` ilk yardımla doğrula, "erişilemez" deme.

## 7. Erişim kontrolü — envanterdeki sunuculara bu makineden erişiliyor mu, FW talebi gerekir mi (Alp, 2026-11-04)

İstek: "bu sunucudan envanterdeki hostlara erişim var mı; bir IP bloğunda hiçbirine erişilmiyorsa FW talebi, bazılarına
erişiliyorsa başka yol." **Playbook yazma** — sabit mesajlı playbook örüntü saymaz (saha: "tüm sunucular ERISILEMIYOR → FW
talebi" metni her koşulda basılıyordu). İki komut:

```bash
ansible <grup> -i <envanter> -m raw -a true -f 50 -T 5 --task-timeout 20 -t isler/cikti/filo/erisim
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/erisim-blok.py isler/cikti/filo/erisim -i <envanter> --grup <grup> --kaynak <bu makinenin IP'si>
```

- `-m raw -a true`: yalnız ssh bağlantısı denenir, hedefte python gerekmez, hiçbir şey değişmez. `-T 5` bağlantı zaman aşımı.
- `--kaynak`: komutun çalıştığı makinenin IP'si (`ip -br a` — kullanıcı verir ya da sen okursun); FW talebi satırına yazılır.
- Betik ssh mesajını sınıflar: **ağ açık** (erişildi · yetki · reddedildi · host anahtarı — paket sunucuya gitti, cevap döndü) ↔
  **ağ kapalı** (zaman aşımı · yol yok). Sonra `/24` blok başına:
  - **AĞ YOLU KAPALI** — bloktaki her sunucu zaman aşımı/yol yok → FW/yönlendirme talebi adayı: `kaynak → blok tcp/22`.
  - **BLOK AÇIK, BAZI SUNUCULAR SORUNLU** — aynı blokta cevap veren var → FW bloğu değil; sorunlu sunucu kapalı olabilir, kendi
    FW'ı olabilir, yetki/DNS olabilir — satırdaki sınıfa göre (`rhel-teslim` §1 ping/TTL/port).
  - **HEPSİNE ERİŞİLDİ**.
- `/24` varsayımdır; kurumun ağ maskesi farklıysa kullanıcıya sor. Tek blokta tek sunucu varsa "blok kapalı" kararı zayıftır — söyle.
- Başka makinede (ör. başka ortamın Satellite'ı) çalıştırılacaksa: kullanıcı orada ilk komutu çalıştırır, `isler/cikti/filo/erisim`
  dizinini ve envanteri buraya getirir; betik burada çalışır (uzak makinede kit gerekmez). Betik çıktısını **aynen** aktar.

### 7a. Kural listesi — kaynak → hedef:port (FW talebi doğrulaması, Alp 2026-12-04)

"Şu kurallar açık mı" (kaynak · hedef · port tablosu): tabloyu **sen doldurma** — saha: model "tüm testler tamamlandı, eksik yok"
yazdı, bir kaynak adını da yanlış yazmıştı. Kaynak adları işin hosts.ini'sinden (`is-envanter.py kontrol-<ad> <adlar>`); kuralları
satır başına `<ad> <kaynak> <hedef,…> <port,…>` (aralık olur: `10.0.0.21-26`) bir dosyaya yaz, sonra:

```bash
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/erisim-kural.py komut kurallar.txt -i <iş>/hosts.ini   # ansible satırlarını basar
# basılan ansible satırlarını çalıştır (her kaynakta yalnız bağlantı denemesi), sonra:
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/erisim-kural.py ozet kurallar.txt -i <iş>/hosts.ini
```

Sonuç sınıfı: **AÇIK** · **RED** (ağ açık, hedefte servis yok) · **ZAMAN AŞIMI** (FW/yol — talep konusu) · **DNS YOK** (kaynakta ad
çözülmüyor) · **KAYNAĞA ERİŞİLEMEDİ** · **ÇIKTI YOK**. Tabloyu **aynen** aktar; "hepsi açık" yalnız betiğin son satırı öyle diyorsa.

## Sınır

**Bu beceri salt-okunur tarama içindir.** Filo geneli bir değişiklik
gerekiyorsa (paket kurmak, servis yeniden başlatmak) ad-hoc komutla yapma:
`ansible` becerisine geç, playbook yaz, `--check` ile kuru çalıştır,
`--limit` ile daralt ve kullanıcıdan onay al.

Bir yazma işlemini ad-hoc `-m shell` ile tüm filoya uygulamak, geri alması
en zor hatadır.
