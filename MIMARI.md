# MİMARİ — opencode ajan kiti

Aider fork'unda (15 faz) biriken tecrübeyi **opencode**'a taşıyan ajan kiti.
Bundan sonraki kodlama ajanı geliştirmesi bu depo üzerinden yürür. Referans sürüm: **opencode 2.6.7**
(vendor/upstream; 2026-10-05'te 1.x → 2.x geçildi, 2026-10-08'de 2.0.24, motor `packages/cli` + `packages/core`). Upstream **takip edilir**: `script/upstream-kontrol.sh` her oturum başında çalışır,
aynı ana sürüm hattında en fazla 2 sürüm geride kalınır, güncelleme `knowledge/runbooks/upstream-guncelleme.md`
ile ayrı dalda yapılır (felsefe: yeniyi uygula, bizimkiyle karşılaştır, upstream aynı işi yapıyorsa ona uyarla —
ADR-0003 güncellemesi). **Ürün sürümü ayrı**: `kur.sh`'ın derlediği ikili **3.0.0**'ı basar (`SURUM` sabiti,
`kur.sh` içinde; sürüm geçmişi oradaki yorumda ve `SURUM-NOTLARI.md`'de).

> **Motor ≠ Bilgi.** Motor (`engine/`) güncellenebilir; bilgi (`knowledge/`) kalıcıdır. Kurumsal değer bilgide birikir.

> **Claude Code düzeyi (2026-11-28, kabul edildi; 2026-12-23 ADR-0009 ile genişledi):** ölç (davranış testi) → kural koda → ince AGENTS (≤ 25 bin) →
> kademeli beceri → upstream'e yakın — `knowledge/architecture/decisions/0008-claude-code-duzeyi.md`.

> **Yeniden tasarım önerisi (2026-11-03, durum: önerildi):** oku → planla (iş paketi) → playbook'la değiştir → doğrula —
> `knowledge/architecture/decisions/0007-oku-planla-playbookla-dogrula.md`. Kabul edilene kadar aşağıdaki yapı geçerli.

## Oturum düzeni — kurallar + kurumsal bilgi + harita (Alp, 2026-11-03)

```
oturum başı (otomatik, her istekte bağlamda)        işe göre (ajan yükler)
1. ~/.config/opencode/AGENTS.md   kurallar + İŞ HARİTASI ─┐
2. ~/ai/work/opencode/kurumsal-bilgi.ini  kurum gerçekleri ├─► 3. beceri (SKILL.md) → betik
                                                          ┘
oturum sonu: /kaydet  → 2'yi günceller ve düzenler (bilgi silmez; çelişki ayrı bölüm)
geçici işin ayrıntısı: ~/ai/work/is-kayitlari/<tarih>-<etiket>/ (rapor/is-kaydi.py)
```

- **Kurumsal bilgi sahada kalır** (kurum verisi bu depoya girmez); depo yalnız bölüm şablonunu (`knowledge/templates/kurumsal-bilgi.md`),
  süzgeç betiğini (`rapor/oturum-ozet.py`, olay raporu için) taşır. Ajan dosyaya yalnız Alp "kaydet" deyince, verilen bilgiyi ekler — dosyayı kendi başına
  düzenleyen `/kaydet` komutu (2026-11-03) uydurma/tekrar ürettiği için 2026-11-23'te kaldırıldı. `kur.sh` dosyayı
  `instructions`'a ekler; motor dosyayı izler (değişince yeniden okur), yoksa atlar (`packages/core/src/config/plugin/instruction.ts`).
- **Bilgi kaynağı yalnız kullanıcının sözü ve komut çıktısı** — ajanın yanıtı, düzeltilen sözü ve başarısız komut `oturum-ozet.py`'de elenir.
  Kurumsal bilgi her istekte bağlamda olduğu için kısa tutulur: tek seferlik iş en fazla 30 satır, eskisi iş kaydına.
- **İş haritası** (`engine/AGENTS.md` başı): isteğin sözcükleri → kurumsal bilgi bölümü → beceri → betik; gerçek saha cümleleriyle
  `script/beceri-betik-test.sh` sınar. Haritayı artık kod da uygular: eşleşen beceri mesaja
  iliştirilir (`lib/yonlendir.ts`, ADR-0009). Değişiklik playbook'la: `uygula.sh kontrol → ilk → kalan`; ssh okuma içindir.

## Katmanlar

| # | Katman | Nedir | Nerede |
|---|---|---|---|
| 1 | **Beceri (skill)** | Tekrar kullanılabilir usül bilgisi | `knowledge/skills/approved/<ad>/SKILL.md` (frontmatter: `name`+`description`) |
| 2 | **Araç (tool)** | Modelin çağırdığı fonksiyon | Yerleşik + `plugins/` (yerel TS) + MCP |
| 3 | **Ajan** | Ayrı prompt/model/izinli asistan | `opencode.json` → `agent` veya `.opencode/agents/*.md` |
| 4 | **Kural (rule)** | Davranış direktifi | `AGENTS.md` (proje kökü ve/veya global) |
| 5 | **Hafıza** | Kalıcılık | opencode'ta **otomatik yok** → `knowledge/` (git, genel) + sahada `kurumsal-bilgi.ini` (kurum, `/kaydet`) + `engine/AGENTS.md` |

### 1) Beceriler
- opencode becerileri şu konumlardan okur: `.opencode/skills/`, `~/.config/opencode/skills/`,
  `.claude/skills/`, `~/.claude/skills/`, `.agents/skills/`, `~/.agents/skills/`.
- Ajan **listeyi görür** (isim + `description`), içeriği **gerektiğinde `skill` aracıyla yükler** → bağlam şişmez.
- İzin: `permission.skill` (`allow`/`ask`/`deny`, `internal-*` gibi jokerler).

### 2) Araçlar
- Yerleşikler: `read`, `write`, `edit`, `bash`, `glob`, `grep`, `list`, `task` (alt-ajan), `skill` (+ TODO).
- Yeni araç 3 yolla eklenir; **bizim yolumuz = yerel plugin** (bkz. `plugins/README.md`).
- İzinler: `permission.bash/edit/read/external_directory` → `rm -rf*`, `mkfs*`, force-push = **deny**.

### 3) Ajanlar
- Primary: **Build** (tam yetki) + **Plan** (değişiklik yok). `Tab` ile geçiş.
- Subagent: **General / Explore / Scout** (`@` veya `task` aracıyla; paralel iş).
- Ajan başına `model`, `prompt`, `permission` tanımlanır.

### 4) Kurallar
- Proje: `AGENTS.md` · Global: `~/.config/opencode/AGENTS.md` · (uyumluluk: `CLAUDE.md`)
- `opencode.json` → `instructions: [...]` ile ek dosyalar da bağlama alınır.

### 5) Hafıza (bilgi deposu)
- opencode'ta **otomatik uzun-dönem hafıza YOK** (oturum + otomatik compaction + `opencode stats`).
- Kalıcılık **`knowledge/`** dizininde, **git tabanlı** kurulur: beceriler + runbook + incident +
  lessons-learned + operations-notes + architecture/decisions + roadmap.
- **Onay kapısı:** ajan yalnız `knowledge/skills/approved/`'ı okur; öneriler `generated/` → `experimental/` → `approved/`
  sırasıyla **insan onayıyla** canlıya geçer — *"AI kendi kendine öğrenmez, öğrenme önerir."*
- Motor (opencode/Qwen) güncellense de `knowledge/` sabit kalır.

## Genişletme sırası — "önce uzat, en son fork"

```
engine/opencode.json (ayar) → engine/AGENTS.md (kural) → knowledge/skills/ (beceri) → engine/plugins/ (yerel tool) → (yetmezse) fork
```
Fork yalnızca plugin API'sinin yapamadığı iş (UI paritesi, TUI davranışı) için.

**Eklenti içi katmanlama (ADR-0005):** motordan bağımsız **çekirdek** (`engine/plugins/lib/` — kilit kararları,
arama kapsamı, yetki satırı; girdi → karar, motor kancası bilmez) + ince **motor adaptörü** (`engine/plugins/guvenlik-v2.ts`
= 2.x kancaları: `session.prompt` yetki, `tool.execute.before` kilit kararı, `permission.evaluate` red,
`tool.execute.after` audit; ortak audit/yetki `lib/denetim.ts`). 1.x adaptörü `audit-log.ts` emekli (kurulmaz;
testleri çekirdeği sınamak için duruyor). 2.x geçişinde yalnız adaptör yazıldı, güvenlik mantığı aynen kaldı. Yeni motor-bağımlı kod adaptöre, kural/karar mantığı çekirdeğe.

## Geliştirme (self-improvement) döngüsü

Alp (2026-10-27): "Biz burada yapay zekanın yeteneklerini geliştiriyoruz; sahada opencode ile birlikte kullanıyoruz. Sahanın yetenekleri ve
sahadan aldığın bilgilerle yetenekleri biraz daha geliştiriyorsun. Genel mimari bu."

```
 Doktor (Claude Code, bu depo)                    Saha (kurum, internetsiz)
 beceri + betik + kilit + kural  ── git push ──▶  git pull && ./kur.sh  →  opencode + kurum Qwen (iç ağ)
        ▲                                                                 │ işler: ansible, IdM, RKE2, Solaris …
        └──── saha gözlemi (Alp'in ekranları → operations-notes G…) ◀─────┘
```

- **Geliştirme yeri tek:** bu depo. Saha yalnız çeker ve kurar; sahada beceri elle değiştirilmez.
- **Saha → bilgi:** her ekran bir gözlem kaydına (`knowledge/operations-notes/saha-gozlem-*.md`, G-numarası) dönüşür; kaynak, görülen,
  kök neden, aksiyon. Kural/beceri değişikliği G-numarasına atıf verir.
- **Ağır iş betikte:** sahadaki 35B model metin kuralını her zaman uygulamıyor → tekrar eden, sayı/eşleme/biçim isteyen iş deterministik
  betiğe (`knowledge/skills/README.md` betik tablosu); kural metni kısa kalır.
- **Her değişiklik ölçülür:** `script/beceri-betik-test.sh` (betikler), `bun test engine/plugins/lib/kilit.test.ts` (kilit),
  `script/duman-kontrol-rapor.sh` (kurulum + kurum ucu), Python 3.6 uyumu (vermin). Canlıda denenemeyen kısım "(genel)" etiketlenir.

1. **Gözlem/hata** — saha kullanımında yakalanan eksik
2. **Sınıfla** — kural mı (AGENTS.md) · bilgi mi (beceri) · yetenek mi (plugin/tool) · ayar mı (config)?
3. **Yaz** — ilgili katmana
4. **Test + kıyas** — aynı görevi tekrar koştur: doğru cevap · süre · token · gereksiz araç çağrısı
5. **Biriktir + sadeleştir** — kullanılmayan beceriyi at (kullanılmayan özellik geliştirilmez)

## Yol haritası

> **2026-09-16 düzeltmesi (denetim bulgusu F1):** Bu tablo `engine/plugins/`'i **Faz 2**'ye koyuyordu; ama
> `knowledge/architecture/decisions/0001-v1-scope-and-guardrails.md` (ADR-0001, 2026-09-14, Alp onaylı) ve
> `knowledge/roadmap/PHASE0-ACCEPTANCE.md` audit hook plugin'i açıkça **Faz 0**'ın kapsamına koyuyor — ve
> `engine/plugins/audit-log.ts` zaten kodlanmış durumda. Kod ile belge çelişince **kod + ADR esas alındı**,
> aşağıdaki tablo ADR-0001'in faz sırasıyla (**-1 → 0 → 1 → 2 → 3**) hizalandı. Ayrıntı: ADR-0001,
> `PHASE0-ACCEPTANCE.md`.

| Faz | İş | Kim |
|---|---|---|
| **-1** | Politika katmanı: tehdit modeli + izin matrisi + audit formatı + Faz 0 kabul kriterleri | Doktor |
| **0** | Salt-okunur izin bloğu uygulanır + audit hook plugin (`engine/plugins/audit-log.ts`) + 3 gerçek görevi koştur, kıyasla | Alp + Doktor |
| **1** | Acıyan yerleri kural + beceri ince ayarıyla kapat + eval altın seti (`knowledge/eval/`) | Doktor |
| **2** | Mutasyon/grant zinciri açılır (plan → grant → runner) + MCP/Ansible entegrasyonu | Doktor |
| **3** | (Opsiyonel) UI paritesi için fork | Doktor |

## Depo yapısı

```
engine/                  # MOTOR katmanı (güncellenebilir)
  AGENTS.md              #   kurallar
  opencode.json          #   sağlayıcı + izin
  plugins/               #   araç (tool) katmanı
    guvenlik-v2.ts       #     2.x adaptörü: kancalar → çekirdek, audit zinciri (ADR-0005)
    lib/                 #     motordan bağımsız çekirdek: kilit.ts (K1/K5/K6, ADR-0004), maskele.ts (ad tarihsel: hedef/kapsam yardımcıları)
knowledge/               # BİLGİ katmanı (kalıcı, git tabanlı)
  skills/approved/*/SKILL.md   # 12 çekirdek beceri (opencode'un okuduğu TEK yer, kur.sh varsayılanı)
  skills/parked/*/SKILL.md     # 27 park edilmiş beceri (2026-09-16 sadeleştirmesi, kurulmaz; bkz. parked/README.md)
  skills/experimental/         # onay bekleyen öneriler
  skills/generated/            # ham üretim
  runbooks/ · incidents/ · lessons-learned/ · operations-notes/
  architecture/decisions/ · roadmap/
kur.sh                  # TEK BETİK, kökte tek .sh dosyası: ./kur.sh <derle|kur|kontrol|yardim>
                        #   parametresiz çağrı = kur (varsayılan); 01/02/03 betikleri KALDIRILDI
node-v24.19.0-headers.tar.gz   # node-gyp header arşivi (depoda izlenir, kur.sh acar/symlink kurar)
bin/ripgrep.tar.xz       # bin/ altında TEK izlenen dosya (statik rg); opencode ikilisi repoya girmez
README.md · NASIL-CALISTIRILIR.md · DENEYIM-AKTARIM.md · MIMARI.md · SURUM-NOTLARI.md
```

> `bin/opencode` (185 MB derlenmiş ikili) ve `env` (sırlar) **repoya girmez** — `bin/` içinde git'e
> giren tek dosya `ripgrep.tar.xz`'dir, ikili ayrı paketle taşınır.
>
> **Derleme bayrağı (2026-09-22):** `packages/opencode/script/build.ts`'de `Bun.build(...)` çağrısı
> `splitting: false` kullanır — `splitting: true` tek-dosya `compile` çıktısında dairesel import
> sırasını bozup `a.name` çökmesine yol açtığı için (sürüm 1.0.1'de düzeltildi). Bu bayrağı bir daha
> açma; detay: `knowledge/incidents/2026-09-22-derlenmis-ikili-a-name-cokmesi.md`.
