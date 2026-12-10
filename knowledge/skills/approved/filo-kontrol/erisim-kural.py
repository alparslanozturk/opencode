#!/usr/bin/env python3
# erisim-kural.py — FW/erişim KURAL LİSTESİ (kaynak → hedef:port) doğrulaması. Tabloyu model yazmaz, betik gerçek çıktıdan basar.
# Neden (Alp, 2026-12-04): saha modeli kural tablosunu (RANCHER/SAT/REGISTRY … kaynak · hedef · port) "TÜM TESTLER TAMAMLANDI —
# eksik yok" diye kendisi doldurdu; bir kaynak adını da yanlış yazdı (iki harfin yeri değişti). Yanlış adla test başarılı olamaz → tablo
# çıktıdan gelmemişti. Burada her satırın sonucu, o kaynak host'ta çalışan bağlantı denemesinin çıktısıdır; çıktı yoksa "ÇIKTI YOK".
#
# Kural dosyası (satır başına bir kural; # yorum):
#   <ad> <kaynak> <hedef>[,<hedef>…] <port>[,<port>…]
#   1a  ornekmaster01         10.0.0.5           443
#   3a  jump                  10.0.0.21-26       22          ← aralık açılır (son oktet / ad01-03)
#   4b  test_workers          cr-test.ornek.local 443        ← kaynak: hosts.ini'deki host ya da grup (ansible deseni)
# Kaynak adları işin hosts.ini'sinden gelir (is-envanter.py kontrol-<ad> <adlar>) — elle yeniden yazma.
#
# kullanım:
#   erisim-kural.py komut <kurallar> -i <hosts.ini> [--dizin isler/cikti/filo/kural]   → çalıştırılacak ansible komutlarını basar (yalnız okur)
#   erisim-kural.py ozet  <kurallar> -i <hosts.ini> [--dizin isler/cikti/filo/kural]   → tablo (kural · kaynak host · hedef · port · sonuç)
# Sonuç: AÇIK · RED (paket gitti, port dinlemiyor — FW konusu değil) · ZAMAN AŞIMI (FW/yol) · DNS YOK (kaynakta ad çözülmedi) ·
#        KAYNAĞA ERİŞİLEMEDİ (ssh) · ÇIKTI YOK. Çıkış: 0 hepsi açık · 1 açık olmayan var · 2 kullanım/okuma hatası.
import json
import os
import re
import shlex
import subprocess
import sys

DENEME = ('o=$(timeout 3 bash -c "</dev/tcp/{h}/{p}" 2>&1); r=$?; '
          'if [ $r -eq 0 ]; then echo "K {h} {p} ACIK"; elif [ $r -eq 124 ]; then echo "K {h} {p} ZAMAN_ASIMI"; '
          'elif echo "$o" | grep -qi refused; then echo "K {h} {p} RED"; else echo "K {h} {p} HATA ${{o##*: }}"; fi')
DNS = 'if getent hosts {h} >/dev/null 2>&1; then {deneme}; else echo "K {h} {p} DNS_YOK"; fi'


def deneme_betigi(ciftler):
    # döngü/[[ ]] yok: çift başına düz satır (kilit salt-okunur tanısın); ad ise önce kaynakta getent (DNS YOK ≠ FW)
    out = []
    for h, p in ciftler:
        d = DENEME.format(h=h, p=p)
        out.append(d if re.fullmatch(r"[\d.]+", h) else DNS.format(h=h, p=p, deneme=d))
    return "; ".join(out)


ETIKET = {"ACIK": "AÇIK", "RED": "RED (port dinlemiyor)", "ZAMAN_ASIMI": "ZAMAN AŞIMI (FW/yol)", "DNS_YOK": "DNS YOK (kaynakta)"}


def aralik_ac(t):
    # is-envanter.py aralik_ac ile aynı: "wor07-14" → wor07…wor14, "10.0.0.21-26" → son oktet; en çok 64
    m = re.match(r"^(\d{1,3}\.\d{1,3}\.\d{1,3}\.)(\d{1,3})-(\d{1,3})$", t) or re.match(
        r"^([a-z][a-z0-9]*?[a-z-])(\d+)-(?:\1)?(\d+)$", t, re.I)
    if not m:
        return [t]
    bas, son = int(m.group(2)), int(m.group(3))
    ip = t[0].isdigit()
    if not (son > bas) or son - bas > 63 or (ip and son > 255):
        return [t]
    gen = 0 if ip else len(m.group(2))
    return [m.group(1) + str(i).zfill(gen) for i in range(bas, son + 1)]


def kurallar_oku(yol):
    out = []
    for n, satir in enumerate(open(yol, encoding="utf-8"), 1):
        satir = satir.split("#", 1)[0].strip()
        if not satir:
            continue
        p = satir.split()
        if len(p) != 4 or not re.fullmatch(r"[\w-][\w.-]*", p[0]):
            sys.exit("kural satırı %d okunamadı (beklenen: <ad> <kaynak> <hedef,…> <port,…>): %s" % (n, satir))
        hedefler = [h for x in p[2].split(",") if x for h in aralik_ac(x)]
        portlar = [x for x in p[3].split(",") if x]
        if not all(re.fullmatch(r"\d{1,5}", x) for x in portlar) or not all(re.fullmatch(r"[\w.-]+", h) for h in hedefler):
            sys.exit("kural %s: hedef/port biçimi geçersiz" % p[0])
        if any(k["ad"] == p[0] for k in out):
            sys.exit("kural adı iki kez: %s (her kural ayrı çıktı dizinine yazar)" % p[0])
        out.append({"ad": p[0], "kaynak": p[1], "ciftler": [(h, pt) for h in hedefler for pt in portlar]})
    return out


def kaynak_hostlari(desen, envanter):
    # ansible'ın kendi desen çözümü — ad uydurulmaz; eşleşme yoksa boş
    try:
        p = subprocess.run(["ansible", desen, "-i", envanter, "--list-hosts"], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:  # envanter sözdizimi/desen hatası "envanterde yok" sayılmaz (inceleme 2026-12-07)
        hata = (p.stderr or p.stdout).decode(errors="replace").strip().splitlines()
        raise RuntimeError((hata or ["ansible rc=%d" % p.returncode])[-1][:120])
    return [s.strip() for s in p.stdout.decode(errors="replace").splitlines()[1:] if s.strip()]


def komut(kurallar, yol, envanter, dizin):
    print("# her kural kendi kaynağında çalışır; yalnız bağlantı denemesi (bash /dev/tcp, 3 sn) — hiçbir şey değişmez")
    for k in kurallar:
        betik = deneme_betigi(k["ciftler"])
        print("ansible %s -i %s -m shell -a %s -f 20 -T 10 -t %s" % (
            shlex.quote(k["kaynak"]), shlex.quote(envanter), shlex.quote(betik),
            shlex.quote(os.path.join(dizin, k["ad"]))))
    print("python3 %s ozet %s -i %s --dizin %s" % (shlex.quote(os.path.abspath(__file__)), shlex.quote(yol),
                                                   shlex.quote(envanter), shlex.quote(dizin)))


def ozet(kurallar, envanter, dizin):
    satirlar, acik_degil = [], 0
    for k in kurallar:
        kd = os.path.join(dizin, k["ad"])
        dosyalar = sorted(os.listdir(kd)) if os.path.isdir(kd) else []
        try:
            hostlar = kaynak_hostlari(k["kaynak"], envanter)
        except RuntimeError as e:
            satirlar.append((k["ad"], k["kaynak"], "-", "-", "ANSIBLE HATASI — %s" % e))
            acik_degil += 1
            continue
        if hostlar is None:
            hostlar = dosyalar
        if not hostlar:
            satirlar.append((k["ad"], k["kaynak"], "-", "-", "KAYNAK ENVANTERDE YOK (%s)" % k["kaynak"]))
            acik_degil += 1
            continue
        for h in hostlar:
            yol = os.path.join(kd, h)
            veri = None
            if os.path.isfile(yol):
                try:
                    veri = json.load(open(yol, encoding="utf-8"))
                except ValueError:
                    veri = None
            if veri is None:
                for hd, pt in k["ciftler"]:
                    satirlar.append((k["ad"], h, hd, pt, "ÇIKTI YOK"))
                    acik_degil += 1
                continue
            if veri.get("unreachable"):
                m = ((veri.get("msg") or "").strip().splitlines() or ["?"])[-1][:70]
                for hd, pt in k["ciftler"]:
                    satirlar.append((k["ad"], h, hd, pt, "KAYNAĞA ERİŞİLEMEDİ — " + m))
                    acik_degil += 1
                continue
            sonuc = {}
            for s in (veri.get("stdout") or "").splitlines():
                p = s.split(None, 4)
                if len(p) >= 4 and p[0] == "K":
                    sonuc[(p[1], p[2])] = ETIKET.get(p[3], "HATA " + (p[4] if len(p) > 4 else p[3]))
            for hd, pt in k["ciftler"]:
                r = sonuc.get((hd, pt), "ÇIKTI YOK")
                if r != "AÇIK":
                    acik_degil += 1
                satirlar.append((k["ad"], h, hd, pt, r))
    print("== Erişim kuralları — kaynak: %s (ansible tree), kural başına kaynak host'ta bash /dev/tcp" % dizin)
    print("%-6s %-24s %-34s %-6s %s" % ("kural", "kaynak host", "hedef", "port", "sonuç"))
    for s in satirlar:
        print("%-6s %-24s %-34s %-6s %s" % s)
    print("\n== %d deneme · açık olmayan: %d%s" % (len(satirlar), acik_degil,
          "" if acik_degil else " — hepsi açık"))
    if acik_degil:
        print("   ZAMAN AŞIMI = FW/yol talebi konusu · RED = ağ açık, hedefte servis dinlemiyor · DNS YOK = kaynakta ad çözülmüyor")
    return 1 if acik_degil else 0


def main(argv):
    if len(argv) < 2 or argv[0] not in ("komut", "ozet"):
        print(open(__file__, encoding="utf-8").read().split("\nimport")[0])
        return 2
    mod, yol, envanter, dizin = argv[0], argv[1], None, "isler/cikti/filo/kural"
    i = 2
    while i < len(argv):
        if argv[i] in ("-i", "--dizin") and i + 1 < len(argv):
            if argv[i] == "-i":
                envanter = argv[i + 1]
            else:
                dizin = argv[i + 1]
            i += 2
            continue
        print("bilinmeyen argüman: %s" % argv[i])
        return 2
    if not os.path.isfile(yol) or not envanter or not os.path.isfile(envanter):
        print("kullanım: erisim-kural.py komut|ozet <kurallar> -i <hosts.ini> [--dizin isler/cikti/filo/kural]")
        return 2
    kurallar = kurallar_oku(yol)
    if mod == "komut":
        komut(kurallar, yol, envanter, dizin)
        return 0
    return ozet(kurallar, envanter, dizin)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
