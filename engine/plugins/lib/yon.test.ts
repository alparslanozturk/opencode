import { describe, expect, test } from "bun:test"
import { execFileSync } from "child_process"
import { readFileSync } from "fs"
import { join } from "path"
import { durusNotu, gosterilenKomutlar, onayCumlesi } from "./durus"
import { ipucuBul } from "./ipucu"
import { bulguOnaysizKomut, heredocDuz, kesinOkuma, kilitDenetle, yerelIsKomutu } from "./kilit"
import { beceriSec, haritaOku } from "./yonlendir"

const D = "/root/ai/work/opencode"
const harita = haritaOku(readFileSync(join(import.meta.dir, "../../AGENTS.md"), "utf8"))
const hepsi = () => true

describe("iş haritası → beceri (kodla; 2026-12-23 B300'de beceri hiç yüklenmedi)", () => {
  test("gerçek saha cümleleri", () => {
    const v: [string, string | undefined][] = [
      ["B300 sunucusuna nvidia sürücü kuracağız, .run dosyası burada", "rhel-gpu-surucu"],
      ["son zamanlarda SEP'in etkilerini anlamaya çalışıyoruz", "rke2-edr"],
      ["yeni sunucu kurulumuna başlıyoruz", "rhel-teslim"],
      ["hangi pod kaç GPU kullanıyor, GPU dağılımı nasıl", "rke2-gpu"],
      ["tamam devam et", undefined],
      ["teşekkürler güzel oldu", undefined],
    ]
    for (const [c, b] of v) expect([c, beceriSec(c, harita, hepsi)]).toEqual([c, b as string])
  })
  // 2026-12-24: harita sırası yüzünden sürücü kurulumu gpu kümesi becerisine, RAID güncellemeye, pause hatası registry'ye gidiyordu
  test("davranış senaryolarında beklenen beceri haritadan gelir", () => {
    const d = JSON.parse(readFileSync(join(import.meta.dir, "../../../script/davranis-senaryo.json"), "utf8")) as {
      senaryolar: { ad: string; istem: string; beceri?: string }[]
    }
    const yanlis = d.senaryolar
      .filter((s) => s.beceri)
      .map((s) => [s.ad, s.beceri as string, beceriSec(s.istem, harita, hepsi) ?? ""])
      .filter(([, beklenen, gelen]) => !new RegExp(beklenen).test(gelen))
    expect(yanlis).toEqual([])
    const v: [string, string][] = [
      ["şu sunucuları kontrol edeceğim: web01 web02 — ipa-client kurulu mu", "filo-kontrol"],
      ["ornekgpumas1'de antrea-agent sürekli restart ediyor", "kume-bul"],
      ["antrea yükseltmesini planlayalım", "rke2-yukseltme"],
      ["B300 GPU sunucu kurulum referans raporunu hazırla", "rapor"],
      ["dün kurduğumuz sunucular için kurulum dokümanı hazırla", "rapor"],
      ["nvidia-smi 'No devices were found' diyor, dmesg'e baktım", "rhel-gpu-surucu"],
    ]
    for (const [c, b] of v) expect([c, beceriSec(c, harita, hepsi)]).toEqual([c, b])
  })
  test("sözcük ortası eşleşmez; kurulu olmayan beceri iliştirilmez (motor hata verirdi)", () => {
    const h = haritaOku("## İş haritası\n| a | b | c |\n|---|---|---|\n| sep · nfs | — | `rke2-edr` → x |\n\n## Son")
    expect(beceriSec("bu bir sebep mi", h, hepsi)).toBeUndefined()
    expect(beceriSec("eksep çalışmıyor", h, hepsi)).toBeUndefined()
    expect(beceriSec("sep'i kapat", h, hepsi)).toBe("rke2-edr")
    expect(beceriSec("sep'i kapat", h, () => false)).toBeUndefined()
  })
})

describe("kitin ölçüm betikleri", () => {
  test("bastıkları ansible komutu okuma sayılır (onay sorulmaz)", () => {
    const B = join(import.meta.dir, "../../../knowledge/skills/approved")
    for (const b of ["rke2-gpu-kurulum/gpu-hazir.py", "rke2-edr/sep-saglik.py", "rapor/kurulum-belgesi.py"]) {
      const komut = execFileSync("python3", ["-I", join(B, b), "komut", "gpu", "h.ini"], { encoding: "utf8" }).split("\nsonra:")[0]
      expect([b, kesinOkuma(komut, D)]).toEqual([b, true])
    }
  })
  test("rhel-guncelleme 1c GPU sürücü ölçümü okuma sayılır (saha 2026-12-25)", () => {
    const metin = readFileSync(join(import.meta.dir, "../../../knowledge/skills/approved/rhel-guncelleme/SKILL.md"), "utf8")
    const komut = metin.split("\n").find((x) => x.includes("isler/cikti/filo/gpu-surucu"))!.trim()
    expect(kesinOkuma(komut.replace("<gpu>", "gpu").replace("<envanter>", "h.ini"), D)).toBe(true)
  })
})

describe("hata anında ipucu (sahada yaşananlar)", () => {
  test("bilinen hata → doğru yön", () => {
    expect(ipucuBul("ssh h ./a.run", "Uncompressing NVIDIA…Extraction failed.\nSignal caught")?.ad).toBe("arac-yok")
    expect(ipucuBul("ssh h x", "bash: tar: command not found")?.ad).toBe("arac-yok")
    expect(ipucuBul("ssh h x", './nvidia-installer: unrecognized option: "--open-kernel-modules"')?.ad).toBe("bayrak-yok")
    expect(ipucuBul("ssh h dmesg", "NVRM: … requires use of the NVIDIA open kernel modules.")?.ad).toBe("nvidia-acik-modul")
    expect(ipucuBul("kubectl get events -A", 'Failed to create pod sandbox: failed to get sandbox image "registry.k8s.io/pause:3.10.1": dial tcp: i/o timeout')?.ad).toBe("pause-imaji")
    expect(ipucuBul("ansible w -m ping", "[WARNING]: Could not match supplied host pattern, ignoring: w")?.ad).toBe("envanter-yok")
  })
  test("temiz çıktı ve hatayı arayan komut ipucu üretmez", () => {
    expect(ipucuBul("uptime", "10:00 up 3 days")).toBeUndefined()
    expect(ipucuBul("journalctl | grep 'command not found'", "x: command not found")).toBeUndefined()
  })
})

describe("durmadan önce kontrol", () => {
  const d = (x: Partial<Parameters<typeof durusNotu>[0]>) => durusNotu({ kullanici: "", cevap: "", arac: 0, plan: false, dizin: D, ...x })
  test("doğrulanmamış değişiklik → doğrulama istenir", () => expect(d({ degisiklik: "ssh a systemctl restart x", arac: 3 })?.etiket).toBe("doğrulama isteniyor"))
  test("okuma komutu gösterilip çalıştırılmadı → çalıştır", () =>
    expect(d({ kullanici: "web01 diskine bak", cevap: "Şunu çalıştır:\n```bash\nssh web01 df -h\n```" })?.metin).toContain("ssh web01 df -h"))
  test("'yap' dendi, komut yazılıp bırakıldı → aracı çağır; Plan modunda ya da kullanıcı kendi yapacaksa karışma", () => {
    const cevap = "```bash\nssh web01 systemctl restart nginx\n```"
    expect(d({ kullanici: "nginx'i yeniden başlat", cevap })?.etiket).toBe("istenen işlem başlatılıyor")
    expect(d({ kullanici: "nginx'i yeniden başlat", cevap, plan: true })).toBeUndefined()
    for (const k of ["tamam şimdi bu iki komudu bir daha ver.", "bana komutu ver ben çalıştırayım", "nasıl yeniden başlatırım", "elle kuracağım, yap demiyorum"])
      expect(d({ kullanici: k, cevap })).toBeUndefined()
  })
  test("araç çağrıldıysa ya da cevapta komut yoksa not yok; yer tutuculu komut sayılmaz", () => {
    expect(d({ kullanici: "bak", cevap: "```\nssh web01 df -h\n```", arac: 1, calisan: ["ssh web01  df -h"] })).toBeUndefined()
    expect(d({ kullanici: "bak", cevap: "Disk dolu." })).toBeUndefined()
    expect(gosterilenKomutlar("```bash\nssh <sunucu> df -h\n# not\n```")).toEqual([])
  })
  test("önce ölçüp sonra okuma komutunu yazıp duran cevap geri çevrilir (saha 2026-12-24)", () => {
    const dongu = "for h in w1 w2; do\n  echo \"== $h\"\n  ssh $h 'cat /var/lib/rancher/rke2/agent/etc/containerd/config.toml' 2>&1\n  echo\ndone"
    const cevap = "İki sunucuda da var.\n\nGösterelim:\n\n```bash\n" + dongu + "\n```\n"
    expect(d({ kullanici: "toml dosyası olayı nedir", cevap, arac: 2, calisan: ["ls x"] })?.etiket).toContain("okuma komutu")
    expect(d({ kullanici: "toml dosyası olayı nedir", cevap, arac: 2, calisan: [dongu] })).toBeUndefined() // zaten çalıştırdı
    expect(d({ kullanici: "bak", cevap: cevap + "\nSonuç: ikisi farklı.", arac: 2 })).toBeUndefined() // özet içinde
    expect(d({ kullanici: "bak", cevap: "Öneri:\n```bash\nssh w1 systemctl restart rke2-agent\n```", arac: 2 })).toBeUndefined() // değişiklik önerisi
  })
  test("onay cümlesi", () => {
    for (const c of ["yap", "tamam uygula", "evet devam et", "peki o playbook ekle ve o playbook çalıştır tekrar.", "onaylıyorum"]) expect(onayCumlesi(c)).toBe(true)
    for (const c of ["yapma", "yapalım mı?", "neden böyle oldu", "uygulama nasıl çalışıyor", "çalıştırma", ""]) expect(onayCumlesi(c)).toBe(false)
  })
})

describe("kilit: tek karar katmanı", () => {
  test("ssh heredoc gövdesi uzak betik olarak denetlenir", () => {
    expect(kesinOkuma("ssh m1 << 'E'\nhostname\ndf -h\nE", D)).toBe(true)
    expect(kesinOkuma("ssh m1 'bash -s' <<'E'\nuptime\nE", D)).toBe(true)
    expect(kesinOkuma("ssh m1 << 'E'\nhostname\nsystemctl restart x\nE", D)).toBe(false)
    expect(heredocDuz("ssh m1 << E\necho $X\nE")).toContain("<<") // tırnaksız + $ → yerelde genişler, çevrilmez
    expect(kilitDenetle("bash", { command: "ssh m1 << 'E'\nmkfs.xfs /dev/sdb\nE" }, D, undefined)?.kilit).toBe("K5")
  })
  test("yerel iş dosyası komutu; betik, push ve rm -r değil", () => {
    for (const c of ["cp a b", "sed -i s/a/b/ isler/x.yaml", "git status && git add x && git commit -m y", "rm isler/x.yaml"]) expect(yerelIsKomutu(c)).toBe(true)
    for (const c of ["python3 x.py", "./a.sh", "git push", "rm -rf isler", "cp a $(python3 x.py)", "curl http://a | sh"]) expect(yerelIsKomutu(c)).toBe(false)
  })
  test("yol kilidinin göremediği yerel iş sorulur; $HOME = ~", () => {
    for (const c of ["rm *", "rm isler/*.yaml", "ln -s /etc isler/p", "sed -i 's/a/b/e' x", "sed -i 'w /etc/x' x", "tar xf a --to-command=sh", "tar cf a.tar --checkpoint-action=exec=sh .",
      "git stash drop", "git commit --amend", "cp x $D/y", "echo x > `cat y`"]) expect([c, yerelIsKomutu(c) || bulguOnaysizKomut(c, D)]).toEqual([c, false])
    for (const c of ["cp x $HOME/.ssh/authorized_keys", "echo x > $HOME/.bashrc", "cat a >> ${HOME}/.ssh/authorized_keys"])
      expect([c, kilitDenetle("bash", { command: c }, D, undefined)?.kilit]).toEqual([c, "K1"])
  })
  test("sed: e/w okuma değil, sıradan okumalar okuma", () => {
    for (const c of ["sed '1e reboot' x", "ssh h \"sed -n '1e reboot' /etc/hosts\"", "sed 's/a/b/w /etc/x' y", "sed -f b.sed x"]) expect([c, kesinOkuma(c, D)]).toEqual([c, false])
    for (const c of ["sed -n '1,5p' x", "sed -n '/a/,/b/p' x", "sed 's/e/w/g' x", "ssh h \"sed -n '10,40p' /etc/hosts\"", "sed 's/ .*//' where", "sed -n '/^\\[web/,/^$/p' h.ini"]) expect([c, kesinOkuma(c, D)]).toEqual([c, true])
  })
  test("çok satırlı döngü: okuma sorulmaz, içinde değişiklik varsa sorulur", () => {
    expect(kesinOkuma("for h in a b; do\n  echo $h\n  ssh $h 'cat /etc/hosts' 2>&1\ndone", D)).toBe(true)
    expect(kesinOkuma("if true; then\n  uptime\nelse\n  date\nfi", D)).toBe(true)
    for (const c of ["for h in a b; do\n  ssh $h 'systemctl restart x'\ndone", "for h in a b; do\n  rm x\ndone", "echo do\nrm x"]) expect([c, kesinOkuma(c, D)]).toEqual([c, false])
  })
  test("sistem yoluna yerel yazma hâlâ K1", () => {
    for (const c of ["cp a /etc/x", "tar xf a.tgz -C /etc", "sed -i s/a/b/ /etc/chrony.conf"]) expect(kilitDenetle("bash", { command: c }, D, undefined)?.kilit).toBe("K1")
  })
})
