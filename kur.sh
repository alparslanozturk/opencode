#!/usr/bin/env bash
# =============================================================================
#  kur.sh — opencode saha paketinin TEK betiği (kurum içi, offline; ağ/npm gerekmez).
#
#  Kullanım:  cd /root/ai/opencode && ./kur.sh [alt-komut] [seçenek...]
#
#    ./kur.sh            VARSAYILAN = kur: gerekirse DERLER → KURAR → kısayolu
#                        düzeltir → EN SONDA kontrol ekranını basar
#    ./kur.sh kur        aynı iş (açık yazım)
#    ./kur.sh derle      yalnız kaynaktan derleme (kurulum/kısayol yok;
#                        --bin-kopyala: çıkan ikiliyi bin/opencode'a da kopyala)
#    ./kur.sh kontrol    yalnız kontrol/teşhis raporu (salt okunur)
#    ./kur.sh yardim     kısa kullanım ekranı  (-h | --help de olur)
#
#  Seçenekler (kur/varsayılan akışta kontrol aşamasına aktarılır):
#    --zaman-asimi <sn>   uç isteklerinde bekleme (varsayılan 60)
#    --ayrintili | -a     kontrol raporunu kırpmadan bas
#    --url · --key · --model   kontrolde env yerine tek seferlik değer
#    --kurulum | --uc     kontrol raporunun yalnız bir bölümü (iç kullanım)
#
#  env kapısı: kökteki `env` yoksa önce `env.local`, o da yoksa `env.example`
#  kopyalanır (izin 600) — elle kopyalama adımı YOK. `env` içeriği ekrana BASILMAZ.
#
#  İkili nereden gelir: HER ZAMAN kaynaktan derlenir (hazır ikili/indirme yolu yok);
#  `bin/opencode` yalnız derleme çıktısının önbelleğidir.
#
#  İç detay (ortam değişkenleri — yalnız ayıklama için):
#    ALP_DERLE=1 ikili güncel olsa da derle · ALP_DERLEME_YOK=1 hiç derleme ·
#    ALP_TUM_BECERILER=1 tüm beceriler · ALP_KALINTI_GEC=1 git'te olmayan paket/beceri kalıntısını yok say ·
#    ALP_DERLE_EK="--ignore-scripts" bun'a ek bayrak ·
#    KURUM_MAX_CONTEXT/KURUM_MAX_OUTPUT (env) uç bildirmezse bağlam/çıktı sınırı (çıktı yoksa 32768) ·
#    KISAYOL_DIZIN (varsayılan /usr/local/bin, yazılamıyorsa ~/.local/bin) ·
#    BUN bun ikilisinin yolu · MODELS_DEV_API_JSON models.dev anlık görüntüsü ·
#    OPENCODE_VERSION/OPENCODE_CHANNEL ürün sürümü/kanalı (varsayılan 1.0.0/main)
#
#  Çıkış kodu: 0 = başarılı/sorun yok · 1 = hata/sorun var · 2 = kullanım/env hatası ·
#              3 = gerekli araç yok (curl vb.). Kontrol bulguları KURULUMUN çıkış
#              kodunu bozmaz: kurulum olduysa kod 0'dır, rapor yalnız sağlığı anlatır.
# =============================================================================
set -euo pipefail

# --- kendi gerçek konumunu bul (symlink zincirini çözer) ---------------------
_kaynak="${BASH_SOURCE[0]}"
while [ -L "$_kaynak" ]; do
  _hedef="$(readlink "$_kaynak")"
  case "$_hedef" in
    /*) _kaynak="$_hedef" ;;
    *) _kaynak="$(cd "$(dirname "$_kaynak")" && pwd)/$_hedef" ;;
  esac
done
KOK="$(cd "$(dirname "$_kaynak")" && pwd)"

# ---------------------------------------------------------------------------
#  Sabitler
# ---------------------------------------------------------------------------
NODE_SURUM="v24.19.0"
BUN_PAKET="$KOK/bin/bun-linux-x64-baseline-1.4.4.tgz"   # sifir makinede bun buradan acilir (upstream 2.1.x packageManager bun@1.4.4)

# Ürün sürümü/kanalı — TEK YER burasıdır: derleme adımı ikiliye bu değerleri yazar
# (build.ts), kurulum kararı da `bin/opencode --version`'ı bununla karşılaştırır.
# Değiştirmek için: OPENCODE_VERSION=1.0.1 ./kur.sh derle  ya da  env.local'a
# "OPENCODE_VERSION=1.0.1" satırı ekleyip ./kur.sh (env okununca burayı ezer).
# Kanal BİLEREK "main" kalır: database.ts kanala göre DB dosyası adı seçiyor
# (opencode-<kanal>.db); kanal "latest" olursa sahadaki mevcut oturum verisi
# opencode.db'ye kayar (istenmiyor). "main" kalınca davranış aynıdır, yalnız sürüm
# 1.0.0 olur. package.json'lar upstream sürümünde kalır (şu an 1.18.33) — onlar VENDOR
# sürümüdür; ürün sürümünü bu iki satır belirler.
# 1.0.1: derlenmiş ikilide `SystemPrompt.environment` çökmesini düzelten build.ts
# `splitting: false` düzeltmesiyle birlikte bump edildi (bkz. SURUM-NOTLARI.md).
# 1.0.2: motor upstream 1.18.32 + güvenlik kilitleri K1-K7 (ADR-0004).
# 1.0.3: TUI pano kopyalama sonucu dürüst bildirilir (A22) — ikiliye giren değişiklik.
# 1.0.4: otomatik tekrarlar tükenince kullanıcıya açıklama (A23) — ikiliye giren değişiklik.
# 1.0.5: upstream 1.18.33 + izin sınırı açılış dizini (Claude Code gibi) — ikiliye giren değişiklik.
# 2.0.0: kapanış sürümü (Alp, 2026-09-28) — ÜRÜN sürümüdür; motor hâlâ upstream 1.18.33 (opencode 2.x DEĞİL).
# 3.0.0: motor opencode 2.0.23 (ana sürüm geçişi, ADR-0003 güncellemesi 2026-10-05) — güvenlik guvenlik-v2.ts,
#        derleme packages/cli, TUI ayarı cli.json. Kanal "main" → 2.x de opencode-main.db kullanır (aynı dosya).
SURUM="${OPENCODE_VERSION:-3.0.0}"
KANAL="${OPENCODE_CHANNEL:-main}"

# Beceriler: knowledge/skills/approved/ TEK KAYNAKTIR — oradaki her beceri kurulur (ayrı liste yok;
# 2026-09-28: ayrı CORE_SKILLS listesi approved/ ile kopmuştu, disk-ekleme/paket-uret sahaya gitmiyordu).
# ALP_TUM_BECERILER=1 approved/ + parked/ birlikte kurar (hepsi).

# ---------------------------------------------------------------------------
#  Ortak yardımcılar (renk / yazdırma / hata)
# ---------------------------------------------------------------------------
yesil()   { printf '\033[32m%s\033[0m\n' "$*"; }
kirmizi() { printf '\033[31m%s\033[0m\n' "$*"; }
sari()    { printf '\033[33m%s\033[0m\n' "$*"; }
yaz()     { printf '%s\n' "$*"; }
hata()    { printf '!! %s\n' "$*" >&2; }
bilgi()   { printf '   %s\n' "$*" >&2; }

PY=""
if command -v python3 > /dev/null 2>&1; then PY="python3"; fi
# Uç çıktı sınırı bildirmezse kullanılan değer. env KURUM_MAX_OUTPUT önceliklidir. 2026-10-17 16384 (Alp) →
# 2026-10-26 32768 (Alp onayı): Qwen3.6-35B-A3B model kartı "çoğu sorgu için ~32768 çıktı" öneriyor; düşünme açık.
VARSAYILAN_CIKTI=32768

# --- argümanlarla gelen durum (ana() doldurur) ---
ALT_KOMUT=""
ARG_URL=""
ARG_KEY=""
ARG_MODEL=""
ZAMAN_ASIMI=60
AYRINTILI=0
# tam = kurulum + uç (varsayılan). --kurulum/--uc iç kullanım içindir.
MOD="tam"
# derle alt komutuna aktarılacak iç bayraklar (--bin-kopyala / --kurulum-yok)
DERLE_EK=()

# --- rapor yardımcıları (kontrol bölümü kullanır) ---
GENISLIK=100
CIZGI="$(printf '%*s' 78 '' | tr ' ' '-')"
RENKLI=0
if [ -t 1 ]; then RENKLI=1; fi
HATA=0
UYARI=0
SORUN=""
LOG_DIZIN="${XDG_DATA_HOME:-$HOME/.local/share}/opencode/log"

renk() { # <ansi-kod> <metin>
  if [ "$RENKLI" -eq 1 ]; then printf '\033[%sm%s\033[0m' "$1" "$2"; else printf '%s' "$2"; fi
}

# kis <metin> [genislik] — tek satıra indirger ve SONDAN kırpar (sarma olmasın)
kis() {
  local metin="$1" gen="${2:-$GENISLIK}"
  metin="$(printf '%s' "$metin" | tr -d '\r' | tr '\n' ' ')"
  if [ "${#metin}" -gt "$gen" ]; then printf '%s…' "${metin:0:$((gen - 1))}"; else printf '%s' "$metin"; fi
}

# kis_son <metin> [genislik] — BAŞTAN kırpar; yollarda ayırt edici kısım sonda olur
kis_son() {
  local metin="$1" gen="${2:-$GENISLIK}"
  metin="$(printf '%s' "$metin" | tr -d '\r' | tr '\n' ' ')"
  if [ "${#metin}" -gt "$gen" ]; then printf '…%s' "${metin: -$((gen - 1))}"; else printf '%s' "$metin"; fi
}

sorun_kaydet() { [ -n "$SORUN" ] || SORUN="$1"; }

# satir <etiket> <ok|hata|uyar|bilgi> <metin>
satir() {
  local etiket="$1" durum="$2" metin simge
  metin="$(kis "$3" $((GENISLIK - 13)))"
  case "$durum" in
    ok) simge="$(renk 32 '✓')" ;;
    hata)
      simge="$(renk 31 '✗')"
      HATA=$((HATA + 1))
      ;;
    uyar)
      simge="$(renk 33 '!')"
      UYARI=$((UYARI + 1))
      ;;
    *) simge="·" ;;
  esac
  printf ' %-9s %s %s\n' "$etiket" "$simge" "$metin"
}

# sn <saniye> — curl'ün 6 haneli süresini okunur hale getirir (0.000620 -> 0.00)
sn() { LC_ALL=C printf '%.2f' "$1" 2>/dev/null || printf '%s' "$1"; }

# duz <metin> — etiketsiz satır; tamamı ekran genişliğine kırpılır
duz() { printf ' %s\n' "$(kis "$1" $((GENISLIK - 1)))"; }

# ayr <metin> — yalnız --ayrintili modunda basılır
ayr() { [ "$AYRINTILI" -eq 1 ] && printf '             %s\n' "$1"; return 0; }

# bolum <baslik> — ayraç + bölüm başlığını TEK satırda basar.
# (Eskiden ayrı `CIZGI` + `duz "<baslik>"` iki satır harcıyordu; rapor satır
#  bütçesi ≤29 olduğu için ikisi birleştirildi — bilgi kaybı yok.)
bolum() {
  local baslik dolgu
  baslik="$(kis "$1" 70)"
  dolgu=$((74 - ${#baslik}))
  [ "$dolgu" -lt 3 ] && dolgu=3
  printf -- '-- %s %s\n' "$baslik" "$(printf '%*s' "$dolgu" '' | tr ' ' '-')"
}

# bitir <cikis-kodu> <sorun-metni>
bitir() {
  local kod="$1" metin
  metin="SORUN: $(kis "$2" 92)"
  printf '%s\n' "$CIZGI"
  if [ "$kod" -eq 0 ]; then printf ' %s\n' "$(renk 32 "$metin")"; else printf ' %s\n' "$(renk 31 "$metin")"; fi
  if [ "$AYRINTILI" -eq 0 ]; then
    duz "ayrinti icin: ./kur.sh kontrol --ayrintili   ·   yeniden kurmak icin: ./kur.sh"
  fi
  exit "$kod"
}

# ---------------------------------------------------------------------------
#  env kapısı — elle kopyalama adımı yok.
#    env yoksa:  env.local → env   ·   yoksa  env.example → env   ·   yoksa hata.
#  env'in İÇERİĞİ hiçbir zaman ekrana basılmaz (anahtar taşır).
# ---------------------------------------------------------------------------
env_hazirla() {
  local hedef="$KOK/env"
  [ -f "$hedef" ] && return 0
  if [ -f "$KOK/env.local" ]; then
    cp "$KOK/env.local" "$hedef" || return 1
    chmod 600 "$hedef" 2>/dev/null || true
    yaz ">> env yoktu — env.local'dan alindi: $hedef"
    return 0
  fi
  if [ -f "$KOK/env.example" ]; then
    cp "$KOK/env.example" "$hedef" || return 1
    chmod 600 "$hedef" 2>/dev/null || true
    yaz ">> env yoktu — env.example SABLONUNDAN olusturuldu: $hedef (yer tutuculari doldur)"
    return 0
  fi
  hata "$hedef yok ve sablon da yok (env.local / env.example bulunamadi)."
  bilgi "Depo eksik senkronlanmis olabilir; once kaynak agacini eksiksiz getir."
  bilgi "Ya da su 3 satirla elle olustur (degerleri kurumdan al):"
  bilgi "  KURUM_URL=https://SUNUCU:8000/v1"
  bilgi "  KURUM_KEY=dummy"
  bilgi "  MODEL_ID=\"<model-kimligi>\"   # /v1/models ciktisindan birebir"
  bilgi "(env bilerek git'te degil: URL + anahtar repoda durmasin.)"
  return 1
}

# ===========================================================================
#  DERLE — opencode CLI'yi kaynaktan derler (hedef: kurum saha makinesi)
#
#  Kaynak senkronu (git pull + rsync) bu betiğin işi DEĞİLDİR: önce kodu bu
#  makineye çek, sonra ./kur.sh çalıştır.
#
#  Kısayol (symlink) KURULMAZ — kısayolun tek sahibi kurulum aşamasıdır.
#
#  Offline/kurum-ağı varsayımı:
#    - npm paketleri kurum içi npm proxy'sinden gelir  -> ~/.bunfig.toml (repoya girmez)
#    - models.dev'e erişim YOKTUR                      -> repodaki snapshot kullanılır
#    - web/console paketleri (ghostty-web, @solidjs/start) npm DIŞI kaynaktan geldiği için
#      kurulum `--filter` ile yalnız CLI workspace'ine daraltılır.
# ===========================================================================

# Node header'ları: offline node-gyp için hazırla.
# Resmi arsiv (node-vX.Y.Z-headers.tar.gz) icinde `node-vX.Y.Z/` dizini vardir
# (`include/node/...`) — adinda "-headers" GECMEZ. Sahada Alp ayni agaci elle
# `node-vX.Y.Z-headers/` adiyla koymus olabilir (node-gyp'in nodedir'i oraya bakar).
# Bu yuzden: once acilan GERCEK dizine bakilir, gerekirse arsiv acilir, sonra
# "-headers" adi o dizine baglanir. Elle konulmus gercek dizine DOKUNULMAZ.
node_headerlari_hazirla() {
  local arsiv="$KOK/node-$NODE_SURUM-headers.tar.gz"
  local gercek="$KOK/node-$NODE_SURUM"          # arsivin actigi dizin
  local takma="$KOK/node-$NODE_SURUM-headers"   # sahada beklenen ad

  # Sahada elle konulmus gercek bir dizin varsa hazir kabul et, dokunma.
  if [ -d "$takma" ] && [ ! -L "$takma" ]; then return 0; fi
  # Daha once bu betigin kurdugu bag hala saglamsa is yok (idempotent).
  if [ -L "$takma" ] && [ -d "$takma/include/node" ]; then return 0; fi

  if [ ! -d "$gercek/include/node" ]; then
    if [ ! -f "$arsiv" ]; then return 0; fi     # arsiv de yok -> sessizce gec
    tar xzf "$arsiv" -C "$KOK" >/dev/null 2>&1 || return 1   # gurultu yok: tek satir uyari yeter
    if [ ! -d "$gercek/include/node" ]; then return 1; fi
  fi

  if [ -L "$takma" ]; then rm -f "$takma"; fi   # kirik bag -> yenile
  if [ ! -e "$takma" ]; then
    ln -s "node-$NODE_SURUM" "$takma" || return 1
  fi
  if [ ! -d "$takma/include/node" ]; then return 1; fi
  echo "==> node header'lari hazir: $takma -> node-$NODE_SURUM"
}

# ---------------------------------------------------------------------------
#  T4 — sürüm/derleme künyesi (denetim bulgusu 3: "ikili ↔ sürüm ↔ commit"
#  izlenebilir değil). Derleme anında ikilinin yanına `opencode.derleme` adlı
#  düz metin künye yazılır; kurulum onu ikiliyle birlikte ~/.opencode/bin'e
#  taşır, kontrol raporu da oradan okur. Künye YOKSA rapor bunu uyarı olarak
#  basar (sessizce "her şey yolunda" demez).
#  Dosya biçimi bilerek `anahtar=deger` — jq/python gerektirmez.
# ---------------------------------------------------------------------------
# İkilinin ürün sürümü: 2.x "opencode v3.0.0" basar, 1.x yalnız "3.0.0" — ikisi de "3.0.0"ya indirgenir.
ikili_surum() { # <ikili-yolu>
  local cikti
  cikti="$(timeout 30 "$1" --version 2>&1)" || return 1
  printf '%s\n' "$cikti" | sed -E 's/^opencode v?//' | head -1
}

kunye_yaz() { # <ikili-yolu> <kunye-yolu>
  local ikili="$1" hedef="$2" commit="" kirli=0 boyut=""
  [ -f "$ikili" ] || return 0
  if command -v git > /dev/null 2>&1 && [ -d "$KOK/.git" ]; then
    commit="$(git -C "$KOK" rev-parse --short HEAD 2> /dev/null || true)"
    [ -n "$(git -C "$KOK" status --porcelain 2> /dev/null)" ] && kirli=1
  fi
  boyut="$(stat -c '%s' "$ikili" 2> /dev/null || echo '')"
  {
    printf 'surum=%s\n' "$SURUM"
    printf 'kanal=%s\n' "$KANAL"
    printf 'commit=%s\n' "$commit"
    printf 'kirli=%s\n' "$kirli"
    printf 'boyut=%s\n' "$boyut"
    printf 'tarih=%s\n' "$(date '+%Y-%m-%d %H:%M')"
  } > "$hedef" 2> /dev/null || return 0
  chmod 644 "$hedef" 2> /dev/null || true
}

# kunye_oku <anahtar> — KUNYE_DOSYA'dan tek alan okur (yoksa boş döner)
kunye_oku() {
  [ -n "${KUNYE_DOSYA:-}" ] && [ -f "$KUNYE_DOSYA" ] || return 0
  sed -n "s/^$1=//p" "$KUNYE_DOSYA" 2> /dev/null | head -1
}

# derle [--bin-kopyala] [--kurulum-yok] [bun install'a ek bayraklar...]
#   --bin-kopyala  derlenen ikiliyi ayrica bin/opencode'a kopyalar (kurulum akisi bunu kullanir)
#   --kurulum-yok  bun install adimini atla (bagimliliklar zaten kuruluysa)
derle() {
  local BIN_KOPYALA=0 KURULUM_YOK=0 arg
  local -a INSTALL_EK=()
  for arg in "$@"; do
    case "$arg" in
      --bin-kopyala) BIN_KOPYALA=1 ;;
      --kurulum-yok) KURULUM_YOK=1 ;;
      *) INSTALL_EK+=("$arg") ;;  # gerisi bun install'a aktarilir (or. --ignore-scripts)
    esac
  done

  cd "$KOK"

  # --- 0) bun bulunuyor mu? (saha makinesinde PATH'te olmayabilir) ------------
  local BUN_YOL="${BUN:-}"
  if [ -z "$BUN_YOL" ]; then
    if command -v bun >/dev/null 2>&1; then
      BUN_YOL="$(command -v bun)"
    elif [ -x "$HOME/.bun/bin/bun" ]; then
      BUN_YOL="$HOME/.bun/bin/bun"
    elif [ -x "/root/.bun/bin/bun" ]; then
      BUN_YOL="/root/.bun/bin/bun"
    elif [ -x "$KOK/bin/bun" ]; then
      BUN_YOL="$KOK/bin/bun"
    elif [ -f "$BUN_PAKET" ]; then
      # Sifir makine: bun repodaki npm paketinden acilir (@oven/bun-linux-x64-baseline —
      # "baseline" AVX2 istemez, her x64 CPU'da calisir). Yalniz derleme icin kullanilir.
      echo "==> bun yok — repodaki paketten aciliyor: ${BUN_PAKET#"$KOK/"}"
      tar xzf "$BUN_PAKET" -O package/bin/bun > "$KOK/bin/bun.yeni" \
        && chmod 755 "$KOK/bin/bun.yeni" && mv -f "$KOK/bin/bun.yeni" "$KOK/bin/bun" || {
        rm -f "$KOK/bin/bun.yeni"; hata "bun paketi acilamadi: $BUN_PAKET"; return 1; }
      BUN_YOL="$KOK/bin/bun"
    else
      hata "bun bulunamadi (repodaki $BUN_PAKET da yok). PATH'e ekle veya BUN=/yol/bun ./kur.sh derle."
      return 1
    fi
  fi
  # Saha 2026-10-26: PATH'teki bun 1.4.2, derleme betiği package.json `packageManager` (bun@1.4.4) ister →
  # "This script requires bun@^1.4.4" ile düştü. BUN elle verilmediyse ve bulunan eskiyse repodaki paketten açılır.
  local BUN_GEREKEN BUN_BULUNAN
  BUN_GEREKEN="$(sed -n 's/.*"packageManager": *"bun@\([0-9.]*\)".*/\1/p' "$KOK/package.json" | head -1)"
  BUN_BULUNAN="$("$BUN_YOL" --version 2>/dev/null)"
  if [ -z "${BUN:-}" ] && [ -n "$BUN_GEREKEN" ] && [ -n "$BUN_BULUNAN" ] \
    && [ "$(printf '%s\n%s\n' "$BUN_BULUNAN" "$BUN_GEREKEN" | sort -V | head -1)" != "$BUN_GEREKEN" ]; then
    if [ -x "$KOK/bin/bun" ] && [ "$("$KOK/bin/bun" --version 2>/dev/null)" = "$BUN_GEREKEN" ]; then
      echo "==> bun $BUN_BULUNAN eski (gereken $BUN_GEREKEN) — repodaki bin/bun kullaniliyor"
      BUN_YOL="$KOK/bin/bun"
    elif [ -f "$BUN_PAKET" ]; then
      echo "==> bun $BUN_BULUNAN eski (gereken $BUN_GEREKEN) — repodaki paketten aciliyor: ${BUN_PAKET#"$KOK/"}"
      if tar xzf "$BUN_PAKET" -O package/bin/bun > "$KOK/bin/bun.yeni" \
        && chmod 755 "$KOK/bin/bun.yeni" && mv -f "$KOK/bin/bun.yeni" "$KOK/bin/bun"; then
        BUN_YOL="$KOK/bin/bun"
      else
        rm -f "$KOK/bin/bun.yeni"; hata "bun paketi acilamadi: $BUN_PAKET — $BUN_YOL ($BUN_BULUNAN) ile deneniyor"
      fi
    else
      hata "bun $BUN_BULUNAN eski (gereken $BUN_GEREKEN), repoda $BUN_PAKET yok — derleme düşebilir"
    fi
  fi
  PATH="$(dirname "$BUN_YOL"):$PATH"
  export PATH
  echo "==> bun: $BUN_YOL ($("$BUN_YOL" --version))"

  if [ ! -f "$KOK/bun.lock" ]; then
    hata "$KOK/bun.lock yok — depo eksik senkronlanmis olabilir."
    return 1
  fi

  # --- 1) Kurulum betikleri + node header'lari ---------------------------------
  # Varsayilan: bagimliliklarin kurulum betikleri (postinstall) CALISTIRILMAZ. Tek etkisi
  # tree-sitter-powershell'in yerel (node-gyp, g++) derlemesiydi; opencode o paketi yalniz
  # .wasm olarak kullanir (src/tool/shell.ts) — boylece sifir RHEL'de gcc-c++/make/node header
  # gerekmez (2026-10-05: --ignore-scripts ile derleme + smoke-ikili.sh GECTI).
  # Eski davranis icin: KUR_BETIKLER=1 ./kur.sh
  if [ "${KUR_BETIKLER:-0}" = "1" ]; then
    node_headerlari_hazirla || \
      echo "!! node-$NODE_SURUM header'lari hazirlanamadi — derlemeye devam ediliyor (node-gyp gerekirse kirilabilir)." >&2
  else
    INSTALL_EK=(--ignore-scripts ${INSTALL_EK[@]+"${INSTALL_EK[@]}"})
  fi

  # --- 1b) npm registry -> bun ---------------------------------------------------
  # bun ~/.npmrc'yi kendisi okur; npm ayari baska yerdeyse (/etc/npmrc, prefix npmrc)
  # registry'yi npm'den alip bun'a ver. ~/.bunfig.toml ya da BUN_CONFIG_REGISTRY varsa dokunma.
  if [ -z "${BUN_CONFIG_REGISTRY:-}" ] && [ ! -f "$HOME/.bunfig.toml" ] && command -v npm >/dev/null 2>&1; then
    local NPM_REG
    NPM_REG="$(npm config get registry 2>/dev/null || true)"
    case "$NPM_REG" in
      ""|https://registry.npmjs.org|https://registry.npmjs.org/) ;;
      *) export BUN_CONFIG_REGISTRY="$NPM_REG"; echo "==> registry (npm ayarindan): $NPM_REG" ;;
    esac
  fi

  # --- 2) models.dev: opencode 2.x verisini kaynakta gomulu getirir
  #     (packages/core/src/models-dev/snapshot.txt) — derleme ag istemez.

  # --- 3) Bagimliliklar: YALNIZ CLI workspace'i ------------------------------
  # (--filter olmadan bun, web/console paketlerinin npm DISI bagimliliklarini da cozmeye
  #  calisir: pkg.pr.new/@solidjs/start ve github:anomalyco/ghostty-web -> offline'da patlar.)
  if [ "$KURULUM_YOK" -eq 0 ]; then
    echo "==> bun install --filter=./packages/cli ${INSTALL_EK[*]:-}"
    "$BUN_YOL" install --filter="./packages/cli" ${INSTALL_EK[@]+"${INSTALL_EK[@]}"} || return 1
  else
    echo "==> bun install atlandi (--kurulum-yok)"
  fi

  # --- 3b) ripgrep: 2.4.5'ten beri derleme ikiliye rg gomer ve GitHub RELEASE'ten indirir (packages/cli/script/ripgrep.ts).
  #     Saha 2026-12-10: release indirmesi ECONNRESET -> derleme 11-30'dan beri basarisiz, eski ikili kullaniliyordu.
  #     Repodaki paket (bin/, sha256 release.ts ile ayni) build'in bakti onbellege acilir; build indirmeye kalkmaz.
  local RG_SURUM RG_PLAT RG_SHA RG_PAKET RG_DIZIN
  RG_SURUM="$(sed -n 's/^export const VERSION = "\(.*\)"$/\1/p' packages/core/src/ripgrep/release.ts)"
  RG_PLAT="x86_64-unknown-linux-musl"
  RG_SHA="$(grep -A3 '"x64-linux"' packages/core/src/ripgrep/release.ts | sed -n 's/.*sha256: "\([0-9a-f]*\)".*/\1/p')"
  RG_PAKET="$KOK/bin/ripgrep-$RG_SURUM-$RG_PLAT.tar.gz"
  RG_DIZIN="$KOK/packages/cli/.cache/ripgrep/$RG_SURUM-$RG_PLAT"
  if [ "$(uname -m)" = x86_64 ] && [ ! -x "$RG_DIZIN/ripgrep-$RG_SURUM-$RG_PLAT/rg" ]; then
    if [ -f "$RG_PAKET" ] && [ -n "$RG_SHA" ] && [ "$(sha256sum "$RG_PAKET" | cut -d' ' -f1)" = "$RG_SHA" ]; then
      mkdir -p "$RG_DIZIN" && tar -xzf "$RG_PAKET" -C "$RG_DIZIN" || return 1
      echo "==> ripgrep $RG_SURUM repodaki paketten acildi (indirme yok)"
    else
      echo "==> UYARI: bin/ripgrep-$RG_SURUM-$RG_PLAT.tar.gz yok ya da sha256 tutmuyor — derleme GitHub release'ten indirmeyi deneyecek"
    fi
  fi

  # --- 4) Derleme: tek platform, web UI gomulmeden ---------------------------
  # opencode 2.x --single AVX2'li hedefi secer; CPU'da avx2 yoksa baseline hedef derlenir.
  local -a DERLE_EK=(--single --skip-web-ui --skip-install)
  if ! grep -qw avx2 /proc/cpuinfo 2>/dev/null; then
    DERLE_EK+=(--baseline)
    echo "==> CPU'da AVX2 yok -> baseline hedef"
  fi
  echo "==> surum: $SURUM (kanal: $KANAL)"
  echo "==> packages/cli/script/build.ts ${DERLE_EK[*]}"
  OPENCODE_VERSION="$SURUM" OPENCODE_CHANNEL="$KANAL" \
    "$BUN_YOL" run ./packages/cli/script/build.ts "${DERLE_EK[@]}" || return 1

  # --- 5) Uretilen ikiliyi bul -----------------------------------------------
  local -a IKILILER=()
  shopt -s nullglob
  IKILILER=(packages/cli/dist/cli-linux-*/bin/opencode)
  shopt -u nullglob
  if [ "${#IKILILER[@]}" -ne 1 ]; then
    hata "Beklenen tek ikili bulunamadi (bulunan: ${#IKILILER[@]})."
    printf '   %s\n' ${IKILILER[@]+"${IKILILER[@]}"} >&2
    return 1
  fi
  local IKILI="$KOK/${IKILILER[0]}"
  echo "==> ikili: $IKILI ($(du -h "$IKILI" | cut -f1))"

  # --- 6) Kisayol (symlink) KURULMAZ — sahibi kurulum asamasi ----------------
  echo "==> kisayol kurulmadi (sahibi kurulum asamasi) — kurulum icin: ./kur.sh"

  # --- 7) Istege bagli: kurulum akisi icin bin/opencode ----------------------
  if [ "$BIN_KOPYALA" -eq 1 ]; then
    mkdir -p "$KOK/bin" || return 1
    cp -f "$IKILI" "$KOK/bin/opencode" || return 1
    chmod +x "$KOK/bin/opencode" || return 1
    echo "==> bin/opencode guncellendi (kurulum asamasi bunu kullanir)"
    kunye_yaz "$KOK/bin/opencode" "$KOK/bin/opencode.derleme"
  fi
  kunye_yaz "$IKILI" "$(dirname "$IKILI")/opencode.derleme"

  echo "==> BITTI: $("$IKILI" --version)"
}

# ===========================================================================
#  KUR — ikili + ayar + kurallar (AGENTS.md) + beceriler + plugin + ripgrep +
#        kısayollar; en sonda kontrol ekranı.
# ===========================================================================
kaynak_agaci_var() {
  [ -f "$KOK/bun.lock" ] && [ -d "$KOK/packages/cli" ]
}

# G55 (2026-10-15): git'te İZLENMEYEN workspace paketleri (ör. 2.x'te silinmiş 1.x dizinleri packages/opencode,
# llm, sdk-next, slack — `rsync` --delete'siz kopyalayınca sahada kalır). Root package.json'daki `packages/*` glob'u
# onları da workspace sayar → `@opencode-ai/*@workspace:* failed to resolve` → derleme düşer, eski ikili kalır.
# Çıktı: izlenmeyen paket dizinleri (satır başına bir). git/.git yoksa boş döner (kontrol yapılamaz).
kalinti_paketler() {
  command -v git > /dev/null 2>&1 && [ -d "$KOK/.git" ] || return 0
  local pj d
  for pj in "$KOK"/packages/*/package.json "$KOK"/services/*/package.json \
            "$KOK"/packages/console/*/package.json "$KOK"/packages/stats/*/package.json; do
    [ -f "$pj" ] || continue
    d="${pj%/package.json}"; d="${d#"$KOK"/}"
    git -C "$KOK" ls-files --error-unmatch -- "$d/package.json" > /dev/null 2>&1 || printf '%s\n' "$d"
  done
}

# Git'te OLMAYAN beceri dizinleri (approved/ + parked/): birleştirilen/silinen beceriler --delete'siz
# rsync ile sahada kalır, kur.sh onları gerçek beceri sanıp kurardı (saha G64). git/.git yoksa boş döner.
kalinti_beceriler() {
  command -v git > /dev/null 2>&1 && [ -d "$KOK/.git" ] || return 0
  local d
  for d in "$KOK"/knowledge/skills/approved/*/ "$KOK"/knowledge/skills/parked/*/; do
    [ -d "$d" ] || continue
    d="${d%/}"; d="${d#"$KOK"/}"
    git -C "$KOK" ls-files --error-unmatch -- "$d/SKILL.md" > /dev/null 2>&1 || printf '%s\n' "$d"
  done
}

# Kurulu ikilinin motoru 2.x mi? 0=2.x · 1=1.x · 2=belirlenemedi. Önce derleme künyesindeki commit'e bakar
# (2.x geçişi 78839d283c'nin soyundan mı); künye/git yoksa --version biçimine (2.x "opencode vX", 1.x yalın "X").
MOTOR_2X_COMMIT="78839d283c"
motor_2x_mi() { # <ikili> <kunye-commit>
  local ikili="$1" commit="$2" ham
  if [ -n "$commit" ] && command -v git > /dev/null 2>&1 && [ -d "$KOK/.git" ] \
     && git -C "$KOK" cat-file -e "$commit^{commit}" 2> /dev/null \
     && git -C "$KOK" cat-file -e "$MOTOR_2X_COMMIT^{commit}" 2> /dev/null; then
    git -C "$KOK" merge-base --is-ancestor "$MOTOR_2X_COMMIT" "$commit" && return 0
    return 1
  fi
  [ -x "$ikili" ] || return 2
  ham="$(timeout 30 "$ikili" --version 2>&1 | head -1)" || return 2
  case "$ham" in
    "opencode v"*) return 0 ;;
    [0-9]*) return 1 ;;
    *) return 2 ;;
  esac
}

# Kaynak ağacında bin/opencode'dan YENİ bir dosya var mı? (tek dosya bulunca durur — ucuz)
kaynak_daha_yeni() {
  local yeni hedefler=()
  local p
  # opencode 2.x: motor packages/{cli,core,tui,server} altinda
  for p in "$KOK/packages/cli/src" "$KOK/packages/cli/script" "$KOK/packages/cli/package.json" \
           "$KOK/packages/core/src" "$KOK/packages/tui/src" "$KOK/packages/server/src" "$KOK/bun.lock"; do
    [ -e "$p" ] && hedefler+=("$p")
  done
  [ "${#hedefler[@]}" -gt 0 ] || return 1
  yeni="$(find "${hedefler[@]}" -newer "$KOK/bin/opencode" -print -quit 2>/dev/null || true)"
  [ -n "$yeni" ]
}

kisayol_kur() { # <ad>
  local ad="$1" baglanti="$HEDEF_DIZIN/$1" mevcut yedek
  mevcut="$(readlink -f "$baglanti" 2>/dev/null || true)"
  if [ ! -e "$baglanti" ] && [ ! -L "$baglanti" ]; then
    ln -sfn "$BENIM" "$baglanti"
    yesil "  kısayol kuruldu: $baglanti → $BENIM"
  elif [ "$mevcut" = "$BENIM" ]; then
    yesil "  kısayol zaten doğru: $baglanti"
  else
    yedek="$baglanti.bak-$(date +%Y%m%d-%H%M%S)"
    mv "$baglanti" "$yedek"
    sari "  '$ad' başka hedefi gösteriyordu (${mevcut:-<çözülemedi>}) → yedeklendi: $yedek"
    ln -sfn "$BENIM" "$baglanti"
    yesil "  kısayol düzeltildi: $baglanti → $BENIM"
  fi
}

# `ocm` = `opencode mini`: sarmalayıcı betik (symlink değil — alt komut eklemek gerekir). Tek sahibi burasıdır;
# bizim yazmadığımız bir `ocm` varsa yedeklenir.
# İkilide `mini` alt komutu yoksa (2.1.4 öncesi kaynaktan derlenmiş eski ikili) kısayol KURULMAZ: `ocm` sessizce
# genel yardım ekranını basardı. MINI_VAR=1 yalnız kısayol kurulduysa (son özet satırı buna bakar).
MINI_VAR=0
mini_kisayol_kur() {
  local baglanti="$HEDEF_DIZIN/ocm" isaret="# kur.sh: ocm" yedek
  if ! "$BENIM" mini --help 2>/dev/null | grep -q 'opencode mini'; then
    if [ -f "$baglanti" ] && grep -qF "$isaret" "$baglanti" 2>/dev/null; then rm -f "$baglanti"; fi
    sari "  ! bu ikilide 'mini' arayüzü yok — ocm kısayolu kurulmadı (ikili eski: ./kur.sh derle)"
    return 0
  fi
  if [ -e "$baglanti" ] || [ -L "$baglanti" ]; then
    if ! grep -qF "$isaret" "$baglanti" 2>/dev/null; then
      yedek="$baglanti.bak-$(date +%Y%m%d-%H%M%S)"
      mv "$baglanti" "$yedek"
      sari "  'ocm' başka bir dosyaydı → yedeklendi: $yedek"
    fi
  fi
  printf '%s\n' '#!/bin/sh' "$isaret (opencode mini — çıktı terminalin kaydırma arabelleğinde; tekerlek ve seçim terminalde)" \
    "exec \"$BENIM\" mini \"\$@\"" > "$baglanti"
  chmod 755 "$baglanti"
  MINI_VAR=1
  yesil "  kısayol kuruldu: $baglanti → $BENIM mini"
}

# `ock` = iş kökünde opencode (Alp, 2026-12-09: "başka dizinde açarsam ne değişir?"). Oturum listesi dizine bağlı (proje kimliği
# git deposu yoksa dizin yolu) ve kilidin serbest yazma alanı açılan dizin → nerede olursan ol aynı kökte açar. Kök: OPS_CALISMA_KOK,
# yoksa ~/ai/work/opencode (lib/hafiza.ts calismaKoku ile aynı sıra). `oc` değişmedi (bulunduğun dizinde açar).
ock_kisayol_kur() {
  local baglanti="$HEDEF_DIZIN/ock" isaret="# kur.sh: ock" yedek
  if [ -e "$baglanti" ] || [ -L "$baglanti" ]; then
    if ! grep -qF "$isaret" "$baglanti" 2>/dev/null; then
      yedek="$baglanti.bak-$(date +%Y%m%d-%H%M%S)"
      mv "$baglanti" "$yedek"
      sari "  'ock' başka bir dosyaydı → yedeklendi: $yedek"
    fi
  fi
  printf '%s\n' '#!/bin/sh' "$isaret (iş kökünde opencode)" \
    'kok="${OPS_CALISMA_KOK:-$HOME/ai/work/opencode}"' \
    'cd "$kok" 2>/dev/null || { echo "ock: iş kökü yok: $kok (mkdir -p \"$kok\" ya da OPS_CALISMA_KOK)" >&2; exit 1; }' \
    "exec \"$BENIM\" \"\$@\"" > "$baglanti"
  chmod 755 "$baglanti"
  yesil "  kısayol kuruldu: $baglanti → cd \${OPS_CALISMA_KOK:-~/ai/work/opencode} && $BENIM"
}

# Alp (2026-12-10): çalışma alanının kökünde kısa harita (AGENTS.md; opencode açıldığı dizindeki AGENTS.md'yi okur) ve işler/ dizini.
# Şablonu taşıyan dosya güncellenir; kullanıcının kendi AGENTS.md'sine dokunulmaz. CLAUDE.md yoksa AGENTS.md'ye bağlantı (Claude Code da okur).
calisma_alani_kur() {
  local kok="${OPS_CALISMA_KOK:-$HOME/ai/work/opencode}" sablon="$KOK/knowledge/templates/calisma-alani-AGENTS.md" hedef
  [ -d "$kok" ] && [ -f "$sablon" ] || return 0
  hedef="$kok/AGENTS.md"
  if [ ! -e "$hedef" ] || grep -qF "kur.sh: calisma-alani sablonu" "$hedef" 2>/dev/null; then
    if ! cmp -s "$sablon" "$hedef" 2>/dev/null; then cp "$sablon" "$hedef" && yesil "  çalışma alanı haritası: $hedef"; fi
  else
    sari "  $hedef senin dosyan (şablon işareti yok) — dokunulmadı"
  fi
  [ -e "$kok/CLAUDE.md" ] || [ -L "$kok/CLAUDE.md" ] || ln -s AGENTS.md "$kok/CLAUDE.md"
  [ -d "$kok/dn" ] || [ -d "$kok/is" ] || { mkdir -p "$kok/isler" && chmod 700 "$kok/isler"; }  # taşınmamış eski düzende açılmaz
}

# ---------------------------------------------------------------------------
#  T3 — çıktı (output) sınırını uçtan öğren.
#
#  `uc_alanlari <model-id>` : stdin'deki /v1/models gövdesinden bağlam penceresi
#  ve (varsa) çıktı sınırı alanlarını sekmeli olarak basar. MODEL_ID ile eşleşen
#  kayıt önceliklidir; yoksa ilk kayda düşülür.
#
#  `cikti_probe <url> <key> <model> [baglam]` : uç alanı bildirmiyorsa TEK bir
#  küçük istekle sorar — `max_tokens` bilerek aşırı büyük gönderilir, uç bunu
#  reddedip sınırı hata mesajında söylerse sayı oradan okunur. İstek `stream:true`
#  ve kısa zaman aşımıyla atılır: uç isteği KABUL ederse akış ilk parçada kesilir
#  (uçta uzun üretim başlatmaz). Sınır okunamazsa boş döner — çağıran kurum varsayılanına (VARSAYILAN_CIKTI) düşer.
#  Bağlam penceresi mesajları (vLLM "maximum context length is N") BİLEREK
#  eşleşmez: o sayı çıktı sınırı değildir.
# ---------------------------------------------------------------------------
uc_alanlari() { # <model-id> <models-govdesi>
  [ -n "$PY" ] || return 0
  "$PY" - "$1" "$2" << 'PY' 2> /dev/null || true
import json, sys

mid = sys.argv[1]
BAGLAM = ("max_model_len", "context_length", "max_context_length", "context_window", "max_seq_len")
CIKTI = ("max_output_tokens", "max_completion_tokens", "max_output_len",
         "max_generated_tokens", "max_tokens", "output_limit")
try:
    d = json.loads(sys.argv[2])
except Exception:
    sys.exit(0)

kayitlar = []
model_kayitlari = []
if isinstance(d, dict):
    for alt in ("data", "models"):
        if isinstance(d.get(alt), list):
            model_kayitlari.extend(x for x in d[alt] if isinstance(x, dict))
    kayitlar = list(model_kayitlari) + [d]
elif isinstance(d, list):
    model_kayitlari.extend(x for x in d if isinstance(x, dict))
    kayitlar = list(model_kayitlari)

# P1-2: uçta birden çok model olabilir. Eskiden yalnız MODEL_ID eşleşenini ÖNE alan bir
# sort vardı — eşleşen kayıtta alan yoksa bul() sıradaki (BAŞKA modelin) değerini sessizce
# ödünç alıyordu (saha vakası: limit.context=262144 yanlış modelden okunmuştu). Şimdi birden
# çok model kaydı varsa yalnız id (yoksa name) MODEL_ID'ye eşit olanlar kalır; eşleşme yoksa
# liste boşalır ve bul() hiçbir şey döndürmez — çağıran taraf (kur.sh) bunu "tespit edilemedi"
# olarak raporlar, uydurma değer yazılmaz. Tek modelli yanıtta (sarmalayıcı içinde tek kayıt ya
# da sarmalayıcısız düz nesne) eşleşme aranmadan eskisi gibi kullanılır.
if len(model_kayitlari) > 1:
    kayitlar = [k for k in model_kayitlari if (k.get("id") or k.get("name")) == mid]

def havuz(k):
    h = dict(k)
    for alt in ("meta", "metadata", "config", "limit", "limits"):
        if isinstance(k.get(alt), dict):
            h.update(k[alt])
    if isinstance(k.get("limit"), dict) and isinstance(k["limit"].get("output"), int):
        h["max_output_tokens"] = k["limit"]["output"]
    return h

def bul(anahtarlar):
    for k in kayitlar:
        h = havuz(k)
        for a in anahtarlar:
            v = h.get(a)
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)) and 0 < v < 10_000_000:
                return a, int(v)
    return None, None

a, v = bul(BAGLAM)
if v:
    print("baglam\t%d" % v)
a, v = bul(CIKTI)
if v:
    print("cikti\t%d" % v)
    print("cikti-alan\t%s" % a)
PY
}

# A16: Authorization başlığını curl config biçiminde (stdin'e, `curl -K -`) üretir. curl config'te
# çift tırnak içinde \ ve " kaçış karakteridir — kaçılmazsa `ab"c` gibi bir anahtar sessizce `ab`
# diye kırpılır ve istek yanlış anahtarla gider (2026-09-26 testle doğrulandı).
curl_baslik() {
  local k="${1//\\/\\\\}"
  k="${k//\"/\\\"}"
  printf 'header = "Authorization: Bearer %s"\n' "$k"
}

cikti_probe() { # <url> <key> <model> [baglam]
  local kok="${1%/}" anahtar="$2" model="$3" baglam="${4:-}" istek govde
  [ -n "$PY" ] || return 0
  command -v curl > /dev/null 2>&1 || return 0
  istek="$("$PY" - "$model" << 'PY' 2> /dev/null || true
import json, sys
print(json.dumps({"model": sys.argv[1],
                  "messages": [{"role": "user", "content": "ok"}],
                  "max_tokens": 100000000, "temperature": 0, "stream": True}))
PY
)"
  [ -n "$istek" ] || return 0
  # A16: anahtar argv'de değil stdin config'te — `ps` çıktısında görünmez (printf yerleşik komut)
  govde="$(curl_baslik "$anahtar" | curl -sS -N --max-time 12 -K - \
    -H 'Content-Type: application/json' \
    -d "$istek" "$kok/chat/completions" 2> /dev/null | head -c 2000 || true)"
  [ -n "$govde" ] || return 0
  "$PY" - "${baglam:-0}" "$govde" << 'PY' 2> /dev/null || true
import json, re, sys

baglam = int(sys.argv[1] or 0)
ham = sys.argv[2]
if ham.lstrip().startswith("data:"):
    sys.exit(0)          # uç isteği kabul etti -> mesajdan sınır öğrenilemez
try:
    mesaj = json.loads(ham)
    hata = mesaj.get("error")
    if isinstance(hata, dict):
        mesaj = str(hata.get("message") or "")
    elif isinstance(hata, str):
        mesaj = hata
    else:
        mesaj = str(mesaj.get("message") or "")
except Exception:
    mesaj = ham
if not mesaj:
    sys.exit(0)

KALIPLAR = (
    r"max_tokens\D{0,40}?(\d{2,9})",
    r"max_completion_tokens\D{0,40}?(\d{2,9})",
    r"(?:completion|output|generat\w*)\D{0,40}?(?:at most|maximum|limit)\D{0,20}?(\d{2,9})",
    r"(?:at most|maximum of|limit of)\D{0,20}?(\d{2,9})\s*(?:completion|output|generated)\s*tokens",
)
for kalip in KALIPLAR:
    esles = re.search(kalip, mesaj, re.I)
    if not esles:
        continue
    n = int(esles.group(1))
    if n < 16 or n > 10_000_000:
        continue
    if baglam and n > baglam:
        continue
    print(n)
    break
PY
}

kur() {
  local TUM_BECERILER="${ALP_TUM_BECERILER:-0}"
  local DERLE="${ALP_DERLE:-0}"
  local DERLEME_YOK="${ALP_DERLEME_YOK:-0}"
  local -a ALP_EK=()   # derleyiciye aktarılacak ek bun bayrakları — ALP_DERLE_EK ile
  if [ -n "${ALP_DERLE_EK:-}" ]; then
    read -r -a ALP_EK <<< "${ALP_DERLE_EK}"
  fi

  env_hazirla || exit 1
  # shellcheck disable=SC1090
  . "$KOK/env"
  # Denetim bulgusu #8: env dosyası kurum endpoint'i + anahtarı taşıyor ama
  # varsayılan umask ile 644 (dünya-okunur) oluşabiliyor — mümkünse sıkılaştır
  # (yazma izni yoksa/başka kullanıcıya aitse sessizce geç, kurulumu bozma).
  chmod 600 "$KOK/env" 2>/dev/null || true

  # env dosyası var ama 3 zorunlu satırdan biri eksikse `set -u` altında ham
  # "unbound variable" hatası yerine dostane mesaj ver.
  local eksik_degisken="" degisken
  for degisken in KURUM_URL KURUM_KEY MODEL_ID; do
    [ -n "${!degisken:-}" ] || eksik_degisken="$eksik_degisken $degisken"
  done
  if [ -n "$eksik_degisken" ]; then
    hata "$KOK/env eksik/bozuk — şu değişken(ler) tanımlı değil:$eksik_degisken"
    bilgi "$KOK/env.example ile karşılaştır, 3 satırı da doldur."
    exit 1
  fi

  if [ -z "$PY" ]; then
    hata "python3 bulunamadı — config yazımı (bağlam penceresi tespiti, opencode.json üretimi) için gerekli."
    exit 1
  fi

  # -------------------------------------------------------------------------
  #  0) İkili nereden gelecek? Kararı BU BETİK verir (kullanıcı bayrak öğrenmez):
  #       bin/opencode yok            -> kaynaktan derle
  #       kaynak ağacı ikiliden yeni  -> kaynaktan yeniden derle
  #       ikilinin sürümü uyuşmuyor   -> kaynaktan yeniden derle (ürün sürümü: SURUM)
  #       aksi halde                  -> derleme yok, doğrudan kur
  #     Hazır ikili indirme yolu YOKTUR: ikili her zaman kaynaktan üretilir.
  # -------------------------------------------------------------------------
  DERLENDI=0
  IKILI_KAYNAGI=""
  DERLE_NEDEN=""
  local bin_surum
  # env dosyası ürün sürümünü/kanalını ezebilir (env.local'a OPENCODE_VERSION satırı
  # yazılmış olabilir) — kabukta export edilmiş değer daha yukarıda zaten kazanmıştı.
  SURUM="${OPENCODE_VERSION:-$SURUM}"
  KANAL="${OPENCODE_CHANNEL:-$KANAL}"
  if [ "$DERLEME_YOK" != 1 ] && kaynak_agaci_var; then
    if [ "$DERLE" = 1 ]; then
      DERLE_NEDEN="elle istendi (ALP_DERLE=1)"
    elif [ ! -f "$KOK/bin/opencode" ]; then
      DERLE_NEDEN="bin/opencode yok"
    elif kaynak_daha_yeni; then
      DERLE_NEDEN="kaynak ağacı ikiliden yeni"
    elif ! bin_surum="$(ikili_surum "$KOK/bin/opencode")"; then
      DERLE_NEDEN="ikilinin sürümü okunamadı (bozuk olabilir)"
    elif [ "$bin_surum" != "$SURUM" ]; then
      DERLE_NEDEN="sürüm uyuşmuyor (kurulu: $bin_surum, istenen: $SURUM)"
    fi
  fi
  if [ -n "$DERLE_NEDEN" ] && [ "${ALP_KALINTI_GEC:-0}" != 1 ]; then
    local kalinti
    kalinti="$(kalinti_paketler)"
    if [ -n "$kalinti" ]; then
      hata "derlemeden önce durdum: git'te OLMAYAN workspace paketleri var (eski sürümden kalıntı — derlemeyi bozar):"
      printf '%s\n' "$kalinti" | head -15 | sed 's/^/     /'
      bilgi "Çözüm (kök: $KOK):  git clean -nd | head -50   → listeyi gör"
      bilgi "                     git clean -fd                → sil (env, env.local, bin/opencode .gitignore'da — dokunulmaz)"
      bilgi "Sonra tekrar: ./kur.sh   ·   Bilerek geçmek için: ALP_KALINTI_GEC=1 ./kur.sh (eski ikiliyle devam eder)"
      bilgi "Kalıcı: kaynak kopyalanırken silinen dosyalar da silinmeli (rsync --delete, env/bin hariç tutularak)."
      exit 1
    fi
  fi
  if [ -n "$DERLE_NEDEN" ]; then
    echo "== 0/4  kaynaktan derleme ($DERLE_NEDEN) =="
    # derle: kısayol KURMAZ (tek sahip kurulum); --bin-kopyala ikiliyi bin/opencode'a bırakır.
    if derle --bin-kopyala ${ALP_EK[@]+"${ALP_EK[@]}"}; then
      DERLENDI=1
      IKILI_KAYNAGI="kaynaktan derlendi — $DERLE_NEDEN"
    else
      hata "derleme başarısız — yukarıdaki çıktıya bak."
      if [ -f "$KOK/bin/opencode" ]; then
        hata "mevcut bin/opencode ile devam ediliyor (eski sürüm olabilir)."
        IKILI_KAYNAGI="derleme başarısız, mevcut bin/opencode kullanıldı"
      fi
    fi
  fi

  if [ ! -f "$KOK/bin/opencode" ]; then
    hata "$KOK/bin/opencode yok ve uretilemedi."
    if kaynak_agaci_var; then
      bilgi "Cozum 0: kaynaktan derleme denendi ve basarisiz oldu — yukaridaki derleme ciktisina bak (bun gerekir)."
    else
      bilgi "Cozum 0: kaynak agaci eksik — git/rsync senkronu ile depoyu eksiksiz getir."
    fi
    bilgi "Sonra tekrar calistir: ./kur.sh"
    exit 1
  fi
  [ -n "$IKILI_KAYNAGI" ] || IKILI_KAYNAGI="hazır bin/opencode güncel (derleme gerekmedi)"

  case "$KURUM_URL" in
    *KURUM_ENDPOINT*) hata "Önce $KOK/env içindeki KURUM_URL'i doldur."; exit 1 ;;
  esac
  # T12: MODEL_ID de şablonda yer tutucudur (`<model-kimligi>`); gerçek ad uçtan
  # (`/v1/models`) birebir kopyalanır. Yer tutucuyla kurulursa opencode.json'a
  # geçersiz bir model kimliği yazılır, hata ancak ilk istekte görünür.
  case "$MODEL_ID" in
    *'<'* | *MODEL_ID_YER_TUTUCU*) hata "Önce $KOK/env içindeki MODEL_ID'yi doldur (/v1/models çıktısından birebir)."; exit 1 ;;
  esac

  echo "== 1/4  ikili =="
  # opencode 2.x ilk açılışta 1.x oturumlarını AYNI veritabanında yerinde dönüştürür
  # (core database/v1-migration) — geri dönüşte 1.x o dosyayı okuyamayabilir. 2.x ilk kez
  # kurulurken veritabanının bir kerelik kopyası alınır (zamanlanmış yedek DEĞİL; işaret dosyası
  # varsa tekrar alınmaz). Geri dönüş: opencode kapalıyken kopyaları eski adlarına geri taşı.
  local VERI="${XDG_DATA_HOME:-$HOME/.local/share}/opencode"
  if [ ! -e "$VERI/.yedek-1x-alindi" ] && compgen -G "$VERI/opencode*.db" > /dev/null; then
    local DB_YEDEK="$VERI/yedek-1x-$(date +%Y%m%d-%H%M%S)" db
    mkdir -p "$DB_YEDEK"
    for db in "$VERI"/opencode*.db "$VERI"/opencode*.db-wal "$VERI"/opencode*.db-shm; do
      [ -f "$db" ] && cp -p "$db" "$DB_YEDEK/"
    done
    printf '%s\n' "$DB_YEDEK" > "$VERI/.yedek-1x-alindi"
    sari "  1.x oturum veritabanı kopyalandı (2.x yerinde dönüştürecek): $DB_YEDEK"
  fi
  mkdir -p "$HOME/.opencode/bin"
  # ETXTBSY: hedef calisan bir TUI tarafindan yuruturken dogrudan uzerine yazmak
  # ("Text file busy") kurulumu set -e ile yarida keser. Ayni dizinde gecici
  # dosyaya kur, sonra atomik `mv` ile yerine koy — calisan surec eski (unlink
  # edilmemis) inode'u kullanmaya devam eder, yeni cagrilar yeni dosyayi gorur.
  local IKILI_GECICI="$HOME/.opencode/bin/.opencode.yeni.$$"
  install -m 0755 "$KOK/bin/opencode" "$IKILI_GECICI"
  mv -f "$IKILI_GECICI" "$HOME/.opencode/bin/opencode"
  # T4: derleme künyesi ikiliyle birlikte taşınır — kontrol raporu "ikili ↔ surum
  # ↔ commit" tutarlılığını oradan okur. Künye yoksa (eski bin/opencode) eskisi
  # silinir ki rapor "künye yok" desin, bayat künyeye bakıp yanlış onay vermesin.
  rm -f "$HOME/.opencode/bin/opencode.derleme"
  if [ -f "$KOK/bin/opencode.derleme" ]; then
    install -m 0644 "$KOK/bin/opencode.derleme" "$HOME/.opencode/bin/opencode.derleme"
  fi
  yesil "  kuruldu: $HOME/.opencode/bin/opencode"

  echo "== 2/4  ayar + kurallar + beceriler =="
  mkdir -p "$HOME/.config/opencode"
  if [ -f "$KOK/engine/AGENTS.md" ]; then
    cp -f "$KOK/engine/AGENTS.md" "$HOME/.config/opencode/AGENTS.md"
  fi
  # A8/A17: saha sabitleri isteğe bağlı — kur.sh dosya OLUŞTURMAZ (Alp: bilgiyi oturumda kendisi veriyor).
  # İstenirse: cp knowledge/templates/saha-sabitleri.md ~/.config/opencode/ → her oturumda okunur.
  rm -rf "$HOME/.config/opencode/skills"; mkdir -p "$HOME/.config/opencode/skills"
  # G64: git'te olmayan beceri dizini (eski senkron kalıntısı) KURULMAZ — ALP_KALINTI_GEC=1 ile kurulur.
  local kalinti_bec="" atlanan="" d rel k
  [ "${ALP_KALINTI_GEC:-0}" = 1 ] || kalinti_bec="$(kalinti_beceriler)"
  local -a kaynaklar=("$KOK/knowledge/skills/approved")
  # 2026-09-16 beceri sadeleştirmesi (Alp kararı): kalan beceriler approved/'dan
  # parked/'a taşındı (bkz. knowledge/skills/parked/README.md) — ALP_TUM_BECERILER
  # eskisi gibi hepsini kursun diye parked/'ı da ekliyoruz. parked/README.md bir
  # beceri değil (klasör değil) — cp ile beceri dizinlerine karışmasın diye tek
  # tek beceri alt dizinleri kopyalanıyor.
  [ "$TUM_BECERILER" = 1 ] && kaynaklar+=("$KOK/knowledge/skills/parked")
  for k in "${kaynaklar[@]}"; do
    for d in "$k"/*/; do
      [ -d "$d" ] || continue
      d="${d%/}"; rel="${d#"$KOK"/}"
      case $'\n'"$kalinti_bec"$'\n' in
        *$'\n'"$rel"$'\n'*) atlanan="$atlanan $(basename "$d")"; continue ;;
      esac
      cp -r "$d" "$HOME/.config/opencode/skills/$(basename "$d")"
    done
  done
  [ "$TUM_BECERILER" = 1 ] && sari "  tüm beceriler kuruldu (taban bağlam büyür)"
  local toplam_mevcut kalinti_sayi
  kalinti_sayi="$(printf '%s\n' "$kalinti_bec" | awk 'NF' | wc -l)"
  toplam_mevcut=$(( $(find "$KOK/knowledge/skills/approved" -mindepth 1 -maxdepth 1 -type d | wc -l) + $(find "$KOK/knowledge/skills/parked" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l) - kalinti_sayi ))
  yesil "  beceri: $(ls "$HOME/.config/opencode/skills" | wc -l) adet kuruldu (repoda mevcut: $toplam_mevcut)"
  if [ -n "$atlanan" ]; then
    sari "  beceri: git'te OLMAYAN dizin(ler) kurulmadı (eski senkron kalıntısı):$atlanan"
    bilgi "Temizle: cd $KOK && git clean -nd knowledge/skills  → listeyi gör → git clean -fd knowledge/skills"
    bilgi "Kalıcı: al.sh rsync'ine --delete (NASIL-CALISTIRILIR → 'Senkron'). Bilerek kurmak: ALP_KALINTI_GEC=1 ./kur.sh"
  fi

  # -------------------------------------------------------------------------
  #  Bağlam penceresi + ÇIKTI SINIRI tespiti — uydurma değer yok, kurum uçtan
  #  öğrenilir (best-effort). Sıra (T3):
  #    1) /v1/models alanları  2) küçük bir probe isteği  3) env  4) kurum varsayılanı VARSAYILAN_CIKTI (pencere/4'ü aşmaz)
  #  Hangi basamağın kazandığı `kur-durum` künyesine yazılır; kontrol raporu
  #  "kurum varsayilani … (uc bildirmiyor)" ayrımını oradan basar (sessizce sabit kalmaz).
  # -------------------------------------------------------------------------
  local TESPIT_EDILEN_PENCERE="" TESPIT_KAYNAK="" MODELS_JSON=""
  local CIKTI_SINIRI="" CIKTI_KAYNAK="" UC_ALANLARI=""
  case "$KURUM_URL" in
    ""|*KURUM_ENDPOINT*) ;;
    *)
      MODELS_JSON="$(curl_baslik "$KURUM_KEY" \
        | curl -sS --max-time 10 -K - "${KURUM_URL%/}/models" 2>/dev/null || true)"
      if [ -n "$MODELS_JSON" ]; then
        UC_ALANLARI="$(uc_alanlari "$MODEL_ID" "$MODELS_JSON")"
        TESPIT_EDILEN_PENCERE="$(printf '%s\n' "$UC_ALANLARI" | sed -n 's/^baglam\t//p' | head -1)"
        CIKTI_SINIRI="$(printf '%s\n' "$UC_ALANLARI" | sed -n 's/^cikti\t//p' | head -1)"
        [ -n "$TESPIT_EDILEN_PENCERE" ] && TESPIT_KAYNAK="${KURUM_URL%/}/models"
        if [ -n "$CIKTI_SINIRI" ]; then
          CIKTI_KAYNAK="uc alani $(printf '%s\n' "$UC_ALANLARI" | sed -n 's/^cikti-alan\t//p' | head -1)"
        fi
      fi
      ;;
  esac

  if [ -n "$TESPIT_EDILEN_PENCERE" ]; then
    yesil "  bağlam penceresi: $TESPIT_EDILEN_PENCERE token (kaynak: $TESPIT_KAYNAK)"
  elif [ -n "${KURUM_MAX_CONTEXT:-}" ]; then
    TESPIT_EDILEN_PENCERE="$KURUM_MAX_CONTEXT"
    yesil "  bağlam penceresi: $TESPIT_EDILEN_PENCERE token (kaynak: env KURUM_MAX_CONTEXT)"
  else
    sari "  ! bağlam penceresi tespit edilemedi (uç yanıt vermedi/alan yok) — mevcut opencode.json değeri korunuyor"
    sari "    İstersen $KOK/env içine KURUM_MAX_CONTEXT=<token> ekleyip yeniden çalıştır."
  fi

  # --- çıktı sınırı: alan yoksa probe, o da yoksa env, o da yoksa kurum varsayılanı (VARSAYILAN_CIKTI) ---
  if [ -z "$CIKTI_SINIRI" ]; then
    case "$KURUM_URL" in
      ""|*KURUM_ENDPOINT*) ;;
      *)
        CIKTI_SINIRI="$(cikti_probe "$KURUM_URL" "$KURUM_KEY" "$MODEL_ID" "$TESPIT_EDILEN_PENCERE")"
        [ -n "$CIKTI_SINIRI" ] && CIKTI_KAYNAK="uc probe"
        ;;
    esac
  fi
  if [ -z "$CIKTI_SINIRI" ] && [ -n "${KURUM_MAX_OUTPUT:-}" ]; then
    CIKTI_SINIRI="${KURUM_MAX_OUTPUT}"
    CIKTI_KAYNAK="env KURUM_MAX_OUTPUT"
  fi
  case "$CIKTI_SINIRI" in
    ''|*[!0-9]*) CIKTI_SINIRI=""; CIKTI_KAYNAK="" ;;
  esac
  # çıktı sınırı bağlam penceresini aşamaz (uç saçmalarsa kırp), tabanı 512
  if [ -n "$CIKTI_SINIRI" ]; then
    if [ -n "$TESPIT_EDILEN_PENCERE" ] && [ "$CIKTI_SINIRI" -gt "$TESPIT_EDILEN_PENCERE" ]; then
      CIKTI_SINIRI="$TESPIT_EDILEN_PENCERE"
      CIKTI_KAYNAK="$CIKTI_KAYNAK, baglama kirpildi"
    fi
    [ "$CIKTI_SINIRI" -lt 512 ] && { CIKTI_SINIRI=""; CIKTI_KAYNAK=""; }
  fi
  if [ -n "$CIKTI_SINIRI" ]; then
    yesil "  çıktı sınırı    : $CIKTI_SINIRI token (kaynak: $CIKTI_KAYNAK)"
  else
    # Kurum varsayılanı (Alp, 2026-10-17): kurum vLLM'i (Qwen3.6, --max-model-len 262144) çıktı sınırı bildirmiyor; eski
    # 4096 düşünme blokları + uzun raporu kesebiliyordu → 16384 → 32768 (model kartı). Pencerenin 1/4'ünü aşmaz (16K → 4096).
    CIKTI_SINIRI="$VARSAYILAN_CIKTI"
    if [ -n "$TESPIT_EDILEN_PENCERE" ] && [ $((TESPIT_EDILEN_PENCERE / 4)) -lt "$CIKTI_SINIRI" ]; then
      CIKTI_SINIRI=$((TESPIT_EDILEN_PENCERE / 4))
    fi
    CIKTI_KAYNAK="kurum varsayilani $CIKTI_SINIRI (uc bildirmiyor)"
    yesil "  çıktı sınırı    : $CIKTI_SINIRI token (kurum varsayılanı — uç bildirmiyor)"
  fi

  # A16: anahtar argv yerine ortamdan (argv `ps`'te herkese görünür; /proc/<pid>/environ yalnız sahibine)
  KUR_ANAHTAR="$KURUM_KEY" "$PY" - "$KOK/engine/opencode.json" "$HOME/.config/opencode/opencode.json" "$KURUM_URL" "$MODEL_ID" "$TESPIT_EDILEN_PENCERE" "$CIKTI_SINIRI" <<'PY'
import json, os, sys
src, dst, url, mid, ctx, out = sys.argv[1:7]
key = os.environ["KUR_ANAHTAR"]
d = json.load(open(src, encoding="utf-8"))
p = d["provider"]["kurum"]
p["options"]["baseURL"] = url
p["options"]["apiKey"] = key
m = list(p["models"])[0]
p["models"][m]["id"] = mid
# A6: açılış modeli config'ten gelir — /models ile elle seçim gerekmez.
d["model"] = "kurum/" + m
# A8/A17: makineye özel sabitler her oturumda modele verilir (dosya yoksa motor sessizce atlar).
ins = d.setdefault("instructions", [])
if "~/.config/opencode/saha-sabitleri.md" not in ins:
    ins.append("~/.config/opencode/saha-sabitleri.md")
# Alp (2026-11-03): kurumsal bilgi her oturumda okunur; /kaydet günceller, motor dosyayı izler (değişince yeniden okur), yoksa atlar.
if "~/ai/work/opencode/kurumsal-bilgi.ini" not in ins:
    ins.append("~/ai/work/opencode/kurumsal-bilgi.ini")

# Saha G91 (2026-10-21): uç o an /models'a cevap vermezse ctx boş kalıyor, dosya engine şablonundan (context 16384)
# yeniden yazılıyordu → 262K pencere 16K'ya düştü (TUI "60K (366%)"), compaction özet üretemedi, araç çağrıları boş geldi.
# Mesajın söylediği gibi MEVCUT kurulu değer korunur (yoksa şablon).
if not ctx and os.path.exists(dst):
    try:
        eski = json.load(open(dst, encoding="utf-8"))
        em = (eski.get("provider", {}).get("kurum", {}).get("models") or {})
        eski_ctx = ((next(iter(em.values()), {}) or {}).get("limit") or {}).get("context")
        if isinstance(eski_ctx, int) and eski_ctx > 0:
            ctx = str(eski_ctx)
            print(f"  bağlam penceresi: {eski_ctx} token (kaynak: mevcut kurulu ayar — uç yanıt vermedi)", file=sys.stderr)
    except Exception:
        pass
etkin_ctx = int(ctx) if ctx else ((p["models"][m].get("limit") or {}).get("context") or 0)
if out and etkin_ctx and int(out) > etkin_ctx // 4:
    out = str(max(512, etkin_ctx // 4))  # çıktı pencerenin 1/4'ünü aşmaz (16K pencerede 16K çıktı = hiç girdi yeri yok)

if out:
    p["models"][m].setdefault("limit", {})["output"] = int(out)

if ctx:
    ctx_n = int(ctx)
    p["models"][m]["limit"]["context"] = ctx_n
    # thrash'i bitirmek icin makul degerler (asama 2, GOREV-ASAMA-2.md paket A):
    # reserved = tampon (taşmayı önler), preserve_recent_tokens = compaction sonrası korunan bütçe.
    # Saha G65 (2026-10-17): 262K pencerede min(4096, ctx/8) tampon compaction'ı %98.4'e itiyordu (core
    # calculateCeiling = pencere − tampon); Qwen %70+ bağlamda bozuluyor (G62 %69, G65 %83 döngü) → büyük pencerede
    # tampon %40 = özetleme ~%60'ta. Küçük pencerede (16K) eski formül: %40 tampon taban promptla thrash yapar.
    d.setdefault("compaction", {})
    d["compaction"]["auto"] = True
    d["compaction"]["reserved"] = (ctx_n * 40 // 100) if ctx_n >= 65536 else max(1024, min(4096, ctx_n // 8))
    d["compaction"]["preserve_recent_tokens"] = max(2048, min(8192, ctx_n // 4))
    # "prune" ve "tail_turns" opencode 2.x'te yok (config normalize uyarı veriyordu) — yazılmaz.

json.dump(d, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
# Denetim bulgusu #8: dosya varsayılan umask ile (genelde 644, dünya-okunur)
# oluşuyordu; içinde gerçek apiKey/baseURL var — 600'e çekildi.
os.chmod(dst, 0o600)
PY
  yesil "  config: $HOME/.config/opencode/opencode.json (izin: 600)"

  # Fare: 2026-12-22 açıldı, 2026-12-23 sahada çalışmadı (Alp) → varsayılan KAPALI; ALP_TUI_FARE=1 ile kalıcı açılır. Upstream varsayılanı mouse:true (packages/tui/src/config/index.tsx
  # `input.mouse ?? true`); A22 (2026-09-26) MobaXterm seç-kopyala için false yazıyordu. Artık varsayılan AÇIK: tekerlekle
  # kaydırma TUI'de, kopyalama TUI'nin kendi seçimiyle (sürükle-bırak → panoya) ya da Shift+sürükle (terminalin seçimi).
  # Kapatmak kalıcıdır: ALP_TUI_FARE=0 ./kur.sh → mouse:false + işaret dosyası (sonraki düz ./kur.sh açmaz);
  # yeniden açmak: ALP_TUI_FARE=1 ./kur.sh (işareti siler).
  local tui_sonuc
  tui_sonuc="$("$PY" - "$HOME/.config/opencode/cli.json" "${ALP_TUI_FARE:-}" << 'PY' 2> /dev/null
import json, os, sys
yol, secim = sys.argv[1], sys.argv[2]
isaret = os.path.join(os.path.dirname(yol), ".fare-kapali")
d = {}
if os.path.exists(yol):
    try:
        d = json.load(open(yol, encoding="utf-8"))
    except Exception:
        print("bozuk"); sys.exit(0)
    if not isinstance(d, dict):
        print("bozuk"); sys.exit(0)
os.makedirs(os.path.dirname(yol), exist_ok=True)
if secim == "0":
    open(isaret, "w").close()
elif secim == "1" and os.path.exists(isaret):
    os.remove(isaret)
# 2026-12-23 (Alp: "mouse çalışmadı, vazgeçtim"): varsayılan yine KAPALI (MobaXterm seç-kopyala); açmak yalnız ALP_TUI_FARE=1
acik_isaret = os.path.join(os.path.dirname(yol), ".fare-acik")
if secim == "1":
    open(acik_isaret, "w").close()
elif secim == "0" and os.path.exists(acik_isaret):
    os.remove(acik_isaret)
istenen = os.path.exists(acik_isaret) and not os.path.exists(isaret)
if d.get("mouse") is istenen:
    print("korundu:%s" % ("acik" if istenen else "kapali")); sys.exit(0)
d["mouse"] = istenen
json.dump(d, open(yol, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("yazildi:%s" % ("acik" if istenen else "kapali"))
PY
)"
  case "$tui_sonuc" in
    yazildi:acik | korundu:acik) yesil "  tui: fare açık (tekerlekle kaydırma; kopya: sürükle-bırak ya da Shift+sürükle) — kapatmak: ALP_TUI_FARE=0 ./kur.sh" ;;
    yazildi:kapali | korundu:kapali) yesil "  tui: fare kapalı (varsayılan; seçim/kopya MobaXterm'de) — açmak: ALP_TUI_FARE=1 ./kur.sh" ;;
    bozuk) sari "  ! cli.json okunamadı (yorumlu/bozuk JSON?) — mouse ayarı yazılmadı" ;;
  esac

  # Fare tekerleği (Alp isteği 2026-11-10): `ocm` = `opencode mini` — upstream'in ana ekrana yazan arayüzü
  # (packages/tui/src/mini/runtime.lifecycle.ts: screenMode "split-footer", useMouse false). Çıktı terminalin
  # kendi kaydırma arabelleğine düşer → tekerlek ve seçim/kopyalama terminalde (Claude Code gibi). Fork yaması
  # yok. mini varsayılanı araç çağrılarını gizler (mini/verbosity.ts "default": tools hide); komutlar görünsün
  # diye yalnız "mini" anahtarı HİÇ yoksa tools:show yazılır — kullanıcı ayarı ezilmez.
  local mini_sonuc
  mini_sonuc="$("$PY" - "$HOME/.config/opencode/cli.json" << 'PY' 2> /dev/null
import json, os, sys
yol = sys.argv[1]
d = {}
if os.path.exists(yol):
    try:
        d = json.load(open(yol, encoding="utf-8"))
    except Exception:
        print("bozuk"); sys.exit(0)
    if not isinstance(d, dict):
        print("bozuk"); sys.exit(0)
if "mini" in d:
    print("korundu"); sys.exit(0)
d["mini"] = {"tools": "show"}
json.dump(d, open(yol, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("yazildi")
PY
)"
  case "$mini_sonuc" in
    yazildi) yesil "  mini: ~/.config/opencode/cli.json → mini.tools: show (ocm araç çağrılarını gösterir)" ;;
    korundu) yesil "  mini: cli.json'da mini ayarı var — dokunulmadı" ;;
    *) sari "  ! cli.json okunamadı — mini ayarı yazılmadı" ;;
  esac

  # T3 künyesi: değerin NEREDEN geldiği (uç alanı / probe / env / varsayılan).
  # opencode.json'a şema dışı alan eklemiyoruz; kaynak bilgisi ayrı dosyada durur
  # ve yalnız kontrol raporunun "cikti: N (kaynak)" parantezini beslemek için var.
  {
    printf 'baglam=%s\n' "${TESPIT_EDILEN_PENCERE:-}"
    printf 'baglam_kaynak=%s\n' "${TESPIT_KAYNAK:-tespit edilemedi}"
    printf 'cikti=%s\n' "$CIKTI_SINIRI"
    printf 'cikti_kaynak=%s\n' "$CIKTI_KAYNAK"
    printf 'tarih=%s\n' "$(date '+%Y-%m-%d %H:%M')"
  } > "$HOME/.config/opencode/kur-durum" 2>/dev/null || true
  chmod 600 "$HOME/.config/opencode/kur-durum" 2>/dev/null || true

  mkdir -p "$HOME/.config/opencode/plugins"
  if compgen -G "$KOK/engine/plugins/*.ts" > /dev/null || compgen -G "$KOK/engine/plugins/*.js" > /dev/null; then
    # *.test.ts KOPYALANMAZ: opencode plugins/ altındaki her .ts'i eklenti diye yükler — test dosyası
    # ajan içinde çalışır, audit yolunu geçici dizine çevirirdi. Eski kurulumdan kalanı da sil.
    # opencode 2.x: YALNIZ *-v2.ts (guvenlik-v2.ts) kurulur. 1.x adaptörleri (audit-log.ts, guard.ts) 2.x'te
    # yüklenmez ("failed to load plugin"); eski kurulumdan kalanları da silinir. guard.ts'in işini 2.x kendisi yapar.
    rm -f "$HOME"/.config/opencode/plugins/*.test.ts "$HOME"/.config/opencode/plugins/*.test.js \
      "$HOME"/.config/opencode/plugins/audit-log.ts "$HOME"/.config/opencode/plugins/guard.ts
    local eklenti
    for eklenti in "$KOK"/engine/plugins/*-v2.ts; do
      [ -f "$eklenti" ] || continue
      case "$eklenti" in *.test.ts) continue ;; esac
      cp -f "$eklenti" "$HOME/.config/opencode/plugins/"
    done
    # ADR-0005: motordan bağımsız çekirdek (kilitler, maskeleme) plugins/lib/ altında — opencode alt dizini
    # eklenti diye YÜKLEMEZ, yalnız guvenlik-v2.ts içe aktarır. Eski lib kalıntısı kalmasın diye önce temizlenir.
    rm -rf "$HOME/.config/opencode/plugins/lib"
    if [ -d "$KOK/engine/plugins/lib" ]; then
      mkdir -p "$HOME/.config/opencode/plugins/lib"
      for eklenti in "$KOK"/engine/plugins/lib/*.ts; do
        [ -f "$eklenti" ] || continue
        case "$eklenti" in *.test.ts) continue ;; esac
        cp -f "$eklenti" "$HOME/.config/opencode/plugins/lib/"
      done
    fi
    yesil "  plugin: $(ls "$HOME/.config/opencode/plugins" | wc -l) adet → ~/.config/opencode/plugins (açılışta okunur, tekrar açman gerekebilir)"
  else
    sari "  engine/plugins/ altında .ts/.js yok — plugin kurulumu atlandı"
  fi

  # -------------------------------------------------------------------------
  #  3) ripgrep — opencode'un grep/glob araçları bunu ~/.cache/opencode/bin/rg'de
  #     bekliyor; yoksa ilk kullanımda ağdan indirmeye çalışıyor (kurum ağı
  #     kapalıysa "ripgrep execution failed" ile kırılıyor, bkz. EK-4). Bu pakette
  #     opencode'un kendi indirdiği statik ikili bin/ripgrep.tar.xz olarak taşınıyor.
  # -------------------------------------------------------------------------
  echo "== 3/4  ripgrep =="
  local RG_CACHE_DIZIN="${XDG_CACHE_HOME:-$HOME/.cache}/opencode/bin"
  if command -v rg >/dev/null 2>&1; then
    yesil "  rg zaten PATH'te: $(command -v rg) ($(rg --version | head -1))"
  elif [ -x "$RG_CACHE_DIZIN/rg" ]; then
    yesil "  rg zaten kurulu: $RG_CACHE_DIZIN/rg"
  elif [ -f "$KOK/bin/ripgrep.tar.xz" ]; then
    mkdir -p "$RG_CACHE_DIZIN"
    tar xJf "$KOK/bin/ripgrep.tar.xz" -C "$RG_CACHE_DIZIN"
    chmod +x "$RG_CACHE_DIZIN/rg"
    if "$RG_CACHE_DIZIN/rg" --version >/dev/null 2>&1; then
      yesil "  rg kuruldu: $RG_CACHE_DIZIN/rg ($("$RG_CACHE_DIZIN/rg" --version | head -1))"
    else
      kirmizi "  ! rg kopyalandı ama çalışmadı (mimari uyuşmazlığı olabilir) — elle kontrol et: $RG_CACHE_DIZIN/rg --version"
    fi
  else
    sari "  ! bin/ripgrep.tar.xz yok ve rg PATH'te değil — dosya arama (grep/glob) kırık kalabilir"
    sari "    (bin/ripgrep.tar.xz depoda izlenir — depo eksik senkronlanmış olabilir)"
    sari "    Elle kur: statik bir 'rg' ikilisini $RG_CACHE_DIZIN/rg olarak koy (chmod +x)."
  fi

  # -------------------------------------------------------------------------
  #  4) 'opencode' + 'oc' kısayolları
  #     Çakışma otomatik çözülür: kısayol başka bir hedefi gösteriyorsa soru sorulmadan
  #     yedeklenir (.bak-<tarih>) ve doğru ikiliye çevrilir. Kısayolun tek sahibi burasıdır.
  # -------------------------------------------------------------------------
  echo "== 4/4  'opencode' + 'oc' kısayolları =="
  HEDEF_DIZIN="${KISAYOL_DIZIN:-/usr/local/bin}"
  if [ ! -d "$HEDEF_DIZIN" ] || { [ ! -w "$HEDEF_DIZIN" ] && [ "$(id -u)" != 0 ]; }; then
    HEDEF_DIZIN="$HOME/.local/bin"; mkdir -p "$HEDEF_DIZIN"
    sari "  ${KISAYOL_DIZIN:-/usr/local/bin} yazılamıyor → $HEDEF_DIZIN kullanılıyor"
  fi
  BENIM="$HOME/.opencode/bin/opencode"

  kisayol_kur opencode
  kisayol_kur oc
  mini_kisayol_kur
  ock_kisayol_kur
  calisma_alani_kur

  case ":$PATH:" in
    *":$HEDEF_DIZIN:"*) ;;
    *) sari "  NOT: $HEDEF_DIZIN PATH'te değil (export PATH=\"$HEDEF_DIZIN:\$PATH\")" ;;
  esac

  # PATH'te ÖNCE gelen başka bir 'opencode' varsa kısayolu düzeltmek yetmez — söyle.
  local PATH_OPENCODE
  PATH_OPENCODE="$(command -v opencode 2>/dev/null || true)"
  if [ -n "$PATH_OPENCODE" ] && [ "$(readlink -f "$PATH_OPENCODE" 2>/dev/null || echo "$PATH_OPENCODE")" != "$(readlink -f "$BENIM" 2>/dev/null || echo "$BENIM")" ]; then
    sari "  NOT: PATH'te önce '$PATH_OPENCODE' geliyor (kurulan: $HEDEF_DIZIN/opencode)."
    sari "       Doğru olanı çalıştırmak için: $HEDEF_DIZIN/opencode  (ya da PATH sırasını düzelt)"
  fi

  echo
  echo "== ÖZET =="
  if [ "$DERLENDI" = 1 ]; then
    yesil "  derlendi : evet — $IKILI_KAYNAGI"
  else
    echo  "  derlendi : hayır — $IKILI_KAYNAGI"
  fi
  yesil "  kuruldu  : $HOME/.opencode/bin/opencode · ayar $HOME/.config/opencode/ · kısayol $HEDEF_DIZIN/opencode (oc)"
  echo  "  çalıştır : cd <veri/proje dizini> && opencode     (kısa ad: oc)"
  echo  "  iş kökü  : ock   (nerede olursan ol ~/ai/work/opencode'da açar — aynı oturum listesi, aynı yazma alanı)"
  if [ "$MINI_VAR" -eq 1 ]; then
    echo  "  tekerlek : cd <veri/proje dizini> && ocm          (fare tekerleğiyle kaydırma + terminalde seçim; = opencode mini)"
  fi
  echo  "  Model otomatik seçili: kurum / Qwen3.6-35B-A3B-FP8 (/models ile değiştirilebilir)."
  sari "  NOT: opencode'u VERİNİN OLDUĞU dizinde aç (iş kökü: cd ~/ai/work/opencode && opencode) — dışarı çıkmak izin kapısı açar."

  # -------------------------------------------------------------------------
  #  Kurulum başarıyla bitti (başarısız yollar yukarıda erken çıkar). Alp'in
  #  isteği (2026-09-22): "derleme+kurulum bittikten sonra en sonda kontrol
  #  ekranını da bassın" — kontrol = kurulum + uç raporu, tek ekran.
  #  Kontrolün "sorun var" çıkışı KURULUMU başarısız göstermez: kurulum oldu,
  #  rapor yalnız sağlık durumunu anlatır. Bu yüzden çıkış kodu 0.
  #  (Alt kabuk: kontrol kendi `bitir` çıkışıyla biter, kurulum kodunu bozmaz.)
  # -------------------------------------------------------------------------
  echo
  ( kontrol ) || true
  echo
  yesil "kurulum tamam — yukarıdaki rapor sağlık kontrolüdür."
  exit 0
}

# ===========================================================================
#  KONTROL — sahadaki TEK kontrol/teşhis akışı (salt okunur)
#
#    1) KURULUM sağlam mı — ikili/env/ayar/beceri/rg/izin/kısayol (ağ gerekmez)
#    2) kurum AI UCU sağlıklı mı — DNS/TCP/models/sohbet/akış/araç çağrısı
#
#  EKRAN SÖZLEŞMESİ: çıktı HER MODDA ≤29 satır ve ≤100 sütundur; sonda tek
#  satırlık "SORUN:" teşhisi verilir. Bütçe `script/duman-kontrol-rapor.sh` ile
#  `wc -l` üzerinden sınanır — yeni satır eklerken ya bir satır birleştir ya da
#  satırı "yalnız sorun varsa bas" (sessiz kural) yap. Anahtar ekrana ASLA açık
#  basılmaz (maskelenir) ve "ps" çıktısında görünmemesi için curl'e geçici config
#  dosyasıyla verilir.
#
#  İKİ UÇ: env'de KURUM_URL_2 doluysa (opsiyonel KURUM_KEY_2/MODEL_ID_2) rapora
#  İKİ SÜTUNLU tek bir satır + karar satırı eklenir (toplam 2 satır): erişim ·
#  model listede mi · bağlam penceresi · 3 ölçümün medyan gecikmesi, sonda
#  "daha hizli: ..." kararı + iki ucun bağlam penceresi. Uç başına tam döküm
#  (3 satır) --ayrintili/-a ile açılır. Boşsa rapor tek uçlu haliyle basılır.
# ===========================================================================
son_log_dosyasi() {
  [ -d "$LOG_DIZIN" ] || return 0
  find "$LOG_DIZIN" -maxdepth 1 -type f -name '*.log' -printf '%T@ %p\n' 2>/dev/null \
    | sort -rn | head -1 | cut -d' ' -f2-
}
son_log_hatasi() {
  local dosya
  dosya="$(son_log_dosyasi)"
  [ -n "$dosya" ] || return 0
  # Saha çevrimdışı: models.dev yenilemesi her açılışta düşer, katalog gömülü anlık görüntüden gelir (zararsız, 2026-10-26).
  # logfmt satırında yalnız level=ERROR/FATAL sayılır — INFO "spawning process" satırının komut metnindeki "ERROR" kelimesi hata değil
  # (saha 2026-11-03: grep deseni içeren ssh komutu "son hata" diye basıldı); level alanı olmayan satırda eski desen.
  awk '/ level=/ { if ($0 ~ / level=(ERROR|FATAL)/) print; next } /err_[0-9A-Za-z]{6,}|ERROR|FATAL/' "$dosya" 2>/dev/null |
    grep -v 'Failed to fetch models.dev' | tail -1
}
# log_ozet <satır> — logfmt satırından okunur özet: "13:27Z <message> (<error/err>)"; alan yoksa satırın kendisi.
# Saha G76: "timestamp=… level=ERROR run=… message=" önekiyle 70 karakter dolduğu için hata metni hiç görünmüyordu.
# Hata bugüne (UTC) ait değilse saatin önüne ay-gün gelir ("11-10 12:46Z"): saha 2026-11-11 — sabah kurulumunda
# "12:46Z Failed to drain Session" basıldı; yalnız saat olduğundan önceki günün hatası güncel sorun gibi okundu.
log_ozet() {
  local satir="$1" saat mesaj hata tarih
  saat="$(printf '%s' "$satir" | sed -n 's/.*timestamp=[0-9-]*T\([0-9]*:[0-9]*\).*/\1Z/p')"
  tarih="$(printf '%s' "$satir" | sed -n 's/.*timestamp=\([0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\}\)T.*/\1/p')"
  if [ -n "$saat" ] && [ -n "$tarih" ] && [ "$tarih" != "$(date -u +%Y-%m-%d)" ]; then saat="${tarih#*-} $saat"; fi
  mesaj="$(printf '%s' "$satir" | sed -n 's/.*message="\(\([^"\\]\|\\.\)*\)".*/\1/p')"
  [ -n "$mesaj" ] || mesaj="$(printf '%s' "$satir" | sed -n 's/.*message=\([^ ]*\).*/\1/p')"
  hata="$(printf '%s' "$satir" | sed -n 's/.* err\(or\)\{0,1\}="\(\([^"\\]\|\\.\)*\)".*/\2/p')"
  [ -n "$hata" ] || hata="$(printf '%s' "$satir" | sed -n 's/.* err\(or\)\{0,1\}=\([^ "]*\).*/\2/p')"
  if [ -z "$mesaj" ] && [ -z "$hata" ]; then printf '%s' "$satir"; return; fi
  printf '%s%s%s' "${saat:+$saat }" "${mesaj:-?}" "${hata:+ ($hata)}"
}

# json_al <mod> <dosya> — python3 varsa JSON'dan alan çeker, yoksa boş döner.
json_al() {
  [ -n "$PY" ] || return 0
  "$PY" - "$1" "$2" << 'PY' 2> /dev/null || true
import json, sys

mod, dosya = sys.argv[1], sys.argv[2]
try:
    with open(dosya, "r", encoding="utf-8", errors="replace") as handle:
        data = json.load(handle)
except Exception:
    sys.exit(0)

def models(data):
    if isinstance(data, dict):
        return data.get("data") or data.get("models") or []
    return data if isinstance(data, list) else []

PENCERE_ALANLARI = ("max_model_len", "context_length", "max_context_length", "context_window", "max_seq_len")

if mod == "model-listesi":
    for item in models(data):
        if isinstance(item, dict):
            print(item.get("id") or item.get("name") or "")
        elif isinstance(item, str):
            print(item)
elif mod == "pencere":
    for item in models(data):
        if not isinstance(item, dict):
            continue
        havuz = dict(item)
        for alt in ("meta", "metadata", "config"):
            if isinstance(item.get(alt), dict):
                havuz.update(item[alt])
        for alan in PENCERE_ALANLARI:
            deger = havuz.get(alan)
            if isinstance(deger, int) and deger > 0:
                print("%s\t%s\t%s" % (item.get("id") or item.get("name") or "?", alan, deger))
                break
elif mod == "hata-mesaji":
    hata = data.get("error") if isinstance(data, dict) else None
    if isinstance(hata, dict):
        print(str(hata.get("message") or hata.get("type") or "")[:300])
    elif isinstance(hata, str):
        print(hata[:300])
    elif isinstance(data, dict) and isinstance(data.get("message"), str):
        print(data["message"][:300])
elif mod == "sohbet-cevabi":
    try:
        mesaj = data["choices"][0]["message"]
        icerik = mesaj.get("content") or ""
        # vLLM düşünme metnini sürümüne göre `reasoning_content` ya da `reasoning` alanında döndürür
        # (opencode ikisini de okur: packages/ai/src/protocols/openai-chat.ts OpenAIChatDelta).
        for alan in ("reasoning_content", "reasoning"):
            if not icerik and mesaj.get(alan):
                icerik = "(yalniz %s dondu)" % alan
        print("icerik\t%s" % " ".join(str(icerik).split())[:120])
    except Exception:
        pass
    kullanim = data.get("usage") if isinstance(data, dict) else None
    if isinstance(kullanim, dict):
        print("kullanim\tprompt=%s completion=%s toplam=%s" % (
            kullanim.get("prompt_tokens", "?"),
            kullanim.get("completion_tokens", "?"),
            kullanim.get("total_tokens", "?"),
        ))
    try:
        bitis = data["choices"][0].get("finish_reason")
        if bitis:
            print("bitis\t%s" % bitis)
    except Exception:
        pass
elif mod == "arac-cagrisi":
    try:
        mesaj = data["choices"][0]["message"]
    except Exception:
        sys.exit(0)
    cagrilar = mesaj.get("tool_calls") or []
    if cagrilar:
        ilk = cagrilar[0]
        fonksiyon = ilk.get("function") or {}
        print("ad\t%s" % fonksiyon.get("name", "?"))
        print("argüman\t%s" % str(fonksiyon.get("arguments", ""))[:120])
    else:
        print("yok\t%s" % " ".join(str(mesaj.get("content") or "").split())[:120])
PY
}

# --- kontrolün kurulum bölümü (ağ gerekmez) --------------------------------
kontrol_kurulum() {
  local repo_bin="$KOK/bin/opencode" kurulu_bin="$HOME/.opencode/bin/opencode"
  local ayar_dizin="$HOME/.config/opencode"
  local kurulu_cfg="$ayar_dizin/opencode.json"
  local rg_dizin="${XDG_CACHE_HOME:-$HOME/.cache}/opencode/bin"

  if [ "$MOD" = "tam" ]; then
    printf '== opencode KONTROL · %s · %s · kok: %s\n' \
      "$(date '+%Y-%m-%d %H:%M')" "$(hostname)" "$KOK"
    bolum "KURULUM (ag gerekmez)"
  else
    printf '== opencode KURULUM KONTROL · %s · %s · kok: %s\n' \
      "$(date '+%Y-%m-%d %H:%M')" "$(hostname)" "$KOK"
    bolum "ayar: $ayar_dizin"
  fi

  # --- T4: derleme künyesi + repo HEAD (ikili ↔ surum ↔ commit) -------------
  # Künye kurulu ikilinin yanındadır; yoksa repo kopyasına düşülür. Boyut alanı
  # künyenin gerçekten BU ikiliye ait olduğunu doğrular (elle kopyalanmış ikili
  # bayat künyeyle "tutarlı" görünmesin).
  KUNYE_DOSYA=""
  if [ -f "$kurulu_bin.derleme" ]; then
    KUNYE_DOSYA="$kurulu_bin.derleme"
  elif [ -f "$repo_bin.derleme" ]; then
    KUNYE_DOSYA="$repo_bin.derleme"
  fi
  local k_commit k_tarih k_kirli k_boyut k_surum repo_head="" gercek_boyut="" kunye_uyar=""
  k_commit="$(kunye_oku commit)"
  k_tarih="$(kunye_oku tarih)"
  k_kirli="$(kunye_oku kirli)"
  k_boyut="$(kunye_oku boyut)"
  k_surum="$(kunye_oku surum)"
  if command -v git > /dev/null 2>&1 && [ -d "$KOK/.git" ]; then
    repo_head="$(git -C "$KOK" rev-parse --short HEAD 2> /dev/null || true)"
  fi
  [ -f "$kurulu_bin" ] && gercek_boyut="$(stat -c '%s' "$kurulu_bin" 2> /dev/null || echo '')"
  if [ -n "$KUNYE_DOSYA" ] && [ -n "$k_boyut" ] && [ -n "$gercek_boyut" ] && [ "$k_boyut" != "$gercek_boyut" ]; then
    kunye_uyar="derleme kunyesi ikiliyle eslesmiyor (boyut $gercek_boyut ≠ kunye $k_boyut)"
    k_commit=""; k_tarih=""
  fi

  # 1) ikili (kurulu olan asıl önemli; repo içindeki kaynak ikili ek bilgi)
  if [ -x "$kurulu_bin" ]; then
    local surum
    if surum="$(ikili_surum "$kurulu_bin")"; then
      local esit=""
      [ -n "$k_commit" ] && [ -n "$repo_head" ] && [ "$k_commit" = "$repo_head" ] && esit=" (=HEAD)"
      satir "ikili" ok "surum $surum · commit ${k_commit:-?}${esit} · derleme ${k_tarih:-?} · HEAD ${repo_head:-?}"
    else
      satir "ikili" hata "kurulu ikili calismiyor: $(kis "$surum" 60)"
      sorun_kaydet "kurulu ikili calismiyor — ./kur.sh ile yeniden kur"
    fi
    # Tutarsızlık varsa TEK uyarı satırı (denetim bulgusu 3). Sağlam kurulumda
    # bu satır hiç basılmaz — rapor satır bütçesi (≤29) korunur.
    local tutarsiz=""
    if [ -n "${surum:-}" ] && [ "$surum" != "$SURUM" ]; then
      tutarsiz="ikili surum $surum, kur.sh bekleneni $SURUM"
    fi
    if [ -n "$k_surum" ] && [ -n "${surum:-}" ] && [ "$k_surum" != "$surum" ]; then
      tutarsiz="${tutarsiz:+$tutarsiz · }kunye surumu $k_surum, ikili $surum"
    fi
    if [ -n "$kunye_uyar" ]; then
      tutarsiz="${tutarsiz:+$tutarsiz · }$kunye_uyar"
    elif [ -z "$KUNYE_DOSYA" ]; then
      tutarsiz="${tutarsiz:+$tutarsiz · }derleme kunyesi yok (ikili hangi commit'ten geldigi izlenemiyor)"
    elif [ -n "$k_commit" ] && [ -n "$repo_head" ] && [ "$k_commit" != "$repo_head" ]; then
      tutarsiz="${tutarsiz:+$tutarsiz · }ikili commit $k_commit, repo HEAD $repo_head"
    fi
    [ "$k_kirli" = "1" ] && tutarsiz="${tutarsiz:+$tutarsiz · }derleme aninda calisma agaci kirliydi"
    if [ -n "$tutarsiz" ]; then
      satir "surum" uyar "$tutarsiz — ./kur.sh (gerekirse ALP_DERLE=1 ./kur.sh)"
      ayr "kunye dosyasi: ${KUNYE_DOSYA:-yok}"
      ayr "kur.sh SURUM=$SURUM · KANAL=$KANAL · repo HEAD=${repo_head:-?}"
    fi
  elif [ -f "$repo_bin" ]; then
    satir "ikili" hata "bin/opencode var ama kurulmamis (~/.opencode/bin/opencode yok) — ./kur.sh"
    sorun_kaydet "kurulum yapilmamis — once ./kur.sh calistir"
  else
    satir "ikili" hata "ne bin/opencode ne ~/.opencode/bin/opencode var — ./kur.sh"
    sorun_kaydet "ikili yok — ./kur.sh (gerekirse kaynaktan derler)"
  fi

  # 2) ikili biçimi (ELF + glibc) — hangi ikili varsa onu incele
  local incele=""
  [ -f "$kurulu_bin" ] && incele="$kurulu_bin"
  [ -z "$incele" ] && [ -f "$repo_bin" ] && incele="$repo_bin"
  if [ -n "$incele" ]; then
    local bicim glibc
    bicim="$(file -b "$incele" 2> /dev/null || echo '?')"
    case "$bicim" in
      *"ELF 64-bit"*"x86-64"*)
        glibc=""
        if command -v objdump > /dev/null 2>&1; then
          glibc="$(objdump -T "$incele" 2> /dev/null | grep -o 'GLIBC_[0-9.]*' | sort -V | tail -1)"
        fi
        satir "bicim" ok "ELF 64-bit x86-64${glibc:+ · en yuksek $glibc (RHEL9=2.34 RHEL10=2.39)}"
        ;;
      *)
        satir "bicim" hata "beklenmeyen ikili bicimi: $(kis "$bicim" 55)"
        sorun_kaydet "ikili bicimi yanlis (x86-64 degil) — dogru paketi al"
        ;;
    esac
    ayr "incelenen ikili: $incele"
  else
    satir "bicim" uyar "ikili yok — bicim kontrolu atlandi"
  fi

  # 3) env dosyası
  if [ -f "$KOK/env" ]; then
    local izin eksik=""
    izin="$(stat -c '%a' "$KOK/env" 2> /dev/null || echo '?')"
    # shellcheck disable=SC1090
    (. "$KOK/env" 2> /dev/null; for d in KURUM_URL KURUM_KEY MODEL_ID; do [ -n "${!d:-}" ] || exit 1; done) \
      || eksik="eksik satir var"
    # Doldurulmamış şablon: KURUM_URL'de `KURUM_ENDPOINT`, MODEL_ID'de `<...>`
    # (T12 — gerçek model yolu repoda durmaz, uçtan `/v1/models` ile alınır).
    local sablon=""
    if grep -q 'KURUM_ENDPOINT' "$KOK/env" 2> /dev/null; then sablon="KURUM_ENDPOINT"; fi
    if grep -qE '^[[:space:]]*MODEL_ID=["'"'"']?<' "$KOK/env" 2> /dev/null; then
      sablon="${sablon:+$sablon + }MODEL_ID=<...>"
    fi
    if [ -n "$sablon" ]; then eksik="sablon degeri duruyor ($sablon)"; fi
    if [ -n "$eksik" ]; then
      satir "env" hata "$KOK/env — $eksik"
      sorun_kaydet "env doldurulmamis — $KOK/env icindeki 3 satiri doldur"
    else
      satir "env" ok "env dolu (KURUM_URL/KURUM_KEY/MODEL_ID) · izin $izin"
      [ "$izin" = "600" ] || satir "env" uyar "env izni $izin — 600 olmali (anahtar iceriyor): chmod 600 $KOK/env"
    fi
  else
    satir "env" hata "$KOK/env YOK — ./kur.sh calistir (env.example'dan otomatik olusturulur)"
    sorun_kaydet "env dosyasi yok — ./kur.sh (env.example'dan olusturur)"
  fi

  # 4) kurulu ayar (opencode.json)
  if [ -f "$kurulu_cfg" ]; then
    local izin gecerli=1
    izin="$(stat -c '%a' "$kurulu_cfg" 2> /dev/null || echo '?')"
    if [ -n "$PY" ] && ! "$PY" -c 'import json,sys; json.load(open(sys.argv[1]))' "$kurulu_cfg" 2> /dev/null; then
      gecerli=0
    fi
    if [ "$gecerli" -eq 0 ]; then
      satir "ayar" hata "$kurulu_cfg GECERSIZ JSON — ./kur.sh"
      sorun_kaydet "kurulu opencode.json bozuk — ./kur.sh yeniden yazar"
    elif grep -qE 'KURUM_ENDPOINT|MODEL_ID_YER_TUTUCU' "$kurulu_cfg"; then
      satir "ayar" hata "kurulu opencode.json'da sablon degeri duruyor — ./kur.sh"
      sorun_kaydet "kurulu ayar sablon halinde — ./kur.sh calistir"
    else
      satir "ayar" ok "opencode.json gecerli · sablon dolu · izin $izin"
      [ "$izin" = "600" ] || satir "ayar" uyar "opencode.json izni $izin — apiKey iceriyor, 600 olmali"
    fi
  else
    satir "ayar" hata "$kurulu_cfg YOK — ./kur.sh calistirilmamis"
    sorun_kaydet "kurulum yapilmamis — ./kur.sh calistir"
  fi

  # 5b) Kurum dışı beceriler: 2.x, kendi dizinimiz dışında ~/.claude/skills, ~/.agents/skills ve çalışma dizininden köke kadar
  # .claude/.agents/.opencode altındaki skills'i de yükler (core/src/config/discovery.ts, config/plugin/skill.ts). İlk dördü 2.x
  # ikilisi + `serve` ile ölçüldü (2026-11-25); .opencode, üst dizinler ve <ayar>/skill koddan (ölçülmedi). opencode ÇALIŞTIRILMAZ, dizinler sayılır: `debug skill` 2.x'te yok, `api GET /api/skill` eklentiler yüklenmeden boş döner.
  local bc_ek=" · dis beceri yok" bc_dizin bc_yol bc_kok bc_dis=0 bc_kaynak="" bc_ad="" bc_gor=" " bc_f bc_yerel="" bc_yerel_n=0 bc_yerel_ad=""
  bc_dizin="${OPS_CALISMA_KOK:-$HOME/ai/work/opencode}"
  # Sahada yazılan kurum becerileri (beceri-yaz, Alp 2026-12-01): iş kökündeki .opencode/skills — kurum dışı sayılmaz, adıyla gösterilir
  bc_yerel="$(cd "$bc_dizin/.opencode/skills" 2> /dev/null && pwd -P)" || bc_yerel=""
  [ -d "$bc_dizin" ] || bc_dizin="$HOME"
  bc_dizin="$(cd "$bc_dizin" 2> /dev/null && pwd -P)" || bc_dizin="$HOME" # göreli yol: dirname "." döngüsü olmasın
  local -a bc_kokler=("$HOME/.claude/skills" "$HOME/.agents/skills" "$ayar_dizin/skill")
  bc_yol="$bc_dizin"
  while :; do
    bc_kokler+=("${bc_yol%/}/.claude/skills" "${bc_yol%/}/.agents/skills" "${bc_yol%/}/.opencode/skills" "${bc_yol%/}/.opencode/skill")
    if [ "$bc_yol" = "/" ] || [ -z "$bc_yol" ]; then break; fi
    bc_yol="$(dirname "$bc_yol")"
  done
  for bc_kok in "${bc_kokler[@]}"; do
    [ -d "$bc_kok" ] || continue
    bc_kok="$(cd "$bc_kok" 2> /dev/null && pwd -P)" || continue
    case "$bc_gor" in *" $bc_kok "*) continue ;; esac
    bc_gor="$bc_gor$bc_kok "
    [ "$bc_kok" = "$(cd "$ayar_dizin/skills" 2> /dev/null && pwd -P)" ] && continue
    if [ -n "$bc_yerel" ] && [ "$bc_kok" = "$bc_yerel" ]; then
      while IFS= read -r bc_f; do
        [ -n "$bc_f" ] || continue
        bc_yerel_n=$((bc_yerel_n + 1))
        bc_yerel_ad="$bc_yerel_ad $(basename "$(dirname "$bc_f")")"
      done < <(find -L "$bc_kok" -name SKILL.md -type f 2> /dev/null)
      continue
    fi
    while IFS= read -r bc_f; do
      [ -n "$bc_f" ] || continue
      bc_dis=$((bc_dis + 1))
      bc_ad="$bc_ad $(basename "$(dirname "$bc_f")")"
      case " $bc_kaynak " in *" ${bc_kok/#$HOME/\~} "*) ;; *) bc_kaynak="${bc_kaynak:+$bc_kaynak }${bc_kok/#$HOME/\~}" ;; esac
    done < <(find -L "$bc_kok" -name SKILL.md -type f 2> /dev/null)
  done
  [ "$bc_dis" -eq 0 ] || bc_ek=""
  [ "$bc_yerel_n" -eq 0 ] || bc_ek="$bc_ek · yerel $bc_yerel_n ($(echo $bc_yerel_ad | tr ' ' ','))"

  # 5) beceriler + AGENTS.md
  local onayli park kurulu_beceri
  onayli="$(find "$KOK/knowledge/skills/approved" -mindepth 1 -maxdepth 1 -type d 2> /dev/null | wc -l)"
  park="$(find "$KOK/knowledge/skills/parked" -mindepth 1 -maxdepth 1 -type d 2> /dev/null | wc -l)"
  if [ -d "$ayar_dizin/skills" ]; then
    kurulu_beceri="$(find "$ayar_dizin/skills" -mindepth 1 -maxdepth 1 -type d | wc -l)"
    # G64: kurulu ama repoda (git) approved/parked'ta olmayan beceri = eski kalıntı (birleştirilmiş/silinmiş)
    local kurulu_kalinti="" b
    if command -v git > /dev/null 2>&1 && [ -d "$KOK/.git" ]; then
      for b in "$ayar_dizin/skills"/*/; do
        [ -d "$b" ] || continue
        b="$(basename "$b")"
        git -C "$KOK" ls-files --error-unmatch -- "knowledge/skills/approved/$b/SKILL.md" > /dev/null 2>&1 \
          || git -C "$KOK" ls-files --error-unmatch -- "knowledge/skills/parked/$b/SKILL.md" > /dev/null 2>&1 \
          || kurulu_kalinti="$kurulu_kalinti $b"
      done
    fi
    if [ -n "$kurulu_kalinti" ]; then
      satir "beceri" uyar "repoda olmayan eski beceri kurulu:$kurulu_kalinti — ./kur.sh (kalintiyi atlar)"
      sorun_kaydet "eski/kalinti beceri kurulu — ./kur.sh calistir"
    elif [ "$kurulu_beceri" -gt 0 ] && [ "$kurulu_beceri" -lt "$onayli" ]; then
      satir "beceri" uyar "kurulu $kurulu_beceri < approved $onayli — yeni beceriler kurulmamis (./kur.sh)"
    elif [ "$kurulu_beceri" -gt 0 ]; then
      satir "beceri" ok "kurulu $kurulu_beceri · repo: approved $onayli + parked $park$bc_ek"
    else
      satir "beceri" uyar "kurulu beceri dizini bos — ./kur.sh"
    fi
  else
    satir "beceri" hata "$ayar_dizin/skills YOK — ./kur.sh calistirilmamis"
    sorun_kaydet "beceriler kurulmamis — ./kur.sh calistir"
  fi
  # 5b çıktısı: dış beceri yoksa ayrı satır basılmaz, "beceri" satırına eklenir (rapor satır bütçesi, duman T2).
  if [ "$bc_dis" -gt 0 ]; then
    satir "dis-beceri" uyar "kurum disi $bc_dis beceri yuklenir ($bc_kaynak) — Doktor'a bildir"
    ayr "dis beceriler:$bc_ad"
    sorun_kaydet "opencode kurum disi beceri yukluyor ($bc_kaynak):$bc_ad"
  fi
  if [ -f "$ayar_dizin/AGENTS.md" ]; then
    satir "AGENTS" ok "kurulu: ~/.config/opencode/AGENTS.md"
  else
    satir "AGENTS" hata "AGENTS.md kurulu degil (kurum kurallari yuklenmez) — ./kur.sh"
    sorun_kaydet "AGENTS.md kurulu degil — ./kur.sh calistir"
  fi
  # Fare: varsayılan açık (2026-12-22); kapalıysa kullanıcının ALP_TUI_FARE=0 seçimi.
  if grep -Eq '"mouse"[[:space:]]*:[[:space:]]*true' "$ayar_dizin/cli.json" 2> /dev/null; then
    satir "fare" ok "acik (ALP_TUI_FARE=1 secimi) — kapatmak: ALP_TUI_FARE=0 ./kur.sh"
  elif grep -Eq '"mouse"[[:space:]]*:[[:space:]]*false' "$ayar_dizin/cli.json" 2> /dev/null; then
    satir "fare" ok "kapali (varsayilan) — secim/kopya terminalde; acmak: ALP_TUI_FARE=1 ./kur.sh"
  else
    satir "fare" ok "cli.json'da mouse ayari yok — upstream varsayilani (acik)"
  fi
  # Güvenlik kilitleri + audit (ADR-0004/0005): eklenti ve içe aktardığı lib/ dosyaları yerinde mi? Biri eksikse
  # opencode eklentiyi YÜKLEYEMEZ ve kilitler SESSİZCE devre dışı kalır — bu yüzden hata satırı.
  local eklenti_dosya="$ayar_dizin/plugins/guvenlik-v2.ts" eksik_lib=""
  if [ -f "$eklenti_dosya" ]; then
    local mod
    for mod in $(sed -n 's#^import .* from "\./\(lib/[a-z0-9_-]*\)".*#\1#p' "$eklenti_dosya" | sort -u); do
      [ -f "$ayar_dizin/plugins/$mod.ts" ] || eksik_lib="$eksik_lib $mod.ts"
    done
    if [ -n "$eksik_lib" ]; then
      satir "kilit" hata "eklenti var ama eksik:$eksik_lib — kilitler/audit YUKLENMEZ (./kur.sh)"
      sorun_kaydet "guvenlik eklentisi eksik dosya:$eksik_lib — ./kur.sh"
    elif motor_2x_mi "$kurulu_bin" "$k_commit"; [ $? -eq 1 ]; then
      satir "kilit" hata "motor 1.x (ikili commit ${k_commit:-?}) — guvenlik-v2 2.x kancalari calismaz, kilitler/audit DEVRE DISI"
      sorun_kaydet "kilitler devre disi: kurulu ikili 1.x motor — derleme basarisiz olmus olabilir, ./kur.sh ciktisina bak"
    elif [ "${OPS_AGENT_KAPI:-}" = "GOZLEM" ]; then
      satir "kilit" uyar "eklenti kurulu ama GOZLEM modu (OPS_AGENT_KAPI=GOZLEM) — kilitler engellemez"
    else
      satir "kilit" ok "guvenlik kilitleri + audit kurulu (K1-K7, kilitli mod)"
    fi
  else
    satir "kilit" hata "guvenlik eklentisi kurulu degil — kilitler/audit YOK (./kur.sh)"
    sorun_kaydet "guvenlik eklentisi (guvenlik-v2.ts) kurulu degil — ./kur.sh"
  fi

  # 6) knowledge iskeleti
  local iskelet=(skills/approved skills/parked skills/experimental skills/generated runbooks
    incidents lessons-learned operations-notes architecture roadmap policy)
  local eksik_dizin="" d
  for d in "${iskelet[@]}"; do
    [ -d "$KOK/knowledge/$d" ] || eksik_dizin="$eksik_dizin $d"
  done
  if [ -z "$eksik_dizin" ]; then
    satir "knowledge" ok "iskelet tam (${#iskelet[@]} dizin)"
  else
    satir "knowledge" hata "eksik dizin:$(kis "$eksik_dizin" 55)"
    sorun_kaydet "knowledge iskeleti eksik — depo eksik senkronlanmis (git/rsync)"
  fi

  # 7) ripgrep
  if command -v rg > /dev/null 2>&1; then
    satir "rg" ok "PATH'te: $(command -v rg) ($(rg --version 2> /dev/null | head -1))"
  elif [ -x "$rg_dizin/rg" ]; then
    satir "rg" ok "kurulu: ~/.cache/opencode/bin/rg ($("$rg_dizin/rg" --version 2> /dev/null | head -1))"
  else
    satir "rg" hata "rg YOK — grep/glob araclari kurum aginda kirilir (./kur.sh)"
    sorun_kaydet "ripgrep yok — ./kur.sh (bin/ripgrep.tar.xz gerekir)"
  fi

  # 8) izin özeti + bağlam penceresi
  if [ -f "$kurulu_cfg" ] && [ -n "$PY" ]; then
    local ozet
    ozet="$("$PY" - "$kurulu_cfg" << 'PY' 2> /dev/null
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    sys.exit(0)
p = d.get("permission", {})
yildiz = lambda v: v.get("*") if isinstance(v, dict) else v
bash_yildiz = yildiz(p.get("bash", {}))
ctx = "?"
for _, sag in (d.get("provider") or {}).items():
    for _, m in (sag.get("models") or {}).items():
        ctx = (m.get("limit") or {}).get("context") or "?"
print("ozet\tedit=%s read=%s ext_dir=%s bash.*=%s ctx=%s" % (
    yildiz(p.get("edit")), yildiz(p.get("read")), p.get("external_directory"), bash_yildiz, ctx))
if yildiz(p.get("edit")) == "allow":
    print("ihlal\tedit=allow — THREAT-MODEL.md §4 mutlak sinirini ihlal ediyor")
if p.get("external_directory") != "ask":
    print("uyari\texternal_directory beklenen 'ask' degil: %s" % p.get("external_directory"))
PY
)"
    local metin
    metin="$(printf '%s\n' "$ozet" | grep '^ozet' | cut -f2-)"
    if printf '%s\n' "$ozet" | grep -q '^ihlal'; then
      satir "izin" hata "$(printf '%s\n' "$ozet" | grep '^ihlal' | cut -f2-)"
      sorun_kaydet "izin ihlali: edit=allow — engine/opencode.json duzelt, ./kur.sh"
    elif printf '%s\n' "$ozet" | grep -q '^uyari'; then
      satir "izin" uyar "$(printf '%s\n' "$ozet" | grep '^uyari' | cut -f2-)"
      ayr "$metin"
    elif [ -n "$metin" ]; then
      satir "izin" ok "$metin"
    else
      satir "izin" uyar "izin ozeti okunamadi (opencode.json ayristirilamadi)"
    fi
  else
    satir "izin" uyar "izin ozeti atlandi (kurulu opencode.json yok veya python3 yok)"
  fi

  # 9) kısayol
  local kisayol
  kisayol="$(command -v opencode 2> /dev/null || true)"
  if [ -n "$kisayol" ]; then
    local hedef
    hedef="$(readlink -f "$kisayol" 2> /dev/null || echo "$kisayol")"
    if [ "$hedef" = "$(readlink -f "$kurulu_bin" 2> /dev/null || echo "$kurulu_bin")" ]; then
      satir "kisayol" ok "$kisayol -> ~/.opencode/bin/opencode"
    else
      satir "kisayol" uyar "PATH'teki '$kisayol' baska hedefi gosteriyor: $(kis_son "$hedef" 35)"
      ayr "beklenen: $kurulu_bin"
      ayr "bulunan : $hedef"
      ayr "duzeltmek icin: ./kur.sh (eskisini yedekler, kisayolu cevirir)"
    fi
  else
    satir "kisayol" uyar "'opencode' PATH'te yok — ./kur.sh veya tam yolla calistir"
  fi

  # 10) terminal karakter kümesi (A21) — TUI spinner'ı braille glifleri kullanır
  #     (packages/tui/src/component/spinner.tsx). Locale UTF-8 degilse ekranda kutu/"?" cikar.
  #     SESSIZ KURAL: yalnız sorun varsa satır basar → saglam kurulumda rapor uzamaz (A2, ≤29 satır).
  local yerel="${LC_ALL:-${LC_CTYPE:-${LANG:-}}}"
  case "$yerel" in
    *UTF-8* | *utf-8* | *UTF8* | *utf8*) ;;
    *)
      satir "locale" uyar "karakter kumesi UTF-8 degil (${yerel:-bos}) — TUI glifleri kutu/? cikar: export LANG=C.UTF-8"
      ayr "kalici cozum: ~/.bashrc icine 'export LANG=C.UTF-8' (ya da tr_TR.UTF-8 kuruluysa o)"
      ayr "MobaXterm tarafi: Settings > Terminal > Font = UTF-8 destekli + Charset = UTF-8"
      ayr "gecici cozum: TUI icinde Ctrl+P > 'Disable animations' (animasyon glifleri kapanir)"
      ;;
  esac

  # tam modda burada bitmez — uç teşhisi de aynı rapora eklenir, tek SORUN satırı sonda.
  if [ "$MOD" != "kurulum" ]; then return 0; fi
  if [ -n "$SORUN" ]; then bitir 1 "$SORUN"; fi
  if [ "$HATA" -gt 0 ]; then bitir 1 "kurulumda $HATA hata — yukaridaki ✗ satirlarina bak"; fi
  bitir 0 "yok — kurulum saglam ($UYARI uyari). Uc testi icin: ./kur.sh kontrol"
}

# <url> -> host:port (varsa kullanıcı bilgisi atılır; anahtar hiçbir yerde basılmaz)
host_port() {
  local kalan="${1#*://}"
  kalan="${kalan%%/*}"
  printf '%s' "${kalan##*@}"
}

kontrol() {
  # Kontrol salt okunurdur ve her adımın çıkış kodunu KENDİ yorumlar: `set -e`
  # burada kapalıdır (ilk 404'te betiğin ölmesi raporu yarıda keserdi).
  set +e

  GENISLIK=100
  [ "$AYRINTILI" -eq 1 ] && GENISLIK=100000

  if [ "$MOD" = "kurulum" ] || [ "$MOD" = "tam" ]; then kontrol_kurulum; fi

  # =========================================================================
  #  uç teşhisi
  # =========================================================================
  # Kabukta zaten export edilmiş değerler env dosyasını EZER (kaçış kapısı),
  # argümanlar da hepsini ezer.
  local ONCEKI_URL="${KURUM_URL:-}"
  local ONCEKI_KEY="${KURUM_KEY:-}"
  local ONCEKI_MODEL="${MODEL_ID:-}"
  local ONCEKI_PENCERE="${KURUM_MAX_CONTEXT:-}"
  # opsiyonel ikinci uç (karşılaştırma) — yalnız KURUM_URL_2 doluysa devreye girer
  local ONCEKI_URL2="${KURUM_URL_2:-}"
  local ONCEKI_KEY2="${KURUM_KEY_2:-}"
  local ONCEKI_MODEL2="${MODEL_ID_2:-}"

  ENV_DOSYASI="$KOK/env"
  if [ -f "$ENV_DOSYASI" ]; then
    # shellcheck disable=SC1090
    . "$ENV_DOSYASI"
    ENV_KAYNAK="$ENV_DOSYASI"
  else
    ENV_KAYNAK="(env yok — kabuk degiskenleri/argumanlar)"
  fi

  [ -n "$ONCEKI_URL" ] && KURUM_URL="$ONCEKI_URL"
  [ -n "$ONCEKI_KEY" ] && KURUM_KEY="$ONCEKI_KEY"
  [ -n "$ONCEKI_MODEL" ] && MODEL_ID="$ONCEKI_MODEL"
  [ -n "$ONCEKI_PENCERE" ] && KURUM_MAX_CONTEXT="$ONCEKI_PENCERE"
  [ -n "$ARG_URL" ] && KURUM_URL="$ARG_URL"
  [ -n "$ARG_KEY" ] && KURUM_KEY="$ARG_KEY"
  [ -n "$ARG_MODEL" ] && MODEL_ID="$ARG_MODEL"
  [ -n "$ONCEKI_URL2" ] && KURUM_URL_2="$ONCEKI_URL2"
  [ -n "$ONCEKI_KEY2" ] && KURUM_KEY_2="$ONCEKI_KEY2"
  [ -n "$ONCEKI_MODEL2" ] && MODEL_ID_2="$ONCEKI_MODEL2"

  URL="${KURUM_URL:-}"
  KEY="${KURUM_KEY:-}"
  MODEL="${MODEL_ID:-}"
  PENCERE_ENV="${KURUM_MAX_CONTEXT:-}"
  # ikinci uç: yalnız URL2 doluysa karşılaştırma yapılır; anahtar/model boşsa 1. ucunki kullanılır
  URL2="${KURUM_URL_2:-}"
  KEY2="${KURUM_KEY_2:-}"
  MODEL2="${MODEL_ID_2:-}"

  # T12: MODEL_ID şablonda `<model-kimligi>` yer tutucusudur — boş değil ama dolu da
  # değil; doldurulmuş bir değerden `<` ile ayrılır (URL için aynı desen: satır ~1410).
  MODEL_SABLON=0
  case "$MODEL" in *'<'*) MODEL_SABLON=1 ;; esac

  if [ -z "$URL" ] || [ -z "$MODEL" ] || [ "$MODEL_SABLON" = 1 ]; then
    if [ "$MOD" = "tam" ]; then printf '%s\n' "$CIZGI"; else printf '== opencode UC KONTROL\n'; fi
    satir "env" hata "$ENV_DOSYASI — KURUM_URL ve/veya MODEL_ID bos/sablon"
    if [ ! -f "$ENV_DOSYASI" ]; then
      duz "olustur: ./kur.sh (env.local, yoksa env.example sablonundan env uretir — sonra doldur)"
    fi
    duz "gerekli satirlar: KURUM_URL=http(s)://<uc>:<port>/v1 · KURUM_KEY=dummy · MODEL_ID=<uctaki id>"
    bitir 2 "${SORUN:-env eksik — KURUM_URL/MODEL_ID doldurulmamis ($ENV_DOSYASI)}"
  fi
  [ -n "$KEY" ] || KEY="dummy"
  [ -n "$KEY2" ] || KEY2="$KEY"
  [ -n "$MODEL2" ] || MODEL2="$MODEL"

  if ! command -v curl > /dev/null 2>&1; then
    if [ "$MOD" = "tam" ]; then printf '%s\n' "$CIZGI"; else printf '== opencode UC KONTROL\n'; fi
    bitir 3 "${SORUN:-curl yok — uc teshisi curl olmadan calisamaz (dnf install curl)}"
  fi

  TMP="$(mktemp -d "${TMPDIR:-/tmp}/kur-kontrol.XXXXXX")" || {
    hata "geçici dizin oluşturulamadı"
    exit 3
  }
  trap 'rm -rf "$TMP"' EXIT
  umask 077

  # Anahtar "ps" çıktısında görünmesin diye curl'e config dosyasıyla verilir.
  CURL_CFG="$TMP/curl.cfg"
  {
    printf 'silent\n'
    printf 'show-error\n'
    printf 'header = "Authorization: Bearer %s"\n' "$KEY"
    printf 'header = "Content-Type: application/json"\n'
  } > "$CURL_CFG"
  chmod 600 "$CURL_CFG" 2> /dev/null || true

  KOK_URL="${URL%/}"

  # --- başlık (bölüm ayracı + başlık TEK satır: rapor bütçesi ≤29) ---------
  if [ "$MOD" != "tam" ]; then
    printf '== opencode UC KONTROL · %s · %s\n' "$(date '+%Y-%m-%d %H:%M')" "$(hostname)"
  fi
  bolum "KURUM AI UCU · $KOK_URL"
  duz "model: $MODEL · anahtar: $(maskele "$KEY") · zaman asimi ${ZAMAN_ASIMI} sn"
  ayr "ayar kaynagi: $ENV_KAYNAK"
  [ -n "$PY" ] || satir "python3" uyar "python3 yok — JSON ayrintilari (model listesi, pencere) sinirli"

  # --- 1) URL biçimi -------------------------------------------------------
  URL_SORUN=""
  case "$URL" in
    http://* | https://*) ;;
    *) URL_SORUN="sema yok/yanlis (http:// veya https:// ile baslamali)" ;;
  esac
  case "$URL" in
    *KURUM_ENDPOINT* | *ornek.local* | *'<'*) URL_SORUN="sablon degeri iceriyor — env doldurulmamis" ;;
  esac
  case "$URL" in
    *[[:space:]]*) URL_SORUN="URL bosluk iceriyor (env satirinda tirnak/bosluk hatasi)" ;;
  esac

  KALAN="${URL#*://}"
  KALAN="${KALAN%%/*}"
  KULLANICI_KISMI="${KALAN##*@}"
  HOST="${KULLANICI_KISMI%%:*}"
  PORT=""
  case "$KULLANICI_KISMI" in
    *:*) PORT="${KULLANICI_KISMI##*:}" ;;
  esac
  if [ -z "$PORT" ]; then
    case "$URL" in
      https://*) PORT=443 ;;
      *) PORT=80 ;;
    esac
    PORT_NOT=" (varsayilan)"
  else
    PORT_NOT=""
  fi

  if [ -n "$URL_SORUN" ]; then
    satir "URL" hata "$URL_SORUN"
    sorun_kaydet "KURUM_URL bicimi hatali — $URL_SORUN ($ENV_DOSYASI)"
  else
    SON_EK=""
    case "$URL" in
      */v1) SON_EK="sonu /v1 (beklenen)" ;;
      */v1/) SON_EK="sonda fazladan '/' — kirpiliyor, env'i duzeltmek daha iyi" ;;
      */v1/*) SON_EK="/v1 sonrasi yol var: ${URL##*/v1}" ;;
      *) SON_EK="/v1 ile bitmiyor (OpenAI uyumlu uclarda kok genelde .../v1)" ;;
    esac
    case "$URL" in
      */v1) satir "URL" ok "host $HOST · port ${PORT}${PORT_NOT} · $SON_EK" ;;
      *) satir "URL" uyar "host $HOST · port ${PORT}${PORT_NOT} · $SON_EK" ;;
    esac
    ayr "istekler: $(uc_ver models) · $(uc_ver chat/completions)"
  fi

  # --- 2+3) ag: DNS + TCP (tek satirda) -----------------------------------
  # İki ayrı satırdı; rapor bütçesi (≤29) için birleştirildi. Bilgi aynı:
  # çözümlenen IP('ler) · portun açık olup olmadığı · tanımlı proxy değişkenleri.
  DNS_DURUM="ok"; DNS_METIN=""
  if printf '%s' "$HOST" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'; then
    DNS_METIN="IP $HOST (DNS gerekmiyor)"
  elif command -v getent > /dev/null 2>&1; then
    IPLER="$(getent ahosts "$HOST" 2> /dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')"
    if [ -n "${IPLER// /}" ]; then
      DNS_METIN="DNS $HOST -> ${IPLER% }"
    else
      DNS_DURUM="hata"; DNS_METIN="DNS $HOST cozumlenemedi (opencode da ayni hatayi alir)"
      sorun_kaydet "DNS cozulemiyor — $HOST (kontrol: cat /etc/resolv.conf · grep $HOST /etc/hosts)"
    fi
  elif [ -n "$PY" ]; then
    IPLER="$("$PY" -c 'import socket,sys
try:
    print(" ".join(sorted({x[4][0] for x in socket.getaddrinfo(sys.argv[1], None)})))
except Exception:
    pass' "$HOST" 2> /dev/null)"
    if [ -n "$IPLER" ]; then
      DNS_METIN="DNS $HOST -> $IPLER"
    else
      DNS_DURUM="hata"; DNS_METIN="DNS $HOST cozumlenemedi"
      sorun_kaydet "DNS cozulemiyor — $HOST"
    fi
  else
    DNS_DURUM="uyar"; DNS_METIN="DNS kontrolu atlandi (getent/python3 yok)"
  fi

  PROXY_NOT=""
  for degisken in http_proxy https_proxy HTTP_PROXY HTTPS_PROXY no_proxy NO_PROXY; do
    [ -n "${!degisken:-}" ] && PROXY_NOT="$PROXY_NOT $degisken"
  done
  [ -n "$PROXY_NOT" ] && PROXY_NOT=" · proxy:$PROXY_NOT"
  TCP_DURUM="ok"
  if timeout 10 bash -c "exec 3<>/dev/tcp/$HOST/$PORT" 2> /dev/null; then
    TCP_METIN="TCP $PORT acik"
  else
    TCP_DURUM="hata"; TCP_METIN="TCP $PORT KAPALI (guvenlik duvari/yanlis port/proxy)"
    sorun_kaydet "uc erisilemiyor (TCP $HOST:$PORT kapali) — ping $HOST · ss -tlnp (uc makinede)"
  fi

  AG_DURUM="ok"
  case "$DNS_DURUM$TCP_DURUM" in
    *hata*) AG_DURUM="hata" ;;
    *uyar*) AG_DURUM="uyar" ;;
  esac
  satir "ag" "$AG_DURUM" "$DNS_METIN · ${TCP_METIN}${PROXY_NOT}"

  # --- 4) GET /models ------------------------------------------------------
  MODELS_GOVDE="$TMP/models.json"
  MODEL_LISTESI=""
  MODEL_SAYISI=0
  MODEL_BULUNDU=0
  cikti="$(curl -K "$CURL_CFG" --max-time "$ZAMAN_ASIMI" -o "$MODELS_GOVDE" \
    -w '%{http_code} %{time_total}' "$(uc_ver models)" 2> "$TMP/models.err")"
  curl_kod=$?
  MODELS_DURUM="${cikti%% *}"
  MODELS_SURE="${cikti##* }"
  if [ $curl_kod -ne 0 ]; then
    curl_hata="$(tr -d '\n' < "$TMP/models.err" | cut -c1-120)"
    satir "/models" hata "istek basarisiz (curl $curl_kod): $curl_hata"
    sorun_kaydet "uc erisilemiyor (curl $curl_kod) — $curl_hata"
  elif [ "$MODELS_DURUM" = "200" ]; then
    MODEL_LISTESI="$(json_al model-listesi "$MODELS_GOVDE" | sed '/^$/d')"
    if [ -z "$MODEL_LISTESI" ] && [ -z "$PY" ]; then
      MODEL_LISTESI="$(grep -o '"id"[[:space:]]*:[[:space:]]*"[^"]*"' "$MODELS_GOVDE" | sed 's/.*"\([^"]*\)"$/\1/')"
    fi
    if [ -n "$MODEL_LISTESI" ]; then
      MODEL_SAYISI="$(printf '%s\n' "$MODEL_LISTESI" | wc -l | tr -d ' ')"
      if printf '%s\n' "$MODEL_LISTESI" | grep -Fxq "$MODEL"; then
        MODEL_BULUNDU=1
        satir "/models" ok "HTTP 200 · $(sn "$MODELS_SURE") sn · $MODEL_SAYISI model · MODEL_ID listede"
      else
        satir "/models" hata "HTTP 200 · $MODEL_SAYISI model · MODEL_ID listede YOK"
        sorun_kaydet "MODEL_ID ucta yok — $MODEL (listeden birebir kopyala, sonra ./kur.sh)"
        # hata durumunda aday modelleri göster (kısa modda en fazla 3)
        if [ "$AYRINTILI" -eq 1 ]; then
          printf '%s\n' "$MODEL_LISTESI" | while IFS= read -r m; do
            printf '             - %s\n' "$m"
          done
        else
          printf '%s\n' "$MODEL_LISTESI" | head -3 | while IFS= read -r m; do
            printf '             - %s\n' "$(kis "$m" 80)"
          done
        fi
      fi
      if [ "$AYRINTILI" -eq 1 ] && [ "$MODEL_BULUNDU" -eq 1 ]; then
        printf '%s\n' "$MODEL_LISTESI" | while IFS= read -r m; do
          printf '             - %s\n' "$m"
        done
      fi
    else
      satir "/models" uyar "HTTP 200 ama model listesi ayristirilamadi (beklenmeyen JSON)"
      ayr "ham govde: $(tr -d '\n' < "$MODELS_GOVDE" | cut -c1-200)"
    fi
  else
    mesaj="$(json_al hata-mesaji "$MODELS_GOVDE")"
    [ -z "$mesaj" ] && mesaj="$(tr -d '\n' < "$MODELS_GOVDE" | cut -c1-120)"
    satir "/models" hata "HTTP $MODELS_DURUM · $(kis "$mesaj" 50)"
    case "$MODELS_DURUM" in
      401 | 403) sorun_kaydet "kimlik dogrulama — /models HTTP $MODELS_DURUM, KURUM_KEY yanlis/eksik ($ENV_DOSYASI)" ;;
      404) sorun_kaydet "/models HTTP 404 — KURUM_URL gercekten /v1 koku mu? ($KOK_URL)" ;;
      000) sorun_kaydet "uc yanit vermedi (HTTP 000) — TLS/proxy/zaman asimi" ;;
      *) sorun_kaydet "/models HTTP $MODELS_DURUM — $(kis "$mesaj" 60)" ;;
    esac
  fi

  # --- 5) POST /chat/completions (akışsız) ---------------------------------
  SOHBET_OK=0
  MODEL_JSON="$(printf '%s' "$MODEL" | sed 's/\\/\\\\/g; s/"/\\"/g; s/^/"/; s/$/"/')"
  ISTEK="$TMP/chat.json"
  cat > "$ISTEK" << JSON
{"model": $MODEL_JSON,
 "messages": [{"role": "user", "content": "Yalnizca OK yaz."}],
 "max_tokens": 16, "temperature": 0, "stream": false}
JSON
  SOHBET_GOVDE="$TMP/chat-cevap.json"
  cikti="$(curl -K "$CURL_CFG" --max-time "$ZAMAN_ASIMI" -o "$SOHBET_GOVDE" \
    -w '%{http_code} %{time_total}' -d @"$ISTEK" "$(uc_ver chat/completions)" 2> "$TMP/chat.err")"
  curl_kod=$?
  SOHBET_DURUM="${cikti%% *}"
  SOHBET_SURE="${cikti##* }"
  if [ $curl_kod -ne 0 ]; then
    curl_hata="$(tr -d '\n' < "$TMP/chat.err" | cut -c1-120)"
    satir "chat" hata "istek basarisiz (curl $curl_kod): $curl_hata"
    sorun_kaydet "/chat/completions istegi basarisiz (curl $curl_kod) — $curl_hata"
  elif [ "$SOHBET_DURUM" = "200" ]; then
    SOHBET_OK=1
    ayrinti="$(json_al sohbet-cevabi "$SOHBET_GOVDE")"
    bitis="$(printf '%s\n' "$ayrinti" | grep '^bitis' | cut -f2-)"
    kullanim="$(printf '%s\n' "$ayrinti" | grep '^kullanim' | cut -f2-)"
    satir "chat" ok "HTTP 200 · $(sn "$SOHBET_SURE") sn${bitis:+ · finish=$bitis}${kullanim:+ · $kullanim}"
    if [ "$AYRINTILI" -eq 1 ]; then
      printf '%s\n' "$ayrinti" | while IFS=$'\t' read -r etiket deger; do
        [ -n "$etiket" ] && printf '             %s: %s\n' "$etiket" "$deger"
      done
    fi
  else
    mesaj="$(json_al hata-mesaji "$SOHBET_GOVDE")"
    [ -z "$mesaj" ] && mesaj="$(tr -d '\n' < "$SOHBET_GOVDE" | cut -c1-120)"
    satir "chat" hata "HTTP $SOHBET_DURUM · $(kis "$mesaj" 50)"
    sorun_kaydet "/chat/completions HTTP $SOHBET_DURUM — $(kis "$mesaj" 60)"
  fi

  # --- 6) akış (stream) — opencode HER ZAMAN akış kullanır -----------------
  AKIS_OK=0
  ISTEK_AKIS="$TMP/chat-stream.json"
  sed 's/"stream": false/"stream": true/' "$ISTEK" > "$ISTEK_AKIS"
  AKIS_GOVDE="$TMP/stream.txt"
  cikti="$(curl -K "$CURL_CFG" -N --max-time "$ZAMAN_ASIMI" -o "$AKIS_GOVDE" \
    -w '%{http_code} %{time_starttransfer} %{time_total}' -d @"$ISTEK_AKIS" \
    "$(uc_ver chat/completions)" 2> "$TMP/stream.err")"
  curl_kod=$?
  AKIS_DURUM="$(printf '%s' "$cikti" | awk '{print $1}')"
  AKIS_ILK="$(printf '%s' "$cikti" | awk '{print $2}')"
  AKIS_TOPLAM="$(printf '%s' "$cikti" | awk '{print $3}')"
  if [ $curl_kod -ne 0 ]; then
    curl_hata="$(tr -d '\n' < "$TMP/stream.err" | cut -c1-100)"
    satir "stream" hata "istek basarisiz (curl $curl_kod): $curl_hata"
    if [ "$curl_kod" = "28" ]; then
      sorun_kaydet "stream zaman asimi (curl 28) — uc akisi hic baslatmiyor / proxy tamponluyor"
    else
      sorun_kaydet "stream basarisiz (curl $curl_kod) — $curl_hata"
    fi
  elif [ "$AKIS_DURUM" = "200" ]; then
    parca="$(grep -c '^data:' "$AKIS_GOVDE" 2> /dev/null || true)"
    parca="$(printf '%s' "$parca" | tr -dc '0-9')"
    [ -n "$parca" ] || parca=0
    if [ "$parca" -gt 0 ]; then
      AKIS_OK=1
      if grep -q '^data: \[DONE\]' "$AKIS_GOVDE"; then
        satir "stream" ok "HTTP 200 · $parca SSE parcasi · ilk bayt $(sn "$AKIS_ILK") sn · [DONE] ile kapandi"
      else
        satir "stream" uyar "HTTP 200 · $parca parca · [DONE] YOK — baglanti yarida kopmus olabilir"
      fi
      ayr "ilk bayt ${AKIS_ILK} sn · toplam ${AKIS_TOPLAM} sn (ham)"
    else
      satir "stream" hata "HTTP 200 ama SSE parcasi yok — uc text/event-stream dondurmuyor"
      sorun_kaydet "stream calismiyor (HTTP 200, SSE parcasi 0) — proxy tamponluyor (nginx: proxy_buffering off)"
    fi
  else
    mesaj="$(json_al hata-mesaji "$AKIS_GOVDE")"
    [ -z "$mesaj" ] && mesaj="$(tr -d '\n' < "$AKIS_GOVDE" | cut -c1-120)"
    satir "stream" hata "HTTP $AKIS_DURUM (akissiz istek $SOHBET_DURUM dondu) · $(kis "$mesaj" 35)"
    sorun_kaydet "stream HTTP $AKIS_DURUM — $(kis "$mesaj" 60)"
  fi

  # --- 7) tool_call --------------------------------------------------------
  ARAC_OK=0
  ARAC_DESTEK_YOK=0
  ISTEK_ARAC="$TMP/chat-tool.json"
  cat > "$ISTEK_ARAC" << JSON
{"model": $MODEL_JSON,
 "messages": [{"role": "user", "content": "Ankara'nin hava durumunu ogren. Bunun icin araci kullan."}],
 "tools": [{"type": "function", "function": {"name": "hava_durumu",
   "description": "Bir sehrin hava durumunu dondurur",
   "parameters": {"type": "object", "properties": {"sehir": {"type": "string", "description": "sehir adi"}},
     "required": ["sehir"]}}}],
 "tool_choice": "auto", "max_tokens": 128, "temperature": 0, "stream": false}
JSON
  ARAC_GOVDE="$TMP/tool.json"
  cikti="$(curl -K "$CURL_CFG" --max-time "$ZAMAN_ASIMI" -o "$ARAC_GOVDE" \
    -w '%{http_code} %{time_total}' -d @"$ISTEK_ARAC" "$(uc_ver chat/completions)" 2> "$TMP/tool.err")"
  curl_kod=$?
  ARAC_DURUM="${cikti%% *}"
  ARAC_SURE="${cikti##* }"
  if [ $curl_kod -ne 0 ]; then
    satir "tool_call" uyar "istek basarisiz (curl $curl_kod)"
  elif [ "$ARAC_DURUM" = "200" ]; then
    sonuc="$(json_al arac-cagrisi "$ARAC_GOVDE")"
    if printf '%s' "$sonuc" | grep -q '^ad	'; then
      ARAC_OK=1
      satir "tool_call" ok "HTTP 200 · $(sn "$ARAC_SURE") sn · model araci cagirdi: $(printf '%s\n' "$sonuc" | grep '^ad' | cut -f2-)"
      ayr "argüman: $(printf '%s\n' "$sonuc" | grep '^argüman' | cut -f2-)"
    elif grep -q '"tool_calls"' "$ARAC_GOVDE"; then
      ARAC_OK=1
      satir "tool_call" ok "HTTP 200 · yanitta tool_calls var"
    else
      satir "tool_call" uyar "HTTP 200 ama model araci cagirmadi (duz metin dondu) — ajan modu guvenilmez"
      ayr "$(printf '%s' "$sonuc" | cut -c1-160)"
    fi
  else
    ARAC_DESTEK_YOK=1
    mesaj="$(json_al hata-mesaji "$ARAC_GOVDE")"
    [ -z "$mesaj" ] && mesaj="$(tr -d '\n' < "$ARAC_GOVDE" | cut -c1-120)"
    satir "tool_call" hata "HTTP $ARAC_DURUM — uc 'tools' alanini kabul etmedi · $(kis "$mesaj" 30)"
    sorun_kaydet "uc tool_call kabul etmiyor (HTTP $ARAC_DURUM) — opencode her istege arac semasi ekler"
  fi

  # --- 8) bağlam penceresi + kurulu ayar karşılaştırması -------------------
  PENCERE_UC=""
  if [ -s "$MODELS_GOVDE" ]; then
    satir_pencere="$(json_al pencere "$MODELS_GOVDE" | grep -F "$MODEL" | head -1)"
    [ -n "$satir_pencere" ] && PENCERE_UC="$(printf '%s' "$satir_pencere" | cut -f3)"
  fi
  AYAR="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/opencode.json"
  AYAR_NOT=""
  if [ -f "$AYAR" ] && [ -n "$PY" ]; then
    kurulu="$("$PY" - "$AYAR" << 'PY' 2> /dev/null || true
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        cfg = json.load(handle)
except Exception:
    sys.exit(0)
for ad, saglayici in (cfg.get("provider") or {}).items():
    taban = ((saglayici.get("options") or {}).get("baseURL")) or ""
    for anahtar, model in (saglayici.get("models") or {}).items():
        # Karşılaştırılması gereken MODEL_ID, model nesnesinin "id" alanıdır;
        # sözlük anahtarı (ör. "kurum-model") şablondan gelir ve env ile eşleşmez.
        # (Eskiden anahtar karşılaştırılıyordu -> kurulum doğruyken bile "ayni DEGIL" uyarısı.)
        sinir = (model.get("limit") or {}).get("context") or "?"
        cikti = (model.get("limit") or {}).get("output") or "?"
        print("%s\t%s\t%s\t%s\t%s" % (ad, model.get("id") or anahtar, taban, sinir, cikti))
PY
)"
    if [ -n "$kurulu" ]; then
      KURULU_CTX="$(printf '%s\n' "$kurulu" | head -1 | cut -f4)"
      KURULU_OUT="$(printf '%s\n' "$kurulu" | head -1 | cut -f5)"
      if ! printf '%s\n' "$kurulu" | cut -f3 | grep -Fxq "$KOK_URL"; then
        AYAR_NOT="baseURL env ile ayni DEGIL"
      elif ! printf '%s\n' "$kurulu" | cut -f2 | grep -Fxq "$MODEL"; then
        AYAR_NOT="model kimligi env ile ayni DEGIL"
      fi
      if [ "$AYRINTILI" -eq 1 ]; then
        printf '%s\n' "$kurulu" | while IFS=$'\t' read -r s m t c; do
          printf '             kurulu ayar: %s/%s · baseURL=%s · context=%s\n' \
            "$s" "$m" "$t" "$c"
        done
      fi
    fi
  fi
  # T3: çıktı sınırı — kurulu değer opencode.json'dan, "nereden geldiği" kurulum
  # künyesinden (kur-durum) okunur. Künye yoksa/eskimişse sessizce "varsayılan zaten
  # böyleydi" demeyiz: kaynak "bilinmiyor" diye basılır.
  CIKTI_UC=""
  if [ -s "$MODELS_GOVDE" ] && [ -n "$PY" ]; then
    # gövde argümanla geçiyor: uzun model listelerinde ARG_MAX'a dayanmasın diye kırpılır
    CIKTI_UC="$(uc_alanlari "$MODEL" "$(head -c 200000 "$MODELS_GOVDE")" | sed -n 's/^cikti\t//p' | head -1)"
  fi
  DURUM_DOSYA="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/kur-durum"
  CIKTI_NOT="kaynak bilinmiyor"
  if [ -f "$DURUM_DOSYA" ]; then
    d_cikti="$(sed -n 's/^cikti=//p' "$DURUM_DOSYA" 2> /dev/null | head -1)"
    d_kaynak="$(sed -n 's/^cikti_kaynak=//p' "$DURUM_DOSYA" 2> /dev/null | head -1)"
    if [ -n "$d_cikti" ] && [ "$d_cikti" = "${KURULU_OUT:-}" ] && [ -n "$d_kaynak" ]; then
      CIKTI_NOT="$d_kaynak"
    fi
  fi
  if [ -n "$CIKTI_UC" ] && [ -n "${KURULU_OUT:-}" ] && [ "$KURULU_OUT" != "?" ] \
    && [ "$CIKTI_UC" != "$KURULU_OUT" ]; then
    AYAR_NOT="${AYAR_NOT:+$AYAR_NOT · }uc cikti siniri $CIKTI_UC, kurulu $KURULU_OUT"
  fi

  PENCERE_METIN="baglam uc ${PENCERE_UC:-yok} · kurulu ${KURULU_CTX:-yok} · env ${PENCERE_ENV:-yok}"
  PENCERE_METIN="$PENCERE_METIN · cikti ${KURULU_OUT:-yok} ($CIKTI_NOT)"
  # Uyarı varken sayılar kısaltılır: eylem cümlesi ("... — ./kur.sh") satır
  # kırpmasına kurban gitmesin; tam metin --ayrintili'da basılır.
  PENCERE_KISA="baglam ${PENCERE_UC:-yok}/${KURULU_CTX:-yok} · cikti ${KURULU_OUT:-yok}"
  if [ -n "$AYAR_NOT" ]; then
    satir "ayar" uyar "$AYAR_NOT — ./kur.sh · $PENCERE_KISA"
    ayr "$PENCERE_METIN"
  elif [ -n "$PENCERE_UC" ] && [ -n "${KURULU_CTX:-}" ] && [ "$PENCERE_UC" != "${KURULU_CTX:-}" ]; then
    satir "ayar" uyar "uc ile kurulu baglam farkli — ./kur.sh · $PENCERE_KISA"
    ayr "$PENCERE_METIN"
  elif [ "$MODELS_DURUM" != "200" ]; then
    # uç yanıt vermediyse "✓" basmak yanıltıcı olur — yalnız bilgi satırı
    satir "ayar" bilgi "$PENCERE_METIN (uc yanit vermedi, karsilastirma yapilamadi)"
  else
    satir "ayar" ok "$PENCERE_METIN"
  fi

  # --- 9) log --------------------------------------------------------------
  SON_LOG="$(son_log_hatasi)"
  if [ -n "$SON_LOG" ]; then
    satir "log" uyar "son hata: $(kis "$(log_ozet "$SON_LOG")" 70)"
    ayr "dosya: $(son_log_dosyasi)"
    ayr "satir: $(kis "$SON_LOG" 600)"
  else
    satir "log" ok "son log dosyasinda err_/ERROR satiri yok ($LOG_DIZIN)"
  fi

  # --- 10) ikinci uç ile karşılaştırma (yalnız KURUM_URL_2 doluysa) --------
  # env'de KURUM_URL_2 yoksa bu bölüm hiç basılmaz (rapor eskisiyle birebir aynı).
  # Ölçüm en küçük istekle (GET /models) yapılır — ek sohbet isteği açılmaz.
  if [ -n "$URL2" ]; then
    OZET1="$(uc_olc uc1 "$KOK_URL" "$KEY" "$MODEL")"
    OZET2="$(uc_olc uc2 "$URL2" "$KEY2" "$MODEL2")"
    IFS=$'\t' read -r D1 _ _ C1 MS1 <<< "$OZET1"
    IFS=$'\t' read -r D2 _ _ C2 MS2 <<< "$OZET2"

    # Ekran sözleşmesi (T2): iki uç TEK bölümde, İKİ SÜTUN — kısa modda bu blok
    # toplam 2 satır (sütunlar + karar); eskiden 4 satırdı (ayrac + uc1 + uc2 +
    # karar) ve rapor 33 satıra çıkıyordu. Uç başına veri KORUNUR: erişim ·
    # model listede mi · bağlam penceresi · 3 ölçümün medyanı. Tam liste
    # --ayrintili/-a ile (uç başına 3 satır) açılır.
    printf ' %s | %s\n' "$(uc_sutun uc1 "$OZET1")" "$(uc_sutun uc2 "$OZET2")"
    uc_ayrinti uc1 "$KOK_URL" "$MODEL" "$OZET1"
    uc_ayrinti uc2 "${URL2%/}" "$MODEL2" "$OZET2"
    if [ "$D1" != "ok" ] || [ "$D2" != "ok" ]; then UYARI=$((UYARI + 1)); fi

    KARAR="karar yok — iki ucun da gecikmesi olculemedi"
    if [ "$D1" = "ok" ] && [ "$D2" = "ok" ] && [ "${MS1:-?}" != "?" ] && [ "${MS2:-?}" != "?" ]; then
      if [ "$MS1" -lt "$MS2" ]; then
        KARAR="daha hizli: uc1 ($MS1 vs $MS2 ms)"
      elif [ "$MS2" -lt "$MS1" ]; then
        KARAR="daha hizli: uc2 ($MS2 vs $MS1 ms)"
      else
        KARAR="hiz esit ($MS1 ms)"
      fi
    elif [ "$D1" = "ok" ]; then
      KARAR="yalniz uc1 yanit veriyor — uc2 elenir"
    elif [ "$D2" = "ok" ]; then
      KARAR="yalniz uc2 yanit veriyor — env'deki 1. ucu degistirmeyi dusun"
    fi
    # Bağlam penceresi karar satırında HER ZAMAN yazılır: sütunlarda uzun host
    # yüzünden kırpılsa bile uç başına bağlam verisi raporda kalsın.
    KARAR_NOT=""
    if [ "${C1:-?}" != "?" ] && [ "${C2:-?}" != "?" ] && [ -n "$C1" ] && [ -n "$C2" ]; then
      if [ "$C1" -gt "$C2" ] 2> /dev/null; then
        KARAR_NOT=" · baglam uc1 $C1 > uc2 $C2"
      elif [ "$C2" -gt "$C1" ] 2> /dev/null; then
        KARAR_NOT=" · baglam uc2 $C2 > uc1 $C1"
      else
        KARAR_NOT=" · baglam ikisi de $C1"
      fi
    fi
    # model kimligi uzun olabilir — karar satiri tasmasin diye yalniz "farkli" notu dusulur
    if [ "$D2" = "ok" ] && [ "$MODEL2" != "$MODEL" ]; then KARAR_NOT="$KARAR_NOT · uc2 modeli farkli"; fi
    duz ">> ${KARAR}${KARAR_NOT}"
  fi

  # --- SONUÇ ---------------------------------------------------------------
  if [ -n "$SORUN" ]; then bitir 1 "$SORUN"; fi
  if [ "$HATA" -gt 0 ]; then bitir 1 "yukaridaki ✗ satirlarina bak ($HATA hata, $UYARI uyari)"; fi

  EK=""
  if [ "$ARAC_DESTEK_YOK" -eq 1 ]; then
    EK=" ANCAK uc tool_call reddetti — ajan modu calismaz."
  elif [ "$ARAC_OK" -eq 0 ]; then
    EK=" ANCAK arac cagrisi dogrulanamadi — ajan modu guvenilmez olabilir."
  fi
  if [ "$SOHBET_OK" -eq 1 ] && [ "$AKIS_OK" -eq 1 ]; then
    if [ -n "$SON_LOG" ]; then
      bitir 0 "yok — uc saglikli. Takilirsan opencode logu: $(kis "$(log_ozet "$SON_LOG")" 47)"
    fi
    bitir 0 "yok — uc saglikli, log temiz.${EK} (takilirsan: opencode --log-level DEBUG)"
  fi
  bitir 1 "uc beklendigi gibi yanit vermedi — yukaridaki satirlara bak ($HATA hata, $UYARI uyari)"
}

# --- kontrolün yardımcıları (uç adresi, maskeleme, iki uç ölçümü) ----------
uc_ver() { printf '%s/%s' "$KOK_URL" "${1#/}"; }

maskele() {
  local deger="$1" uzunluk
  uzunluk="${#deger}"
  if [ "$uzunluk" -eq 0 ]; then
    printf '(bos)'
  elif [ "$deger" = "dummy" ]; then
    printf 'dummy (yer tutucu)'
  elif [ "$uzunluk" -lt 10 ]; then
    printf '**** (uzunluk: %s)' "$uzunluk"
  else
    printf '%s****%s (uzunluk: %s)' "${deger:0:3}" "${deger: -2}" "$uzunluk"
  fi
}

# medyan_ms <cfg> <adres> <ilk-ornek> — ilk istek 1. örnektir, 2 istek daha atılır;
# 3 örneğin medyanı (ms). Hiçbiri ölçülemezse boş döner. (Uç yavaşsa rapor en fazla
# 3 × --zaman-asimi bekler; erişilemeyen uçta hiç ölçüm yapılmaz.)
medyan_ms() {
  local cfg="$1" adres="$2" _tur sure olcum=""
  [ -n "${3:-}" ] && olcum="$3"$'\n'
  for _tur in 1 2; do
    sure="$(curl -K "$cfg" --max-time "$ZAMAN_ASIMI" -o /dev/null -w '%{time_total}' "$adres" 2> /dev/null)" || continue
    olcum="$olcum$sure"$'\n'
  done
  printf '%s' "$olcum" | sed '/^$/d' | LC_ALL=C sort -n \
    | LC_ALL=C awk '{d[NR] = $1} END {if (NR) printf "%d", d[int((NR + 1) / 2)] * 1000}'
}

# uc_olc <onek> <url> <key> <model> — sekmeyle ayrık: durum, host, bilgi, baglam, ms
uc_olc() {
  local onek="$1" adres="$2" anahtar="$3" model="$4"
  local cfg="$TMP/$onek.cfg" govde="$TMP/$onek-models.json"
  {
    printf 'silent\n'
    printf 'show-error\n'
    printf 'header = "Authorization: Bearer %s"\n' "$anahtar"
    printf 'header = "Content-Type: application/json"\n'
  } > "$cfg"
  chmod 600 "$cfg" 2> /dev/null || true
  local kok="${adres%/}" ilk durum ilk_sure liste ctx="" bilgi ms
  ilk="$(curl -K "$cfg" --max-time "$ZAMAN_ASIMI" -o "$govde" -w '%{http_code} %{time_total}' \
    "$kok/models" 2> /dev/null)" || ilk="000 "
  durum="${ilk%% *}"
  ilk_sure="${ilk##* }"
  if [ "$durum" != "200" ]; then
    # 000 = curl hic yanit alamadi (kapali port / TLS / proxy / zaman asimi)
    [ "$durum" = "000" ] && durum="baglanti yok" || durum="HTTP $durum"
    printf 'hata\t%s\t%s\t\t\n' "$(host_port "$adres")" "$durum"
    return 0
  fi
  liste="$(json_al model-listesi "$govde" | sed '/^$/d')"
  if [ -z "$liste" ] && [ -z "$PY" ]; then
    liste="$(grep -o '"id"[[:space:]]*:[[:space:]]*"[^"]*"' "$govde" | sed 's/.*"\([^"]*\)"$/\1/')"
  fi
  if [ -z "$liste" ]; then
    bilgi="model listesi okunamadi"
  elif printf '%s\n' "$liste" | grep -Fxq "$model"; then
    bilgi="model var"
  else
    bilgi="model YOK"
  fi
  ctx="$(json_al pencere "$govde" | grep -F "$model" | head -1 | cut -f3)"
  [ -n "$ctx" ] || ctx="$(json_al pencere "$govde" | head -1 | cut -f3)"
  ms="$(medyan_ms "$cfg" "$kok/models" "$ilk_sure")"
  printf 'ok\t%s\t%s\t%s\t%s\n' "$(host_port "$adres")" "$bilgi" "${ctx:-?}" "${ms:-?}"
}

# uc_sutun <etiket> <ozet-satiri> — iki uçlu raporun TEK SÜTUNU.
# Genişlik sabit: simge(1) + boşluk(1) + gövde(45) = 47; iki sütun + " | " = 97
# sütun, 100'lük ekrana sığar. Taşma olursa SADECE host kısalır — ölçüm sayıları
# (bağlam, medyan) her zaman görünür kalır; tam adres --ayrintili'da basılır.
# (Renk kodu yalnız baştaki simgede; gövde renksiz ki kırpma hesabı bozulmasın.)
uc_sutun() {
  local etiket="$1" durum host bilgi ctx ms govde simge bas kuyruk hw
  IFS=$'\t' read -r durum host bilgi ctx ms <<< "$2"
  if [ "$durum" = "ok" ]; then
    case "$bilgi" in
      "model var") bilgi="mdl ✓" ;;
      "model YOK") bilgi="mdl ✗" ;;
      *) bilgi="mdl ?" ;;
    esac
    simge="$(renk 32 '✓')"
    kuyruk=" · $bilgi · ctx${ctx:-?} · ${ms:-?}ms"
  else
    simge="$(renk 33 '!')"
    kuyruk=" · erisilemedi ($bilgi)"
  fi
  bas="$etiket "
  hw=$((45 - ${#bas} - ${#kuyruk}))
  [ "$hw" -lt 8 ] && hw=8
  govde="$bas$(kis "$host" "$hw")$kuyruk"
  printf '%s %s' "$simge" "$(printf '%-45s' "$(kis "$govde" 45)")"
}

# uc_ayrinti <etiket> <url> <model> <ozet> — yalnız --ayrintili: uç başına 3 satır
uc_ayrinti() {
  [ "$AYRINTILI" -eq 1 ] || return 0
  local etiket="$1" url="$2" model="$3" durum host bilgi ctx ms
  IFS=$'\t' read -r durum host bilgi ctx ms <<< "$4"
  ayr "$etiket uc    : $url ($host)"
  ayr "$etiket model : $model — $bilgi"
  ayr "$etiket olcum : baglam ${ctx:-?} · medyan ${ms:-?} ms (3 ornek, GET /models)"
}

# ===========================================================================
#  Kullanım ekranı + argüman düzeni
# ===========================================================================
kullanim() {
  cat << 'YARDIM'
kur.sh — opencode saha paketinin TEK betigi

Kullanim:  ./kur.sh [alt-komut] [secenek...]

Alt komutlar:
  (bos)      VARSAYILAN = kur
  kur        gerekirse derler, kurar, kisayolu duzeltir, sonda kontrol ekranini basar
  derle      yalniz kaynaktan derler (kurulum/kisayol yok)  [--bin-kopyala | --kurulum-yok]
  kontrol    yalniz kontrol/teshis raporu (salt okunur: kurulum + kurum AI ucu)
  davranis   modelin davranis testi (kuru kip: komut calismaz; --ad <x>, --tekrar <n>, --ayrintili)
  karne      tek sayfa karne: davranis (kategori basina) + beceriler + kurum kitapligi (playbook denetimi)
             [--bolum beceri,kitaplik] [--kitaplik <dizin>] [--tekrar <n>] — fotografini cekip gonderin
  yardim     bu ekran  (-h | --help)

Secenekler (kur/varsayilan akista kontrol asamasina aktarilir):
  --zaman-asimi <sn>   uc isteklerinde bekleme suresi (varsayilan 60)
  --ayrintili | -a     kontrol raporunu kirpmadan bas (iki uc: uc basina 3 satir)
  --url <adres>        kontrolde env yerine tek seferlik uc adresi
  --key <anahtar>      kontrolde env yerine tek seferlik anahtar
  --model <id>         kontrolde env yerine tek seferlik model kimligi
  --kurulum | --uc     kontrol raporunun yalniz bir bolumu (ic kullanim)

Ornekler:
  ./kur.sh                                     kurulumun tamami + kontrol ekrani
  ./kur.sh kontrol --zaman-asimi 8 --ayrintili
  ./kur.sh derle

env kapisi: kokteki `env` yoksa once env.local, o da yoksa env.example kopyalanir
(izin 600). Elle "cp env.example env" adimi GEREKMEZ.
YARDIM
}

ana() {
  # ADR-0008: davranış testi — kurulu opencode + gerçek model, KURU kip (komut çalışmaz). Bayraklar betiğe aynen gider.
  if [ "${1:-}" = "davranis" ]; then
    shift
    exec python3 -I "$KOK/script/davranis-test.py" "$@"
  fi
  # Karne (Alp 2026-12-22): davranış + beceri + kitaplık tek sayfada; yalnız okur.
  if [ "${1:-}" = "karne" ]; then
    shift
    exec python3 -I "$KOK/script/karne.py" "$@"
  fi
  while [ $# -gt 0 ]; do
    case "$1" in
      kur | derle | kontrol)
        if [ -n "$ALT_KOMUT" ]; then
          hata "tek alt komut verilebilir (verilen: $ALT_KOMUT, $1)"
          kullanim >&2
          exit 2
        fi
        ALT_KOMUT="$1"
        ;;
      yardim | -h | --help | --yardim)
        kullanim
        exit 0
        ;;
      --ayrintili | --uzun | -a) AYRINTILI=1 ;;
      --zaman-asimi)
        ZAMAN_ASIMI="${2:-}"
        shift
        ;;
      --url)
        ARG_URL="${2:-}"
        shift
        ;;
      --key | --anahtar)
        ARG_KEY="${2:-}"
        shift
        ;;
      --model)
        ARG_MODEL="${2:-}"
        shift
        ;;
      --kurulum) MOD="kurulum" ;;
      --uc) MOD="uc" ;;
      # derle'ye aktarılan iç bayraklar (kur() aynı bayrakları fonksiyon çağrısıyla verir;
      # elle derlemede kolaylık: ./kur.sh derle --bin-kopyala)
      --bin-kopyala | --kurulum-yok) DERLE_EK+=("$1") ;;
      *)
        hata "bilinmeyen parametre: $1"
        kullanim >&2
        exit 2
        ;;
    esac
    shift
  done

  case "$ZAMAN_ASIMI" in
    '' | *[!0-9]*)
      hata "--zaman-asimi sayi olmali (saniye)."
      exit 2
      ;;
  esac

  [ -n "$ALT_KOMUT" ] || ALT_KOMUT="kur"   # parametresiz cagri = kurmak

  case "$ALT_KOMUT" in
    derle) derle ${DERLE_EK[@]+"${DERLE_EK[@]}"} || exit 1 ;;
    kontrol) kontrol ;;
    kur) kur ;;
  esac
}

# Doğrudan çalıştırıldığında ana akış koşar. `source kur.sh` ile alındığında
# koşmaz — böylece tek tek fonksiyonlar (ör. kunye_yaz) derleme yapmadan
# sınanabilir (bkz. script/duman-kontrol-rapor.sh).
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  ana "$@"
fi
