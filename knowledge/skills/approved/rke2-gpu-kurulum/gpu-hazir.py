#!/usr/bin/env python3
# gpu-hazir.py — GPU sunucusu kümeye girmeden / RKE2 yeniden başlamadan ÖNCE eksik var mı (rke2-gpu-kurulum §6–§7).
# Saha 2026-12-24: hazır containerd şablonunda pause satırı yoktu → node'daki bütün pod'lar düştü; 2026-11-13: varsayılan runtime nvidia,
# ikili diskte yok → aynı sonuç. İkisi de dosyaya bakınca önceden görülür. Ölçer: sürücü, modül lisansı, GPU sayısı, Fabric Manager,
# RKE2/containerd sürümü, geçerli şablon, pause (sandbox) adresi, varsayılan runtime ve ikilisi, node'daki pause imajları.
#
#   python3 gpu-hazir.py komut <grup|a,b,> <hosts.ini>        # salt-okunur ansible komutunu basar (çıktı isler/cikti/filo/gpu-hazir)
#   python3 gpu-hazir.py tablo isler/cikti/filo/gpu-hazir [N]  # sunucu başına sonuç; N = beklenen GPU sayısı (ör. 8)
# Yalnız okur; config.toml'un kendisini BASMAZ (registry parolası taşıyabilir). ⛔ = pod'ları düşürür · ! = bak. Python 3.6 uyumlu.
import json
import os
import re
import shlex
import sys

# Uzakta çalışan okuma: düz `echo ad=$(okuma)` satırları — kilit bunu okuma sayar, onay sormaz (işlev/döngü yazma). Çift süslü parantez
# yazılmaz: ansible -a onu Jinja sanır. Şablondan yalnız pause ve varsayılan runtime satırı okunur.
CTD = "/var/lib/rancher/rke2/agent/etc/containerd"
IKILI = "/usr/local/nvidia/toolkit/nvidia-container-runtime"


def _toml(ad, dosya):
    return ('echo %s_din=$(grep -c "[{][{]" %s 2>/dev/null); echo %s_pause=$(grep -E "^[[:space:]]*sandbox(_image)?[[:space:]]*=" %s 2>/dev/null | head -1); '
            'echo %s_rt=$(grep -E "^[[:space:]]*default_runtime_name[[:space:]]*=" %s 2>/dev/null | head -1); ' % (ad, dosya, ad, dosya, ad, dosya))


UZAK = (
    'echo rke2=$(ls /var/lib/rancher/rke2/data 2>/dev/null | sort -V | tail -1); '
    'echo servis=$(systemctl is-active rke2-agent)/$(systemctl is-active rke2-server); '
    'echo containerd=$(/var/lib/rancher/rke2/bin/containerd --version 2>/dev/null | head -1); '
    + _toml("v3", CTD + "/config-v3.toml.tmpl") + _toml("v2", CTD + "/config.toml.tmpl") + _toml("ayar", CTD + "/config.toml") +
    'echo ikili=$(ls ' + IKILI + ' 2>/dev/null); '
    'echo imaj=$(/var/lib/rancher/rke2/bin/ctr -a /run/k3s/containerd/containerd.sock -n k8s.io images ls -q 2>/dev/null | grep pause | grep -v @); '
    'echo surucu=$(head -1 /proc/driver/nvidia/version 2>/dev/null); '
    'echo lisans=$(modinfo -F license nvidia 2>/dev/null | head -1); '
    'echo gpu=$(nvidia-smi -L 2>/dev/null | grep -c "^GPU"); '
    'echo fm_birim=$(systemctl list-unit-files nvidia-fabricmanager.service --no-legend 2>/dev/null | head -1); '
    'echo fm=$(systemctl is-active nvidia-fabricmanager); true'
)


def duzelt(ham):
    """Uzaktaki ham satırlar → tablo alanları. Geçerli şablon: config-v3.toml.tmpl varsa o, yoksa config.toml.tmpl (RKE2 belgesi)."""
    g = lambda k: (ham.get(k) or "").strip()  # noqa: E731

    def deger(k):  # sandbox = "adres"  → adres
        m = re.search(r"=\s*[\"']([^\"']+)", g(k))
        return m.group(1) if m else ""
    s = "v3" if g("v3_din") else "v2" if g("v2_din") else ""  # grep -c dosya yoksa hiçbir şey basmaz
    m_rke2 = re.match(r"(v\d+\.\d+\.\d+-rke2r\d+)", g("rke2"))
    m_ctd = re.search(r"\bv?(\d+\.\d+\.\d+)", g("containerd"))
    m_sur = re.search(r"Kernel Module.*?\s(\d+\.[\d.]+)\s", g("surucu") + " ")
    return {"rke2": m_rke2.group(1) if m_rke2 else "", "servis": g("servis"), "containerd": m_ctd.group(1) if m_ctd else "",
            "sablon": {"v3": "config-v3.toml.tmpl", "v2": "config.toml.tmpl"}.get(s, ""), "sablon_dinamik": g(s + "_din") if s else "",
            "sablon_pause": deger(s + "_pause"), "sablon_rt": deger(s + "_rt"), "ayar": "var" if g("ayar_din") else "yok",
            "ayar_pause": deger("ayar_pause"), "ayar_rt": deger("ayar_rt"), "ikili": "var" if g("ikili") else "yok",
            "imaj": g("imaj"), "surucu": m_sur.group(1) if m_sur else "", "lisans": g("lisans"), "gpu": g("gpu"),
            "fm": (g("fm") or "?") if g("fm_birim") else "yok"}


# containerd'nin kendi varsayılanı (containerd kaynağı internal/cri/config: v2.0.7, v2.1.5, v2.2.0 — okundu 2026-12-24)
VARSAYILAN_PAUSE = {"2.0": "registry.k8s.io/pause:3.10", "2.1": "registry.k8s.io/pause:3.10", "2.2": "registry.k8s.io/pause:3.10.1"}


def komut(grup, ini):
    return "ansible %s -i %s -b -m shell -f 20 -T 10 -t isler/cikti/filo/gpu-hazir -a %s" % (shlex.quote(grup), shlex.quote(ini), shlex.quote(UZAK))


def oku_dizin(dizin):
    out = {}
    for ad in sorted(os.listdir(dizin)):
        yol = os.path.join(dizin, ad)
        if not os.path.isfile(yol):
            continue
        try:
            with open(yol) as f:
                js = json.load(f)
        except (ValueError, OSError):
            out[ad] = {"_hata": "okunamadı"}
            continue
        if js.get("unreachable"):
            out[ad] = {"_hata": "ERİŞİLEMEZ"}
        elif "ayar_din=" not in (js.get("stdout") or ""):
            out[ad] = {"_hata": "ölçülemedi: rc=%s %s" % (js.get("rc"), (js.get("msg") or js.get("stderr") or "")[:60])}
        else:
            out[ad] = duzelt(dict(s.split("=", 1) for s in js["stdout"].splitlines() if "=" in s))
    return out


def bulgular(d, beklenen):
    """→ (⛔ pod'ları düşürenler, ! bakılacaklar)."""
    agir, bak = [], []
    g = lambda k: (d.get(k) or "").strip()  # noqa: E731
    sablon, donmus = g("sablon"), bool(g("sablon")) and g("sablon_dinamik") in ("", "0")
    calisiyor = "active" in g("servis").split("/")
    # 1) pause (sandbox) adresi
    if g("ayar") == "var" and not g("ayar_pause"):
        if g("sablon_pause"):
            bak.append("şablona pause satırı eklenmiş ama config.toml'da yok — RKE2 restart bekliyor")
        else:
            m = re.match(r"v?(\d+\.\d+)", g("containerd"))
            hedef = VARSAYILAN_PAUSE.get(m.group(1) if m else "", "")
            imajlar = g("imaj").split()
            if hedef and hedef in imajlar:
                bak.append("pause satırı yok; %s import edildiği için ayakta — kalıcı satırı ekle (§7)" % hedef)
            else:
                agir.append("pause satırı yok → containerd internete gider: %s, node'da yok (§7)" % (hedef or "registry.k8s.io/pause"))
    elif donmus and not g("sablon_pause"):
        agir.append("%s içinde pause satırı yok → RKE2 %s pod'lar açılmaz (§7)" % (sablon, "yeniden başlayınca" if g("ayar_pause") else "başlayınca"))
    # 2) varsayılan runtime nvidia ama ikili yok
    if "nvidia" in (g("ayar_rt"), g("sablon_rt")) and g("ikili") != "var":
        agir.append("varsayılan runtime nvidia ama %s yok (§6)" % IKILI)
    # 3) sürücü
    n = int(g("gpu")) if g("gpu").isdigit() else 0
    if not n:
        bak.append("GPU görünmüyor (nvidia-smi -L boş; sürücü: %s) — rhel-gpu-surucu" % (g("surucu") or "yok"))
    elif beklenen and n != beklenen:
        bak.append("GPU sayısı %d, beklenen %d" % (n, beklenen))
    if g("lisans") and g("lisans") != "Dual MIT/GPL":
        bak.append("kapalı modül (lisans %s) — B300 yalnız açık modülle çalışır" % g("lisans"))
    if g("fm") not in ("active", "yok", ""):
        bak.append("Fabric Manager %s" % g("fm"))
    if g("rke2") and not calisiyor:
        bak.append("RKE2 kurulu, servis çalışmıyor")
    return agir, bak


def tablo(dizin, beklenen):
    if not os.path.isdir(dizin):
        print("dizin yok: %s — önce: gpu-hazir.py komut … ile basılan ansible komutunu çalıştır" % dizin)
        return 2
    veri = oku_dizin(dizin)
    if not veri:
        print("dizinde sonuç yok: %s" % dizin)
        return 2
    say = {"hazir": 0, "bak": 0, "engel": 0, "olculemedi": 0}
    pauselar = {}
    for h, d in veri.items():
        if "_hata" in d:
            print("%s  %s" % (h, d["_hata"]))
            say["olculemedi"] += 1
            continue
        agir, bak = bulgular(d, beklenen)
        say["engel" if agir else "bak" if bak else "hazir"] += 1
        p = d.get("ayar_pause") or d.get("sablon_pause") or "-"
        pauselar.setdefault(p, []).append(h)
        donmus = " (sabit kopya)" if d.get("sablon") and d.get("sablon_dinamik") in ("", "0") else ""
        print("%s  %s" % (h, "⛔ ENGEL VAR" if agir else "! BAK" if bak else "✓ HAZIR"))
        print("    rke2 %s · containerd %s · sürücü %s · GPU %s · FM %s" % tuple(d.get(k) or "-" for k in ("rke2", "containerd", "surucu", "gpu", "fm")))
        print("    şablon %s%s · varsayılan runtime %s · toolkit %s · pause %s" % (
            d.get("sablon") or "yok", donmus, d.get("ayar_rt") or d.get("sablon_rt") or "runc", d.get("ikili") or "-", p))
        for b in agir:
            print("    ⛔ " + b)
        for b in bak:
            print("    ! " + b)
    if len(pauselar) > 1:
        print("pause adresi sunucular arasında farklı: " + " · ".join("%s → %s" % (k, ",".join(v)) for k, v in sorted(pauselar.items())))
    print("Özet: %d sunucu · hazır %d · bak %d · engel %d · ölçülemedi %d" % (len(veri), say["hazir"], say["bak"], say["engel"], say["olculemedi"]))
    return 1 if say["engel"] or say["olculemedi"] else 0


def main(a):
    if len(a) == 3 and a[0] == "komut":
        print(komut(a[1], a[2]))
        print("sonra: python3 %s tablo isler/cikti/filo/gpu-hazir 8" % os.path.abspath(__file__))
        return 0
    if len(a) in (2, 3) and a[0] == "tablo" and (len(a) == 2 or a[2].isdigit()):
        return tablo(a[1], int(a[2]) if len(a) == 3 else 0)
    print("kullanım: gpu-hazir.py komut <grup|a,b,> <hosts.ini> | gpu-hazir.py tablo <ansible -t dizini> [beklenen GPU sayısı]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
