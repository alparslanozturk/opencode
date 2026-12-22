#!/usr/bin/env bash
# uygula.sh — değişikliği HER ZAMAN aynı sırayla uygular (Alp 2026-12-22: "hata yapılmaması gereken işte önce playbook,
# sonra birinci node'da uygula, sonra adım adım"). Model sırayı seçmez; betik seçer.
#
#   uygula.sh kontrol <playbook> <hosts.ini> <hedef[,hedef…]> [-- <ansible bayrakları, ör. -e x=y>]
#       sözdizimi + playbook-denetim (ENGEL → dur) + hedef listesi + İLK sunucuda --check --diff. Hiçbir şey değişmez.
#   uygula.sh ilk     <playbook> <hosts.ini> <hedefler> [--dogrula '<salt-okunur komut>'] [-- …]
#       yalnız İLK sunucuda uygular, sonra doğrular: ikinci koşu --check changed=0 (+ varsa --dogrula komutu).
#   uygula.sh kalan   <playbook> <hosts.ini> <hedefler> [--dogrula '…'] [-- …]
#       kalan sunucularda TEK TEK uygular + doğrular; ilk hatada DURUR.
#
# Her aşama bir öncekinin başarısını ister (<playbook dizini>/.uygula/<ad>.durum; playbook değişirse baştan "kontrol").
# Her aşama sonunda "DOĞRULAMA: GEÇTİ/KALDI" satırı basılır — "yaptım" demenin kanıtı bu satırdır.
# Çıkış: 0 geçti · 1 uygulama/doğrulama kaldı · 2 kullanım/ön koşul.
set -uo pipefail

KULLANIM="kullanım: uygula.sh kontrol|ilk|kalan <playbook> <hosts.ini> <hedef[,hedef…]> [--dogrula '<komut>'] [-- <ansible bayrakları>]"
BURASI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

[ $# -ge 4 ] || { echo "$KULLANIM"; exit 2; }
ASAMA="$1" PB="$2" INI="$3" HEDEF="$4"
shift 4
DOGRULA=""
EK=()
while [ $# -gt 0 ]; do
  case "$1" in
    --dogrula) DOGRULA="${2:-}"; shift 2 ;;
    --) shift; EK=("$@"); break ;;
    *) echo "bilinmeyen: $1"; echo "$KULLANIM"; exit 2 ;;
  esac
done
case "$ASAMA" in kontrol | ilk | kalan) ;; *) echo "$KULLANIM"; exit 2 ;; esac
[ -f "$PB" ] || { echo "playbook yok: $PB"; exit 2; }
[ -f "$INI" ] || { echo "envanter yok: $INI (işin hosts.ini'si)"; exit 2; }
command -v ansible-playbook > /dev/null || { echo "ansible-playbook yok"; exit 2; }

AD="$(basename "$PB")"
DURUM_DIZIN="$(cd "$(dirname "$PB")" && pwd)/.uygula"
mkdir -p "$DURUM_DIZIN"
DURUM="$DURUM_DIZIN/${AD%.*}.durum"
LOG="$DURUM_DIZIN/${AD%.*}-$ASAMA-$(date +%Y%m%d-%H%M%S).log"
OZET="$(sha256sum "$PB" | cut -c1-16)"

baslik() { printf '\n== %s\n' "$*"; }
# PLAY RECAP satırından alan: recap <çıktı dosyası> <host> <alan>
recap() { grep -E "^${2}[[:space:]]+:" "$1" | tail -1 | grep -oE "$3=[0-9]+" | cut -d= -f2; }

# Hedef sunucular, SABİT sırada: --list-hosts sırası her koşuda değişebilir (ölçüldü: ansible-core 2.16) → önce kullanıcının
# yazdığı sırayla adı geçenler, sonra (grup adından gelen) kalanlar alfabetik. İlk sunucu "kontrol"de durum dosyasına yazılır.
hostlar() {
  local liste
  liste="$(ansible-playbook -i "$INI" "$PB" -l "$HEDEF" --list-hosts "${EK[@]}" 2> /dev/null |
    awk '/hosts \([0-9]+\):/{f=1; next} f && NF==1 {print $1} f && NF==0 {f=0}' | sort -u)"
  [ -n "$liste" ] || return 0
  printf '%s\n' "$HEDEF" | tr ',:' '\n\n' | sed 's/^[!&]//' | grep -Fxf <(printf '%s\n' "$liste") | awk '!g[$0]++'
  printf '%s\n' "$liste" | grep -vFxf <(printf '%s\n' "$HEDEF" | tr ',:' '\n\n' | sed 's/^[!&]//')
}

# uygula_ve_dogrula <host> → 0 geçti / 1 kaldı
uygula_ve_dogrula() {
  local h="$1" c1 c2
  c1="$(mktemp)" c2="$(mktemp)"
  baslik "$h: uygula"
  ansible-playbook -i "$INI" "$PB" -l "$h" "${EK[@]}" | tee "$c1"
  local rc=${PIPESTATUS[0]}
  if [ "$rc" -ne 0 ] || [ "$(recap "$c1" "$h" failed)" != "0" ] || [ "$(recap "$c1" "$h" unreachable)" != "0" ]; then
    echo "$h: UYGULAMA KALDI (rc=$rc, failed=$(recap "$c1" "$h" failed), unreachable=$(recap "$c1" "$h" unreachable))"
    rm -f "$c1" "$c2"
    return 1
  fi
  baslik "$h: doğrula — ikinci koşu --check (beklenen changed=0)"
  ansible-playbook -i "$INI" "$PB" -l "$h" --check "${EK[@]}" > "$c2" 2>&1
  local d_changed d_failed
  d_changed="$(recap "$c2" "$h" changed)" d_failed="$(recap "$c2" "$h" failed)"
  grep -E "^${h}[[:space:]]+:" "$c2" | tail -1
  if [ "$d_changed" != "0" ] || [ "$d_failed" != "0" ]; then
    echo "$h: DOĞRULAMA KALDI — ikinci koşu changed=${d_changed:-?} failed=${d_failed:-?} (uygulanmamış ya da playbook tekrar çalıştırılamaz)"
    grep -E "^(changed|failed|fatal):" "$c2" | head -10
    rm -f "$c1" "$c2"
    return 1
  fi
  if [ -n "$DOGRULA" ]; then
    baslik "$h: doğrula — $DOGRULA"
    if ! ansible "$h" -i "$INI" -m shell -a "$DOGRULA" -o "${EK[@]}"; then
      echo "$h: DOĞRULAMA KALDI — doğrulama komutu başarısız"
      rm -f "$c1" "$c2"
      return 1
    fi
  fi
  echo "$h: tamam (uygulandı, ikinci koşu changed=0$([ -n "$DOGRULA" ] && echo ", doğrulama komutu geçti"))"
  rm -f "$c1" "$c2"
  return 0
}

ana() {
mapfile -t HOSTLAR < <(hostlar)
if [ "${#HOSTLAR[@]}" -eq 0 ]; then
  ansible-playbook -i "$INI" "$PB" --syntax-check "${EK[@]}" > /dev/null 2>&1 ||
    { echo "playbook ayrıştırılamadı:"; ansible-playbook -i "$INI" "$PB" --syntax-check "${EK[@]}" 2>&1 | tail -8; exit 2; }
  echo "hedef envanterde eşleşmedi: -l $HEDEF ($INI) — ansible-playbook --list-hosts boş"
  exit 2
fi
ILK="${HOSTLAR[0]}"
if [ "$ASAMA" != kontrol ] && [ -f "$DURUM" ]; then  # kontrolde seçilen ilk sunucu sabit kalır
  kayitli="$(sed -n 's/^ilk=//p' "$DURUM")"
  if [ -n "$kayitli" ] && printf '%s\n' "${HOSTLAR[@]}" | grep -qFx "$kayitli"; then
    ILK="$kayitli"
    mapfile -t HOSTLAR < <(printf '%s\n' "$ILK"; printf '%s\n' "${HOSTLAR[@]}" | grep -vFx "$ILK")
  fi
fi
echo "uygula.sh $ASAMA · $AD (sha $OZET) · ${#HOSTLAR[@]} sunucu: ${HOSTLAR[*]} · ilk: $ILK · log: $LOG"

case "$ASAMA" in
  kontrol)
    baslik "sözdizimi"
    ansible-playbook -i "$INI" "$PB" --syntax-check "${EK[@]}" || { echo "DOĞRULAMA: KALDI (sözdizimi)"; exit 1; }
    baslik "playbook denetimi (bilinen hata kalıpları)"
    PY=python3
    python3 -c "import yaml" 2> /dev/null || PY="$(head -1 "$(command -v ansible-playbook)" | sed 's/^#!//; s/ .*//')"
    den="$("$PY" "$BURASI/playbook-denetim.py" "$PB" 2>&1)"
    drc=$?
    printf '%s\n' "$den"
    if [ "$drc" -eq 2 ] || printf '%s\n' "$den" | grep -q "^  ENGEL"; then
      echo "DOĞRULAMA: KALDI (denetimde ENGEL — düzelt, sonra yeniden kontrol)"
      exit 1
    fi
    baslik "$ILK: --check --diff (değişiklik yapılmaz)"
    c="$(mktemp)"
    ansible-playbook -i "$INI" "$PB" -l "$ILK" --check --diff "${EK[@]}" | tee "$c"
    rc=${PIPESTATUS[0]}
    if [ "$rc" -ne 0 ] || [ "$(recap "$c" "$ILK" failed)" != "0" ] || [ "$(recap "$c" "$ILK" unreachable)" != "0" ]; then
      rm -f "$c"
      echo "DOĞRULAMA: KALDI (--check başarısız; uygulanmadı)"
      exit 1
    fi
    printf 'sha=%s\nasama=kontrol\nilk=%s\n' "$OZET" "$ILK" > "$DURUM"
    rm -f "$c"
    echo "DOĞRULAMA: GEÇTİ (kontrol: sözdizimi + denetim + $ILK --check; hiçbir şey değişmedi)"
    echo "SONRAKİ (kullanıcı onayıyla): uygula.sh ilk $PB $INI $HEDEF${DOGRULA:+ --dogrula '…'}"
    ;;
  ilk)
    grep -q "^sha=$OZET$" "$DURUM" 2> /dev/null || { echo "önce: uygula.sh kontrol … (bu playbook sürümü için kontrol yok ya da playbook değişti)"; exit 2; }
    if uygula_ve_dogrula "$ILK"; then
      printf 'sha=%s\nasama=ilk\nilk=%s\n' "$OZET" "$ILK" > "$DURUM"
      echo "DOĞRULAMA: GEÇTİ ($ILK: uygulandı, ikinci koşu changed=0)"
      [ "${#HOSTLAR[@]}" -gt 1 ] && echo "SONRAKİ (kullanıcı onayıyla): uygula.sh kalan $PB $INI $HEDEF — ${HOSTLAR[*]:1}"
    else
      echo "DOĞRULAMA: KALDI ($ILK) — kalan sunuculara GEÇİLMEZ; çıktıyı kullanıcıya göster"
      exit 1
    fi
    ;;
  kalan)
    grep -q "^sha=$OZET$" "$DURUM" 2> /dev/null && grep -q "^asama=\(ilk\|kalan\)$" "$DURUM" ||
      { echo "önce: uygula.sh ilk … (ilk sunucu bu playbook sürümüyle geçmedi)"; exit 2; }
    n=0 top=$((${#HOSTLAR[@]} - 1))
    for h in "${HOSTLAR[@]:1}"; do
      if uygula_ve_dogrula "$h"; then
        n=$((n + 1))
      else
        echo "DOĞRULAMA: KALDI ($h; $n/$top tamam) — DURDU, sonrakilere geçilmedi"
        exit 1
      fi
    done
    printf 'sha=%s\nasama=kalan\nilk=%s\n' "$OZET" "$ILK" > "$DURUM"
    echo "DOĞRULAMA: GEÇTİ ($n/$top kalan sunucu: uygulandı, ikinci koşu changed=0)"
    ;;
esac
}

ana 2>&1 | tee -a "$LOG"
exit "${PIPESTATUS[0]}"
