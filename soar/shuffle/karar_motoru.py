import ipaddress, json, re
# =====================================================================
#  Mahir Mini-SOC - Karar Motoru v2 (risk skorlama + 4 katmanli karar)
#  karar_izole.py'nin yerine. Ayni exec.all_fields yollari + soar/korunan mantigi.
#  Cikti karar: oto-izole / onay-iste / bildir / atla  (+ skor, kirilim)
#  NOT: enrichment (abuseipdb/misp/greynoise) node'lari eklenince asagidaki
#       3 satiri gercek node ciktisina (orn. abuseipdb.score) baglayin.
#       YORUMLARDA BILE dolar-isareti kullanmayin: Shuffle onu node sanip patlatir.
# =====================================================================

rule_id = r'''$exec.rule_id'''.strip()
ip      = r'''$exec.all_fields.agent.ip'''.strip()
makine  = r'''$exec.all_fields.agent.name'''.strip()
baslik  = r'''$exec.title'''.strip()
gruplar = r'''$exec.all_fields.rule.groups'''
level_raw = r'''$exec.all_fields.rule.level'''
mitre_raw = r'''$exec.all_fields.rule.mitre.tactic'''
srcip_raw = r'''$exec.all_fields.data.srcip'''
# enrichment node'lari henuz yok -> bos. Eklenince gercek node ciktisina baglanir.
abuse_raw = ""
misp_raw  = ""
grey_raw  = ""

def temiz(v):
    v = (v or "").strip()
    return "" if v.startswith("$") else v

def sayi(v, d=0):
    m = re.search(r'-?\d+', temiz(v)); return int(m.group()) if m else d

level = sayi(level_raw)
abuse = sayi(abuse_raw)
misp  = temiz(misp_raw).lower()
grey  = temiz(grey_raw).lower()
srcip = temiz(srcip_raw)
mitre_l = (temiz(mitre_raw) + " " + baslik + " " + str(gruplar)).lower()

IZOLE_KURALLARI = ["100300", "100310", "100311"]
KORUNAN = ["10.10.10.1/32", "10.10.10.10/32", "192.168.1.119/32", "127.0.0.1/32"]
TEST_IPLERI = ["192.168.1.122"]            # Kali = lab testi
KRITIK = ["privilege", "impact", "credential", "command_and_control", "command and control",
          "exfiltration", "defense_evasion", "t1486", "t1003", "t1548", "t1071", "ransomware"]

def protected(x):
    try:
        a = ipaddress.ip_address(x); return any(a in ipaddress.ip_network(n) for n in KORUNAN)
    except ValueError:
        return False

def skorla():
    s = 0; k = {}
    p = min(level * 2.5, 40); s += p; k["alarm_seviyesi"] = round(p)
    p = abuse / 100 * 25; s += p
    if p: k["abuseipdb"] = round(p)
    if misp and misp not in ("0", "false", "none", "[]"): s += 20; k["misp"] = 20
    if grey in ("malicious", "targeted"): s += 10; k["greynoise"] = 10
    elif grey in ("benign", "noise"):     s -= 10; k["greynoise"] = -10
    if rule_id in IZOLE_KURALLARI: s += 15; k["privesc_kurali"] = 15
    if any(x in mitre_l for x in KRITIK): s += 15; k["kritik_taktik"] = 15
    return max(0, min(100, round(s))), k

def karar_ver():
    o = {"ip": ip, "makine": makine, "kural": rule_id, "baslik": baslik}
    if "soar" in gruplar:
        o.update(karar="atla", neden="soar grubu, Suricata playbook'u isler", skor=0); return o
    if ip in TEST_IPLERI or srcip in TEST_IPLERI:
        o.update(karar="atla", neden="lab test IP'si", skor=0); return o
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        o.update(karar="bildir", neden="gecersiz IP", skor=0); return o
    if protected(ip):
        o.update(karar="bildir", neden="korunan altyapi, izole edilmez", skor=0); return o
    s, k = skorla(); o["skor"] = s; o["kirilim"] = k
    if   s >= 80: o.update(karar="oto-izole", neden="cok yuksek risk - otomatik mudahale")
    elif s >= 50: o.update(karar="onay-iste", neden="yuksek risk - analist onayi gerekli")
    elif s >= 20: o.update(karar="bildir", neden="orta risk - izle")
    else:         o.update(karar="atla", neden="dusuk risk")
    return o

print(json.dumps(karar_ver(), ensure_ascii=False))
