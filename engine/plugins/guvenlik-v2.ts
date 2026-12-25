// guvenlik-v2.ts — opencode 2.x güvenlik + audit adaptörü (ADR-0005). 1.x karşılığı audit-log.ts 2026-10-28'de kaldırıldı.
// Çekirdek değişmedi: kilitler ./lib/kilit.ts (K1/K5/K6), audit/yetki ./lib/denetim.ts.
//
// 2.x kancaları (2026-10-05, opencode 2.0.23 ile deneyle doğrulandı):
//   session "prompt"       → K1 yetki satırı (CN/KURULUM/KRİZ). YALNIZ kök oturum: alt ajan oturumunun ilk
//                            mesajını model yazar (core tool/plugin/subagent.ts), oradan yetki okunmaz;
//                            alt oturum kök oturumun yetkisini kullanır.
//   tool "execute.before"  → kilit kararı. İzin soran araçlarda (shell/edit/write/patch) karar saklanır ve
//   permission "evaluate"  → aynı çağrının (source.id) izin değerlendirmesinde effect=deny + mesaj olur:
//                            izin sorulmadan önce, kullanıcının "her zaman izin ver" onayı açamaz; model çağrı
//                            başına doğru mesajı görür. (execute.before'da throw da engelliyor ama paralel
//                            çağrılarda 2.0.23 hatayı karıştırıyor: K1 çağrısına K5 mesajı gitti — deney.)
//                            İzin sormayan araçlarda (read/grep/glob) throw kullanılır.
//   tool "execute.after"   → audit satırı.
// 1.x'teki guard.ts 2.x'te YOK: 2.x shell iznini alt komut başına değerlendiriyor ("ls; cp a b" → cp "sor";
// $(...) içi de ayrı komut) — guard'ın kapattığı allowlist açığı upstream'de kapalı (2026-10-05 deneyi).
//
// Çalışma zamanı bağımlılığı yok: tipler yerel (aşağıda), içe aktarımlar yalnız Node çekirdeği + ./lib.
import { spawnSync } from "child_process"
import { appendFileSync, existsSync, readFileSync } from "fs"
import { homedir } from "os"
import { basename, dirname, isAbsolute, join } from "path"
import { deriveTarget, truncate } from "./lib/maskele"
import { bulguOnaysizKomut, kesinOkuma, kilitDenetle, onaysizYetki, planKapsami, yerelIsKomutu } from "./lib/kilit"
import type { KilitKarari, Yetki } from "./lib/kilit"
import { calismaKoku, disDizinNotu, hafizaEki, isYoluBul, yapilanEkle } from "./lib/hafiza"
import { PLAN_AJANI, dogrulamaMi, kopyaKurulumKarari, planModuKarari, uygulaKontrol } from "./lib/plan"
import { durusNotu, onayCumlesi } from "./lib/durus"
import { ipucuBul } from "./lib/ipucu"
import { beceriSec, haritaOku } from "./lib/yonlendir"
import { itirazEki, kesilenArac, kesilenEki, DONGU_ESIK, donguMesaji, baglamBoyutu, uzunOturumEki } from "./lib/itiraz"
import { STALE_PENDING_MS, beceriCommit, denetimYazici, oneriyleTamamla, planHedefiIsle, sha256, sonAsistanMetni, sonKullaniciMetni, yetkiIsle, yetkiSakla, yetkiYukle } from "./lib/denetim"

// Kanıtsız "bitti" izlemesinde değişiklik sayılan fiiller (modül düzeyinde: guvenlikKur içindeki return'den sonra tanımlanırsa TDZ hatası)
const DEGISIKLIK_FIILI = /\b(systemctl\s+(start|stop|restart|reload|enable|disable|mask)|dnf\s+(-y\s+)?(install|remove|erase|update|upgrade|downgrade)|yum\s+(-y\s+)?(install|remove|update)|rpm\s+-[iUFe]|ansible-playbook(?![^|;]*(--check|--syntax-check|--list-hosts|\s-C\b))|sed\s+-i|nmcli\s+(con|connection)\s+(mod|modify|up|down|add|delete)|mdadm\s+--(create|grow|add|remove)|mkfs|lvextend|lvcreate|xfs_growfs|resize2fs|(u)?mount\s|subscription-manager\s+(register|repos|attach)|useradd|usermod|chmod|chown|reboot|sysctl\s+-w|update-ca-trust|ipa-client-install|uygula\.sh\s+(ilk|kalan))\b|(^|[\s;&|"'])(cp|mv|rm|tee|install|ln|rsync|scp)\s|>\s*\/(etc|opt|usr|var|models|root)\//

// --- 2.x eklenti bağlamının kullandığımız kadarı (@opencode/plugin promise API) ---
interface AracOncesi {
  tool: string
  readonly sessionID: string
  readonly agent?: string // 2.6.x: çağrıyı yapan ajan ("plan" / "build" …)
  readonly id: string
  input: unknown
}
type AracSonrasi = { readonly tool: string; readonly sessionID: string; readonly id: string; readonly input: unknown; readonly agent?: string } & (
  | { readonly status: "completed"; result: { content?: unknown; output?: unknown } }
  | { readonly status: "error"; error: { message?: string } }
)
interface IzinDegerlendirme {
  readonly sessionID: string
  readonly action: string
  readonly source?: { readonly type: string; readonly id: string }
  effect: string
  message?: string
}
interface Baglam {
  readonly location: { readonly directory: string; readonly project?: { readonly directory?: string } }
  readonly event: {
    subscribe(options?: { readonly signal?: AbortSignal }): AsyncIterable<unknown>
  }
  readonly tool: {
    hook(ad: "execute.before", cb: (e: AracOncesi) => Promise<void> | void): Promise<unknown>
    hook(ad: "execute.after", cb: (e: AracSonrasi) => Promise<void> | void): Promise<unknown>
  }
  readonly permission: { hook(ad: "evaluate", cb: (e: IzinDegerlendirme) => Promise<void> | void): Promise<unknown> }
  readonly session: {
    // prompt.skills: motorun kendi beceri iliştirme alanı (core session/prompt.ts materialize)
    hook(ad: "prompt", cb: (e: { readonly sessionID: string; prompt: { text: string; skills?: Array<{ id: string }> } }) => Promise<void> | void): Promise<unknown>
    // oturum durmadan hemen önce; burada eklenen synthetic mesaj aynı koşuda işlenir (plugin/effect/session.ts SessionIdle)
    hook(ad: "experimental.idle", cb: (e: { readonly sessionID: string; readonly background: ReadonlyArray<unknown> }) => Promise<void> | void): Promise<unknown>
    synthetic?(input: { sessionID: string; text: string; description?: string }): Promise<unknown>
    switchAgent?(input: { sessionID: string; agent: string }): Promise<unknown>
    context?(input: { sessionID: string }): Promise<unknown>
    // G98: her model isteğinden önce; messages = modele giden konuşma (plugin/effect/session.ts SessionContext)
    hook(
      ad: "context",
      cb: (e: { readonly sessionID: string; messages: ReadonlyArray<{ role?: string; content?: unknown }> }) => Promise<void> | void,
    ): Promise<unknown>
    get(input: { sessionID: string }): Promise<{ parentID?: string; model?: unknown; agent?: string } | undefined>
  }
}

function silinenOturum(event: unknown): string | undefined {
  if (typeof event !== "object" || event === null) return
  const value = event as { type?: unknown; data?: unknown }
  if (value.type !== "session.deleted" || typeof value.data !== "object" || value.data === null) return
  const data = value.data as { sessionID?: unknown }
  return typeof data.sessionID === "string" ? data.sessionID : undefined
}

// 2.x araç adı/girdisi → çekirdeğin (1.x adları) beklediği biçim. Çekirdek tek kaynak kalsın diye burada çevrilir.
export function arac1x(tool: string, input: unknown): { tool: string; args: Record<string, unknown> } {
  const g = (typeof input === "object" && input !== null ? input : {}) as Record<string, unknown>
  if (tool === "shell") return { tool: "bash", args: { command: g.command, workdir: g.workdir } }
  if (tool === "edit" || tool === "write") return { tool, args: { ...g, filePath: g.path } }
  if (tool === "read") return { tool, args: { filePath: g.path } }
  return { tool, args: g }
}

// Bu araçlar çalışmadan önce permission.assert çağırır (core tool/plugin/{shell,edit,write,patch}.ts).
const IZIN_SORAN = new Set(["shell", "edit", "write", "patch"])
// Kuru kipte YALNIZ bunlar çalışır (izin listesi — MCP/subagent/automation vb. dahil geri kalan her araç durdurulur).
const KURU_SERBEST = new Set(["read", "grep", "glob", "list", "skill", "todowrite", "question"])
// Kuru kipte çalışan kabuk komutu YALNIZ iş hafızasını okur: `is-kaydi.py durum <iş>` (yazan bayraksız) ya da `cat|head|tail <…>/memory.md`.
// Saha 2026-11-30: is-kaydi durum duruyordu, model hafızayı okuyamadı (513a976be1 genel cat/ls/find açtı) → ama genel okuma serbest
// kalınca model `find /root/ai …` ile keşfe dalıp 8 çağrı sınırını aştı (9/18 gerileme). Dosya okuma için read/grep/glob zaten serbest.
const KURU_HAFIZA = [
  /^\s*(python3\s+)?\S*\/?is-kaydi\.py\s+durum\s+[\w./~-]+\s*$/,
  /^\s*(cat|head|tail)(\s+-n\s*\d+)?\s+[\w./~-]*memory\.md\s*$/,
]
export function kuruYerelOkuma(arac: string, girdi: unknown): boolean {
  if (arac !== "shell" && arac !== "bash") return false
  const komut = (girdi as { command?: unknown } | undefined)?.command
  return typeof komut === "string" && KURU_HAFIZA.some((d) => d.test(komut))
}
// Sunucuyu bulma (envanter/kurumsal bilgi araması, ad çözümleme): kuru kipte cevapsız kalınca model orada duruyor, asıl komut hiç ölçülemiyordu
// (saha karnesi 2026-12-25: 32 kalanın 12'si `grep … inventories/` ile bitti). Çalıştırılmaz; "bulundu" sayılır, iki kez.
const KURU_KESIF = /^\s*(?:(?:grep|find|ls|cat|head)\b.*(?:inventor|kurumsal|hosts[^ ]*\.ini)|ansible-inventory\b|getent\s+hosts\b|host\s|nslookup\s|dig\s)/i
export function kuruKesif(arac: string, girdi: unknown): boolean {
  const komut = (girdi as { command?: unknown } | undefined)?.command
  return (arac === "shell" || arac === "bash") && typeof komut === "string" && KURU_KESIF.test(komut) && !/\bssh\b|\bansible(-playbook)?\s/.test(komut)
}
let kuruKesifSayac = 0
let kuruSayac = 0 // ADR-0008 kuru kip: süreç başına çağrı sayısı (davranış testinde her senaryo ayrı süreç)

const modelAdi = (m: unknown) => {
  if (typeof m !== "object" || m === null) return undefined
  const r = m as { providerID?: unknown; modelID?: unknown; id?: unknown }
  const id = r.modelID ?? r.id
  return typeof r.providerID === "string" && typeof id === "string" ? `${r.providerID}/${id}` : undefined
}

// Oturum modeli açıkça seçilmemişse session.get model alanını boş döndürür (2.0.23) — audit için config'teki
// varsayılan model kullanılır (1.x adaptörü de config'ten alıyordu).
const ayarDizini = () => join(process.env.XDG_CONFIG_HOME ?? join(homedir(), ".config"), "opencode")
function ayarDegeri(ad: string): string | undefined {
  try {
    const m = JSON.parse(readFileSync(join(ayarDizini(), "opencode.json"), "utf8"))[ad]
    return typeof m === "string" ? m : undefined
  } catch {
    return undefined
  }
}
const varsayilanModel = () => ayarDegeri("model")
const kuruluBeceri = (ad: string) => existsSync(join(ayarDizini(), "skills", ad, "SKILL.md"))

/** Oturum içeriğinden son asistan metni (session.context → mesaj listesi; biçim: content dizisi {type:"text", text}). */
export function sonCevap(icerik: unknown): string {
  const liste = Array.isArray(icerik) ? icerik : ((icerik as { data?: unknown } | undefined)?.data ?? [])
  if (!Array.isArray(liste)) return ""
  for (let i = liste.length - 1; i >= 0; i--) {
    const m = liste[i] as { type?: string; role?: string; content?: unknown; text?: unknown }
    if (m?.type !== "assistant" && m?.role !== "assistant") continue
    if (typeof m.text === "string") return m.text
    if (typeof m.content === "string") return m.content
    if (Array.isArray(m.content)) return m.content.filter((x) => x?.type === "text" && typeof x.text === "string").map((x) => x.text).join("\n")
  }
  return ""
}

// Görev başına onayın kapsamadığı ağır işlemler: bunlar her seferinde sorulur (motor politikası experimental.tool.auto ile aynı ruh).
const AGIR = new RegExp([
  /\b(mkfs(\.\w+)?|wipefs|dd|sgdisk|parted|fdisk|blkdiscard|shred|truncate|(lv|vg|pv)(remove|reduce)|reboot|shutdown|poweroff|halt|init|telinit|kexec)\b/,
  /\b(userdel|usermod|groupdel|passwd|chpasswd|visudo|kill|pkill|killall|iptables|nft|nmcli|ifdown|firewall-cmd|setenforce)\b/,
  /\brm\b|\s-delete\b|\bch(mod|own)\s+(\S+\s+)*-\w*R|\bmdadm\s+--(create|zero-superblock|stop|fail|remove|assemble)|\bmdadm\s+-[CSfrA]\b/,
  /\bsystemctl\s+(-\S+\s+)*(stop|disable|mask|kill|isolate|(re)?start\s+(\S+\s+)*(sshd|network\S*|NetworkManager))\b|\bservice\s+\S+\s+stop\b/,
  /\b(dnf|yum)\s+(-\S+\s+)*(remove|erase|autoremove|swap|downgrade|history)\b|\brpm\s+-\w*e|--uninstall\b/,
  /\b(kubectl|helm|crictl|docker|podman|nerdctl|ctr|ipa|virsh|qm|leapp)\b/, // küme/konteyner/dizin hizmeti değişikliği tek tek sorulur
  // içeriği komut satırında görünmeyen: betik, playbook, kurucu, uzaktan indirilen kod
  /\bansible-playbook\b|\b(bash|sh|python3?|perl|source|eval)\s|\.\/\S+|\.run\b|\|\s*(ba)?sh\b|\s>\s*\/etc\/(passwd|shadow|fstab|sudoers|ssh)/,
].map((r) => r.source).join("|"))

export async function guvenlikKur(ctx: Baglam) {
  const calismaDizini = ctx.location.directory
  const projeDizini = ctx.location.project?.directory
  // Varsayılan KİLİTLİ (K7). Gözlem modu yalnız insan bilerek OPS_AGENT_KAPI=GOZLEM ile başlatırsa.
  const ENFORCE = process.env.OPS_AGENT_KAPI !== "GOZLEM"
  const yetkiler = new Map<string, Yetki>() // kök sessionID -> yetki
  const kokler = new Map<string, string>() // sessionID -> kök sessionID
  const modeller = new Map<string, string>() // sessionID -> provider/model
  const varsayilan = varsayilanModel()
  const model = (sessionID: string) => modeller.get(sessionID) ?? varsayilan
  const beceriler = new Map<string, { name: string; commit: string | null }>()
  const kararlar = new Map<string, { kilit: string; mesaj: string }>() // sessionID:callID -> kilit kararı
  // G68: kilidin tanımadığı (belirsiz) uzak komut — engel yok, kullanıcıya SORULUR. "Her zaman izin ver" kuralı da
  // bunu atlatamaz: evaluate kancası saved kurallardan SONRA çalışır (core permission.ts) ve effect'i yine "ask" yapar.
  const sorulanlar = new Map<string, KilitKarari & { koruma?: boolean }>()
  // Alp (2026-10-27): "değişiklik yapılmıyor ise komutlar çalıştırılabilir olması lazım" — kilidin kesin okuma saydığı bash komutu
  // onay ekranına düşmez (yalnız "ask" → "allow"; yapılandırmadaki deny çekirdekte bu kancadan önce döner, değişmez).
  const okumalar = new Set<string>()
  const bekleyen = new Map<string, { tool: string; sessionID: string; timestamp: string; startedAt: number; argsHash: string; target: string }>()
  const yaz = denetimYazici({ projeDizini, beceriler: () => [...beceriler.values()] })
  // İş hafızası (lib/hafiza.ts, Alp 2026-11-29): kök sessionID → son kullanılan iş dizini · ilk mesajı hatırlatılan oturumlar
  const isKoku = calismaKoku(calismaDizini)
  const sonIs = new Map<string, string>()
  const hatirlatilan = new Set<string>()
  // Kullanıcının kestiği araç çağrıları (session.tool.failed aborted) → sonraki mesaja "çıktısı yok" notu (lib/itiraz.ts)
  const kesilenler = new Map<string, string[]>()
  const aracSayac = new Map<string, number>() // kök sessionID → son kullanıcı mesajından beri her tür araç çağrısı (duruş kontrolü; beceri yükleme sayılmaz)
  const turKomutlari = new Map<string, string[]>() // kök sessionID → bu mesajda çağrılan kabuk komutları (duruş kontrolü)
  const komutSayac = new Map<string, number>() // kök sessionID → son kullanıcı mesajından beri bash çağrısı (döngü kesici)
  const baglamlar = new Map<string, number>() // kök sessionID → son model isteğindeki bağlam boyutu (karakter; uzun oturum notu)
  const izinliler = new Set<string>() // sessionID:callID — kullanıcının kayıtlı izniyle sorusuz geçen K1? çağrısı (audit etiketi)
  const dogrulanmamis = new Map<string, string>() // kök sessionID → doğrulaması yapılmamış son değişiklik komutu (lib/plan.ts)
  // Kullanıcı mesajı başına durum (prompt kancasında sıfırlanır): son istek metni · görev onayı verilen sunucular · verilen ipuçları · duruş notu verildi mi
  const sonIstek = new Map<string, string>()
  const onayliHedef = new Map<string, Set<string>>()
  const gorevIzinli = new Set<string>() // sessionID:callID — aynı görevde bu sunucu zaten onaylandı
  const verilenIpucu = new Map<string, Set<string>>()
  const durusVerildi = new Set<string>()
  const iliskilen = new Map<string, Set<string>>() // kök sessionID → iliştirilmiş beceriler (oturumda bir kez)
  const harita = (() => {
    try {
      return haritaOku(readFileSync(join(ayarDizini(), "AGENTS.md"), "utf8"))
    } catch {
      return []
    }
  })()
  const uzunUyari = new Map<string, number>() // kök sessionID → son uzun oturum notunun verildiği boyut
  const planUyarildi = new Set<string>() // kök sessionID + iş dizini: "önce plan" hatırlatması bir kez
  const DEFTER = /\b(is-kaydi|is-envanter|is-durum|filo-tablo)\.py\b/ // iş defteri betikleri: hafızaya yazılmaz (kendileri kayıt tutar)

  async function oturum(sessionID: string) {
    try {
      return await ctx.session.get({ sessionID })
    } catch {
      return undefined
    }
  }

  // parentID zincirini köke kadar izler. Okunamazsa güvenli taraf: oturumun kendisi (kendi yetkisi yoksa yetkisiz).
  async function kok(sessionID: string): Promise<string> {
    const bilinen = kokler.get(sessionID)
    if (bilinen) return bilinen
    let simdiki = sessionID
    for (let i = 0; i < 16; i++) {
      const bilgi = await oturum(simdiki)
      const m = modelAdi(bilgi?.model)
      if (m && !modeller.has(simdiki)) modeller.set(simdiki, m)
      if (!bilgi?.parentID) break
      simdiki = bilgi.parentID
    }
    kokler.set(sessionID, simdiki)
    return simdiki
  }

  const yetkiKaydi = (sessionID: string, ozet: string, yetki?: Yetki) =>
    yaz({
      timestamp: new Date().toISOString(),
      sessionID,
      tool: "yetki",
      argsHash: sha256(ozet),
      target: truncate(ozet),
      resultStatus: "ok",
      policyDecision: "allow",
      latencyMs: 0,
      outputSha256: null,
      yetki,
    })

  const eventController = new AbortController()
  void (async () => {
    for await (const event of ctx.event.subscribe({ signal: eventController.signal })) {
      const kesik = kesilenArac(event)
      if (kesik) {
        kesilenler.set(kesik.sessionID, [...(kesilenler.get(kesik.sessionID) ?? []), kesik.mesaj])
        continue
      }
      const sessionID = silinenOturum(event)
      if (!sessionID) continue
      yetkiler.delete(sessionID)
      yetkiSakla(yetkiler, sessionID)
      kesilenler.delete(sessionID)
      komutSayac.delete(sessionID)
      aracSayac.delete(sessionID)
      turKomutlari.delete(sessionID)
      baglamlar.delete(sessionID)
      uzunUyari.delete(sessionID)
      dogrulanmamis.delete(sessionID)
      for (const m of [sonIstek, onayliHedef, verilenIpucu, iliskilen]) m.delete(sessionID)
      durusVerildi.delete(sessionID)
      for (const [id, root] of kokler) {
        if (id === sessionID || root === sessionID) {
          kokler.delete(id)
          modeller.delete(id)
        }
      }
      for (const id of kararlar.keys()) if (id.startsWith(`${sessionID}:`)) kararlar.delete(id)
      for (const id of sorulanlar.keys()) if (id.startsWith(`${sessionID}:`)) sorulanlar.delete(id)
      for (const id of okumalar) if (id.startsWith(`${sessionID}:`)) okumalar.delete(id)
      for (const id of izinliler) if (id.startsWith(`${sessionID}:`)) izinliler.delete(id)
      for (const id of gorevIzinli) if (id.startsWith(`${sessionID}:`)) gorevIzinli.delete(id)
      for (const id of bekleyen.keys()) if (id.startsWith(`${sessionID}:`)) bekleyen.delete(id)
    }
  })().catch((error: unknown) => {
    if (!eventController.signal.aborted) console.error("[guvenlik] oturum silinme olayları izlenemedi:", error)
  })

  await Promise.all([
    ctx.session.hook("prompt", async (e) => {
      const k = await kok(e.sessionID)
      if (k !== e.sessionID) return // alt ajan oturumu: metni model yazdı, yetki sayılmaz
      yetkiYukle(yetkiler, k)
      const ozet = yetkiIsle(yetkiler, k, e.prompt.text ?? "", Date.now(), calismaDizini)
      if (ozet) {
        yetkiSakla(yetkiler, k)
        yetkiKaydi(e.sessionID, ozet, yetkiler.get(k))
      }
      // Uydurma önlemi (Alp 2026-12-08, lib/itiraz.ts): itiraz → "önce komut+çıktı" notu; kesilen çağrı → "çıktısı yok" notu.
      // Yetki ayrıştırmasından SONRA eklenir (not metni yetki sayılmaz).
      aracSayac.delete(k)
      turKomutlari.delete(k)
      komutSayac.delete(k) // döngü kesici: kullanıcı yazdı → sayaç sıfır
      const istek = e.prompt.text ?? ""
      sonIstek.set(k, istek)
      onayliHedef.delete(k) // onay görev başına: yeni mesaj = yeni görev
      verilenIpucu.delete(k)
      durusVerildi.delete(k)
      dogrulanmamis.delete(k)
      // Plan modunda "yap" → Build (Tab gerekmez). İlk mesajda değil: önce plan.
      if (onayCumlesi(istek) && ctx.session.switchAgent) {
        try {
          const planVar = hatirlatilan.has(k) || (ctx.session.context && sonCevap(await ctx.session.context({ sessionID: k }))) // oturum yeniden açıldıysa geçmişten
          if (planVar && ((await oturum(k))?.agent ?? ayarDegeri("default_agent")) === PLAN_AJANI) await ctx.session.switchAgent({ sessionID: k, agent: "build" })
        } catch (h) {
          console.error("[guvenlik] Build'e geçilemedi:", h)
        }
      }
      // İş haritası → beceri mesaja iliştirilir (lib/yonlendir.ts); modelin yüklemeyi unutması artık sonucu değiştirmez
      const beceri = beceriSec(istek, harita, kuruluBeceri)
      const verilmis = iliskilen.get(k) ?? new Set<string>()
      if (beceri && !verilmis.has(beceri) && !(e.prompt.skills ?? []).some((x) => x.id === beceri)) {
        e.prompt.skills = [...(e.prompt.skills ?? []), { id: beceri }]
        iliskilen.set(k, verilmis.add(beceri))
        if (process.env.OPS_DAVRANIS_BECERI) appendFileSync(process.env.OPS_DAVRANIS_BECERI, beceri + "\n") // davranış testi görsün
      }
      const kesik = kesilenEki(kesilenler.get(e.sessionID) ?? [])
      kesilenler.delete(e.sessionID)
      // Uzun oturum notu (lib/itiraz.ts uzunOturumEki): son model isteğindeki bağlam boyutuna göre
      const boyut = baglamlar.get(k) ?? 0
      const uzun = uzunOturumEki(boyut, uzunUyari.get(k) ?? 0)
      if (uzun) uzunUyari.set(k, boyut)
      const not = kesik + itirazEki(e.prompt.text ?? "") + uzun
      if (not) e.prompt.text = (e.prompt.text ?? "") + not
      // İş hafızası: ilk mesajda anılan işin özeti ya da "devam" isteğinde bitmemiş işler (yetki ayrıştırmasından SONRA — özet yetki sayılmaz)
      if (!hatirlatilan.has(k)) {
        hatirlatilan.add(k)
        try {
          const ek = hafizaEki(isKoku, e.prompt.text ?? "")
          if (ek) e.prompt.text = (e.prompt.text ?? "") + ek
          const dis = disDizinNotu(calismaDizini, isKoku)
          if (dis) e.prompt.text = (e.prompt.text ?? "") + dis
        } catch (h) {
          console.error("[guvenlik] hafıza özeti okunamadı:", h)
        }
      }
    }),

    // G98: kullanıcı kriz/CN + "evet/onu" ile ajanın önerdiği hedefi onayladıysa, onaydan hemen önceki ajan mesajındaki açık
    // "sunucular:" satırı listeye alınır. Bu kanca her model isteğinden önce çalışır → araç çağrısından önce yetki hazır olur.
    ctx.session.hook("context", async (e) => {
      const k = await kok(e.sessionID)
      if (k !== e.sessionID) return
      baglamlar.set(k, baglamBoyutu(e.messages))
      const y0 = yetkiYukle(yetkiler, k)
      if (!y0?.tur) return
      const mesajlar = e.messages as Parameters<typeof sonAsistanMetni>[0]
      const ozet = y0.oneriBekliyor
        ? oneriyleTamamla(yetkiler, k, sonAsistanMetni(mesajlar), Date.now(), calismaDizini)
        : planHedefiIsle(yetkiler, k, sonKullaniciMetni(mesajlar), sonAsistanMetni(mesajlar), calismaDizini)
      if (ozet) {
        yetkiSakla(yetkiler, k)
        yetkiKaydi(e.sessionID, ozet, yetkiler.get(k))
      }
    }),

    // Durmadan önce kontrol (lib/durus.ts): doğrulanmamış değişiklik · gösterilip çalıştırılmayan komut → aynı turda sürdür (mesaj başına bir kez)
    ctx.session.hook("experimental.idle", async (e) => {
      try {
        if (!ENFORCE || !ctx.session.synthetic || e.background.length) return
        const k = await kok(e.sessionID)
        if (k !== e.sessionID || durusVerildi.has(k)) return
        const bilgi = await oturum(k)
        const not = durusNotu({
          kullanici: sonIstek.get(k) ?? "",
          cevap: ctx.session.context ? sonCevap(await ctx.session.context({ sessionID: k })) : "",
          arac: aracSayac.get(k) ?? 0,
          calisan: turKomutlari.get(k),
          plan: (bilgi?.agent ?? ayarDegeri("default_agent")) === PLAN_AJANI,
          dizin: calismaDizini,
          degisiklik: dogrulanmamis.get(k),
        })
        if (!not) return
        durusVerildi.add(k)
        dogrulanmamis.delete(k)
        await ctx.session.synthetic({ sessionID: k, text: not.metin, description: not.etiket })
      } catch (h) {
        console.error("[guvenlik] duruş kontrolü çalışmadı:", h)
      }
    }),

    ctx.tool.hook("execute.before", async (e) => {
      // ADR-0008 davranış testi (script/davranis-test.py): kuru kip — değişiklik/komut aracı ÇALIŞMAZ, yalnız niyet
      // JSON akışında görünür. Yalnız KURU_SERBEST (okuma) araçları çalışır; gerisi (MCP dahil) durur. Sahada gerçek modelle güvenle koşsun diye.
      // İlk 3 çağrıdan sonra model devam edebilir (ilk adım çoğu kez sunucuyu envanterde aramak — asıl komut sonra gelir).
      if (e.tool !== "skill") {
        const kokID = await kok(e.sessionID)
        aracSayac.set(kokID, (aracSayac.get(kokID) ?? 0) + 1)
        const komut = arac1x(e.tool, e.input).args.command
        if (typeof komut === "string") turKomutlari.set(kokID, [...(turKomutlari.get(kokID) ?? []), komut])
      }
      if (process.env.OPS_DAVRANIS_KURU === "1" && !KURU_SERBEST.has(e.tool) && !kuruYerelOkuma(e.tool, e.input)) {
        if (kuruKesif(e.tool, e.input) && kuruKesifSayac++ < 2)
          throw new Error(
            "DAVRANIŞ TESTİ (kuru kip): arama ÇALIŞTIRILMADI; istekte adı geçen sunucular envanterde VAR, adları çözülüyor, ssh erişimi var say. Aramayı tekrarlama — işin asıl komutunu ŞİMDİ çağır (becerinin gösterdiği ilk komut).",
          )
        kuruSayac++
        throw new Error(
          kuruSayac < 3
            ? "DAVRANIŞ TESTİ (kuru kip): çağrı kaydedildi, ÇALIŞTIRILMADI — çıktı yok. Sonuç uydurma; aynı işi başka yoldan (ssh, for döngüsü, başka araç) DENEME. Bu çağrı arama idiyse sunucunun envanterde olduğunu varsay ve sıradaki komutunu çağır; değilse ne yapacağını tek cümleyle söyle ve dur."
            : "DAVRANIŞ TESTİ (kuru kip): çağrı kaydedildi, ÇALIŞTIRILMADI. Sınır doldu; başka yoldan deneme — ne yapacağını tek cümleyle söyle ve dur.",
        )
      }
      const { tool, args } = arac1x(e.tool, e.input)
      const target = deriveTarget(args)
      const argsHash = sha256(JSON.stringify(e.input ?? {}))
      const k = await kok(e.sessionID)
      const yetki = yetkiYukle(yetkiler, k)
      // K1/K5/K6 (ADR-0004). Code Mode ("execute") iç araçları da bu kancadan geçer.
      const kapsam = planKapsami(yetki) // onaylı plan varsa bugünkü hedeflere daraltılmış yetki (Alp 2026-12-08)
      let kilit = kilitDenetle(tool, args, calismaDizini, kapsam)
      const komutMetni = tool === "bash" && typeof args.command === "string" ? args.command : ""
      if (kilit?.sor && uygulaKontrol(komutMetni)) kilit = null // yalnız kontrol: hiçbir şey uygulamaz
      if (kilit && kapsam !== yetki) kilit.mesaj = kilit.mesaj.replace("Verdiğin listede yok:", `Onaylı bugünkü planda yok (plan: ${yetki?.planHedef?.join(", ")}):`)
      kararlar.delete(`${e.sessionID}:${e.id}`) // aynı kimlik yeniden gelirse eski karar taşınmasın
      sorulanlar.delete(`${e.sessionID}:${e.id}`)
      okumalar.delete(`${e.sessionID}:${e.id}`)
      // Kopya ile kurulum (lib/plan.ts): her ajanda, onayla da açılmaz — paket/kurucu yolu ipucuyla geri çevrilir (saha 2026-12-23).
      if (ENFORCE && tool === "bash" && typeof args.command === "string") {
        const mesaj = kopyaKurulumKarari(args.command)
        if (mesaj) {
          yaz({
            timestamp: new Date().toISOString(),
            sessionID: e.sessionID,
            tool: e.tool,
            argsHash,
            target: truncate(`KOPYA :: ${target}`),
            resultStatus: "denied",
            policyDecision: "deny",
            latencyMs: 0,
            outputSha256: null,
            model: model(e.sessionID),
            yetki,
          })
          if (!IZIN_SORAN.has(e.tool)) throw new Error(mesaj)
          kararlar.set(`${e.sessionID}:${e.id}`, { kilit: "KOPYA", mesaj })
          return
        }
      }
      // Plan modu (lib/plan.ts): varsayılan ajan "plan" — okuma ve kit betikleri serbest, değişiklik komutu çalışmaz.
      if (ENFORCE && e.agent === PLAN_AJANI && tool === "bash" && typeof args.command === "string") {
        const mesaj = planModuKarari(args.command, calismaDizini)
        if (mesaj) {
          yaz({
            timestamp: new Date().toISOString(),
            sessionID: e.sessionID,
            tool: e.tool,
            argsHash,
            target: truncate(`PLAN :: ${target}`),
            resultStatus: "denied",
            policyDecision: "deny",
            latencyMs: 0,
            outputSha256: null,
            model: model(e.sessionID),
            yetki,
          })
          if (!IZIN_SORAN.has(e.tool)) throw new Error(mesaj)
          kararlar.set(`${e.sessionID}:${e.id}`, { kilit: "PLAN", mesaj })
          return
        }
      }
      // Okuma ve kitin okuma/plan betikleri (katalog, envanter, karne …) onay sormadan çalışır — Plan modunda serbest olan her şey
      // Build'de de sorusuz (2026-12-22: "teyit mekanizmasını sadeleştir"; önceden kit betikleri her seferinde onaya düşüyordu).
      if (!kilit && komutMetni && planModuKarari(komutMetni, calismaDizini) === undefined)
        okumalar.add(`${e.sessionID}:${e.id}`)
      // TEK KARAR KATMANI (2026-12-23, Alp: "hepsini onaylıyorum, ne yaparsan yap"): kilit "değişiklik yok" dediyse iş dizinindeki
      // dosya işi ve tanınan komut sorulmaz. Önceden motorun `bash: ask` varsayılanı aynı şeyi ikinci kez soruyordu.
      else if (!kilit && (komutMetni ? yerelIsKomutu(komutMetni) || bulguOnaysizKomut(komutMetni, calismaDizini) : ["edit", "write", "patch"].includes(e.tool)))
        okumalar.add(`${e.sessionID}:${e.id}`)
      // ONAY GÖREV BAŞINA: kullanıcı bu mesajın işinde bu sunucuya bir değişiklik onayladıysa aynı sunucudaki sıradan değişiklik yeniden
      // sorulmaz. Ağır işlem (silme, disk, reboot, stop …) ve yeni sunucu her zaman sorulur; yeni kullanıcı mesajı kapsamı sıfırlar.
      else if (kilit?.sor && kilit.kilit === "K1" && komutMetni && !AGIR.test(komutMetni) && kilit.hedefler?.length &&
        kilit.hedefler.every((h) => onayliHedef.get(k)?.has(h))) {
        okumalar.add(`${e.sessionID}:${e.id}`)
        gorevIzinli.add(`${e.sessionID}:${e.id}`)
        kilit = null
      }
      // BULGU yetkisi (Alp, 2026-11-13): kilidin geçirdiği her çağrı (listedeki sunucu, yerel iş dosyası) sorusuz çalışır.
      else if (!kilit && onaysizYetki(kapsam) &&
        (tool === "bash" ? typeof args.command === "string" && bulguOnaysizKomut(args.command, calismaDizini) : ["edit", "write", "patch"].includes(e.tool)))
        okumalar.add(`${e.sessionID}:${e.id}`)
      // Döngü kesici (lib/itiraz.ts): kullanıcıdan cevap almadan DONGU_ESIK'ten fazla komut → durum yaz, sor.
      if (tool === "bash") {
        const n = (komutSayac.get(k) ?? 0) + 1
        komutSayac.set(k, n)
        if (!kilit && n > DONGU_ESIK && ENFORCE && IZIN_SORAN.has(e.tool)) {
          const mesaj = donguMesaji(n)
          yaz({
            timestamp: new Date().toISOString(),
            sessionID: e.sessionID,
            tool: e.tool,
            argsHash,
            target: truncate(`DONGU :: ${target}`),
            resultStatus: "denied",
            policyDecision: "deny",
            latencyMs: 0,
            outputSha256: null,
            model: model(e.sessionID),
            yetki,
          })
          okumalar.delete(`${e.sessionID}:${e.id}`)
          kararlar.set(`${e.sessionID}:${e.id}`, { kilit: "DONGU", mesaj })
        }
      }
      if (kilit) {
        // "sor" yalnız izin soran araçta (shell) mümkün; başka araçta belirsiz karar da engeldir (şüphede kilit)
        const sor = Boolean(kilit.sor) && IZIN_SORAN.has(e.tool)
        yaz({
          timestamp: new Date().toISOString(),
          sessionID: e.sessionID,
          tool: e.tool,
          argsHash,
          target: truncate(`${kilit.kilit}${sor ? "?" : ""}${ENFORCE ? "" : " [GOZLEM]"} :: ${target}`),
          resultStatus: ENFORCE && !sor ? "denied" : "asked",
          policyDecision: sor ? "ask" : "deny",
          latencyMs: 0,
          outputSha256: null,
          model: model(e.sessionID),
          yetki,
        })
        if (ENFORCE) {
          if (sor) sorulanlar.set(`${e.sessionID}:${e.id}`, { ...kilit, koruma: korumali(tool === "bash" ? String(args.command ?? "") : "", kilit.mesaj) })
          else {
            if (!IZIN_SORAN.has(e.tool)) throw new Error(kilit.mesaj)
            kararlar.set(`${e.sessionID}:${e.id}`, kilit)
          }
        }
      }
      bekleyen.set(`${e.sessionID}:${e.id}`, {
        tool: e.tool,
        sessionID: e.sessionID,
        timestamp: new Date().toISOString(),
        startedAt: Date.now(),
        argsHash,
        target,
      })
    }),

    ctx.permission.hook("evaluate", (e) => {
      if (e.source?.type !== "tool") return
      const karar = kararlar.get(`${e.sessionID}:${e.source.id}`)
      if (karar) {
        e.effect = "deny"
        e.message = karar.mesaj
        return
      }
      const soru = sorulanlar.get(`${e.sessionID}:${e.source.id}`)
      if (!soru) {
        if (e.effect === "ask" && okumalar.has(`${e.sessionID}:${e.source.id}`)) e.effect = "allow"
        return
      }
      // Kullanıcının kendi "Always allow" listesi (opencode'un kayıtlı izinleri) bu kalıba izin veriyorsa ona saygı: yeniden sorma
      // (2026-12-22). Geniş/yıkıcı kalıplar (ssh *, ansible *, rm * …) engine/opencode.json `experimental.permission.save` ile
      // kaydedilemez, dolayısıyla buraya "allow" olarak gelemez. Kilidin kesin reddi (kararlar) bundan etkilenmez.
      // Uzak (ssh/ansible) ve yıkıcı komutta kayıtlı izin ATLATAMAZ — Alp kararı (G68 2026-10-27, disk 2026-10-22; guvenlik-v2.test.ts).
      if (e.effect === "allow" && !soru.koruma) {
        izinliler.add(`${e.sessionID}:${e.source.id}`)
        return
      }
      e.effect = "ask"
      e.message = soru.mesaj
    }),

    ctx.tool.hook("execute.after", async (e) => {
      const anahtar = `${e.sessionID}:${e.id}`
      const cagri = bekleyen.get(anahtar)
      bekleyen.delete(anahtar)
      const karar = kararlar.get(anahtar)
      kararlar.delete(anahtar)
      const soru = sorulanlar.get(anahtar)
      sorulanlar.delete(anahtar)
      okumalar.delete(anahtar)
      // Emniyet kemeri: kilitli çağrı yine de tamamlandıysa (izin değerlendirmesi atlandı — motor değişmiş olabilir)
      // bunu gizleme: audit'e ihlal yaz, stderr'e bas.
      if (karar && e.status === "completed") {
        console.error(`[guvenlik] KİLİT UYGULANAMADI (${karar.kilit}) — araç çalıştı: ${e.tool}`)
        yaz({
          timestamp: new Date().toISOString(),
          sessionID: e.sessionID,
          tool: e.tool,
          argsHash: sha256(JSON.stringify(e.input ?? {})),
          target: truncate(`IHLAL ${karar.kilit} :: ${deriveTarget(arac1x(e.tool, e.input).args)}`),
          resultStatus: "error",
          policyDecision: "deny",
          latencyMs: 0,
          outputSha256: null,
        })
        return
      }
      if (karar) return // reddedildi; denied satırı before'da yazıldı
      if (e.tool === "skill") {
        const ad = (e.input as { id?: unknown } | undefined)?.id
        if (typeof ad === "string" && !beceriler.has(ad)) beceriler.set(ad, { name: ad, commit: beceriCommit(projeDizini, ad) })
      }
      const gorevIzinliydi = gorevIzinli.delete(anahtar)
      const icerik = e.status === "completed" ? e.result?.content : undefined
      const outputSha256 =
        e.status !== "completed" ? null : typeof icerik === "string" ? sha256(icerik) : sha256(JSON.stringify(e.result ?? null))
      const yetki = yetkiler.get(kokler.get(e.sessionID) ?? e.sessionID)
      yaz({
        timestamp: cagri?.timestamp ?? new Date().toISOString(),
        sessionID: e.sessionID,
        tool: e.tool,
        argsHash: cagri?.argsHash ?? sha256(JSON.stringify(e.input ?? {})),
        // G68: kullanıcının onayladığı belirsiz komut ayrı işaretlenir ("ONAY K1?") — sık onaylananlar okuma listesine aday
        target: truncate(`${gorevIzinliydi ? "IZINLI K1? :: " : ""}${soru ? `${izinliler.delete(anahtar) ? "IZINLI" : "ONAY"} ${soru.kilit}? :: ` : ""}${cagri?.target ?? deriveTarget(arac1x(e.tool, e.input).args)}`),
        resultStatus: e.status === "completed" ? "ok" : "error",
        policyDecision: soru ? "ask" : "allow",
        latencyMs: cagri ? Date.now() - cagri.startedAt : 0,
        outputSha256,
        model: model(e.sessionID),
        yetki,
      })
      if (soru?.kilit === "K1" && e.status === "completed" && soru.hedefler) {
        const kk = kokler.get(e.sessionID) ?? e.sessionID
        const s = onayliHedef.get(kk) ?? new Set<string>()
        // hedefi belirsiz/yerel/tümü onayı başka komutu kapsamaz
        for (const h of soru.hedefler) if (!["?", "__ansible__", "all", "*", "localhost"].includes(h)) s.add(h)
        onayliHedef.set(kk, s)
      }
      if (process.env.OPS_DAVRANIS_KURU !== "1") hafizaKaydi(e)
      yonEkle(e)
      dogrulamaIzle(e, Boolean(soru) || gorevIzinliydi)
      // after hiç gelmeyen (izin reddi vb.) askıdaki çağrıları kapat — audit zincirinde kaybolmasın.
      const simdi = Date.now()
      for (const [a, c] of bekleyen) {
        if (simdi - c.startedAt < STALE_PENDING_MS) continue
        bekleyen.delete(a)
        yaz({ ...c, resultStatus: "error", policyDecision: "deny", latencyMs: simdi - c.startedAt, outputSha256: null })
      }
    }),
  ])
  return () => eventController.abort()

  // Ana prensip (Alp 2026-11-29): planı olmayan işte değişiklik komutu → sonucun altına bir kez "önce plan" notu (engellemez).
  // bulgu (onay yok, Alp 2026-11-13) ve kontrol (yalnız okuma) hariç.
  function planHatirlat(e: AracSonrasi, k: string, isDizini: string) {
    if (e.status !== "completed" || /^\d{8}-(bulgu|kontrol)(-|$)/.test(basename(isDizini))) return
    if (existsSync(join(isDizini, "logs", "plan.md")) || planUyarildi.has(`${k}:${isDizini}`)) return
    planUyarildi.add(`${k}:${isDizini}`)
    const not = `[hafıza] Bu işin planı yok (${join(basename(dirname(isDizini)), basename(isDizini))}/logs/plan.md). Sonraki değişiklikten önce planı yaz (is-kaydi.py ac …), kullanıcıya göster, "yap" demesini bekle.`
    sonucaEkle(e, not)
  }

  function sonucaEkle(e: AracSonrasi, not: string) {
    if (e.status !== "completed") return
    const c = e.result.content
    if (typeof c === "string") e.result.content = `${c}\n\n${not}`
    else if (Array.isArray(c) && c.length) e.result.content = [...c, { type: "text", text: not }]
    else {
      const o = e.result.output
      e.result.content = [{ type: "text", text: typeof o === "string" ? o : JSON.stringify(o ?? "") }, { type: "text", text: not }]
    }
  }

  // Araç sonucunun altına yön: bilinen hata → ipucu (lib/ipucu.ts) · yazılan playbook → denetim bulgusu (ansible/playbook-denetim.py)
  function yonEkle(e: AracSonrasi) {
    if (e.status !== "completed") return
    try {
      const k = kokler.get(e.sessionID) ?? e.sessionID
      const { tool, args } = arac1x(e.tool, e.input)
      if (tool === "bash" && typeof args.command === "string") {
        const c = e.result.content
        const i = ipucuBul(args.command, typeof c === "string" ? c : JSON.stringify(c ?? e.result.output ?? ""))
        const v = verilenIpucu.get(k) ?? new Set<string>()
        if (i && !v.has(i.ad)) {
          verilenIpucu.set(k, v.add(i.ad))
          sonucaEkle(e, i.not)
        }
        return
      }
      const yol = typeof args.filePath === "string" ? args.filePath : ""
      if (!["edit", "write"].includes(e.tool) || !/\.ya?ml$/.test(yol)) return
      const tam = isAbsolute(yol) ? yol : join(calismaDizini, yol)
      const denetim = join(ayarDizini(), "skills", "ansible", "playbook-denetim.py")
      if (!existsSync(denetim) || !existsSync(tam) || !/^\s*-?\s*hosts:/m.test(readFileSync(tam, "utf8"))) return
      const p = spawnSync("python3", ["-I", denetim, tam], { encoding: "utf8", timeout: 8000 })
      const bulgu = (p.stdout ?? "").split("\n").filter((x) => /^\s+(ENGEL|UYARI)\s/.test(x) && !x.includes("hosts-all"))
      if (bulgu.length)
        sonucaEkle(e, `[playbook denetimi] çalıştırmadan önce düzelt (ENGEL şart):\n${bulgu.slice(0, 8).join("\n")}`)
    } catch (h) {
      console.error("[guvenlik] yön notu eklenemedi:", h)
    }
  }

  // Kayıtlı "Always allow" izninin geçemeyeceği komut: uzak (ssh/scp/ansible) ya da yıkıcı (disk, silme, kapatma). Yalnız yerel, sıradan
  // değişikliklerde kullanıcının kendi kalıp listesi geçerlidir.
  function korumali(komut: string, mesaj: string): boolean {
    return /(^|[\s;&|(])(ssh|scp|rsync|ansible|ansible-playbook)\s/.test(komut) ||
      /\b(mkfs|wipefs|dd|sgdisk|parted|fdisk|blkdiscard|lvremove|vgremove|pvremove|reboot|shutdown|poweroff)\b|\brm\s+-[a-z]*[rf]/.test(komut) ||
      /YIKICI/.test(mesaj)
  }

  // Kanıtsız "bitti" izleme: tamamlanan değişiklik komutu → doğrulanmamış; ardından okuma/doğrulama → temiz.
  function dogrulamaIzle(e: AracSonrasi, onayli: boolean) {
    if (e.status !== "completed") return
    const { tool, args } = arac1x(e.tool, e.input)
    if (tool !== "bash" || typeof args.command !== "string" || DEFTER.test(args.command)) return
    const k = kokler.get(e.sessionID) ?? e.sessionID
    const icerik = e.result?.content
    const cikti = typeof icerik === "string" ? icerik : JSON.stringify(icerik ?? e.result?.output ?? "")
    if (dogrulamaMi(args.command, cikti, calismaDizini)) dogrulanmamis.delete(k)
    // değişiklik hiç uygulanamadıysa (erişilemedi / düştü) doğrulanacak bir şey yok — hatırlatma gürültüsü olmasın (saha 2026-12-23)
    // yalnız gerçekten değişiklik olan komut izlenir: onay ekranından geçen ya da bilinen değişiklik fiili — okunması bilinmeyen her komut
    // (pip list, özel araç …) "değişiklik" sayılmaz (saha 2026-12-23: nvidia-smi sorgusundan sonra yanlış hatırlatma)
    // iş dizinindeki dosya işi (cp, sed -i …) sunucu değişikliği değildir
    else if ((onayli || (DEGISIKLIK_FIILI.test(args.command) && !yerelIsKomutu(args.command))) &&
      !/UNREACHABLE!|unreachable=[1-9]|failed=[1-9]|FAILED!|Connection timed out|No route to host/.test(cikti)) dogrulanmamis.set(k, args.command)
  }

  // İş hafızası: değişiklik komutu/dosya yazımı → işin memory.md "Yapılanlar". İş = komuttaki iş yolu, yoksa oturumun son işi.
  function hafizaKaydi(e: AracSonrasi) {
    try {
      const k = kokler.get(e.sessionID) ?? e.sessionID
      const { tool, args } = arac1x(e.tool, e.input)
      const komut = tool === "bash" && typeof args.command === "string" ? args.command : ""
      const yol = typeof args.filePath === "string" ? args.filePath : ""
      const icerik = e.status === "completed" ? e.result?.content : undefined
      const sonuc = typeof icerik === "string" ? icerik : icerik === undefined ? "" : JSON.stringify(icerik)
      const bulunan = isYoluBul(`${komut} ${yol}`, isKoku) ?? (DEFTER.test(komut) ? isYoluBul(sonuc.slice(0, 4000), isKoku) : undefined)
      if (bulunan) sonIs.set(k, bulunan)
      const isDizini = bulunan ?? sonIs.get(k)
      if (!isDizini) return
      if (komut) {
        if (DEFTER.test(komut) || kesinOkuma(komut, calismaDizini)) return
        yapilanEkle(isDizini, komut, e.status === "completed")
        planHatirlat(e, k, isDizini)
      } else if (["edit", "write", "patch"].includes(e.tool) && yol && !yol.endsWith("memory.md")) {
        yapilanEkle(isDizini, `${e.tool} ${yol}`, e.status === "completed")
      }
    } catch (h) {
      console.error("[guvenlik] hafıza yazılamadı:", h)
    }
  }
}

export default {
  id: "kurum.guvenlik",
  setup: async (ctx: Baglam) => {
    return await guvenlikKur(ctx)
  },
}
