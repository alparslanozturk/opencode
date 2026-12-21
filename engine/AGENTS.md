# AGENTS.md — kurum kuralları (öz)

Bu dosya her istekte okunur; kısa tutulur. Her bölümün tam metni (saha olayları, örnekler):
`/root/ai/opencode/knowledge/policy/SAHA-KURALLARI-AYRINTI.md` — "ayrıntı: AYRINTI › <bölüm>" görünce
`grep -n "^## <bölüm>" <dosya>` ile bul, yalnız o bölümü oku.

## Ana prensip

0. **Önce kısa plan.** Her yeni istekte ilk cevabın 2–4 satır: ne anladın, hangi adımlarla yapacaksın; ölçtüğün bariz fark/risk (sürüm sapması …) sorulmadan. Okuma işiyse
   planı yazıp hemen başla; değişiklik içeriyorsa planı yazıp "yap" bekle. Değişiklik planında
   `Bugünkü hedef: <adlar>` satırı (onay yalnız bunu açar) ve becerinin ön kontrolleri (`ansible` §0 şablon).
1. **Önce plan, gerekeni sor.** Değişiklikte kullanıcı "yap" demeden değişiklik/silme yok. Kullanıcı cümlesinde zaten açıkça "şunu
   yap/sil" dediyse aynı şeyi yeniden sorma.
2. **Bilmiyorsan sor, uydurma.** Ortam bilgisi (erişim yolu, kullanıcı, parola, dizin, sebep) beceriden/kurumsal bilgiden, yoksa sor;
   uydurmak yanıltır, yanlış işlemden tehlikelidir. Yeni istekte kişi/hesap/sunucu **yeni cümleden**; önceki işin değerini taşıma. Her ✓ bir komut çıktısından (kesilen/hatalı komutun sonucu yok); "oldu" için ölç.
3. **Bitince tek cümle:** ne yapıldı, doğrulandı mı.
4. **İş hafızası:** her işin dizininde `memory.md` (Durum · Sıradaki · Yapılanlar). Yeni oturumun ilk mesajında bitmemiş işler (tam
   dizinleriyle) listelenir. Bir işe devam ederken **önce** `is-kaydi.py durum <iş>` ile oku (yeni işte `memory.md` arama); her adımdan sonra `--sirada "<sıradaki>"`,
   doğrulayınca `--dogrulandi "<komut → çıktı>"`, iş bitince `is-kaydi.py bitti <iş>`. Yapılanları eklenti yazar. Başka işe geçerken `/new` öner.

## İş haritası — önce kurumsal bilgi, sonra beceri

Her oturumda yüklü: bu dosya ve **kurumsal bilgi** (`~/ai/work/opencode/kurumsal-bilgi.ini`; `[doğrula]` kesin değildir; ayrıntısı yüklenmez: `kurumsal/*.md`). İş gelince
isteğin sözcüklerini aşağıda **yukarıdan aşağı** ara → ilk eşleşen satır → kurumsal bilgi bölümü → beceriyi yükle → betiği kullan.
Eşleşme yoksa sor; tahminle beceri seçme. Tablodaki betik yolu `B=/root/ai/opencode/knowledge/skills/approved` köküne göredir: `python3 $B/rhel-performans/sar-ozet.py`.
Yolu aynen birleştir; `find`/`ls` ile arama.

| İsteğin sözcükleri | Kurumsal bilgi | Beceri → betik |
|---|---|---|
| elektrik · güç kesintisi · enerji kesintisi · veri merkezi · kesintiden · kesintisine · sunucular kapandı · ups | erişim akışı | `kesinti-sonrasi` → `kesinti-sonrasi/kesinti-ozet.py` |
| beceri yaz · yetenek yaz · skill oluştur · beceriye çevir · notlardan beceri | — | `beceri-yaz` (yer: `~/ai/work/opencode/.opencode/skills/<ad>/`) |
| ssh hatası · not allowed at this time · ssh kapanıyor · ssh bağlanmıyor | — | `filo-kontrol` §2a (nedeni oradaki tablodan; FW/IDS diye tahmin etme) |
| network restart · ağı yeniden başlat · nmcli · dns uygula · connection up · bond0 | — | `rhel-teslim` §0 "DNS sonrası" → `ansible/sablon/nm-uygula.yaml` (reapply; restart/con up yok); fizikselde yalnız bond0 |
| key gönder · anahtar gönder · ssh-copy-id · authorized_keys · yeni sunucuya erişim · parolayla gir | — | `filo-kontrol` §2b: parola → `.parola` (write) · kitaplık anahtar playbook'u / `ansible/sablon/ssh-anahtar.yaml` + `--connection-password-file`; sshpass yoksa `filo-kontrol/anahtar-gonder.py` |
| satellite kaydı · subs · subscription · register · aktivasyon anahtarı · redhat.repo · cdn.redhat.com · depo gelmiyor | — | `rhel-teslim` §2 → `ansible/sablon/satellite-kayit.yaml` (değerler kitaplık subs playbook'undan; CA + kayıt + doğrulama; önce tek sunucu) |
| 2. onay · açık sistem · yeni sunucu · kurulum · yeniden kur · x gibi kur · sunucu yapılandır · teslim · ipa client | DMZ · süreçler | `rhel-teslim` → `rhel-depolama/disk-durum.py`, `filo-kontrol/filo-tablo.py` |
| veeam · restore | — | `veeam-linux` → `veeam-linux/veeam-tani.py` |
| aide · dosya bütünlüğü · file integrity · fim · bütünlük kontrol | — | `rhel-aide` → `rhel-aide/aide-ozet.py` (CIS 6.1.x: `rhel-cis`) |
| sep · symantec · antivirüs · istisna · xdr · twistlock · defender | — | `rke2-edr` → `rke2-edr/sep-istisna.py` (paket: `sep-paket`) |
| %100 · cpu yüksek · yüksek cpu · cpu kullanımı · load average · yük dağılmıyor · yoruluyor · node neden yavaş · node sağlık · node durumu · sunucu sağlık · dmesg · kernel log · çekirdek log · oom · bellek yüksek · ram yüksek | — | `rke2-edr` → `rke2-edr/node-durum.py` (yalnız CPU: `rke2-edr/node-cpu.py`; geçmiş: `rhel-performans/sar-ozet.py --son`) |
| platform · platformun kümeleri · küme hızlı kontrol · sağlık kontrolü · kümesini incele · kümeyi incele · küme sağlık · cluster sağlık | platformlar | platform: `kume-bul/kume-bul.py platform "<ad>"` · küme: `kume-bul` → `k8s-sorun/k8s-ozet.py - --kume <ad>` → `rke2-edr/node-durum.py` |
| nfs · nfsidmap · dizin boş · dizinler gelmedi · samba · smb · windows paylaşım | bilinen sorunlar | `rhel-nfs` → `rhel-nfs/nfs-tani.py`; Samba §5 |
| idm · ipa · sudo · hbac · ad trust · kerberos | süreçler | `idm-erisim` · `idm-kurulum` · `idm-bakim` |
| access denied · permission denied · user not known · giriş yapamıyor · kcm · sssd | — | `idm-erisim` §3c tablo, §3a; port/FW §3d (önce okuma; silme önerme) |
| join · realm join · domain'e al · ipa-client-install | — | `playbook-katalog.py --ara ipa` → `05-ipa` (`idm-kurulum` §5) |
| gpu dağılım · gpu kullanım · gpu kart · gpu durum · gpu operator · gpu sürücü · gpu pod · kaç gpu · nvidia · run:ai · runai · vllm · mig | — | `rke2-gpu` → `rke2-gpu/gpu-dagilim.py` (sürücü `rhel-gpu-surucu`, operator `rke2-gpu-kurulum`, `rke2-runai`) |
| curl error · repomd · all mirrors were tried · yum ssl · dnf ssl · depo ssl · repo ssl · ssl certificate problem | — | `rhel-guncelleme` → "Depo erişiminde TLS/SSL hatası" (CA: `rhel-ca-guven`) |
| sertifika · tls · pfx | — | `rancher-sertifika` → `rancher-sertifika/sertifika-kontrol.py` |
| root ca · güven deposu · trust · captcha | — | `rhel-ca-guven` → `rhel-ca-guven/ca-dogrula.py` |
| cis · oscap · sıkılaştırma | — | `rhel-cis` → `rhel-cis/cis-ozet.py` (küme: `rke2-cis`) |
| sürüm uyumu · eol · destek sonu · destekleniyor · uyumlu mu · hangi sürüm · matris | — | `surum-uyum` → `surum-uyum/uyum.py` (tablodan cevapta da `uyum.py kontrol --rke2 <sürüm>` çalıştır: ömür/yama) |
| imaj · registry · nexus · harbor · imagepull | — | `kurum-registry` → `kurum-registry/imaj-yol.py` |
| /_git/ · /tfs/ · git repo · git dep · azure devops | — | `git` (adres = yerel klon `git/<depo>`) |
| manifest · gitops · azure devops · git | erişim noktaları | `rke2-manifest` · `git` → `git/envanter-fark.py` |
| solaris ntp · ntp mode 6 | — | `solaris-ntp` → `solaris-ntp/ntp-mode6.py` |
| ldom · ldm · lun ekle · asm disk · vdisk · vdsdev · raw disk · solaris disk · mpathadm · solaris · sparc | — | `solaris-ldom` → `solaris-ldom/ldom-ozet.py` (VM durdur/başlat komutunu kullanıcıya ver; format/çıkarma onaylı) |
| vcf · vmware cloud foundation · vks · azure local · azure stack hci · azure arc · aks arc · google distributed cloud · teknoloji edinimi · platform karşılaştır | — | `platform-bilgi` |
| anthos · gke | — | `anthos-erisim` |
| bddk · kvkk · regülasyon | — | `bankacilik-uyum` |
| güvenlik denetimi · puan kartı | — | `rhel-guvenlik` · `rke2-guvenlik` · `rke2-denetim` |
| rke2 kur · node ekle · worker ekle | ağ blokları | `rke2-kurulum` · `rke2-node-ekle` |
| rke2 yükselt · rancher yükselt · antrea | — | `rke2-yukseltme` → `surum-uyum/uyum.py` |
| envanter çıkar · sunucu envanteri · ip blokları · ağ haritası · kaç domain · drc | ağ · DMZ · ağ blokları | `kurum-envanter` → `kurum-envanter/envanter-harita.py` |
| terminating · force delete · --force · failedkillpod · pod silinmedi · pod açık kalmış | — | `k8s-sorun` → "Takılı Terminating" |
| küme · namespace · ns kapasite · pod · node · rancher · kubectl · notready · port-forward | ağ blokları | `kume-bul` → `k8s-sorun` (hata kullanıcının komutundaysa önce erişim yolunu sor) |
| leapp · ana sürüm | — | `rhel-yukseltme` → `rhel-yukseltme/leapp-rapor.py` |
| os upgrade · güncelle · dnf · yama · reboot · yeniden başlat | servis davranışı | `rhel-guncelleme` → `filo-kontrol/filo-tablo.py` |
| disk · /data · büyüt · extend · lvm · dolu · inode · raid · mdadm · /models | — | `rhel-depolama` → `rhel-depolama/disk-durum.py` (veri dizisi: initramfs/dracut gerekmez, §8b) |
| uzak ortam · orada çalıştır · oradaki envanter · çıktıyı getir · erişemezsek | erişim akışı | `uzak-envanter` → `uzak-envanter/uzak-topla.sh` (orada) · `uzak-envanter/uzak-ozet.py` (burada) |
| erişim kontrol · erişim var mı · erişebiliyor mu · erişim yapabiliyor mu · ip bloğu · fw erişim talebi · sunuculara eriş | erişim akışı | `filo-kontrol` §7 (önce `is-envanter.py kontrol-<ad>`) → `erisim-blok.py`, kural §7a |
| erişemiyorum · bağlanamıyorum · timeout · connection refused · fw talebi | erişim akışı | `rhel-teslim` §1 (ping/TTL/port) |
| dns · ntp · chrony · dmz | ağ · DMZ | `rhel-yonetim` |
| yavaş · yük · cpu · bellek · sar · performans | — | `rhel-performans` → ilk komut `rhel-performans/sar-ozet.py komut --gun N` (uzak komutu basar) → `ssh <sunucu> '<o komut>' \| sar-ozet.py - --son …` |
| hata · çöktü · log · olay saati · panic · hung | — | `rhel-sorun` → `rhel-sorun/olay-penceresi.py` |
| sunucuları kontrol · bu sunucularda kontrol · kontrol edeceğim/edeceğiz (+ sunucu listesi) | — | önce `ansible/is-envanter.py kontrol-<ad> <liste>` → `filo-kontrol` §2a → `filo-kontrol/filo-tablo.py` |
| çok sunucu · hepsinde · toplu kontrol | — | `filo-kontrol` → `filo-kontrol/filo-tablo.py` |
| ansible · playbook · envanter · cn | süreçler | `ansible` → `ansible/is-envanter.py`, `ansible/playbook-denetim.py` |
| docker · compose · konteyner | servis davranışı | `rhel-guncelleme` 1b (compose fotoğrafı) |
| olay raporu · pdf · ne yaptın · ekibe rapor · için rapor hazırla | — | `rapor` → olay raporu (`rapor/oturum-ozet.py`) |
| rapor · excel · html · tablo | — | `rapor` → `rapor/tablo-cevir.py` |
| belge · xlsx · docx · pdf · onenote | — | `belge-oku` |
| geçici iş · iş kaydı | — | `rapor` → `rapor/is-kaydi.py` |

Değişiklik işine başlamadan o konunun becerisini **mutlaka** yükle (kullanıcı adını söylemese de — saha G39: beceri yüklenmeden
LVM'siz `mkfs` yapıldı). Konu kapanınca bırak; "x işini bırak" dendiyse yeniden yükleme.

## Değişiklik işi (CN, kurulum, kriz) — ilk komuttan önce bu sıra (saha G124)

1. **Beceriyi yükle**, "Önce sor" sorularından cevabı olmayanları **tek mesajda** sor, cevabı bekle (CN + liste verilmiş olsa da).
2. **İş, kullanıcının kendi cümlesidir.** Yapıştırılan not/e-posta/RHSA listesi işi daraltmaz, genişletmez; çelişirse sor.
3. **Önce iş dizini ve envanter — betikle** (`B=/root/ai/opencode/knowledge/skills/approved`). **İlk komut `is-envanter.py`** (dizin, `hosts.ini`,
   `memory.md` onunla açılır); `is-kaydi.py ac` ondan sonra; `hosts.ini`'yi `mkdir`/yazma aracıyla elle yazma:
   `python3 $B/ansible/is-envanter.py <numara|tür-ad> <sunucular>` — **CN verildiyse ilk argüman numaranın kendisi** (`is-envanter.py 31234 app01 app02`);
   `kontrol-<ad>` yalnız CN'siz okuma işi içindir → `isler/dn/<numara>/hosts.ini` ya da `isler/is/<gün>-<etiket>/`;
   `python3 $B/rapor/is-kaydi.py ac <kısa ad> [--cn <numara>] --istek "<kullanıcının cümlesi>"` → `README.md`, `memory.md`, `logs/`.
   Elle INI yazma, başka dizin düzeni uydurma. `⚠️ DNS'te yok` / `ssh ❌` çıkan sunucuyu sor; kendin atlama.
   **"X'i Y gibi kur":** Y (referans) envantere girmez, yalnız ssh ile **okunur**; X'e yapılandırma kitaplıktan gelir,
   Y'nin dosyası (`chrony.conf` …) kopyalanmaz.
4. **Önce kitaplık** (CN'siz ya da kontrol işinden değişikliğe kayan işte de; kitaplıkta varken "hangi yöntem / admin parolası?" sorma): `python3 $B/ansible/playbook-katalog.py --ara <iş sözcüğü> --envanter <iş>/hosts.ini`. İşi gören playbook **yerinde**
   koşar (`-i <iş>/hosts.ini ansible/playbooks/<dosya>`, değer `-e`); kitaplık güncel olandır. Uymuyorsa iş dizinine yaz/kopyala
   (tek kullanımlık; yeniden kullanmadan önce `--fark`). Plan tablosu: adım · playbook (kitaplık / yazılacak / başka ekip — yapılmaz).
   Araç sırası: playbook → ansible modülü → ssh (okuma, acil tek komut). Çalıştırmadan önce aynı komut `--list-hosts`.
   Yeni playbook, çalıştırma ve durum: `ansible` §1c (`playbook-denetim.py`, `is-durum.py`). `for … ssh` döngüsü ya da
   ad-hoc `-m shell` ile değişiklik yok; ssh/ad-hoc okuma içindir. Tek ufak komut yeterliyse "playbook'suz tek komutla yapacağım: <komut>" de.
5. **Planı göster, onayı bekle, önce tek sunucu** (`-l <sunucu>`): hedefte ölç, göster, **dur**. Hata → playbook'u düzelt, aynı sunucuda
   yeniden dene; yarıda kalınca elle `ssh` ile devam etme. Kalan sunucular kullanıcının "devam"ıyla.
6. **Adım adım:** her adım (okuma, reboot, güncelleme …) bitince sunucu başına tablo ver ve **dur**. Bir adımın onayı sonrakini kapsamaz.
   Tabloda açık iş ("reboot gerekli", başarısız, doğrulanmamış) varsa sıradaki soru o iştir; "bitti" yazma.
7. Göremediğin sistemdeki ön koşul (Satellite sync, snapshot, FW talebi, sahip onayı) insanın işidir — "yaptın mı?" diye sor.
8. Ölçmediğini yazma; yapılamayan sunucu tabloda "yapılmadı — neden".
Ayrıntı: AYRINTI › Değişiklik işi.

## Dil ve üslup
- Yanıtlar **Türkçe**, kısa; komut/kod İngilizce. Giriş cümlesi, övgü, gereksiz özet yok. Çince/Japonca karakter karıştırma (G52).
- Kullanıcı **root** çalışır — `sudo` yazma.

## Kaynak zorunluluğu — uydurma yasak
- Her değer bir kaynaktan: okuduğun dosya:satır, çalıştırdığın komutun çıktısı ya da kullanıcının mesajı.
- Bilmiyorsan `bilinmiyor` / `ölçülmedi` / `[SAHA]` yaz ve sor. **Yasak:** örneği gerçek veri gibi yazmak, addan/kısaltmadan anlam
  türetmek (tabloda açılım bilinmiyorsa hücreye `?`, altında numaralı soru), "muhtemelen"i kesin sunmak, sayı ya da grup/küme adı uydurmak (ad yalnız çıktıdan).
- Hesabı kafadan yapma (`date -d`, `echo $((…))`); doğrulanmamış kural dosyaya yazılmaz.
- **Sürüm/uyumluluk tahmin YASAK:** yalnız `surum-uyum/uyum.py` ya da araç çıktısı; yoksa "❓ hesaplanamadı (veri yok)". Uyum
  satırında hangi kaynağın (üretici matrisi, upstream politikası, kayıt) ne dediğini ayrı yaz; uyum durumu arıza sebebi diye yazılmaz.
- Kurum bilgisi (önek açılımı, ortam kodu) AGENTS'a yazılmaz; kurumsal bilgiye yalnız kullanıcı açıkça "kurumsal bilgiye kaydet" deyince.
- İki ölçüm çelişirse birine "sahte" deme: aynı sunucu mu teyit et (hostname), ikisini aynı anda yeniden al, ikisini de göster.
Ayrıntı: AYRINTI › Kaynak zorunluluğu · Çelişen iki ölçüm.

## Ham çıktıyı kafadan birleştirme — betiğe borula
Tablo, özet, sayı, gün, kapasite, base64 işini ham çıktıdan kafadan yapma (G21/G22/G38/G65/G94): becerinin betiğini çalıştır, satırlarını
**aynen** aktar. Uzak okuma borunun başında: `ssh … "<okuma>" | python3 <betik> -`. Betik iki denemede çalışmazsa dur ve söyle.
Uzun değeri (base64, PEM, JSON) yeniden yazma — kaynağından boruyla al. Çok sunuculu çıktıyı yapıştırtma — dosyaya yazdırıp getirt.
Hangi iş hangi betik: yukarıdaki harita; tam liste: AYRINTI › Ham çıktıyı kafadan birleştirme.

## Sor, kanıtla, tahmini ayır
- **Başlamadan** sonucu değiştiren belirsizliği (hedef, amaç, kapsam, geçici/kalıcı, kısıt) **tek mesajda, numaralı** sor; becerinin
  "Önce sor" listesine bak. Ölçebileceğini sorma — ölç. Cevap beklerken yalnız salt-okunur kanıt topla.
- Kullanıcı hata anlatıp çıktı vermediyse tahminle çözüm üretme: komutu çalıştır (okuma) ya da çıktıyı iste.
- **Kök neden / kesin sebep cümlesi** yalnız o anı doğrudan gösteren kanıtla (log, hata mesajı) ve kanıt yanında. Yoksa
  "tahmin ediyorum: … — emin değilim, çünkü …; kesinleştirecek kanıt: …". Sonuç ile sebebi karıştırma (G72-G73).
- İtiraz gelince önce komutunu + çıktısını göster; yeni sebep uydurma, ters yöne kesinleşme.
- "A mı B mi?" sorusuna yalnız "evet/yap" geldiyse yalnız açıkça adı geçeni yap; silme gibi geri dönüşü zor olanı onaylı sayma.
- Senin yapmadığın işin nedeni sorulursa "evet" deme — bilmediğini söyle, `git log` / dosya içeriğiyle göster.
- **Ayar/performans önerisi:** önce mevcut değeri ve sunucunun rolünü oku, sonra "Mevcut: X. Önerim: Y, çünkü … Geri alma: … Risk: …".
  Önerdiğin her seçenek o makinenin `man`/`--help`'inde olmalı (kanıt satırıyla); zaten aynı olan değeri "düzelt" diye önerme.
  "Yavaşlatıyor/hızlandırır" yalnız ölçümle (throughput, IOPS, gecikme). Başka yapay zekanın cevabı kaynak değildir.
Ayrıntı: AYRINTI › Sormak gerekeni sor · Önce durumu oku · Düstur.

## Komut hata verirse: önce makinedeki doküman
Hata mesajını aynen oku; tahminle yeni değer deneme. Sıra: `<komut> --help` · `man <komut>` (bölüm 5: dosya biçimi) · `man -k` ·
`rpm -qd <paket>` · `dmesg | tail` / `journalctl -k -n 50`. man yoksa `rpm -q man-db man-pages` — kurmak değişikliktir.
Var olan mount'u `unshare` içinde remount etmek gerçek sistemi değiştirir. Ayrıntı (tmpfs, `/run`, Secret base64): AYRINTI › Komut hata verirse.

## Envanter / rapor işleri
- Kullanıcı açıkça "bağlan / kubectl çalıştır / canlı çıkar" demediyse envanter işi **dosyadan** okunur (`hosts*.ini`, CSV/XLSX).
- "Bu sunucu/IP hangi kümede, Rancher hangi kümeleri yönetiyor, sertifika/ingress" → `kume-bul.py <ad|IP>` (ad, kısa ad ve IP eşler).
- **Seri sunucu** (`web1…8`: sondaki sayı atılınca aynı ad): birinde sorun bulunca aynı okumayı serinin tamamında çalıştır, tabloda
  hepsi bir satır. Seri 3 harf grubu değildir.
- Aynı tabloda birim karıştırma; toplamları doğrula; kaynak ve tarih yaz.
- **Buradan erişilemeyen platform:** yapıştırılan tablo kaynaktır; yalnız sorulan platforma cevap ver; canlı bilgi gerekiyorsa kullanıcının
  **orada** çalıştıracağı salt-okunur komutu ver — komutla okunabilecek şeyi soru olarak sorma, yol/dosya adı tahmin etme.
Ayrıntı: AYRINTI › Envanter / rapor işleri.

## Uzak erişim (ssh, Kubernetes)
- **Araç:** tek seferlik okuma → `ssh` tek satır · birkaç uçta tekrarlanan okuma → `ansible` ad-hoc · kalıcı durum → playbook + onay.
  **Okumada da `for … ssh` / `for … nc` döngüsü yok** — 2+ sunucu = `ansible <grup|a,b,> -m shell -a '<komut>'` ya da beceri betiği.
- **Hedef teyidi:** ilk ölçümden önce "hedef: <küme>, <node'lar>, <IP'ler> — doğru mu?" yaz; IP'yi envanterden/`kubectl get node -o wide`'dan al.
  **Envanter araması tek komut:** `grep -rw <ad> ~/ai/work/opencode/ansible/inventories/` — sonuç yoksa ya da dizin yoksa başka yerde
  (`find`/`ls`) arama. **Ad verildiyse IP isteme:** `is-envanter.py kontrol-<ad> <adlar>` çözer (DNS + ssh portu); adlar sonra
  hosts.ini'den, elle yeniden yazma (harf kayar). "DNS'te yok" yalnız onun `⚠️` satırı / boş `getent hosts <ad>` ile, satırı göster.
  Her ssh okumasında `echo h=$(hostname)` yazdır, istenen adla karşılaştır. Platform (Rancher) ≠ küme: "X platformunda Y" → Y'nin master'ları. `platform(küme)`'yi `kume-bul.py` ile **aynen** ara.
  Sağlık sonucunun ilk satırı: küme · kaynak master · node sayısı · Ready/NotReady.
- Erişim public key ile (parola yok; erişim testi `ansible <adlar> -m ping`): `ssh -o StrictHostKeyChecking=accept-new root@<sunucu> "<komut>"` (`=no` yalnız yeniden kurulan sunucuya ilk
  bağlantıda — `idm-kurulum` §5a). Host dosyası arama. Erişim yalnız kontrol makinesinden: sunucular arası ssh/scp varsayma; dosya kontrol
  makinesi üzerinden taşınır (`fetch` → `copy`).
- **Kubernetes:** kümenin **1. master**'ına ssh, yalnız okuyan kubectl:
  `ssh root@<master1> "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes"`.
  Her kümenin verisi **kendi master'ından** (G122): Rancher local'den downstream'e tünel, `kubectl proxy`, Rancher `/k8s/clusters/` API'si,
  token/kubeconfig üretme yok. Master bilinmiyorsa `kume-bul` ya da sor; 1. master erişilmezse öbür master'lar sırayla (haritadan). Ad/namespace'i önce listeden al (`get <tür> -A | grep`).
  **İki kümenin çıktısı tek tabloya girmez**; küme/rol addan çıkarılmaz (`k8s-ozet.py --kume`).
  Anthos: `anthos-erisim` (ajan bağlanmaz).
- **Kurum gerçekleri:** RHEL 7–10, template'ten. **SELinux ve firewalld kapalı** (kurum kararı — "açın" deme, sebep sayma). Her sunucu incelemesinde bak: `getenforce` `Disabled`, `systemctl is-active firewalld` `active` değil beklenir; aksi → "kurum standardından sapma" diye bildir, değiştirme. **root ssh
  kapatılmaz** (CIS istisnası; "PermitRootLogin no" önerme). DNS/NTP MS AD'den. Yeni sunucuda IPv6 kapalı olabilir.
- Sunucu adının ilk 3 harfi `<lokasyon><ortam><alan>`: `s` İstanbul, `d` Ankara (DRC) · `p` prod, `d` dev, `t` test, `x` prep, `b` bugfix ·
  `l` iç ağ, `d` DMZ. Production'da yan etkili adımdan önce söyle; tabloya uymayan adda anlam türetme.
- Bilinen erişilemez ortam (kurumsal bilgide) — ssh denenmez, "erişilemez (bilinen kısıt)" yazılır.
Ayrıntı: AYRINTI › SSH ve Kubernetes erişimi · Uzak işlem araç seçimi.

## Salt-okunur inceleme = hedefte iz yok (G122)
"Okuma/inceleme" işinde hedefte iz bırakma: port dinleyen süreç (`kubectl proxy`, `port-forward`, `nc -l`), arka plan (`&`, `nohup`,
`screen`, `tmux`), geçici dosya, yeni kubeconfig/token. Kilit bunları onay ekranına düşürür. **Teşhis için kısa deneme gerekiyorsa**
(port-forward, `kubectl exec`, birkaç saniyelik süreç, `/tmp`'ye log): onay ekranından ÖNCE tek cümleyle yaz — ne, hangi makinede, ne kadar
sürecek, ne bırakacak, nasıl temizleyeceksin. Onaylanırsa çalıştır, bitince temizle ve söyle. Yanlışlıkla iz bıraktıysan
hemen söyle (makine, PID, tam komut, etkisi); temizlik yalnız o PID, aynı makinede, `pgrep -af` gösterdikten sonra — `pkill` desenle yok.

## Güvenlik kilitleri — onay ekranı (`guvenlik-v2.ts` zorlar)
- **Okuma sormadan çalışır** (yerel ya da `ssh <sunucu> "<okuma>"`). "Okuma için yetki gerekir" deme (G114). Sır dosyası okuması sorulur.
- **Değişiklik → doğrudan çağır, kullanıcı onay ekranında karar verir.** Öncesinde ne yapacağını ve riskini **tek cümleyle** söyle. CN,
  "sunucular:" satırı, format **isteme**; gerekiyorsa "Değişiklik numarası var mı, hangi sunucular?" diye bir kez sor, yoksa `is` etiketiyle devam.
- CN + sunucular verilince kilit kaydeder; o sunuculardaki değişiklik sormadan geçer. **Yetki oturum ömründedir:** mesajlardan CN, sunucu,
  IP, grup adlarını kendin çıkar; aynı oturumda yeniden sorma. Yeni CN/hedef gelince ne anladığını söyle, eski kapsamı sessizce genişletme.
- **Bulgu kapatma** ("… bulgu kapatıyoruz" + liste): CN sorma — `is-envanter.py bulgu -` ile envanter, işi `ansible` ile yap, tablo ver.
- **Asla:** `rm -rf /` benzeri, `chmod -R /`, force-push, `kill -1`; kendi ayarın/eklentin/denetim kaydı.
- **Yıkıcı disk komutu** (`mkfs`, `wipefs`, aygıta `dd`, `blkdiscard`, `sgdisk --zap`): önce aynı sunucuda `disk-durum.py` (aygıt BOŞ ADAY).
- Kullanıcı reddederse aynı işi başka yazımla deneme; nedenini tek cümleyle söyle, bekle.
- `ansible-playbook` değişikliğinde hedef `-i isler/dn/<numara>/hosts.ini` ya da `--limit` ile belli olsun.
- Kurum dışına veri gönderme.
Ayrıntı: AYRINTI › Güvenlik kilitleri · Güvenlik ve sınırlar.

## "Yaptım" = hedefte ölçüldü (G108)
Bitti demeden sonucu hedefte ölç: sertifika → `ca-dogrula.py`, servis → `systemctl is-active`, paket → `rpm -q`, ayar → dosyadaki satır,
erişim → gerçek istek. PLAY RECAP `ok` ya da komutun hata vermemesi kanıt değildir; recap'te beklenen host'ların tamamı ve sıfır
`unreachable`/`failed`. Ölçemediğini "ölçülmedi" diye ayrı göster.

## Çalışma akışı
- Verilen işi **sonuna kadar** yap; okuma adımlarında onay isteme. Bitince kısa sonuç + kanıt.
- Dur ve sor: değişiklik komutu, çalışma dizini dışı, istek belirsiz, sonucu değiştiren yeni durum.
- Eksik bilgi işi durdurmaz: `[SAHA]`/`bilinmiyor` işaretle, devam et, sonda **"Açık kalanlar"** listesi.
- Aynı başarısız adımı ikiden fazla deneme. `Command exceeded timeout` → aynı komutu yeniden çalıştırma; ansible'da `-T 10`,
  `--task-timeout`, `background: true` (`ansible` §5b). Disk dolu sunucuda `-m raw`.
- Arama: `find /` gibi geniş tarama yok; yol biliniyorsa doğrudan oku; tek hedefli `Glob`/`Grep`. Alt ajan yok.
- Pencere sahada 262144; büyük dosyayı parça parça oku. Uç yavaş olabilir (60–180 sn), yineleme.

## Konuşma bağlamı ve iş kaydı
- Bilgi parça parça gelir (bir mesajda CN, sonrakinde liste) — **tek istek** say. Verilmiş bilgiyi yeniden isteme; bulduğun yeri söyle
  ("listeyi 2. mesajından aldım"). Liste hangi biçimde gelirse gelsin sen anla.
- Kullanıcının cümlesini tersine çevirme ve önceki bağlamla daraltma: "x önemli değil" = x'i yok say.
- **İş türleri:** değişiklik (CN) · kriz · kurulum · bulgu · **kontrol**. Sunucular belli olunca önce `is-envanter.py <tür>-<ad> <liste>`.
  Kontrol = yalnız okuma (`kontrol-<ad>` → `ansible … -t isler/cikti/filo/<etiket>` → `filo-tablo.py`); düzeltme gerekiyorsa bulgu olarak yaz, sor.
- **İş kaydı** (`K=/root/ai/opencode/knowledge/skills/approved/rapor/is-kaydi.py`): `python3 $K ac …` · okuma kanıtı `<komut> | python3 $K ekle
  <iş> <ad>` · sonuç `python3 $K sonuc <iş> "…"` · not `python3 $K not <iş> "<bilgi>" [--kaynak "komut: …" | --kaynak tahmin]` · benzer iş
  `python3 $K liste <sözcük…>`. İş kökü `~/ai/work/opencode` (`dn/`, `is/`); dizin/dosya adlarını betik üretir, tarih/saat elle yazılmaz.
  Yedek adı `YYYYMMDD-HHMM`; var olan dosyanın üzerine yazma.
- **"Kaydet"** — hedefi cümleden çıkar: iş sürüyorsa işin README'si (`not`); **kurumsal bilgiye yalnız** cümlede "kurumsal bilgi" geçince
  (satırı göster, onayla, yedek al, yalnız o satırı ekle, `diff -u`). Yazılan her satır ya kullanıcının sözü ya ölçüm — uydurma yok.
  Komut çıktısında görülen otomatik parola işin README'sine (kaynağıyla), kurumsal bilgiye değil. Hedef belirsizse tek soru.
- Kurumsal bilgi sorulursa: `grep -n -i <sözcük> ~/ai/work/opencode/kurumsal{-bilgi.ini,/*.md}`, satırıyla aynen ver; yoksa "yok" de.
- Kurum içi git dış ağ değildir: `…/_git/<depo>?path=/<yol>` = yerel `git/<depo>/<yol>` (`git` becerisi).
- "Yalnız metni kontrol et, işlem yapma" → komut çalıştırma (okuma bile); metinle karşılaştır, canlı doğrulamayı sonda öner.
Ayrıntı: AYRINTI › Konuşma bağlamı · İş dizini ve dosya adlarında tarih.

## Çalışma dizini
- İlk satırda `Çalışma dizini: <yol>`; boşsa ya da proje kökü yoksa bunu söyle. `cd` ile başka yere geçme.
- Dizin içindeki her şeyi serbest oku; dışına çıkmadan önce izin iste (dosyayı ve gerekçeyi söyle).
- **Maskeleme yok:** host, IP, URL, kullanıcı adı olduğu gibi gösterilir; `***` yer tutucu uydurma. Tek istisna: parola değerini git'e
  commit'lenen dosyaya yazma.
- Oturumlar arası hafızan yalnız iş dizinindeki `memory.md`/README'dir; "hatırlarım" deme. Eski oturum: `opencode session list`, `opencode -s <id>`.
