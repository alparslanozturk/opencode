# rke2-edr — mekanizma, "kapatınca düzeldi" doğrulaması, kalan ajanlar için öneri

> SKILL.md §3 (kanıt sırası) sonrası okunur: ajan kapatıldı/kaldırıldı ve "düzeldi mi" sorusunda §4, ekibe öneri yazarken §5.

## 2. Neden önemli

- Üçü de dosya/süreç olaylarını çekirdek düzeyinde yakalar: SEP Auto-Protect erişilen ya da değişen her dosyayı tarar, yoğun disk
  kullanan sunucuda CPU/bellek yükselir, çözüm sık erişilen yollara istisna (üretici: Broadcom KB 237314). Cortex XDR çekirdek
  kipinde `traps.ko` modülü yükler (`/lib/modules/<çekirdek>/traps/traps.ko`); 5.0+ çekirdekte eBPF tabanlı kullanıcı kipi de var
  (üretici: Cortex XDR Linux dokümanı). Twistlock Defender konteynerlerin dosya sistemi olaylarını izler (üretici: Prisma Cloud).
- Konteyner node'unda dosya olayı çok: imaj açma (tmpmounts), overlay katmanları, Milvus gibi yoğun yazan iş yükü. tahmin: aynı
  olayı birden çok ajan sırayla bekletirse, ajan yavaşladığında dosya açan süreçler (containerd, ovs-vswitchd, sshd) bekler →
  node "donmuş" görünür. Bu bir **mekanizma adayıdır**, kanıt §3'tedir.
- **Cortex XDR ve Kubernetes (üretici):** "Palo Alto Networks supports only Cortex XDR agent deployments carried out with the
  original YAML installation package generated directly from the Cortex XDR management console and carried out as a DaemonSet"
  (Install the Cortex XDR Agent for Kubernetes Hosts). Node'a systemd hizmeti olarak kurulan ajan bu tanıma uymuyor olabilir →
  güvenlik ekibine **soru** olarak ilet ("Kubernetes node'u için DaemonSet kurulumu mu kullanılmalı?"); kesin hüküm yazma.
- SEP IDS bileşeni varsayılan olarak her sürece (konteynerler dahil) girer, çok sayıda `sisidsdaemon` görülebilir; çözüm
  `/opt/Symantec/sdcssagent/IDS/system/LocalAgent.ini` → `Enable Container Monitor=0` + reboot, 14.3 RU1 ve üstü (üretici:
  Broadcom KB 240470). Değişikliktir — SEP yöneticisi yapar.

## 4. "Kapatınca düzeldi" nasıl doğrulanır

- Hemen sonraki `Ready` / `2/2 Running` / düşük load **kanıt değil**: node olaylar arasında zaten günlerce sağlam. Load tek başına
  kararlılık ölçütü değildir; ölçüt olayın **tekrarlamaması**.
- **Zaman çizelgesini yaz** (saha G73: reboot 14:24 → XDR durdurma 15:44 → "stabil" 15:50): ajandan önce reboot olduysa düzelme
  ajana yazılamaz, reboot'a da yazılamaz — ikisi de "tahmin". Tek değişkenli deneme: önce reboot, gözlem; sonra ajan.
  `journalctl --list-boots | tail -3`, `systemctl show traps_pmd -p InactiveEnterTimestamp` (ajan ne zaman durdu) ile saatleri
  komutla al, kafadan yazma.
- Gözlem süresi: en uzun olay aralığının en az iki katı (wor14: aralık ≤4 gün → **en az 7-8 gün**, ~2026-10-28'e kadar).
- Başlangıç değerini **şimdi** yaz, sonra karşılaştır:

```bash
kubectl -n kube-system get pods -l app=antrea -o wide --field-selector spec.nodeName=<node> -o jsonpath='{range .items[*].status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{"\n"}{end}'
kubectl get node <node> -o jsonpath='{range .status.conditions[*]}{.type}{" "}{.status}{" "}{.lastTransitionTime}{"\n"}{end}'
kubectl get events -A --field-selector involvedObject.name=<node> -o custom-columns='ZAMAN:.lastTimestamp,NEDEN:.reason' | tail
```

- Node'da (ssh): `uptime`, `lsmod | grep -i traps` — kaldırılan ajanın modülü yüklü kalmış olabilir (tahmin: reboot'a kadar);
  yüklüyse "kaldırıldı" yazma, "hizmet kapalı, modül yüklü" yaz. `ls /var/log/antrea/openvswitch/` dosyalarında yeni
  `Unreasonably long` satırı var mı (`rke2-denetim` §4).
- Aynı dönemde başka node'larda (XDR'ı duran) olay sürüyor mu: sürüyorsa ve wor14 sakinse aday güçlenir; wor14'te tekrar olursa XDR
  elenir, sıradaki aday (SEP, Twistlock, hipervizör §5b).

## 5. Kalan ajanlar için öneri (değişiklik — ilgili ekip uygular, test kümesinde önce)

- **Twistlock (kalıyor):** Defender kaynak kullanımı (`kubectl top pod -n <ns>` ya da node'da `ps`), Milvus pod'larında runtime
  dosya sistemi izleme olayı yoğun mu — Prisma konsolunda. Öneri: Milvus için runtime kuralı istisnası, Defender'a kaynak sınırı;
  sürüm notu: fsmon_v2 34.01'den beri varsayılan dosya sistemi izleme süreci (üretici: Prisma Cloud) — kurumdaki sürüm `[SAHA]`.
- **SEP (kapatılmayacaksa):** Auto-Protect profili (`su - sisips -c "./sisipsconfig.sh -approfile 10"` → `/var/log/sdcsslog/amdlog/profile.log`;
  KB 237314 — değişiklik değil ama ajan yükü getirir, kullanıcıya sor), konteyner yollarına istisna (`/var/lib/rancher`,
  `/var/lib/kubelet`, `/run/containerd`, `/var/run/antrea`, `/var/log/antrea`), IDS konteyner izleme (§2).
- **Birden çok EDR/AV aynı node'da:** ajanların birbirini istisna listesine alıp almadığı güvenlik ekibine sorulur `[SAHA]`.


## 6. Zamanla ilişkilendirme — Node Exporter + `edr-metrik.py` (Alp 2026-12-22: "izliyoruz ama ispat edemiyoruz")

Node Exporter tek başına **ne kadar** kaynak kullanıldığını gösterir, **kimin beklettiğini** göstermez. İspat için aynı zaman ekseninde:
(a) iş yükünün beklemesi — PSI (`node_pressure_*`, Node Exporter'ın pressure toplayıcısı; çekirdek ≥ 4.20, RHEL 8+), (b) ajanın CPU'su ve
kısılması, (c) fanotify/fsnotify'da bekleyen görev sayısı. `edr-metrik.py` (b) ve (c)'yi textfile olarak ekler; kurulum `sablon/edr-metrik.yaml`
(değişiklik — `uygula.sh kontrol → ilk`, önce bir sorunlu + bir sağlam node). Önce elle bak: `python3 edr-metrik.py` (okuma, ekrana basar).

| Soru | PromQL (Grafana / Prometheus) |
|---|---|
| Ajan kaç çekirdek yiyor | `rate(edr_ajan_cpu_saniye_toplam[5m])` (sahip=SEP/XDR/Twistlock) |
| SEP kotaya takılıyor mu | `rate(edr_slice_cpu_kisilma_usec_toplam[5m]) / 1e6` (saniyede kısılma saniyesi) |
| SEP bellek sınırına değiyor / öldürülüyor mu | `increase(edr_slice_bellek_olay_toplam{olay="high"}[1h])` · `…{olay="oom_kill"}` > 0 = koruma kesildi |
| Uygulamalar G/Ç ya da CPU bekliyor mu | `rate(node_pressure_io_stalled_seconds_total[5m])` · `rate(node_pressure_cpu_waiting_seconds_total[5m])` |
| Görevler ajan yanıtı mı bekliyor | `edr_d_durumu_fsnotify` > 0 (D durumu ve fanotify/fsnotify'da) — `edr_d_durumu_gorev` ile birlikte |
| Auto-Protect açık mı | `edr_sep_autoprotect_acik` (1/0/-1) — 0 iken "SEP yükü" hipotezi zayıflar |
| Betik çalışıyor mu | `time() - edr_metrik_zaman` > 120 → textfile eski |

**Okuma (rapor dili):** donma/NotReady anında (k8s olay saati) `edr_d_durumu_fsnotify` yükseliyor **ve** `node_pressure_io_stalled` artıyor **ve**
SEP CPU'su ya da kısılması aynı dakikada sıçrıyorsa → "olay anında görevler güvenlik ajanının dosya erişim yanıtını bekliyordu (metrik: …,
saat …)" — bu **güçlü dolaylı kanıttır**; doğrudan kanıt yine çekirdek yığınıdır (SKILL §3.1). Hiçbiri sıçramıyorsa sebep ajan dışında aranır
(`rke2-denetim` §4–§5b). Tek node grafiği yetmez: sorunlu ve sağlam node'u yan yana koy; istisna/ayar değişikliğinden önce en az bir olay
aralığı kadar veri topla, sonra aynı süre karşılaştır (§4).
