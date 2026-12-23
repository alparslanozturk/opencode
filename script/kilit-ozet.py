#!/usr/bin/env python3
"""kilit-ozet.py — sahadaki denetim kaydından kilit karnesi (Alp 2026-12-22: "abuk subuk kilit mekanizmaları").

Kilit sadeleştirmesi tahminle değil sahadaki sayıyla yapılır: hangi komutlar en çok ONAY ekranına düştü ve kullanıcı onayladı
(→ okuma listesine/kurala aday: gereksiz soru), hangileri reddedildi (K1/K5/K6/PLAN/DÖNGÜ — doğru red mi, yanlış mı), toplam oranlar.
Komutlar kalıba indirgenir (sunucu adı → <h>, sayı → <n>); tek sayfa, fotoğrafı gönderilir. Yalnız okur.

  python3 -I script/kilit-ozet.py                      # varsayılan kayıt: $OPS_AGENT_AUDIT_LOG ya da /var/log/ops-agent/audit.jsonl
  python3 -I script/kilit-ozet.py --gun 14 [kayit]     # son 14 gün
Çıkış: 0 · 2 kayıt yok/okunamadı.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

VARSAYILAN = os.environ.get("OPS_AGENT_AUDIT_LOG") or "/var/log/ops-agent/audit.jsonl"
ON_EK = re.compile(r"^((?:ONAY|IZINLI)\s+)?(K1|K5|K6|PLAN|DONGU|IHLAL\s+\w+)(\?)?(\s+\[GOZLEM\])?\s+::\s+")


def kalip(hedef: str) -> str:
    """Komutu kalıba indirger: 'ssh web01 systemctl restart nginx' → 'ssh <h> systemctl restart'."""
    t = hedef.strip().strip("'\"")
    t = re.sub(r"\b\d+(\.\d+){3}\b", "<ip>", t)
    p = t.split()
    if not p:
        return "?"
    if p[0] in ("ssh", "scp"):
        p = [x for x in p[1:] if not x.startswith("-") and "=" not in x]
        if not p:
            return "ssh"
        uzak = " ".join(p[1:]).strip("'\"").split()
        return "ssh <h> " + " ".join(re.sub(r"\d+", "<n>", x) for x in uzak[:2])
    if p[0] == "ansible":
        mod = p[p.index("-m") + 1] if "-m" in p and p.index("-m") + 1 < len(p) else "?"
        arg = ""
        if "-a" in p and p.index("-a") + 1 < len(p):
            arg = p[p.index("-a") + 1].strip("'\"").split("=")[0]
        return "ansible -m %s %s" % (mod, arg)
    if p[0] in ("python3", "python", "bash", "sh") and len(p) > 1:
        return "%s %s %s" % (p[0], os.path.basename(p[1]), p[2] if len(p) > 2 and not p[2].startswith("-") else "")
    return " ".join(re.sub(r"\d+", "<n>", x) for x in p[:2])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("kayit", nargs="?", default=VARSAYILAN)
    ap.add_argument("--gun", type=int, default=0, help="yalnız son N gün (0 = hepsi)")
    g = ap.parse_args(argv)
    try:
        satirlar = open(g.kayit, encoding="utf-8", errors="replace").read().splitlines()
    except OSError as h:
        print("denetim kaydı okunamadı: %s (%s)" % (g.kayit, h.strerror))
        return 2
    sinir = datetime.now(timezone.utc) - timedelta(days=g.gun) if g.gun else None
    top = Counter()
    onaylanan, sorulan, reddedilen = Counter(), Counter(), Counter()
    ilk = son = None
    for s in satirlar:
        try:
            k = json.loads(s)
        except ValueError:
            continue
        ts = k.get("timestamp") or ""
        try:
            zaman = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            zaman = None
        if sinir and zaman and zaman < sinir:
            continue
        if zaman:
            ilk = ilk or zaman
            son = zaman
        hedef = k.get("target") or ""
        m = ON_EK.match(hedef)
        karar = k.get("policy_decision")
        top["çağrı"] += 1
        if not m:
            top["serbest"] += 1
            continue
        tur = m.group(2).split()[0]
        govde = hedef[m.end():]
        if m.group(1) and m.group(1).startswith("IZINLI"):  # kullanıcının kayıtlı "Always allow" izniyle sorusuz geçti
            top["kayıtlı izin"] += 1
        elif m.group(1):  # ONAY … → kullanıcı onayladı ve çalıştı
            top["onaylandı"] += 1
            onaylanan[kalip(govde)] += 1
        elif m.group(3) and karar == "ask":
            top["soruldu"] += 1
            sorulan[kalip(govde)] += 1
        else:
            top["red:" + tur] += 1
            reddedilen["%s %s" % (tur, kalip(govde))] += 1
    if not top["çağrı"]:
        print("kayıtta (bu aralıkta) çağrı yok: %s" % g.kayit)
        return 2
    aralik = "%s → %s" % (ilk.strftime("%Y-%m-%d") if ilk else "?", son.strftime("%Y-%m-%d") if son else "?")
    print("KİLİT KARNESİ · %s · %s · %d çağrı" % (g.kayit, aralik, top["çağrı"]))
    print("=" * 100)
    soru = top["soruldu"]
    print("serbest %d · kayıtlı izinle %d · onay ekranı %d (onaylanan %d, onaylanmayan ~%d) · red: %s" % (
        top["serbest"], top["kayıtlı izin"], soru, top["onaylandı"], max(0, soru - top["onaylandı"]),
        " · ".join("%s %d" % (k[4:], v) for k, v in sorted(top.items()) if k.startswith("red:")) or "yok"))
    if top["çağrı"]:
        print("onay ekranı oranı: %%%d (her 100 çağrıda %d soru)" % (100 * soru // top["çağrı"], 100 * soru // top["çağrı"]))
    print("\nEn çok ONAYLANAN kalıplar (gereksiz soru adayı — okuma ise kilide okuma olarak öğretilir):")
    for k, v in onaylanan.most_common(12):
        print("  %4d  %s" % (v, k[:90]))
    if not onaylanan:
        print("  (yok)")
    print("\nEn çok REDDEDİLEN kalıplar (doğru red mi? yanlışsa kural düzeltilir):")
    for k, v in reddedilen.most_common(8):
        print("  %4d  %s" % (v, k[:90]))
    if not reddedilen:
        print("  (yok)")
    print("\nFotoğrafını gönderin. Kalıplarda sunucu adı <h>, sayı <n> yerine geçer; komut içeriği bu makineden çıkmaz.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
