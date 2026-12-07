# Mimari

## Topoloji

| Rol | Makine | Lab IP | Yönetim IP |
|---|---|---|---|
| Güvenlik duvarı + NIDS | pfSense (WAN'da Suricata) | 10.10.10.1 | 192.168.1.151 |
| SIEM çekirdeği | Wazuh (manager + indexer + dashboard) | 10.10.10.10 | 192.168.1.119 |
| Host hedef | Ubuntu (Wazuh ajan / HIDS) | 10.10.10.20 | 192.168.1.151:2222 |
| Ağ hedefi | Metasploitable | 10.10.10.30 | 192.168.1.152 |
| Saldırgan | Kali | — | 192.168.1.122 |
| SOAR | Shuffle + MISP | — | — |

Lab segmenti `10.10.10.0/24`, pfSense üzerinden `192.168.1.x` yönetim tarafına yönlendirilir.
Lab hedeflerinin **internete outbound NAT'ı yok** — tamamen izole.

## Veri akışı

```mermaid
flowchart TD
    KALI[Kali saldirgan] -->|saldiri| T[Hedefler]
    T --> PF[pfSense WAN - Suricata eve.json]
    PF --> BR[soar-bridge UDP 5140<br/>normalize + yon cevirme<br/>varlik envanteri + dedup]
    BR --> WZ[Wazuh - decoder soar-bridge<br/>kural 100200-100222]
    BR --> SH[Shuffle webhook]
    UBU[Ubuntu ajan<br/>FIM + auditd + SCA + rootcheck] --> WZM[Wazuh manager<br/>kural 100300-100400]
    WZM --> SH
    SH -->|izolasyon| PF
    SH -->|izolasyon| UBU
```

## Kilit tasarım kararı — köprü (bridge)

Suricata pfSense **WAN** arayüzünde durur, yani trafiği **NAT'tan sonra** görür: her iç host,
güvenlik duvarının WAN adresi olarak görünür. Ağ alarmlarını kullanışlı yapan şey
`soar-bridge`:

- **Normalize eder:** Suricata EVE JSON'u Wazuh'un standart `srcip`/`dstip` alanlarına çevirir.
- **Yönü çevirir:** cevap yönündeki alarmlarda (korunan bir sunucudan çıkan `uid=0` veya
  `/etc/shadow` sızıntısı), saldırganın karşı uç olduğunu anlar.
- **Varlık envanteri:** hedef IP:port → makine adı eşlemesi, böylece alarm "hangi sunucu"
  vurulduğunu söyler, sadece IP değil.
- **Dedup:** (kaynak+sid başına 5 dk) alarm fırtınasını engeller.
- Bir kopyayı **Wazuh**'a (SIEM kaydı), bir kopyayı **Shuffle**'a (otomasyon tetikleyici) yollar.

Bu tasarımın çıktığı NAT hatası için bkz. [cikarilan-dersler.md](cikarilan-dersler.md) §1.

## İki katmanlı izolasyon

1. **Ağ (pfSense):** Shuffle, host IP'sini pfSense API ile `KARANTINA` alias'ına ekler →
   ağ geçidinde bloklanır.
2. **Host (ajan):** Wazuh active-response `host-izolasyon.sh`'i host üzerinde çalıştırır →
   yerel iptables, sadece Wazuh manager'a izin verir (rapor edebilsin ve geri alınabilsin).
   Durum, marker dosyasından değil gerçek `SOAR_IZOLE` iptables kuralından okunur.

Korunan altyapı (güvenlik duvarı, SIEM, loopback) ve lab test IP'leri asla izole edilmez —
karar motorunda zorunlu kılınır.
