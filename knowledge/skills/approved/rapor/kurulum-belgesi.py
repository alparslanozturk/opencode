#!/usr/bin/env python3
# kurulum-belgesi.py — sunucu kurulum/teslim belgesinin ÖLÇÜLEN kısmı: sunucular, disk yapısı + RAID (çizimli), kurulacak paketler,
# NVIDIA katmanı, durum tablosu. Çıktı Markdown; PDF'i pdf-rapor.py basar.
# Neden (saha 2026-12-25, GPU sunucusu kurulum belgesi): model belgeyi hafızasından yazdı — disk ve RAID bölümü hiç yoktu, paketler
# metnin içinde kaybolmuştu, playbook'ları bitmemiş sunucu "TAMAMLANDI" görünüyordu. Bunlar yazılmaz, ölçülür.
#
#   python3 kurulum-belgesi.py komut <grup|a,b,> <hosts.ini>      # salt-okunur ansible komutunu basar (çıktı isler/cikti/filo/belge)
#   python3 kurulum-belgesi.py md isler/cikti/filo/belge --baslik "<başlık>" [--ek <ek.md>] [--haric "<sunucu>=<neden>"]… > isler/cikti/rapor/<ad>.md
# --haric: bilerek kurulmayan sunucu (ör. donanım arızası) — eksik sayılmaz, nedeniyle yazılır.
# --ek: elle yazılan bölümler (kurulum adımları, öğrenilenler, kalan işler) — ölçülen bölümlerin ardına aynen eklenir.
# Yalnız okur, dosya yazmaz. Ölçülemeyen değer "ölçülmedi" yazılır, tahmin edilmez. Python 3.6 uyumlu.
import json
import os
import re
import shlex
import sys
import time

# (paket deseni, ne için, nereden, ne zaman zorunlu: hep | gpu | b300 | raid | "" = isteğe bağlı) — rhel-gpu-surucu/run-kurulum.md
PAKET = [
    ("Sürücü derleme ön koşulu", [
        ("tar", "`.run` dosyasını açar; yoksa \"Extraction failed\"", "BaseOS", "gpu"),
        ("zstd", "`.run` içeriğini açar", "BaseOS", "gpu"),
        ("xz", "`.run` içeriğini açar", "BaseOS", "gpu"),
        ("gcc", "çekirdek modülünü derler", "AppStream", "gpu"),
        ("make", "çekirdek modülünü derler", "BaseOS", "gpu"),
        ("elfutils-libelf-devel", "modül derlemesi", "BaseOS / AppStream", "gpu"),
        ("kernel-headers", "derleme başlıkları", "BaseOS / AppStream", "gpu"),
        ("kernel-devel", "ÇALIŞAN çekirdekle aynı sürüm olmalı", "BaseOS / AppStream", "gpu"),
    ]),
    ("Disk ve RAID", [
        ("mdadm", "yazılım RAID'i", "BaseOS", "raid"),
        ("lvm2", "VG / LV", "BaseOS", "raid"),
        ("xfsprogs", "xfs dosya sistemi", "BaseOS", "raid"),
        ("nvme-cli", "disk sağlığı (`nvme smart-log`)", "BaseOS", ""),
    ]),
    ("Persistence", [
        ("nvidia-persistenced", "GPU ayarını açılışta kalıcı yapan servis; sürücüyle AYNI sürüm", "NVIDIA deposu", "pdyok"),
        ("libnvidia-cfg", "nvidia-persistenced'in istediği kitaplık; AYNI sürüm", "NVIDIA deposu", "pdyok"),
    ]),
    ("NVSwitch / NVLink", [
        ("nvidia-fabricmanager", "GPU'lar arası bağlantı; sürücüyle AYNI sürüm", "NVIDIA deposu", "nvswitch"),
        ("nvlsm", "NVLink Subnet Manager (B300)", "NVIDIA deposu", "b300"),
        ("infiniband-diags", "NVLink/IB araçları (B300)", "BaseOS / AppStream", "b300"),
        ("libibumad", "Fabric Manager'ın IB erişimi (B300)", "BaseOS / AppStream", "b300"),
        ("libnvidia-nscq", "NVSwitch izleme kitaplığı", "NVIDIA deposu", ""),
        ("libnvsdm", "NVSwitch izleme kitaplığı", "NVIDIA deposu", ""),
    ]),
]
SMI = "nvidia-smi --query-gpu=%s --format=csv,noheader 2>/dev/null"
LSBLK = "NAME,KNAME,SIZE,TYPE,FSTYPE,%s,MODEL"
# Düz `echo ad=$(okuma)` satırları: kilit okuma sayar, onay sormaz (gpu-hazir.py ile aynı kural). Çift süslü parantez yazılmaz (Jinja).
UZAK = (
    'echo model=$(cat /sys/class/dmi/id/product_name 2>/dev/null); '
    'echo os=$(grep "^PRETTY_NAME=" /etc/os-release | cut -d= -f2); '
    # IP: varsayılan yoldaki adres (yalnız yönlendirme tablosu okunur, paket gitmez). `hostname -I`'nin ilki 169.254.x (link-local) idi (saha 2026-12-25)
    'echo cekirdek=$(uname -r); echo ip=$(hostname -I); echo ipyol=$(ip -4 route get 192.0.2.1 2>/dev/null | grep -o "src [0-9.]*"); echo acilis=$(uptime -s); echo cpu=$(nproc); echo ram=$(grep MemTotal /proc/meminfo); '
    'echo cpu_ad=$(grep -m1 "model name" /proc/cpuinfo | cut -d: -f2); '
    'echo lsblk=$(lsblk -J -e 7,11 -o ' + LSBLK % "MOUNTPOINTS" + ' 2>/dev/null | tr -d "\\n"); '
    'echo lsblk8=$(lsblk -J -e 7,11 -o ' + LSBLK % "MOUNTPOINT" + ' 2>/dev/null | tr -d "\\n"); '
    'echo md=$(mdadm --detail /dev/md[0-9]* 2>/dev/null | tr "\\n" ";"); '
    'echo mdconf=$(grep "^ARRAY" /etc/mdadm.conf 2>/dev/null | tr "\\n" ";"); '
    'echo mdmon=$(systemctl is-active mdmonitor); '
    'echo fstab=$(grep -v "^#" /etc/fstab | tr "\\n" ";"); '
    'echo paket=$(rpm -qa --qf "%{NAME}=%{VERSION}-%{RELEASE} " ' + " ".join('"%s*"' % p[0] for _, g in PAKET for p in g) + '); '
    'echo pci=$(lspci -d 10de: 2>/dev/null | grep -cE "3D|VGA"); '
    'echo gpu=$(' + SMI % "name,memory.total" + ' | tr "\\n" ";"); '
    'echo pm=$(' + SMI % "persistence_mode" + ' | tr "\\n" ";"); '
    'echo surucu=$(head -1 /proc/driver/nvidia/version 2>/dev/null); '
    'echo lisans=$(modinfo -F license nvidia 2>/dev/null | head -1); '
    'echo fabric=$(nvidia-smi -q -i 0 2>/dev/null | grep -i -A2 "fabric" | tr "\\n" ";"); '
    'echo fm=$(systemctl is-active nvidia-fabricmanager)/$(systemctl is-enabled nvidia-fabricmanager 2>/dev/null); '
    'echo pd=$(systemctl is-active nvidia-persistenced)/$(systemctl is-enabled nvidia-persistenced 2>/dev/null); '
    'echo rke2=$(systemctl is-active rke2-agent)/$(systemctl is-active rke2-server); '
    'echo saat=$(chronyc tracking 2>/dev/null | grep "Leap status"); '
    'echo ipa=$(ls /etc/ipa/default.conf 2>/dev/null); '
    'echo kok=$(ls /etc/pki/ca-trust/source/anchors 2>/dev/null | wc -l); '
    'echo fmister=$(rpm -q --requires nvidia-fabricmanager 2>/dev/null | grep -iE "nvlsm|infiniband|ibumad" | tr "\\n" ";"); '
    'echo sep=$(rpm -qa 2>/dev/null | grep -iE "^(sdcss|symantec)" | sort | head -1); '
    'echo sep_surec=$(pgrep -c -f "[/]opt/Symantec|[/]usr/lib/symantec" 2>/dev/null); '
    'echo xdr=$(systemctl is-active traps_pmd 2>/dev/null); '
    'echo twistlock=$(pgrep -c -x defender 2>/dev/null); true'
)


def komut(grup, ini):
    return "ansible %s -i %s -b -m shell -f 20 -T 20 -t isler/cikti/filo/belge -a %s" % (shlex.quote(grup), shlex.quote(ini), shlex.quote(UZAK))


# ------------------------------------------------------------------------------------------------------------------ okuma
def oku_dizin(dizin):
    out = {}
    for ad in sorted(os.listdir(dizin)):
        yol = os.path.join(dizin, ad)
        if not os.path.isfile(yol):
            continue
        try:
            with open(yol, encoding="utf-8") as f:
                js = json.load(f)
        except (ValueError, OSError):
            out[ad] = {"_hata": "çıktı okunamadı"}
            continue
        if js.get("unreachable"):
            out[ad] = {"_hata": "erişilemedi"}
        elif "cekirdek=" not in (js.get("stdout") or ""):
            out[ad] = {"_hata": "ölçülemedi: rc=%s %s" % (js.get("rc"), (js.get("msg") or js.get("stderr") or "")[:60])}
        else:
            out[ad] = duzelt(dict(s.split("=", 1) for s in js["stdout"].splitlines() if "=" in s))
    return out


def baglama(d):
    ham = d.get("mountpoints") or [d.get("mountpoint")]
    return sorted({m for m in ham if m and "/kubelet/" not in m and "/containerd/" not in m}, key=len)


def duzelt(h):
    g = lambda k: (h.get(k) or "").strip()  # noqa: E731
    d = {k: g(k) for k in ("model", "cekirdek", "cpu", "lisans", "fm", "pd", "ipa", "mdconf", "mdmon", "fstab", "acilis", "kok", "sep", "sep_surec", "xdr", "twistlock")}
    d["os"] = g("os").strip('"')
    d["ip"] = g("ipyol").replace("src", "").strip() or next((x for x in g("ip").split() if not x.startswith(("169.254.", "127."))), "")
    d["fmister"] = sorted({x.split()[0] for x in g("fmister").split(";") if x.strip()})
    d["cpu_ad"] = " ".join(g("cpu_ad").split())
    m = re.search(r"(\d+)\s*kB", g("ram"))
    d["ram"] = "%d GiB" % round(int(m.group(1)) / 1048576.0) if m else ""
    d["diskler"] = []
    for k in ("lsblk", "lsblk8"):
        try:
            d["diskler"] = json.loads(g(k)).get("blockdevices") or []
            break
        except (ValueError, AttributeError):
            continue
    d["md"] = md_oku(g("md"))
    paket = {}
    for p in g("paket").split():
        ad, _, sur = p.partition("=")
        paket.setdefault(ad, []).append(sur)
    d["paket"] = paket
    d["pci"] = int(g("pci")) if g("pci").isdigit() else 0
    d["gpu"] = [x.strip() for x in g("gpu").split(";") if x.strip() and "," in x]
    pm = [x.strip() for x in g("pm").split(";") if x.strip()]
    d["pm"] = bool(pm) and all(x == "Enabled" for x in pm)
    m = re.search(r"Kernel Module.*?\s(\d+\.[\d.]+)\s", g("surucu") + " ")
    d["surucu"] = m.group(1) if m else ""
    d["fabric"] = "; ".join(" ".join(x.split()) for x in g("fabric").split(";") if ":" in x)
    d["rke2"] = "active" in g("rke2").split("/")
    d["saat"] = g("saat").split(":")[-1].strip()
    return d


def md_oku(ham):
    """mdadm --detail (satırlar ';' ile) → [{ad, seviye, boyut, uye, yedek, durum, layout, chunk, diskler:[(sıra, durum, aygıt)]}]."""
    out = []
    for s in ham.split(";"):
        s = " ".join(s.split())
        m = re.match(r"(/dev/md\S+):$", s)
        if m:
            out.append({"ad": m.group(1)[5:], "diskler": []})
            continue
        if not out:
            continue
        m = re.match(r"(Raid Level|Array Size|Raid Devices|Spare Devices|Failed Devices|State|Layout|Chunk Size|Resync Status|Rebuild Status) : (.*)$", s)
        if m:
            out[-1][m.group(1)] = m.group(2)
            continue
        m = re.match(r"\d+ \d+ \d+ (\d+|-) (.*?) (/dev/\S+)$", s)
        if m:
            out[-1]["diskler"].append((m.group(1), m.group(2), m.group(3)[5:]))
    return out


# -------------------------------------------------------------------------------------------------------------- disk çizimi
def yuru(d, ata=()):
    yield d, ata
    for c in d.get("children") or []:
        for x in yuru(c, ata + (d,)):
            yield x


def alt_md(disk):
    return next((x for x, _ in yuru(disk) if str(x.get("type", "")).startswith("raid")), None)


def temiz(s):
    return " ".join(str(s or "").replace("|", "/").split())


def bolum_etiketi(x):
    b = baglama(x)
    return "%s // %s%s" % (b[0] if b else temiz(x["name"]), x.get("size") or "?", (" " + x["fstype"]) if x.get("fstype") and b else "")


def ayna_ciftleri(md):
    """near=2 ve çift üye → komşu RaidDevice'lar birbirinin kopyası (man md, RAID10 near). Emin olunmayan düzende çizilmez."""
    uye = sorted(((int(s), a) for s, _, a in md["diskler"] if s.isdigit()), key=lambda x: x[0])
    if md.get("Raid Level") != "raid10" or "near=2" not in md.get("Layout", "") or len(uye) % 2 or not uye or len(uye) != uye[-1][0] + 1:
        return []
    return [(uye[i][1], uye[i + 1][1]) for i in range(0, len(uye), 2)]


def yedekler(md):
    return [a for _, durum, a in md["diskler"] if durum.strip().startswith("spare") and "rebuilding" not in durum]


def disk_sekilleri(d):
    """→ [(alt başlık, şekil satırları)]: RAID'siz her dolu disk ayrı; RAID dizisi bir şekil; boş diskler tek satır."""
    out, bos, dizi = [], [], {}
    for disk in d["diskler"]:
        if disk.get("type") != "disk":
            continue
        md = alt_md(disk)
        if md:
            dizi.setdefault(md["name"], (md, []))[1].append(disk)
            continue
        if not disk.get("children") and not baglama(disk) and not disk.get("fstype"):
            bos.append(disk)
            continue
        kok = any("/" in baglama(x) or "/boot" in baglama(x) for x, _ in yuru(disk))
        s = ["Disk: [gri] %s // %s" % (temiz(disk["name"]), " · ".join(x for x in (disk.get("size"), temiz(disk.get("model"))) if x))]
        bol = disk.get("children") or []
        if bol:
            s.append("Bölümler: " + " | ".join(bolum_etiketi(x) for x in bol))
        lv = sorted((x for b in bol + [disk] for x in b.get("children") or [] if x.get("type") == "lvm"),
                    key=lambda x: (baglama(x) or ["~"])[0])  # lsblk sırası sunucudan sunucuya değişir → aynı düzen "farklı" görünüyordu
        if lv:
            s.append("LVM: " + " | ".join("[tamam] " + bolum_etiketi(x) for x in lv[:8]))
        out.append(("İşletim sistemi diski" if kok else "Veri diski", s))
    for ad, (md, uyeler) in sorted(dizi.items()):
        ayr = next((m for m in d["md"] if m["ad"] == ad), None)
        yed = yedekler(ayr) if ayr else []
        boy = {x["name"]: x.get("size") or "?" for x in uyeler}
        s = []
        cift = ayna_ciftleri(ayr) if ayr else []
        asil = [x["name"] for x in uyeler if x["name"] not in yed]
        if cift and all(a in boy and b in boy for a, b in cift):
            s.append("Ayna çiftleri: " + " | ".join("%s // = %s // %s" % (a, b, boy[a]) for a, b in cift))
        else:
            for i in range(0, len(asil), 8):
                s.append("%s: " % ("Diskler" if not i else "Diskler (devam)") + " | ".join("%s // %s" % (a, boy[a]) for a in asil[i:i + 8]))
        if yed:
            s[0] += "".join(" | [bekliyor] %s // yedek" % a for a in yed)
        s.append("RAID: [vurgu] %s // %s · %s · %d disk%s" % (ad, (md.get("type") or "").upper(), md.get("size") or "?", len(asil),
                                                           " + %d yedek" % len(yed) if yed else ""))
        ust = [x for x, _ in yuru(md)][1:]
        for x in ust:
            if x.get("type") == "lvm":
                s.append("LVM: [vurgu] %s // %s" % (temiz(x["name"]), x.get("size") or "?"))
        nokta = [(x, baglama(x)[0]) for x in [md] + ust if baglama(x)]
        s.append("Bağlama: " + (" | ".join("[tamam] %s // %s" % (b, x.get("fstype") or "?") for x, b in nokta) if nokta else "[sorun] bağlı değil"))
        out.append(("Model diski — yazılım RAID'i (%s)" % ad if any(b == "/models" for _, b in nokta) else "Yazılım RAID'i (%s)" % ad, s))
    if bos:
        out.append(("Boş diskler", ["Boş: " + " | ".join("[gri] %s // %s" % (temiz(x["name"]), x.get("size") or "?") for x in bos[:12])]))
    return out


def duzen_imzasi(d):
    """Aynı düzendeki sunucular tek çizimde: disk adları değil, yapı karşılaştırılır (NVMe sırası sunucudan sunucuya değişir)."""
    adlar = {x["name"] for disk in d["diskler"] for x, _ in yuru(disk) if x.get("type") in ("disk", "part")}
    metin = json.dumps(disk_sekilleri(d), ensure_ascii=False)
    for a in sorted(adlar, key=len, reverse=True):
        metin = metin.replace(a, "#")
    return metin


# ---------------------------------------------------------------------------------------------------------------- durum
def b300(d):
    return any(re.search(r"\bB[23]00\b", g) for g in d["gpu"])  # sürücü yoksa bilinmez → NVLSM satırı "—" kalır


def nvswitch(d):
    if d["gpu"]:  # 8 PCIe kartlı sunucuda NVSwitch yok
        return len(d["gpu"]) >= 8 and any(re.search(r"\b[AHB][1238]00\b", g) for g in d["gpu"])
    return d["pci"] >= 8


def gerekli(tur, d):
    return {"gpu": d["pci"] > 0, "pdyok": d["pci"] > 0 and not d["pd"].startswith("active"), "raid": bool(d["md"]) or d["pci"] > 0, "nvswitch": nvswitch(d), "b300": b300(d), "hep": True}.get(tur, False)


def denetimler(d):
    """→ [(ad, "TAMAM" | "EKSİK — …" | "BAK — …" | "—")]; ölçülene göre, elle yazılmaz."""
    out = []

    def ekle(ad, kosul, eksik, uygula=True, bak=False):
        out.append((ad, "—" if not uygula else "TAMAM" if kosul else ("BAK — " if bak else "EKSİK — ") + eksik))
    eksik = [p for _, g in PAKET for p, _, _, t in g if t and gerekli(t, d) and p != "kernel-devel" and not paket_bul(d, p)]
    ekle("Zorunlu paketler", not eksik, ", ".join(eksik))
    ekle("kernel-devel = çalışan çekirdek", cekirdek_uyar(d), d["cekirdek"], d["pci"] > 0)
    sorun = [m for m in d["md"] if not re.match(r"(clean|active)\b", m.get("State", "")) or "degraded" in m.get("State", "")]
    senk = [m for m in d["md"] if re.search(r"resync|recover", m.get("State", ""))]
    ekle("RAID sağlıklı", not sorun and not senk, "; ".join("%s %s %s" % (m["ad"], m.get("State", "?"), m.get("Resync Status", "")) for m in sorun or senk).strip(),
         bool(d["md"]), bak=not sorun)
    ekle("RAID kaydı `/etc/mdadm.conf`", bool(d["mdconf"]), "ARRAY satırı yok", bool(d["md"]), bak=True)
    ekle("RAID izleme (mdmonitor)", d.get("mdmon") == "active", "servis %s — düşen disk haber verilmez" % (d.get("mdmon") or "ölçülmedi"), bool(d["md"]))
    bagli = {b for disk in d["diskler"] for x, _ in yuru(disk) for b in baglama(x)}
    fst = {s.split()[1] for s in d["fstab"].split(";") if len(s.split()) > 2}
    ekle("`/models` bağlı ve fstab'da", "/models" in bagli and "/models" in fst, "bağlı değil" if "/models" not in bagli else "fstab satırı yok", d["pci"] > 0)
    ekle("NVIDIA sürücüsü (açık modül)", bool(d["surucu"]) and d["lisans"] == "Dual MIT/GPL",
         "kapalı modül" if d["surucu"] and d["lisans"] else "yüklü değil" if not d["surucu"] else "lisans okunamadı", d["pci"] > 0)
    ekle("GPU sayısı (PCI = nvidia-smi)", len(d["gpu"]) == d["pci"], "%d / %d" % (len(d["gpu"]), d["pci"]), d["pci"] > 0)
    ekle("Persistence kalıcı", d["pm"] and d["pd"] == "active/enabled", "kip %s, servis %s" % ("açık" if d["pm"] else "kapalı", d["pd"].strip("/") or "yok"), d["pci"] > 0)
    fm = d["paket"].get("nvidia-fabricmanager", [""])[0].split("-")[0]
    ekle("Fabric Manager çalışıyor, sürüm aynı", d["fm"] == "active/enabled" and (not d["surucu"] or fm == d["surucu"]),
         "servis %s, sürüm %s" % (d["fm"].strip("/") or "yok", fm or "yok"), nvswitch(d))
    ekle("NVLink bağlantısı", bool(re.search(r"State\s*:\s*Completed", d["fabric"], re.I)) and bool(re.search(r"Status\s*:\s*Success", d["fabric"], re.I)),
         d["fabric"] or "okunamadı", nvswitch(d))
    ekle("Saat eşitlemesi", d["saat"] == "Normal", d["saat"] or "chrony yanıt vermiyor")
    ekle("IPA kaydı", bool(d["ipa"]), "kayıt dosyası yok")
    ekle("Kurum kök sertifikası", d["kok"] not in ("", "0"), "güven deposuna eklenmiş dosya yok", bak=True)
    sep, xdr = bool(d["sep"]), d["xdr"] == "active"
    ekle("Güvenlik ajanı (SEP / XDR)", sep != xdr and not (sep and d["sep_surec"] in ("", "0")),
         "ikisi birlikte; üretici desteklemiyor" if sep and xdr else "SEP kurulu, süreci yok" if sep else "ikisi de kurulu değil", bak=True)
    ekle("RKE2 çalışıyor", d["rke2"], "servis çalışmıyor", bak=True)
    return out


def cekirdek_uyar(d):
    return re.sub(r"\.[^.]+$", "", d["cekirdek"]) in d["paket"].get("kernel-devel", [])  # rpm sürümünde mimari yok


def paket_bul(d, ad):
    """Kurulu paket: tam ad ya da sürümlü ad (libnvidia-nscq-580 gibi)."""
    for k in sorted(d["paket"]):
        if k == ad or re.match(re.escape(ad) + r"-\d", k):
            return ", ".join(sorted(set(d["paket"][k])))
    return ""


# -------------------------------------------------------------------------------------------------------------- Markdown
def tablo(baslik, satirlar):
    out = ["| " + " | ".join(baslik) + " |", "|" + "---|" * len(baslik)]
    return out + ["| " + " | ".join((str(h) or "ölçülmedi").replace("|", "/") for h in s) + " |" for s in satirlar] + [""]


def sekil(tur, satirlar):
    return ["```sekil " + tur] + satirlar + ["```", ""]


def belge(veri, baslik, ek, haric=None):
    haric = haric or {}
    veri = {h: d for h, d in veri.items() if h not in haric}
    iyi = {h: d for h, d in veri.items() if "_hata" not in d}
    out = ["# " + baslik, "%s · %d sunucu%s · değerler sunuculardan okundu (kurulum-belgesi.py)" % (
        time.strftime("%Y-%m-%d %H:%M"), len(veri), " + %d kapsam dışı" % len(haric) if haric else ""), ""]
    den = {h: denetimler(d) for h, d in iyi.items()}
    # 1 özet
    out += ["## 1. Özet", ""]
    for h in veri:
        if h not in iyi:
            out.append("> [sorun] **%s** — %s; bu belgede ölçümü yok" % (h, veri[h]["_hata"]))
            continue
        e = [a for a, s in den[h] if s.startswith("EKSİK")]
        b = [a for a, s in den[h] if s.startswith("BAK")]
        top = sum(1 for _, s in den[h] if s != "—")
        out.append("> [%s] **%s** — %d / %d denetim tamam%s%s" % ("sorun" if e else "not" if b else "tamam", h, top - len(e) - len(b), top,
                   " · eksik: " + ", ".join(e) if e else "", " · bakılacak: " + ", ".join(b) if b else ""))
    out += ["> [not] **%s** — kapsam dışı: %s" % x for x in sorted(haric.items())]
    if not iyi:
        return "\n".join(out + [""] + ek_oku(ek)) + "\n"
    # 2 sunucular
    out += ["", "## 2. Sunucular", ""]
    out += tablo(["Sunucu", "IP", "Donanım", "İşletim sistemi", "Çekirdek"], [(h, d["ip"], d["model"], d["os"], d["cekirdek"]) for h, d in iyi.items()])
    out += tablo(["Sunucu", "İşlemci", "Bellek", "GPU", "NVIDIA sürücüsü"], [
        (h, "%s (%s iş parçacığı)" % (d["cpu_ad"] or "?", d["cpu"]), d["ram"], "%d × %s" % (len(d["gpu"]), d["gpu"][0].replace(",", " ·")) if d["gpu"] else
         ("%d aygıt, sürücü yok" % d["pci"] if d["pci"] else "yok"), d["surucu"] or "yok") for h, d in iyi.items()])
    out += ["### Güvenlik ajanları", ""] + tablo(["Sunucu", "SEP", "XDR", "Twistlock"], [
        (h, d["sep"] or "kurulu değil", "çalışıyor" if d["xdr"] == "active" else "çalışmıyor / kurulu değil",
         "çalışıyor" if d["twistlock"] not in ("", "0") else "yok") for h, d in iyi.items()])
    # 3 disk + RAID
    out += ["## 3. Disk yapısı ve RAID", ""]
    grup = {}
    for h, d in iyi.items():
        grup.setdefault(duzen_imzasi(d), []).append(h)
    if len(grup) > 1:
        out += ["> [not] Disk düzeni sunucular arasında aynı değil: %d farklı düzen var." % len(grup), ""]
    for sunucular in grup.values():
        d = iyi[sunucular[0]]
        out += ["### " + ", ".join(sunucular), ""]
        if len(sunucular) > 1:
            out += ["Yapı aynı; disk adları %s üzerinden yazıldı, diğerlerinde sıra değişebilir." % sunucular[0], ""]
        if not d["diskler"]:
            out += ["Disk bilgisi ölçülmedi.", ""]
        for ad, s in disk_sekilleri(d):
            out += ["#### " + ad, ""] + sekil("katman", s)
    if any("BOSS" in (x.get("model") or "") for d in iyi.values() for x in d["diskler"]):
        out += ["> [not] BOSS kartı iki M.2 diski donanımda birleştirip tek disk gösterir; RAID seviyesi buradan okunamaz, iDRAC › Storage'dan bakılır.", ""]
    md = [(h, m["ad"], m.get("Raid Level", "").upper(), "%s asıl + %s yedek" % (m.get("Raid Devices", "?"), m.get("Spare Devices", "0")),
           re.sub(r"^\d+ \(([\d.]+ \w+).*", r"\1", m.get("Array Size", "")), "%s · %s" % (m.get("Layout", "—"), m.get("Chunk Size", "—")),
           ("TAMAM — " if re.match(r"(clean|active)\s*$", m.get("State", "")) else "BAK — ") + (m.get("State") or "?")) for h, d in iyi.items() for m in d["md"]]
    if md:
        out += ["### RAID ayrıntısı", ""] + tablo(["Sunucu", "Dizi", "Seviye", "Disk", "Boyut", "Yerleşim · parça", "Durum"], md)
        if any(m[2] == "RAID10" for m in md):
            out += ["RAID10'da her veri iki diske yazılır: kapasite toplamın yarısıdır, bir disk bozulunca veri kaybolmaz. "
                    "Aynı ayna çiftinin iki diski birden bozulursa dizi gider.", ""]
    else:
        out += ["Yazılım RAID'i bulunmadı (`mdadm --detail` boş).", ""]
    # 4 paketler
    out += ["## 4. Kurulacak paketler", ""]
    if not any(d["pci"] or d["md"] for d in iyi.values()):
        out += ["GPU ve yazılım RAID'i yok; bu belgede izlenen ek paket bulunmuyor.", ""]
    kur = []
    for ad, g in PAKET:
        satir = []
        if not any(t and gerekli(t, d) for _, _, _, t in g for d in iyi.values()):
            continue
        for p, neden, depo, tur in g:
            ger = [h for h, d in iyi.items() if tur and gerekli(tur, d)]
            var = {h: paket_bul(d, p) for h, d in iyi.items()}
            if not ger and not any(var.values()):
                continue
            yok = [h for h in ger if not var[h] or (p == "kernel-devel" and not cekirdek_uyar(iyi[h]))]
            surumler = sorted({v for v in var.values() if v})
            durum = "EKSİK — " + ", ".join(yok) if yok else "TAMAM" if ger else "isteğe bağlı"
            satir.append(("**%s**" % p, neden, depo, "; ".join(surumler) or "kurulu değil", durum))
            if ger and depo != "NVIDIA deposu":
                kur.append(p + ("-$(uname -r)" if p == "kernel-devel" else ""))
        if satir:
            out += ["### " + ad, ""] + tablo(["Paket", "Ne için", "Depo", "Kurulu sürüm", "Durum"], satir)
    if kur:
        out += ["RHEL depolarından tek komut:", "", "```bash", "dnf install -y " + " ".join(kur), "```", ""]
    if any(nvswitch(d) for d in iyi.values()):
        sur = sorted({d["surucu"] for d in iyi.values() if d["surucu"]})
        out += ["### NVIDIA kurulum sırası", ""]
        out += sekil("akis", ["1 Paketler // kernel-devel dahil | 2 /models // RAID10 + xfs | 3 Sürücü // .run, açık modül | 4 Fabric Manager // aynı sürüm | "
                              "5 NVLSM + IB // yalnız B300 | 6 Persistence // aynı sürüm rpm | 7 Servisler // enable --now | 8 Reboot | 9 Doğrulama // GPU, fabric"])
        if len(sur) == 1:
            out += ["```bash", "sh /models/nvidia/NVIDIA-Linux-x86_64-%s.run --kernel-module-type=open --no-install-compat32-libs --silent" % sur[0],
                    "dnf install -y /models/nvidia/nvidia-fabricmanager-%s-1.x86_64.rpm" % sur[0]]
            if any(b300(d) for d in iyi.values()):
                out += ["dnf install -y nvlsm infiniband-diags libibumad", "modprobe ib_umad && echo ib_umad > /etc/modules-load.d/ib_umad.conf"]
            out += [pd_komut(sur[0])]
            out += ["systemctl enable --now nvidia-persistenced nvidia-fabricmanager", "```", ""]
        elif sur:
            out += ["> [sorun] Sürücü sürümü sunucular arasında farklı: %s" % ", ".join(sur), ""]
        out += ["NVIDIA deposundan gelen paketler için depo Satellite'ta açık olmalı: `subscription-manager repos --list | grep -i nvidia`.", ""]
        ister = sorted({x for d in iyi.values() for x in d["fmister"]})
        out += ["Fabric Manager paketinin kendi istedikleri (`rpm -q --requires`): %s." % (
            ", ".join(ister) + " — dnf bunları birlikte kurar" if ister else "NVLSM ve IB paketleri listede yok — ayrıca kurulur"), ""] if any(
            d["paket"].get("nvidia-fabricmanager") for d in iyi.values()) else []
        out += ["`nvidia-smi -pm 1` yeniden başlatınca kaybolur; kalıcı olan `nvidia-persistenced` servisidir.", ""]
    # 5 durum
    out += ["## 5. Durum", ""]
    adlar = [a for a, _ in next(iter(den.values()))]
    hepsi = list(iyi)
    for i in range(0, len(hepsi), 4):
        dil = hepsi[i:i + 4]
        out += tablo(["Denetim"] + dil, [[a] + [dict(den[h])[a] for h in dil] for a in adlar if any(dict(den[h])[a] != "—" for h in dil)])
        out[-1:] = ["| Son açılış | " + " | ".join(iyi[h]["acilis"] or "ölçülmedi" for h in dil) + " |", ""]
    out += kapatma(iyi)
    return "\n".join(out + ek_oku(ek)) + "\n"


def pd_komut(surum):
    """Persistence paketi, sürücüyle aynı sürüm (saha 2026-12-25; rhel-gpu-surucu/run-kurulum.md adım 6)."""
    return "dnf install -y " + " ".join("/models/nvidia/%s-%s-1.el9.x86_64.rpm" % (p, surum) for p in ("libnvidia-cfg", "nvidia-persistenced"))


def kapatma(iyi):
    """Ölçülen eksiğin komutu — yalnız gerçekten eksik olan sunucular için (değişiklik: onayla, önce tek sunucu)."""
    pd = [h for h, d in iyi.items() if d["pci"] and d["surucu"] and d["pd"] != "active/enabled"]
    md = [h for h, d in iyi.items() if d["md"] and (not d["mdconf"] or d.get("mdmon") != "active")]
    if not pd and not md:
        return []
    out = ["### Eksikleri kapatma", "", "Değişikliktir: onayla, önce tek sunucuda uygulanır.", ""]
    if pd:
        rpm = [pd_komut(s) for s in sorted({iyi[h]["surucu"] for h in pd if not paket_bul(iyi[h], "nvidia-persistenced")})]
        out += ["**Persistence kalıcı olsun** — %s" % ", ".join(pd), "", "```bash"] + rpm + [
            "systemctl enable --now nvidia-persistenced", "```", ""]
    if md:
        out += ["**RAID kaydı** — %s" % ", ".join(md), "", "```bash", "grep -q '^ARRAY' /etc/mdadm.conf 2>/dev/null || mdadm --detail --scan >> /etc/mdadm.conf",
                "systemctl enable --now mdmonitor", "```", "", "Playbook'u: `rhel-depolama/sablon/mdadm-kayit.yaml`. Kayıt dosyası yoksa disk izleme servisi hiç başlamaz.",
                "Çalışan diziye dokunmaz, reboot ve `dracut` gerekmez: `/models` kök disk değil, dizi açılışta diskteki bilgiden toplanır.", ""]
    return out


def ek_oku(yol):
    """Elle yazılan bölümler. Başlıklar 6'dan numaralanır; `# Başlık` da bölüm sayılır (saha 2026-12-25: ortada kocaman, numarasız basıldı)."""
    if not yol:
        return []
    with open(yol, encoding="utf-8") as f:
        satirlar = f.read().rstrip().splitlines()
    out, n, blok = [], 6, False
    for s in satirlar:
        if s.startswith("```"):
            blok = not blok
        m = None if blok else re.match(r"##?\s+(?:\d+\.\s*)?(.+)$", s)
        if m:
            s, n = "## %d. %s" % (n, m.group(1)), n + 1
        out.append(s)
    metin = "\n".join(satirlar)
    if re.search(r"nvidia-smi -pm 1", metin) and "persistenced" not in metin:
        print("UYARI: ek dosyada `nvidia-smi -pm 1` kalıcıymış gibi duruyor — yeniden başlatınca kaybolur; kalıcısı nvidia-persistenced", file=sys.stderr)
    return out + [""]


def main(a):
    if len(a) == 3 and a[0] == "komut":
        print(komut(a[1], a[2]))
        print("sonra: python3 %s md isler/cikti/filo/belge --baslik \"<başlık>\" --ek <ek.md> > isler/cikti/rapor/<ad>.md" % os.path.abspath(__file__))
        return 0
    if len(a) >= 2 and a[0] == "md" and len(a) % 2 == 0:
        cift = list(zip(a[2::2], a[3::2]))
        haric = dict((v.split("=", 1) + ["neden yazılmadı"])[:2] for k, v in cift if k == "--haric")
        sec = {k: v for k, v in cift if k != "--haric"}
        ek = sec.get("--ek")
        if set(sec) <= {"--baslik", "--ek"}:
            if not os.path.isdir(a[1]):
                print("dizin yok: %s — önce: kurulum-belgesi.py komut … ile basılan ansible komutunu çalıştır" % a[1], file=sys.stderr)
                return 2
            if ek and not os.path.isfile(ek):
                print("ek dosya yok: %s" % ek, file=sys.stderr)
                return 2
            veri = oku_dizin(a[1])
            if not veri:
                print("dizinde sonuç yok: %s" % a[1], file=sys.stderr)
                return 2
            sys.stdout.write(belge(veri, sec.get("--baslik", "Sunucu Kurulum Belgesi"), ek, haric))
            return 0
    print("kullanım: kurulum-belgesi.py komut <grup|a,b,> <hosts.ini> | kurulum-belgesi.py md <ansible -t dizini> [--baslik <başlık>] [--ek <ek.md>] [--haric \"<sunucu>=<neden>\"]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
