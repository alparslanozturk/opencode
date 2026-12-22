# rke2-edr — SEP araştırma notları (üretici KB, Red Hat, saha)

> SKILL.md'den okunur: yüksek CPU/donma/NFS sorusunda §2b · üç ajanın birlikte çalışması ve istisna türleri §2d · kaynak sınırı (slice) §2c ·
> sürüm, çekirdek modülü, Deep Security, Kubernetes istisna kaynakları §2e. Kaynak etiketi her maddede.

## 2b. SEP — yüksek CPU, donma, NFS: belgede ne var, ne yok (araştırma 2026-11-03, Alp sorusu)

Soru (Alp): "Aşırı CPU kullanımından kaynaklı sunucu donması ve NFS performansını etkiliyor mu?" — RHEL sunucular için de geçerli.
- **Yüksek CPU — belgeli:** "By default, Auto-Protect will scan any file that is accessed or modified… On busy servers, this activity can
  cause high CPU / Memory usage" (Broadcom KB 237314; Linux Agent 14.3 RU1+). Hangi dosyaların tarandığı: `su - sisips -c
  "./sisipsconfig.sh -approfile 10"` → `/var/log/sdcsslog/amdlog/profile.log` (yalnız "Completed" satırlar taranmıştır). `top`'taki CPU
  tüm iş parçacıklarının toplamıdır — tek başına "aşırı" kanıtı değil.
- **NFS (ağ dosyaları) — belgeli:** "For best performance, files should be scanned by the local host and not by remote clients" — SEPM'de
  Policies → Virus and Spyware Protection → Linux Settings → Auto-Protect → Scan Details → Advanced Scanning and Monitoring → **"Scan files
  on remote computers"** (Broadcom KB 162599; sürüm belirtilmemiş). Bu ayar sizde açık mı `[SAHA]` — SEP yöneticisi. Saha logu
  `SISEVT … fopmap_check_entry: patched fop … (nfs4)` SEP modülünün NFS4 dosya işlemlerine bağlandığını gösterir; **etkisinin büyüklüğü
  ölçülmedi** (ölçüm: `rhel-nfs` §4 `nfsiostat`, SEP'li ↔ SEP'siz ya da ayar önce ↔ sonra).
- **İstisnalar çalışmıyor olabilir — belgeli:** ROOT/HOME/BIN/ETC/USR/OPT önek değişkeniyle yazılan Linux istisnası **geçersiz** olur →
  sisamddaemon yüksek CPU; çözüm önek `[NONE]` + tam yol (Broadcom KB 250717; SEP/SES 14.3 RU1–RU5, SEPLINUX-1552). Kurumdaki RHEL
  istisnalarının yazımı `[SAHA]` — SEP yöneticisine sorulacak ilk şey.
- **Donma (hung task) — kısmen belgeli, SEP için doğrudan değil:** Red Hat 5201171 (RHEL 7.9–10): güvenlik ajanı fanotify izin
  yanıtını beklerken, kendisi **NFSv4 ID eşleme upcall'ını** (`request-key` → `/usr/sbin/nfsidmap`) bekliyor → kilitlenme, "blocked for
  more than 120 seconds", yığında `fanotify_handle_event`/`fsnotify`. Listede **Twistlock Defender** var; Symantec yalnız VMware vsep ile
  birlikte anılıyor, SEP'in `sisap/sisevt` modülleri anılmıyor — SEP'in fanotify kullanıp kullanmadığı bilinmiyor. Red Hat 2302001: eski
  Symantec CSP `sisfim` modülünde hung task (RHEL 6). Yani "SEP sunucuyu dondurur" **belgede yok**; kanıt yalnız olay anının yığını (§3.1).
- **Sonuç yazımı:** "SEP yavaşlatıyor/donduruyor" ancak §3 kanıtıyla; yoksa "belgede mümkün gösterilen mekanizma şu, sizde ölçülmedi".
- **Kurum (Alp, 2026-11-03):** "Scan files on remote computers" sanırım **açık** `[SAHA]` — SEP yöneticisi doğrular; ajan sürümü "1.4 diye
  duydum, 1.6 downgrade / 1.3 upgrade yapıyoruz galiba" `[SAHA]` → `sep-istisna.py komut` paket adını okur. Saha ekranı (2026-11-03): `07-sep-install` kaynağı Satellite `pub/SAL/1.4` —
  Broadcom depo dizini; KB 222816 `SAL/1.4`'ü 14.3 RU9 ile eşler, başka bir Broadcom KB RU4 ile (çelişkili). RU9 ise KB 250717'deki
  önek hatası (RU1–RU5) bu sürümde **geçerli olmayabilir** — paket sürümü okunmadan söyleme.

### İstisna listesi — sunucudan, tam yol, kaynaklı (`sep-istisna.py`)

```bash
B=/root/ai/opencode/knowledge/skills/approved/rke2-edr
python3 $B/sep-istisna.py komut           # basılan ssh komutunu <sunucu> ile çalıştır:
ssh root@<sunucu> '<basılan komut>' | python3 $B/sep-istisna.py liste -
```

Yalnız sunucuda **var olan** yolları üç bölümde basar: **KAYNAKLI** (Broadcom KB 244505: /proc /sys /dev /var/spool /var/lib/rpm ·
RKE2 yolları — UiPath Automation Suite belgesi, SUSE'nin resmi listesi yok · MongoDB Production Notes: dbPath + log yolu, mongod.conf/
süreçten okunur · NFS bağlamaları — KB 162599, tercih politikada uzak taramayı kapatmak), **KURUM KARARI** (`/data` — Alp), **KAYNAKSIZ
ADAY** (PostgreSQL veri dizini — resmi belge yok, topluluk görüşü; docker/podman deposu). Yazım: önek `[NONE]` + tam yol (önek değişkeni
14.3 RU1–RU5'te geçersiz, KB 250717); 14.3 RU1'den beri alt dizinler her zaman dahil (Broadcom TechDocs). `/tmp`, `/var/run` bilinçli
dışarıda (güvenlik ekibi). İstisnayı SEPM'de SEP yöneticisi uygular; sonra KB 237314 profiliyle CPU'nun düştüğü ölçülür.

## 2d. SEP + Cortex XDR + Twistlock aynı makinede — çakışma, istisna türleri, performans nedenleri (araştırma 2026-12-15, Alp sorusu)

Alp: "Twistlock ve XDR Palo Alto'nun; Twistlock Kubernetes tarafından node'lara kuruluyor. SEP ile çakışıyorlar mı, istisnalar ne?"
Kaynak etiketi: **(üretici)** belge okundu · **(KB özeti)** Broadcom KB tam metni otomatik okunamadı (sayfa JS ile yükleniyor), arama
özetinden — uygulamadan önce KB'yi tarayıcıda aç · **(bulunamadı)** arandı, belge yok.

**Çakışma — belgeli olan tek kesin hüküm:**
- **(üretici)** Palo Alto *Third-party Linux security applications*: "Running Symantec Kernel Module on Linux machines side by side
  with Cortex XDR is not supported." Karşılaştırma: McAfee için "agent running without the Kernel Module and be partially protected".
  İstisna önerisi yok, sürüm yazmıyor. → SEP (çekirdek modülleri `sisap`/`sisevt`) + XDR aynı RHEL/node'da **desteklenmeyen düzen**;
  2026-10-20'deki XDR kaldırma kararı bununla uyumlu (§0). Yeni sunucuda ikisi birden görülürse tabloya ⚠️ "üretici desteklemiyor" yaz.
- **(bulunamadı)** Broadcom'un XDR ile birlikte çalışma notu; Prisma Cloud'un SEP/XDR ile birlikte çalışma ya da AV istisna belgesi.
  "Çakışır/çakışmaz" diye hüküm verme; §3 kanıtı ve güvenlik ekibine soru.
- **Twistlock = Prisma Cloud Defender (Palo Alto)** — DaemonSet, OS'e kurulmaz (§0). **(üretici)** Prisma *System Requirements*: Docker
  host'ta veri `/var/lib/twistlock`; cgroup ile **512 MB RAM / 900 CPU share** sınırı, tipik yük **~%1-5 CPU, 30-70 MB RAM**. Bunun çok
  üstündeyse Defender ya da onu tarayan başka ajan aday (ölç: `kubectl top pod -n <ns>`, node'da `ps`).
- **Cortex XDR (üretici):** süreçler `pmd` (ana) → `dypd`/`dypdng`, `analyzerd`, `lted`; `lted` bellek ölçümünde RSS toplamı yanıltır,
  PSS (`smem`) kullan. Kubernetes'te desteklenen kurulum konsoldan üretilen YAML ile **DaemonSet** (docker ve containerd); kurulum dizini
  `/opt/traps` (Install the Cortex XDR agent for Linux).

**SEP Linux istisna türleri — hangi bileşen neyle hariç tutulur:**

| Tür | Bileşen | Yazım / kural | Kaynak |
|---|---|---|---|
| **Klasör** | Auto-Protect + zamanlanmış/isteğe bağlı tarama | SEPM → Exceptions → Add → Linux Exceptions → Folder. Kapsam seçilir: **tüm taramalar / yalnız Auto-Protect / yalnız zamanlanmış+isteğe bağlı**. Önek **NONE** + tam yol (önekler ROOT/HOME/BIN/ETC/USR/OPT RU1–RU5'te geçersiz istisna üretir). 14.3 RU1'den beri **alt dizinler her zaman** hariç ("Also exclude subfolders" desteklenmez). Joker `*`/`?` 14.3 RU5'ten önce desteklenmez | (üretici) Add Folder Exception for Linux clients; (KB özeti) 250717 |
| **Uzantı** | Auto-Protect + zamanlanmış/isteğe bağlı | Linux Exceptions → Extensions; joker desteklenir | (üretici) TechDocs exceptions |
| **Taranacak uzantılar** | Auto-Protect | Policy → Linux Settings → Auto-Protect → Scan Details: "Scan all files" ya da "Scan only selected extensions" (listeyi "reset to default" ile varsayılana döner). **Varsayılan uzantı listesi belgede bulunamadı** → SEPM'den politikanın dökümünü SEP yöneticisinden iste; liste uydurma | (üretici) Linux Auto-Protect: Scan Details |
| **Süreç** — Auto-Protect | — | Linux Auto-Protect için **süreç istisnası belgede bulunamadı** (yalnız klasör/uzantı) | (bulunamadı) |
| **Süreç** — EDR/IDS (`sisidsdaemon`) | Detection and Response politikası | **14.3 RU6+**: Endpoint Activity Recorder Rules → Linux → "Process Activity" kuralı, Actor = sürecin **tam yolu** (klasör yetmez); çok olay üreten, olay müdahale ekibinin ilgilenmediği süreçler için | (KB özeti) 265777 |
| Sahte dosya sistemleri | Auto-Protect | `/proc` `/sys` `/dev` 14.3 RU1 MP1'den beri sürücü tarafından **varsayılan hariç** — istisna gerekmez | (KB özeti) 244505 |

Ters yön — SEP'i başka güvenlik ürününden hariç tutma: Broadcom KB 232244 ("Excluding Endpoint Protection/Security from 3rd party
Security Software") var, **tam metin okunamadı** → yol listesini KB'den ya da sunucudan (`rpm -ql` SEP paketleri, `/opt/Symantec`,
`/usr/lib/symantec` — §0'da ölçülmüş yollar) al; ezberden yazma.

**İnsanlar neden performans sorunu yaşamış (Broadcom KB'leri; topluluk forumunda Kubernetes'e özgü kayıt bulunamadı):**
1. **İstisna sessizce geçersiz:** önek değişkeniyle yazılmış Linux istisnası → `sisamddaemon` yüksek CPU (KB 250717, 14.3 RU1–RU5).
2. **Sık değişen büyük dosyalar** tekrar tekrar taranıyor (`/var/spool`, `/var/mail` örneği) → bilinen-iyi yazılım ve sık erişilen yollara
   istisna; 10 dk Auto-Protect profili ile hangi dosyaların tarandığını gör (KB 244505, KB 237314 — §2b profil komutu).
3. **Arşiv içi tarama + uzak (NFS) tarama açık** → "Scan files inside compressed files" ve "Scan files on remote computers" kapat (KB 162599).
4. **Zamanlanmış/tam tarama CPU sıçraması** → 14.3 RU6+ ile azaldığı bildiriliyor (KB 271055, 371233 — Japonca). Taramayı yoğun saat
   dışına koy (öneri — SEP yöneticisi).
5. **EDR politikası uygulanınca `sisidsdaemon`** → süreç istisnası (KB 265777, RU6+) ya da IDS konteyner izleme kapatma (KB 240470, §2).
6. **"%100'ün üstü" yanılgısı:** `sisamddaemon` çok iş parçacıklı, `top` tüm iş parçacıklarını toplar (Symantec TECH204707) — çekirdek
   sayısına böl, §1a-2 `node-cpu.py` bunu yapar.

**Rapor dili:** "üretici belgesi X diyor / KB özeti Y diyor / sizde ölçülen Z". Kubernetes node'unda istisna adayı yollar §2b
`sep-istisna.py` (yalnız sunucuda var olanlar) + §5. İstisna ekleme, uzantı listesi ve politika değişikliği **SEP yöneticisinin işi** — öner.

## 2c. SEP/EDR kaynak sınırı — sunucunun rolüne göre değerlendirme (araştırma 2026-11-23, Alp sorusu)

Alp (2026-11-23): "SEP sınırlamada doğrusu nedir bilemiyoruz … sunucu veritabanı mı, Kubernetes node'u mu, Mongo mu bilmediğimiz için
böyle ayarladık … derin bir çalışma yapmadık." Bugünkü ayar **her sunucuda aynı**: `sdcss.slice` + `sdcss-amd.slice` CPU %400, MemoryHigh
2G, MemoryMax 3G (§0). Bu bölüm karar vermez; değeri Alp ve güvenlik ekibi **ölçümle** seçer.

**Kaynaklar ne diyor:**
- **Üretici (Broadcom KB 236571 "High CPU usage by sisamddaemon", SEP 14.3 RU1+):** cgroup/systemd sınırından **hiç söz etmez**. Belgelenen
  kaldıraç tarama iş parçacığı sayısıdır — `/opt/Symantec/sdcssagent/AMD/system/AntiMalware.ini` **ve** `AntiMalware.ini.1`:
  `amdmanagement.ap.scan.threads=` (gerçek zamanlı/AutoProtect) ve `amdmanagement.ondemand.scan.threads=`. "By default, SEP assigns in
  threads as much as CPU assigned to the system"; en az 4, en çok 16; ≥16 çekirdekte yarıya ya da çeyreğe indirilebilir; "The minimum
  recommended amount of CPU core … with SEP client is 4". Uygulama: null policy (`su - sisips` → `./sisipsconfig.sh -r`) → `/usr/lib/symantec/stop.sh`
  → iki dosya → `start.sh` → `./sisipsconfig.sh -s` (değişiklik — güvenlik ekibiyle, önce test sunucusunda).
- **systemd (man systemd.resource-control, systemd 257):** `CPUQuota` yüzdesi **tek CPU'ya göredir** — %400 = en çok 4 CPU'luk süre, makine
  kaç çekirdekli olursa olsun (4 çekirdekte fiilen sınırsız, 64 çekirdekte payı küçük). `MemoryHigh` = "throttling limit … main mechanism";
  `MemoryMax` = aşılırsa "out-of-memory killer is invoked inside the unit" — "use MemoryMax= as the last line of defense". Yani 3G aşılırsa
  **SEP süreci öldürülür, koruma kesilir**. `CPUWeight` (1–10000, varsayılan 100) yalnız CPU için yarış olduğunda pay böler, boşta kısmaz.
- **Hesap (kaynak değil, aritmetik):** iş parçacığı varsayılanı çekirdek sayısı; 32 çekirdekli sunucuda 32 tarama iş parçacığı %400 kotaya
  sıkışır. Tahmin: gerçek zamanlı tarama dosya açılışını bekletiyorsa kısılan CPU uygulama gecikmesine döner — belgede yok, ölç.
- **Veritabanı — MongoDB (Production Notes, "MongoDB dbPath"):** AV/EDR taramasından **veri yolu (`storage.dbPath`) ve log yolu
  (`systemLog.path`) hariç tutulmalı**: "The I/O and CPU costs to scan these files may significantly decrease performance without
  providing any security benefits"; tutulmazsa "the scanner could quarantine or delete important files … corrupt your database". DB
  sunucusunda asıl iş sınır değil **istisna** (§2b istisna listesi). PostgreSQL için resmi bir AV notu bulunamadı (arama 503 verdi) — `[araştırılmadı]`.
- **Kubernetes node (kubernetes.io "Reserve Compute Resources for System Daemons", v1.34 — sayfa özetinden, birebir alıntı değil):**
  kubelet `systemReserved`, sshd/udev gibi **işletim sistemi daemon'ları** içindir — node'a doğrudan kurulu SEP/XDR bu sınıftadır;
  ayrılmazsa pod'lar o kaynağı da kullanır. Pod olarak çalışan ajan (Twistlock Defender DaemonSet) `systemReserved`'a girmez, kendi pod
  `resources`'ıyla sınırlanır. Sayfa: önce pod'lar için Allocatable'ı uygula; `systemReserved`'ı cgroup ile **zorlamak** kritik servisleri
  aç bırakabilir — yalnız ölçümden sonra. RKE2'de `kubelet-arg` ile verilir `[doğrula: rke2 config.yaml, kurum kümesi]`.

**Ölçüm (salt-okunur; sınır var mı, değdi mi):** bir hafta, aynı saatlerde, rol başına en az bir sunucu.

```bash
for s in sdcss.slice sdcss-amd.slice; do echo "== $s"; systemctl show $s -p CPUQuotaPerSecUSec -p MemoryHigh -p MemoryMax -p MemoryCurrent -p MemoryPeak -p CPUUsageNSec | paste -sd' ';
  grep -E 'nr_throttled|throttled_usec' /sys/fs/cgroup/$s/cpu.stat; tr '\n' ' ' < /sys/fs/cgroup/$s/memory.events; echo; done
grep -E 'scan.threads' /opt/Symantec/sdcssagent/AMD/system/AntiMalware.ini; nproc
```

Okuma: `nr_throttled`/`throttled_usec` artıyorsa CPU kotası tarama hızını kısıyor · `memory.events` `high` artıyorsa MemoryHigh'a değiyor
(yavaşlatılıyor), `max`/`oom_kill` > 0 ise SEP **öldürülmüş** (koruma kesintisi — raporda en üstte) · `MemoryPeak` gerçek tepe.
(Alanlar bu makinede `system.slice` üzerinde doğrulandı; SEP slice'ı sahada yoksa "sınır uygulanmamış" de.)

**Rol → değerlendirme (öneri iskeleti; sayı ölçümden gelir):**

| Rol | Önce | Sınır için bakılacak |
|---|---|---|
| Veritabanı (Mongo, Postgres …) | Veri + log yolu istisnası (MongoDB belgesi) | throttling varken sorgu gecikmesi; MemoryMax'e değiyorsa yükselt |
| Kubernetes node | Ajan toplamı kubelet `systemReserved`'a sığıyor mu | node'da `kubectl describe node` Allocatable; Defender pod limiti ayrı |
| Uygulama / genel | Bugünkü değer başlangıç | `oom_kill` > 0 ya da sürekli throttling → değeri artır ya da `CPUWeight`'e geç |
| Az çekirdekli (≤4) | Üretici en az 4 çekirdek önerir | %400 kotası zaten sınırsız — sınır yerine iş parçacığı |

Önerilen ilke (Alp onayı bekler): **MemoryHigh asıl sınır, MemoryMax yalnız taşma koruması** (man); CPU kotası ile tarama iş parçacığı sayısı
birbirine uygun (iş parçacığı ≤ kota CPU sayısı, üretici alt sınırı 4); DB'de önce istisna.

## 2e. Sürüm, çekirdek modülü, Deep Security, Kubernetes istisna kaynakları (araştırma 2026-12-22, Alp sorusu)

Kaynak etiketi: **(KB özeti)** Broadcom/Trend/Red Hat KB — tam metin otomatik okunamadı, arama özetinden; uygulamadan önce tarayıcıda aç.

**SEP Linux sürüm ve RHEL:**
- **RHEL 9.7 + SEP 14.3 RU8 ve öncesi kurulmaz** (OpenSSL hatası); RU9 gerekir (KB özeti 423417). Yeni/yükseltilen RHEL 9.7'de önce
  `rpm -qa | grep -iE "sdcss|symantec"` ile RU'yu oku.
- Linux için **14.3 RU10 yok**; RU9'dan sonraki hat **14.4** — RHEL 10 desteği, SEPM istemci ayrıntısında çekirdek modülü sürümü
  (TechDocs "What's new 14.4"; 14.4/RU10 sistem gereksinimleri: RHEL 7, 8, 9, 10). "Sürüm 14'te sorun" denirse hangi RU ve hangi
  belirti — sor; genel hüküm yazma.
- RU9 bilinen sorun: Intelligent Updater RHEL 9'da `uncompress` ister → `ncompress` paketi (RU9 sürüm notları).

**Auto-Protect gerçekten açık mı (çekirdek modülü):**
- Auto-Protect uyumlu çekirdek modülü ister; derlenemezse **kurulur ama kapalı** kalır, SEPM "Component is Malfunctioning" der —
  sebep çekirdek uyumsuzluğu ya da Secure Boot (KB özeti 266368). Çekirdek güncellemesinden sonra modül tazeleme:
  `/usr/lib/symantec/installagent.sh --update-kmod` (değişiklik — SEP yöneticisi; RU9 sürüm notları SEPLINUX-1472).
- Okuma (KB özeti 385089 — `sav` aracı): `/opt/Symantec/sdcssagent/AMD/tools/sav info -a` (Auto-Protect durumu) ·
  `cat /proc/sisap/status` (`mode=ENA` açık, `mode=DIS` kapalı) · `sav info -d` (tanımlar) · `sav info -p` (ajan sürümü, RU3+).
  "SEP koruyor / SEP yüküdür" demeden önce bu ikisini oku: AP kapalıysa yük ve koruma tartışması değişir.
- **Çalıştırılan dosya taranır mı:** belgede "erişilen ya da değişen her dosya" (KB 237314); modülde "çalıştırmadan önce tara" bayrağı
  `SISAP_FL_AP_EX` var ama her bayrak SEPM'den ayarlanamıyor (KB özeti 385089). Linux'ta varsayılan: sıkıştırılmış dosya içi ve
  sembolik bağlantı **taranmaz** (KB 162599, 178294). Sizin sürümde çalıştırmada tarama olup olmadığını belge kesin söylemiyor →
  AP profili (§2b) ile ölç, "görür/görmez" diye kesin yazma.

**Donmayı kanıtlama (Red Hat):**
- Güvenlik ajanı fanotify izin yanıtını beklerken kilitlenme: görevler `fanotify_handle_event()`'te D durumunda; `hung_task_panic`
  açıksa sunucu çöker, değilse tek çare reset (Red Hat 5201171 — Symantec ve Trend Micro adıyla sayılıyor).
- Yeni çekirdeklerde `fs.fanotify.watchdog_timeout` cevaplanmayan izin olaylarını loglar (varsayılan 0 = kapalı; LWN 1028400, upstream).
  RHEL çekirdeğinde var mı: `sysctl fs.fanotify.watchdog_timeout` (okuma) — yoksa "yok" yaz. Ölçüldü: AlmaLinux 10 çekirdeği
  6.12.0-264.el10'da **var** (değer 0); RHEL 8/9'da ölçülmedi. Açmak değişikliktir. Zaman serisi: `edr-metrik.py` (`kanit.md` §6).
- En güçlü kanıt olay anının çekirdek yığını (SKILL §3.1): kalıcı journal + `hung task` satırı; `kdump` + `hung_task_panic` yalnız
  test kümesinde, onayla (vmcore boyutu, reset).

**Trend Micro Deep Security (alternatif olarak konuşulursa — karar güvenlik ekibinin):**
- Ürün adı Trend Vision One Server & Workload Protection ("TrendAI"); DS 20 LTS'de her güncelleme yayından 3 yıl standart + 4 yıl
  uzatılmış destek (DS LTS yaşam döngüsü sayfası).
- RHEL 9/10'da sistem `rpm` paketi güncellenince DS ajanı **başlamıyor** (OpenSSL 3.0/3.4 sembol hatası; KB özeti KA-0021622,
  Red Hat 7133884) — yama günü riski.
- DS 12'de düzeltilen hata: "Anti-Malware gerçek zamanlı tarama açıkken **Rancher Kubernetes pod'ları düzgün sonlanamıyor**" (DS 12
  yönetim kılavuzu). Ajan konteynere değil host'a kurulur; konteyner için yalnız gerçek zamanlı tarama (DS Docker sayfası).
  containerd için resmi belge bulunamadı.
- Sonuç cümlesi: **ürün değiştirmek mekanizmayı kaldırmaz** — gerçek zamanlı tarama yapan her ajan Kubernetes node'unda aynı riski taşır;
  çözüm istisna + ölçüm (§2b, SKILL §3).

**Kubernetes node'unda AV istisnası — kaynaklar:**
- SUSE/Rancher'ın **resmi RKE2 AV istisna listesi yok**; SUSE forumunda SEP'li RKE2'de "pod'lar Terminating'de kalıyor" sorusu cevapsız
  (SUSE forum 42602) — sizdeki belirtiyle aynı.
- En somut RKE2 listesi UiPath Automation Suite belgesi: süreçler (rke2-server/agent, containerd, kubelet, etcd, runc, ctr) ve dizinler
  (`/var/lib/rancher`, `/var/lib/kubelet`, `/etc/rancher/rke2`, `/run/containerd`, `/var/lib/containerd`, `/var/log/pods`, `/etc/cni`,
  `/opt/cni`; özyinelemeli). Mirantis: bu istisnalar imaj katmanlarını taramadan çıkarır → telafi olarak periyodik çevrimdışı tarama.
  `sep-istisna.py` yalnız sunucuda var olan yolları basar (§2b).
