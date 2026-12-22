# rke2-edr — kurum durumu ve saha geçmişi (2026-10 → 2026-12)

> SKILL.md §0'ın eski tam metni (2026-12-22'de ayrıldı). Ajan durumu her olayda ölçülür; buradaki maddeler tarihseldir.

## Kurum durumu — tam metin

- **Güncel (Alp, 2026-11-03):** k8s node'larında OS üzerine **XDR kurulmadı**; **Twistlock (Prisma Cloud Defender)** OS'e kurulu değil,
  kümede **DaemonSet** olarak çalışıyor — süreci OS'te `defender` diye görünür (bu yüzden `systemctl` listesinde servis olarak çıkmaz,
  `ps`'te çıkar). Alp tahmini: "sanırım izleme modunda" — mod (alert / prevent-block) Prisma Console'daki runtime kuralındadır, node'dan
  okunmaz → `[SAHA]`, güvenlik ekibine sor; "izleme modunda, etkisi yok" diye yazma. **SEP** OS'te kurulu; Alp'e göre Symantec'in
  gerçek zamanlı AV taraması + IPS + IDS ürünü (Alp: "sanırım" — bileşenleri sunucuda ölç: `lsmod` `sisap`/`sisevt`, `sisidsdaemon`
  süreci, §1). RHEL makinelerde SEP'in bazı istisnaları (exception) var — hangi yol/süreç `[SAHA]`.
  Ölç (okuma): `kubectl get ds -A | grep -i -e defender -e twistlock` (1. master) · node'da `pgrep -a defender` · `lsmod | grep -i sis`.
- **Birlikte kurulum kuralı (Alp, 2026-12-22):** üç ürün aynı makinede olmaz. **Twistlock varsa XDR kurulmaz**; **Twistlock + SEP**
  istisnalarla birlikte çalışır. (Üretici tarafı: Palo Alto, SEP çekirdek modülü + XDR'ı desteklemiyor — §2d.) Tabloda üçü ya da
  XDR + Twistlock birlikte görülürse ⚠️ "kurum kuralına aykırı" yaz; kaldırma kararı güvenlik ekibinin.
- **Alp, 2026-12-09 (sözlü):** SEP'li RHEL sunucularda performans kaybı ve **donma** sürüyor. Sanal dosya sistemleri (cgroup vb.)
  taramadan hariç tutuldu; **IPS çalışmıyor**, **tarama + gerçek zamanlı tarama (Auto-Protect) çalışıyor**. Eskiden XDR ile çakışıyordu
  (XDR artık yok — yine ölç). Sürüm Alp'e göre "8.1.4" `[SAHA]` — repodaki son ölçüm 14.3.9681.9100 (2026-11-23); paket adını oku
  (`sep-istisna.py komut`), söylenene göre yazma. Çoğu sunucuda sysstat yok → geçmiş bakılamaz; kurmak değişikliktir (CN, kullanıcı).
  Donma akışı: `node-durum.py` (D süreçleri + beklediği çekirdek yeri: `fanotify`/`fsnotify`/`sis*` = tarama bekleniyor → bulgu) →
  §2b (istisna yazımı `[NONE]` + tam yol, "Scan files on remote computers") → §3 (olay anı yığını) → §4 (kapat-gözle, tek ajan).
  Aşağıdaki maddeler tarihseldir; ajan durumu her olayda §1 komutuyla ölçülür.

- Test kümesi worker'larında üç ajan (Alp, saha G72, 2026-10-20): **SEP** (Symantec, `sisamdagent`; `sisap`/`sisevt` modülleri —
  saha G44), **Cortex XDR** (Palo Alto Networks — eski adı Traps; systemd `traps_pmd`, `/opt/traps/bin/pmd`, sürüm `/opt/traps/version.txt`, araç `/opt/traps/bin/cytool` — Palo Alto Cortex XDR Agent belgesi), **Twistlock** (Prisma Cloud Defender,
  `/usr/local/bin/defender`). Kurum SEP kaynak sınırı: CPU %400, MemoryHigh 2G, Max 3G (saha G44, kaynak `08-sep-sinirlama` `[SAHA]`).
- **Sınır SEP'in bütün servislerinde olmalı (Alp, 2026-11-23):** SEP'in üreticinin durum betiği `/usr/lib/symantec/status.sh` — saha
  ekranı (srvsatellite, 2026-11-23, SEPM 14.3.9681.9100): daemon'lar `cafagent`, `sisamdagent`, `sisidsagent`, `sisipsagent`, `sisevtd`
  (hepsi running), modüller `sisevt`, `sisap` (loaded). Kurum ekibinin `08-sep-sinirlama` playbook'u hepsine sınır koymalı. Yalnız
  `sisamdagent`'a bakıp "sınırlı" deme — her birini ölç (salt-okunur; systemd 257'de denendi; systemd birim adı daemon adından farklıysa
  listede görünür):
  ```bash
  /usr/lib/symantec/status.sh
  for u in $(systemctl list-units --all --plain --no-legend --type=service 'sis*' 'caf*' 'sdcss*' | awk '{print $1}'); do
    systemctl show "$u" -p Id -p ActiveState -p Slice -p CPUQuotaPerSecUSec -p MemoryHigh -p MemoryMax | paste -sd' '; done
  ```
  `infinity` = o birimde sınır yok. **Kurum playbook'u sınırı slice'a koyar:** `08-sep-sinirlama.yaml` → `sdcss.slice` ve
  `sdcss-amd.slice` (kurumsal bilgi, SEP kurulum akışı, 2026-11-04). Asıl denetim:
  ```bash
  systemctl show sdcss.slice sdcss-amd.slice -p Id -p CPUQuotaPerSecUSec -p MemoryHigh -p MemoryMax
  ```
  Beklenen (CPU %400, MemoryHigh 2G, Max 3G) systemd'de `CPUQuotaPerSecUSec=4s MemoryHigh=2147483648 MemoryMax=3221225472`
  (ölçüldü: systemd 257, `systemd-run -p CPUQuota=400% -p MemoryHigh=2G -p MemoryMax=3G`). Servislerin `Slice=` alanı bu iki slice'tan
  biri değilse sınır o servise işlemiyor → "sınır eksik: <servis> (Slice=…)". Sürüm: RU9 en son kurulan, RU4 da olabilir (Alp) — her
  sunucuda `rpm -qa | grep -iE "sdcss|symantec"`; saha kaydı: stlrancherwor07-14'te `14.3.9681.9100` (2026-09-30 kurulum).
- 2026-10-20 wor14: önce ssh zaman aşımı + `antrea-agent` liveness `connection refused`; Alp **XDR'ı kaldırdı** → Ready, antrea
  2/2 Running (ajan raporu). SEP belki kapatılacak; **Twistlock kalacak** (kaldırılamaz). wor14'te ağır iş yükü: Milvus.
- **2026-10-20 akşam (Alp):** XDR (`traps_pmd`) wor07-14'te `disable`; SEP de kapatılıyor (Alp kararı — iki ajan birlikte, tüm
  grupta). Bundan sonraki olayda ilk soru: ajanlar gerçekten kapalı mı (`systemctl is-active`, `lsmod`) — kapalıysa sebep
  ajanların dışında aranır (hipervizör §5b, OVS/Antrea `rke2-denetim` §4).
- **2026-10-21 sabah (saha G77):** wor12 ve wor13 yine erişilemez (ansible ad-hoc 60 sn'de takıldı; wor13 07:03'te Ready'di).
  XDR 10-20'de yalnız `disable` edildi (`stop` görünmedi) → önce `systemctl is-active traps_pmd` ve `lsmod | grep traps` ile
  gerçekten kapalı mı oku. **Kapalıysa** bu olay XDR adayını zayıflatır (§4: tekrar = aday elenir).
- wor14'ün önceki olayları: 10-12, 10-15, 10-19 05:30, 10-20 (saha G7-G11, G48, G71) — aralık 1-4 gün.

**Ajanlar gerçekten kapalı mı — node başına tek tablo** (G76: XDR yalnız `disable` edilmişti, `stop` görünmedi; "kapalı" sanıldı):

```bash
ansible <grup|wor07,wor08,> -i <envanter> -m shell -f 20 -T 10 --task-timeout 30 -t isler/cikti/filo/edr -a 'echo sep_servis=$(systemctl is-active sisamdagent 2>/dev/null); echo sep_acilista=$(systemctl is-enabled sisamdagent 2>/dev/null); echo sep_modul=$(lsmod | awk "/^sis/{printf \"%s,\", \$1}"); echo xdr_servis=$(systemctl is-active traps_pmd 2>/dev/null); echo xdr_acilista=$(systemctl is-enabled traps_pmd 2>/dev/null); echo xdr_modul=$(lsmod | awk "/^traps/{printf \"%s,\", \$1}"); echo twistlock=$(pgrep -f /usr/local/bin/defender >/dev/null && echo calisiyor || echo yok); echo acik_gun=$(awk "{print int(\$1/86400)}" /proc/uptime)'
python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/filo-tablo.py isler/cikti/filo/edr --kv
```

`*_servis` = şu an çalışıyor mu (`active`), `*_acilista` = açılışta başlar mı (`enabled`/`disabled`/`not-found`), `*_modul` = yüklü
çekirdek modülleri (servis durdurulsa da modül kalabilir — "kapalı" demek için ikisi de boş/`inactive` olmalı), `acik_gun` = son
açılıştan beri gün (reboot sonrası modül gelmiş mi). Ölçüldü (ajansız makinede): `inactive · not-found · (boş)`. Kilitten geçiyor.


## Saha G127 (2026-11-23) — neden node-cpu.py
2026-11-23: ajan başka kümeye,
sonra başka master'a baktı, `kubectl top node`'a "SAHTE" deyip kaynaksız açıklama uydurdu; gerçek sebep SEP `sisamddaemon` %356 / 4 çekirdek,
%94 sy idi — hiç ölçülmedi
