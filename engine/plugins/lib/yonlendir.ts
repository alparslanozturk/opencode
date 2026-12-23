// yonlendir.ts — iş haritasını (AGENTS.md "## İş haritası" tablosu) KODLA uygular: kullanıcının cümlesi → ilk eşleşen satır → beceri.
// Neden (2026-12-23): B300'de cevabı içinde yazan rhel-gpu-surucu becerisi hiç yüklenmedi, yarım gün gitti. Beceriyi modelin kendisinin
// yüklemesine bırakınca kuralın faydasının %38-51'i kalıyor (arXiv 2610.04832, özet). Beceri mesaja motorun kendi `prompt.skills`
// alanıyla iliştirilir (core session/prompt.ts); harita tek kaynak — burada ayrı liste tutulmaz.

export interface HaritaSatiri { sozcukler: string[]; beceriler: string[] }

export function haritaOku(agents: string): HaritaSatiri[] {
  const bolum = agents.split("## İş haritası")[1]?.split("\n## ")[0] ?? ""
  return bolum.split("\n").filter((l) => l.startsWith("| ") && !l.includes("---")).slice(1).map((l) => {
    const h = l.replace(/^\|\s*|\s*\|\s*$/g, "").split(/\s+\|\s+/)
    return {
      sozcukler: (h[0] ?? "").split("·").map((x) => x.trim().toLowerCase()).filter(Boolean),
      beceriler: [...(h[2] ?? "").matchAll(/`([a-z0-9]+(?:-[a-z0-9]+)*)`/g)].map((m) => m[1]),
    }
  })
}

const kacir = (x: string) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")

/** Cümleye uyan ilk harita satırının ilk kurulu becerisi. Sözcük BAŞI eşleşir (Türkçe ek serbest: "sep'in"), ortası eşleşmez. */
export function beceriSec(metin: string, harita: HaritaSatiri[], kurulu: (ad: string) => boolean): string | undefined {
  // yapıştırılmış uzun çıktı işi belirlemez: yalnız ilk 600 karakter
  const c = metin.slice(0, 600).toLowerCase()
  for (const r of harita)
    if (r.sozcukler.some((k) => new RegExp(`(^|[^a-zçğıöşü0-9])${kacir(k)}`, "u").test(c))) return r.beceriler.find(kurulu)
  return undefined
}
