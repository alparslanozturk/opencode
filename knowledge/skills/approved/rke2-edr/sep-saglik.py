#!/usr/bin/env python3
# sep-saglik.py — güvenlik ajanlarının FİLO sağlığı, sunucu başına tek satır (rke2-edr §0, sep.md §2e; Alp 2026-12-22).
# Ölçer: OS + çekirdek, SEP paket sürümü, Auto-Protect açık mı (/proc/sisap/status), sisap/sisevt modülleri, SEP süreç sayısı,
# sdcss.slice sınırı, çekirdek sayısı, XDR ve Twistlock var mı. İşaretler (yalnız kaynaklı kural):
#   AP kapalı / modül yok        → koruma çalışmıyor olabilir (KB 266368: uyumlu modül yoksa AP kapalı kurulur; --update-kmod)
#   RHEL 9.7+ ve SEP kurulu      → "RU9 mu doğrula" (KB 423417: RU8 ve öncesi 9.7'de kurulmaz) — sürüm→RU eşlemesi uydurulmaz
#   XDR + Twistlock birlikte     → kurum kuralına aykırı (Alp 2026-12-22); SEP + XDR → üretici desteklemiyor (Palo Alto)
#   slice sınırı yok             → kurum 08-sep-sinirlama uygulanmamış (rke2-edr §0)
#
#   python3 sep-saglik.py komut <grup|a,b,> <hosts.ini>     # salt-okunur ansible komutunu basar (çıktı isler/cikti/filo/sep)
#   python3 sep-saglik.py tablo isler/cikti/filo/sep         # ansible -t çıktısından tablo + işaretler
# Yalnız okur. Python 3.6 uyumlu.
import json
import os
import re
import shlex
import sys

UZAK = (
    'echo os=$(grep -E "^(ID|VERSION_ID)=" /etc/os-release | sort | cut -d= -f2 | tr -d "\\"" | tr "\\n" "-"); echo cekirdek=$(uname -r); echo cpu=$(nproc); '
    'echo sep=$(rpm -qa | grep -iE "^(sdcss|symantec)" | sort | head -3 | tr "\\n" ","); '
    'echo ap=$(sed -n "s/.*mode=\\([A-Za-z]*\\).*/\\1/p" /proc/sisap/status 2>/dev/null | head -1); '
    'echo modul=$(lsmod | awk "/^sis/{printf \\"%s,\\", \\$1}"); '
    'echo sep_surec=$(pgrep -c -f "[/]opt/Symantec|[/]usr/lib/symantec" 2>/dev/null); '
    'echo slice=$(systemctl show sdcss.slice -p CPUQuotaPerSecUSec -p MemoryMax --value 2>/dev/null | tr "\\n" "/"); '
    'echo xdr=$(systemctl is-active traps_pmd 2>/dev/null); '
    'echo twistlock=$(pgrep -x defender >/dev/null && echo var || echo yok)'
)


def komut(grup, ini):
    return "ansible %s -i %s -m shell -f 20 -T 10 -t isler/cikti/filo/sep -a %s" % (grup, ini, shlex.quote(UZAK))


def oku_dizin(dizin):
    """ansible -t çıktısı: dosya adı = host, içerik JSON (stdout / unreachable / msg)."""
    out = {}
    for ad in sorted(os.listdir(dizin)):
        yol = os.path.join(dizin, ad)
        if not os.path.isfile(yol):
            continue
        try:
            js = json.load(open(yol))
        except (ValueError, OSError):
            out[ad] = {"_hata": "okunamadı"}
            continue
        if js.get("unreachable"):
            out[ad] = {"_hata": "ERİŞİLEMEZ"}
            continue
        if js.get("rc", 0) != 0 and not js.get("stdout"):
            out[ad] = {"_hata": "rc=%s %s" % (js.get("rc"), (js.get("msg") or js.get("stderr") or "")[:60])}
            continue
        d = {}
        for s in (js.get("stdout") or "").splitlines():
            if "=" in s:
                k, v = s.split("=", 1)
                d[k.strip()] = v.strip()
        out[ad] = d
    return out


def surum_9_7_ve_ustu(os_):
    m = re.match(r"^rhel-(\d+)\.(\d+)", (os_ or "").strip("-"))
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (9, 7)


def isaretler(d):
    i = []
    sep = bool(d.get("sep"))
    if sep:
        ap = (d.get("ap") or "").upper()
        if ap == "DIS":
            i.append("AP KAPALI")
        elif not ap:
            i.append("AP durumu yok (/proc/sisap)")
        if "sisap" not in (d.get("modul") or ""):
            i.append("sisap modülü yok")
        if (d.get("sep_surec") or "0") in ("", "0"):
            i.append("SEP süreci yok")
        if surum_9_7_ve_ustu(d.get("os")):
            i.append("9.7+: RU9 mu doğrula")
        sl = d.get("slice") or ""
        if not sl.strip("/") or sl.startswith("infinity"):
            i.append("slice sınırı yok")
    xdr = d.get("xdr") == "active"
    tw = d.get("twistlock") == "var"
    if xdr and tw:
        i.append("⚠ XDR+Twistlock (kurum kuralı)")
    if xdr and sep:
        i.append("⚠ SEP+XDR (üretici desteklemiyor)")
    return i


def tablo(dizin):
    if not os.path.isdir(dizin):
        print("dizin yok: %s — önce: sep-saglik.py komut … ile basılan ansible komutunu çalıştır" % dizin)
        return 2
    veri = oku_dizin(dizin)
    if not veri:
        print("dizinde sonuç yok: %s" % dizin)
        return 2
    w = max(len(h) for h in veri)
    print("%-*s  %-10s %-28s %-4s %-26s %-4s %-5s %-4s %s" % (w, "sunucu", "os", "çekirdek", "cpu", "sep", "ap", "xdr", "twl", "işaret"))
    sayac = {"sorunlu": 0, "temiz": 0, "erişilemez": 0}
    for h, d in veri.items():
        if "_hata" in d:
            print("%-*s  %s" % (w, h, d["_hata"]))
            sayac["erişilemez"] += 1
            continue
        i = isaretler(d)
        sayac["sorunlu" if i else "temiz"] += 1
        sep = (d.get("sep") or "-").split(",")[0]
        print("%-*s  %-10s %-28s %-4s %-26s %-4s %-5s %-4s %s" % (
            w, h, (d.get("os") or "?")[:10], (d.get("cekirdek") or "?")[:28], d.get("cpu") or "?", sep[:26],
            d.get("ap") or "-", "evet" if d.get("xdr") == "active" else "-", "var" if d.get("twistlock") == "var" else "-",
            " · ".join(i) or "✓"))
    print("Özet: %d sunucu · temiz %d · işaretli %d · erişilemez %d" % (len(veri), sayac["temiz"], sayac["sorunlu"], sayac["erişilemez"]))
    print("Kaynak: sep.md §2e (KB 266368 AP/modül, KB 423417 RHEL 9.7), §2d (Palo Alto), SKILL §0 (kurum kuralı, slice).")
    return 1 if sayac["sorunlu"] or sayac["erişilemez"] else 0


def main(a):
    if len(a) >= 3 and a[0] == "komut":
        print(komut(a[1], a[2]))
        print("sonra: python3 %s tablo isler/cikti/filo/sep" % os.path.abspath(__file__))
        return 0
    if len(a) >= 2 and a[0] == "tablo":
        return tablo(a[1])
    print("kullanım: sep-saglik.py komut <grup|a,b,> <hosts.ini> | sep-saglik.py tablo <ansible -t dizini>")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
