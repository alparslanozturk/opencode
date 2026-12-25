// guvenlik-v2.test.ts — 2.x adaptörünün kancaları sahte bir 2.x bağlamıyla sınanır (motor gerekmez).
// Uçtan uca (derlenmiş 2.x ikilisiyle) doğrulama ayrıca yapılır; bkz. SURUM-NOTLARI.md.
import { afterEach, beforeEach, describe, expect, test } from "bun:test"
import { mkdtempSync, readFileSync, rmSync } from "fs"
import { tmpdir } from "os"
import { join } from "path"
import { arac1x, guvenlikKur, kuruKesif, kuruYerelOkuma } from "./guvenlik-v2"
import { sha256 } from "./lib/denetim"

type Kanca = (e: any) => Promise<void> | void

function sahteBaglam(oturumlar: Record<string, { parentID?: string }> = {}) {
  const kancalar: Record<string, Kanca> = {}
  const ctx = {
    location: { directory: "/tmp/guvenlik-v2-proje", project: { directory: "/tmp/guvenlik-v2-proje" } },
    event: { subscribe: () => (async function* () {})() },
    tool: { hook: async (ad: string, cb: Kanca) => void (kancalar[`tool.${ad}`] = cb) },
    permission: { hook: async (ad: string, cb: Kanca) => void (kancalar[`permission.${ad}`] = cb) },
    session: {
      hook: async (ad: string, cb: Kanca) => void (kancalar[`session.${ad}`] = cb),
      get: async ({ sessionID }: { sessionID: string }) => oturumlar[sessionID] ?? {},
    },
  }
  return { ctx: ctx as any, kancalar }
}

let dizin: string
let kayit: string
beforeEach(() => {
  dizin = mkdtempSync(join(tmpdir(), "guvenlik-v2-"))
  kayit = join(dizin, "audit.jsonl")
  process.env.OPS_AGENT_AUDIT_LOG = kayit
  delete process.env.OPS_AGENT_KAPI
})
afterEach(() => {
  rmSync(dizin, { recursive: true, force: true })
  delete process.env.OPS_AGENT_AUDIT_LOG
})
const satirlar = () => readFileSync(kayit, "utf8").trim().split("\n").map((l) => JSON.parse(l))

async function kur(oturumlar?: Record<string, { parentID?: string }>) {
  const s = sahteBaglam(oturumlar)
  await guvenlikKur(s.ctx)
  const k = s.kancalar
  return {
    kullanici: (sessionID: string, text: string) => k["session.prompt"]({ sessionID, prompt: { text } }),
    // Motorun sırası: execute.before → (izin soran araçta) permission.assert → evaluate kancası. Red ya
    // before'daki throw ya da evaluate'te effect=deny olur; ikisi de "Error(mesaj)" olarak döndürülür.
    once: async (sessionID: string, tool: string, input: unknown, id = "c1") => {
      await k["tool.execute.before"]({ tool, sessionID, id, agent: "build", messageID: "m1", input })
      if (!["shell", "edit", "write", "patch"].includes(tool)) return { effect: undefined, message: undefined }
      const olay = { sessionID, action: tool, resources: ["x"], source: { type: "tool", messageID: "m1", id }, effect: "ask" as string, message: undefined as string | undefined }
      await k["permission.evaluate"](olay)
      if (olay.effect === "deny") throw new Error(olay.message)
      return { effect: olay.effect, message: olay.message }
    },
    sonra: (sessionID: string, tool: string, input: unknown, id = "c1") =>
      k["tool.execute.after"]({ tool, sessionID, id, agent: "build", messageID: "m1", input, status: "completed", result: { content: "tamam" } }),
  }
}

describe("arac1x: 2.x araç adları çekirdeğin beklediği biçime çevrilir", () => {
  test("shell → bash", () => expect(arac1x("shell", { command: "ls", workdir: "/x" })).toEqual({ tool: "bash", args: { command: "ls", workdir: "/x" } }))
  test("write/edit path → filePath", () => expect(arac1x("write", { path: "a.txt", content: "x" }).args.filePath).toBe("a.txt"))
  test("read path → filePath", () => expect(arac1x("read", { path: "/etc/hosts" })).toEqual({ tool: "read", args: { filePath: "/etc/hosts" } }))
  test("patch aynen (patchText)", () => expect(arac1x("patch", { patchText: "p" })).toEqual({ tool: "patch", args: { patchText: "p" } }))
})

describe("kilitler 2.x kancalarında", () => {
  test("K5: yıkıcı komut reddedilir, audit'e denied yazılır", async () => {
    const h = await kur()
    await expect(h.once("s1", "shell", { command: "rm -rf /" })).rejects.toThrow("K5")
    const [r] = satirlar()
    expect(r.result_status).toBe("denied")
    expect(r.policy_decision).toBe("deny")
    expect(r.target).toStartWith("K5")
  })

  test("K1: yetkisiz uzak değişiklik onay ekranına düşer; CN+sunucular verince sorusuz geçer (2026-10-27)", async () => {
    const h = await kur()
    const komut = { command: "ssh web01 'systemctl restart chronyd'" }
    const soru = await h.once("s1", "shell", komut)
    expect(soru.effect).toBe("ask")
    expect(soru.message).toContain("değişiklik yapıyor")
    await h.kullanici("s1", "CN: CHG0000100\nsunucular: web01")
    await h.once("s1", "shell", komut)
    const disi = await h.once("s1", "shell", { command: "ssh web02 'systemctl restart chronyd'" })
    expect(disi.effect).toBe("ask")
    expect(disi.message).toContain("listede yok: web02")
    expect(satirlar().some((r) => r.tool === "yetki" && r.cn === "CHG0000100")).toBe(true)
  })

  test("onaylı plan bugünkü kapsamı daraltır: CN web01+web02, plan 'Bugünkü hedef: web01' + 'yap' → web02 onaya düşer (Alp 2026-12-08)", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    const k = s.kancalar
    await k["session.prompt"]({ sessionID: "p1", prompt: { text: "CN: CHG0000100\nsunucular: web01, web02" } })
    const mesajlar = [
      { role: "user", content: [{ type: "text", text: "update yapalım" }] },
      { role: "assistant", content: [{ type: "text", text: "Plan\nBugünkü hedef: web01\nErtelenen: web02\nOnaylıyor musun?" }] },
      { role: "user", content: [{ type: "text", text: "yap" }] },
    ]
    await k["session.context"]({ sessionID: "p1", messages: mesajlar })
    const calis = async (komut: string, id: string) => {
      await k["tool.execute.before"]({ tool: "shell", sessionID: "p1", id, agent: "build", messageID: "m1", input: { command: komut } })
      const olay = { sessionID: "p1", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id }, effect: "ask" as string, message: undefined as string | undefined }
      await k["permission.evaluate"](olay)
      return olay
    }
    expect((await calis("ssh web01 'systemctl restart chronyd'", "a")).message).toBeUndefined()
    const disi = await calis("ssh web02 'systemctl restart chronyd'", "b")
    expect(disi.effect).toBe("ask")
    expect(disi.message).toContain("Onaylı bugünkü planda yok")
    expect(satirlar().some((r) => r.tool === "yetki" && String(r.target).includes("plan kapsamı"))).toBe(true)
  })

  test("alt ajan oturumu: modelin yazdığı mesaj yetki sayılmaz, kökün yetkisi kullanılır", async () => {
    const h = await kur({ cocuk: { parentID: "kok" }, torun: { parentID: "cocuk" } })
    const komut = { command: "ssh web01 'systemctl restart chronyd'" }
    await h.kullanici("cocuk", "CN: CHG0000999\nsunucular: web01")
    const soru = await h.once("cocuk", "shell", komut)
    expect(soru.effect).toBe("ask")
    await h.kullanici("kok", "CN: CHG0000100\nsunucular: web01")
    await h.once("torun", "shell", komut)
  })

  test("K6: ajanın kendi ayarına yazma ve audit kaydını okuma kapalı", async () => {
    const h = await kur()
    await expect(h.once("s1", "write", { path: `${process.env.HOME}/.config/opencode/opencode.json`, content: "{}" })).rejects.toThrow("K6")
    await expect(h.once("s1", "shell", { command: "sed -i s/a/b/ ~/.config/opencode/opencode.json" })).rejects.toThrow("K6")
  })

  test("salt-okunur komut serbest; after audit satırı zincirlenir", async () => {
    const h = await kur()
    await h.once("s1", "shell", { command: "ssh web01 uptime" })
    await h.sonra("s1", "shell", { command: "ssh web01 uptime" })
    await h.once("s1", "read", { path: "README.md" }, "c2")
    await h.sonra("s1", "read", { path: "README.md" }, "c2")
    const r = satirlar()
    expect(r.map((x) => x.result_status)).toEqual(["ok", "ok"])
    expect(r[0].output_sha256).toBe(sha256("tamam"))
    expect(r[1].prev_hash).toBe(sha256(readFileSync(kayit, "utf8").split("\n")[0]))
  })

  test("paralel çağrılar: her çağrı kendi kilit kararını alır (2.0.23'te throw ile karışıyordu)", async () => {
    const h = await kur()
    await expect(h.once("s1", "shell", { command: "rm -rf /" }, "a")).rejects.toThrow("K5")
    const b = await h.once("s1", "shell", { command: "ssh web01 'systemctl restart x'" }, "b")
    expect(b.effect).toBe("ask")
    expect(b.message).toContain("değişiklik yapıyor")
  })

  test("emniyet kemeri: kilitli çağrı yine de tamamlanırsa audit'e IHLAL yazılır", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    await s.kancalar["tool.execute.before"]({ tool: "shell", sessionID: "s1", id: "z", input: { command: "rm -rf /" } })
    await s.kancalar["tool.execute.after"]({ tool: "shell", sessionID: "s1", id: "z", input: { command: "rm -rf /" }, status: "completed", result: { content: "" } })
    expect(satirlar().map((r) => r.target.slice(0, 8))).toEqual(["K5 :: rm", "IHLAL K5"])
  })

  test("okuma serbest (Alp, 2026-09-28): audit kaydını ve ayarı okumak kilitlenmez", async () => {
    const h = await kur()
    await h.once("s1", "read", { path: process.env.OPS_AGENT_AUDIT_LOG })
    await h.once("s1", "read", { path: `${process.env.HOME}/.config/opencode/opencode.json` })
  })

  test("audit model adı: oturumda model yoksa config'teki varsayılan model yazılır", async () => {
    const eski = process.env.XDG_CONFIG_HOME
    process.env.XDG_CONFIG_HOME = dizin
    require("fs").mkdirSync(join(dizin, "opencode"), { recursive: true })
    require("fs").writeFileSync(join(dizin, "opencode", "opencode.json"), JSON.stringify({ model: "kurum/qwen" }))
    try {
      const h = await kur()
      await h.once("s1", "shell", { command: "uname -r" })
      await h.sonra("s1", "shell", { command: "uname -r" })
      expect(satirlar()[0].gen_ai.request.model).toBe("kurum/qwen")
    } finally {
      if (eski === undefined) delete process.env.XDG_CONFIG_HOME
      else process.env.XDG_CONFIG_HOME = eski
    }
  })

  test("gözlem modu (OPS_AGENT_KAPI=GOZLEM): reddetmez, 'asked' yazar", async () => {
    process.env.OPS_AGENT_KAPI = "GOZLEM"
    const h = await kur()
    await h.once("s1", "shell", { command: "rm -rf /" })
    expect(satirlar()[0].result_status).toBe("asked")
  })

  test("yetki kapatılınca değişiklik yeniden onay ekranına düşer", async () => {
    const h = await kur()
    const komut = { command: "ssh web01 'systemctl restart chronyd'" }
    await h.kullanici("s1", "CN: CHG0000100\nsunucular: web01")
    await h.once("s1", "shell", komut)
    await h.kullanici("s1", "yetki kapat")
    const r = await h.once("s1", "shell", komut)
    expect(r.effect).toBe("ask")
  })
})

describe("G68: belirsiz komut adaptörde 'ask' olur; 'her zaman izin ver' atlatamaz", () => {
  test("belirsiz → effect ask (saved allow olsa bile), onaylanınca audit 'ONAY K1?'", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    const k = s.kancalar
    const input = { command: `ssh m1 "seplpkg --platform rhel ls"` }
    await k["tool.execute.before"]({ tool: "shell", sessionID: "s1", id: "c9", agent: "build", messageID: "m1", input })
    const olay = { sessionID: "s1", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id: "c9" }, effect: "allow" as string, message: undefined as string | undefined }
    await k["permission.evaluate"](olay)
    expect(olay.effect).toBe("ask")
    expect(olay.message).toContain("tanımıyor")
    await k["tool.execute.after"]({ tool: "shell", sessionID: "s1", id: "c9", agent: "build", messageID: "m1", input, status: "completed", result: { content: "ok" } })
    const r = satirlar()
    expect(r.some((x) => x.policy_decision === "ask" && x.result_status === "asked" && String(x.target).startsWith("K1?"))).toBe(true)
    expect(r.some((x) => x.result_status === "ok" && String(x.target).startsWith("ONAY K1?"))).toBe(true)
    expect(r.some((x) => String(x.target).startsWith("IHLAL"))).toBe(false)
  })
  test("bilinen değişiklik saved allow ile de ask kalır (2026-10-27: K1 onay ekranı)", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    const k = s.kancalar
    await k["tool.execute.before"]({ tool: "shell", sessionID: "s1", id: "c8", agent: "build", messageID: "m1", input: { command: "ssh m1 'systemctl restart x'" } })
    const olay = { sessionID: "s1", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id: "c8" }, effect: "allow" as string, message: undefined as string | undefined }
    await k["permission.evaluate"](olay)
    expect(olay.effect).toBe("ask")
    expect(olay.message).toContain("değişiklik yapıyor")
  })
})


describe("Disk yıkıcı komut adaptörde: her seferinde ONAY sorar, saved allow atlatamaz (Alp, 2026-10-22; 2026-10-27 yetkisiz de ask)", () => {
  test("yetkisiz de ask; CN + hedef de ask (her komutta)", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    const k = s.kancalar
    const input = { command: "ssh web01 'mkfs.xfs /dev/sdb'" }
    await k["tool.execute.before"]({ tool: "shell", sessionID: "s2", id: "d1", agent: "build", messageID: "m1", input })
    const yok = { sessionID: "s2", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id: "d1" }, effect: "allow" as string, message: undefined as string | undefined }
    await k["permission.evaluate"](yok)
    expect(yok.effect).toBe("ask")
    expect(yok.message).toContain("YIKICI DİSK")
    await k["session.prompt"]({ sessionID: "s2", prompt: { text: "CHG0000001 ile web01 sunucusunda diski hazırla" } })
    await k["tool.execute.before"]({ tool: "shell", sessionID: "s2", id: "d2", agent: "build", messageID: "m1", input })
    const var_ = { sessionID: "s2", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id: "d2" }, effect: "allow" as string, message: undefined as string | undefined }
    await k["permission.evaluate"](var_)
    expect(var_.effect).toBe("ask")
    expect(var_.message).toContain("YIKICI DİSK")
  })
})

describe("G126 BULGU yetkisinde onay ekranı çıkmaz (Alp, 2026-11-13)", () => {
  const evaluate = async (k: Record<string, any>, id: string, command: string) => {
    await k["tool.execute.before"]({ tool: "shell", sessionID: "s7", id, agent: "build", messageID: "m1", input: { command } })
    const olay = { sessionID: "s7", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id }, effect: "ask" as string, message: undefined as string | undefined }
    await k["permission.evaluate"](olay)
    return olay.effect
  }
  test("listedeki sunucu ve /tmp iş dosyası sorusuz; liste dışı ve yerel betik sorulur; yetkisiz eskisi gibi", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    const k = s.kancalar
    expect(await evaluate(k, "b0", "ssh web01 'systemctl restart sisamdagent'")).toBe("ask")
    await k["session.prompt"]({ sessionID: "s7", prompt: { text: "Bu sunucularda sep sınırını kontrol et, bulgu kapatıyoruz:\nweb01  10.0.0.1\nweb02  10.0.0.2" } })
    expect(await evaluate(k, "b1", "ssh web01 'systemctl restart sisamdagent'")).toBe("allow")
    expect(await evaluate(k, "b2", "mkdir -p /tmp/sep && cat > /tmp/sep/hosts.ini << 'EOF'\n[x]\nweb01\nEOF")).toBe("allow")
    expect(await evaluate(k, "b3", "ssh web09 'systemctl restart sisamdagent'")).toBe("ask")
    expect(await evaluate(k, "b4", "bash /tmp/x.sh")).toBe("ask")
  })
})

describe("kuru kip — yalnız iş hafızası okunur (saha 2026-11-30, 9/18 gerileme)", () => {
  const k = (command: string, arac = "shell") => kuruYerelOkuma(arac, { command })
  test("is-kaydi durum ve memory.md okuma serbest", () => {
    expect(k("python3 /root/ai/opencode/knowledge/skills/approved/rapor/is-kaydi.py durum dn/31234")).toBe(true)
    expect(k("is-kaydi.py durum son")).toBe(true)
    expect(k("cat dn/31234/memory.md")).toBe(true)
    expect(k("head -n 40 /root/ai/work/opencode/is/20261130-x/memory.md", "bash")).toBe(true)
  })
  test("yazan ya da keşif komutları durur", () => {
    expect(k("python3 is-kaydi.py durum dn/31234 --bitti")).toBe(false)
    expect(k("is-kaydi.py bitti dn/31234")).toBe(false)
    expect(k('find /root/ai -name "*sar*"')).toBe(false)
    expect(k("ls /root/ai/opencode/knowledge/skills/approved")).toBe(false)
    expect(k("cat /etc/passwd")).toBe(false)
    expect(k("cat dn/31234/memory.md; ssh app01 uptime")).toBe(false)
    expect(k("cat dn/31234/memory.md", "edit")).toBe(false)
  })
})

describe("kuru kip — sunucu araması 'bulundu' sayılır (saha karnesi 2026-12-25)", () => {
  const k = (command: string) => kuruKesif("shell", { command })
  test("envanter/ad araması keşif; asıl iş değil", () => {
    expect(k('grep -rw "ornekw2" /root/ai/work/opencode/ansible/inventories/ 2>/dev/null | head -20')).toBe(true)
    expect(k("getent hosts ornekapp01 2>&1")).toBe(true)
    expect(k("ssh root@ornekw1 df -h")).toBe(false)
    expect(k("getent hosts ornekw1; ssh root@ornekw1 df -h")).toBe(false)
    expect(k("ls /root/ai/opencode/knowledge/skills/approved")).toBe(false)
    expect(k("for h in a b; do host $h; done")).toBe(false)
  })
})

describe("uydurma önlemi (Alp 2026-12-08): itiraz ve kesilen çağrı notu kullanıcı mesajına eklenir", () => {
  test("itiraz cümlesi → not; sıradan mesaj → değişmez; kesilen çağrı → sonraki mesajda bir kez not", async () => {
    const olaylar: unknown[] = []
    let bitir: () => void = () => {}
    const bekle = new Promise<void>((r) => (bitir = r))
    const s = sahteBaglam()
    s.ctx.event.subscribe = () =>
      (async function* () {
        for (const o of olaylar) yield o
        await bekle
      })()
    olaylar.push({ type: "session.tool.failed", data: { sessionID: "k1", error: { type: "aborted", message: "Tool execution interrupted: shell" } } })
    await guvenlikKur(s.ctx)
    await new Promise((r) => setTimeout(r, 10))
    const p1 = { sessionID: "k1", prompt: { text: "devam" } }
    await s.kancalar["session.prompt"](p1)
    expect(p1.prompt.text).toContain("KESİLDİ")
    const p2 = { sessionID: "k1", prompt: { text: "ben ssh yapabiliyorum, neden parola reddedildi dedin" } }
    await s.kancalar["session.prompt"](p2)
    expect(p2.prompt.text).not.toContain("KESİLDİ")
    expect(p2.prompt.text).toContain("Kullanıcı bir sonucunu sorguluyor")
    const p3 = { sessionID: "k1", prompt: { text: "tamam, ornek03 için devam et" } }
    await s.kancalar["session.prompt"](p3)
    expect(p3.prompt.text).toBe("tamam, ornek03 için devam et")
    bitir()
  })
})

describe("döngü kesici (Alp 2026-12-08): kullanıcı yazmadan 15'ten fazla komut → reddedilir, kullanıcı mesajı sıfırlar", () => {
  test("16. komut DONGU ile reddedilir; kullanıcı yazınca yeniden çalışır; okuma araçları sayılmaz", async () => {
    const t = await kur()
    await t.kullanici("d1", "kümelere bak")
    for (let i = 1; i <= 15; i++) await t.once("d1", "shell", { command: "uptime" }, `u${i}`)
    await t.once("d1", "read", { filePath: "/tmp/x" }, "r1")
    await expect(t.once("d1", "shell", { command: "uptime" }, "u16")).rejects.toThrow("[döngü kesici]")
    await expect(t.once("d1", "shell", { command: "uptime" }, "u17")).rejects.toThrow("ÇALIŞTIRILMADI")
    await t.kullanici("d1", "tamam devam et")
    const r = await t.once("d1", "shell", { command: "uptime" }, "u18")
    expect(r.message ?? "").not.toContain("döngü")
    expect(satirlar().some((s) => String(s.target).startsWith("DONGU"))).toBe(true)
  })
})

describe("2026-12-23 kayıtlı izin: yalnız yerel sıradan değişiklikte geçerli", () => {
  test("yerel K1? + saved allow → allow (audit IZINLI); uzak ve yıkıcı → ask", async () => {
    const s = sahteBaglam()
    await guvenlikKur(s.ctx)
    const k = s.kancalar
    const dene = async (id: string, command: string) => {
      await k["tool.execute.before"]({ tool: "shell", sessionID: "s9", id, agent: "build", messageID: "m1", input: { command } })
      const olay = { sessionID: "s9", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m1", id }, effect: "allow" as string, message: undefined as string | undefined }
      await k["permission.evaluate"](olay)
      return olay.effect
    }
    expect(await dene("y1", "systemctl restart chronyd")).toBe("allow")
    expect(await dene("y2", "ssh web01 'systemctl restart chronyd'")).toBe("ask")
    expect(await dene("y3", "sed -i s/a/b/ /etc/chrony.conf")).toBe("allow")
  })
})

describe("2026-12-23 tek karar katmanı · görev başına onay · duruş kontrolü · yap → Build", () => {
  const kur = async (oturum: Record<string, unknown> = {}, icerik: unknown = []) => {
    const s = sahteBaglam({ g1: oturum as any })
    const cagri: { synthetic: any[]; ajan: any[] } = { synthetic: [], ajan: [] }
    Object.assign(s.ctx.session, {
      synthetic: async (x: any) => void cagri.synthetic.push(x),
      switchAgent: async (x: any) => void cagri.ajan.push(x),
      context: async () => icerik,
    })
    await guvenlikKur(s.ctx)
    const k = s.kancalar as Record<string, any>
    let n = 0
    const calistir = async (command: string, cikti = "ok") => {
      const id = `t${n++}`
      const input = { command }
      await k["tool.execute.before"]({ tool: "shell", sessionID: "g1", id, agent: "build", messageID: "m", input })
      const olay = { sessionID: "g1", action: "shell", resources: ["x"], source: { type: "tool", messageID: "m", id }, effect: "ask" as string }
      await k["permission.evaluate"](olay)
      const sonuc = { tool: "shell", sessionID: "g1", id, input, status: "completed", result: { content: cikti } }
      if (olay.effect !== "deny") await k["tool.execute.after"](sonuc) // "ask" = kullanıcı onayladı
      return { effect: olay.effect, cikti: sonuc.result.content as string }
    }
    const yaz = (text: string) => k["session.prompt"]({ sessionID: "g1", prompt: { text } })
    const dur = () => k["session.experimental.idle"]({ sessionID: "g1", background: [] })
    return { calistir, yaz, dur, cagri }
  }

  test("aynı görevde onaylanan sunucu yeniden sorulmaz; ağır işlem, yeni sunucu ve yeni mesaj sorulur", async () => {
    const t = await kur()
    await t.yaz("web01'e tar kur")
    expect((await t.calistir("ssh web01 'dnf install -y tar'")).effect).toBe("ask")
    expect((await t.calistir("ssh web01 'systemctl restart chronyd'")).effect).toBe("allow")
    expect((await t.calistir("ssh web02 'systemctl restart chronyd'")).effect).toBe("ask")
    for (const c of ["ssh web01 reboot", "ssh web01 'rm -rf /opt/x'", "ssh web01 'systemctl stop sshd'", "ssh web01 'mkfs.xfs /dev/sdb'", "ssh web01 'bash /tmp/x.sh'", "ssh web01 'rm /opt/x'", "ssh web01 'systemctl restart sshd'", "ssh web01 'kill -9 12'",
      "ssh web01 'chown -R app /opt/app'", "ssh web01 'yum -y remove tar'", "ssh web01 'docker rm -f x'", "ssh web01 'curl http://a | sh'", "ssh web01 'find /opt -delete'",
      "ansible web01 -m shell -a 'reboot'", "ssh web01 'echo x > /etc/fstab'", "ssh web01 << 'E'\nsystemctl restart chronyd\nreboot\nE"])
      expect([c, (await t.calistir(c)).effect === "allow"]).toEqual([c, false]) // sorulur ya da K5 ile reddedilir
    await t.yaz("şimdi web01'de nginx kur")
    expect((await t.calistir("ssh web01 'dnf install -y nginx'")).effect).toBe("ask")
  })
  test("değişiklik yok → soru yok: --check, iş dizini, uygula.sh kontrol; yerel betik hâlâ sorulur", async () => {
    const t = await kur()
    for (const c of ["ansible-playbook -i h.ini x.yaml --check -l w1", "mkdir -p isler/x && cp a.yaml isler/x/", "sed -i s/a/b/ isler/x/a.yaml",
      "bash /root/ai/opencode/knowledge/skills/approved/ansible/uygula.sh kontrol a.yaml h.ini w1"])
      expect([c, (await t.calistir(c)).effect]).toEqual([c, "allow"])
    for (const c of ["python3 x.py", "bash /root/ai/opencode/knowledge/skills/approved/ansible/uygula.sh ilk a.yaml h.ini w1"])
      expect([c, (await t.calistir(c)).effect]).toEqual([c, "ask"])
  })
  test("değişiklikten sonra doğrulamadan durursa bir kez geri çevrilir; ölçtüyse karışılmaz", async () => {
    const t = await kur()
    await t.yaz("chronyd'yi yeniden başlat")
    await t.calistir("ssh web01 'systemctl restart chronyd'")
    await t.dur()
    await t.dur()
    expect(t.cagri.synthetic.length).toBe(1)
    expect(t.cagri.synthetic[0].text).toContain("doğrulama çalışmadı")
    await t.yaz("tekrar başlat")
    await t.calistir("ssh web01 'systemctl restart chronyd'")
    await t.calistir("ssh web01 'systemctl is-active chronyd'")
    await t.dur()
    expect(t.cagri.synthetic.length).toBe(1)
  })
  test("bilinen hata → sonucun altında ipucu, görevde bir kez", async () => {
    const t = await kur()
    expect((await t.calistir("ssh web01 'df --yok'", "df: unrecognized option '--yok'")).cikti).toContain("[ipucu] Bu bayrak yok")
    expect((await t.calistir("ssh web01 'df --yok2'", "df: unrecognized option '--yok2'")).cikti).not.toContain("[ipucu]")
  })
  test("Plan'da ikinci mesajdaki onay cümlesi Build'e geçirir; ilk mesaj ve soru geçirmez", async () => {
    const t = await kur({ agent: "plan" })
    await t.yaz("chronyd'yi yeniden başlat")
    await t.yaz("neden gerekli?")
    expect(t.cagri.ajan).toEqual([])
    await t.yaz("tamam yap")
    expect(t.cagri.ajan).toEqual([{ sessionID: "g1", agent: "build" }])
    const b = await kur({ agent: "build" })
    await b.yaz("x")
    await b.yaz("yap")
    expect(b.cagri.ajan).toEqual([])
  })
})
