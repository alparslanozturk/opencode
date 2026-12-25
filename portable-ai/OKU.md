# portable-ai — modeli sunucunun CPU'sunda çalıştırma

Qwen4-35B-A3B modelini **yalnız CPU'da** çalıştırır. GPU'ya dokunmaz, paket kurmaz, dışarıya port açmaz.
Her şey bu klasördedir; klasörü silince geride bir şey kalmaz.

> Üretimde ya da Kubernetes kümesindeki bir sunucuda çalıştırmadan önce sunucunun sorumlusundan onay alın.

## 1. Modeli GitHub'dan indirin (GitHub'a çıkabilen makinede)

```bash
cd ~/ai/opencode && git pull
cd portable-ai && bash ai.sh indir
```

35,2 GB iner (18 parça), 40 GB boş yer ister. Yarıda kesilirse aynı komut kaldığı yerden sürer; her parça ve bütün dosya doğrulanır.

**Tarayıcıyla indirecekseniz:** https://github.com/alparslanozturk/opencode/releases/tag/model-qwen4-35b-a3b-q4km adresindeki
`.parca` dosyalarını `portable-ai/model/` içine koyun, sonra yine `bash ai.sh indir` deyin. İnmiş parçaları kullanır, birleştirir.

## 2. Klasörü sunucuya kopyalayın

```bash
scp -r ~/ai/opencode/portable-ai root@<sunucu>:/models/
```

## 3. Sunucuda çalıştırın

```bash
cd /models/portable-ai
bash ai.sh baslat      # HAZIR yazana kadar bekler
bash ai.sh hiz         # kaç token/sn
bash ai.sh sohbet      # terminalde konuşma — port ya da tünel gerekmez
bash ai.sh durdur      # işiniz bitince
```

## 4. İsterseniz SSH tüneliyle tarayıcıdan

Model yalnız sunucunun kendi içini (`127.0.0.1:18080`) dinler. Kendi makinenizde:

```bash
ssh -N -L 18080:127.0.0.1:18080 root@<sunucu>
```

Pencere açık kalsın, tarayıcıda `http://127.0.0.1:18080` açın. MobaXterm'de aynısı: **Tunneling → New SSH tunnel → Local port forwarding**
(yerel port 18080, uzak sunucu `127.0.0.1`, uzak port 18080, SSH sunucusu `<sunucu>`).

Tünel açılmazsa sunucuda ya da PSM'de port yönlendirme kapalıdır; bu bir güvenlik kuralıdır, zorlamayın — `bash ai.sh sohbet` yeter.

## Sunucuyu nasıl korur

| Kaynak | Sınır |
|---|---|
| CPU | tek işlemcide 32 çekirdek (Kubernetes varsa 16), en düşük öncelik |
| Bellek | en çok 64 GB; aşarsa yalnız bu program kapanır |
| Ağ | yalnız 127.0.0.1; internete çıkmaz |
| Açılış | sunucu yeniden başlayınca kendiliğinden açılmaz |

Kubernetes bu programı **görmez**, çekirdekleri boş sanır. Küme yoğunken `bash ai.sh durdur`.

## Ayar

```bash
CEKIRDEK=16 bash ai.sh baslat      # daha az çekirdek
PORT=18090 bash ai.sh baslat       # başka port (öteki komutlarda da aynı PORT yazılır)
DUSUNME=off bash ai.sh baslat      # düşünmeden, daha çabuk cevap (low · high · xhigh)
```

Ayarı değiştirmek için önce `durdur`, sonra `baslat`.

## Sorun olursa

| Gördüğünüz | Yapılacak |
|---|---|
| `Permission denied` / program açılmadı | Klasör `noexec` bölümde olabilir: `findmnt -T .` · SEP engellemiş olabilir: SEP kaydına bakın |
| `portu dolu` | `PORT=18090 bash ai.sh baslat` |
| `açılırken kapandı` | Üstteki satırların fotoğrafını gönderin |

Program: llama.cpp b13712 (MIT), RHEL 9 için derlendi. Model: Apache 2.0, `unsloth/Qwen4-35B-A3B-GGUF` UD-Q4_K_M.
