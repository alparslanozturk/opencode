import { describe, expect, test } from "bun:test"
import { mkdirSync, mkdtempSync, readFileSync, utimesSync, writeFileSync } from "fs"
import { tmpdir } from "os"
import { join } from "path"
import { acikIsler, calismaKoku, disDizinNotu, hafizaEki, hatirlatma, isKoku, isYoluBul, yapilanEkle } from "./hafiza"

function kok() {
  const d = mkdtempSync(join(tmpdir(), "hafiza."))
  mkdirSync(join(d, "dn", "31234"), { recursive: true })
  mkdirSync(join(d, "is", "20261129-kriz-elektrik"), { recursive: true })
  return d
}

describe("iş hafızası", () => {
  test("komuttaki iş yolu bulunur, olmayan dizin bulunmaz", () => {
    const d = kok()
    expect(isYoluBul("ansible-playbook -i dn/31234/hosts.ini 01-x.yaml", d)).toBe(join(d, "dn", "31234"))
    expect(isYoluBul("cat is/20261129-kriz-elektrik/README.md", d)).toBe(join(d, "is", "20261129-kriz-elektrik"))
    expect(isYoluBul("ansible all -i dn/99999/hosts.ini", d)).toBeUndefined()
    expect(isYoluBul("ssh app01 systemctl restart chronyd", d)).toBeUndefined()
  })

  test("yapılan satırı eklenir, memory.md yoksa şablonla açılır", () => {
    const d = kok()
    const yol = yapilanEkle(join(d, "dn", "31234"), "ssh app01 'systemctl restart chronyd'", true, new Date(2026, 10, 29, 10, 12))
    const m = readFileSync(yol, "utf8")
    expect(m).toContain("Durum: sürüyor")
    expect(m).toContain("- 2026-11-29 10:12  `ssh app01 'systemctl restart chronyd'`  · çalıştı · doğrulama: bekliyor")
    yapilanEkle(join(d, "dn", "31234"), "ssh app02 false", false)
    expect(readFileSync(yol, "utf8")).toContain("· HATA ·")
  })

  test("açık işler: bitti ve eski olanlar listelenmez, en yeni önce", () => {
    const d = kok()
    writeFileSync(join(d, "dn", "31234", "memory.md"), "# H\nDurum: sürüyor\nSıradaki: app03 chrony\n")
    writeFileSync(join(d, "is", "20261129-kriz-elektrik", "memory.md"), "# H\nDurum: bitti\nSıradaki: -\n")
    mkdirSync(join(d, "is", "20261001-kurulum-eski"))
    writeFileSync(join(d, "is", "20261001-kurulum-eski", "memory.md"), "Durum: sürüyor\n")
    const eski = (Date.now() - 30 * 86400000) / 1000
    utimesSync(join(d, "is", "20261001-kurulum-eski", "memory.md"), eski, eski)
    const isler = acikIsler(d)
    expect(isler.map((i) => i.ad)).toEqual(["dn/31234"])
    const h = hatirlatma(isler, d)
    expect(h).toContain("kullanıcı yazmadı")
    expect(h).toContain(`dn/31234 (${join(d, "dn", "31234")}) · sürüyor · sıradaki: app03 chrony`)
    expect(hatirlatma([], d)).toBe("")
  })

  test("ilk mesaj eki: anılan iş önce, memory.md yoksa söylenir, ilgisiz mesajda ek yok (Alp 2026-12-04)", () => {
    const d = kok()
    writeFileSync(join(d, "dn", "31234", "memory.md"), "# H\nDurum: sürüyor\nSıradaki: app03 chrony\n")
    mkdirSync(join(d, "dn", "40001"))
    const a = hafizaEki(d, "40001 güncellemesine devam: bunlar kaldı mı?")
    expect(a).toContain("dn/40001")
    expect(a).toContain("memory.md yok")
    expect(a).not.toContain("dn/31234")
    expect(hafizaEki(d, "31234 nerede")).toContain("sıradaki: app03 chrony")
    expect(hafizaEki(d, "bu makine yeni sunuculara erişebiliyor mu")).toBe("")
    expect(hafizaEki(d, "kaldığımız yerden devam edelim")).toContain("dn/31234")
    expect(hafizaEki(d, "99999 numaralı yeni CN")).toBe("")
  })

  test("ilk mesaj eki: 3 haneli numara; tek sözcüklük is/ etiketi ilgisiz mesaja uymaz, tirelisi büyük harfle de uyar (inceleme 2026-12-07)", () => {
    const d = kok()
    mkdirSync(join(d, "dn", "812"))
    expect(hafizaEki(d, "dn/812 devam")).toContain("dn/812")
    mkdirSync(join(d, "is", "20261201-rhel"), { recursive: true })
    mkdirSync(join(d, "is", "20261204-kalan-5-sunucu"), { recursive: true })
    expect(hafizaEki(d, "rhel disklerine bak")).toBe("")
    expect(hafizaEki(d, "20261201-rhel işine bak")).toContain("is/20261201-rhel")
    expect(hafizaEki(d, "KALAN-5-SUNUCU nerede kaldı")).toContain("is/20261204-kalan-5-sunucu")
  })

  test("kök: OPS_CALISMA_KOK önce, sabit kök yoksa çalışma dizini", () => {
    expect(calismaKoku("/cwd", { OPS_CALISMA_KOK: "/x/y" })).toBe("/x/y")
    expect(calismaKoku("/cwd", { OPS_SABIT_KOK: "/yok/boyle/dizin" })).toBe("/cwd")
  })
})

describe("dış dizin notu (Alp 2026-12-09)", () => {
  test("kökte ya da altında açıldıysa not yok", () => {
    expect(disDizinNotu("/k/is/20261209-x", "/k")).toBe("")
    expect(disDizinNotu("/k", "/k/")).toBe("")
  })
  test("kök dışında: kök, dizin ve oturum listesi uyarısı", () => {
    const n = disDizinNotu("/root/baska", "/k")
    expect(n).toContain("iş kökünün (/k) dışında açıldı (/root/baska)")
    expect(n).toContain("eski oturumlar bu dizinin listesinde görünmez")
    expect(n).toContain("cd /k && opencode")
  })
  test("ön eki aynı kardeş dizin kök sayılmaz", () => {
    expect(disDizinNotu("/k2", "/k")).not.toBe("")
  })
})

describe("isler/ kökü (Alp 2026-12-10: işler tek dizinde)", () => {
  test("isler/ varsa iş yolu, açık işler ve anılan iş oradan; eski düzen (kökte dn/) de çalışır", () => {
    const kok = mkdtempSync(join(tmpdir(), "isler."))
    mkdirSync(join(kok, "isler", "dn", "31234"), { recursive: true })
    mkdirSync(join(kok, "isler", "is", "20261210-kontrol-ornek"), { recursive: true })
    writeFileSync(join(kok, "isler", "dn", "31234", "memory.md"), "# Hafıza — dn/31234\nDurum: sürüyor\nSıradaki: chrony\n")
    expect(isKoku(kok)).toBe(join(kok, "isler"))
    expect(isYoluBul("ansible-playbook -i isler/dn/31234/hosts.ini x.yaml", kok)).toBe(join(kok, "isler", "dn", "31234"))
    expect(isYoluBul("cat is/20261210-kontrol-ornek/README.md", kok)).toBe(join(kok, "isler", "is", "20261210-kontrol-ornek"))
    expect(acikIsler(kok).map((i) => i.ad)).toEqual(["dn/31234"])
    expect(hafizaEki(kok, "31234 işine devam")).toContain(join(kok, "isler", "dn", "31234"))
    const eski = mkdtempSync(join(tmpdir(), "eski."))
    mkdirSync(join(eski, "dn", "40001"), { recursive: true })
    expect(isKoku(eski)).toBe(eski)
    expect(isYoluBul("cat dn/40001/README.md", eski)).toBe(join(eski, "dn", "40001"))
  })
})
