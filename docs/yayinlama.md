# Yayınlama & Secret Temizliği

## Tek komutla yayınlama

Repo klasöründe PowerShell'de:

```powershell
.\publish.ps1
```

Secret taraması yapar, commit eder ve (GitHub CLI ile)
`github.com/mahirkau1/shuffle-wazuh-pfsense` reposunu açıp push eder. `git` ve `gh` gerekir
(`gh auth login` yapılmış olmalı). Gizli repo istiyorsan script içinde `$Public = $false` yap.

## Push'tan önce — secret kontrol listesi

Bu bir **güvenlik** portfolyosu; geçmişe sızan bir anahtar senin aleyhine bir bulgudur. Repo
secret'lar dışarı alınarak hazırlandı, yine de teyit et:

- [ ] Tüm gerçek API key / token yalnızca `.env`'de (git-ignore), kodda değil —
      `soar/bridge/suricata_to_shuffle.py` her şeyi env değişkeninden okur.
- [ ] `.env.example` yalnızca değişken **adlarını** tutar, değer yok.
- [ ] `TELEGRAM_BOT_TOKEN`, `MISP_KEY`, `PFSENSE_API_SECRET`, `ABUSEIPDB_API_KEY` —
      `.env.example`'da boş, sadece yerelde dolu.
- [ ] Lab SSH parolası `attack-simulation/`'da `CHANGE_ME_LAB_PASS` (gerçeği kaldırıldı).
- [ ] RFC1918 lab IP'leri (`10.10.10.x`, `192.168.1.x`) kalabilir, sorun değil.

`publish.ps1` anahtar-şekilli değerleri tarar ve bulursa durur (`.md`, `.ps1`, `.env.example`
ve simülasyon için bilerek sahte lab kimlik bilgisi içeren `attack-simulation/`'ı atlar).

Gerçek bir secret bir kez commit'lenirse, anahtarı değiştir (rotate) ve geçmişi yeniden yaz
(`git filter-repo`) — yeni bir commit'te silmek yetmez.

## Fark yaratmak için (ilk push'tan sonra)

- Ekran görüntüleri `docs/images/`'te hazır; README zaten onları gömüyor.
- Repoyu GitHub profilinde sabitle (pin).
- Tek bir LinkedIn gönderisi: mimari şeması + `cikarilan-dersler.md`'den bir hikâye.
- Opsiyonel: 2–3 dk demo video (saldırı → tespit → skor → izolasyon), README'ye link.

## Yol haritası (projenin canlı olduğunu gösterir)

- Detection-as-Code: Sigma kuralları + CI (her push'ta kural lint, XML/YAML doğrulama)
- Karar motoruna gerçek enrichment node'ları (AbuseIPDB/GreyNoise/VT)
- Her izolasyon için otomatik olay raporu
- İzolasyon TTL + otomatik geri alma workflow'u
- MISP geri besleme döngüsü (doğrulanan IOC'leri beslemeye geri yaz)
