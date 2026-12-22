---
name: rke2-edr
description: RKE2/RHEL'de güvenlik ajanlarının (SEP, Cortex XDR/Traps, Prisma Defender) takılma, yüksek CPU/bellek, NFS taraması etkisini incelerken, "kapattım, düzeldi mi" doğrularken kullan. "edr", "xdr", "traps", "sep", "twistlock", "güvenlik ajanı", "sep limit", "sdcss.slice", "sep durdur", "stop.sh" isteklerinde tetiklenir. Genel takılma `rke2-denetim` §4. Okur; SEP durdur yalnız istenince (§4a).
---

# Güvenlik ajanları (EDR/AV) ve node takılması

Kaynak etiketi: **(Alp)** kurum bilgisi · **(saha G…)** saha gözlemi · **(üretici)** üretici dokümanı · **(genel)** genel bilgi —
"(genel)" ve "tahmin:" maddeleri öneri olarak yazılır, kesin bulgu olarak değil.

## 0. Kurum durumu (özet — tam metin ve saha geçmişi: `gecmis.md`)

- **Ajanlar (Alp 2026-11-03, 2026-12-22):** SEP OS'te kurulu. Twistlock (Prisma Cloud Defender) kümede DaemonSet, OS'te süreci `defender`.
  Cortex XDR k8s node'larından kaldırıldı (2026-10-20). **Kural: Twistlock varsa XDR kurulmaz; Twistlock + SEP istisnalarla birlikte
  çalışır** (üretici: Palo Alto, SEP çekirdek modülü + XDR'ı desteklemiyor — `sep.md` §2d). Üçü ya da XDR + Twistlock birlikte görülürse
  ⚠️ "kurum kuralına aykırı" yaz; kaldırma kararı güvenlik ekibinin.
- **Sürüm söylenene göre yazılmaz:** `rpm -qa | grep -iE "sdcss|symantec"` (saha kaydı 14.3.9681.9100). RU ↔ RHEL küçük sürüm uyumu ve
  çekirdek güncellemesinden sonra Auto-Protect'in kapalı kalması: `sep.md` §2e.
- **Donma/performans şikâyeti sürüyor (Alp 2026-12-09):** §1a `node-durum.py` → istisna (`sep.md` §2b) → §3 kanıt → §4 kapat-gözle.
- **Kaynak sınırı** slice'ta (kurum `08-sep-sinirlama`: CPU %400, MemoryHigh 2G, Max 3G). Denetim (okuma):
  `systemctl show sdcss.slice sdcss-amd.slice -p Id -p CPUQuotaPerSecUSec -p MemoryHigh -p MemoryMax` — beklenen `4s 2147483648 3221225472`;
  servislerin `Slice=`'ı bu ikisinden biri değilse sınır işlemiyor. Değerlendirme: `sep.md` §2c. Durum: `/usr/lib/symantec/status.sh`.
- **Filo sağlığı / ajanlar gerçekten kapalı mı:** `sep-saglik.py` (aşağıda) — "disable" ≠ durdu; modül yüklü kalabilir.

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Belirti:** node takılması mı, yüksek CPU/bellek mi, NFS yavaşlığı mı, donma mı — ne zaman, ne sıklıkta.
2. **Nerede:** hangi node/sunucu(lar); küme node'u mu, düz RHEL sunucu mu.
3. **Değişiklik oldu mu:** ajan kapatıldı / kaldırıldı / istisna eklendi mi, ne zaman ("kapatınca düzeldi" iddiası §4 ile doğrulanır).
4. **Amaç:** "sebep ajan mı" sorusu mu (§3 kanıt), ilgili ekibe öneri / istisna listesi mi (`kanit.md` §5).

Sorma: hangi ajan kurulu, süreçleri, CPU payı — §1 okur. Ajanın modu/politikası konsoldadır; node'dan okunamıyorsa "bilinmiyor".

## 1a. Node sağlığı — `node-durum.py` (CPU · RAM · disk · ağ · loglar; Alp 2026-11-23)

"Node/sunucu durumu", "neden yavaş", "dmesg/kernel log", "OOM", "%100" — **tek betik, beş eksen** (yalnız CPU sorusunda `node-cpu.py`, aşağıda):

```bash
python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-durum.py komut <node> [--saat N]   # log penceresi, varsayılan 24
#  1) master'da kubectl (IP, koşullar, taint, olaylar, restart, top) — master erişilmezse SIRADAKİ master (k8s-sorun)
#  2) node'da: top + /proc/diskstats + /proc/net/dev iki örnek, meminfo, df/inode, conntrack, PSI, D-state, çekirdek logları
#     (journal -k son N saat · dmesg · /var/log/messages), journal uyarıları birim başına, sysstat durumu
{ <1. komut>; <2. komut>; } | python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-durum.py tani <node> -
```

- **Node'a ssh olmuyorsa** (banner timeout / refused) yalnız 1. çıktıyı ver → **erişilemeyen node modu** (çıkış 4): Kubernetes'in son bildiği
  koşullar, `unreachable` taint, olaylar, restart; sonraki adım vCenter/konsol. Kümede olmayan sunucuda yalnız 2. komut (çıkış 0/1).
- Eşikler yalnız kaynaklı: kubelet varsayılan tahliye eşikleri (memory.available<100Mi, nodefs.available<10%, nodefs.inodesFree<5% —
  kubernetes.io "Node-pressure Eviction"). Disk await/%util, ağ hızı, PSI, conntrack **sayı olarak** basılır, eşik uydurulmaz.
- Çekirdek mesajları sınıflanır (OOM, hung task, lockup/rcu stall, disk/FS hatası, conntrack dolu, link down/up, Call Trace, segfault;
  anlamları `rhel-sorun` §3), her sınıf için ilk/son satır. **"Desen yok" ≠ "sorun yok":** betik kaynak derinliğini yazar (journal kalıcı
  mı, boot sayısı, dmesg ilk satırı, en eski messages) — kalıcı olmayan journal'da reboot öncesi görünmez.
- Geçmiş eğilim: aynı pencereyle `rhel-performans/sar-ozet.py --son <N>h` (disk, ağ, swap, kuyruk dahil). sysstat kurulu/açık değilse betik söyler.
- Çıkış: 0 bulgu yok · 1 bulgu · 2 eksik · 3 yanlış sunucu (hostname) · 4 node erişilemedi. Ölçüldü: bu makinede node komutu (~2.5 sn) +
  saha değerleriyle (erişilemeyen master, OOM/dolu disk/ağ hatası).

## 1a-2. Yalnız CPU %100 — `node-cpu.py` (saha G127)

"Master/node neden %100 CPU?", "yük neden dağılmıyor?" sorusunda **elle ps/top yorumlama — betiği çalıştır** (saha G127 — `gecmis.md`):

```bash
python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-cpu.py komut <node>   # iki salt-okunur komut basar
#  1) 1. master'da kubectl → node IP'si, kapasite, top node, node'daki pod'lar + top pod
#  2) node'un KENDİSİNDE (IP 1. çıktıdan) → hostname, nproc, yük, top (2 sn örnek), SEP slice kotası/throttling
{ <1. komut>; <2. komut>; } | python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-cpu.py tani <node> -
```

Betik: hostname node adıyla eşleşmezse **DUR** (çıkış 3, sonuç yazma) · `kubectl top node − pod'ların toplamı = pod dışı süreçler` · süreçleri
sahibine göre toplar (SEP / XDR / Twistlock / Kubernetes / izleme) · SEP kotası ≥ çekirdek sayısıysa "sınır bu makinede ETKİSİZ" · `top` ile
`kubectl top node` farklıysa ikisini de gösterir, "sahte" demez. Çıkış: 0 bulgu yok · 1 bulgu · 2 eksik · 3 yanlış sunucu. Sonra `sep.md` §2c
(sınır/istisna değerlendirmesi) ve §3 (olay anı kanıtı). Ölçüldü: bu makinede node komutu (SEP yok → yanlış bulgu yok) + saha değerleriyle.

## 1. Envanter (okuma)

Tek node (ssh):

```bash
systemctl list-units --type=service --all --no-pager | grep -i -e sisam -e sdcss -e traps -e cortex -e twistlock -e defender -e falcon
ps -eo pid,pcpu,rss,etime,cmd --sort=-pcpu | grep -i -e sisamd -e /opt/traps -e defender -e falcon | grep -v grep | head -15
lsmod | grep -i -e sisap -e sisevt -e traps -e falcon
cat /proc/sys/kernel/tainted; journalctl -k -b --no-pager | grep -i -e "module verification" -e traps -e sisap -e sisevt | tail -10
```

Küme tarafı (DaemonSet olarak kurulanlar): `kubectl get ds -A | grep -i -e twistlock -e defender -e cortex -e xdr`.

Bütün grup (ansible ad-hoc, tek izin — `filo-kontrol`); sorunlu ve sağlam node'ları yan yana koy (wor07 sağlam ↔ wor03, wor08, wor14):

```bash
ansible <grup> -i <envanter> -m shell -o -f 20 -T 10 --task-timeout 30 -a 'systemctl is-active sisamdagent traps_pmd | tr "\n" " "; lsmod | grep -c -i -e traps -e sisap; uptime'
```

## 3. Kanıt — sebep ajan mı? (en güçlüden zayıfa)

1. **Takılma anının çekirdek yığını:** `hung task` / `blocked for more than` izinde ajan modülü (`[traps]`, `[sisap]`, `[sisevt]`) ya
   da `fanotify`/`fsnotify` → ajanı doğrudan gösterir. Reset sonrası: `journalctl -b -1 -k` (journal kalıcıysa — `rke2-denetim` §5b).
2. **Ajan logu, olay saatinde:** XDR `/var/log/traps/` (kurulum logu `/var/log/traps-install.log`), SEP `/var/log/sdcsslog/`;
   `ls -la --time-style=+%F_%T` ile o saate düşen dosyayı bul, `grep` ile pencereyi oku.
3. **Ajanın kaynak durumu:** `ps` CPU/RSS; SEP cgroup sayaçları (`systemctl show sisamdagent -p ControlGroup` → o yolda
   `memory.events` `high`/`max`, `cpu.stat` `nr_throttled`). XDR `lted` süreçleri bellek sayfası paylaşır — RSS toplamı yanıltır,
   üretici `smem` (PSS) öneriyor.
4. **Karşılaştırma:** ajanı olan/olmayan, sorunlu/sağlam node'lar (§1 ansible). Ajan her node'da aynıysa tek başına sebep değildir;
   iş yüküyle birlikte değerlendir (Milvus hangi node'larda: `kubectl get pods -A -o wide | grep -i milvus`).
5. **Kapat-gözle** (değişiklik — kullanıcı yapar): bir node'da **tek** ajan, gözlem süresi §4. Aynı anda iki ajan kapatılırsa
   hangisinin etkili olduğu bilinemez — sırayla.

Yalnız 5 varsa rapor dili: **"tahmin ediyorum: XDR — emin değilim; <tarih> kaldırıldı, <tarih>'e kadar gözlemde"**. Tersi de
aynı: "OVS'in kendi donması, XDR ile bağlantılı değil" demek için de kanıt gerekir — soket kaybı ve crash logu olmaması OVS'in
mi takıldığını, node'un mu durduğunu ayırmaz; ayıran `rke2-denetim` §4 tablosundaki `poll interval` satırıdır. "Kök neden XDR", "kernel modülü OVS ve
containerd'yi engelliyordu" gibi cümleler yalnız 1 ya da 2 ile yazılır (saha G72: ajan yığın izi göstermeden yazdı).

## 4. "Kapatınca düzeldi" — kısa kural (ayrıntı `kanit.md` §4)

Hemen sonraki `Ready`/düşük load kanıt değil; ölçüt olayın **tekrarlamaması**. Zaman çizelgesini komutla yaz (reboot, ajan durdurma),
tek değişken değiştir, gözlem süresi en uzun olay aralığının en az iki katı. Başlangıç değerini şimdi al (`kanit.md` §4 komutları).

## 4a. SEP durdur / başlat — kullanıcı açıkça isterse (Alp, saha 2026-12-07)

Üreticinin betikleri **parametresizdir** — `--stop`/`stop` gibi argüman ekleme (saha 2026-12-07: ajan `stop.sh --stop` uydurdu):
`/usr/lib/symantec/stop.sh` · `/usr/lib/symantec/start.sh` · durum `/usr/lib/symantec/status.sh` (5 daemon, §0). Hedef kümenin
node'ları haritadan (`kume-bul`; "<platform> platformunda <küme> kümesi" = o Rancher'ın yönettiği <küme>, platformun kendisi değil) — adları elle yazma:
```bash
ansible kume_<küme>_master -i <harita.ini> --list-hosts                       # hedefi göster, kullanıcı teyit eder
ansible kume_<küme>_master -i <harita.ini> -m shell -a '/usr/lib/symantec/status.sh'        # önce (okuma)
ansible kume_<küme>_master -i <harita.ini> -m shell -a '/usr/lib/symantec/stop.sh' -f 1     # değişiklik — onay; master'lar sırayla
ansible kume_<küme>_master -i <harita.ini> -m shell -a '/usr/lib/symantec/status.sh'        # sonra: daemon'lar not running mı
```
Durdurma zamanını `date` ile yaz (§4 zaman çizelgesi); açma `start.sh` aynı yolla. SEP'i durdurmak etcd/apiserver'ı etkilemez diye
söz verme — ölç (`kubectl get nodes`, `/readyz`). Kalıcı çözüm (istisna, `sep.md` §2b) ayrı iş; plana "gerekirse" diye ekleme.

## Ek dosyalar — ne zaman okunur

- `sep.md` — SEP: yüksek CPU/donma/NFS belgeleri (§2b), SEP + XDR + Twistlock ve istisna türleri (§2d), kaynak sınırı (§2c),
  sürüm/çekirdek modülü/Deep Security/Kubernetes istisna kaynakları (§2e). İstisna listesi betiği `sep-istisna.py` §2b'de.
- `kanit.md` — neden önemli (mekanizma, §2), "kapatınca düzeldi" doğrulaması (§4), kalan ajanlar için öneri (§5).
- `gecmis.md` — kurum durumu tam metni, wor07-14 olayları, saha G44/G72-G79/G127.
- **Betikler:** `sep-saglik.py komut <grup> <ini>` → `tablo isler/cikti/filo/sep` (SEP sürümü, AP, modül, slice, XDR/Twistlock; okuma) ·
  `edr-metrik.py` — Node Exporter metrikleri, donmayı zamanla ilişkilendirir (`kanit.md` §6; kurulum `sablon/edr-metrik.yaml`).

## Yapmayacakların

- Kendiliğinden ajan hizmetini durdurma (kullanıcı isterse §4a), kaldırma, modül boşaltma (`rmmod`), istisna ekleme, `LocalAgent.ini`/`AntiMalware.ini` düzenleme —
  hepsi değişiklik; kullanıcıya öner.
- Ajanın kendi tanı aracını (profil, tarama) sormadan çalıştırma.
- **Açılışı değiştiren öneri** (`/etc/modprobe.d/` kara liste, `dracut --force`, grub/çekirdek parametresi) yalnız modülün sebep
  olduğu §3.1-3.2 kanıtıyla ve **geri alma adımıyla** önerilir; yanlış initramfs node'u açılmaz bırakabilir (genel). Ajanı kaldırmak
  güvenlik ekibinin kararıdır. Saha G79: kanıt yokken kara liste + `dracut --force` önerildi.
- Kullanıcı bir adayı kapattıysa ("SEP ve XDR'ı unut, ben kapattım") o aday için öneri üretme; sıradaki katmana geç (`rke2-denetim`
  §4-§5b: node logu, hipervizör, OVS) ve kapalılığı yalnız bir kez komutla doğrula (`systemctl is-active`, `lsmod`).
