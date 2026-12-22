---
name: ansible
description: Ansible ile birden çok sunucuda iş yaparken kullan — CN/değişiklik numarasıyla iş dizini dn/{numara}/ (hosts.ini + numaralı playbook), dosyayı playbook'a gömülü dağıtma, envanter doğrulama, ad-hoc, playbook yazma/inceleme (`playbook-denetim.py`). "ansible", "playbook", "hosts dosyası", "tüm sunucularda", "şu sunucuda çalıştır", "ansible-playbook" isteklerinde tetiklenir.
---

Doğrulandı: ansible-core 2.16.16, AlmaLinux 10.2 — 2026-08-29
`--limit` davranışı ansible-core 2.15.13'te ölçüldü — 2026-08-31

> Tetikleyici listesinden "envanter" ve "inventory" kasıtlı olarak
> çıkarıldı (B-20): proje bağlamında hemen her istekte geçiyor ve
> "envanteri çıkar, ansible ile uğraşma sadece sayılar lazım" gibi tam
> tersini söyleyen isteklerde bile bu beceriyi tetikliyordu. Yeni bir
> tetikleyici eklerken aynı hataya düşme — kelime yalnızca BU beceriye
> özgü olmalı.

Ansible tek makineyi değil **filoyu** etkiler; eksik `--limit` yüzlerce
sunucuya dokunur. Sıra: proje düzeni → hangi cfg etkin → envanter doğru mu →
kimi kapsıyor → kuru çalıştırma → gerçek çalıştırma.

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Hedef:** hangi sunucu(lar) ya da grup — serbest yazılan listeyi olduğu gibi al, biçim isteme (iş envanteri §1).
2. **İş:** yalnız okuma mı (ad-hoc, kuru çalıştırma), değişiklik mi; değişiklikse CN/değişiklik numarası (zorunlu değil — §1).
3. **Kaynak:** yeni playbook mu yazılacak, hazır (kurum/arkadaş) playbook mu çalışacak — hazırsa yolu (önce §8 ile okunur).
4. **Nereden çalışacak:** bu makineden mi, Semaphore'dan mı (§9).
5. **Başarı ölçütü:** iş bitince hedefte neye bakılacak (§1 "başarıyı hedefte doğrula").

Sorma: etkin `ansible.cfg`, envanterin kimi kapsadığı, modül seçenekleri — §2, §3, §6 okur. Aynı oturumda verilmiş yetkiyi yeniden isteme.

## 1. Proje düzeni — ilk iş

Ansible işleri kendi klasöründe durur; **her proje kendi yapılandırmasını ve
kendi envanterini taşır**. Playbook yazmadan ÖNCE bu ikisini oluştur:

```
ansible/
  ansible.cfg          [defaults] altında: inventory = hosts-<proje>.ini
  hosts-<proje>.ini    envanter, INI biçimi
  site.yml             playbook
```

Envanter adında proje geçer (`hosts-uretim.ini`), yalın `hosts` değil — bir
dizinde birden çok envanter durabilir, hangisinin ne olduğu ancak adından
anlaşılır. INI biçimi yeterlidir, YAML'e geçme:

```ini
[web]
web01 ansible_host=10.0.0.11
[uretim:children]
web
```

Host değişkeni satır sonuna, grup değişkeni `[web:vars]`, alt grup
`[uretim:children]` bloğuna yazılır.

Düzenin karşılığı: doğru dizine `cd` ettiğin an doğru envanter etkin olur.
`-i` verirsen cfg'deki envanteri **ezer**; ikisi farklıysa çalışan `-i`'dir.

### §0 Değişiklik işi akışı — iş dizini `isler/dn/<numara>/` (Alp, 2026-11-12)

Değişiklik numarası (CN/DN) verilen iş **tek dizinde** durur; tarih/saat ad'a girmez:

```
<çalışma dizini>/                      (harita: çalışma alanının AGENTS.md'si)
  ansible/inventories/hosts.ini  ana envanter — KAYNAK, işe göre değiştirme
  ansible/playbooks/           kitaplık (altın kopya) — işi görüyorsa YERİNDE koşulur; güncel olan hep budur
  isler/dn/29000/              iş dizini (numara yazıldığı gibi; dn29000 → isler/dn/29000) — işler hep isler/ altında
    hosts.ini                  iş envanteri (is-envanter.py) — işin TÜM sunucuları, gruplarla: [dtl], [stl] …
    01-fstab-kontrol.yaml      playbook'lar: sıradaki numara + ad
    02-update.yaml
    README.md                  iş bilgisi (is-kaydi.py ac)
    logs/plan.md  logs/sonuc.md  logs/okuma/
```

Sıra — her adımda dur, kullanıcının o adım için onayını al:
1. **İş envanteri:** `is-envanter.py <numara> <liste>` → `isler/dn/<numara>/hosts.ini` (kullanıcının verdiği gruplar dosyada grup olur);
   tabloyu (ad · IP · ssh · kaynak) kullanıcıya göster. DNS'te olmayan (⚠️) ya da ssh'ı açılmayan (❌) sunucuyu **sor**, tahmin etme.
2. **İş kaydı:** `is-kaydi.py ac … --cn <numara>` → `README.md` + `logs/`.
3. **Okuma:** `ansible all -i isler/dn/<numara>/hosts.ini -m shell -a '<okuma>' -t isler/cikti/filo/<etiket>` — okuma için ad-hoc serbest.
   `for … ssh` döngüsü yazma.
4. **Playbook:** değişiklik (reboot, `dnf update`, dosya) **playbook'la** — `isler/dn/<numara>/01-<ad>.yaml`, **şablondan** (§1c):
   reboot → `sablon/reboot.yaml` kopyası, diğerleri `sablon/iskelet.yaml`. **Önce kitaplık** (Alp, 2026-12-01): `playbook-katalog.py --ara
   <sözcük> --envanter isler/dn/<numara>/hosts.ini` — işi gören playbook **yerinde** koşar: `-i isler/dn/<numara>/hosts.ini ansible/playbooks/<dosya>`,
   farklı değer `-e` ile (kitaplık dosyasına yazma; Alp parola/değer düzeltmelerini orada yapar). `hosts:` iş envanterinde 0 host'a denk
   geliyorsa katalog söyler → `is-envanter.py <numara> <sunucu> --ad <o grup>`. Uymuyorsa iş dizinine kopyala ya da yaz — **tek kullanımlık**;
   sonraki işte yeniden kullanmadan önce `playbook-katalog.py --fark <kopya>`. `ansible … -m shell -a "dnf update -y | tail"` değişiklik yolu **değil**
   (`| tail` çıkış kodunu yutar — hata "ok" görünür, G26).
5. **Kontrol:** `bash $B/ansible/uygula.sh kontrol <playbook> isler/dn/<numara>/hosts.ini <sunucular> [-- -e …]` — sözdizimi +
   `playbook-denetim.py` (ENGEL → durur) + hedef listesi + **ilk sunucuda `--check --diff`**; hiçbir şey değişmez. Planı `logs/plan.md`'ye
   yaz, çıktıyla göster, **onay bekle**. (İlk sunucu = kullanıcının yazdığı sırada ilki; durum dosyasına yazılır, sonraki aşamalarda sabit.)
6. **İlk sunucu:** `uygula.sh ilk …` (aynı argümanlar; `--dogrula '<salt-okunur komut>'` ile hedefte ölçüm, ör. `chronyc sources`) →
   uygular, ikinci koşu `--check` changed=0 + doğrulama komutu → `DOĞRULAMA: GEÇTİ/KALDI`. KALDI → playbook'u düzelt, baştan `kontrol`.
   **Yarıda bırakıp `ssh`/`sleep` ile elle devam etme.** Playbook değişirse betik baştan `kontrol` ister.
7. **Kalanlar:** `uygula.sh kalan …` — tek tek uygular + doğrular, **ilk hatada durur**. Kullanıcı "ilk 3'ü" derse `<sunucular>`'ı daralt.
   Bir onay sonrakini kapsamaz. Aşama logları `<playbook dizini>/.uygula/`.
8. **Kitaplığa ekleme** (Alp, 2026-12-10: "playbook denenmiş olur"): iş dizininde yazılan playbook bütün hedeflerde bitti **ve** hedefte
   doğrulandıysa (is-durum hepsi ✅ + doğrulama komutu çıktısı) sor: "`<ad>.yaml` kitaplığa eklensin mi?" Evet → `ansible/playbooks/<ad>.yaml`
   (aynı ad varsa önce `playbook-katalog.py --fark`, üstüne yazma — kullanıcı seçer), dosyanın başına tek yorum satırı:
   `# kaynak: isler/dn/<numara> · <YYYY-MM-DD> · <N> sunucuda denendi, doğrulandı`. Doğrulanmamış ya da yarıda kalmış playbook önerilmez.

**Plan şablonu (5. adımda gösterilen; Alp 2026-12-08: "asıl konu işi düzgün planlamak"):**
```
Durum: <3-6 ölçülmüş satır — hedef ne, referansla fark, sürüm sapması, risk>
Bugünkü hedef: <ad1>, <ad2>          ← bugün değişiklik yapılacak sunucular, hosts.ini'den aynen
Ertelenen: <ad3> (<ne zaman>)         ← kapsamda ama bugün değil (yoksa satırı yazma)
Ön kontrol: <becerinin listesi, ölçüldü/ölçülecek>
Adımlar: 1. … (playbook · -l <sunucu>) 2. …
Geri dönüş: … · Doğrulama: <hedefte hangi komut>
Onaylıyor musun?
```
`Bugünkü hedef:` satırı kilide gider: kullanıcı onaylayınca CN'deki öbür sunucular o gün **onay ekranına** düşer (kapsam genişlemez).
Ertesi gün öbür sunucu için yeni plan ve yeni `Bugünkü hedef:` satırı yaz. **Ön kontrol** işin becerisinden: güncelleme →
`rhel-guncelleme` (fstab/`mount -av`, 1. reboot); node ekleme/yeniden kurulum → küme sürümü (`rke2-node-ekle` sürüm kapısı,
`k8s-ozet.py`); disk → `disk-durum.py`; aynı IP'ye çözülen iki ad → dur (`rhel-teslim` "Ön kontrol"; `is-envanter.py` uyarır). Becerinin listesi yoksa "ön kontrol: yok" yaz.

Ön koşulu (Satellite içeriği güncel mi, yedek alındı mı, kesinti duyuruldu mu) sen göremezsin — **kullanıcıya sor** ("yapıldı mı?").
`ansible.cfg` iş dizinine **otomatik yazılmaz** (içeriği uydurulmuş olur); komutları çalışma dizininden yol ile ver. `cd isler/dn/<numara>`
yapılırsa o dizinde `ansible.cfg` varsa o etkin olur (§2). CN'siz iş (kriz/kurulum/bulgu/kontrol/is): `isler/is/<YYYYMMDD>-<etiket>/hosts.ini` (kontrol = yalnız okuma, değişiklik yolu basılmaz) — kendi dizininde, CN'li işle aynı düzen (Alp, 2026-11-23); etiket `kriz-elektrik` gibi. **Bulgu kapatma** ("bulgu" + liste): CN ve onay
yok (`engine/AGENTS.md`) — `is-envanter.py bulgu -` ile envanter, okuma `ansible -m shell -a '…'` ya da playbook, düzeltme playbook ile (§1c).

### §1c Standart — playbook yazma, çalıştırma, izleme (Alp, 2026-11-12)

Alp: "Ansible playbook yazmanın belli standartları olsun, çalıştırmanın belli standartları olsun … hataya mahal olmasın."
Saha G124: model kendi INI'sini (`stl-sxl-ini.ini`) ve grup adını (`sxl-eri`) uydurdu, playbook'ta başka grup yazdı (eşleşmedi),
reboot'u `shell` + `wait_for` ile yazdı (sunucu açılmadan döndü), sonra `sleep 60 && ssh` ile elle devam etti. Bunların hiçbiri:

**Yazma**
- **Şablondan başla:** `cp <beceri>/ansible/sablon/reboot.yaml isler/dn/<numara>/01-reboot.yaml` (reboot) · başka iş → `sablon/iskelet.yaml`.
  Şablonda yalnız `<numara>` ve `<…>` yerlerini doldur; `hosts`, `serial`, `max_fail_percentage` satırlarına dokunma.
- **`hosts: all`** — iş envanteri zaten yalnız işin sunucuları. Grup/sunucu adı playbook'a yazılmaz; hedef komutta `-l`.
- **Envanter tek:** `isler/dn/<numara>/hosts.ini` (is-envanter.py). Başka `.ini` yazma; grup lazımsa `is-envanter.py <numara> … --ad <grup>`.
  Grup adı kullanıcının sözcüğü: "STL/SXL" → `stl_sxl`, "DTL" → `dtl` (betik üretir; sen ad uydurma).
- **Bir playbook = bir iş:** `01-reboot.yaml`, `02-dnf-guncelle.yaml` ayrı. Okuma (`dnf check-update`, `rpm -q`, RHSA) playbook'a
  girmez — ad-hoc ya da betik (rhsa-kontrol.py).
- **Reboot yalnız `ansible.builtin.reboot`** — `shell: reboot`, `wait_for`, `sleep` YAZMA (denetim ENGEL verir).
- Görev adları Türkçe, ne yaptığını söyler; son görev `Özet` (sunucu başına tek satır). Yazınca `playbook-denetim.py` ENGEL'siz olmalı.

**Çalıştırma — tek biçim** (çalışma dizininden; `cd isler/dn/<numara>` yapma):

```bash
ANSIBLE_LOG_PATH=isler/dn/<numara>/logs/01-reboot.log ANSIBLE_TASK_TIMEOUT=1800 ANSIBLE_RETRY_FILES_ENABLED=1 \
ANSIBLE_RETRY_FILES_SAVE_PATH=isler/dn/<numara>/logs ansible-playbook -i isler/dn/<numara>/hosts.ini isler/dn/<numara>/01-reboot.yaml -l '<hedef>' -T 10
```

Önce **aynı komut** `--list-hosts` ekiyle → sayı ve adları kullanıcıya göster. Gerçek koşu komut aracında `background: true`
(süre sınırına takılıp yarıda kalmasın). Log adı = playbook adı (`01-reboot.yaml` → `logs/01-reboot.log`).

**Hedef (`-l`) ve hız — kullanıcının sözü belirler:**
- "önce biri / dene" → `-l <tek ad>`
- "şu sunucular" → adları **tek tek** yaz: `-l 'sxl01,sxl02,sxl05'` · desen verdiyse joker: `-l 'sxl*'` · grup: `-l stl_sxl`
  (birden çok desen tek `-l` içinde `:` ile; `-l` iki kez yazılmaz — §4)
- "ilk 3'ü / %10'u" → `python3 <beceri>/ansible/is-durum.py isler/dn/<numara> --sec 3 --pb 01-reboot` (`--sec 10%`, `--grup stl`) →
  basılan `-l '…'` adlarını komuta **aynen** koy. Seçilen = o adımda henüz hiç koşmamış sunucular, envanter sırasıyla.
- "sırayla / adım adım" → varsayılan (şablonda `serial` 1: tek tek; biri düşerse kalanına dokunulmaz)
- "3'er 3'er / %10'ar %10'ar" → `-e dilim=3` / `-e dilim=10%`
- "hızlı / hepsi birden" → `-e dilim=100% -f 50` (`-f` aynı anda bağlantı sayısı; varsayılan 5)
- Hız söylenmediyse **varsayılan** (tek tek) — kendin hızlandırma.

**İzleme — "çalışma ne durumda?"**
- `python3 <beceri>/ansible/is-durum.py isler/dn/<numara>` — her playbook için ✅ bitti · ▶ çalışıyor · ❌ düştü (görev + hata) ·
  🔌 erişilemedi · ⏳ bekliyor, grup grup. Çıktıyı **aynen** aktar; kendi durum tablonu kurma. Elle yazılmış `.ini` varsa uyarır.
- Kullanıcı canlı izlemek isterse: `tail -f isler/dn/<numara>/logs/01-reboot.log` (kendi terminalinde; her satır saatli).
- Düşen/erişilemeyen düzeltildikten sonra: aynı komut `-l @isler/dn/<numara>/logs/01-reboot.retry` (bitenlere dokunmaz).
- **Çok sunuculu ad-hoc da aynı biçim** (ping, okuma — saha 2026-12-10: 229 sunucuya ön planda ping, 2 dakikada süre sınırı, sonuç
  /tmp'de kayboldu): `ANSIBLE_LOG_PATH=<iş dizini>/logs/00-ping.log ansible -i <iş dizini>/hosts.ini all -m ping -o -f 30 -T 10`,
  `background: true`. `is-durum.py` ad-hoc satırlarını da sayar (✅/❌/🔌/⏳). Envanter /tmp'de değil, iş dizininde (`is-envanter.py`).
- **"Nasıl gidiyor?"** sorusunda önce `is-durum.py <iş dizini>` (sayı + düşenlerin sebebi), sonra gerekiyorsa logun son satırları
  (`tail -n 30 <log>`). Tahmini süre/yüzde uydurma; yalnız sayım.
- **Durdurma** (Alp, 2026-12-10): kullanıcı "durdur" derse arka plandaki komutun PID'ini (komut aracının sonucu) `kill <pid>`; PID
  bilinmiyorsa `pgrep -af 'ansible'` ile göster, hangisi olduğunu sor. Kullanıcı kendisi: boş istemde **↓** → Shell sekmesi →
  Enter çıktı, **Ctrl+D** durdur. Durdurmak yalnız bu makinedeki ansible'ı keser; o an uzakta çalışan görevin bitip bitmediği
  bilinmez → `is-durum.py` + etkilenen sunucularda durumu oku, sonra yeniden başlatmayı sor (`-l @…retry` ya da `-l '<kalanlar>'`).

### Gerçek çalıştırma sonrası — başarıyı hedefte doğrula

Playbook'un çıkış kodu veya ajanın "yüklendi" özeti tek başına sertifikanın sunucuya ulaştığını göstermez. Özellikle hazır
`ansible/playbooks/12-*.yaml` dosyalarında:

1. `--list-hosts` ile beklenen host listesini çalıştırmadan önce gör; sayı ve adlar iş envanteriyle uyuşmuyorsa dur.
2. Gerçek çalıştırmadan sonra recap'te beklenen her host'un bulunduğunu, `unreachable=0` ve `failed=0` olduğunu doğrula.
3. Her hedefte `/etc/pki/ca-trust/source/anchors/` altındaki dosyanın kaynakla aynı SHA-256 olduğunu ve `update-ca-trust extract`
   adımının hatasız bittiğini doğrula. Sonra hedef sistemin trust store'unda beklenen sertifikanın bulunduğunu kontrol et.
4. Bir host için bile bu kanıtlar yoksa işi "tamamlandı" diye raporlama; o host'u doğrulanmadı olarak ayır.

`gomulu-dosya.py` ile üretilen playbook, içeriği `copy: content:` içine gömer ve uzak dosyanın SHA-256'sını assert eder. Hazır
playbook'un bu betikten üretildiğini varsayma; içeriği ve gerçek host listesini çalıştırmadan önce incele.

## 1b. Playbook yazma — kurallar ve denetim (saha G26, G43, G93)

Yazdığın her playbook'u ve çalıştırmadan önce okuduğun her hazır playbook'u denetimden geçir (ağ istemez, yalnız okur):

```bash
python3 /root/ai/opencode/knowledge/skills/approved/ansible/playbook-denetim.py ansible/playbooks/12-google-captcha-cert.yaml
python3 /root/ai/opencode/knowledge/skills/approved/ansible/playbook-denetim.py ansible/playbooks/      # dizindeki hepsi
```

Çıktı `satır · ENGEL/UYARI/NOT · kod · neden`; çıkış 0 temiz, 1 uyarı, 2 YAML bozuk. Kendi yazdığında ENGEL/UYARI'yı düzelt,
yeniden çalıştır; hazır (ekip) playbook'ta **düzeltme** — bulguları kullanıcıya tek liste ver (§8). Betik `--syntax-check`'in yerini
tutmaz (Jinja/modül adı onun işi); ikisi birlikte.

Yazarken (betiğin denetlediği kurallar):

- **Modül önce:** `dnf`, `systemd_service`, `file`, `lineinfile`, `get_url`, `reboot` — shell yalnız modülü olmayan iş için.
  Modül tekrar çalıştırılabilir ve `--check`'i destekler; shell ikisini de yapmaz.
- **shell/command tekrar çalıştırılabilir olsun:** `creates:`/`removes:` ya da `changed_when:`; okuma görevi `changed_when: false`.
- **Boru varsa** `set -o pipefail` (`executable: /bin/bash`); `| tail` çıkış kodunu yutar (G26).
- **Başarıyı komut basmaz:** `echo "Update complete."` yok — `register:` + `failed_when:`/`assert` (G26, G12 sınıfı).
- **İndirme:** `get_url` + `checksum:`; shell'de zorunluysa `curl -fsS` (G43). Yıkıcı sıra: indir → doğrula → kaldır → kur (G93).
- `hosts:` iş dizininde (`isler/dn/<numara>/`) **`all`** (§1c); `ansible/playbooks/` gibi ana envanterle koşan playbook'ta iş grubunun adı
  (`google-captcha-cert`), `all` değil; play düzeyinde `ignore_errors` yok; `state: latest` yerine
  sürüm ya da `present`; parola/token değişkenle (`no_log: true`), playbook'a değer yazma; `NOPASSWD: ALL` yazma (IdM — `rhel-yonetim`).
- Her görevin `name:`'i olsun — rapordaki "web12 failed" satırı ancak adla okunur.
- Dosya dağıtımı → aşağıdaki `gomulu-dosya.py` (içeriği sen yazma).
- Dosya adı: dizindeki sıradaki numara (`13-…yaml`; CN işinde `isler/dn/<numara>/01-…`, `02-…` — §0); var olan playbook'un üzerine yazma — yeni sürüm yeni numara.

## 2. Hangi ansible.cfg etkin

`ansible.cfg` çalışılan dizinden okunur. Hangisi okundu, **varsayma**:

```bash
ansible --version | head -3          # "config file = ..." satırı
ansible-config dump --only-changed   # etkin ayarlar ve kaynağı
```

**Tuzak: dizin herkese yazılabilirse (777) ansible.cfg sessizce yok sayılır.**
Ölçüldü — uyarı basıp `/etc/ansible/ansible.cfg`'ye düşüyor:

```
[WARNING]: Ansible is being run in a world writable directory
```

Belirti: "ayarım uygulanmıyor". `ls -ld .` ile bak, `chmod 755 .` ile düzelt.

## 3. Envanteri çalıştırmadan önce doğrula

```bash
ansible-inventory --graph            # grup ağacı
ansible-inventory --host web01       # o hostun değişkenleri
ansible <grup> --list-hosts          # kimi kapsıyor
```

Bir sunucunun/IP'nin **hangi kümede/platformda** olduğu, Rancher'ın yönettiği kümelerin envantere alınması →
`kume-bul` becerisi (`kume-bul.py <ad|IP>`; tüm envanter dosyalarını ad + IP ile eşler).

**Bozuk INI hata vermez, sessizce boş envanter üretir.** Kapatılmayan köşeli
parantez yeterli; ölçülen sonuç:

```
[WARNING]: No inventory was parsed, only implicit localhost is available
```

O hâlde playbook hiçbir sunucuya değmez ya da localhost'a çalışır.

## 6. Modül seçeneklerini ezberden yazma

`ansible-doc` yerel belgedir, ağ istemez:

```bash
ansible-doc ansible.builtin.systemd_service  # seçenekler ve örnekler
ansible-doc -s ansible.builtin.copy          # kısa şablon
ansible-doc -l | wc -l                       # kurulu modül sayısı
```

Ölçüldü: koleksiyonsuz ansible-core'da 71 modül var. Modül listede yoksa
koleksiyon eksiktir — çevrimdışı ortamda galaxy kurulumu çalışmaz, sor.

## 7. Yan etkili — onaysız çalıştırma

```
ansible-playbook <p>.yml     -l/--limit yoksa TÜM envanter
-m command/shell             uzak makinede komut çalıştırır
-m file/copy/template        dosya değiştirir
-e "degisken=deger"          playbook değişkenini ezer
--become                     uzak makinede root'a yükselir
```

Önce **kimi kapsadığını göster** (`--list-hosts`) ve `--check` çıktısını sun.

## Ek dosya — `ek.md` (bölüm numaraları aynı)

Gerektiğinde oku: **İş envanteri betiği** (`is-envanter.py` ayrıntısı, G100/G101) · **Dosya dağıtma** (`copy content:`) · **§4** tek sunucuda
çalıştırma (artık `uygula.sh ilk`) · **§5** çalıştırma sırası · **§5b** çok sunucuda zaman sınırı, arka plan, yalnız düşenleri yeniden ·
**§8** hazır (kurum/arkadaş) playbook'u çalıştırmadan önce kontrol listesi · **§9** Semaphore'dan çalışacak playbook.

## Raporlama

`PLAY RECAP` satırlarını olduğu gibi yapıştırma; sorunluları ayır:

```
34 sunucu, 2 sorunlu
  db07   unreachable=1  -> ssh anahtarı ya da isim çözümleme
  web12  failed=1       -> "chronyc: command not found"
diğer 32: ok, changed=0
```

`unreachable` ulaşılamadı (ssh/isim), `failed` ulaşıldı ama görev düştü.
Teşhisin yönünü bu ayrım belirler.
