#!/usr/bin/env python3
# k8s-ozet.py — tek `kubectl get nodes,pods,events,ds,leases -A -o json` çıktısından küme durum özeti: node'lar (Ready/koşul
# mesajı/süre, lease tazeliği, sürüm sapması), çalışmayan pod'lar (altyapı / uygulama ayrı), yeniden başlayan konteynerler ve
# SON ÇIKIŞ SEBEBİ (OOMKilled / exit kodu sınıfı), node başına istek (requests) rezervasyonu ve zamanlanamayan pod'lar, DaemonSet istenen ↔ hazır ↔ node sayısı, uyarı olayları (gruplu, zamanlı).
# Yalnız okur (stdin / dosya). Süreler betikte hesaplanır.
# Neden (saha G7, G8, G12, G50, G59, G62, G65): model "container runtime down"u kaynaksız yazdı, NotReady node'a yüzde verdi,
# Exit Code 2 + panic'i "OOM" sandı, "Antrea 18/18 ↔ 17 node" çelişkisini açıklamadı, tam node yaml'ı döküp bağlamı doldurdu,
# yaş/kalan gün hesaplarını kafadan yaptı. Bu betik her satırı nesnenin kendi alanından basar.
#
# kullanım (SKILL.md — k8s-sorun "Durum özeti", rke2-denetim §2-§4):
#   ssh root@<master> "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes,pods,events,ds,leases -A -o json" | k8s-ozet.py -
#   Rancher arayüzünden alınan kubeconfig ile (Anthos vb.): kubectl --kubeconfig <yol> get nodes,pods,events,ds,leases -A -o json | k8s-ozet.py -
#   k8s-ozet.py <dosya.json>      [--altyapi ns1,ns2,…]  [--olay N] [--restart N]  [--kume <küme|platform(küme)>]
#   Kimlik (Alp, 2026-12-08 — saha: GPU kümesinin master'ı development tablosuna yazıldı; G127'de de başka kümenin master'ına
#   bakılmıştı): uzak komutun başına `hostname | sed s/^/KAYNAK_HOST=/;` ekle ve `--kume <ad>` ver. Komutun çalıştığı makine
#   node listesinde yoksa ya da node'ların çoğu o kümenin envanterinde (kume-bul.py) yoksa betik ÖZET BASMAZ (çıkış 3).
import datetime
import json
import os
import re
import subprocess
import sys

ALTYAPI = ["kube-system", "kube-node-lease", "kube-public", "cattle-system", "cattle-fleet-system", "cattle-fleet-local-system",
           "cattle-impersonation-system", "cattle-monitoring-system", "cattle-logging-system", "cattle-neuvector-system",
           "calico-system", "tigera-operator", "kube-flannel", "ingress-nginx", "cert-manager", "longhorn-system",
           "gpu-operator", "nvidia-gpu-operator", "fleet-default", "fleet-local"]


def zaman(s):
    if not s:
        return None
    m = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})", s)
    if not m:
        return None
    return datetime.datetime.strptime(m.group(1) + " " + m.group(2), "%Y-%m-%d %H:%M:%S")


def sure(t, simdi):
    if t is None:
        return "?"
    s = int((simdi - t).total_seconds())
    if s < 0:
        return "gelecekte(%ds — saat farkı?)" % -s
    if s < 120:
        return "%dsn" % s
    if s < 7200:
        return "%ddk" % (s // 60)
    if s < 172800:
        return "%dsa" % (s // 3600)
    return "%dg" % (s // 86400)


def cikis_sinifi(term):
    if not term:
        return "?"
    neden, kod = term.get("reason") or "", term.get("exitCode")
    if neden == "OOMKilled":
        return "OOMKilled (bellek limiti — exit %s)" % kod
    if kod == 137:
        return "exit 137 (SIGKILL, reason=%s — liveness öldürmesi ya da OOM; Unhealthy olayı / dmesg oom ile ayırt et)" % (neden or "?")
    if kod == 143:
        return "exit 143 (SIGTERM — durduruldu/liveness)"
    if kod == 0:
        return "exit 0 (%s — normal bitiş)" % (neden or "Completed")
    if kod is not None:
        return "exit %s (%s — uygulama hatası; OOM DEĞİL — logs --previous)" % (kod, neden or "Error")
    return neden or "?"


def oku_metin(argv):
    if argv and argv[0] != "-":
        return open(argv[0], encoding="utf-8", errors="replace").read()
    return sys.stdin.read()


kisa = lambda s: str(s).lower().split(".")[0]


def kimlik(metin, nodes, kume):
    """Kaynak satırı + küme denetimi. Uyuşmazlıkta False (özet basılmaz)."""
    adlar = {kisa(n["metadata"]["name"]) for n in nodes}
    h = re.findall(r"KAYNAK_HOST=(\S+)", metin)
    if h:
        if kisa(h[0]) not in adlar:
            print("⛔ KÜME KARIŞMASI: komut %s makinesinde çalıştı ama bu makine çıktıdaki node listesinde YOK → çıktı başka bir kümenin "
                  "(kubeconfig/master karışmış). Özet basılmadı; bu çıktıdan tablo/sonuç YAZMA. Node'lar: %s" % (h[0], " ".join(sorted(adlar)[:8])))
            return False
        print("Kaynak: komut %s üzerinde çalıştı (node listesinde ✓)" % h[0])
    else:
        print("Kaynak: makine yazılmadı — uzak komutun başına `hostname | sed s/^/KAYNAK_HOST=/;` ekle (hangi kümenin çıktısı olduğu denetlenmedi)")
    if not kume:
        print("Küme: --kume verilmedi — bu çıktının hangi kümeye ait olduğu envanterle DENETLENMEDİ; tabloya küme adı yazarken --kume <ad> ile çalıştır.")
        return True
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kume-bul", "kume-bul.py")
    try:
        p = subprocess.run([sys.executable, "-I", yol, "uyeler", kume], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        cevap = json.loads(p.stdout.decode(errors="replace").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as e:
        print("Küme %s: envanter okunamadı (%s) — DENETLENMEDİ." % (kume, e))
        return True
    if cevap["durum"] == "yok":
        print("Küme %s: envanterde YOK — denetlenemedi. Haritala: kume-bul §3b (`k8s --kaydet --kume %s`) ya da kullanıcıya sor." % (kume, kume))
        return True
    if cevap["durum"] == "belirsiz":
        print("⛔ Küme %s envanterde birden çok gruba uyuyor: %s — hangisi olduğunu kullanıcıya sor; özet basılmadı." % (
            kume, " ".join("[%s] %s" % (a["grup"], a["dosya"]) for a in cevap["adaylar"])))
        return False
    a = cevap["adaylar"][0]
    env = {kisa(x) for x in a["uyeler"]}
    ortak = adlar & env
    if len(ortak) * 2 < len(adlar):
        print("⛔ KÜME KARIŞMASI: çıktıdaki %d node'un yalnız %d'i '%s' kümesinin envanterinde ([%s] %s) → bu çıktı o kümenin DEĞİL. "
              "Özet basılmadı; kümenin kendi master'ından yeniden al. Envanterde olmayanlar: %s" % (
                  len(adlar), len(ortak), kume, a["grup"], a["dosya"], " ".join(sorted(adlar - env)[:8])))
        return False
    print("Küme: %s · envanter [%s] %s · kubectl node %d, envanterle ortak %d%s%s" % (
        kume, a["grup"], a["dosya"], len(adlar), len(ortak),
        " · envanterde olmayan: " + " ".join(sorted(adlar - env)) if adlar - env else "",
        " · kubectl'de görünmeyen envanter node'u: " + " ".join(sorted(env - adlar)) if env - adlar else ""))
    return True


def oku(metin):
    dec, i, out = json.JSONDecoder(), 0, []
    while True:
        while i < len(metin) and metin[i] not in "{[":
            i += 1
        if i >= len(metin):
            break
        try:
            obj, i = dec.raw_decode(metin, i)
        except ValueError:
            i += 1
            continue
        out.extend(obj.get("items", []) if isinstance(obj, dict) and obj.get("kind", "").endswith("List") else [obj])
    return out


BIRIM = {"Ki": 2**10, "Mi": 2**20, "Gi": 2**30, "Ti": 2**40, "Pi": 2**50, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15,
         "m": 1e-3, "": 1}


def miktar(q):
    """Kubernetes quantity → sayı (bellek bayt, cpu çekirdek). Okunamazsa 0."""
    m = re.match(r"^([0-9.eE+-]+?)(Ki|Mi|Gi|Ti|Pi|k|K|M|G|T|P|m)?$", str(q or "").strip())
    if not m:
        return 0.0
    try:
        return float(m.group(1)) * BIRIM[m.group(2) or ""]
    except ValueError:
        return 0.0


def pod_istek(p):
    """Zamanlayıcının saydığı istek: max(Σ konteyner, en büyük init) + overhead (Kubernetes 'Resource Management for Pods')."""
    sp = p.get("spec") or {}
    out = {}
    for k in ("memory", "cpu"):
        top = sum(miktar(((c.get("resources") or {}).get("requests") or {}).get(k)) for c in sp.get("containers") or [])
        ini = max([miktar(((c.get("resources") or {}).get("requests") or {}).get(k)) for c in sp.get("initContainers") or []] or [0])
        out[k] = max(top, ini) + miktar((sp.get("overhead") or {}).get(k))
    return out


def kapasite(nodes, pods):
    gi = lambda b: b / 2**30
    bekleyen = [p for p in pods if (p.get("status") or {}).get("phase") == "Pending" and not (p.get("spec") or {}).get("nodeName")]
    istek = {}
    for p in pods:
        nd = (p.get("spec") or {}).get("nodeName")
        if nd and (p.get("status") or {}).get("phase") not in ("Succeeded", "Failed"):
            r = pod_istek(p)
            a = istek.setdefault(nd, {"memory": 0.0, "cpu": 0.0, "say": 0})
            a["memory"] += r["memory"]; a["cpu"] += r["cpu"]; a["say"] += 1
    print("\n== Rezervasyon (requests) — zamanlayıcı GERÇEK KULLANIMA değil istek toplamına bakar; `kubectl top` düşük olsa da "
          "'Insufficient memory' çıkar (Kubernetes belgesi). Zamanlanamayan pod: %d" % len(bekleyen))
    satir = []
    for n in nodes:
        ad = n["metadata"]["name"]
        al = (n.get("status") or {}).get("allocatable") or {}
        mem, cpu = miktar(al.get("memory")), miktar(al.get("cpu"))
        a = istek.get(ad, {"memory": 0.0, "cpu": 0.0, "say": 0})
        engel = [t.get("key", "").split("/")[-1] for t in (n.get("spec") or {}).get("taints") or []
                 if t.get("effect") in ("NoSchedule", "NoExecute")]
        satir.append((a["memory"] / mem * 100 if mem else 0, ad, mem, a, cpu, engel))
    for yuzde, ad, mem, a, cpu, engel in sorted(satir, reverse=True):
        print("  %-28s bellek istek %6.1f / %6.1f Gi (%%%3.0f, boş %5.1f Gi) · cpu istek %5.1f / %5.1f · pod %3d%s" % (
            ad, gi(a["memory"]), gi(mem), yuzde, gi(mem - a["memory"]), a["cpu"], cpu, a["say"],
            " · taint: " + ",".join(engel) + " (bu taint'i tolere etmeyen pod buraya gelmez)" if engel else ""))
    for p in bekleyen[:10]:
        r = pod_istek(p)
        msg = ""
        for c in (p.get("status") or {}).get("conditions") or []:
            if c.get("type") == "PodScheduled":
                msg = (c.get("message") or "")[:160]
        print("  ⏳ %s/%s istiyor: bellek %.2f Gi · cpu %.2f · %s" % (p["metadata"].get("namespace"), p["metadata"]["name"],
                                                                   gi(r["memory"]), r["cpu"], msg))
    if bekleyen:
        ust = sorted(((pod_istek(p)["memory"], p) for p in pods if (p.get("spec") or {}).get("nodeName")
                      and (p.get("status") or {}).get("phase") not in ("Succeeded", "Failed")), key=lambda x: -x[0])[:10]
        print("  En büyük bellek isteği olan 10 çalışan pod (isteği kullanımdan çok büyükse sahibine sor — `kubectl top pod`):")
        for b, p in ust:
            print("    %6.2f Gi  %s/%s@%s" % (gi(b), p["metadata"].get("namespace"), p["metadata"]["name"], p["spec"]["nodeName"]))


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(open(__file__, encoding="utf-8").read().split("import datetime")[0])
        return 0
    secenek = lambda ad, vars: argv[argv.index(ad) + 1] if ad in argv else vars
    kume = secenek("--kume", None)
    altyapi = set(ALTYAPI + [x for x in secenek("--altyapi", "").split(",") if x])
    olay_n, restart_n = int(secenek("--olay", 20)), int(secenek("--restart", 15))
    dosya = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or not argv[i - 1].startswith("--"))]
    metin = oku_metin(dosya)
    nesneler = oku(metin)
    tur = lambda k: [o for o in nesneler if o.get("kind") == k]
    nodes, pods, events, dss, leases = tur("Node"), tur("Pod"), tur("Event"), tur("DaemonSet"), tur("Lease")
    if not nesneler:
        print("JSON yok — kubectl/ssh hata verdi mi? Borusuz çalıştırıp hatayı oku. Sonuç YAZMA.")
        return 1
    if not kimlik(metin, nodes, kume):
        return 3
    simdi = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    print("Küme özeti — Node %d · Pod %d · Event %d · DaemonSet %d · Lease %d · referans saat %s UTC (bu makine)" % (
        len(nodes), len(pods), len(events), len(dss), len(leases), simdi.strftime("%Y-%m-%d %H:%M:%S")))

    # --- Node'lar
    lease_t = {l["metadata"]["name"]: zaman((l.get("spec") or {}).get("renewTime")) for l in leases
               if l.get("metadata", {}).get("namespace") == "kube-node-lease"}
    hazir_degil, baski, surumler = [], [], {}
    for n in nodes:
        ad = n["metadata"]["name"]
        st = n.get("status") or {}
        kosul = {c["type"]: c for c in st.get("conditions") or []}
        r = kosul.get("Ready", {})
        ni = st.get("nodeInfo") or {}
        anahtar = (ni.get("kubeletVersion", "?"), ni.get("osImage", "?"), ni.get("kernelVersion", "?"), ni.get("containerRuntimeVersion", "?"))
        surumler.setdefault(anahtar, []).append(ad)
        taint = [t.get("key", "").split("/")[-1] for t in (n.get("spec") or {}).get("taints") or []]
        if r.get("status") != "True":
            hazir_degil.append((ad, r, taint, lease_t.get(ad)))
        for k in ("MemoryPressure", "DiskPressure", "PIDPressure", "NetworkUnavailable"):
            if kosul.get(k, {}).get("status") == "True":
                baski.append((ad, k, kosul[k].get("message", "")))
    print("\n== Node'lar: %d toplam · Ready %d · Ready değil %d" % (len(nodes), len(nodes) - len(hazir_degil), len(hazir_degil)))
    for ad, r, taint, lt in hazir_degil:
        print("  ❌ %s · Ready=%s · %s süredir · reason=%s · mesaj: %s" % (
            ad, r.get("status", "?"), sure(zaman(r.get("lastTransitionTime")), simdi), r.get("reason", "?"), (r.get("message") or "")[:160]))
        print("     lease son yenileme: %s önce%s" % (sure(lt, simdi), "  · taint: " + ",".join(taint) if taint else ""))
    if hazir_degil:
        print("     → sonraki adım: `rke2-edr/node-durum.py komut <node>` (ssh olmuyorsa yalnız kubectl bölümü — erişilemeyen node modu; "
              "sonra vCenter/konsol)")
    # etcd çoğunluğu (Alp, 2026-11-23 — bir kümede master1 Unavailable): node Ready'ye göre; üye sağlığı ayrıca etcdctl
    def rol(n):
        lb = (n.get("metadata") or {}).get("labels") or {}
        return {k.split("/")[-1] for k in lb if k.startswith("node-role.kubernetes.io/")}
    etcd = [n for n in nodes if "etcd" in rol(n)] or [n for n in nodes if rol(n) & {"control-plane", "master"}]
    if etcd:
        hazir_ad = {a for a, _, _, _ in hazir_degil}
        e = len(etcd)
        r = sum(1 for n in etcd if n["metadata"]["name"] not in hazir_ad)
        q = e // 2 + 1
        print("  etcd/kontrol düzlemi: %d/%d master Ready · çoğunluk için en az %d gerekir (etcd: N üyeden N/2+1)" % (r, e, q))
        if r < q:
            print("  ❌ ÇOĞUNLUK YOK (node Ready'ye göre) — API yazamaz/okuyamaz olabilir; önce erişilemeyen master'ları ayağa kaldır")
        elif r - 1 < q:
            print("  ⚠ bir master daha düşerse etcd çoğunluğu kaybolur → küme API'si durur. Düşen master öncelikli: %s" % (
                ", ".join(sorted(n["metadata"]["name"] for n in etcd if n["metadata"]["name"] in hazir_ad)) or "-"))
        if r < e:
            print("     (node Ready ≠ etcd üyesi sağlıklı — üye durumu: rke2-denetim etcd bölümü, etcdctl endpoint status)")
    for ad, k, m in baski:
        print("  ⚠ %s · %s=True · %s" % (ad, k, m[:140]))
    if leases and nodes:
        bayat = [(ad, lt) for ad, lt in lease_t.items() if lt and (simdi - lt).total_seconds() > 60]
        if bayat:
            print("  ⚠ lease'i 60 sn'den eski node'lar (kubelet API'ye yazamıyor — Ready=True görünse de): " +
                  ", ".join("%s (%s)" % (a, sure(t, simdi)) for a, t in sorted(bayat)))
    if len(surumler) > 1:
        print("  ⚠ SÜRÜM SAPMASI — node'lar %d farklı (kubelet · OS · çekirdek · runtime) grubunda:" % len(surumler))
    for (kv, os_, kr, cr), adlar in sorted(surumler.items(), key=lambda x: -len(x[1])):
        print("    [%d] %s · %s · %s · %s : %s" % (len(adlar), kv, os_, kr, cr, " ".join(sorted(adlar)[:12]) + (" …" if len(adlar) > 12 else "")))

    # --- Çalışmayan pod'lar
    def pod_durum(p):
        st = p.get("status") or {}
        faz = st.get("phase", "?")
        for cs in (st.get("initContainerStatuses") or []) + (st.get("containerStatuses") or []):
            w = (cs.get("state") or {}).get("waiting")
            if w:
                return w.get("reason", "Waiting")
            t = (cs.get("state") or {}).get("terminated")
            if t and faz not in ("Succeeded",) and t.get("reason") != "Completed":
                return "Terminated:" + (t.get("reason") or str(t.get("exitCode")))
        if faz == "Running":
            hazir = [c.get("ready") for c in st.get("containerStatuses") or []]
            if hazir and not all(hazir):
                return "Running ama hazır değil (%d/%d)" % (sum(1 for x in hazir if x), len(hazir))
            return None
        if faz == "Succeeded":
            return None
        if faz == "Pending":
            for c in st.get("conditions") or []:
                if c.get("type") == "PodScheduled" and c.get("status") == "False":
                    return "Pending/zamanlanamadı: " + (c.get("message") or c.get("reason") or "")[:80]
        return faz + (":" + st.get("reason") if st.get("reason") else "")
    sorunlu = []
    for p in pods:
        d = pod_durum(p)
        if d:
            sorunlu.append((p["metadata"].get("namespace"), p["metadata"]["name"], d, (p.get("spec") or {}).get("nodeName", "-")))
    nr = {a for a, _, _, _ in hazir_degil}
    for baslik, kume in (("ALTYAPI", [s for s in sorunlu if s[0] in altyapi]), ("UYGULAMA", [s for s in sorunlu if s[0] not in altyapi])):
        print("\n== Çalışmayan/hazır olmayan pod'lar — %s: %d" % (baslik, len(kume)))
        nedenler = {}
        for ns, ad, d, node in kume:
            nedenler.setdefault(d.split(":")[0].split(" (")[0], []).append((ns, ad, node))
        for d, liste in sorted(nedenler.items(), key=lambda x: -len(x[1])):
            print("  %-34s %3d · %s" % (d, len(liste), " ".join("%s/%s@%s%s" % (ns, ad, node, "(NR)" if node in nr else "")
                                                          for ns, ad, node in liste[:6]) + (" …" if len(liste) > 6 else "")))
    if nr:
        print("  (NR) = Ready olmayan node'daki pod — API'deki durumu eski olabilir")

    kapasite(nodes, pods)

    # --- Yeniden başlamalar ve son çıkış sebebi
    rs = []
    for p in pods:
        for cs in (p.get("status") or {}).get("containerStatuses") or []:
            if cs.get("restartCount", 0) > 0:
                son = (cs.get("lastState") or {}).get("terminated")
                rs.append((cs["restartCount"], p["metadata"].get("namespace"), p["metadata"]["name"], cs.get("name"),
                           (p.get("spec") or {}).get("nodeName", "-"), son))
    rs.sort(key=lambda x: -x[0])
    print("\n== Yeniden başlayan konteynerler (en çok %d; toplam %d) — son çıkış sebebi lastState'ten" % (restart_n, len(rs)))
    for n_, ns, ad, kon, node, son in rs[:restart_n]:
        print("  %5d  %-55s node=%-22s son: %s · %s önce" % (
            n_, "%s/%s[%s]" % (ns, ad, kon), node, cikis_sinifi(son), sure(zaman((son or {}).get("finishedAt")), simdi)))

    # --- DaemonSet'ler
    sorunlu_ds = []
    for d in dss:
        st = d.get("status") or {}
        ist, haz, guncel = st.get("desiredNumberScheduled", 0), st.get("numberReady", 0), st.get("updatedNumberScheduled", 0)
        if ist != haz or ist != guncel or st.get("numberMisscheduled", 0):
            sorunlu_ds.append((d["metadata"].get("namespace"), d["metadata"]["name"], ist, haz, guncel, st.get("numberMisscheduled", 0)))
    print("\n== DaemonSet'ler: %d · sorunlu %d · küme node sayısı %d (istenen ≠ node sayısı normal olabilir: nodeSelector/toleration)" % (
        len(dss), len(sorunlu_ds), len(nodes)))
    for ns, ad, ist, haz, guncel, yanlis in sorunlu_ds:
        print("  ⚠ %s/%s · istenen %d · hazır %d · güncel %d%s" % (ns, ad, ist, haz, guncel, " · yanlış yerleşim %d" % yanlis if yanlis else ""))

    # --- Uyarı olayları
    def olay_t(e):
        return zaman(e.get("lastTimestamp") or e.get("eventTime") or ((e.get("series") or {}).get("lastObservedTime"))
                     or (e.get("metadata") or {}).get("creationTimestamp"))
    uyarilar = [e for e in events if e.get("type") == "Warning"]
    grup = {}
    for e in uyarilar:
        io = e.get("involvedObject") or e.get("regarding") or {}
        k = (e.get("reason", "?"), io.get("kind", "?"))
        g = grup.setdefault(k, {"say": 0, "nesne": set(), "son": None, "mesaj": e.get("message") or e.get("note") or ""})
        g["say"] += e.get("count") or 1
        g["nesne"].add("%s%s" % (io.get("namespace") + "/" if io.get("namespace") else "", io.get("name", "?")))
        t = olay_t(e)
        if t and (g["son"] is None or t > g["son"]):
            g["son"], g["mesaj"] = t, e.get("message") or e.get("note") or ""
    print("\n== Uyarı olayları (Warning): %d kayıt, %d farklı sebep — en yeni %d (event'ler varsayılan ~1 sa saklanır)" % (
        len(uyarilar), len(grup), olay_n))
    for (neden, kind), g in sorted(grup.items(), key=lambda x: x[1]["son"] or datetime.datetime.min, reverse=True)[:olay_n]:
        nesneler = sorted(g["nesne"])
        print("  %-24s %-10s ×%-4d son %s önce · %s · %s" % (neden, kind, g["say"], sure(g["son"], simdi),
              " ".join(nesneler[:4]) + (" …(+%d)" % (len(nesneler) - 4) if len(nesneler) > 4 else ""), g["mesaj"][:120].replace("\n", " ")))
    node_olay = sorted([(olay_t(e), (e.get("involvedObject") or {}).get("name"), e.get("reason")) for e in events
                        if (e.get("involvedObject") or {}).get("kind") == "Node" and olay_t(e)], key=lambda x: x[0])
    if node_olay:
        print("\n== Node olay zaman çizelgesi (UTC, son 20) — aynı dakikalardaki olaylar tek kalıp olabilir")
        for t, ad, neden in node_olay[-20:]:
            print("  %s  %-24s %s" % (t.strftime("%m-%d %H:%M:%S"), ad, neden))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
