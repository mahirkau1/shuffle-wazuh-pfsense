import json
import socket
import time

aksiyon = r'''izole'''
ip = r'''$karar_izole.message.ip'''.strip()
makine = r'''$karar_izole.message.makine'''.strip()
neden = r'''$karar_izole.message.baslik'''.strip()
kural = r'''$karar_izole.message.kural'''.strip()

WAZUH_IP = "192.168.1.119"
WAZUH_PORT = 514

kayit = {"kaynak": "soar", "aksiyon": aksiyon, "ip": ip,
         "makine": makine, "kural": kural, "neden": neden}
satir = "<133>%s soc soar-aksiyon: %s" % (time.strftime("%b %d %H:%M:%S"), json.dumps(kayit))

try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.sendto(satir.encode(), (WAZUH_IP, WAZUH_PORT))
    s.close()
    print(json.dumps({"gonderildi": True, "satir": satir}))
except OSError as e:
    print(json.dumps({"gonderildi": False, "hata": str(e)}))
