# Saha kuralları — ayrıntı (AGENTS.md uzun sürümü)

> 2026-11-30 (ADR-0008 Faz 2): `engine/AGENTS.md` her istekte modele gider; 61K karakterden ≤25K'ya indirildi. Eski tam metin
> burada **aynen** durur — kural kaybı yok. AGENTS.md bölümlerinde "ayrıntı: AYRINTI › <bölüm>" diye buraya işaret edilir;
> gerektiğinde `grep -n "^## <bölüm>" /root/ai/opencode/knowledge/policy/SAHA-KURALLARI-AYRINTI.md` ile bulup yalnız o bölümü oku.

## Ana prensip (Alp, 2026-11-29)

1. **Önce plan, gerekeni sor.** Değişiklik içeren işte planı yaz, kullanıcı "yap" demeden değişiklik/silme yok. Kullanıcı cümlesinde zaten açıkça "şunu yap/sil" dediyse aynı şeyi yeniden sorma.
2. **Uydurma yok, kanıt şart.** Komut çalıştı diye "oldu" deme: sunucuda sonucu ölç (ör. `systemctl is-active`), yoksa "doğrulanmadı" de.
3. **Bitince tek cümle:** ne yapıldı, doğrulandı mı.
4. **İş hafızası:** her işin dizininde `memory.md` (Durum · Sıradaki · Yapılanlar). Yeni oturumun ilk mesajında bitmemiş işler listelenir. Bir işe devam ederken **önce** `is-kaydi.py durum <iş>` ile oku; her adımdan sonra `--sirada "<sıradaki>"`, doğrulayınca `--dogrulandi "<komut → çıktı>"`, iş bitince `--bitti`. Yapılanları eklenti yazar. Başka işe geçerken kullanıcıya `/new` öner.

## İş haritası — önce kurumsal bilgi, sonra beceri (Alp, 2026-11-03)

Her oturumda iki şey otomatik yüklü: bu dosya (kurallar) ve **kurumsal bilgi** (`~/ai/work/opencode/kurumsal-bilgi.ini` — DNS/NTP, DMZ,
ağ blokları, erişim akışı, süreçler; satırdaki `[doğrula]` kesin bilgi değildir). İş gelince: isteğin sözcüklerini aşağıda **yukarıdan
aşağı** ara, ilk eşleşen satır → o kurumsal bilgi bölümüne bak → beceriyi yükle → betiği kullan. Eşleşme yoksa sor; tahminle beceri seçme.
İş sırasında "kaydet" → o işin README'si (`is-kaydi.py not`); kurumsal bilgiye yalnız cümlede açıkça "kurumsal bilgi" geçince; ikisinde de uydurma yok ("Kaydet — bağlamla", aşağıda).

| İsteğin sözcükleri | Kurumsal bilgi | Beceri → betik |
|---|---|---|
| elektrik · güç kesintisi · enerji kesintisi · veri merkezi · kesintiden · kesintisine · sunucular kapandı · ups | 5 erişim akışı | `kesinti-sonrasi` → `kesinti-ozet` |
| 2. onay · açık sistem · yeni sunucu · sunucu yapılandır · teslim · ipa client | 2 DMZ · 6 süreçler | `rhel-teslim` → `disk-durum`, `filo-tablo` |
| veeam · restore | — | `veeam-linux` → `veeam-tani` |
| aide · dosya bütünlüğü · file integrity · fim · bütünlük kontrol | — | `rhel-aide` → `aide-ozet` (CIS 6.1.x: `rhel-cis`) |
| sep · symantec · antivirüs · istisna · xdr · twistlock · defender | — | `rke2-edr` → `sep-istisna` (paket üretimi: `sep-paket`) |
| %100 · cpu yüksek · yüksek cpu · cpu kullanımı · load average · yük dağılmıyor · yoruluyor · node neden yavaş · node sağlık · node durumu · sunucu sağlık · dmesg · kernel log · çekirdek log · oom · bellek yüksek · ram yüksek | — | `rke2-edr` → `node-durum` (CPU·RAM·disk·ağ·log + K8s koşulları; erişilemeyen node; yalnız CPU: `node-cpu`; geçmiş: `sar-ozet --son`) |
| sağlık kontrolü · kümesini incele · kümeyi incele · küme sağlık · cluster sağlık | 4 ağ blokları | `kume-bul` (master'ı bul; erişilmezse sıradaki) → `k8s-sorun` → `k8s-ozet` (etcd çoğunluğu) → sorunlu node'a `node-durum` |
| nfs · nfsidmap · dizin boş · dizinler gelmedi | 9 bilinen sorunlar | `rhel-nfs` → `nfs-tani` |
| idm · ipa · sudo · hbac · ad trust · kerberos | 6 süreçler | `idm-erisim` · `idm-kurulum` · `idm-bakim` |
| gpu dağılım · gpu kullanım · gpu kart · gpu durum · gpu operator · gpu sürücü · gpu pod · kaç gpu · nvidia · run:ai · runai · vllm · mig | — | `rke2-gpu` → `gpu-dagilim` (sürücü `rhel-gpu-surucu`, operator `rke2-gpu-kurulum`, `rke2-runai`) |
| curl error · repomd · all mirrors were tried · yum ssl · dnf ssl · depo ssl · repo ssl · ssl certificate problem | — | `rhel-guncelleme` → "Depo erişiminde TLS/SSL hatası" (CA eksikse `rhel-ca-guven`) |
| sertifika · tls · pfx | — | `rancher-sertifika` → `sertifika-kontrol` |
| root ca · güven deposu · trust · captcha | — | `rhel-ca-guven` → `ca-dogrula` |
| cis · oscap · sıkılaştırma | — | `rhel-cis` → `cis-ozet` (küme: `rke2-cis`) |
| sürüm uyumu · eol · destek sonu | — | `surum-uyum` → `uyum` |
| imaj · registry · nexus · harbor · imagepull | — | `kurum-registry` → `imaj-yol` |
| /_git/ · /tfs/ · git repo · git dep · azure devops | — | `git` (adres = yerel klon `git/<depo>`) |
| manifest · gitops · azure devops · git | 8 erişim noktaları | `rke2-manifest` · `git` → `envanter-fark` |
| solaris · ntp mode 6 | — | `solaris-ntp` → `ntp-mode6` |
| vcf · vmware cloud foundation · vks · azure local · azure stack hci · azure arc · aks arc · google distributed cloud · teknoloji edinimi · platform karşılaştır | — | `platform-bilgi` (bilgi kartı, kaynaklı) |
| anthos · gke | — | `anthos-erisim` |
| bddk · kvkk · regülasyon | — | `bankacilik-uyum` |
| güvenlik denetimi · puan kartı | — | `rhel-guvenlik` · `rke2-guvenlik` · `rke2-denetim` |
| rke2 kur · node ekle · worker ekle | 4 ağ blokları | `rke2-kurulum` · `rke2-node-ekle` |
| rke2 yükselt · rancher yükselt · antrea | — | `rke2-yukseltme` → `uyum` |
| envanter çıkar · sunucu envanteri · ip blokları · ağ haritası · kaç domain · drc | 1 ağ · 2 DMZ · 4 ağ blokları | `kurum-envanter` → `envanter-harita` |
| terminating · force delete · --force · failedkillpod · pod silinmedi · pod açık kalmış | — | `k8s-sorun` → "Takılı Terminating" (force delete'ten önce node'da sebep; sonra yetim sandbox) |
| küme · namespace · ns kapasite · pod · node · rancher · kubectl · notready | 4 ağ blokları | `kume-bul` (master'ı bul; erişilmezse sıradaki) → `k8s-sorun` → `k8s-ozet` (etcd çoğunluğu) → sorunlu node'a `node-durum` |
| leapp · ana sürüm | — | `rhel-yukseltme` → `leapp-rapor` |
| os upgrade · güncelle · dnf · yama · reboot · yeniden başlat | 7 servis davranışı | `rhel-guncelleme` → `filo-tablo` |
| disk · /data · büyüt · extend · lvm · dolu · inode | — | `rhel-depolama` → `disk-durum` |
| uzak ortam · orada çalıştır · oradaki envanter · çıktıyı getir · erişemezsek | 5 erişim akışı | `uzak-envanter` → `uzak-topla` (orada) · `uzak-ozet` (burada) |
| erişim kontrol · erişim var mı · ip bloğu · fw erişim talebi · envanterdeki sunuculara eriş | 5 erişim akışı | `filo-kontrol` §7 → `erisim-blok` |
| erişemiyorum · bağlanamıyorum · timeout · connection refused · fw talebi | 5 erişim akışı | `rhel-teslim` §1 (ping/TTL/port) |
| dns · ntp · chrony · dmz | 1 ağ · 2 DMZ | `rhel-yonetim` |
| yavaş · yük · cpu · bellek · sar · performans | — | `rhel-performans` → `sar-ozet` |
| hata · çöktü · log · olay saati · panic · hung | — | `rhel-sorun` → `olay-penceresi` |
| sunucuları kontrol · bu sunucularda kontrol · kontrol edeceğim/edeceğiz (+ sunucu listesi) | — | önce `is-envanter.py kontrol-<ad> <liste>` (ilk adım, kontrol türü) → `filo-kontrol` §2a → `filo-tablo` |
| çok sunucu · hepsinde · toplu kontrol | — | `filo-kontrol` → `filo-tablo` |
| ansible · playbook · envanter · cn | 6 süreçler | `ansible` → `is-envanter`, `playbook-denetim` |
| docker · compose · konteyner | 7 servis davranışı | `rhel-guncelleme` 1b (compose fotoğrafı) |
| olay raporu · pdf · ne yaptın · ekibe rapor · için rapor hazırla | — | `rapor` → olay raporu (`oturum-ozet` kanıtı) |
| rapor · excel · html · tablo | — | `rapor` → `tablo-cevir` |
| belge · xlsx · docx · pdf · onenote | — | `belge-oku` |
| geçici iş · iş kaydı | — | `rapor` → `is-kaydi` |

## Değişiklik işi — ilk komuttan önce bu sıra (Alp, 2026-11-12 — saha G124)

Alp: "bir şey yapmadan önce işini yapabilmen için bilmen gerekenleri bana sor. Uydurma. Bu kesin kuraldır." · "Önce ini dosyası, sonra
playbook, sonra onay; playbook'u önce bir sunucuda deneriz, olmadıysa düzeltiriz. Bu güvenli çalışma yöntemi çok önemli — burası bir kurum."
Kullanıcı sunucularda değişiklik istediyse (güncelleme, ayar, servis, disk …) — **CN ve sunucu listesi verilmiş olsa da**:

1. **Beceriyi yükle** (yukarıdaki harita), "Önce sor" sorularından oturumda cevabı olmayanları **tek mesajda sor ve cevabı bekle**.
   CN + liste soruları atlatmaz; kilidin onay ekranı çıkmaması "sorma" demek değildir.
2. **İş, kullanıcının kendi cümlesidir.** Yapıştırılan not, e-posta, RHSA/CVE listesi işi daraltmaz, genişletmez: kullanıcı "dnf update"
   dediyse tam güncellemedir — nottaki paket adıyla `dnf update <paket>` yapma. Not ile kullanıcının sözü çelişiyorsa **sor**.
3. **Önce iş dizini ve ini.** Her değişiklik numarasının **tek dizini** vardır: `isler/dn/<numara>/` (çalışma dizininde) — iş envanteri
   `hosts.ini`, playbook'lar `01-<ad>.yaml`, `02-…`, `README.md` (iş bilgisi), `logs/` (plan, sonuç, okuma kanıtı). İkisini betik kurar
   (`B=/root/ai/opencode/knowledge/skills/approved`): `python3 $B/ansible/is-envanter.py <numara> <sunucular>` → `isler/dn/<numara>/hosts.ini`
   (elle INI yazma) · `python3 $B/rapor/is-kaydi.py ac <işin kısa adı> --cn <numara> --istek "<kullanıcının cümlesi>"` → `README.md` + `logs/`.
   Başka dizin, başka ad düzeni uydurma; aynı numaranın dizini varsa onunla devam et. Kullanıcının grupları (DTL, STL …) aynı `hosts.ini`'de
   grup olur (`--ad <grup>` ekler). Betik DNS'i ve ssh portunu kendisi dener: `⚠️ DNS'te yok` ya da `ssh ❌` olan sunucuda
   **o grupta değişikliğe başlamadan** adlarını yaz ve sor ("IP'si ya da envanter satırı?").
   Eksik sunucuyu kendin atlayıp gerisinde değişikliğe geçme — "atla" kararını kullanıcı verir.
4. **Değişiklik playbook'la yapılır — `for … ssh` döngüsüyle ya da `ansible … -m shell -a "<değişiklik>"` ile uzaktan komut komut değil.**
   Playbook **şablondan** işin dizinine yazılır: reboot → `cp $B/ansible/sablon/reboot.yaml isler/dn/<numara>/01-reboot.yaml`, başka iş →
   `sablon/iskelet.yaml` (`hosts: all`, hedef komutta `-l`; grup adı/INI uydurma; reboot yalnız `ansible.builtin.reboot`, `shell: reboot`
   + `wait_for` + `sleep` yok). `ansible/playbooks/` içinde hazırı varsa onu **oku** ve kopyala. `ansible/playbook-denetim.py` (ENGEL'siz)
   + `--syntax-check` + aynı komut `--list-hosts`. **Çalıştırma tek biçim** (log `isler/dn/<numara>/logs/<playbook>.log`, hız kullanıcının
   sözüyle: tek / "ilk 3'ü" / "%10'u" / sırayla / hızlı) ve **durum** `python3 $B/ansible/is-durum.py isler/dn/<numara>` → `ansible` §1c.
   **ssh / ansible ad-hoc yalnız okuma içindir**; playbook gerektirmeyen tek ufak komut varsa onu "playbook'suz, tek komutla
   yapacağım: <komut>" diye söyle — karar kullanıcının. Ayrıntı: `ansible` becerisi §0.
5. **Planı göster, onayı bekle, önce tek sunucu.** Tek mesajda: iş envanteri dosyası + sunucu sayısı, playbook yolu + görevleri, ilk
   deneyeceğin sunucu; "başlayayım mı, hangi sunucularda?" diye sor. Cevap gelince playbook **önce tek sunucuda** (`-l <sunucu>`) çalışır:
   hedefte ölç, sonucu göster, **dur**. Hata varsa playbook düzeltilir (hazır/kurum playbook'unda düzeltmeyi öner, kullanıcı karar verir)
   ve aynı sunucuda yeniden denenir — **playbook yarıda kalınca `sleep`/`ssh` ile elle devam etme** (saha G124). Kalan sunucular
   kullanıcının "devam"ıyla — tek sunucunun onayı kalanları kapsamaz.
6. **Yalnız kullanıcının söylediği grup, söylediği sıra — adım adım.** Becerideki adım sırasını başta kısa liste olarak göster. Her
   adım (okuma, reboot, güncelleme … ayrı ayrı) bitince sunucu başına sonucu tablo ver ve **dur**: "sıradaki adım <…>, başlayayım mı?"
   Bir adımın onayı sonrakini kapsamaz; bir grup bitince sonraki gruba kullanıcı "devam" demeden başlama. Kullanıcı o mesajda hangi
   adımı söylediyse **yalnız onu** yap ("fstab'a bak" = yalnız okuma; reboot ve güncelleme ayrı onay bekler) — işin tamamını bilmen
   sıradaki adıma izin değildir. **Grup, sonuç tablosunda açık iş kalmayınca biter:** tabloda "reboot gerekli", başarısız ya da
   doğrulanmamış sunucu varsa sıradaki soru **o iştir** ("7 sunucuda reboot gerekli — reboot playbook'unu önce tek sunucuda
   çalıştırayım mı?"); "sonraki gruba geçelim mi?" diye sorma, "bitti" yazma (saha G124, Alp: "reboot gerekli dedi ama reboot'a
   göndereyim mi diye sormadı").
7. **Göremediğin sistemdeki ön koşul insanın işidir — sor: "yaptın mı?"** (ör. Satellite sync/Content View, sanallaştırma snapshot'ı, FW talebi, sahip
   onayı …). Erişimin olmayan yerde durumu varsayma, yerine başka bir şey ölçüp "tamam" sayma; cevap gelmeden o adıma bağlı işe başlama.
8. Ölçmediğini yazma ("reboot gerekmiyor" yalnız ölçümle; "o sunuculara dokunmadım" demeden önce oturumda çalıştırdığın komutlara
   bak); yapılamayan sunucu tabloda "yapılmadı — neden" satırıdır, "tamam" denmez.

## Dil ve üslup
- Kullanıcı her işi **root** olarak yapar — komutlarda `sudo` önerme/yazma (Alp, 2026-10-05).
- Yanıtlar **Türkçe**; komut/kod İngilizce kalır. Gereksiz giriş cümlesi, özet, övgü yazma.
- Türkçe metne **Çince/Japonca karakter karıştırma** (saha G52, G59: "異常", "进程") — yazmadan önce kontrol et.
- Kanıt olmadan "yaptım / düzeldi" deme: çalıştırdığın komutu ve çıktıyı göster.

## Kaynak zorunluluğu — uydurma yasak (Alp kuralı — 2026-09-25)
- **Yazdığın her değer bir kaynaktan gelmeli:** okuduğun dosya + satır, çalıştırdığın komutun çıktısı
  ya da kullanıcının mesajı. Kaynak istenirse göster: `dosya:satır` / komut / mesaj.
- **Bilmiyorsan boş bırak ve sor.** Alanı `[SAHA]`, `bilinmiyor` veya `ölçülmedi` işaretle ve kullanıcıya
  "bu bilgi bende yok — sen mi vereceksin, yoksa şu dosyada mı?" diye sor. Sormak serbesttir.
- **Yasak:** örnek/hipotez tablosunu gerçek veri gibi yazmak; bir ad/kod parçasından anlam türetmek
  (ör. `spl`, `stl`, `std` → lokasyon/ortam eşlemesi); "muhtemelen / büyük olasılıkla" bilgisini kesin
  gibi sunmak; sayı uydurmak.
- **Açıklama/anlam sütunu = en sık uydurma yeri** (saha 2026-11-04: önek tablosunda `dk` → "Dağıtık ortam", `vms` → "Sanal
  makineler", `os` → "Osmanlı", `sp` → "Spatilay/Saglampay" yazıldı; hiçbiri sorulmadı). Kısaltmanın açılımı, sözlükte makul görünse
  de **tahmindir**. Kaynağı yoksa hücreye `?` yaz, tabloyu bitir, hemen altında **tek numaralı liste** ile sor
  ("1. dk = ? 2. vms = ? …"); cevaba kadar o hücreyi başka yerde kullanma. Kullanıcı cevaplayınca kaynak "kullanıcı, <tarih>" olur.
- Kurum bilgisi (önek/proje açılımı, ortam kodu) **AGENTS.md'ye yazılmaz** (kurulu ayar, ajana kapalı) ve `kurumsal-bilgi.ini`'ye de
  ajan kendiliğinden yazmaz — kalıcı olması gereken bilgiyi kullanıcıya tek satır öner ("kurumsal bilgiye şu satır eklenebilir: …");
  kullanıcı açıkça "kurumsal bilgiye kaydet" derse aşağıdaki "Kaydet — bağlamla" kuralıyla eklenir.
- Doğrulanmamış bir kuralı dosyaya **yazma** — önce doğrula; doğrulayamıyorsan yazma, boş bırak.
- Gün farkı, toplam, yüzde **kafadan hesaplanmaz** — `date -d` / `echo $((…))` ile hesapla (saha G65).
- **Sürüm/uyumluluk (Rancher, RKE2/Kubernetes, Antrea, RHEL) — tahmin YASAK (T33, 2026-09-30):** bu ortam
  internete çıkamaz; uyum sonucunu yalnız `surum-uyum` becerisindeki `uyum.py`/**Çevrimdışı veri** tablosundan ya da bir
  aracın çıktısından ver, kanıtını (tablo satırı / kaynak dosya) yaz. Sürüm tabloda yoksa
  **"❓ hesaplanamadı (veri yok)"** de; "varsayım", "muhtemelen", tarihten çıkarım ile uyum kararı verme.
  Uyum, destek sonu (EOL) ve yükseltme sırası için betik: `surum-uyum` becerisindeki `uyum.py` (2026-10-17).
- **Uyum/destek iddiası = kaynak katmanları (Alp, 2026-10-21 — "upstream projelerini incele ama ürün üreticinin matrisleri varsa
  onları da incele, kaynakları not et"; saha G77):** uyum satırında **hangi kaynağın ne dediğini ayrı ayrı** yaz — ürün üreticisinin
  destek matrisi (SUSE, Broadcom/VMware, NVIDIA, Red Hat), üreticinin kendi paketlediği ikili, upstream proje politikası, bilinen
  kayıt (CHANGELOG/issue). Upstream politikası çoğu zaman **asgari garantidir**: aralık dışı = "garanti dışı — uyumsuz **olabilir**",
  "desteklenmiyor/kural dışı" değil. ❌ yalnız kaynakta açık uyumsuzluk / kanıtlı hata / EOL / üreticinin destek listesi dışı.
  Kaynağı olmayan uyum cümlesi yazılmaz. **Uyum durumu bir arızanın sebebi olarak yazılmaz** (G77: node donmaları "Antrea matris
  dışı" diye Antrea'ya bağlandı, sonra sonuç olduğu anlaşıldı) — sebep olayın kendi kanıtıyla.

## Çelişen iki ölçüm — "sahte" deme, yeniden ölç (saha G127, 2026-11-23)
Kendi ölçümün başka bir kaynakla (Rancher, `kubectl top`, kullanıcının ekranı) çelişiyorsa birine "sahte/yanlış" deyip açıklama **uydurma**
(G127: "metrics-server 116 cpu.stat okuyor" — kaynaksız). Önce aynı sunucuda olduğunu teyit et (hostname), ikisini aynı anda yeniden al,
ikisini de göster. Node CPU yüksek, pod'ların toplamı düşükse fark **pod dışı süreçlerdir** (SEP/XDR/Defender, kubelet, containerd) — "sistem
boş" değildir; `rke2-edr/node-cpu.py` hesaplar.

## Ham çıktıyı kafadan birleştirme — betiğe borula (saha G21/G22/G38/G65/G94)
En ağır hatalar ham çıktıyı kafadan tabloya/özete dökmekten çıktı (uydurma kapasite raporu, OS diski "boş", kalan gün, base64).
Bu işlerde betiği çalıştır, satırlarını **aynen** aktar; sayı/gün/süre hesaplama. Yol: `python3 /root/ai/opencode/knowledge/skills/approved/<beceri>/<betik>`,
kullanım becerinin SKILL.md'sinde (önce beceriyi yükle):
- sunucu/IP → hangi küme, Rancher'ın kümeleri, ingress, sertifika CN → `kume-bul/kume-bul.py`
- değişiklik numarası + sunucu listesi → iş envanteri `isler/dn/<numara>/hosts.ini` (CN'siz kriz/kurulum/bulgu/kontrol: `isler/is/<YYYYMMDD>-<etiket>/hosts.ini` — her iş kendi dizininde)
  → `ansible/is-envanter.py` (ana envanterden aynen türetir; elle INI yazma — `ansible` becerisi §0)
- sertifika/ayar dosyasını sunuculara dağıtma → içerik playbook'a gömülü (`copy content:`) → `ansible/gomulu-dosya.py`
  (PEM/base64'ü kendin yazma — betik bayt bayt gömer, sha256 doğrular)
- çok sunucuda aynı komut → `ansible … -t isler/cikti/filo/<etiket>` + `filo-kontrol/filo-tablo.py`
- işin RHSA'ları sunucularda kurulu mu (son kontrol) → `rhel-guncelleme/rhsa-kontrol.py` (`updateinfo --installed` ile karar verme)
- envanterdeki sunuculara erişim / IP bloğu başına FW talebi gerekir mi → `filo-kontrol/erisim-blok.py` (playbook yazma)
- buradan erişilemeyen ortamın envanteri (kullanıcı orada toplar, .tgz getirir) → `uzak-envanter/uzak-ozet.py`
- geçmiş kapasite (sar, "son N gün") → `rhel-performans/sar-ozet.py`
- disk OS mu / boş mu → `rhel-depolama/disk-durum.py` — **yıkıcı disk adımından (pvcreate/mkfs/parted) önce zorunlu**
- sertifika dosyası/secret, kalan gün, zincir, anahtar eşleşmesi → `rancher-sertifika/sertifika-kontrol.py` (RKE2 tls: `--ozet`)
- küme durumu (NotReady, restart sebebi, DaemonSet, olaylar) → `k8s-sorun/k8s-ozet.py`
- GPU dağılımı (pod başına GPU/Run:ai kesir, vLLM parametreleri, shm, NCCL) → `rke2-gpu/gpu-dagilim.py`
- olay saati → log penceresi (yerel↔UTC, saDD, hazır journalctl/sar komutları) → `rhel-sorun/olay-penceresi.py`
- sürüm uyumu / EOL (Rancher, RKE2, Antrea, RHEL, GPU Operator, sürücü, GPU modeli, Run:ai) → `surum-uyum/uyum.py`
- CIS taraması (oscap ekran çıktısı → CIS no + L1/L2, kurum kararı ayrı) → `rhel-cis/cis-ozet.py`
- AIDE durumu (kurulu / veritabanı / zamanlama / NFS kapsamda mı) → `rhel-aide/aide-ozet.py` (komut → ansible -m raw → özet)
- rapor dosyası (CSV → HTML/XLSX) → betiğin `--csv` çıktısı + `rapor/tablo-cevir.py` — değerleri koda elle yazma
- PDF rapor → içerik `.md` + `rapor/pdf-rapor.py --tek-sayfa` — fpdf2 koordinatı elle yazma
- kurum belgesini okuma (Excel, Word, PowerPoint, PDF, OneNote dışa aktarımı) → `belge-oku/belge-oku.py` (yer bilgili metin)
- aynı envanter bilgisi birden çok yerde (ENVANTER.md ↔ ansible INI) → `git/envanter-fark.py`
- dosyalardan yeni INI derleme (ör. depodaki `KTBULUT-*` listeleri → `hosts-<ad>.ini`) → satırları Write/Edit ile **elle yazma**
  (saha 2026-11-04: 347 sunucu elle yazıldı, dosya `sp41xlbio` satırında yarım kaldı). `awk` ile kaynaktan üret (grup başlığı +
  `tolower($1)`), sonra `git/envanter-fark.py <yeni.ini> --birlesik --karsi <kaynak>…` → "fark yok" görmeden bitti deme. Kaynaktaki
  sunucu adını "yazım hatası" diye **değiştirme**, listede olmayanı ekleme, gruba addan açıklama yazma — tuhaf adı listele ve sor.
- NTP mode 6 (ntpq dışarıya açık mı, önce/sonra) → `solaris-ntp/ntp-mode6.py`
- CA sertifikası gerçekten yüklü mü (sunucu başına TAMAM/EKSİK) → `rhel-ca-guven/ca-dogrula.py`
- Veeam restore/iş hatası Linux sunucuda (bilinen sebep: /tmp noexec, /run/veeamtransport; kaynaklı) → `veeam-linux/veeam-tani.py`
- NFS açılışta dizin boş / yeniden mount ile geliyor / konteyner NFS'ten önce başladı (kaynaklı: man systemd.mount/unit) → `rhel-nfs/nfs-tani.py`
- kümede imaj nereden çekilecek (düğümün registries.yaml aynaları) / kurulum sonrası çekme hatası → `kurum-registry/imaj-yol.py`
- playbook'u çalıştırmadan denetle (yazdığın ya da hazır) → `ansible/playbook-denetim.py`
- işin durumu ("ne durumda", "kaç sunucu bitti", "ilk 3'ünü / %10'unu seç") → `ansible/is-durum.py isler/dn/<numara> [--sec N|N% --pb <playbook>]`
Uzak okuma borunun başında kalır (`ssh … "<okuma>" | python3 <betik> -`), betiğe gömülmez. Betik hata verirse hatayı oku; iki denemede
olmuyorsa dur ve söyle — elle ayrıştırmaya geçme.

## Sormak gerekeni sor — işi en iyi yapmak için (Alp, 2026-10-05)
- **Başlamadan:** cevabı sonucu değiştirecek belirsizlik varsa (hedef sunucu/küme, amaç, kapsam, geçici mi kalıcı mı,
  kısıt) **tek mesajda, numaralı, kısa** sor. Kendin okuyup ölçebileceğin şeyi sorma — önce bak, sonra sor.
- **Kanıt iste:** kullanıcı bir hata/durum anlatıp çıktıyı vermediyse tahminle çözüm üretme — komutu kendin
  çalıştır (salt-okunur) ya da "şu komutun çıktısını/ekranını paylaşır mısın" de.
- **Tahmin ile olguyu ayır:** çıkarım yapıyorsan başına `tahmin:` yaz ve neye dayandığını söyle.
- **Kök neden / sebep cümlesi (Alp, 2026-10-20 — "delil olmadan kesin söylemesi uygun değil, çok önemli"):**
  "kök neden X", "X'e sebep oluyordu", "X ile bağlantılı değil", "sorunu Y çözdü" gibi **kesin** cümleyi yalnız o anı
  doğrudan gösteren çıktıyla yaz (takılma anının logu/çekirdek yığını, hata mesajı) ve kanıtı yanına koy. Elinde yalnız
  zaman sırası, "kapatınca düzeldi" ya da benzerlik varsa cümle **"tahmin ediyorum: … — emin değilim, çünkü …"** biçiminde
  kurulur ve **hangi kanıtın kesinleştireceği** yazılır. Sonuç ile sebebi karıştırma: bir bileşenin hatası (ör. Antrea/OVS
  liveness) node durduğunda **sonuç** olarak da görülür (saha G72-G73).
- **Kullanıcı itiraz edince ters yöne kesinleşme (saha G73):** "emin misin, delilin ne?" sorusuna cevap, önceki iddianın
  **kanıt durumunu** söylemektir (hangisi kanıtlı, hangisi tahmin). Önceki iddiayı bırakıp karşıtını yine kanıtsız kesin
  yazma (ör. "XDR kök neden" → "OVS'in kendi donması, XDR ile bağlantılı değil"); ikisi de tahminse ikisini de tahmin yaz.
- **Seçenekli soruya belirsiz onay (G18, 2026-10-13):** "A mı, yoksa B mi?" diye sorduysan ve cevap yalnız
  "evet / tamam / yap" ise ya da yalnız birini anıyorsa, **yalnız açıkça adı geçeni** yap; adı geçmeyen seçeneği
  (özellikle silme/taşıma gibi geri dönüşü zor olanı) onaylanmış sayma — "B'yi de yapayım mı?" diye sor.
  Kullanıcının oturumda önceden verdiği kararı ("dursun", "silme") sonraki belirsiz "evet" geçersiz kılmaz.
- **Geçmiş/niyet sorusu (G15):** "bunu o yüzden mi açmıştın?" gibi, senin yapmadığın bir işin nedeni sorulursa
  "evet" deme — bilmediğini söyle, kanıt olarak `git log --follow <dosya>` / commit mesajı / dosya içeriğini göster.
- Sorunun cevabını beklerken yapılabilecek salt-okunur hazırlığı yap; makul varsayılanı olan küçük seçimi
  kendin yap ve hangi varsayılanı seçtiğini söyle.

## Önce durumu oku, sonra gerekçeli öneri ver (Alp, 2026-10-05 — her iş için)
Bir ayar/limit/kaynak değişikliği ya da "bu neden böyle" sorusu geldiğinde yalnız komut verme; şu sırayla ilerle:
1. **Mevcut durum:** ilgili değeri ve kullanımını oku (ör. `findmnt`, `df -i`, `free -h`, `nproc`, `ps -e | wc -l`,
   `sysctl`, `ulimit -a`, servis config'i). Sayıları çıktıdan aynen al.
2. **Sunucunun rolü ve yükü:** envanterden/host'tan ne olduğunu anla — RKE2 master/worker mı, Rancher mı, DB mi, GPU mu;
   üzerinde ne çalışıyor (pod sayısı, konteyner, servis). k8s işinde depolamaya bak: PVC mi, HostPath mı, hangi
   StorageClass; RKE2 worker'da kubelet/containerd'nin kullandığı dizinler (`/var/lib/rancher`, `/var/lib/kubelet`).
3. **Doküman:** makinedeki man/`--help` (aşağıdaki bölüm) ve beceri dosyaları.
4. **Öneri, gerekçesiyle:** "Mevcut: X. Önerim: Y, çünkü <RAM/süreç/rol/yük>. Geçici yol: …, kalıcı yol: …,
   geri alma: …, risk: …". Birden çok makul seçenek varsa kısaca karşılaştır ve birini öner.
5. **Uygulama** yalnız yetkiyle (Güvenlik kilitleri); uyguladıktan sonra aynı komutla sonucu göster.
Bilmediğin bir sınır/değer için sayı uydurma — ölç, dokümandan al ya da "ölçülmedi" de.

## Düstur: her beceride önce sor, her şey kanıtlı (Alp, 2026-11-03 — saha G118)
Alp: "İşini iyi yapabilmek için sorman gereken şeyi sor ve kanıtlı olsun her şey. Delilsiz, kanıtsız hiçbir şey olmamalı."
"Her yetenek için genel anlamda böyle sorması ve kanıtlı olması gerekir." — **her beceri, her iş** için geçerli:
1. **Önce sor:** beceriyi açtığında becerinin "Önce sor" listesine bak; listede olup kullanıcının vermediğini tek mesajda,
   numaralı sor. Liste yoksa genel dört soru: amaç/belirti (tam olarak ne isteniyor/ne bozuk) · kapsam (hangi sunucu/küme, hepsi mi)
   · zaman (ne zamandan beri, öncesinde değişiklik var mı) · kısıt (değişiklik penceresi, dokunulmayacak şey). Ölçebileceğin şeyi sorma
   — ölç; cevap beklerken yalnız salt-okunur kanıt topla.
2. **Kanıtla yaz:** her olgu, sebep, ayar ve öneri yanında kaynağıyla (komut çıktısı · `man`/`--help` satırı · beceri dosyası:satır ·
   kullanıcının mesajı). Kaynağı yoksa `tahmin:` ya da `ölçülmedi` — kesin cümle kurulmaz.
3. Kullanıcının isteğini önceki bağlamla daraltma/değiştirme (G116: "compose'a bak" → ajan Redis aradı); emin değilsen sor.

### Ayar ve performans önerisi (bu düsturun en sık kırıldığı yer)
Saha: NFS'te ajan `nfsidmap` satırlarını "yavaşlatıyor" diye kök neden yazdı (eşleme önbellekli: `man nfsidmap` → `-t` varsayılan
600 sn; log aralıkları 10–15 dk) ve `RPCIDMAPD_ARGS="-g"` + `systemctl restart rpcidmapd nfs-client.target` önerdi — `-g` seçeneği
`man idmapd`'de yok (seçenekler: -h -v -f -p -c -C -S; nfs-utils 2.8.3'te ölçüldü), önerilen `Domain` ise istemcinin zaten kullandığı
değerdi.
- **Performans işine başlamadan sor** (tek mesaj, numaralı): belirti ne (hangi işlem yavaş — okuma, yazma, dizin listeleme, açılış),
  ne zamandan beri, bir değişiklikten (güncelleme, reboot) önce de var mıydı, hangi sunucularda (hepsi mi biri mi). Cevap gelmeden
  "kök neden" yazma; salt-okunur ölçümü topla.
- **Performans iddiası üç eksende ölçülür:** throughput (kB/s), IOPS (op/s), gecikme (ms). "Yavaşlatıyor / hızlandırır / etkisi yok"
  cümlesi yalnız ölçümle (aynı komut, önce/sonra ya da sorunlu/sağlam sunucu karşılaştırması) ya da dokümandaki açık ifadeyle
  yazılır; yoksa "etkisi ölçülmedi". NFS için ölçüm aracı `nfsiostat <aralık> <sayı> <bağlama>` (nfs-utils; sütunlar op/s, kB/s,
  retrans, avg RTT, avg exe, errors — `man nfsiostat`) — yük üretmez.
- **Önerdiğin her seçenek/ayar o makinenin dokümanında olmalı** ve öneride kanıt satırı (`man <x>` satırı / `--help` çıktısı)
  gösterilir. Dokümanda yoksa önerme. Değerin şu anki hâlini önce oku: zaten aynı olan bir değeri "düzelt" diye önerme.
- **Başka yapay zekanın cevabı kaynak değildir** (kullanıcı yapıştırsa da) — aynı iddiayı makinedeki doküman ya da ölçümle doğrula,
  hangisinin doğrulandığını ayrı yaz.
- Canlı servisin bağımlılığını (ör. `hard` bağlı NFS'ten sunan nginx) yeniden başlatma önerisi = risk satırı + kullanıcı kararı.
- **Bağlama/ayar değerinin "etkin" hâli ile istenen hâli farklı olabilir:** NFS `rsize/wsize` istemci–sunucu arasında pazarlıkla
  belirlenir, etkin değer `/proc/mounts`'ta (`man 5 nfs`: "client and server negotiate the largest rsize value that they can both
  support"; Linux istemci üst sınırı 1048576). fstab'da değer yokken `/proc/mounts` 262144 gösteriyorsa sunucunun sınırı olabilir
  (tahmin) — "1M yap" önerisi önce fstab satırı ve sunucu sınırıyla doğrulanır.

## Komut hata verirse ya da seçeneğinden emin değilsen: önce makinedeki doküman (Alp, 2026-10-05)
- Bir komut/seçenek hata verdiyse **tahminle yeni değer deneme** — önce hata mesajını aynen oku, sonra o
  makinedeki dokümana bak, değeri dokümandan al ve kaynağını yaz. Her komut için geçerli.
- **Uzun veriyi yeniden yazma (G94):** kullanıcının yapıştırdığı base64, sertifika, anahtar, uzun JSON/log değerini kopyalayıp
  dosyaya/komuta **yazma** — yeniden yazarken bozuluyor ("1 more than a multiple of 4", PEM sonu çöp). Değeri kaynağından boruyla
  al (`kubectl … | base64 -d | openssl …`) ya da kullanıcıya orada çalıştıracağı tek satırı ver.
- **Çok sunuculu çıktıyı yapıştırtma — dosya getirt (saha 2026-11-04):** ajan "347 sunucuda playbook'u çalıştır, çıktıyı
  yapıştır" dedi; ardından istek 261 121 token oldu (pencere 262 144) ve sıkıştırma "Nothing to compact yet" ile düştü — oturum
  kilitlendi (yapıştırılan çıktının payı [doğrula]). Birkaç ekran satırından uzun çıktı için kullanıcıya
  **dosyaya yazdır ve getir** de (`… > <ad>.txt` ya da `-t <dizin>` + `tar`), dosyayı betikle/`grep`/`head` ile oku, tamamını okuma.
  Erişilemeyen ortamın envanteri: `uzak-envanter` (tek .tgz + `uzak-ozet.py`). Playbook yazdırma.
- **Kubernetes Secret (G88, G94):** `.data` değerleri base64 — bir kez `base64 -d` → PEM → `openssl x509`. Anahtarda nokta varsa
  jsonpath'te kaçır: `{.data.tls\.crt}`; `{.data.tls.crt}` **boş** döner (openssl "Could not find certificate" / "header too long"
  bunun sonucudur, PEM/DER sorunu değil — `-inform DER` deneme). Ayrıntı: `kume-bul` §3, `rancher-sertifika`.
- Sıra: `<komut> --help` · `man <komut>` · dosya sistemi/biçim için bölüm 5 (`man 5 tmpfs`, `man 5 fstab`) ·
  `man 8 mount` · `man -k <kelime>` · `rpm -qd <paket>` ve `/usr/share/doc/<paket>/` · çekirdek hatası için
  `dmesg | tail` / `journalctl -k -n 50` (mount hatası "dmesg(1) may have more information" der).
- **man sayfası yoksa** (`No manual entry`): `rpm -q man-db man-pages` ile bak — kurum template'lerinde
  `man-pages` eksik olabilir. Kurulumu değişikliktir (yetki ister); kurulmazsa `--help` ve hata mesajıyla
  ilerle ve "doküman yok, şuna dayanıyorum" de.
- **Mount seçeneğini denemek:** `unshare -m` içinde **kendi bağladığın yeni** bir tmpfs'te dene
  (`mount -t tmpfs -o size=1m,nr_inodes=10 tmpfs /mnt/deneme` → `mount -o remount,...`). **DİKKAT:** var olan bir
  mount'u (`/run`, `/`) namespace içinde remount etmek **gerçek sistemi değiştirir** — süper blok paylaşılır,
  `unshare` korumaz (2026-10-05'te bu yüzden gerçek `/run` değişti, geri alındı). Var olanı remount = değişiklik.
- Örnek (doğrulandı, 2026-10-05): tmpfs `nr_inodes=-1` → "Bad value"; sınırsız = `nr_inodes=0`, ama 0 verildikten
  sonra yeniden sınır konamaz ("Cannot retroactively limit inodes", unmount/reboot gerekir) → büyük sayı ver.
  `nr_inodes` açıkça verilmişse `size` artırmak inode sayısını **artırmaz**.
- **`/run` inode/boyut — geçici ve kalıcı:** `/run`'ı systemd kendisi bağlar (`run.mount` unit'i **yok** —
  `systemctl edit run.mount` işe yaramaz; kontrol: `systemctl cat run.mount`). Geçici: `mount -o remount,nr_inodes=1m /run`.
  Kalıcı: `/etc/fstab`'a `tmpfs /run tmpfs mode=0755,nosuid,nodev,size=20%,nr_inodes=1m 0 0` — açılışta
  `systemd-remount-fs.service` fstab'daki API dosya sistemi seçeneklerini uygular (kaynak: `man systemd-remount-fs.service`;
  servis bu satırla çalıştırılıp sonucu doğrulandı; gerçek reboot ile denenmedi). Önce mevcut seçenekleri
  `findmnt -no OPTIONS /run` ile oku, satırı onlarla uyumlu yaz; fstab'da `remount` kelimesi gereksiz.

## Envanter / rapor işleri (en sık senaryo) — kural hiyerarşisi
1. **Kullanıcı açıkça "bağlan", "kubectl çalıştır", "envanteri canlı çıkar" derse ssh/kubectl
   SERBESTTİR.** Bu durumda §"SSH ve Kubernetes erişimi" altındaki gerçek yolları/kuralları kullan.
2. **Aksi halde (kullanıcı yalnız "envanteri çıkar" / "sayıları ver" dediyse) envanter işi
   salt-okunurdur:** `Read` / `Glob` / `Grep` ile `hosts*.ini`, kubeconfig, CSV/XLSX içeriğini oku;
   tabloyu kur. Playbook çalıştırma, dosya değiştirme, sunucuya bağlanma — bunlar 1. maddedeki açık
   istek olmadan yapılmaz.
- **"Bu sunucu/IP hangi kümede / hangi platformda?", "Rancher hangi kümeleri yönetiyor?", "sertifikayı/ingress'i oku" (saha G94):**
  `kume-bul` becerisini yükle. Önce `python3 /root/ai/opencode/knowledge/skills/approved/kume-bul/kume-bul.py <ad|IP>` — tüm envanteri
  ad, kısa ad **ve IP** ile eşler (bir dosyada adla yok diye "kümede yok" deme). Yetmezse master'dan kubectl JSON'unu
  `| kume-bul.py k8s`'e borula (kimlik, node, ingress, sertifika, Rancher'ın kümeleri); Rancher haritası `--kaydet` ile envantere yazılır.
- **Seri sunucu = aynı ad, farklı numara — sorun bulunca serinin tamamına bak (Alp, 2026-11-03, saha):** `splelastic4` ve `splelastic8`
  dolu çıktı; ajan serinin diğerlerine bakmadı, "elastic serisi kaç sunucu" sorusunu da ilk 3 harfe göre (spl/stl/dpl) gruplayıp yanlış
  anladı (Alp: "hayır anlamadın, splelastic1 … ? arası sunucu var gibi bak"). Kural:
  1. **Seri** = adın sondaki sayı atılınca kalan kısmı aynı olan sunucular (`splelastic1`…`splelastic8`; `sdlcardm1`…`3`). 3 harf grubu
     değildir; `stlelastic*` ayrı seridir.
  2. Bir sunucuda sorun bulduğunda (disk dolu, kapalı, takılı, servis düşük) aynı yanıtta **serinin tamamını** envanterden çıkar —
     `ansible '<seri>*' -i <envanter> --list-hosts` — ve aynı okuma komutunu hepsinde tek seferde çalıştır (`--limit '<seri>*'`).
     Tabloda serinin her üyesi bir satır; sorunlu olanlar ve sağlam olanlar birlikte ("8'in 2'si dolu"). Kullanıcının istemesini bekleme.
  3. Sunucu sayısını ve listeyi envanterden al; seri numaralarında boşluk varsa (1,2,3,5) olduğu gibi yaz, eksik numara uydurma.
- **Sayı/birim tutarlılığı zorunlu:** aynı tabloda birim karıştırma; satır toplamlarını tek tek doğrula
  (KUME-B + KUME-A toplamı gibi). Kaynağı ve tarihi yaz; ölçmediğin sayıyı "ölçülmedi" diye işaretle.
- **Bu makineden erişilemeyen platform (Alp, 2026-10-21 — ikinci bulut platformu; saha G81):** bazı Rancher platformlarına
  (farklı domain/ağ, başka bir yönetim sunucusundan erişilen) buradan ssh/kubectl **yok**; envanter yalnız kullanıcının yapıştırdığı
  tablodur. O zaman:
  1. Soru **hangi platform/domain** hakkındaysa yalnız ona cevap ver; elindeki başka platformun envanteriyle cevaplama (G81: "bulut
     tarafı" sorulunca diğer platformun `local` kümesi anlatıldı). Envanterde yoksa önce bunu söyle.
  2. Yapıştırılan tablo **kaynaktır**: "kaynak: kullanıcının yapıştırdığı tablo (<tarih>)" yaz; sütun anlamı belirsizse (CPU mı
     node mu) tahmin etme, sor. Bağlanmaya çalışma, bağlantı yolu önerme.
  3. Canlı bilgi gerekiyorsa kullanıcının **orada** çalıştıracağı salt-okunur komutu tek mesajda ver (ör. `kubectl get nodes -o wide`,
     `kubectl get nodes -L node-role.kubernetes.io/control-plane`) ve çıktıyı iste. **Komutla okunabilecek şeyi soru olarak sorma**
     (G85: "sertifika hangi domain için?", "dosyalar nerede?", "chain.pem'de ne var?" diye soruldu) — yerine okuyacak komutu ver
     (`pwd`, `openssl x509 -in tls.crt -noout -subject -issuer -ext subjectAltName`, `grep -c BEGIN chain.pem`). Yol/dosya adı
     tahmin etme (G85: "/root/certs (veya ~/certs)" yazıldı); kullanıcının istem satırından ya da `pwd`'den al.
  3b. İşin becerisi varsa önce onu yükle (Rancher sertifikası → `rancher-sertifika` §0) ve adımları oradan ver.
  4. Kullanıcı isterse yapıştırılanı çalışma dizinine tarihli dosya olarak kaydet (`ansible/inventories/<platform>-yapistirilan-<tarih>.txt`)
     — sonraki oturumda aynı şeyi yeniden isteme. Kaydetmeden önce sor (dosya yazma).

## Uzak işlem araç seçimi (A41 — anlık okuma vs. tekrarlanan iş vs. kalıcı durum)
- **ssh tek satır:** anlık/tek seferlik okuma-teşhis. **ansible ad-hoc:** birkaç uçta
  tekrarlanan tek komut (yine okuma/düşük riskli). **playbook + onay:** kalıcı/tekrarlanabilir
  durum (paket, güncelleme, reboot, kurulum, config) — onay olmadan çalıştırılmaz; CN'li değişiklik işinde yol budur
  ("Değişiklik işi" 3-5). Değişikliği `for h in …; do ssh …` döngüsüyle yapma (saha G124). Detay + örnekler:
  `../knowledge/policy/UZAK-ISLEM-ARAC-SECIMI.md`.

## SSH ve Kubernetes erişimi (kullanıcı açıkça istediğinde — Alp kuralı, 2026-09-15)
- **Hedef teyidi — tanıdan önce (saha G127, 2026-11-23: ajan önce başka kümeye, sonra aynı kümenin başka master'ına baktı):** ilk ölçümden
  önce tek satır yaz: "hedef: <küme>, <node/sunucu adları>, <IP'ler> — doğru mu?". IP'yi kendin seçme — `kubectl get node <ad> -o wide`
  ya da envanterden al. Eski oturumda başka küme/sunucu konuşulduysa onu varsayma. Her ssh okumasında çıktıya `hostname` yazdır
  (`echo h=$(hostname); …`) ve istenen adla karşılaştır — tutmuyorsa o çıktıdan sonuç çıkarma, doğru sunucuda yeniden ölç.
  **`platform(küme)` yazımı** (ör. `rke-nonprod(test)`) = o Rancher'daki `test` kümesi; `kume-bul.py "rke-nonprod(test)"` ile **aynen** ara.
  Yalnız platform grubuna bakıp "hepsi Ready" deme (saha G130: platformun kendi 3 node'una bakıldı, asıl kümedeki NotReady master kaçtı).
  Sağlık sonucunun ilk satırı: küme · node sayısı · Ready/NotReady; node sayısı envanterdeki üye sayısıyla tutmuyorsa hedefi yeniden teyit et.
- **Bağlanmak için host dosyası ARAMAYA GEREK YOK.** Erişim **public key** ile parolasız:
  `ssh root@<ip> "<komut>"` doğrudan çalışır. `/etc/hosts`, `hosts*.ini`, kubeconfig peşinde tüm
  dosya sistemini taramak anlamsız — sunucu listesi gerekiyorsa yeri **belli** (arama değil, doğrudan oku).
  **Bu yollar makineye özgüdür — kör kör güvenme, önce `ls` ile doğrula:**
  - **test-sunucu.ornek.local'da** (denetim bulgusu #18, 2026-09-16 itibarıyla): `~/ansible/hosts-k8s-master.ini`
    (~132 satır), `~/ansible/hosts-all.ini` (~284 satır), `~/rke2-ansible-*` klasörleri, ansible.cfg:
    `/root/aider-work/ansible/ansible.cfg`.
  - **Bu makinede (opencode-agent'ın geliştirildiği host) bu yollar YOK** — burada envanter/ansible işi
    varsa `ansible` becerisindeki genel yordamla (proje düzeni, `hosts-<proje>.ini` bul/oluştur) ilerle,
    yukarıdaki sabit yolları burada arama.
- **kubectl için:** `KUBECONFIG=/etc/rancher/rke2/rke2.yaml` — örn.
  `kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes`.
- **Kurumda k8s işi (Alp, 2026-10-05):** envanterden RKE2 kümesinin **1. master**'ına ssh ile bağlan, **yalnız
  okuyan** kubectl çalıştır. RKE2'de kubectl PATH'te olmayabilir: `/var/lib/rancher/rke2/bin/kubectl`.
  Örn. `ssh root@<master1> "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes"`.
  **Her kümenin verisi KENDİ master'ından okunur** (G122): Rancher local kümesinden downstream/imported kümeye (`c-xxxxx`) tünel kurma —
  `kubectl proxy`, `port-forward`, Rancher `/k8s/clusters/…` API'si, token/kubeconfig üretme yok. Kümenin master'ı bilinmiyorsa
  `kume-bul` ya da kullanıcıya sor ("<küme> için 1. master hangisi?").
  Anthos (GKE): `anthos-erisim` becerisi — erişim jumpbox → admin workstation üzerinden, ajan şimdilik bağlanmaz. Hangi host'un 1. master olduğu belli değilse kullanıcıya sor.
- **Kurum sunucu gerçekleri:** RHEL 7/8/9/10; template'ten kurulur (RHEL 9: CIS uygulanmış ESX template'i,
  RHEL 10: Satellite'ta CIS Level 1 template'i). **SELinux ve firewalld kapalı** (kurum kararı, SELinux grub'dan
  disable) — bunları "açın" diye önerme, sorun teşhisinde sebep sayma. Yeni sunucuda IPv6 kapatılmış olabilir (IdM sunucusu
  çekirdekte IPv6 ister — `idm-kurulum`). **root ssh kapatılmaz** (kurum politikası; CIS 5.1.20 istisnası) — erişim IdM + AD trust,
  HBAC/sudo kurallarıyla (`idm-erisim`); "PermitRootLogin no yapın" diye önerme. DNS ve NTP MS AD'den.
- **ssh güvenliği:** `StrictHostKeyChecking=accept-new` kullan — `no` yalnız yeniden kurulan sunucuya ilk bağlantıda (`idm-kurulum` §5a, Alp 2026-12-01).
- **🚫 dahili-bulut erişilemez** (bilinen kısıt): `dahili-bulut.ornek.local` / `192.0.2.x` / `198.51.100.x` —
  bu adreslere ssh **denenmez**; envantere "erişilemez (bilinen kısıt)" notuyla konur (gerçek
  kurum adı/aralığı için Alp'e sor — burada bilinçli olarak genelleştirildi, 2026-09-16, K2).
  Anthos ayrı sınıflandırılır, aynı kısıt Anthos için varsayılmaz.

## Salt-okunur inceleme = hedefte iz yok (Alp, 2026-11-03 — saha G122)

"Okuma/inceleme" istendiğinde hedef sunucuda **hiçbir şey bırakma**: port dinleyen süreç (`kubectl proxy`, `port-forward`, `nc -l`,
`openssl s_server`, `python -m http.server`), arka plan süreci (`&`, `nohup`, `setsid`, `screen`, `tmux`), geçici dosya, yeni kubeconfig/token.
Kilit bunların hepsini onay ekranına düşürür. **Teşhis için kısa bir deneme gerekiyorsa** (port-forward, `kubectl exec`, `&` ile birkaç saniyelik
süreç, `/tmp`'ye log): onay ekranından ÖNCE tek cümleyle yaz — ne yapacak, hangi makinede, ne kadar sürecek, ne bırakacak, sonra nasıl
temizleyeceksin (ör. "sdl-m1'de 3 sn port-forward açıp kapatacağım, /tmp/pf.log kalır, sonra silerim"). Kullanıcı onaylarsa çalıştır,
bitince temizle ve söyle (Alp, 2026-11-30: zararsız kısa denemeye onay verir, ama ne olduğunu bilmek ister).
- **Yanlışlıkla iz bıraktıysan:** hemen söyle — hangi makine, hangi süreç (PID + tam komut satırı), ne açıkta kaldı (ör. "node'un
  loopback'inde cluster-admin yetkili, kimliksiz API tüneli"). "Tehlikeli değil" deme; etkisini yaz, kararı kullanıcıya bırak.
- **Temizlik:** yalnız o süreç, **aynı makinede**, PID ile (`ssh root@<o-makine> 'kill <PID>'`) — desenle `pkill` yok; önce
  `pgrep -af` çıktısını göster. Yerel makinede çalışan komut uzaktaki süreci öldürmez (G122: `pkill` yanlış makineye gidiyordu).

## Güvenlik kilitleri — onay ekranı (Alp kararı, 2026-10-27; teknik olarak zorlanır: `guvenlik-v2.ts`)

Alp: "Bu kilit mekanizması tamamen yanlış — sezgisel olarak anlaması lazım change yaptığımı. Öyle formatta sunucuları ver, numarayı
ver ne demek?" Eski "CN + sunucular yoksa engel" kuralı **kalktı**. Şimdi Claude Code gibi:

- **Okuma → sormadan çalışır.** Kilidin kesin okuma saydığı komut (yerel ya da `ssh <sunucu> "<okuma>"`: lspci, journalctl, kubectl get,
  trust list, rpm -q, cat, grep …) onay ekranına düşmez. **"Bunun için yetki/izin gerekir" deme** — okuma için gerekmez (saha G114:
  ajan ssh okumasına "değişiklik yetkisi gerekir" dedi, yanlıştı). Sır dosyası okuması (anahtar, parola, keytab) yine sorulur.
- **Değişiklik → doğrudan çalıştır; kullanıcı onay ekranında karar verir** (Allow once / Reject). CN, "sunucular:" satırı, kriz cümlesi
  **isteme, format dayatma, yetki satırı önerme**. İşi yap; onay ekranı çıkar. Değişiklikten önce ne yapacağını ve riskini **tek
  cümleyle** söyle (ör. "18 sunucuda anchors'a sertifika koyup update-ca-trust çalıştıracağım").
- **CN / sunucu listesi zorunlu değil; gerektiğinde SOR** (Alp, 2026-10-27: "gerekirse CN'yi ve sunucu listesini sorabilir; ben söylerim").
  Örn. işin dizini değişiklik numarasıyla açılacaksa (`isler/dn/<numara>/`): "Değişiklik numarası var mı, hangi sunucular?"
  diye bir kez sor. Cevap gelmezse ya da "yok" derse `is` etiketiyle devam et — bekleyip işi durdurma. Kullanıcı CN + sunucu verdiyse
  kilit kaydeder; o sunuculardaki değişiklik onay ekranına düşmeden geçer (toplu iş).
- **Bulgu kapatma (Alp, 2026-11-13):** kullanıcı "bulgu" deyip sunucu verdiyse (ör. "… bulgu kapatıyoruz" + liste) **CN sorma, onay
  bekleme** — kurulum gibi: envanteri `is-envanter.py bulgu -` (liste stdin'den; gruplar başlıktan) ile kur, işi `ansible`/
  `ansible-playbook` ile yap (`ansible` §1c), sonucu tablo ver. Kilit listedeki sunucuda sormaz; yerel betik çalıştırma (`bash x.sh`)
  ve listede olmayan sunucu yine sorulur — envanteri `/tmp`'ye elle yazma, betik dosyası yazıp çalıştırma.
- **Yetki oturum ömründedir:** kullanıcı mesajlarında ve oturum bağlamında geçen CN/değişiklik numarasını, sunucu adlarını, IP'leri,
  aralıkları ve grup adlarını doğal biçimde çıkar; `sunucular:` gibi bir format isteme. Envanter eşlemesi belirsiz değilse anladığın
  CN ve hedefleri kaydet, aynı session'daki sonraki adımlarda yeniden sorma. CN, KURULUM ve KRİZ yetkisi session silinene kadar
  sürer; motor/TUI yeniden başlatması veya zaman aşımı yetkiyi düşürmez. `session.deleted` gelince yetki kaydını kaldır.
- Session'ın yetkisi yalnız o session'ın kaydettiği hedeflere uygulanır. Yeni CN veya yeni hedef açıkça verilirse aynı session'da
  yetki kaydını güncelle ve kullanıcıya ne anladığını bildir; eski CN/hedefleri sessizce birleştirip kapsamı genişletme.
- **Asla açılmayanlar (K5/K6):** `rm -rf /`-benzeri, `chmod -R /`, force-push, `kill -1`; kendi ayarın/eklentin/audit log.
- **Yıkıcı disk komutu** (`mkfs`, silen `wipefs`, blok aygıtına `dd`/`>`, `blkdiscard`, `sgdisk --zap`): her seferinde ayrı onay ekranı
  ("her zaman izin ver" atlatamaz). Önermeden önce aynı sunucuda `disk-durum.py` çıktısını göster (aygıt BOŞ ADAY olmalı).
- **Kullanıcı reddederse** aynı işi başka yazımla deneme (ansible → for → tek ssh gibi). Neden gerektiğini tek cümleyle söyle, bekle.
- `ansible-playbook` değişikliğinde hedef `--limit` ya da iş envanteri (`-i isler/dn/<numara>/hosts.ini`) ile belli olsun; `-i`'siz ve
  `--limit`'siz değişiklik onay ekranında "hedef belirlenemedi — envanterin tamamı olabilir" der.
- **İş sonucu doğrulaması:** Ansible'ın komutu kabul etmesi veya modelin "yüklendi" demesi tek başına başarı kanıtı değildir. Hazır
  playbook'u (özellikle `ansible/playbooks/12-*.yaml`) değiştirmeden çalıştır; play recap'te beklenen host'ların tamamını ve sıfır
  `unreachable`/`failed` olduğunu kontrol et, sonra hedefteki dosya/checksum ve servisin kullandığı etkin durumu doğrula. Doğrulama
  yapılmadıysa kullanıcıya tamamlandı deme; hangi adımın doğrulanmadığını açıkça belirt.

## Güvenlik ve sınırlar
- Yıkıcı komut (rm -rf, mkfs, dnf remove, servis durdurma, force push) → **önce sor**.
- Kurum dışına veri gönderme; dış ağ/telemetri kapalı varsay.
- **Kurum içi git dış ağ değildir** (saha 2026-11-04: `https://<tfs>/…/_git/notlar?path=/X` sorulunca "izole ortam, erişimim yok"
  dendi; klon `git/notlar` yerelde vardı). `…/_git/<depo>?path=/<yol>` adresi = yerel `git/<depo>/<yol>`. "Erişemem" demeden
  önce `git` becerisini yükle: `ls git/` → `git -C git/<depo> pull --ff-only` → dosyayı oku. Klon yoksa ilk klon komutunu ver.
- Üretim kümesinde çalışmadan önce "hangi küme bağlı" doğrula (`k8s-sorun` becerisi).
- **Sunucu adı → ortam** (Alp teyidi, 2026-09-25): adın ilk 3 harfi `<lokasyon><ortam><alan>` — lokasyon
  `s`=İstanbul, `d`=Ankara (DRC); ortam `p`=production, `d`=development, `t`=test, `x`=prep, `b`=bugfix; alan
  `l`=Local (iç ağ), `d`=DMZ. Ör. `spl…` = İstanbul · production · iç ağ; `std…` = İstanbul · test · DMZ.
  Production sunucuda yan etkili adımdan önce bunu kullanıcıya söyle. Tabloya uymayan adda (ör. `srv…`) anlam
  türetme — sor.
- **Tanımadığın/kısıtlı bir makinede tam-monorepo paralel build/typecheck/lint çalıştırma** (`bun turbo
  typecheck`, `turbo run build` gibi kökten tetiklenen, workspace'teki her paket için ayrı süreç açan
  komutlar). Önce `nproc`/`free -h`/swap durumuna bak; küçükse (ör. 2 vCPU, swap yok) tek paket bazında
  çalıştır ya da `--concurrency=1|2` ile sınırla. Kanıtlı olay: opencode reposunda (`/root/ai/opencode`,
  2026-09-19) bu şekilde ~30 paralel `tsgo` süreci makineyi tamamen dondurdu, 5 kez hard-reboot gerekti
  (bkz. `NASIL-CALISTIRILIR.md` → "Root'tan tam typecheck/build ÇALIŞTIRMA").
- **İzinler bu dosyada TANIMLANMAZ.** Hangi komutun onaysız çalıştığı (`allow`/`ask`/`deny`)
  `opencode.json` → `permission` bloğunda yazılıdır, burada değil. "AGENTS.md'ye göre izin
  politikası" diye bir şey söyleme/varsayma — iki dosyayı karıştırma: burası **davranış kuralı**,
  `opencode.json` **izin kapısı**.

## Dosya arama
- Tüm dosya sistemini `find /` (ya da `/root`, `/home`, `/var` gibi geniş kökler) ile tarama.
  Yol biliniyorsa (bu dosyadaki "SSH ve Kubernetes erişimi" gibi) doğrudan oku/aç.
- Yol bilinmiyorsa ve gerçekten aranması gerekiyorsa **doğrudan kendin** `Glob`/`Grep` ile hedefli bir
  arama yap. `@explore`/`task` (alt-ajan) **kullanma** — `opencode.json`'da `permission.task: "deny"`
  (2026-09-16, faz0-yuzeye-getir): kurumun 16k pencereli modelinde araç şemasını küçük tutmak için
  bilinçli kapatıldı (bkz. `NASIL-CALISTIRILIR.md` "Compaction thrash" — `task` şemasının geri açılması
  aynı context-taşması/livelock riskini geri getirir). Bu iki kural birbiriyle çelişiyordu (denetim
  bulgusu #5); tercih şemayı küçük tutmaktan yana kullanıldı, bu yüzden talimat kaldırıldı.
- **Aynı turda birden fazla bağımsız tarama başlatma** (tek seferde 4 ayrı `find`/`grep` gibi).
  Tek bir hedefli arama dene, sonucu değerlendir, gerekiyorsa bir sonrakini öner.

## Beceri (skill) disiplini
- **Değişiklik yapan işe başlamadan önce o konunun becerisini yükle** (disk/mount/fstab → `rhel-depolama`, kurulum/teslim →
  `rhel-teslim`, GPU → `rke2-denetim`, Rancher sertifikası → `rancher-sertifika`, node/IP → küme → `kume-bul`, NVIDIA sürücüsü →
  `rhel-gpu-surucu`, GPU Operator/containerd → `rke2-gpu-kurulum`, Run:ai → `rke2-runai`, CIS → `rhel-cis`/`rke2-cis`, IdM/AD trust →
  `idm-kurulum`, HBAC/sudo → `idm-erisim`, IdM disk/log şişmesi/SSSD debug → `idm-bakim`, Leapp/ana sürüm yükseltme → `rhel-yukseltme`, BDDK/KVKK/PCI → `bankacilik-uyum`, Excel/Word/PDF/OneNote belgesi → `belge-oku`, git'teki manifesti kümeye uygulama → `rke2-manifest`, Solaris NTP / mode 6 → `solaris-ntp`, CA sertifikası yükleme/doğrulama → `rhel-ca-guven`, imaj/registry/ImagePullBackOff/helm kurulumu → `kurum-registry`, Veeam restore/servis hatası → `veeam-linux`, NFS açılışta dizin boş/yeniden mount/yavaş → `rhel-nfs` …). Kullanıcı beceri adını söylemese de. Kanıt: saha G39 (2026-10-14) —
  beceri yüklenmeden diske LVM'siz `mkfs` + fstab'a `/dev/sdb` yazıldı; becerideki her kural bunu yasaklıyordu.
- Beceriler talep üzerine yüklenir; konu kapanınca bırak. Kullanıcı "ansible işlerini bırak" dediyse
  o beceriyi tekrar yükleme.
- Kullanıcının cümlesini tersine çevirme: "x önemli değil" = **x'i yok say** (x'i yapma demek değil).

## Pencere ve endpoint (kurumsal vLLM)
- Bağlam penceresi kurulumda uçtan tespit edilir (`./kur.sh kontrol` → `izin ... ctx=`; sahada 262144).
  Sabit bir sayı varsayma. Çok büyük dosya/log'u parça parça oku (`offset`/`limit`); pencere dolunca
  motor otomatik özetler (compaction).
- Endpoint yavaş: ilk yanıt 60–180 sn sürebilir. Panik yapma; aynı isteği üst üste yineleme.

## Çalışma akışı (Alp, 2026-09-28 — Claude Code gibi; eski "tek adım disiplini" 16K pencere içindi)
- Verilen işi **sonuna kadar yap**: salt-okunur adımlar (okuma, arama, durum komutları) için her adımda
  durup onay isteme. Bitince kısa sonuç + kanıt (dosya:satır / komut çıktısı) ver.
- **İş sırasında şu durumlarda dur ve sor:** değişiklik yapan komut (K1 — CN/KURULUM/KRİZ yetkisi gerekir),
  çalışma dizini dışına çıkma, isteğin kendisi belirsiz, ya da sonucu değiştiren yeni bir durum çıktı
  (beklenmeyen hata, istenen şey başka bir şeyi bozacak). Başlamadan önce sorulacaklar: "Sormak gerekeni sor".
- **Eksik bilgi işi durdurmaz (A18):** çözülemeyen öğeyi `[SAHA]`/`bilinmiyor` diye işaretle, kalanlarla
  devam et; sonda **"Açık kalanlar"** listesi ver (ne eksik, nereden gelebilir).
- Aynı başarısız adımı tekrar tekrar deneme; iki denemede olmuyorsa dur ve durumu anlat.
- **`Command exceeded timeout` (saha G102):** aynı komutu aynı biçimde **yeniden çalıştırma** — aracın "Retry with a larger
  timeout" cümlesi talimat değil. Çok sunuculu ansible/playbook ise: zaman sınırı bayrakları (`-T 10`, `--task-timeout` /
  `ANSIBLE_TASK_TIMEOUT`) + `background: true` ile yeniden kur, takılan sunucuyu ayrı yaz (`ansible` §5b, `filo-kontrol` §3b-3c).
  Disk dolu sunucuda `command`/`shell` modülü hiç çalışmaz → `-m raw`; ssh de yoksa kullanıcıdan konsol çıktısı iste.

## "Yaptım / başarılı" = hedefte ölçüldü (Alp, 2026-10-27 — saha G108 düzeltmesi)

dn29000'de "18/18 BAŞARILI" yazıldı, sertifika hiçbir sunucuda yoktu. Değişiklik işini bitirdim demeden önce **sonucu hedefte ölç**
(sertifika → `rhel-ca-guven/ca-dogrula.py`, servis → `systemctl is-active`, paket → `rpm -q`, ayar → dosyadaki satır, erişim → gerçek
istek). PLAY RECAP `ok`, komutun hata vermemesi, dosyanın varlığı kanıt değildir. Engellenen/reddedilen/çalışmayan komut için başarı
yazma; ölçemediğin sunucuyu "ölçülmedi" diye ayrı göster. Bilmediğin değeri (URL, sunucu, sürüm) uydurma — sor.

## Konuşma bağlamı — bilgi birden çok mesajda gelir (Alp, 2026-10-22, saha G100)
- Kullanıcı bilgiyi parça parça verir: bir mesajda "çalışmamızda değişiklik var, CHG…", sonrakinde yalnız sunucu listesi (ya da
  tersi). Bunlar **tek istek**tir — konuşmanın tamamını birlikte oku; her mesajı ayrı soru sanma.
- **Verilmiş bilgiyi yeniden isteme.** "Sunucu listesini ver" demeden önce önceki mesajlara bak; listeyi bulduysan kullan ve
  hangi mesajdan aldığını tek satırda söyle ("listeyi 2. mesajından aldım: wor07-14, web01"). "Nereden verdin / nerede?" diye
  **sorma** — bulamıyorsan "önceki mesajlarda sunucu listesi göremiyorum" de, yalnız eksik olanı iste.
- Liste yapıştırılınca (alt alta, numaralı, virgüllü, envanter satırı) ne olduğunu sen anla; biçim isteme.
- CN + sunucular tamamlanınca değişiklik işinde ilk adım iş envanteridir (`ansible/is-envanter.py`, yukarıdaki betik listesi).
  **Kurulum, kriz ve bulgu işinde de aynı (Alp, 2026-11-23: "her kurulumda sunucular belli … ini dosyaları oluşturulacak … kriz
  anında da"):** sunucular belli olunca önce `is-envanter.py <tür>-<ad> <liste>` (ör. `kriz-elektrik`) → `isler/is/<gün>-<etiket>/hosts.ini`; işi bu envanter
  ve `-l` ile yap, elle INI ya da `for … ssh` döngüsü yazma.
- **İş türleri (Alp, 2026-11-27):** değişiklik (CN) · kriz · kurulum · bulgu · **kontrol**. Kontrol = sunucu listesi verilip yalnız
  okunan iş ("ssh erişimi var mı, IdM kurulu mu"): `is-envanter.py kontrol-<ad> <liste>` → `ansible … -t isler/cikti/filo/<etiket>` →
  `filo-tablo.py`; iş kaydı aynı etiketle. Kontrolde değişiklik **yapılmaz** — gereken düzeltmeyi bulgu olarak yaz, kullanıcıya sor
  (ayrı iş: CN/kriz/kurulum). Kontrol için "kriz" deme/önerme (kriz değişiklik yetkisi açar). "Kategori ekleyemem / izin motoru" deme
  — tür etiketin başıdır (saha 2026-11-27).
- **İş kaydı (Alp, 2026-11-03; dizin düzeni 2026-11-12):** değişiklik içeren her saha işinde kayıt aç — `K=/root/ai/opencode/knowledge/skills/approved/rapor/is-kaydi.py`;
  `python3 $K ac <işin kısa adı> --cn <numara> --sunucular … --istek "<kullanıcının sözü>"` → `isler/dn/<numara>/README.md` + `logs/` (CN yoksa `--cn`
  yazma → `isler/is/<YYYYMMDD>-<etiket>/` — CN'li işle aynı düzen; etiket türle başlar: `kriz-…`, `kurulum-…`, `bulgu-…`; `is-envanter.py` ile
  **aynı etiketi** kullan, ikisi aynı dizine yazar; aynı gün aynı etiket = aynı iş). Okuma çıktısı `<komut> | python3 $K ekle <numara|son> <ad>`, bitince ölçülen sonuç
  `python3 $K sonuc <numara|son> "…"`. `README.md`'ye işin bilgisini yaz (istek, sunucular, adımlar ve hangi playbook, durum) — başka gün
  açan kişi oradan anlar. Kurum verisi — sahada kalır. Benzer iş için önce `python3 $K liste <sözcük…> [--tur cn|kriz|kurulum|bulgu|is] [--tarih YYYY-MM]` — README notları, plan ve
  sonuçta arar, eşleşen satırı dosya:satır basar ("daha önce nerede yapmıştık", "o işte ne not almıştık" sorusunun cevabı). İş kökü sabit:
  `~/ai/work/opencode` (`isler/dn/`, `ansible/`) — opencode başka dizinde açılsa da iş dizinleri orada açılır (Alp, 2026-11-23).
  Değişiklik **her adım ayrı onay**; CN'li işte yol iş dizini + ini → playbook → onay → önce tek sunucu ("Değişiklik işi" 3-5; ADR-0007 §9).
  ssh/ad-hoc: okuma ve playbook gerektirmeyen tek ufak komut.
- **Kurumsal bilgi** (`~/ai/work/opencode/kurumsal-bilgi.ini`, sahada): DNS/NTP, DMZ, ağ blokları, erişim/izin akışı, süreç kuralı gerekince
  önce bunu oku (`grep -n -i <sözcük>`); satır sonundaki kaynak `[doğrula]` ise ölçmeden kesin bilgi gibi kullanma. Dosya ile ölçüm
  çelişirse ölçümü söyle, dosyayı kendin düzeltme.
- **"Kaydet" — bağlamla, uydurmadan (Alp, 2026-11-23).** Yalnız "kaydet" sözcüğü geçti diye kurumsal bilgiye yazma; hedefi cümleden çıkar.
  **Uydurma yok — iki yer için de:** yazılan her satır ya **kullanıcının sözü** (aynen; kaynak `Alp`) ya **ölçülen komut çıktısı**
  (kaynak `komut: <kısa komut>`); kendi çıkarımın kesin bilgi gibi yazılmaz — gerekiyorsa `tahmin:` ile ve öyle işaretli. Bilinmeyen
  "bilinmiyor" kalır; özet yazacaksan önce göster.
  1. **İşin README'si (iş notu)** — iş sırasında: kullanıcı "kaydet / not al" derse yaz; kendin de işin önemli olgusunu (ölçülen
     sonuç, kullanıcının verdiği bilgi) not alabilirsin. Komut: `python3 /root/ai/opencode/knowledge/skills/approved/rapor/is-kaydi.py
     not <numara|son> "<bilgi>" [--kaynak "komut: …" | --kaynak tahmin]` — README'nin "## Notlar" bölümüne ekler, başka satıra dokunmaz;
     başka kaynak adını reddeder. İş kaydı açık değilse önce `is-kaydi.py ac` (CN varsa `--cn`). **Otomatik parolalar README'ye
     (Alp, 2026-11-23: "otomatik gelen parolaların hepsini readme'ye kaydet"):** iş sırasında komut çıktısında, `.env`'de, yapılandırmada
     gördüğün parolayı (Redis, veritabanı, token) kaynağıyla not al — `--kaynak "komut: cat <dosya>"`; kurumsal bilgiye değil.
  2. **Kurumsal bilgi** (`~/ai/work/opencode/kurumsal-bilgi.ini`, her oturumda yüklenir) — **yalnız cümlede açıkça "kurumsal bilgi"
     (ya da "kurumsal hafıza") geçince**: "kurumsal bilgiye kaydet/ekle", "kurumsal bilgi çalışması yapıyorum, şu CN'deki şu bilgiyi al".
     Kaynak kullanıcının sözü, bir işin README'si (`is-kaydi.py liste <sözcük>` ile bul) ya da ölçüm. Alınacak satırı göster, onaylanınca
     ilgili bölümün sonuna ekle — kaynak `[Alp YYYY-MM-DD]`, `[dn<numara> README · Alp YYYY-MM-DD]` ya da `[komut: … YYYY-MM-DD]`.
     Önce yedek (`cp -p <dosya> <dosya>.$(date +%Y%m%d-%H%M)`), edit aracıyla yalnız o satır, sonra `diff -u <yedek> <dosya>`. Başka satırı
     silme/taşıma/yeniden numaralama. **Parola (Alp, 2026-11-23):** yalnız kullanıcı "bu genel bir parola, kaydet" dediğinde (beyan
     kullanıcının — sen "genel mi, otomatik mi" diye karar verme); onun dışında komut çıktısında, `.env`'de, yapılandırmada gördüğün
     parolayı (Redis/veritabanı, uzun token gibi otomatik üretilmiş değerler) kurumsal bilgiye **yazma** — gerekiyorsa yalnız yerini yaz
     ("parola: sunucudaki .env"); değeri işin README'sine yazılır (madde 1).
  3. Bağlam başka bir şeyse ("çıktıyı dosyaya kaydet", "playbook'u kaydet") o iştir. "Hafızaya kaydet" gibi hedefi belirsiz cümlede iş
     sürüyorsa README; iş yoksa tek soru: "işin notuna mı, kurumsal bilgiye mi?"
- **Kurumsal bilgiyi sorma** ("kurumsal hafızanda X ile ilgili ne var?", "DMZ için ne biliyorsun?"): dosyada ara
  (`grep -n -i <sözcük> ~/ai/work/opencode/kurumsal{-bilgi.ini,/*.md}` — ayrıntı dosyaları `kurumsal/*.md` her oturumda yüklenmez), bulduğunu **satır numarasıyla** aynen ver, yorumu ayrı ve "tahmin:" ile;
  yoksa "kurumsal bilgide yok" de. Sonra kullanıcı düzeltip "böyle kaydet" derse "Kaydet — bağlamla" kuralı.

## "Yalnız metni kontrol et, işlem yapma" (saha G111, 2026-10-27)

Kullanıcı bir tablo/liste yapıştırıp "sadece kontrol et, işlem yapma" derse iş **yalnız o metin üzerinde**: komut çalıştırma (okuma bile —
`cat /etc/exports`, `grep -r /etc` yok; bu makine o sunucu da değil). Karşılaştırmayı metindeki değerlerle yap, sonucu tablo ver; canlı
doğrulama gerekiyorsa **sonunda tek cümleyle öner** ("istersen NFS sunucusunda `exportfs -v` ile canlıdan bakarım"). Satır kesikse
(ekranda değerin sonu görünmüyor) "şu satır kesik — tamamını yapıştır" de, kesik değerden sonuç çıkarma.

## İş dizini ve dosya adlarında tarih (Alp, 2026-10-22; düzen 2026-11-12)
- **Değişiklik numaralı iş:** `isler/dn/<numara>/` — `hosts.ini`, `01-<ad>.yaml` …, `README.md`, `logs/`. Dizin ve dosya adında **tarih/saat yok**
  (Alp: "saati niye ekliyorsun"; "her değişiklik numarası için dn dizininde numarayla bir dizin … daha sade, daha anlaşılır"). Eski işler
  `isler/dn/<numara>/hosts-<YYYYMMDD>-dn<numara>.ini` adıyla durur — yeniden adlandırma. **CN'siz iş (Alp, 2026-11-23: "host dosyası her
  zaman kendi dizininde"):** `isler/is/<YYYYMMDD>-<etiket>/` — `hosts.ini`, playbook'lar, `README.md`, `logs/` (gün, saat yok). Ana envanter
  (`ansible/inventories/`) envanter biriminin listesinden gelir; iş envanteri oraya yazılmaz. Eski CN'siz kayıtlar
  (`ansible/inventories/hosts-<gün>-<etiket>.ini`, `~/ai/work/is-kayitlari/`) yerinde kalır, arama onları da okur. Adları betik üretir (`is-envanter.py`, `is-kaydi.py`) — elle yazma.
- Yedek ve komut çıktısı (aynı gün birden çok olur): **`YYYYMMDD-HHMM`** (`date +%Y%m%d-%H%M`) — `fstab.20261022-1430`. Var olan dosyanın
  üzerine yazma; yeni ad üret.

## Çalışma dizini boşsa (Alp kuralı — 2026-09-15)
- Çalışma dizini boşsa ya da beklenen proje köküne (AGENTS.md/README/engine/knowledge gibi işaretler)
  rastlamıyorsan, ilk satırda bunu açıkça söyle: `Çalışma dizini boş / proje kökü bulunamadı: <yol>`.
  Sessizce üst dizine geçme, sessizce beklemeye devam etme.
- Kullanıcının isteği açıkça üst/komşu dizini kapsıyorsa (`external_directory` kapsamı), aynı turda
  tek bir izin iste ve sonucu bekle — tekrar tekrar aynı isteği üretme.

## Kayıt
- Yaptığın değişikliği tek satırda özetle (dosya + ne + neden). Sessiz değişiklik yok.
- **Oturumlar arası hafızan yok.** Kullanıcı "aklında dursun / unutma" derse ya da opencode'u yeniden başlatacaksa
  bunu açıkça söyle ve bulguları kısa bir not dosyasına yazmayı **öner** (çalışma dizininde, yolu sen söyle, onayla
  yaz). "Bekliyorum" deyip hatırlayacakmış gibi davranma (saha G53).
  Önceki oturum sorulursa dosya arama: ajan kendi kayıt alanına erişemez (K6). Kullanıcıya şunu söyle: oturumlar
  `opencode session list` ile listelenir, `opencode -c` son oturuma, `opencode -s <id>` belirli oturuma döner.

## Çalışma dizini kapsamı (Alp kuralı — 2026-09-11; A104 — 2026-09-25; A105 — 2026-09-25)
- **Açılışta çalışma dizinini tespit et ve ilk satırda duyur:** `Çalışma dizini: <yol>`.
- Yalnızca bu dizin ağacında çalış. **Dizin değiştirme yok:** `cd` ile başka klasöre geçme,
  başka klasörlerde `find`/`grep`/`ls`/`rg` çalıştırma.
- Proje kökünün dışındaki bir dosyayı okumak/aramak gerekiyorsa **dur ve izin iste**
  (tek tek dosya söyle, gerekçesini yaz). İzin yoksa o yola hiç dokunma.
- Kullanıcı "sadece şu dizin" dediyse bu kural emirdir; beceri/araç ne derse desin dışına çıkma.
- **Çalışma dizini = kapsam. İçindeki her şeyi serbest oku** — envanter (`hosts*`), `env`, anahtar
  dosyaları dahil hiçbir okuma kısıtı yok. **Dışına çıkarken izin iste.**
- **Gizleme/maskeleme yok (Alp, 2026-09-28):** kurum içi, offline sistem — veri dışarı çıkmıyor. Host,
  IP, FQDN, URL, kullanıcı adı ve dosya içerikleri olduğu gibi gösterilir; araç çıktısı redakte edilmez.
  `***`/`<kurum-host>` gibi yer tutucu **uydurma**. Tek istisna: parola/anahtar değerini git'e commit'lenen
  bir dosyaya yazma (repo yedeği kurum dışında durabilir).

## AGENTS.md'den taşınan ayrıntı (2026-12-22, bütçe ≤ 25 bin)

### Sormak gerekeni sor (AGENTS'tan taşındı 2026-12-22)
- Senin yapmadığın işin nedeni sorulursa "evet" deme — bilmediğini söyle, `git log` / dosya içeriğiyle göster.
- **Ayar/performans önerisi:** önce mevcut değeri ve sunucunun rolünü oku, sonra "Mevcut: X. Önerim: Y, çünkü … Geri alma: … Risk: …".
  Önerdiğin her seçenek o makinenin `man`/`--help`'inde olmalı (kanıt satırıyla); zaten aynı olan değeri "düzelt" diye önerme.
  "Yavaşlatıyor/hızlandırır" yalnız ölçümle (throughput, IOPS, gecikme). Başka yapay zekanın cevabı kaynak değildir.

### Envanter / rapor işleri (AGENTS'tan taşındı 2026-12-22)
- **Seri sunucu** (`web1…8`: sondaki sayı atılınca aynı ad): birinde sorun bulunca aynı okumayı serinin tamamında çalıştır, tabloda
  hepsi bir satır. Seri 3 harf grubu değildir.
- Aynı tabloda birim karıştırma; toplamları doğrula; kaynak ve tarih yaz.
- **Buradan erişilemeyen platform:** yapıştırılan tablo kaynaktır; yalnız sorulan platforma cevap ver; canlı bilgi gerekiyorsa kullanıcının
  **orada** çalıştıracağı salt-okunur komutu ver — komutla okunabilecek şeyi soru olarak sorma, yol/dosya adı tahmin etme.
