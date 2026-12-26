# GPU sunucularında yükseltme rehberi
İşletim sistemi, NVIDIA sürücüsü ve CUDA: sıra, sürümler, görevler · sürüm 1 · 2026-12-26

> [tamam] **Kural: sürücü önce, CUDA en son.** Yeni sürücü eski CUDA'yı çalıştırır, tersi olmaz. Bu yüzden OS ve sürücü yükseltilirken uygulama imajını değiştirmek gerekmez.
> [sorun] **RHEL 9.9 çıktı (2026-11-11).** Sürüm kilidi yoksa `dnf update` sunucuyu 9.9'a götürebilir; bugünkü sürücü 580.82.07 B300 için 9 serisinde yalnız 9.6 ile listelenmiş.
> [not] Sürümler NVIDIA belgelerinden 2026-12-26'da okundu. Bu sıra sahada uçtan uca henüz denenmedi; önce tek test sunucusu.

## 1. Sıra
```sekil akis
[vurgu] Haber ver, CUDA'yı sor | Run:ai / GPU Operator // gerekiyorsa | Sunucuyu boşalt // tek tek | OS güncelle // + reboot | Sürücü + FM // + reboot | Doğrula | [tamam] Uygulama testi | CUDA // istenirse
```

| Adım | Kim | İş |
|---|---|---|
| 1 | Sistem ekibi | Ölçer: RHEL, çekirdek, sürücü, sürücünün kurulum yolu. Uygulama ekibine bölüm 5'teki mesajı gönderir |
| 2 | DevOps / uygulama | İmajındaki CUDA sürümünü bildirir; en azın altındaysa şimdi yükseltir |
| 3 | Küme sorumlusu | GPU Operator ya da Run:ai yeni sürümleri desteklemiyorsa önce onları yükseltir |
| 4 | Satellite sorumlusu | Hedef RHEL içeriğini ve aynı çekirdeğin `kernel-devel` paketini yayınlar |
| 5 | Küme sorumlusu | **Tek** sunucuyu boşaltır (cordon + drain) |
| 6 | Sistem ekibi | OS güncellemesi, NVIDIA paketleri hariç; reboot |
| 7 | Sistem ekibi | Sürücü, Fabric Manager, persistence: **hepsi aynı sürüm**; reboot |
| 8 | Sistem ekibi | Doğrular (bölüm 6) |
| 9 | Küme sorumlusu | Sunucuyu kümeye geri alır |
| 10 | DevOps / uygulama | Aynı imajla test eder, onay verir; sıradaki sunucuya geçilir |
| 11 | DevOps / uygulama | İsterse en son CUDA'yı yükseltir |

OS sürücüden öncedir, çünkü sürücü yeni çekirdeğe göre derlenir. Ters yapılırsa sürücü iki kez kurulur.

## 2. CUDA en az kaç olmalı?
| GPU | İmajdaki CUDA en az | Neden |
|---|---|---|
| **H200** | **11.8** | Bu GPU ailesinin desteği 11.8 ile geldi |
| **B300** | **12.9** (öneri) | B300'e özel derleme hedefi 12.9 ile geldi |

| Sunucudaki sürücü | Çalışan CUDA | Desteğin sonu |
|---|---|---|
| **580** (bugünkü) | 11.x, 12.x, 13.x; en rahat 13.0 | Haziran 2028 |
| 595 | 13.2'ye kadar tam | Mart 2027 |
| 620 | 13.5'e kadar tam | Eylül 2029 |

580 ile CUDA 13.1 ve üstü çalışır, ama yeni özelliklerin bir kısmı daha yeni sürücü ister. CUDA sunucuya kurulmaz, konteyner imajının içindedir; sunucuda yalnız sürücü bulunur.

## 3. Hangi sürücü hangi RHEL ile?
| Sürücü | B300 için listelenen RHEL 9 | H200 (genel liste) |
|---|---|---|
| 580.82.07 – 580.159.04 | 9.6 | 9.6'ya kadar |
| 580.167.08 | 9.6 | 9.8'e kadar |
| 580.173.02 – 580.196.07 | 9.8 | 9.8'e kadar |
| 580.196.11 | 9.9 | 9.9'a kadar |

Listede olmamak "çalışmaz" demek değildir; NVIDIA o ikiliyi doğrulamamıştır.

## 4. Hedef sürümler
| | Hedef A: önce bu | Hedef B: sonra, tek test sunucusunda |
|---|---|---|
| RHEL | 9.6 | 9.8 |
| Sürücü, Fabric Manager, persistence | 580.82.07 | 580.178.04 |
| GPU Operator | 25.10 | 26.3.3 |
| Run:ai | 2.24 | 2.25 |
| RKE2 | 1.33 | 1.33 |
| Uygulama imajı | değişmez | değişmez |

İki hedef de NVIDIA uyum listelerine uyuyor. RHEL 9.9 için bekleyin: elimizdeki GPU Operator listesinde (2026-10-24) yok. RKE2 1.33'ün üretici desteği 2026-10-28'de bitti; ayrıca planlanmalı.
```
subscription-manager release --show        # kilit var mı
subscription-manager release --set=9.6     # Hedef A kilidi (değişiklik)
```
RHEL 9.6'da kalırken güvenlik yaması almak uzatılmış destek aboneliği ister.

## 5. DevOps / uygulama ekibine mesaj
GPU sunucularında işletim sistemi ve sürücü güncellemesi planlıyoruz. Tarih: ……… Sunucular: ……… Sırayla, tek tek yapılacak. Sürücü 580 dalında kalıyor; CUDA 11.x, 12.x ve 13.x imajları çalışmaya devam eder, imaj değiştirmeniz gerekmez. Sizden istediklerimiz:
- Her uygulamanın imajındaki CUDA sürümü nedir? En az: H200 için **11.8**, B300 için **12.9**.
- CUDA 13.1 ve üstünün yeni özelliklerini kullanan ya da daha yeni sürücü isteyen uygulama var mı?
- Uygulama, bir sunucu kapalıyken çalışmaya devam eder mi? Etmiyorsa uygun kesinti saati nedir?
- Güncellemeden sonra hangi testi çalıştıracaksınız, onayı kim verecek?

## 6. Doğrulama (reboot sonrası)
```
nvidia-smi -L
cat /proc/driver/nvidia/version
modinfo -F license nvidia
systemctl is-active nvidia-fabricmanager nvidia-persistenced mdmonitor
nvidia-smi -q -i 0 | grep -i -A2 fabric
findmnt /models
```
- GPU sayısı tam (8), sürüm beklenen, lisans `Dual MIT/GPL` (açık modül)
- Üç servis de `active`, Fabric `Completed` / `Success`, `/models` bağlı

Geri dönüş için önceki sürümün sürücü dosyaları saklanır. Eski çekirdeğe dönülürse sürücü o çekirdeğe yeniden kurulur.

## 7. Sürücü nereden kurulur?
| | `.run` dosyası (bugünkü) | Satellite'taki NVIDIA deposu |
|---|---|---|
| Çekirdek güncellenince | GPU'lar görünmez, sürücü elle yeniden kurulur | Sürücü yeni çekirdeğe kendisi derlenir |
| Gereken | tar, gcc, make, `kernel-devel` | `kernel-devel` ve EPEL'den `dkms` |
| B300'de durum | TAMAM — çalışıyor | ÖLÇÜLMEDİ — bizde denenmedi |

- **Öneri:** bugünkü sunucularda `.run` kalsın; pakete geçiş Hedef B'de denensin.
- İki yol karıştırılmaz: pakete geçmeden önce `.run` sürücüsü kaldırılır, sunucu yeniden başlatılır.
- B300 yalnız açık modülle çalışır: depoda `kmod-nvidia-open-dkms` seçilir.

## 8. Kaynaklar
- CUDA ve sürücü: NVIDIA CUDA Toolkit Release Notes, CUDA Compatibility · dal ömrü: NVIDIA Data Center Drivers (2026-11-04)
- RHEL ve sürücü: 580 dalının 14 sürüm notu · H200 / B300 desteği: CUDA 11.8 ve 12.9 sürüm notları, NVIDIA CUDA GPUs sayfası
- GPU Operator ve Run:ai: NVIDIA uyum tabloları (indirme 2026-10-24) · RHEL 9.9: endoflife.date · RKE2: suse.com/lifecycle
