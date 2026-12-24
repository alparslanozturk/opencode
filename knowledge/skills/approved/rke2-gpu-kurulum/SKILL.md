---
name: rke2-gpu-kurulum
description: RKE2'ye NVIDIA GPU Operator kurarken/yükseltirken ve containerd ayarını (config-v3.toml.tmpl, nvidia runtime, CDI, NRI) yaparken kullan. "gpu operator kur", "containerd nvidia", "runtimeclass", "cdi", "nri", "FailedCreatePodSandBox", "GPU node'unda pod açılmıyor", "pause imajı" isteklerinde tetiklenir. Host sürücüsü `rhel-gpu-surucu`; denetim `rke2-gpu`; Run:ai `rke2-runai`.
---

# GPU Operator + containerd — RKE2

Kaynak: RKE2 *GPU Operators* (docs.rke2.io/add-ons/gpu_operators) ve *Advanced → Configuring containerd* (docs.rke2.io/advanced) ·
NVIDIA GPU Operator *Getting Started*, *Platform Support*, *Air-Gapped* (latest = 26.7) · Run:ai *Cluster System Requirements* — indirme
2026-10-24; §6: RKE2 *GPU Operators* + NVIDIA *Getting Started* (toolkit/CDI satırları) yeniden okundu 2026-11-13; §3+§6 k3s, gpu-operator, container-toolkit kaynak kodu 2026-12-24. **(Alp)** kurum · **(genel)** doğrulanmadı.

## 0. Önce oku (okuma)

```bash
kubectl get clusterpolicies.nvidia.com -o jsonpath='{.items[*].status.state}'; echo
kubectl get helmcharts.helm.cattle.io -A | grep -i gpu; helm list -A 2>/dev/null | grep -i gpu
kubectl -n gpu-operator get pods -o wide 2>/dev/null | head -20
ssh root@<gpu-node> 'grep -n -i nvidia /var/lib/rancher/rke2/agent/etc/containerd/config.toml | head; ls /var/lib/rancher/rke2/agent/etc/containerd/; ls /usr/local/nvidia/toolkit/nvidia-container-runtime 2>/dev/null; cat /etc/default/rke2-agent /etc/sysconfig/rke2-agent 2>/dev/null | grep -i path'
```
Sürüm uyumu (operator ↔ RKE2 ↔ RHEL ↔ sürücü ↔ GPU modeli ↔ Run:ai) **betikle**:
`python3 /root/ai/opencode/knowledge/skills/approved/surum-uyum/uyum.py kontrol --rke2 <v> --gpu-operator <v> --surucu <v> --gpu H200,B300 --runai <v> --rhel <liste>`.
Bilinen sınırlar (veri): GPU Operator **25.3 listesinde HGX B300 yok** (25.10+'da var) · 26.7 RKE2 1.33–1.37, RHEL 9.2/9.4/9.6/9.7/9.8 ve 10.0–10.2 ·
Run:ai 2.24 ↔ operator 25.3–25.10, 2.25/2.26 ↔ 25.10–26.3. Operator yaşam döngüsü: 26.7 destekli, 26.3 deprecated, 25.10 ve öncesi
destek sonu (NVIDIA *Platform Support*, 2026-10-24); yükseltme yalnız aynı major içinde ya da **bir sonraki** major'a.

## Önce sor (tek mesaj, numaralı — oturumda/kurumsal bilgide cevabı varsa sorma)

1. **Küme** ve GPU node'ları.
2. **İş:** ilk kurulum mu, yükseltme mi (hangi sürümden hangisine), yalnız containerd ayarı mı, yalnız doğrulama mı (§5).
3. **Sürücü nerede:** host'ta kurulu mu, operator mü kuracak (§1 — `driver.enabled` buna göre).
4. **Kapalı ağ:** imajlar hangi kayıt deposunda (§4; `kurum-registry`).
5. **Zamanlama:** containerd ayarı RKE2'yi yeniden başlatır — bakım penceresi ve node sırası onayı.

Sorma: kurulu operator sürümü, ClusterPolicy durumu, RKE2 sürümü — §0 okur; hedef sürüm uyumu `surum-uyum`.

**GPU sunucusu kümeye girmeden ve şablon atıldıktan sonra, RKE2 yeniden başlamadan ÖNCE** — tek ölçüm (okuma; pause satırı, varsayılan runtime + ikili,
sürücü, GPU sayısı, FM; parola basmaz):
`python3 /root/ai/opencode/knowledge/skills/approved/rke2-gpu-kurulum/gpu-hazir.py komut <grup|a,b,> <hosts.ini>` → bastığı ansible komutunu çalıştır →
`… gpu-hazir.py tablo isler/cikti/filo/gpu-hazir 8`. ⛔ varsa restart/kümeye ekleme yok; önce o satır giderilir (§6, §7).

## 1. Sürücü nerede olacak?

| Seçenek | Değer | Ne zaman |
|---|---|---|
| Host'a kurulu sürücü (`rhel-gpu-surucu`) | `driver.enabled=false` | Sürücü RPM ile host'ta; sürüm kurum kontrolünde. `false` verilmezse sürücü pod'u önceden kurulu sürücüyü görüp kendini kapatır (NVIDIA) |
| Host'ta sürücü + container toolkit | `driver.enabled=false`, `toolkit.enabled=false` | Varsayılan runtime `nvidia` olmalı (NVIDIA; DGX OS örneği) |
| Operator sürücü konteyneri | `driver.enabled=true` (varsayılan) | Kapalı ağda sürücü konteyneri OS paketi indirir (kernel-headers/devel/core, gcc) → yerel paket deposu + `driver.repoConfig.configMapName` (NVIDIA *Air-Gapped*); RHEL 9 konteynerleri yalnız x86 |

Kurum hedefi `[SAHA]` — mevcut durumu §0 + `rke2-gpu` §2 "Sürücü kimde" satırından oku, karar Alp'in.

## 2. HelmChart manifesti (RKE2 belgesi — `kube-system`'e uygulanır, RKE2'nin helm denetleyicisi kurar)

Ortak: `toolkit.env CONTAINERD_SOCKET=/run/k3s/containerd/containerd.sock` (RKE2'nin containerd soketi; NVIDIA varsayılanı
`/run/containerd/containerd.sock`). Sürüme göre fark:

| Operator | Fark (RKE2 belgesi) |
|---|---|
| v25.3.x | ek `ACCEPT_NVIDIA_VISIBLE_DEVICES_ENVVAR_WHEN_UNPRIVILEGED=false`, `ACCEPT_NVIDIA_VISIBLE_DEVICES_AS_VOLUME_MOUNTS=true`, device plugin `DEVICE_LIST_STRATEGY=volume-mounts` (GPU yalıtımı); pod'larda `runtimeClassName: nvidia` |
| v25.10.x | **CDI** — ek env ve `runtimeClassName` gerekmez; **containerd 2.0** ister |
| v26.3.x | Sürücü/kütüphaneyi işletim sistemi üreticisinin sürücü imajıyla da yönetebilir (`driver.repository`, `usePrecompiled`) |
| v26.3.x + NRI | `cdi.nriPluginEnabled: true` — NVIDIA **deneysel** sayar; containerd 2.1 (RKE2 v1.31.13/v1.32.9/v1.33.5/v1.34.1 +rke2r1 ve sonrası) |

Şablon (v25.10+; v25.3'te yukarıdaki env satırlarını ekle):
```yaml
apiVersion: helm.cattle.io/v1
kind: HelmChart
metadata: {name: gpu-operator, namespace: kube-system}
spec:
  repo: https://helm.ngc.nvidia.com/nvidia      # kapalı ağ: kurum aynası / chart: dosyası [SAHA]
  chart: gpu-operator
  version: <v>                                   # uyum.py ile seçildi
  targetNamespace: gpu-operator
  createNamespace: true
  valuesContent: |-
    driver:
      enabled: false                             # host sürücüsü varsa
    toolkit:
      env:
      - name: CONTAINERD_SOCKET
        value: /run/k3s/containerd/containerd.sock
```
⚠️ **"The NVIDIA operator restarts containerd with a hangup call which restarts RKE2"** (RKE2 belgesi) — toolkit DaemonSet'i her GPU
node'unda containerd'yi yeniden yükler; o node'daki RKE2 ajanı yeniden başlar. Canlı GPU node'unda (kurum Qwen) **bakım penceresi**.

## 3. containerd ayarı (`config.toml`) — elle düzenleme yok

- RKE2 ayarı her açılışta **üretir**: `/var/lib/rancher/rke2/agent/etc/containerd/config.toml` — doğrudan düzenleme kalıcı değil (genel; RKE2 yeniden yazar).
- Özelleştirme şablonla: containerd **2.0** (RKE2 v1.31.6/v1.32.2 Şubat 2025 sürümlerinden itibaren) → `config-v3.toml.tmpl`; containerd 1.7 →
  `config.toml.tmpl`. 2.0, v3 şablonu yoksa eski `config.toml.tmpl`'i de işler (RKE2 belgesi).
- **Tam kopya yapma**, temel şablonu genişlet: ilk satır `{{ template "base" . }}`, altına yalnız ek blok (RKE2 belgesi: "do NOT simply copy a
  prerendered config.toml into the template"). Örnek (RKE2 belgesindeki biçim):
  ```
  {{ template "base" . }}
  [plugins.'io.containerd.cri.v1.runtime'.containerd.runtimes.'custom']
    runtime_type = "io.containerd.runc.v2"
  [plugins.'io.containerd.cri.v1.runtime'.containerd.runtimes.'custom'.options]
    BinaryName = "/usr/bin/custom-container-runtime"
    SystemdCgroup = true
  ```
- NVIDIA runtime'ı **şablon gerekmeden** gelir: RKE2 her açılışta `/usr/local/nvidia/toolkit`'e kendisi bakar, ikili varsa `nvidia` ve
  `nvidia-cdi` runtime'larını `config.toml`'a yazar (k3s `config_linux.go` `runtimesPath`; v1.31.6, v1.32.2, v1.33.5 okundu 2026-12-24). Bu yüzden toolkit geldikten
  sonra bir kez RKE2 restart gerekir. Başka dizindeki ikili için
  `/etc/default/rke2-agent` (ya da `/etc/sysconfig/…`) içinde `PATH=` (RKE2 belgesi; "PATH değişikliğinde root servise güvenilmeyen ikili
  sokma" uyarısı). GPU Operator toolkit'i ikiliyi `/usr/local/nvidia/toolkit/nvidia-container-runtime`'a koyar.
- Doğrula (NRI kullanılmıyorsa): `grep nvidia /var/lib/rancher/rke2/agent/etc/containerd/config.toml`.

## 4. Kapalı ağ

İmajlar kurum registry'sine (RKE2 `registries.yaml` aynası) · sürücü konteyneri kullanılıyorsa yerel paket deposu + `repo-config`
ConfigMap'i (`driver.repoConfig.configMapName`), HTTPS iç repo öz-imzalıysa `cert-config` (`driver.certConfig.name`) · önderlenmiş sürücü
konteyneri paket indirmeyi kaldırır ama yalnız destek tablosundaki OS/çekirdek için (NVIDIA *Air-Gapped*, *Precompiled*). Chart:
`helm pull https://helm.ngc.nvidia.com/nvidia/charts/gpu-operator-<v>.tgz` (internetli makinede).

## 5. Doğrulama (okuma; RKE2 belgesinin sırası)

```bash
kubectl get node <gpu-node> -o jsonpath='{.metadata.labels}' | tr ',' '\n' | grep nvidia.com | head
kubectl get node <gpu-node> -o jsonpath='{.status.allocatable}'; echo          # "nvidia.com/gpu": <adet>
kubectl get clusterpolicies.nvidia.com -o jsonpath='{.items[*].status.state}'; echo   # ready
```
Örnek iş yükü (değişiklik — pod oluşturur): belgede `nvcr.io/nvidia/k8s/cuda-sample:nbody`, `limits nvidia.com/gpu: 1`, v25.3'te
`runtimeClassName: nvidia`. Canlı GPU node'unda boş GPU yoksa çalıştırma; Run:ai varsa GPU'yu Run:ai zamanlayıcısı paylaştırır (`rke2-runai`).

## 6. Sorun: GPU node'unda hiçbir pod açılmıyor — `nvidia-container-runtime: no such file or directory` (saha 2026-11-13, G125)

**Belirti (saha):** bir GPU node'unda Antrea (`antrea-agent` Init `install-cni`), `kube-proxy` ve GPU Operator pod'larının **hepsi** Init /
ContainerCreating'de kalıyor; olay `FailedCreatePodSandBox … failed to create shim task: OCI runtime create failed … fork/exec
/usr/local/nvidia/toolkit/nvidia-container-runtime: no such file or directory`. GPU Operator pod'ları `driver-validation` /
`toolkit-validation` bekliyor.

**Sebep:** containerd'nin **varsayılan** runtime'ı `nvidia`, ama ikiliyi diske koyacak toolkit DaemonSet'i o node'da henüz çalışmamış.
`runtimeClassName` vermeyen her pod sandbox'ı varsayılan runtime ile açılır (genel, containerd) → CNI açılamaz, toolkit pod'u da açılamaz →
**kısır döngü**; kimse ikiliyi koyamaz. Sahada: şablona `nvidia` varsayılanı node ayağa kalkmadan (toolkit gelmeden) yazılmıştı (Alp).

**Teşhis (okuma):**
```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<node> | grep -v -e Running -e Completed
kubectl get events -A --field-selector reason=FailedCreatePodSandBox -o wide | grep <node> | tail -5
ssh root@<node> 'cd /var/lib/rancher/rke2/agent/etc/containerd && ls -la && grep -n -e default_runtime_name -e BinaryName -e "^imports" config.toml *.tmpl 2>/dev/null; ls -la /usr/local/nvidia/toolkit/ 2>&1 | head -5'
```
| Gözlem | Anlamı |
|---|---|
| `default_runtime_name = "nvidia"` + ikili **yok** | bu sorun — aşağıdaki çözüm |
| varsayılan `nvidia` + ikili **var**, hata sürüyor | başka sebep: toolkit/validator logları (§5, `rke2-gpu` GPU Operator tablosu) |
| varsayılan runc/yok + ikili yok | normal ilk kurulum aşaması: CNI Ready olunca toolkit DaemonSet ikiliyi koyar |
| `default_runtime_name` yalnız `config.toml`'da, şablonda yok | ayarı toolkit yazmış olabilir (tahmin) — operator `toolkit.env` değerlerine bak (`CONTAINERD_SET_AS_DEFAULT`) |

| Node'da **GPU'suz pod'lar da** düşüyor (node-exporter, ingress, kube-proxy, defender …) | sorun GPU/operator değil, node'da konteyner başlatma (containerd/runtime) — operator'ı kurcalama, önce aşağıdaki "neden başlamıyor" |
| `nvidia-operator-validator`'da yalnız `cuda-validation plugin-validation` eksik | sıra driver → toolkit → cuda → plugin; ilk ikisi **geçmiş**, sürücü ve toolkit görülüyor (operator v25.3.4 manifesti) |

**Neden başlamıyor (okuma; 1. master):** pod adı + son çıkış nedeni + mesaj — tek ekranda ortak hata görünür:
```bash
kubectl get pods -A --field-selector spec.nodeName=<node> -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{range .status.containerStatuses[*]}{.state.waiting.reason}{" | "}{.lastState.terminated.reason}{" "}{.lastState.terminated.exitCode}{" "}{.lastState.terminated.message}{" "}{end}{"\n"}{end}' | cut -c1-300
```

Operator sürümünü pod imajından oku (`gpu-operator-validator:<v>`); tahmin etme.

**Kalıcı çözüm — değişiklik (CN + onay, node başına; RKE2 ajanı yeniden başlar, node'daki pod'lar yeniden kurulur):**
1. Şablonu yedekle — **aynı dizinde `.tmpl` adıyla bırakma**: `cp -p <şablon> /root/<şablon>.yedek-<tarih>`.
2. Şablondan varsayılanı nvidia yapan satır(lar)ı çıkar. Şablonun başka işi yoksa şablonu kaldır; varsa yalnız `{{ template "base" . }}` +
   gereken ek blok kalsın (§3). Elle `config.toml` düzenleme — RKE2 yeniden yazar.
3. `systemctl restart rke2-agent` (server node'u ise `rke2-server`) — playbook ile, bir node'da önce (`ansible` §1c).
4. Doğrula: `grep -n default_runtime_name config.toml` → nvidia değil · `antrea-agent` Running, node Ready · ardından toolkit pod'u Running,
   `ls /usr/local/nvidia/toolkit/nvidia-container-runtime` var · `grep nvidia config.toml` (RKE2 belgesi doğrulaması) · `clusterpolicy` ready.

Varsayılanı nvidia yapmak gerekmez: operator ≥ 25.10 CDI ile çalışır (NVIDIA: CDI açıkken "The Operator will no longer configure the nvidia
runtime class as the default runtime handler"); 25.3'te GPU pod'u `runtimeClassName: nvidia` ile çalışır (§2). İstisna: host'ta sürücü +
toolkit önceden kurulu ve `toolkit.enabled=false` (§1) — orada ikili zaten diskte.

**Varsayılan gerçekten `nvidia` olacaksa** (25.3, CDI kapalı ve pod'larda `runtimeClassName` yok) tam kopya şablon yerine RKE2'nin kendi
ayarı: `/etc/rancher/rke2/config.yaml` → `default-runtime: nvidia` (RKE2 agent başvurusu). İkili yoksa RKE2 açılmaz ("default runtime nvidia was
not found", k3s kaynağı) → **yalnız toolkit diskteyken** yazılır. Toolkit'in kendi varsayılanı da `CONTAINERD_SET_AS_DEFAULT=true`'dur
(NVIDIA 25.3 belgesi); 25.10+'da CDI açıkken operator bunu `false` yapar (operator kaynağı v25.10.1).

**Hazır (render edilmiş) `config.toml.tmpl` kopyalamanın bedeli:** sabit metindir — pause imajı, SELinux, registry ayarı o günkü haliyle donar, RKE2
yükseltmesi yeni ayarları ekleyemez. **Silmeden önce:** şablon registry adresi/parolası da
taşıyabilir (saha 2026-12-24) — kaldırılacaksa bunlar önce `/etc/rancher/rke2/registries.yaml`'da olmalı; RKE2 `config.toml`'a kendisi yazar
(k3s `templates.go` `registry.configs.*.auth`; RKE2 *Private Registry*). Başka kümenin şablonunu taşıma: registry ve pause adresi o kümenindir. Tanıma: dosyada `{{` yoktur (`grep -c '{{' config.toml.tmpl` → 0).

**Geçici çıkış (sahada yapıldı, 2026-11-13):** aynı operator sürümündeki sağlıklı bir GPU node'undan `/usr/local/nvidia/toolkit` dizinini
arşivleyip bu node'da `/` altına açmak → ikili yerinde olur, sandbox açılır, döngü kırılır (kubelet sandbox'ı kendisi yeniden dener — genel;
takılı kalan pod silinirse yeniden kurulur, silmek değişiklik). Koşullar: arşivdeki sürüm toolkit imaj etiketiyle aynı (ör. `libnvidia-container.so.1.17.8`
↔ `container-toolkit:v1.17.8`), kaynak node'la sürücü yerleşimi aynı (host sürücüsü / sürücü konteyneri). **Kalıcı değil:** şablon hâlâ
varsayılanı nvidia yapıyorsa dizin silinince ya da yeni node'da aynı kilit tekrar olur → kalıcı çözümü de uygula.

**Sıra kuralı (önleme):** yeni GPU node'u kümeye **nvidia'sız** katılır (şablon yok ya da yalnız base) → CNI Ready → GPU Operator toolkit
ikiliyi koyar → containerd ayarı ancak bundan sonra, gerekiyorsa değişir; değiştirmeden önce `ls /usr/local/nvidia/toolkit/nvidia-container-runtime`
ile ikilinin varlığını kanıtla. Aynı kural `rke2-node-ekle` (GPU worker) için de geçerli.

## 7. Sorun: `failed to get sandbox image "registry.k8s.io/pause:…"` — kapalı ağ (saha 2026-12-24)

**Belirti:** `kube-proxy` ContainerCreating, `FailedCreatePodSandBox … dial tcp …:443: i/o timeout`; node'da GPU'lu GPU'suz pod'lar düşer.
**Sebep:** `config.toml`'da `pinned_images` → `sandbox` satırı yok → containerd kendi varsayılanına gider (2.0/2.1: `pause:3.10`, 2.2:
`pause:3.10.1` — containerd kaynağı). RKE2 bu satırı normalde kendisi yazar; hazır şablon bu satırı taşımıyorsa kaybolur.

**Acil (değişiklik, node başına; restart yok)** — hatadaki **sürümün aynısı** (3.10 ≠ 3.10.1):
```bash
C="/var/lib/rancher/rke2/bin/ctr -a /run/k3s/containerd/containerd.sock -n k8s.io"
$C images import /root/pause-<sürüm>.tar && $C images ls -q | grep pause     # hatadaki ad aynen görünmeli; değilse: $C images tag <çıkan> <beklenen>
mkdir -p /var/lib/rancher/rke2/agent/images && cp /root/pause-<sürüm>.tar /var/lib/rancher/rke2/agent/images/   # her RKE2 açılışında yeniden yüklenir
```
**Tar yoksa:** node'da RKE2'nin kendi pause'u çoğu zaman zaten vardır (`$C images ls -q | grep mirrored-pause`; saha 2026-12-24) → beklenen adla
etiketle: `$C images tag <kurum registry>/rancher/mirrored-pause:<v> registry.k8s.io/pause:<hatadaki sürüm>` (sahada henüz denenmedi).

**Sahada çözen (Alp, 2026-12-24):** kurumun `config.toml.tmpl` dosyası atıldı + pause import edildi → node düzeldi.

**Kalıcı:** şablonda `[plugins.'io.containerd.cri.v1.images'.pinned_images]` altında `sandbox = "<kurum registry>/rancher/mirrored-pause:<v>"`
(`<v>` = o node'daki `mirrored-pause` sürümü; başka kümenin şablonundan alma. `version = 3`; tablo zaten varsa ikinci kez yazma) ya da `{{ template "base" . }}` kullanan şablonda RKE2 kendisi yazar (`pause-image` ile değişir).
**Firewall izni çözüm değil:** registry.k8s.io uçları ve IP'leri haber verilmeden değişir; proje IP/alan adı izni yerine **aynalamayı** önerir
(github.com/kubernetes/registry.k8s.io README). Aynada imaj yoksa containerd en son gerçek adrese gider, hata yalnız onu gösterir (RKE2 *Private Registry*).

## Yapmayacakların

- `config.toml`'u elle düzenleme; prerendered dosyayı şablona kopyalama.
- İkili (`/usr/local/nvidia/toolkit/nvidia-container-runtime`) diskte yokken varsayılan runtime'ı `nvidia` yapma (§6 — tüm node kilitlenir).
- Operator'ü iki yoldan (HelmChart + `helm install`) kurma — mevcut kurulum yöntemini §0'dan oku, aynısıyla yükselt.
- Major atlama (25.3 → 26.3 gibi): NVIDIA yalnız aynı major ya da bir sonraki major'a yükseltmeyi destekler.
