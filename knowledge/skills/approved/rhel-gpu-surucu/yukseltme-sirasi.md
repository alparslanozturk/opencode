# GPU sunucusunda yükseltme — sıra, sürümler, kime ne söylenir

> Alp, 2026-12-26: "OS upgrade'i, driver upgrade'i yaparken kime söyleyeceğiz, CUDA en az hangi sürüm, hangisi önce?" Sürümler NVIDIA belgelerinden okundu
> (2026-12-26; kaynaklar sonda). Sahada bu sırayla uçtan uca **denenmedi**. Küme uyumu her seferinde `surum-uyum/uyum.py` ile ölçülür.

İnsana/ekibe verilecek hali: `/root/ai/opencode/knowledge/belgeler/gpu-yukseltme.md` + PDF — sürüm değişince ikisi birlikte güncellenir.

## 1. Akılda kalacak kural

**Sürücü önce yükselir, CUDA sonra.** Yeni sürücü eski CUDA'yı çalıştırır; eski sürücü yeni ana sürüm CUDA'yı çalıştırmaz. Bu yüzden OS ve sürücü
yükseltmesinde uygulamacının imajını değiştirmesi gerekmez; imajdaki CUDA'yı yükseltmek için önce sürücünün yeterli olması gerekir.

CUDA sunucuya kurulmaz: konteyner imajının içindedir. Sunucuda yalnız sürücü olur ("you do not need to install the CUDA Toolkit on the host system").

## 2. CUDA en az kaç olmalı? (uygulama / DevOps ekibine verilecek bilgi)

| GPU | İmajdaki CUDA en az | Neden |
|---|---|---|
| **H200** | **11.8** | Hopper desteği 11.8'de geldi |
| **B300** | **12.9** (öneri) | B300 = compute capability 10.3; derleyici hedefi `sm_103` 12.9'da geldi. 12.8'in `sm_100` kodu da 10.x ailesinde çalışır, ama kütüphane desteği uygulamada denenmeli |

| Sunucudaki sürücü | İmajda çalışan CUDA | Not |
|---|---|---|
| **580** (bizde) | 11.x · 12.x · **13.x** | 13.1 ve üstü sınırlı özellikle çalışır; yeni özellik isteyen ya da PTX'ten derleyen uygulama yeni sürücü ister. En rahat eşleşme **13.0** |
| 595 | 13.2'ye kadar tam | üretim dalı, desteği Mart 2027'de biter |
| 620 | 13.5'e kadar tam | uzun destekli dal (Eylül 2029) |

580 de uzun destekli daldır (Haziran 2028) → acele dal değiştirme sebebi yok; aynı dalda yama yükseltmek yeter.
PyTorch, vLLM gibi hazır imajlarda bakılacak sayı imajın CUDA'sıdır: `python -c "import torch; print(torch.version.cuda, torch.cuda.get_arch_list())"` (genel).

## 3. RHEL sürümü ↔ sürücü (B300 için NVIDIA'nın listesi)

| Sürücü | HGX B300 için yazılı RHEL 9 | Genel liste (H200) |
|---|---|---|
| 580.82.07 – 580.159.04 | **9.6** | 9.6'ya kadar |
| 580.167.08 | 9.6 | 9.8'e kadar |
| **580.173.02 – 580.196.07** | **9.8** | 9.8'e kadar |
| 580.196.11 | 9.9 | 9.9'a kadar |

Liste dışı = NVIDIA doğrulamamış; "çalışmaz" kanıtı değil.
⚠️ **RHEL 9.9 2026-11-11'de çıktı.** Sürüm kilidi yoksa ve Satellite içeriği güncelse `dnf update` sunucuyu 9.9'a götürür; 580.82.07 ile bu listenin dışıdır.
Güncellemeden önce ölç: `subscription-manager release --show; cat /etc/redhat-release; dnf -q list --available kernel redhat-release | tail -4`.

## 4. Hangi hedef?

| | Hedef A — küçük adım | Hedef B — RHEL 9.8 |
|---|---|---|
| RHEL | 9.6 (daha eskiyse 9.6'ya çık; kilit: `subscription-manager release --set=9.6`; 9.6 yamaları uzatılmış destek aboneliği ister) | 9.8 (kilit 9.8) |
| Sürücü + Fabric Manager + persistenced | 580.82.07 kalır | **580.178.04** (hepsi aynı sürüm) |
| GPU Operator | B300 için **25.10** ve üstü (25.3 listesinde B300 yok) | **26.3.3** (RHEL 9.8 listede, önerdiği sürücü 580.178.04) |
| Run:ai | 2.24 → Operator 25.3–25.10 | **2.25** (Operator 26.3 + RKE2 1.33; 2.26 RKE2 1.34 ister) |
| RKE2 | 1.33 → Operator 25.10 (1.30–1.35) | 1.33 → Operator 26.3 (1.32–1.36) |
| Uygulama imajı | değişmez | değişmez |

**Öneri: önce A.** B'yi tek bir test sunucusunda dene, sonra yay. RHEL 9.9 için bekle: elimizdeki Operator verisinde (2026-10-24) 9.9 yok.

## 5. Sıra — kim, ne zaman

| # | Kim | İş |
|---|---|---|
| 1 | Biz | Ölç: RHEL, çekirdek, sürücü, sürücü `.run` mı paket mi (`rhel-guncelleme` 1c), `uyum.py` |
| 2 | Biz → DevOps / uygulama | §6'daki mesaj. Cevap gelmeden pencere alınmaz |
| 3 | DevOps / uygulama | İmajdaki CUDA'yı bildirir; en azın altındaysa **şimdi** yükseltir (580 sürücü 13.x'i zaten çalıştırır) |
| 4 | Küme sahibi | Run:ai ve GPU Operator yeni RHEL/sürücüyü listelemiyorsa **önce onlar** yükselir (kendi sırası: `rke2-gpu-kurulum`, `rke2-runai`) |
| 5 | Satellite sorumlusu | Hedef RHEL içeriği + aynı çekirdeğin `kernel-devel`'i yayınlanır; yeni sürücü dosyaları hazırlanır |
| 6 | Küme sahibi | **Tek** sunucu boşaltılır (cordon + drain) |
| 7 | Biz | OS güncellemesi, NVIDIA paketleri hariç → reboot |
| 8 | Biz | Sürücü (`.run` ise yeni çekirdeğe yeniden) + Fabric Manager + `libnvidia-nscq`/`libnvsdm` + persistence, **hepsi aynı sürüm** → reboot (`run-kurulum.md`) |
| 9 | Biz | Doğrula: GPU sayısı, açık modül, Fabric "Completed/Success", persistence, `/models`, `mdmonitor` |
| 10 | Küme sahibi | Uncordon; `rke2-gpu` denetimi |
| 11 | DevOps / uygulama | Aynı imajla kendi testini yapar, onay verir → sıradaki sunucu |
| 12 | DevOps / uygulama | İsterse **en son** imajdaki CUDA'yı yükseltir |

OS önce, sürücü sonra — çünkü sürücü modülü yeni çekirdeğe derlenir. Ters yapılırsa iş iki kez yapılır. Yalnız sürücü yükseltilecekse 7. adım atlanır.
**Geri dönüş:** önceki sürümün `.run` ve rpm dosyaları `/models/nvidia/`'da saklanır; eski çekirdek açılış menüsünde kalır (`installonly_limit`). Eski çekirdeğe
dönülürse sürücü o çekirdeğe yeniden kurulur (tahmin: `.run` modülü tek çekirdek içindir).

## 6. DevOps / uygulama ekibine mesaj (kopyala, doldur)

> GPU sunucularında işletim sistemi ve sürücü güncellemesi planlıyoruz. Tarih: `<tarih/saat>`, sunucular: `<liste>`, sırayla tek tek.
> Sürücü `580` dalında kalıyor; CUDA 11.x, 12.x ve 13.x imajları çalışmaya devam eder, imaj değiştirmeniz gerekmez.
> Sizden istediklerimiz:
> 1. Her uygulamanın imajındaki CUDA sürümü nedir? En az: H200 için **11.8**, B300 için **12.9**.
> 2. CUDA 13.1 ve üstünün yeni özelliklerini kullanan ya da daha yeni sürücü isteyen uygulama var mı?
> 3. Uygulama tek sunucu kapalıyken çalışmaya devam eder mi? Etmiyorsa kesinti saati.
> 4. Güncellemeden sonra çalıştıracağınız test ve onay verecek kişi.

Önce haber verilecekler: uygulama sahibi, DevOps, küme (Run:ai / GPU Operator) sorumlusu, Satellite sorumlusu, değişiklik kaydı.

## 7. Sürücü nereden: `.run` mı, Satellite paketi mi?

| | `.run` (şu anki) | Satellite'taki NVIDIA (CUDA) deposu |
|---|---|---|
| Çekirdek güncellenince | GPU'lar görünmez, elle yeniden kurulur | DKMS modülü yeni çekirdeğe kendisi derler (`kernel-devel` depoda olmalı) |
| Sürüm birliği | Elle takip | Aynı depodan, aynı sürüm |
| Gereken | tar, gcc, make, kernel-devel | `kmod-nvidia-open-dkms` + `nvidia-driver-cuda` + **`dkms` (EPEL; NVIDIA deposunda yok)** |
| B300 | Çalışıyor (saha) | Bizde sürücü bu yolla **denenmedi**; 580.82.07 ve 580.178.04 paketleri depoda var |

- Depodaki hazır derlenmiş `kmod-nvidia-<sürüm>-<çekirdek>` paketleri açık modül değildir (açık olan yalnız `…-open-dkms`) → **B300'de kullanılmaz**.
- İki yol karışmaz: pakete geçerken önce `.run --uninstall` + reboot. Persistence, Fabric Manager, `nscq` gibi yardımcı paketler `.run` sürücüsüyle birlikte
  depodan kurulabilir (saha: persistence böyle çözüldü), şart: aynı sürüm.
- **Öneri:** bugünkü sunucularda `.run` kalsın; pakete geçişi Hedef B'de tek test sunucusunda dene. Sürüm kilidi: `dnf module enable nvidia-driver:580-open`.

## Kaynaklar

- CUDA ↔ sürücü: docs.nvidia.com/cuda/cuda-toolkit-release-notes (Tablo 2–3) · docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html
- Dal ömrü: docs.nvidia.com/datacenter/tesla/drivers/supported-drivers-and-cuda-toolkit-versions.html (2026-11-04)
- RHEL ↔ sürücü: docs.nvidia.com/datacenter/tesla/tesla-release-notes-580-…/ (14 sürüm notu tek tek okundu)
- H200 → 11.8, B300 → 12.9: CUDA 11.8.0 ve 12.9.0 sürüm notları · developer.nvidia.com/cuda-gpus (B300 = 10.3) · NVIDIA blog "CUDA 12.9 family-specific architecture"
- Host'a CUDA gerekmez: github.com/NVIDIA/nvidia-container-toolkit README
- Depo içeriği: developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64 (repodata okundu) · Operator / Run:ai: `surum-uyum/veri/surumler.txt`
- RHEL 9.9 tarihi: endoflife.date/api/rhel.json
