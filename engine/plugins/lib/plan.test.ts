import { describe, expect, test } from "bun:test"
import { dogrulamaMi, kopyaKurulumKarari, planModuKarari } from "./plan"

const D = "/root/ai/work/opencode"
const KIT = "/root/ai/opencode/knowledge/skills/approved"

describe("plan modu (Alp 2026-12-22: önce plan)", () => {
  test("okuma serbest: yerel, uzak ssh okuma, ansible ad-hoc okuma", () => {
    for (const c of ["cat ansible/playbooks/03-ntp.yaml", "ssh web01 df -h", "ssh web01 'cat /etc/chrony.conf'",
      "ansible all -i h.ini -m shell -a 'df -h'"])
      expect(planModuKarari(c, D)).toBeUndefined()
  })
  test("kit okuma/plan betikleri serbest (katalog, envanter, borulu filo-tablo)", () => {
    for (const c of [`python3 ${KIT}/ansible/playbook-katalog.py --ara ntp`, `python3 -I ${KIT}/ansible/is-envanter.py kontrol web01`,
      `ansible all -i h.ini -m shell -a 'df -h' | python3 ${KIT}/filo-kontrol/filo-tablo.py -`])
      expect(planModuKarari(c, D)).toBeUndefined()
  })
  test("değişiklik çalışmaz: playbook ssh ile değişiklik, servis, uygula.sh, anahtar-gonder, yönlendirme", () => {
    for (const c of ["ansible-playbook -i h.ini x.yaml -l w1", 
      "ssh web01 systemctl restart nginx", "ssh web01 \"echo x >> /etc/chrony.conf\"", `bash ${KIT}/ansible/uygula.sh ilk a.yaml h.ini w1`,
      `python3 ${KIT}/filo-kontrol/anahtar-gonder.py h.ini`,
      `python3 ${KIT}/ansible/playbook-katalog.py > /etc/x`, "dnf install -y chrony"]) {
      const m = planModuKarari(c, D)
      expect(m).toContain("PLAN MODU")
      expect(m).toContain("Build'e geçilir")
    }
  })
  test("kuru koşu planın parçası: --check, --list-hosts, uygula.sh kontrol serbest; zincirlenmişi değil", () => {
    for (const c of ["ansible-playbook -i h.ini x.yaml --check -l w1", "ansible-playbook -i h.ini x.yaml --list-hosts",
      `bash ${KIT}/ansible/uygula.sh kontrol a.yaml h.ini w1`])
      expect(planModuKarari(c, D)).toBeUndefined()
    for (const c of [`bash ${KIT}/ansible/uygula.sh kontrol a.yaml h.ini w1; bash ${KIT}/ansible/uygula.sh ilk a.yaml h.ini w1`,
      "ansible-playbook -i h.ini x.yaml --check && ansible-playbook -i h.ini x.yaml"])
      expect(planModuKarari(c, D)).toContain("PLAN MODU")
  })
  test("okuma + değişiklik zinciri çalışmaz", () => {
    expect(planModuKarari("ssh web01 df -h; ssh web01 rm -rf /tmp/x", D)).toContain("PLAN MODU")
  })
})

describe("kanıtsız bitti izleme", () => {
  test("değişiklik ≠ doğrulama; okuma = doğrulama", () => {
    expect(dogrulamaMi("ssh app01 systemctl restart nginx", "", D)).toBe(false)
    expect(dogrulamaMi("ssh app01 systemctl is-active nginx", "active", D)).toBe(true)
    expect(dogrulamaMi(`python3 ${KIT}/ansible/playbook-katalog.py --ara ntp`, "", D)).toBe(true)
  })
  test("uygula.sh ilk/kalan yalnız DOĞRULAMA: GEÇTİ ise doğrulanmış sayılır", () => {
    expect(dogrulamaMi(`bash ${KIT}/ansible/uygula.sh ilk a.yaml h.ini w1`, "…\nDOĞRULAMA: GEÇTİ (changed=0)", D)).toBe(true)
    expect(dogrulamaMi(`bash ${KIT}/ansible/uygula.sh ilk a.yaml h.ini w1`, "…\nDOĞRULAMA: KALDI", D)).toBe(false)
  })
})

describe("kopya ile kurulum yok (saha 2026-12-23)", () => {
  test("sunucudan sunucuya sistem yolu kopyası reddedilir", () => {
    for (const c of ["rsync -av sdlgpuh200w1:/lib/modules/$(uname -r)/kernel/drivers/video/nvidia* /lib/modules/$(uname -r)/kernel/drivers/video/",
      "rsync -av h200:/usr/lib64/libnvidia* /usr/lib64/", "scp h200:/usr/bin/nvidia-smi /usr/bin/", "rsync -av h200:/lib/firmware/nvidia /lib/firmware/",
      "rsync -av /usr/lib64/libnvidia-ml.so h2:/usr/lib64/", "ssh b300 \"rsync -av h200:/lib/modules/x /lib/modules/\""])
      expect(kopyaKurulumKarari(c)).toContain("KOPYA İLE KURULUM YOK")
  })
  test("veri dizinine dosya dağıtımı ve yerel kopya serbest", () => {
    for (const c of ["rsync -av /root/nvidia/ h1:/models/nvidia/", "scp /root/nvidia/NVIDIA-Linux-x86_64-580.82.07.run h1:/models/nvidia/",
      "cp /usr/lib64/x /tmp/", "rsync -av /etc/x /backup/x", "ssh h1 cat /etc/chrony.conf"])
      expect(kopyaKurulumKarari(c)).toBeUndefined()
  })
})

