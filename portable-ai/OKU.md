# portable-ai — modeli sunucunun CPU'sunda çalıştırma

Qwen4-35B-A3B modelini **yalnız CPU'da** çalıştırır. opencode'un kullanabileceği bir API sunar. GPU'ya dokunmaz, paket kurmaz.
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

## 3. Sunucuda başlatın

```bash
cd /models/portable-ai
bash ai.sh baslat      # HAZIR yazana kadar bekler
bash ai.sh hiz         # önce hızı görün: okuma ve yazma token/sn
bash ai.sh durdur      # işiniz bitince
```

## 4. opencode'u bağlayın

Model OpenAI uyumlu bir API sunar (`/v1`, araç çağrısı dahil). opencode'un çalıştığı makineden iki yolla erişilir:

**A) SSH tüneli — yeni port izni istemez.** Zaten açık olan 22'den geçer, trafik şifrelidir:

```bash
ssh -N -L 127.0.0.1:18080:127.0.0.1:18080 root@<sunucu>     # açık kalsın
```

**B) Port izniyle.** Güvenlik ekibinden kural isteyin: *kaynak = opencode makinesinin IP'si, hedef = sunucunun IP'si, TCP 18080, tek yön.* Sonra:

```bash
DINLE=<sunucunun IP'si> bash ai.sh baslat
```

Bu yolda anahtar zorunludur (betik üretir). Trafik şifresizdir (http); şifreli olması gerekiyorsa A yolunu kullanın.

**Ayar:** `bash ai.sh api` üç satır basar. opencode makinesinde, eski ayarı saklayarak `~/ai/opencode/env` içine yazın:

```bash
cd ~/ai/opencode && cp -p env env.kurum     # geri dönmek için
# env içinde KURUM_URL, KURUM_KEY, MODEL_ID satırlarını değiştirin, sonra:
./kur.sh
```

Kurum modeline dönüş: `cp -p env.kurum env && ./kur.sh`

> opencode uzun metin gönderir; CPU'da en çok **okuma** hızı hissedilir. `hiz` çıktısında okuma 500 token/sn ise 50.000 token'lık ilk mesaj yaklaşık
> 100 saniye bekletir (örnek hesap, ölçüm değil).

## Sunucuyu nasıl korur

| Kaynak | Sınır |
|---|---|
| CPU | tek işlemcide 32 çekirdek (Kubernetes varsa 16), en düşük öncelik |
| Bellek | en çok 64 GB; aşarsa yalnız bu program kapanır |
| Ağ | yalnız 127.0.0.1 (siz `DINLE` vermedikçe); internete çıkmaz |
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
