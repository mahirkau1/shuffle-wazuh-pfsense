import ipaddress
import json

rule_id = r'''$exec.rule_id'''.strip()
ip = r'''$exec.all_fields.agent.ip'''.strip()
makine = r'''$exec.all_fields.agent.name'''.strip()
baslik = r'''$exec.title'''.strip()
gruplar = r'''$exec.all_fields.rule.groups'''

IZOLE_KURALLARI = ["100300", "100310", "100311"]
KORUNAN = ["10.10.10.1/32", "10.10.10.10/32", "192.168.1.119/32", "127.0.0.1/32"]


def karar_ver():
    sonuc = {"karar": "bildir", "ip": ip, "makine": makine, "kural": rule_id, "baslik": baslik}
    # Suricata (soar) alarmlari diger playbook'ta islenir, burada atla
    if "soar" in gruplar:
        sonuc["karar"] = "atla"
        sonuc["neden"] = "soar grubu, Suricata playbook'u isler"
        return sonuc
    try:
        adres = ipaddress.ip_address(ip)
    except ValueError:
        sonuc["neden"] = "gecersiz IP, sadece bildir"
        return sonuc
    if any(adres in ipaddress.ip_network(n) for n in KORUNAN):
        sonuc["neden"] = "korunan altyapi, izole edilmez"
        return sonuc
    if rule_id in IZOLE_KURALLARI:
        sonuc["karar"] = "izole"
        sonuc["neden"] = "ele gecirme belirtisi (kural %s)" % rule_id
    else:
        sonuc["neden"] = "izleme gerektirir, sadece bildir"
    return sonuc


print(json.dumps(karar_ver()))
