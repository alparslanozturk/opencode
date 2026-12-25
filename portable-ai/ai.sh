#!/usr/bin/env bash
# portable-ai — Qwen4-35B-A3B'yi yalnız CPU'da çalıştırır (llama.cpp b13712, RHEL 9 için derlendi; ek paket kurmaz).
#   bash ai.sh indir     modeli GitHub'dan indirir (35,2 GB; yarıda kalırsa kaldığı yerden sürer)
#   bash ai.sh baslat    modeli başlatır (OpenAI uyumlu API) — yalnız 127.0.0.1'i dinler, CPU/bellek sınırlı
#                        port izni alındıysa: DINLE=<bu sunucunun IP'si> bash ai.sh baslat (anahtar zorunlu olur)
#   bash ai.sh sohbet    terminalde sohbet (port ya da tünel gerekmez)
#   bash ai.sh hiz       hızı ölçer
#   bash ai.sh durum     çalışıyor mu, ne kadar kaynak kullanıyor
#   bash ai.sh durdur    kapatır, geride süreç bırakmaz
#   bash ai.sh api       opencode'a yazılacak adres, model adı ve anahtar
# Ayar (isteğe bağlı): PORT=18080 CEKIRDEK=32 DUGUM=1 BAGLAM=131072 BELLEK=64G DUSUNME=low  → ör. CEKIRDEK=16 bash ai.sh baslat
set -u
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$KOK/bin"; MDIR="$KOK/model"; BIRIM=portable-ai
PORT="${PORT:-18080}"; BAGLAM="${BAGLAM:-131072}"; BELLEK="${BELLEK:-64G}"; DUSUNME="${DUSUNME:-low}"
AD=Qwen4-35B-A3B-UD-Q4_K_M
MODEL="${MODEL:-$MDIR/$AD-00001-of-00002.gguf}"
ADRES="${ADRES:-https://github.com/alparslanozturk/opencode/releases/download/model-qwen4-35b-a3b-q4km}"
PARCA=2000000000
ADRES_D="$KOK/.dinle"; ANAHTAR_D="$KOK/.api-anahtari"
[ "${1:-}" = baslat ] || DINLE="${DINLE:-$(cat "$ADRES_D" 2> /dev/null)}"  # öteki komutlar son başlatılan adresi kullanır
DINLE="${DINLE:-127.0.0.1}"
UC="http://$DINLE:$PORT"
dur() { echo "HATA: $*" >&2; exit 1; }
saglikli() { curl -sf --noproxy '*' --max-time 3 "$UC/health" > /dev/null 2>&1; }

indir_dosya() { # <dosya> <boyut> <sha256>
  local f="$1" boyut="$2" sha="$3" y="$MDIR/$1.yarim" var no ad beklenen
  if [ -f "$MDIR/$f" ] && [ "$(stat -c %s "$MDIR/$f")" = "$boyut" ]; then echo "$f hazır"; return 0; fi
  touch "$y" || dur "$MDIR yazılamıyor"
  while var="$(stat -c %s "$y")"; [ "$var" -lt "$boyut" ]; do
    if [ $((var % PARCA)) -ne 0 ]; then var=$((var / PARCA * PARCA)); truncate -s "$var" "$y"; fi  # yarım eklenmiş parça baştan
    no="$(printf '%02d' $((var / PARCA + 1)))"; ad="$f.parca$no"
    beklenen="$(awk -v a="$ad" '$2 == a {print $1}' "$MDIR/parcalar.sha256")"
    [ -n "$beklenen" ] || dur "$ad için kontrol değeri yok"
    echo "== $ad ($((var / 1000000000)) / $((boyut / 1000000000)) GB)"
    if [ "$(sha256sum "$MDIR/$ad" 2> /dev/null | cut -d' ' -f1)" != "$beklenen" ]; then  # elle indirilen parça da kullanılır
      curl -fL --retry 5 --retry-delay 5 -C - -o "$MDIR/$ad" "$ADRES/$ad" || dur "$ad indirilemedi — aynı komutu yeniden çalıştırın, kaldığı yerden sürer"
      [ "$(sha256sum "$MDIR/$ad" | cut -d' ' -f1)" = "$beklenen" ] || { rm -f "${MDIR:?}/${ad:?}"; dur "$ad bozuk indi, silindi — yeniden çalıştırın"; }
    fi
    cat "$MDIR/$ad" >> "$y" || dur "diske yazılamadı (yer var mı: df -h $MDIR)"
    rm -f "${MDIR:?}/${ad:?}"
  done
  echo "== $f doğrulanıyor"
  [ "$(sha256sum "$y" | cut -d' ' -f1)" = "$sha" ] || dur "$f doğrulanmadı — $y dosyasını silip yeniden indirin"
  mv "$y" "$MDIR/$f"; echo "$f hazır"
}

indir() {
  local bos; bos="$(df -P -B1000000000 "$MDIR" | awk 'NR == 2 {print $4}')"
  if [ ! -f "$MDIR/$AD-00001-of-00002.gguf" ] && [ ! -f "$MDIR/$AD-00001-of-00002.gguf.yarim" ] && [ "$bos" -lt 40 ]; then dur "en az 40 GB boş yer gerekir, $bos GB var: $MDIR"; fi
  indir_dosya "$AD-00001-of-00002.gguf" 23664328800 d37d19099ff3c2eebc58c0bea9e0919fb4a1a4697d61e6081660762489b5f433
  indir_dosya "$AD-00002-of-00002.gguf" 11520258240 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
  echo "TAMAM. Klasörü sunucuya kopyalayın: scp -r $KOK root@<sunucu>:/models/"
}

baslat() {
  local dugum cpular n kume=0 bos
  saglikli && { echo "Zaten çalışıyor: $UC"; return 0; }
  [ -f "$MODEL" ] || dur "model yok: $MODEL — önce: bash ai.sh indir"
  if [ "$MODEL" = "$MDIR/$AD-00001-of-00002.gguf" ]; then
    [ "$(stat -c %s "$MODEL")" = 23664328800 ] && [ "$(stat -c %s "$MDIR/$AD-00002-of-00002.gguf" 2> /dev/null)" = 11520258240 ] || dur "model dosyaları eksik kopyalanmış — iki .gguf dosyasının boyutuna bakın"
    bos="$(awk '/MemAvailable/ {print int($2 / 1048576)}' /proc/meminfo)"; [ "$bos" -ge 64 ] || dur "boş bellek $bos GB, en az 64 GB gerekir"
  fi
  case "$DINLE" in
    127.0.0.1) ;;
    0.0.0.0 | ::) dur "bütün ağlara açılmaz — izin alınan IP'yi yazın: DINLE=<IP>" ;;
    *) ip -o addr show 2> /dev/null | grep -qF " $DINLE/" || dur "$DINLE bu sunucunun adresi değil" ;;
  esac
  if [ "$DINLE" != 127.0.0.1 ] && [ ! -s "$ANAHTAR_D" ]; then (umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$ANAHTAR_D") || dur "anahtar üretilemedi"; fi
  if (exec 3<> "/dev/tcp/$DINLE/$PORT") 2> /dev/null; then dur "$PORT portu dolu — başka port verin: PORT=18090 bash ai.sh baslat"; fi
  chmod +x "$BIN"/llama-* 2> /dev/null
  "$BIN/llama-server" --version > /dev/null 2>&1 || dur "program açılmadı: $("$BIN/llama-server" --version 2>&1 | head -2)"
  # Tek işlemci (NUMA düğümü), çekirdek başına tek iş parçacığı → öteki işlemci tamamen boşta kalır
  dugum="${DUGUM:-$(lscpu -p=NODE | grep -v '^#' | sort -n | tail -1)}"; dugum="${dugum:-0}"
  systemctl is-active --quiet rke2-agent 2> /dev/null && kume=1; systemctl is-active --quiet rke2-server 2> /dev/null && kume=1
  n="${CEKIRDEK:-$([ "$kume" = 1 ] && echo 16 || echo 32)}"
  cpular="$(lscpu -p=CPU,CORE,NODE | grep -v '^#' | awk -F, -v d="$dugum" '($3 == d || $3 == "") && !g[$2]++ {print $1}' | tail -n "$n" | paste -sd,)"
  [ -n "$cpular" ] || dur "NUMA düğümü $dugum bulunamadı (lscpu)"
  n="$(echo "$cpular" | tr ',' '\n' | wc -l)"
  [ "$kume" = 1 ] && echo "UYARI: bu sunucu Kubernetes kümesinde. Zamanlayıcı bu programı görmez; iş yoğunken durdurun."
  set -- "$BIN/llama-server" -m "$MODEL" --host "$DINLE" --port "$PORT" --offline -a qwen4 -c "$BAGLAM" -np 1 -t "$n" -tb "$n" --prio -1 --poll 0 \
    --load-mode mmap --lazy-mode on --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --reasoning-effort "$DUSUNME" --no-slots --cors-origins localhost
  [ "$DINLE" = 127.0.0.1 ] || set -- "$@" --api-key-file "$ANAHTAR_D" --no-ui
  echo "$DINLE" > "$ADRES_D"
  if [ "$(id -u)" = 0 ] && [ -d /run/systemd/system ]; then
    systemctl reset-failed "$BIRIM" 2> /dev/null
    systemd-run --quiet --unit="$BIRIM" --description="portable-ai (CPU)" -p AllowedCPUs="$cpular" -p AllowedMemoryNodes="$dugum" -p CPUWeight=1 -p IOWeight=1 \
      -p Nice=19 -p MemoryMax="$BELLEK" -p MemorySwapMax=0 -p OOMScoreAdjust=1000 -p NoNewPrivileges=yes "$@" || dur "başlatılamadı"
  else
    echo "Not: root/systemd yok — bellek sınırı uygulanmaz, yalnız çekirdek ve öncelik."
    setsid taskset -c "$cpular" nice -n 19 "$@" > "$KOK/sunucu.log" 2>&1 < /dev/null &
    echo $! > "$KOK/sunucu.pid"
  fi
  echo "Model yükleniyor ($n çekirdek, NUMA $dugum, bellek ≤ $BELLEK)…"
  for _ in $(seq 900); do
    saglikli && { echo "HAZIR: $UC — opencode için: bash ai.sh api · kapatmak: bash ai.sh durdur"; return 0; }
    calisiyor || { kayit; dur "açılırken kapandı, son satırlar yukarıda"; }
    sleep 1
  done
  kayit; dur "15 dakikada hazır olmadı — bash ai.sh durdur"
}
calisiyor() { systemctl is-active --quiet "$BIRIM" 2> /dev/null || { [ -f "$KOK/sunucu.pid" ] && kill -0 "$(cat "$KOK/sunucu.pid")" 2> /dev/null; }; }
kayit() { if [ -f "$KOK/sunucu.log" ]; then tail -15 "$KOK/sunucu.log"; else journalctl -u "$BIRIM" -n 15 --no-pager -o cat 2> /dev/null; fi; }

durum() {
  if saglikli; then echo "çalışıyor: $UC"; elif calisiyor; then echo "açılıyor"; else echo "kapalı"; return 0; fi
  systemctl show "$BIRIM" -p MemoryCurrent -p MemoryMax -p AllowedCPUs -p ActiveEnterTimestamp 2> /dev/null | grep -v '=$'
  kayit | tail -5
}
durdur() {
  systemctl stop "$BIRIM" 2> /dev/null
  [ -f "$KOK/sunucu.pid" ] && kill "$(cat "$KOK/sunucu.pid")" 2> /dev/null
  for _ in $(seq 20); do calisiyor || break; sleep 1; done
  calisiyor && dur "kapanmadı"
  rm -f "${KOK:?}/sunucu.pid" "${KOK:?}/sunucu.log" "${KOK:?}/.dinle"
  echo "kapalı"
}
istemci() { saglikli || dur "model çalışmıyor — önce: bash ai.sh baslat"; PORTABLE_AI_ANAHTAR="$(anahtar)" python3 -I "$KOK/sohbet.py" "$UC" "$@"; }
anahtar() { if [ "$DINLE" = 127.0.0.1 ]; then echo yerel; else cat "$ANAHTAR_D"; fi; }
api() {
  saglikli || dur "model çalışmıyor — önce: bash ai.sh baslat"
  printf '%s\n' "opencode env dosyasına:" "KURUM_URL=\"$UC/v1\"" "KURUM_KEY=\"$(anahtar)\"" "MODEL_ID=\"qwen4\""
}

case "${1:-}" in
  indir) indir ;; baslat) baslat ;; durum) durum ;; durdur) durdur ;;
  sohbet) istemci ;; hiz) istemci --hiz ;; api) api ;;
  *) sed -n "2,11p" "$0" | sed 's/^# \{0,1\}//' ;;
esac
