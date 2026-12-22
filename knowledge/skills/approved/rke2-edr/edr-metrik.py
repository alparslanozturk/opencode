#!/usr/bin/env python3
# edr-metrik.py — güvenlik ajanlarının (SEP / XDR / Twistlock) etkisini ZAMANLA ölçmek için Node Exporter textfile metrikleri
# (Alp 2026-12-22: "node exporter yükledik, RAM CPU izliyoruz ama ispat edemiyoruz"). Node Exporter PSI'yi zaten toplar
# (node_pressure_*); bu betik eksik yarıyı ekler: ajan süreçlerinin CPU'su, SEP slice'ının kısılması/bellek olayları, Auto-Protect
# açık mı, D durumundaki görevler ve kaçının fanotify/fsnotify'da beklediği. Donma anında hepsi aynı grafikte → ilişki görülür.
#
#   python3 edr-metrik.py                  # metrikleri ekrana basar (okuma; dosya yazmaz)
#   python3 edr-metrik.py --yaz <dizin>    # <dizin>/edr.prom'a atomik yazar (node_exporter --collector.textfile.directory)
# Yalnız /proc ve /sys/fs/cgroup okur; komut çalıştırmaz, ağ yok. Python 3.6 uyumlu (RHEL 8 platform-python).
# Kurulum (timer) değişikliktir → sablon/edr-metrik.yaml (kullanıcı onayıyla, önce tek node). PromQL örnekleri: kanit.md §6.
import os
import re
import sys
import tempfile
import time

SAHIP = [  # süreç adı (comm) → sahip; rke2-edr §0 (SEP daemon'ları status.sh, XDR traps_pmd/pmd, Twistlock defender)
    (re.compile(r"^(sis|caf|sdcss|rtvscand|symcfgd)"), "SEP"),
    (re.compile(r"^(pmd|traps|dypd|analyzerd|lted|cytool)"), "XDR"),
    (re.compile(r"^(defender|fsmon)"), "Twistlock"),
]
SLICE = ["sdcss.slice", "sdcss-amd.slice"]
CG = os.environ.get("EDR_CG", "/sys/fs/cgroup")  # test: sahte cgroup ağacı
SISAP = os.environ.get("EDR_SISAP", "/proc/sisap/status")


def oku(yol, varsayilan=""):
    try:
        with open(yol) as f:
            return f.read()
    except (OSError, IOError):
        return varsayilan


def kv(metin):
    d = {}
    for s in metin.splitlines():
        p = s.split()
        if len(p) == 2 and re.match(r"^-?\d+$", p[1]):
            d[p[0]] = int(p[1])
    return d


def surecler():
    """→ (sahip → [cpu saniye toplamı, süreç sayısı], D durumu sayısı, fsnotify'da bekleyen D sayısı)."""
    tick = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
    sahip = {}
    d_say = d_fs = 0
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        stat = oku("/proc/%s/stat" % pid)
        m = re.match(r"^\d+ \((.*)\) (\S) (.*)$", stat, re.S)
        if not m:
            continue
        comm, durum, geri = m.group(1), m.group(2), m.group(3).split()
        if durum == "D":
            d_say += 1
            wchan = oku("/proc/%s/wchan" % pid)
            if re.search(r"fanotify|fsnotify", wchan):
                d_fs += 1
        for desen, ad in SAHIP:
            if desen.search(comm):
                try:
                    cpu = (int(geri[10]) + int(geri[11])) / float(tick)  # utime + stime (stat alan 14, 15)
                except (IndexError, ValueError):
                    cpu = 0.0
                t = sahip.setdefault(ad, [0.0, 0])
                t[0] += cpu
                t[1] += 1
                break
    return sahip, d_say, d_fs


def metrikler():
    out = []

    def m(ad, deger, etiket="", yardim=None, tur="gauge"):
        if yardim:
            out.append("# HELP %s %s" % (ad, yardim))
            out.append("# TYPE %s %s" % (ad, tur))
        out.append("%s%s %s" % (ad, "{%s}" % etiket if etiket else "", deger))

    sahip, d_say, d_fs = surecler()
    ilk = True
    for ad in ("SEP", "XDR", "Twistlock"):
        cpu, n = sahip.get(ad, [0.0, 0])
        m("edr_ajan_cpu_saniye_toplam", "%.2f" % cpu, 'sahip="%s"' % ad,
          "Ajan süreçlerinin toplam CPU saniyesi (utime+stime; rate() ile çekirdek kullanımı)" if ilk else None, "counter")
        ilk = False
    ilk = True
    for ad in ("SEP", "XDR", "Twistlock"):
        m("edr_ajan_surec", sahip.get(ad, [0.0, 0])[1], 'sahip="%s"' % ad, "Ajanın çalışan süreç sayısı (0 = çalışmıyor)" if ilk else None)
        ilk = False
    m("edr_d_durumu_gorev", d_say, "", "D (kesintisiz bekleme) durumundaki görev sayısı")
    m("edr_d_durumu_fsnotify", d_fs, "", "D durumunda fanotify/fsnotify'da bekleyen görev (güvenlik ajanı yanıtı bekleniyor)")
    ap = oku(SISAP)
    mm = re.search(r"mode=(\w+)", ap)
    m("edr_sep_autoprotect_acik", -1 if not ap else (1 if mm and mm.group(1).upper() == "ENA" else 0), "",
      "SEP Auto-Protect: 1 açık, 0 kapalı, -1 /proc/sisap/status yok (KB 385089)")
    wd = oku("/proc/sys/fs/fanotify/watchdog_timeout").strip()
    m("edr_fanotify_watchdog_sn", wd if re.match(r"^\d+$", wd) else -1, "",
      "fs.fanotify.watchdog_timeout (0 kapalı, -1 çekirdekte yok)")
    ilk = True
    for sl in SLICE:
        yol = os.path.join(CG, sl)
        if not os.path.isdir(yol):
            continue
        cpu = kv(oku(os.path.join(yol, "cpu.stat")))
        mem = kv(oku(os.path.join(yol, "memory.events")))
        e = 'slice="%s"' % sl
        y = ilk
        m("edr_slice_cpu_kisilma_toplam", cpu.get("nr_throttled", 0), e, "Slice CPU kotasına takıldığı dönem sayısı" if y else None, "counter")
        m("edr_slice_cpu_kisilma_usec_toplam", cpu.get("throttled_usec", 0), e, "Kotada beklenen süre (µs)" if y else None, "counter")
        m("edr_slice_cpu_kullanim_usec_toplam", cpu.get("usage_usec", 0), e, "Slice CPU kullanımı (µs)" if y else None, "counter")
        m("edr_slice_bellek_bayt", oku(os.path.join(yol, "memory.current"), "0").strip() or 0, e, "Slice bellek kullanımı" if y else None)
        for olay in ("high", "max", "oom_kill"):
            m("edr_slice_bellek_olay_toplam", mem.get(olay, 0), '%s,olay="%s"' % (e, olay),
              "memory.events: high = MemoryHigh'a değdi (yavaşlatıldı), max/oom_kill = sınırda öldürme" if (y and olay == "high") else None,
              "counter")
        ilk = False
    m("edr_metrik_zaman", int(time.time()), "", "Bu dosyanın üretildiği an (eskiyse betik çalışmıyor)")
    return "\n".join(out) + "\n"


def main(argv):
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__ or open(__file__).read().split("\nimport")[0])
        return 0
    metin = metrikler()
    if argv[:1] == ["--yaz"]:
        if len(argv) < 2 or not os.path.isdir(argv[1]):
            print("--yaz <var olan textfile dizini> (node_exporter --collector.textfile.directory)")
            return 2
        fd, gec = tempfile.mkstemp(dir=argv[1], prefix=".edr.", suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            f.write(metin)
        os.chmod(gec, 0o644)
        os.rename(gec, os.path.join(argv[1], "edr.prom"))  # atomik: node_exporter yarım dosya okumaz
        return 0
    sys.stdout.write(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
