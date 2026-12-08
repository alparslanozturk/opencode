// itiraz.test.ts — uydurma önlemi notları (Alp 2026-12-08, saha sshpass olayı)
import { describe, expect, test } from "bun:test"
import { itirazEki, itirazVar, kesilenArac, kesilenEki } from "./itiraz"

describe("itiraz notu", () => {
  test("saha cümleleri yakalanır", () => {
    for (const m of [
      "ben ssh yapabiliyorum ne oluyor sen neden parola reddedildi dedin. bu çok büyük bir hata",
      "ip le de erişiyorum ki? sorun o değil ?",
      "hayır sen nerede yanlış yaptın ona bak. ip yada hostname sorunu degil bu yanlış bilgi verdin.!!!",
      "ipa kontrol yapmanı istemiyorum uydurma",
      "Ben erişebiliyorum, emin misin?",
      "BUNU NEREDEN ÇIKARDIN",
    ])
      expect([m, itirazVar(m)]).toEqual([m, true])
    expect(itirazEki("yanlış bilgi verdin")).toContain("komutu ve çıktısını AYNEN")
  })
  test("sıradan iş mesajı not almaz", () => {
    for (const m of ["CHG0012345 ile web01 güncellemesi yap", "tamam yap", "ornek sunucularına ssh erişimi var mı kontrol et", "neden yavaş?"])
      expect([m, itirazEki(m)]).toEqual([m, ""])
  })
})

describe("kesilen araç notu", () => {
  test("yalnız aborted session.tool.failed olayı sayılır", () => {
    expect(kesilenArac({ type: "session.tool.failed", data: { sessionID: "s", error: { type: "aborted", message: "Tool execution interrupted: shell" } } }))
      .toEqual({ sessionID: "s", mesaj: "Tool execution interrupted: shell" })
    expect(kesilenArac({ type: "session.tool.failed", data: { sessionID: "s", error: { type: "unknown", message: "x" } } })).toBeUndefined()
    expect(kesilenArac({ type: "session.deleted", data: { sessionID: "s" } })).toBeUndefined()
  })
  test("not çıktı yok der; boşsa ek yok", () => {
    expect(kesilenEki([])).toBe("")
    expect(kesilenEki(["Tool execution interrupted: shell"])).toContain("çıktısı YOK")
  })
})
