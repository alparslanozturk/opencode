#!/usr/bin/env bash
# =============================================================================
#  duman-kontrol-rapor.sh — kur.sh kontrol raporunun SAHA SÖZLEŞMESİNİ doğrular.
#
#  Neyi kanıtlar (GOREV oc-T234):
#    T2  rapor her modda ≤29 satır (tek uçlu ve iki uçlu), veri kaybı olmadan
#    T3  çıktı (output) sınırı uçtan öğrenilir; alınamazsa 4096'ya düşer ve
#        raporda "uctan alinamadi" diye görünür (sessizce sabit kalmaz)
#    T4  ikili ↔ sürüm ↔ commit tutarsızlığı uyarı satırı basar, tutarlıysa basmaz
#    T5  log hatası bugüne ait değilse tarihiyle basılır
#    T6  fare kapalı yazılır; eski kurulumun fare/ocm izleri silinir, kullanıcının kendi dosyası/ayarı kalır
#    T7  uç sağlıklıyken sonuç satırı: log temiz / tarihli log alıntısı (güncel derleme çıktısı varsa koşar)
#
#  Kurum ağı YOKTUR: uç, script/sahte-uc.py ile taklit edilir (loopback).
#  Gerçek ~/.opencode ve ~/.config/opencode'a DOKUNULMAZ: her durum kendi
#  geçici HOME'unda koşar. Sahada çalıştırılmaz, gelistirici testidir.
#
#  Kullanim:  ./script/duman-kontrol-rapor.sh
#  Cikis:     0 = hepsi gecti · 1 = en az bir durum kaldi
# =============================================================================
set -uo pipefail

KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SATIR_BUTCESI=29
GECEN=0
KALAN=0

CALISMA="$(mktemp -d "${TMPDIR:-/tmp}/oc-duman-rapor.XXXXXX")"
# Sahte uc PID'leri DOSYADA tutulur: uc_baslat `port="$(uc_baslat ...)"` ile komut ikamesinde (alt kabukta)
# calisir — oradaki degisken atamasi ana betige donmez. Eskiden PID'ler bir degiskende tutuluyordu ve temizle()
# hicbirini oldurmuyordu: her kosu 2-3 oksuz sahte-uc.py birakti (2026-09-27: 62 surec, 827 MB).
temizle() {
  local p
  if [ -f "$CALISMA/sunucular.pid" ]; then
    while read -r p; do kill "$p" 2> /dev/null; done < "$CALISMA/sunucular.pid"
  fi
  rm -rf "$CALISMA"
}
trap temizle EXIT

gecti() { printf '  GECTI  %s\n' "$*"; GECEN=$((GECEN + 1)); }
kaldi() { printf '  KALDI  %s\n' "$*"; KALAN=$((KALAN + 1)); }
baslik() { printf '\n== %s\n' "$*"; }

# uc_baslat <ad> [SAHTE_* atamalari...] — sahte ucu baslatir, portu basar
uc_baslat() {
  local ad="$1"; shift
  env "$@" python3 "$KOK/script/sahte-uc.py" > "$CALISMA/$ad.port" 2> "$CALISMA/$ad.err" &
  echo "$!" >> "$CALISMA/sunucular.pid"
  local port=""
  local _i
  for _i in $(seq 1 60); do
    port="$(cat "$CALISMA/$ad.port" 2> /dev/null)"
    [ -n "$port" ] && break
    sleep 0.1
  done
  printf '%s' "$port"
}

# kum_hazirla <ad> — kur.sh'i izole bir kok + HOME ile kosturacak kum havuzu
# kurar. bin/ gercek ikiliye BAG ile baglanir (212 MB kopyalanmaz), engine ve
# knowledge de baglanir; kur.sh ise KOPYALANIR (betik kendi konumundan KOK'u
# cozdugu icin bag olsaydi gercek depoya isaret ederdi).
kum_hazirla() {
  local kum="$CALISMA/$1"
  mkdir -p "$kum/bin" "$kum/home" "$kum/kisayol"
  cp "$KOK/kur.sh" "$kum/kur.sh"
  ln -sf "$KOK/bin/opencode" "$kum/bin/opencode"
  [ -f "$KOK/bin/ripgrep.tar.xz" ] && ln -sf "$KOK/bin/ripgrep.tar.xz" "$kum/bin/ripgrep.tar.xz"
  ln -sf "$KOK/engine" "$kum/engine"
  ln -sf "$KOK/knowledge" "$kum/knowledge"
  [ -d "$KOK/.git" ] && ln -sf "$KOK/.git" "$kum/.git"
  printf '%s' "$kum"
}

# kum_env <kum> <url> [ek satirlar...]
kum_env() {
  local kum="$1" url="$2"; shift 2
  {
    printf 'KURUM_URL=%s\n' "$url"
    printf 'KURUM_KEY=dummy\n'
    printf 'MODEL_ID=%s\n' "$MODEL"
    local s
    for s in "$@"; do printf '%s\n' "$s"; done
  } > "$kum/env"
  chmod 600 "$kum/env"
}

# kos <kum> <alt-komut> [bayraklar...] — kum havuzunda kur.sh calistirir
kos() {
  local kum="$1"; shift
  ( cd "$kum" && env -i \
      HOME="$kum/home" \
      PATH="$kum/kisayol:/usr/local/bin:/usr/bin:/bin" \
      LANG=C.UTF-8 TERM=dumb \
      KISAYOL_DIZIN="$kum/kisayol" \
      ALP_DERLEME_YOK=1 \
      OPENCODE_VERSION="${SAHTE_SURUM:-$IKILI_SURUM}" \
      ./kur.sh "$@" ) 2>&1
}

MODEL="/data/sahte-model"
IKILI_SURUM="$("$KOK/bin/opencode" --version 2> /dev/null || echo '?')"
IKILI_BOYUT="$(stat -c '%s' "$KOK/bin/opencode" 2> /dev/null || echo 0)"
HEAD_KISA="$(git -C "$KOK" rev-parse --short HEAD 2> /dev/null || echo '')"

if [ ! -x "$KOK/bin/opencode" ]; then
  echo "HATA: $KOK/bin/opencode yok — once ./kur.sh derle --bin-kopyala" >&2
  exit 2
fi
if ! command -v python3 > /dev/null 2>&1; then
  echo "HATA: python3 yok — sahte uc calistirilamaz" >&2
  exit 2
fi

echo "kur.sh duman testi · ikili surum $IKILI_SURUM · HEAD ${HEAD_KISA:-yok}"

# ---------------------------------------------------------------------------
#  T3 — cikti sinirinin ogrenildigi 4 yol
# ---------------------------------------------------------------------------
cikti_durumu() { # <ad> <beklenen-cikti> <beklenen-kaynak-parcasi> [SAHTE_* ...]
  local ad="$1" bek_cikti="$2" bek_kaynak="$3"; shift 3
  local kum port cikti kaynak
  kum="$(kum_hazirla "$ad")"
  port="$(uc_baslat "$ad" SAHTE_MODEL="$MODEL" SAHTE_CTX=32768 "$@")"
  if [ -z "$port" ]; then kaldi "$ad: sahte uc baslamadi"; return; fi
  kum_env "$kum" "http://127.0.0.1:$port/v1" ${EK_ENV:+"$EK_ENV"}
  kos "$kum" kur --zaman-asimi 8 > "$CALISMA/$ad.log" 2>&1
  cikti="$(python3 -c '
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
p = d["provider"]["kurum"]
m = list(p["models"])[0]
print((p["models"][m].get("limit") or {}).get("output", ""))' \
    "$kum/home/.config/opencode/opencode.json" 2> /dev/null)"
  kaynak="$(sed -n 's/^cikti_kaynak=//p' "$kum/home/.config/opencode/kur-durum" 2> /dev/null | head -1)"
  if [ "$cikti" = "$bek_cikti" ]; then
    gecti "$ad: opencode.json limit.output = $cikti"
  else
    kaldi "$ad: limit.output beklenen $bek_cikti, bulunan '${cikti:-yok}' (log: $CALISMA/$ad.log)"
  fi
  case "$kaynak" in
    *"$bek_kaynak"*) gecti "$ad: kaynak kunyesi = '$kaynak'" ;;
    *) kaldi "$ad: kaynak '$kaynak' icinde '$bek_kaynak' yok" ;;
  esac
}

baslik "T3 — cikti siniri uctan ogreniliyor mu?"
EK_ENV=""
cikti_durumu t3-alan 8192 "uc alani max_output_tokens" \
  SAHTE_CIKTI_ALAN=max_output_tokens SAHTE_CIKTI=8192
cikti_durumu t3-probe 8192 "uc probe" \
  SAHTE_PROBE_HATA=1 SAHTE_PROBE_SINIR=8192
EK_ENV="KURUM_MAX_OUTPUT=6000"
cikti_durumu t3-env 6000 "env KURUM_MAX_OUTPUT"
EK_ENV=""
# uc bildirmiyor -> kurum varsayilani (kur.sh VARSAYILAN_CIKTI, 2026-10-26: 32768), pencerenin 1/4'unu asmaz:
# 32768 pencerede 8192, 262144 pencerede (kurum vLLM'i, --max-model-len 262144) 32768.
cikti_durumu t3-varsayilan 8192 "kurum varsayilani 8192 (uc bildirmiyor)"
cikti_durumu t3-varsayilan-262k 32768 "kurum varsayilani 32768 (uc bildirmiyor)" SAHTE_CTX=262144
# Qwen3.6 model karti ornekleme (kod/ajan): sablondaki model `options`'u kurulu config'e tasinmali — opencode 2.x
# OpenAI uyumlu saglayicida bilinmeyen model secenegini istek govdesine koyar (agent temperature'u govdeye gitmiyor).
ornekleme="$(python3 -c '
import json, sys
p = json.load(open(sys.argv[1], encoding="utf-8"))["provider"]["kurum"]
o = next(iter(p["models"].values())).get("options") or {}
print(" ".join("%s=%s" % (k, o.get(k)) for k in ("temperature", "top_p", "top_k", "presence_penalty")))' \
  "$CALISMA/t3-varsayilan-262k/home/.config/opencode/opencode.json" 2> /dev/null)"
if [ "$ornekleme" = "temperature=0.6 top_p=0.95 top_k=20 presence_penalty=0" ]; then
  gecti "t3-ornekleme: kurulu config model options = $ornekleme"
else
  kaldi "t3-ornekleme: model options beklenen 0.6/0.95/20/0, bulunan '${ornekleme:-yok}'"
fi

# fallback durumunda rapor bunu SOYLEMELI (sessizce sabit kalmasin)
if grep -q 'kurum varsayılanı — uç bildirmiyor' "$CALISMA/t3-varsayilan.log"; then
  gecti "t3-varsayilan: rapor 'kurum varsayılanı — uç bildirmiyor' diyor"
else
  kaldi "t3-varsayilan: rapor fallback'i belirtmiyor (log: $CALISMA/t3-varsayilan.log)"
fi
# uc alan veriyorsa 4096 SABIT KALMAMALI
if grep -q 'cikti 8192' "$CALISMA/t3-alan.log"; then
  gecti "t3-alan: kontrol raporu cikti 8192 gosteriyor"
else
  kaldi "t3-alan: kontrol raporunda 'cikti 8192' yok (log: $CALISMA/t3-alan.log)"
fi

# ---------------------------------------------------------------------------
#  T2 — satir butcesi (tek uc / iki uc / --ayrintili)
# ---------------------------------------------------------------------------
baslik "T2 — kontrol raporu satir butcesi (<=$SATIR_BUTCESI)"
KUM="$(kum_hazirla t2)"
P1="$(uc_baslat t2a SAHTE_MODEL="$MODEL" SAHTE_CTX=32768 SAHTE_CIKTI_ALAN=max_output_tokens SAHTE_CIKTI=8192)"
P2="$(uc_baslat t2b SAHTE_MODEL="$MODEL" SAHTE_CTX=32768 SAHTE_CIKTI_ALAN=max_output_tokens SAHTE_CIKTI=8192)"
kum_env "$KUM" "http://127.0.0.1:$P1/v1"
kos "$KUM" kur --zaman-asimi 8 > "$CALISMA/t2-kur.log" 2>&1

# kunyeyi tutarli yaz ki T4 uyarisi butceyi sismesin (T4 ayri test ediyor)
{
  printf 'surum=%s\n' "$IKILI_SURUM"
  printf 'kanal=main\n'
  printf 'commit=%s\n' "$HEAD_KISA"
  printf 'kirli=0\n'
  printf 'boyut=%s\n' "$IKILI_BOYUT"
  printf 'tarih=2026-09-23 12:00\n'
} > "$KUM/home/.opencode/bin/opencode.derleme"

olc() { # <ad> <beklenen-en-fazla> [ek bayrak...] — sonucu SATIR degiskenine koyar
  local ad="$1" ust="$2"; shift 2
  kos "$KUM" kontrol --zaman-asimi 8 "$@" > "$CALISMA/$ad.txt" 2>&1
  SATIR="$(wc -l < "$CALISMA/$ad.txt")"
  if [ "$SATIR" -le "$ust" ]; then
    gecti "$ad: $SATIR satir (butce $ust) — wc -l ile olculdu"
  else
    kaldi "$ad: $SATIR satir — butce $ust asildi ($CALISMA/$ad.txt)"
  fi
}

olc t2-tek-uc "$SATIR_BUTCESI"
kum_env "$KUM" "http://127.0.0.1:$P1/v1" "KURUM_URL_2=http://127.0.0.1:$P2/v1"
olc t2-iki-uc "$SATIR_BUTCESI"

# iki uclu raporda uc basina veri KORUNMUS mu? (erisim · model · baglam · medyan)
KAYIP=""
grep -q 'uc1' "$CALISMA/t2-iki-uc.txt" || KAYIP="$KAYIP uc1"
grep -q 'uc2' "$CALISMA/t2-iki-uc.txt" || KAYIP="$KAYIP uc2"
grep -qE 'mdl (✓|✗|\?)' "$CALISMA/t2-iki-uc.txt" || KAYIP="$KAYIP model-durumu"
grep -q 'ctx32768' "$CALISMA/t2-iki-uc.txt" || KAYIP="$KAYIP baglam"
grep -qE '[0-9]+ms' "$CALISMA/t2-iki-uc.txt" || KAYIP="$KAYIP medyan"
grep -qE '>> (daha hizli|hiz esit|karar yok|yalniz uc)' "$CALISMA/t2-iki-uc.txt" || KAYIP="$KAYIP karar"
if [ -z "$KAYIP" ]; then
  gecti "t2-iki-uc: uc basina veri korunmus (erisim · model · baglam · medyan · karar)"
else
  kaldi "t2-iki-uc: raporda eksik:$KAYIP"
fi

# satirlar 100 sutunu asmamali (MobaXterm'de sarmasin)
UZUN="$(awk '{ gsub(/\033\[[0-9;]*m/, ""); if (length($0) > 100) print FILENAME": "length($0) }' \
  "$CALISMA/t2-tek-uc.txt" "$CALISMA/t2-iki-uc.txt" | head -3)"
if [ -z "$UZUN" ]; then
  gecti "t2: hicbir satir 100 sutunu asmiyor"
else
  kaldi "t2: 100 sutunu asan satir var — $UZUN"
fi

# --ayrintili: butce yok ama calismali ve uc basina 3 satir acilmali
kos "$KUM" kontrol --zaman-asimi 8 -a > "$CALISMA/t2-ayrintili.txt" 2>&1
if [ "$(grep -c 'uc1 \(uc\|model\|olcum\)' "$CALISMA/t2-ayrintili.txt")" -eq 3 ] \
  && [ "$(grep -c 'uc2 \(uc\|model\|olcum\)' "$CALISMA/t2-ayrintili.txt")" -eq 3 ]; then
  gecti "t2-ayrintili: -a bayragi uc basina 3 satir aciyor"
else
  kaldi "t2-ayrintili: uc basina 3 ayrinti satiri yok ($CALISMA/t2-ayrintili.txt)"
fi

# ---------------------------------------------------------------------------
#  T4 — ikili <-> surum <-> commit tutarliligi
# ---------------------------------------------------------------------------
baslik "T4 — surum/derleme tutarliligi"
KUNYE="$KUM/home/.opencode/bin/opencode.derleme"

# a) tutarli kunye -> uyari YOK, ama surum/commit bilgisi raporda GORUNUR
kos "$KUM" kontrol --zaman-asimi 8 --kurulum > "$CALISMA/t4-tutarli.txt" 2>&1
if grep -q "surum $IKILI_SURUM · commit ${HEAD_KISA} (=HEAD)" "$CALISMA/t4-tutarli.txt"; then
  gecti "t4: ikili satiri surum + commit + HEAD gosteriyor"
else
  kaldi "t4: ikili satirinda surum/commit/HEAD yok ($CALISMA/t4-tutarli.txt)"
fi
if grep -q '^ surum ' "$CALISMA/t4-tutarli.txt"; then
  kaldi "t4: tutarliyken bile uyari satiri basildi ($CALISMA/t4-tutarli.txt)"
else
  gecti "t4: tutarliyken uyari satiri basilmiyor (butce korunur)"
fi

# b) kunye baska commit'ten -> uyari VAR
sed -i 's/^commit=.*/commit=deadbee/' "$KUNYE"
kos "$KUM" kontrol --zaman-asimi 8 --kurulum > "$CALISMA/t4-commit.txt" 2>&1
if grep -q 'ikili commit deadbee, repo HEAD' "$CALISMA/t4-commit.txt"; then
  gecti "t4: commit uyusmazliginda uyari satiri basildi"
else
  kaldi "t4: commit uyusmazligi uyarisi yok ($CALISMA/t4-commit.txt)"
fi

# c) kunye hic yok -> "izlenemiyor" uyarisi
rm -f "$KUNYE"
kos "$KUM" kontrol --zaman-asimi 8 --kurulum > "$CALISMA/t4-kunyesiz.txt" 2>&1
if grep -q 'derleme kunyesi yok' "$CALISMA/t4-kunyesiz.txt"; then
  gecti "t4: kunye yokken 'izlenemiyor' uyarisi basildi"
else
  kaldi "t4: kunyesiz durumda uyari yok ($CALISMA/t4-kunyesiz.txt)"
fi

# d) kunye var ama baska ikiliye ait (boyut tutmuyor) -> uyari VAR
{
  printf 'surum=%s\n' "$IKILI_SURUM"
  printf 'commit=%s\n' "$HEAD_KISA"
  printf 'kirli=0\n'
  printf 'boyut=1\n'
  printf 'tarih=2026-09-23 12:00\n'
} > "$KUNYE"
kos "$KUM" kontrol --zaman-asimi 8 --kurulum > "$CALISMA/t4-boyut.txt" 2>&1
if grep -q 'kunyesi ikiliyle eslesmiyor' "$CALISMA/t4-boyut.txt"; then
  gecti "t4: bayat kunye (boyut farkli) yakalandi"
else
  kaldi "t4: bayat kunye yakalanmadi ($CALISMA/t4-boyut.txt)"
fi

# e) ikili surumu kur.sh'in bekledigi surum degilse -> uyari VAR
SAHTE_SURUM="9.9.9"
kos "$KUM" kontrol --zaman-asimi 8 --kurulum > "$CALISMA/t4-surum.txt" 2>&1
unset SAHTE_SURUM
if grep -q "kur.sh bekleneni 9.9.9" "$CALISMA/t4-surum.txt"; then
  gecti "t4: surum uyusmazliginda uyari satiri basildi"
else
  kaldi "t4: surum uyusmazligi uyarisi yok ($CALISMA/t4-surum.txt)"
fi

# f) kunye YAZMA yolu (derle asamasi) — derleme yapmadan, fonksiyonu tek tek kos
KUNYE_TEST="$CALISMA/kunye-yaz.out"
(
  # shellcheck disable=SC1090
  source "$KOK/kur.sh" > /dev/null 2>&1
  SURUM="1.2.3" KANAL="main" kunye_yaz "$KOK/bin/opencode" "$KUNYE_TEST"
) 2> /dev/null
if [ -s "$KUNYE_TEST" ] \
  && grep -q '^surum=1.2.3$' "$KUNYE_TEST" \
  && grep -q "^commit=${HEAD_KISA}\$" "$KUNYE_TEST" \
  && grep -q "^boyut=${IKILI_BOYUT}\$" "$KUNYE_TEST" \
  && grep -qE '^tarih=[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}$' "$KUNYE_TEST"; then
  gecti "t4: kunye_yaz surum/commit/boyut/tarih alanlarini yaziyor"
else
  kaldi "t4: kunye_yaz beklenen alanlari yazmadi ($KUNYE_TEST)"
fi

# ---------------------------------------------------------------------------
#  T5 — log satiri: bugunden eski hata TARIHIYLE basilir (saha 2026-11-11: yalniz saat basildigi icin onceki
#  gunun hatasi guncel sorun gibi okundu); bugunun hatasi yalniz saatle.
# ---------------------------------------------------------------------------
baslik "T5 — log hatasinin tarihi"
LOGD="$KUM/home/.local/share/opencode/log"
mkdir -p "$LOGD"
find "$LOGD" -maxdepth 1 -type f -name '*.log' -delete
printf 'timestamp=2026-01-02T12:46:07.000Z level=ERROR run=abc message="Failed to drain Session"\n' > "$LOGD/test.log"
kos "$KUM" kontrol --zaman-asimi 8 > "$CALISMA/t5-eski.txt" 2>&1
if grep -q 'son hata: 01-02 12:46Z Failed to drain Session' "$CALISMA/t5-eski.txt"; then
  gecti "t5: eski hata ay-gun ile basildi (01-02 12:46Z)"
else
  kaldi "t5: eski hatada tarih yok ($CALISMA/t5-eski.txt)"
fi
BUGUN_SAAT="$(date -u +%Y-%m-%dT%H:%M)"
printf 'timestamp=%s:07.000Z level=ERROR run=abc message="Failed to drain Session"\n' "$BUGUN_SAAT" > "$LOGD/test.log"
kos "$KUM" kontrol --zaman-asimi 8 > "$CALISMA/t5-bugun.txt" 2>&1
if grep -q "son hata: ${BUGUN_SAAT#*T}Z Failed to drain Session" "$CALISMA/t5-bugun.txt"; then
  gecti "t5: bugunun hatasi yalniz saatle basildi"
else
  kaldi "t5: bugunun hatasi beklenen bicimde degil ($CALISMA/t5-bugun.txt)"
fi
rm -f "$LOGD/test.log"

# ---------------------------------------------------------------------------
#  T6 — fare KAPALI (Alp, 2026-12-25: tekerlek isi birakildi). Eski kurulumun izleri (acik fare, isaret dosyalari, ocm,
#  mini.tools) silinir; kullanicinin kendi ocm'si ve kendi mini ayari kalir. Eldeki her ikili denenir.
# ---------------------------------------------------------------------------
baslik "T6 — fare kapali, ocm yok"
fare_durumu() { # <ad> <ikili> <bizim|yabanci>
  local ad="$1" ikili="$2" tur="$3" kum port surum ayar mini
  kum="$(kum_hazirla "$ad")"
  KUM_SON="$kum"; SURUM_SON=""
  ln -sf "$ikili" "$kum/bin/opencode"
  surum="$("$ikili" --version 2> /dev/null | sed 's/^opencode v//' | head -1)"
  port="$(uc_baslat "$ad" SAHTE_MODEL="$MODEL" SAHTE_CTX=32768)"
  if [ -z "$port" ]; then kaldi "$ad: sahte uc baslamadi"; return; fi
  kum_env "$kum" "http://127.0.0.1:$port/v1"
  SURUM_SON="$surum"
  ayar="$kum/home/.config/opencode"
  mkdir -p "$ayar" "$kum/kisayol"
  : > "$ayar/.fare-acik"
  if [ "$tur" = bizim ]; then
    mini='{"tools":"show"}'
    printf '#!/bin/sh\n# kur.sh: ocm (opencode mini)\n' > "$kum/kisayol/ocm"
  else
    mini='{"tools":"hide"}'
    printf '#!/bin/sh\necho baska\n' > "$kum/kisayol/ocm"
  fi
  printf '{"mouse":true,"theme":"t","mini":%s}' "$mini" > "$ayar/cli.json"
  SAHTE_SURUM="$surum" ALP_TUI_FARE=1 kos "$kum" kur --zaman-asimi 8 > "$CALISMA/$ad.log" 2>&1
  if python3 -c 'import json,sys
d=json.load(open(sys.argv[1])); beklenen={"mouse":False,"theme":"t"}
if sys.argv[2]=="yabanci": beklenen["mini"]={"tools":"hide"}
sys.exit(0 if d==beklenen else 1)' "$ayar/cli.json" "$tur" 2> /dev/null && [ ! -e "$ayar/.fare-acik" ]; then
    gecti "$ad (surum $surum): fare kapali yazildi, isaret silindi, diger ayarlar korundu"
  else
    kaldi "$ad: cli.json beklenen degil: $(tr -d '\n' < "$ayar/cli.json") ($CALISMA/$ad.log)"
  fi
  if [ "$tur" = bizim ] && [ ! -e "$kum/kisayol/ocm" ]; then
    gecti "$ad: eski ocm kisayolu silindi"
  elif [ "$tur" = yabanci ] && grep -q 'echo baska' "$kum/kisayol/ocm" 2> /dev/null; then
    gecti "$ad: kullanicinin kendi ocm dosyasina dokunulmadi"
  else
    kaldi "$ad: ocm durumu beklenen degil ($CALISMA/$ad.log)"
  fi
}
fare_durumu t6-yabanci "$KOK/bin/opencode" yabanci
fare_durumu t6-bin "$KOK/bin/opencode" bizim
SON_DERLEME="$KOK/packages/cli/dist/cli-linux-x64/bin/opencode"
if [ -x "$SON_DERLEME" ]; then
  fare_durumu t6-derleme "$SON_DERLEME" bizim

  # T7 — sonuc satiri. Guncel ikili gerekir: bin/opencode eskiyse (1.x motor) sonuc "kilitler devre disi" olur,
  # "uc saglikli" yoluna hic girilmez; bu yuzden son derlemenin kum havuzunda bakilir.
  baslik "T7 — sonuc satiri (uc saglikliyken log alintisi)"
  LOGD="$KUM_SON/home/.local/share/opencode/log"
  mkdir -p "$LOGD"
  find "$LOGD" -maxdepth 1 -type f -name '*.log' -delete
  SAHTE_SURUM="$SURUM_SON" kos "$KUM_SON" kontrol --zaman-asimi 8 > "$CALISMA/t7-temiz.txt" 2>&1
  if grep -q 'SORUN: yok — uc saglikli, log temiz' "$CALISMA/t7-temiz.txt"; then
    gecti "t7: log temizken sonuc 'uc saglikli, log temiz'"
  else
    kaldi "t7: temiz log sonucu beklenen bicimde degil: $(grep 'SORUN:' "$CALISMA/t7-temiz.txt" | head -1)"
  fi
  # opencode.log'a EKLENIR: guncel ikili tek dosyaya (opencode.log) yazar ve kontrolun kendi cagrisi da oraya satir
  # ekler — ayri dosyaya yazilan satir "en yeni log" olmaz.
  printf 'timestamp=2026-01-02T12:46:07.000Z level=ERROR run=abc message="Failed to drain Session"\n' >> "$LOGD/opencode.log"
  SAHTE_SURUM="$SURUM_SON" kos "$KUM_SON" kontrol --zaman-asimi 8 > "$CALISMA/t7-eski.txt" 2>&1
  if grep -q 'SORUN: yok — uc saglikli. Takilirsan opencode logu: 01-02 12:46Z Failed to drain Session' "$CALISMA/t7-eski.txt"; then
    gecti "t7: log hatasi varken sonuc tarihli log alintisini tasiyor"
  else
    kaldi "t7: sonuc satiri beklenen bicimde degil: $(grep 'SORUN:' "$CALISMA/t7-eski.txt" | head -1)"
  fi
else
  printf '  ATLANDI  t6-derleme/t7: %s yok (./kur.sh derle sonrasi kosar)\n' "$SON_DERLEME"
fi

echo
echo "== A16 — anahtar komut satirina (ps) cikmiyor"
# Dis komuta (curl/python) anahtar argv ile verilmemeli: yalniz printf→`curl -K -`/config dosyasi
# ya da ortam degiskeni. Bash fonksiyon cagrilari (cikti_probe, uc_olc, curl_baslik) ayni surecte, gorunmez.
ARGV_DESEN='Bearer [$]|"[$](KURUM_KEY|KEY|KEY2|anahtar)"'
SERBEST_DESEN="printf 'header|\[ -n |^[0-9]+: *#|=\"[\$](KURUM_KEY|KEY)\"|(cikti_probe|uc_olc|maskele|curl_baslik) "
SIZINTI="$(grep -nE "$ARGV_DESEN" "$KOK/kur.sh" | grep -vE "$SERBEST_DESEN" || true)"
if [ -z "$SIZINTI" ]; then
  gecti "a16: kur.sh'ta anahtar dis komut argv'sine verilmiyor"
else
  kaldi "a16: anahtar argv'de olabilir: $(printf '%s' "$SIZINTI" | head -3 | tr '\n' ' ')"
fi

printf '\n== SONUC: %s gecti, %s kaldi\n' "$GECEN" "$KALAN"
[ "$KALAN" -eq 0 ] || exit 1
exit 0
