# ansible — ek bölümler (SKILL.md'den 2026-12-22'de ayrıldı; numaralar aynı)

> Değişiklik uygulaması artık `uygula.sh` (SKILL §0 adım 5–7); §4/§5 tarihsel ayrıntı ve elle çalıştırma içindir.

### İş envanteri betiği — saha G100/G101

- Betik ana envanterden host satırını, grubunu, üst grubunu (`:children`) ve `[grup:vars]`'ı **aynen** alır; elle INI yazma, IP kopyalama:

  ```bash
  python3 /root/ai/opencode/knowledge/skills/approved/ansible/is-envanter.py dn29000 wor07-14 stlweb01 10.0.0.12 --grup google_captcha_cert
  printf '%s\n' "<kullanıcının yapıştırdığı liste>" | python3 …/is-envanter.py 29000 -   # serbest biçim; "DTL:" başlıkları grup olur
  python3 …/is-envanter.py 29000 <sonradan verilen sunucular> --ad stl   # aynı hosts.ini'ye [stl] grubu eklenir
  python3 …/is-envanter.py --liste      # önceki iş envanterleri
  ```

  Ad, kısa ad (`wor07`), IP, aralık (`wor07-14`, `10.0.9.127-134`, yalın `07-14`) ve grup adı kabul edilir. `--grup` tüm
  host'ları playbook'un `hosts:` grubuna koyar (tire `_` olur — tireli grup adı her komutta `[WARNING]: Invalid characters` basar;
  eski envanterde `ansible.cfg` `force_valid_group_names = ignore` kapatır, ölçüldü). Çıktıdaki tabloyu (ad · IP · `dosya:satır [grup]`)
  kullanıcıya **aynen** göster. `❓ birden çok host'a uyuyor` → dosya yazılmaz, yalnız o adı sor.
- **Tek dosya, gruplar** (Alp, 2026-11-12: "verdiğim bütün dosyaları aynı host dosyasına koyabilirsin … gruplandırabilirsin"): listedeki
  başlık (`DTL:`, `STL sunucuları (9):`) ya da `--ad <ad>` → aynı `hosts.ini` içinde `[dtl]`, `[stl]`; grup grup çalıştırma `-l dtl`.
  Sonraki çağrı yeni grubu ekler, öncekileri korur. Aynı grup farklı sunucularla → dosya yazılmaz (rc=2); değiştirmek kullanıcının
  kararıyla `--yenile`. Aynı sunucular → yeniden yazılmaz.
- **DNS ve erişim** (Alp: "DNS'ten sorgulayıp host dosyasına düzgün giremiyor … en azından bir ping de kontrol edebiliriz"): ana
  envanterde olmayan ad DNS'ten doğrulanır → `[is_ek]`'e **adıyla** yazılır, IP yorumda (`ansible_host` yazılmaz: ansible adı kendisi
  çözer; kilit `ansible_host`'u ayrı hedef sayar, kullanıcının vermediği IP her adımda onay açardı). DNS'te yoksa `⚠️ DNS'te yok — doğrula`.
  Her host'a ssh portu TCP ile denenir (`ssh ✅/❌`) — giriş/sudo değildir; tam kontrol `ansible all -i isler/dn/<numara>/hosts.ini -m ping -o`
  (okuma). Ana envanter hiç yoksa sunucuların hepsi DNS'ten gelir. `nslookup`/`for … ping` döngüsü yazma, INI'yi elle düzeltme — betiği
  yeniden çalıştır.
- Çalıştırırken `-i isler/dn/<numara>/hosts.ini` — **`--limit` gerekmez** (G101: dosyada yalnız işin sunucuları var); ilk koşu yine `-l <sunucu>` (§0-6).
  Kilit hedefi bu dosyadan okur: her host adı ve `ansible_host` IP'si yetkide olmalı; değişiklikte onay ekranı çıkar. `[grup:vars]`
  altında `ansible_host` yazma. `-i` vermeden (ana envanter) değişiklik → `--limit` şart. Dosyaya kullanıcının vermediği host ekleme.
- Ad ↔ IP eşlemesinde iş envanteri (`isler/dn/` altı, `hosts-<tarih>-<x>.ini`) **kaynak sayılmaz** — yetkiyi ajanın yazdığı dosya genişletemez.
- `group_vars/`/`host_vars/` uyarısı → o değişkenler iş envanterine gelmez; ana envanteri `-i` ile, hedefi `--limit` ile ver.
- Ana envanterde düzeltme gerekiyorsa (yanlış IP, eksik host) bu ayrı bir iştir: kullanıcıya söyle, onayla düzelt.

### Büyük / ikili dosya dağıtma (sürücü `.run`, rpm, arşiv) — saha 2026-12-23

Dosya **kontrol makinesinde** (ajanın çalıştığı makine) durur, sunuculara oradan gider. **Sunucudan sunucuya `scp a:x b:y` yok** — sunucular
arası ssh varsayılmaz (AGENTS "Uzak erişim"); dosya başka sunucudaysa önce `fetch`/`scp` ile kontrol makinesine al. `for h in …; do scp …`
yok: tekrar çalıştırılamaz, sağlama yok. Yol: `ansible.builtin.copy` (`src: <yerel dizin>/`, `dest:`, `mode:`; sağlama toplamıyla karşılaştırır,
ikinci koşuda göndermez) — çok büyük ve çok dosyada `ansible.posix.synchronize` (rsync; iki uçta `rsync` kurulu olmalı — `rpm -q rsync`,
koleksiyon kurulu mu `ansible-galaxy collection list ansible.posix`). Uygulama `uygula.sh` (kontrol → ilk → kalan); doğrulama sunucuda
`sha256sum` = kontrol makinesindeki `sha256sum` (`--dogrula 'sha256sum /models/nvidia/*'`).

### Dosya dağıtma — içerik playbook'a gömülü (`copy content:`) — saha G101

Sertifika, ayar, repo dosyası gibi **metin** dosyayı sunuculara dağıtırken içeriği playbook'a gömersin (Alp: "dosya olarak
eklemedik, copy ile text olarak gömdük — o daha iyi"): `fetch` / `/tmp` ara dosyası / `src:` yok, playbook tek başına taşınır ve
okunur. **İçeriği sen yazma/kopyalama** (base64 tek karakter bozulur) — betik dosyayı bayt bayt okur, YAML'e çevirir:

```bash
ssh root@<kaynak-sunucu> cat /tmp/pan-captcha.crt | python3 /root/ai/opencode/knowledge/skills/approved/ansible/gomulu-dosya.py \
  --kaynak - --hedef /etc/pki/ca-trust/source/anchors/pan-captcha.crt --hosts google-captcha-cert \
  --cikti ansible/playbooks/12-google-captcha-cert.yaml --sonra "update-ca-trust extract"
```

- Sertifikada üretim anında yerel `openssl` denetimi (subject, issuer, notAfter, parmak izi — başlığa yazılır) + hedefte sha256 `assert`
  (hedefte `validate: openssl` YOK — minimal sunucuda copy'yi düşürüyordu, ölçüldü). **CA anchors hedefinde** extract + güven paketi
  kontrolü + `--dogrula-url` ile URL testi playbook'a girer; sonrası ölçüm `rhel-ca-guven` (`ca-dogrula.py`). Bozuk PEM → dosya yazılmaz. `--sonra` yalnız içerik değiştiyse çalışır (handler).
- Özel anahtar yalnız `--anahtar` ile (0600, `no_log`); git'e commit'lenen dizine koyma. İkili dosya gömülmez (`src:` kullan).
- `--yedek` eski dosyayı yanına saklar — `ca-trust/source/anchors` gibi dizindeki her dosyanın okunduğu yerde **verme**.
- Sonra: `--syntax-check` → `--check --diff` (`-i` iş envanteri) → kullanıcı onayı → gerçek çalıştırma.

## 4. Tek sunucuda çalıştırma

Envanterin tamamı yerine tek makine için `-l` (`--limit`):

```bash
ansible-playbook -i hosts-uretim.ini site.yml -l web01     # tek sunucu
ansible-playbook -i hosts-uretim.ini site.yml -l web       # tek grup
ansible-playbook -i hosts-uretim.ini site.yml -l 'web01,db01'
ansible -i hosts-uretim.ini web01 -m ping                  # ad-hoc
```

Kullanıcı "şu sunucuda" dediğinde varsayılan yol budur; playbook'un `hosts:`
satırını değiştirme, `-l` ile daralt.

**`-l` tek kez yazılır** (ölçüldü, ansible-core 2.16): `-l 'splast*' -l 'spd2ast*'` → yalnız **sonuncusu** uygulanır, ilki sessizce
düşer (saha G116: reboot komutu yarı filoyu atlayacaktı). Birden çok desen tek `-l` içinde `:` ile: `-l 'splast*:spd2ast*'`; değiştiren
komuttan önce aynı `-i`/desenle `--list-hosts` koş, sayıyı kullanıcıya göster. Kilit, değiştiren komutta birden çok `-l`'yi engeller.

Yazım hatası **sessizce geçmez** — ölçüldü, çıkış kodu 1 ile düşer:

```
[WARNING]: Could not match supplied host pattern, ignoring: yok-boyle-bir-sey
ERROR! Specified inventory, host pattern and/or --limit leaves us with no hosts to target.
```

Tersi güvence değil: **doğru yazılmış ama yanlış makineyi gösteren ad** hata
vermez, sessizce oraya çalışır. Gerçek çalıştırmadan önce her zaman
`--list-hosts`.

## 5. Çalıştırma sırası

```bash
python3 /root/ai/opencode/knowledge/skills/approved/ansible/playbook-denetim.py site.yml   # bilinen hata kalıpları (§1b)
ansible-playbook site.yml --syntax-check         # yazım
ansible-playbook site.yml -l web01 --list-hosts  # kimi kapsıyor
ansible-playbook site.yml -l web01 --check       # kuru çalıştırma
ansible-playbook site.yml -l web01               # gerçek
```

`--check` her modülde desteklenmez; `command`/`shell` kuru çalıştırmada
atlanır — "değişiklik yok" çıktısı güvence değildir.

## 5b. Çok sunucuda playbook — zaman sınırı, arka plan, yalnız düşenleri yeniden (saha G102)

G102: playbook `--check` birkaç sunucuda takıldı (biri disk dolu, biri D-state süreçlere takılı), ajanın komut aracı
`Command exceeded timeout` ile kesti — **bitmiş sunucuların sonucu da gitti**; aynı komut iki kez denendi, ikisi de düştü.
Ansible'da görev süresi varsayılan **sınırsız** (`TASK_TIMEOUT default: 0`, `ansible-config list`); `ansible-playbook`'ta
`--task-timeout` bayrağı yok, ortam değişkeniyle verilir. Üçünü birlikte kullan:

```bash
ANSIBLE_TASK_TIMEOUT=120 ANSIBLE_RETRY_FILES_ENABLED=1 ANSIBLE_RETRY_FILES_SAVE_PATH=isler/cikti/retry \
  ansible-playbook -i <iş envanteri> <playbook> --check --diff -f 20 -T 10
```

- `-T 10` bağlantı/banner zaman aşımı; `ANSIBLE_TASK_TIMEOUT` görev başına üst sınır (saniye; işin süresine göre seç —
  paket kurulumu gibi uzun görevde büyüt). Takılan sunucu `failed` olur, diğerleri devam eder (ölçüldü, ansible-core 2.16:
  `The command action failed to execute in the expected time frame (5) and was terminated`).
- **Arka planda çalıştır:** komut aracına `background: true` ver — süre sınırı yok, çıktı dosyaya akar, bitince haber gelir
  (yoklama yapma). Birkaç sunucuyu aşan her playbook (`--check` dahil) böyle. Ön planda kesilirse çıktı yarım kalır.
- **Yalnız düşenleri yeniden:** düşen/erişilemeyen sunucular `isler/cikti/retry/<playbook-adı>.retry` dosyasına yazılır, çıktı
  `to retry, use: --limit @…retry` satırını basar (ölçüldü). Sorun giderildikten sonra **aynı komutu** `--limit @isler/cikti/retry/<ad>.retry`
  ile çalıştır — bitmiş sunuculara tekrar dokunulmaz. Retry dosyası yalnız playbook **sonuna kadar** koşarsa yazılır.
- Sonuç raporu: `PLAY RECAP`'ten "N sunucu bitti, şu M sunucu düştü (sebep)" — düşen sunucuya `filo-kontrol` §3c `-m raw`
  ilk yardımla bak (disk dolu sunucuda normal modüller hiç çalışmaz).
- Gerçek çalıştırma (`--check`'siz) onay ekranına düşer; kullanıcı onaylar.

## 8. Hazır (kurum/arkadaş) playbook'u çalıştırmadan önce oku — kontrol listesi

Kurumda ekiplerin hazır playbook'ları var (Splunk UF, SEP güncelleme, kullanıcı …). Çalıştırmadan önce dosyayı oku, **`playbook-denetim.py`
ile denetle** (§1b; aşağıdakilerin çoğunu satır numarasıyla bulur) ve kullanıcıya bulduğunu **tek liste** halinde söyle (düzeltmek
kullanıcının kararı; kendin düzenleme):

- `hosts: all` → `--limit` şart; `--list-hosts` ile kapsamı göster.
- Play düzeyinde `ignore_errors: yes` → hatalar sessizce geçer, `PLAY RECAP` "ok" der ama iş yapılmamış olabilir; sonucu ayrı doğrula.
- **Yıkıcı adım doğrulamadan önce mi?** (ör. eski ajanı kaldır → sonra indir/doğrula: indirme bozulursa sunucu ajansız kalır). Sıra
  "indir → doğrula → kaldır → kur" olmalı.
- **Yorum satırına alınmış ön koşul:** sonraki görev bir dosyayı kullanıyor ama o dosyayı kopyalayan görev `#` ile kapalı mı?
  (ör. kurulum betiği `/tmp/…sh` çalıştırılıyor, betiği kopyalayan görev yorumda → betik sunucuda yoksa görev düşer, `ignore_errors`
  ile de görünmez).
- **Tekrar çalıştırılabilir mi?** Sürüm kontrolü yoksa her koşuda kaldır-kur yapar; `stat`/sürüm karşılaştırması var mı.
- Sabit sürüm/yol (`…-9.4.14-….tgz`, `sal_version`) — kullanıcının beklediği sürüm mü, sor.
- Parola/anahtar düz metin mi (`vars/main.yaml`), sudo `NOPASSWD: ALL` veriyor mu → güvenlik notu olarak söyle.

## 9. Semaphore'dan çalışacak playbook (Alp, 2026-10-23)

Ekip playbook'ları **Semaphore UI**'den çalıştırır; playbook'lar Azure DevOps Server'daki ansible deposundan okunur (`git` §0).
Semaphore'un okuma kuralı (semaphoreui.com/docs, user-guide: repositories, inventory, task-templates):

- Playbook yolu **deponun köküne göre** (`playbooks/12-…yaml`). Envanter türü `file` ise **göreli yol şablonun kendi deposunu**
  gösterir, mutlak yol Semaphore sunucusundaki dosyayı — ayrı envanter deposu doğrudan okunamaz. Bu yüzden iş envanteri
  (`isler/dn/<numara>/hosts.ini`) playbook'la **aynı ansible deposuna** yazılır ve push edilir (`git` §4).
- Semaphore yalnız depoda olanı görür: push edilmemiş playbook/envanter orada **yok**.
- Kimlik (ssh kullanıcısı, sudo, depo için AD hesabı) Semaphore **Key Store**'da; playbook'a/depoya parola yazma, gerekiyorsa
  Variable Group **Secrets**'a koy ve playbook'ta değişken adıyla kullan.
- Zaman sınırı (§5b): şablonun Variable Group'una ortam değişkeni `ANSIBLE_TASK_TIMEOUT=<sn>`.
- Kuru çalıştırma: aynı playbook için ayrı "kuru" şablon — ek CLI argümanı `["--check","--diff"]`. Sıra yine: kuru şablon →
  çıktıyı kullanıcı okur → gerçek şablon.

Kullanıcıya teslim: push edilen dosya yolları + Semaphore şablonu için doldurulacak alanlar (depo, dal `main`, playbook yolu,
envanter dosyası, Variable Group'taki ortam değişkeni) — tek kısa liste.

