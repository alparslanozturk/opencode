---
name: kume-bul
description: Sunucu/IP hangi RKE2 kümesinde ve Rancher'da, Rancher'ın kümeleri, platformun bütün kümelerinde node durumu, sertifika CN/SAN — `kume-bul.py` (envanter + kubectl JSON, `--kaydet`, `platform`). "hangi kümede", "kümeleri listele", "platformun kümeleri", "platform kontrol", "envanterde ara", "sertifikadan bak", "master mı worker mı" isteklerinde tetiklenir. Sertifika değiştirme `rancher-sertifika`.
---

# Envanter ve küme kimliği — `kume-bul.py`

Betik: `python3 /root/ai/opencode/knowledge/skills/approved/kume-bul/kume-bul.py` (aşağıda **`KB`** — komutta açık yaz).
Kaynak etiketi: **(Alp)** kurum bilgisi · **(saha G…)** saha gözlemi · **(genel)** Rancher/Kubernetes genel bilgisi, sahada ilk
koşuda doğrulanacak (betik bulamadığı alana `?` basar, uydurmaz).

## 0. İlkeler (önce oku)

- **Önce envanter, betikle** (Alp, saha G94: "bir master ya da worker söylediğimde kümeyi hemen bulması lazım"). Elle grep/awk
  zinciri kurma; betik tüm envanter dosyalarını ad, kısa ad **ve IP** üzerinden birlikte eşler.
- **Kubectl JSON'unu sen çözme — betiğe boru ile ver** (§2). Base64, sertifika, node/ingress listesi betikte çözülür; private key
  hiç okunmaz/basılmaz. Kullanıcının yapıştırdığı base64/JSON'u **yeniden yazma** (G94: 1857 karakter bozuldu) — tek satırı ver
  ya da ssh ile kendin çalıştır.
- **Ad kalıbından küme/rol/sürüm türetme** (G94: "splkubelocal1/2/3 = 3 node'lu local küme", "RKE1 olabilir"). Ad yalnız AGENTS'taki
  ilk 3 harf tablosuyla yorumlanır.
- `execute` diye araç yok (kapalı); komut = `bash`, dosya = `read`/`grep`/`glob`.

## Önce sor — bu beceride **önce betik**, sonra soru (saha G123)

Sunucu adı, kısa ad, IP ya da küme adı verildiyse **sormadan** §1'i çalıştır. "IP: envanterde yok" soru sebebi değildir (kurum
envantere IP yazmaz; ad DNS'ten çözülür). Yalnız betik hiçbir şey bulamadıysa, tek mesajda:
1. Aranan şeyin başka bir adı var mı (küme adı ↔ Rancher'daki ad / `c-xxxxx` kimliği ↔ bir master ya da worker adı)?
2. Envanter dosyası çalışma dizininde değilse nerede?
3. Rancher haritası (§3 `--kaydet`) hiç alınmadıysa: alınsın mı (salt-okunur, bir kez)?

## 1. Envanter — `KB <ad|kısa ad|IP> [...]` (bağlanmadan)

Çalışma dizinindeki `ansible/`, `inventories/`, `inventory/` altındaki `*.ini` ve `hosts*` dosyalarını okur (kilitteki
`envanter.ts` kuralları: `x[01:14]`, `ansible_host`, `:children`). Basar: her eşleşme `dosya:satır ad grup üst`; **"← aynı IP,
farklı ad"**; tek sorguda grup üyeleri ve `[grup:vars]` (gizli alanlar `***`); çok sorguda **"Toplu özet"** (`3/3 [grup]` = aynı küme).

- §3'teki Rancher haritası kaydedildiyse (`rancher-<adres>.ini`) cevap doğrudan oradadır: grup = küme, `:vars` = `rancher_url`,
  `rancher_kume_adi`, `rancher_kume_id`, `k8s_surum`, host satırında `rancher_rol`. Cevabı bu satırlarla ver (`dosya:satır`).
- **Küme adıyla sorgu** (ör. `KB ai-test`, saha G106): host yoksa betik grup adına ve kayıtlı haritadaki `rancher_kume_adi`'ya
  bakar, üyeleri + `:vars`'ı basar. Küme adı ancak §3 haritası kaydedildiyse ya da envanterde aynı adla bir grup varsa bulunur;
  yoksa "YOK" doğru cevaptır → §2/§3 (Rancher local master'ından `--kaydet`), elle grep/for döngüsü kurma.
- **Platform** (Alp, 2026-11-27) = Rancher'ın kurulu olduğu upstream küme (admin küme; Rancher'daki adı `local`). Rancher oradan
  downstream kümeleri yönetir (RKE2, AKS, EKS, GKE, Anthos … herhangi bir Kubernetes). "Platformun kümeleri" = downstream'ler;
  platformun kendi node'ları ayrı bir küme sayılır.
- **Kurumdaki platformlar (Alp, 2026-12-10):** 9 platform — 7 eski Rancher platformu + 2 yeni RKE2 platformu (üst ortam = prod,
  alt ortam = nonprod). Yeni ikisi "amiral gemisi": yıllar içinde ana platform olacak. Hepsinde Rancher kurulu; içlerinde RKE2 ve
  Anthos kümeleri var, yönetim Rancher arayüzünden. Yeni iki platformdaki kümeler **in-place** yükseltilebilir — **Anthos hariç**
  (kendi yükseltme prosedürü, arayüzden). Platform adı/URL'si kurumsal bilgide; küme ve node listesi yalnız envanterden (`--kaydet`).
- **`platform(küme)`** (ör. `KB "rke-nonprod(test)"`, saha G130): tırnak içinde aynen ver; betik `[platform-küme]` grubunu ya da haritadaki
  `rancher_url` + `rancher_kume_adi` eşleşmesini basar. "ADAY"/"BELİRSİZ" → sor. "YOK" → platform grubu kümenin yerine geçmez. Düz ad
  sorgusunda "AYNI ÖNEKLE n GRUP DAHA VAR" uyarısı çıkarsa kullanıcının yazdığı ekle karşılaştır.
- **Envanterde IP olmaması eksik değildir** (kurum kuralı: IP envantere yazılmaz, ad DNS'ten çözülür — saha 2026-11-03: ajan
  `spltprkemas01` için "isim var ama IP yok" deyip IP istedi). Ad bulunduysa doğrudan `ssh root@<ad>`; IP sorma, envanteri düzeltme önerme.
- Yalnız düz bir listede (ör. `[production]`) ya da hiç yoksa: `getent hosts <ad>` → IP ile tekrar; yine yoksa §2.
- Hangi dosyanın küme envanteri olduğunu dosya adından tahmin etme — betiğin bastığı grup/`:vars` ne diyorsa o.

## 2. Kimlik — master'dan tek satır → `KB k8s` (salt-okunur)

Kullanıcı "envanterden/sertifikadan bak" dediyse ssh istenmiştir (Alp, G94); onay ekranı çıkar. Master'ı envanterden al (§1 grup
üyeleri). Node worker'sa ya da master bilinmiyorsa önce bağlandığı adres (genel):
`ssh root@<node> "systemctl is-active rke2-server rke2-agent; grep -hE '^(server|tls-san|node-name):|^ +- ' /etc/rancher/rke2/config.yaml /etc/rancher/rke2/config.yaml.d/*.yaml 2>/dev/null"`
→ `server: https://<X>:9345` → X = master/kayıt adresi (§1 ile ara). Token satırı basılmaz; config'i `cat` ile dökme.

```bash
ssh root@<master> "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes,ingress -A -o json; /var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get settings.management.cattle.io server-url -o json; /var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get clusters.management.cattle.io,nodes.management.cattle.io -A -o json; /var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml -n cattle-system get deploy rancher,cattle-cluster-agent -o json; /var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml -n cattle-system get secret tls-rancher-ingress -o json" | python3 /root/ai/opencode/knowledge/skills/approved/kume-bul/kume-bul.py k8s
```

Olmayan kaynak için kubectl'in "NotFound / doesn't have a resource type" satırları normaldir (stderr, ekranda görünür); betik
geleni işler. Çıktı bölümleri:

- **Kimlik:** "Rancher bu kümede KURULU (= platformun local kümesi) · server-url" ya da "Yöneten Rancher (CATTLE_SERVER)".
- **Bu kümenin node'ları:** ad, InternalIP, rol (control-plane/etcd/worker), kubelet sürümü, OS.
- **Ingress host'ları:** kümede yayınlanan adlar (Rancher adı, uygulama alan adları) → platform/ortam ipucu; adı yorumlama, aynen yaz.
- **Secret … tls.crt:** subject (CN), issuer, notBefore/notAfter, SAN — openssl çıktısı aynen.
- **Rancher'ın yönettiği kümeler:** her küme `[ad] id · sağlayıcı · sürüm · Ready · node sayısı` + node'ları (ad, IP, rol).

Cevap: "<node> → küme **<ad>** (Rancher: <server-url / CATTLE_SERVER>) · kaynak: `kume-bul.py k8s` çıktısı, <master>".

## 3. "Rancher'ın ardında hangi kümeler var?" → envantere kaydet

Rancher local kümesinin bir master'ında (§2 "Rancher bu kümede KURULU" dediyse):

```bash
ssh root@<rancher-local-master> "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get settings.management.cattle.io server-url -o json; /var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get clusters.management.cattle.io,nodes.management.cattle.io -A -o json" | python3 /root/ai/opencode/knowledge/skills/approved/kume-bul/kume-bul.py k8s --kaydet
```

- Yönetilen tüm kümeler + node'ları listelenir ve `ansible/inventories/rancher-<rancher-adresi>.ini`'ye yazılır: üst grup
  `rancher_<adres>`, küme başına grup, `ansible_host`, `rancher_rol`, `:vars` (rancher_url, küme adı/id, k8s sürümü), başlıkta
  kaynak + tarih. Dosya yazar — çalıştırmadan önce kullanıcıya **tek cümleyle** söyle. Betik yalnız kendi ürettiği dosyanın
  üzerine yazar; aynı Rancher için tekrar çalıştırmak dosyayı günceller.
- Her Rancher platformu için bir kez (nonprod, prod …); sonra her "hangi kümede?" sorusu §1'den, bağlanmadan cevaplanır.
- Kaydedilen IP/ad Rancher'ın o anki kaydıdır; mevcut elle yazılmış envanterle çelişirse ikisini de `dosya:satır` ile göster,
  hangisinin doğru olduğuna kullanıcı karar verir. Erişilemeyen platformda (AGENTS "Bu makineden erişilemeyen platform") ssh
  deneme: komutu kullanıcıya ver, çıktısını dosyaya kaydedip `KB k8s --kaydet < dosya` ile işle.

### 3b. Rancher'ın yönettiği bir kümenin kendi node listesi → `--kume <ad>` (Alp, 2026-11-23)

Saha örneği (bir GPU kümesi): node'lar envanterde ve DNS'te yoktu, master1 erişilemezdi; ajan komşu IP'leri tahmin etti. Doğrusu: **erişilen herhangi
bir master'dan** node listesini alıp envantere yazmak:

```bash
ssh root@<master> "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes -o json" | python3 /root/ai/opencode/knowledge/skills/approved/kume-bul/kume-bul.py k8s --kaydet --kume <kume-adi>
```

(`<master>`: erişilen herhangi bir master · `<kume-adi>`: Rancher'daki ad, ör. ornek-gpu) → `ansible/inventories/kume-<ad>.ini`: `[kume_<ad>_master]` / `[kume_<ad>_worker]`, `ansible_host` = kubelet'in InternalIP'si,
`k8s_rol`. Dosya yazar (onay ekranı) — önce kullanıcıya tek cümleyle söyle. Yalnız kendi ürettiği dosyanın üzerine yazar; tekrar
çalıştırmak günceller. Sonra `kume-bul.py <node>` bağlanmadan bulur; `node-durum.py` için IP buradan da gelir.
**Master erişilemezse** (ssh banner timeout / refused) sıradaki master'ı dene — komşu IP tahmin etme.

## 5. Platformun bütün kümeleri — `KB platform "<platform>"` (Alp, 2026-12-08)

"Platformdaki kümeler", "platform kontrol", "tüm kümelerin node durumu" isteği. Saha: ajan kümeleri bulamadı, 41 dakika "farklı bir
yaklaşım deneyeyim" döngüsünde kaldı; sonra GPU kümesinin master'ını development tablosuna yazdı. Alp'in tarifi bu betikte:

1. `KB platform "<platform>"` — kümeleri envanterden okur (önce §3 Rancher haritası, yoksa `<platform>` / `<platform>-<küme>` grupları),
   her kümenin master'larını envanter sırasıyla listeler ve **tek bir salt-okunur ansible komutu** basar: bütün kümelerin bütün
   master'larında `kubectl get nodes -o json`, `--tree` ile dosyaya. Komutu **değiştirmeden** çalıştır.
   Platform envanterde yoksa betik §3'ü söyler (local master'dan `--kaydet`; master1 olmazsa master2). Local master'ın adını bilmiyorsan sor.
2. `KB platform "<platform>" --tree <dizin>` — küme başına: ilk cevap veren master (master1 olmazsa master2, master3), node tablosu
   (rol, Ready, süre, InternalIP, kubelet), envanterle fark, etcd çoğunluğu. **Kimlik denetimi:** komutun çalıştığı master kendi
   çıktısındaki node listesinde yoksa ya da node'ların çoğu o kümenin envanterinde yoksa o çıktı KULLANILMAZ (⛔ satırı).
   Cevap vermeyen master'ın satırı ansible'ın kendi hata metnidir.
3. Gerekirse betiğin bastığı `ansible '<NotReady node'lar, cevapsız master'lar>' -m command -a uptime -o` — ssh var mı. UNREACHABLE'ın
   sebebi (donma, yük, ağ) bu çıktıdan bilinmez: yazma, kullanıcıya sor; cevap veren node'da `rke2-edr/node-durum.py`.

Cevap: betiğin tablolarını **aynen** ver. Bir kümenin satırını başka kümenin çıktısından, addan ya da önceki turdan yazma.

Ek (Alp, 2026-12-09):
- **Tür sütunu:** `tür` Rancher'ın kendi alanlarından gelir (`status.driver` / `status.provider` → haritada `rancher_surucu`,
  `k8s_saglayici`); custom, içe aktarılmış ya da Anthos ayrımı addan yapılmaz. Harita eskiyse alan yoktur, değeri `bilinmiyor` olur.
- **Harita yaşı:** harita 30 günden eskiyse ya da tarihsizse betik ⚠ basar. Sonradan eklenen downstream küme haritada yoktur → §3 ile yenile.
- **Hangi dizinde açılırsa açılsın** envanter iş kökünden okunur (`OPS_CALISMA_KOK` → çalışma dizini, `ansible/` varsa → `~/ai/work/opencode`);
  basılan `-i` ve `--tree` yolları mutlaktır.
- **Grup ve küme adı yalnız veriden:** envanteri `--kaydet` yazar. `inventories/*.ini` dosyasına elle yazma onaya düşer (kilit).

## 4. Sertifika / Secret elle (betik yoksa) (G88, G94)

- `.data` değerleri base64 → bir kez `base64 -d` → PEM → `openssl x509`. `kubernetes.io/tls`'te `tls.crt` PEM'dir — `-inform DER` deneme.
- Anahtarda nokta: **`{.data.tls\.crt}`**. `{.data.tls.crt}` **boş** döner → openssl "Could not find certificate" / "header too long".
  Emin değilsen `… | wc -c` (0 = yol yanlış).
  `kubectl -n cattle-system get secret tls-rancher-ingress -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -subject -issuer -dates -ext subjectAltName`

## Yapma

- Bir dosyada adla bulamayıp "envanterde yok / kümede tanımlı değil" demek — betik IP ile de bakar.
- Aynı başarısız komutu yazım değiştirerek denemek (`-inform DER`, python ile base64 onarma, `/tmp/decode_cert3.py`) — iki denemede
  olmuyorsa hata mesajını oku, §4'e bak, dur ve anlat.
- Sonuç tablosuna kaynağı olmayan satır yazmak — bilinmiyorsa `[SAHA]` / `bilinmiyor`.
