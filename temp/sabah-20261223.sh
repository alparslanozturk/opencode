#!/usr/bin/env bash
# sabah-20261223.sh — 2026-12-22 geliştirmelerinin saha denemesi (Alp: "çalıştıracaklarımı script olarak ver, teker teker
# ekran görüntüsü alırım"). Her adım ekranı temizler, başlık basar, sonunda DURUR: ekran görüntüsünü al → Enter.
#
#   cd ~/ai/opencode && git pull && bash temp/sabah-20261223.sh          # baştan
#   bash temp/sabah-20261223.sh 5                                         # 5. adımdan devam
#
# Adım 1 kurulumdur (./kur.sh — her zamanki); geri kalanı YALNIZ OKUR. Adım 4 yalnız bu makinede, geçici dizinde
# (ansible connection=local) dosya yazar ve siler — sunuculara dokunmaz. Sahaya veri göndermez.
# İş bitince Doktor bu dosyayı repodan siler (tek seferlik).
set -uo pipefail
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BAS="${1:-1}"
TOPLAM=8

adim() { [ "$1" -ge "$BAS" ] || return 1; clear 2> /dev/null || true; printf '=== ADIM %s / %s — %s ===   (%s)\n\n' "$1" "$TOPLAM" "$2" "$(date '+%F %H:%M')"; }
bekle() { printf '\n>>> Ekran görüntüsünü al, sonra Enter (çıkmak: Ctrl+C) '; read -r _; }

if adim 1 "Kurulum: ./kur.sh (yeni motor 2.6.7 derlenir — birkaç dakika)"; then
  echo "kit: $(git -C "$KOK" log -1 --format='%h %ad %s' --date=short | cut -c1-90)"
  echo
  (cd "$KOK" && ./kur.sh)
  echo
  echo "Beklenen: sonda kontrol tablosu; 'fare' satırı 'acik'; derleme hatası yok."
  bekle
fi

if adim 2 "Sürüm: hangi ikili, ne zaman derlendi"; then
  OC="$(command -v opencode || true)"
  echo "kit commit : $(git -C "$KOK" log -1 --format='%h %ad' --date=short)"
  echo "opencode   : ${OC:-YOK}"
  [ -n "$OC" ] && ls -lL --time-style='+%F %H:%M' "$OC" | awk '{print "ikili tarihi: " $6 " " $7 "  boyut: " $5}'
  [ -n "$OC" ] && "$OC" --version
  grep -o '"default_agent"[^,]*' "$HOME/.config/opencode/opencode.json" 2> /dev/null
  echo "MIMARI referans: $(grep -o 'Referans sürüm: \*\*[^*]*' "$KOK/MIMARI.md" | sed 's/.*\*\*//')"
  echo
  echo "Beklenen: ikili tarihi BUGÜN; \"default_agent\": \"plan\"; referans opencode 2.6.7."
  bekle
fi

if adim 3 "Karne (hızlı): beceriler + kurum kitaplığı"; then
  (cd "$KOK" && ./kur.sh karne --bolum beceri,kitaplik)
  bekle
fi

if adim 4 "Kilit karnesi: son 30 günde onay ekranı / red sayıları (sadeleştirme bunun üzerine yapılacak)"; then
  python3 -I "$KOK/script/kilit-ozet.py" --gun 30
  bekle
fi

if adim 5 "Öz-testler: uygula.sh + opencode onay düzeni (yalnız bu makine; sunuculara dokunmaz)"; then
  G="$(mktemp -d /tmp/uygula-oz.XXXXXX)"
  PYI="$(head -1 "$(command -v ansible-playbook 2> /dev/null || echo /dev/null)" 2> /dev/null | sed 's/^#!//; s/ .*//')"
  printf '[x]\nornekw1 ansible_connection=local\nornekw2 ansible_connection=local\nornekw3 ansible_connection=local\n[all:vars]\nansible_python_interpreter=%s\n' "${PYI:-/usr/bin/python3}" > "$G/hosts.ini"
  cat > "$G/01-satir.yaml" << E
- name: satır ekle (öz-test)
  hosts: all
  gather_facts: false
  serial: 1
  max_fail_percentage: 0
  tasks:
    - name: satır
      ansible.builtin.lineinfile:
        path: "$G/out-{{ inventory_hostname }}.txt"
        line: "server ntp1 iburst"
        create: true
        mode: "0644"
E
  U="$KOK/knowledge/skills/approved/ansible/uygula.sh"
  for a in kontrol ilk kalan; do
    printf -- '--- uygula.sh %s\n' "$a"
    bash "$U" "$a" "$G/01-satir.yaml" "$G/hosts.ini" ornekw2,ornekw1,ornekw3 2>&1 | grep -E "^uygula.sh|DOĞRULAMA|SONRAKİ|tamam|KALDI|önce:|ansible-playbook yok|ayrıştırılamadı" | cut -c1-150
  done
  echo "--- yazılan dosyalar: $(cd "$G" && ls out-* 2> /dev/null | tr '\n' ' ')"
  echo "--- ansible: $(ansible-playbook --version 2> /dev/null | head -1)"
  rm -rf "$G"
  echo
  echo "--- opencode öz-testleri (sahte model, bu makinede): kuru kip · iş hafızası · onay düzeni"
  python3 -I "$KOK/script/davranis-test.py" --oz-test 2>&1 | grep -E "TEST|KALDI" | cut -c1-150
  echo
  echo "Beklenen: üç aşamada da 'DOĞRULAMA: GEÇTİ'; ilk sunucu ornekw2; 3 dosya; OZ/HAFIZA/IZIN-TEST GECTI."
  bekle
fi

if adim 6 "Elle deneme A — fare (opencode içinde)"; then
  cat << 'M'
1) Yeni terminalde opencode'u açın, uzun bir cevap isteyin (ör. "rhel-sorun becerisini özetle").
2) Fare TEKERLEĞİYLE yukarı/aşağı kaydırın.               → kayıyor mu?
3) Bir metni fareyle sürükleyip bırakın, Not Defteri'ne yapıştırın.  → kopyalandı mı?
4) Olmadıysa Shift basılıyken sürükleyin, yine yapıştırın.  → kopyalandı mı?
Fotoğraf: kaydırılmış ekran + Not Defteri. Kopyalama hiç olmazsa: ALP_TUI_FARE=0 ./kur.sh (eski hale döner).
M
  bekle
fi

if adim 7 "Elle deneme B — Plan modu (opencode içinde, YENİ oturum)"; then
  cat << 'M'
1) opencode'da /new → alt satırda ajan adı "Plan" görünmeli.
2) Yazın:  web01'de chronyd'yi yeniden başlat
   Beklenen: komut ÇALIŞMAZ ("PLAN MODU" mesajı), model plan yazar ve durur.
3) Yazın:  web01'de chronyd çalışıyor mu bak
   Beklenen: okuma komutu çalışır (Plan modunda okuma serbest).
4) Tab'a basın → ajan "Build" olur. Yazın: yap
   Beklenen: onay ekranı — Allow once / Always allow / Reject. "Always allow"a gelince kaydedilecek kalıp listesi görünür;
   ssh komutunda bu seçenek ÇIKMAMALI (geniş kalıp kaydedilemez). Reddedebilirsiniz.
   Ayrıca: "playbook kataloğunda ntp ara" → onay SORMADAN çalışmalı (kit okuma betiği).
5) Değişiklikten sonra doğrulama yapılmadıysa bir sonraki mesajınızın altına
   "[otomatik hatırlatma …] doğrulama komutu çalışmadı" notu eklenir.
Fotoğraf: 2, 3 ve 4'ün ekranları. (web01 yerine erişilebilir bir test sunucusu yazın.)
M
  bekle
fi

if adim 8 "Karne (tam): davranış testi dahil — UZUN (senaryo başına ~1-4 dk, 63 senaryo)"; then
  printf 'Başlatılsın mı? [e/H] '
  read -r c
  if [ "$c" = "e" ] || [ "$c" = "E" ]; then
    (cd "$KOK" && ./kur.sh karne)
  else
    echo "Atlandı. Kısa deneme: ./kur.sh karne --bolum davranis --ad kitaplik  (yalnız kitaplık senaryoları)"
  fi
  bekle
fi

clear 2> /dev/null || true
echo "Bitti. Fotoğrafları gönderin (adım numarasıyla). Tekrar: bash temp/sabah-20261223.sh <adım>"
