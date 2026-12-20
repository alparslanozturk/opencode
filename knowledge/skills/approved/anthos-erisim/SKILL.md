---
name: anthos-erisim
description: Anthos (GKE on-prem) kümeleriyle ilgili soru ve incelemelerde kullan — erişim yolu (jumpbox → admin workstation → admin/user cluster kubeconfig) ve kubectl ile salt-okunur teşhis. "anthos", "gke", "admin cluster", "user cluster", "admin workstation", "anthosjb", "jumpbox" isteklerinde tetiklenir. Rancher/RKE2 kümeleri için `k8s-sorun` ve `rke2-denetim`.
---

## Ortam (Alp, 2026-10-16)

- Anthos kümeleri **GKE** (on-prem); Rancher arayüzünde de görünürler.
- Erişim zinciri: **jumpbox → ssh ile admin workstation** → orada admin ve user cluster yapılandırmaları ve
  kubeconfig dosyaları.
  - Jumpbox ortam başına ayrıdır: prod · alt ortamlar · DRC (Ankara). Adları envanterden / kurumsal bilgiden gelir — burada yazılmaz, bilinmiyorsa sor.
- **Şimdilik ajan bu zinciri atlayamaz** (jumpbox üzerinden çoklu ssh yok) ve kubeconfig dosyaları verilmedi.
  Bu yüzden: Anthos kümesine kendin bağlanmaya çalışma, jumpbox'a ssh kurma, kubeconfig arama.

- **Rancher'dan kubeconfig (Alp, 2026-12-18):** Anthos kümeleri Rancher'a içe aktarılmış; prod kümesi Anthos **bare metal** (imajlar
  `anthos-baremetal-release`). Kullanıcı Rancher arayüzünden (*Copy KubeConfig to Clipboard* / *Download KubeConfig*) kubeconfig verebilir —
  istek Rancher üzerinden gider, yetki kullanıcının kendi Rancher yetkisidir.

## Rancher kubeconfig'i ile çalışma

- Dosyada kullanıcının **token'ı** var (Rancher varsayılanı 30 gün geçerli — `kubeconfig-default-token-ttl-minutes`). İşin dizinine
  `chmod 600` ile koy; README'ye, kurumsal bilgiye, repoya, ekrana içeriğini yazma. İş bitince dosyanın silinmesini kullanıcıya hatırlat.
- **Komutları sen çalıştır** (okuyan kubectl, `--kubeconfig <yol>`); kullanıcıdan her komutu Rancher Shell'e yapıştırıp çıktı getirmesini
  isteme — saha 2026-12-18: ajan kubeconfig'i kaydedip yine de "Shell'e yapıştır, çıktıyı getir" dedi, iş yavaşladı.
- Sıra: `command -v kubectl` (yoksa söyle) → `kubectl --kubeconfig <yol> config current-context` + `get nodes` (doğru küme mi; Rancher'a
  erişim yoksa hatayı göster, dolanma) → özet `kubectl --kubeconfig <yol> get nodes,pods,events,ds,leases -A -o json | python3
  /root/ai/opencode/knowledge/skills/approved/k8s-sorun/k8s-ozet.py -` → Pending/kaynak sorunu: `k8s-sorun` "Zamanlanamayan pod".

## Ne yapabilirsin

- Kullanıcı bir kubeconfig yolu verirse ya da komut çıktısını yapıştırırsa: yalnız **okuyan** kubectl komutları
  (`get`, `describe`, `logs --tail`, `events`, `top`) — her komutta `--kubeconfig <verilen-yol>` ve önce
  `kubectl config current-context` ile hangi kümede olduğunu doğrula (admin cluster mı user cluster mı — ikisini karıştırma).
- Genel Kubernetes teşhisi (pod durumları, CrashLoopBackOff, Pending, OOMKilled, events, yan etkili komut listesi):
  **`k8s-sorun`** becerisindeki "Salt-okunur teşhis", "Pod durumlarını okuma" ve "Yan etkili komutlar" bölümleri
  Anthos için de geçerlidir (Rancher'a özgü kısım hariç).
- Kullanıcı jumpbox/workstation'da komutu kendisi çalıştıracaksa: tam komutu ver, çıktıyı iste, sonra yorumla.

## Önce sor — bilinmeyenler (tahmin etme)

Tek mesajda, numaralı; oturumda cevabı varsa sorma:
1. **Hangi küme ve ortam:** admin cluster mı, user cluster mı; prod / alt ortam / DRC.
2. **Erişim:** kubeconfig yolu verilecek mi, yoksa komut çıktısı mı yapıştırılacak (ajan erişim zincirini kendi atlayamaz — "Ortam").
3. **Soru:** belirti (hangi pod/iş yükü, ne zamandan beri) mi, bilgi sorusu mu.

Admin workstation adları, kubeconfig dosya yolları, küme adları ve sürümleri, GKE on-prem sürümü: `[SAHA]`.
Anthos'un RKE2 sürüm matrisi (`surum-uyum`) ile ilgisi yoktur — o matrisi Anthos için kullanma.
