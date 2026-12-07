import json

ip = r'''$karar_izole.message.ip'''.strip()
makine = r'''$karar_izole.message.makine'''.strip()
alias_raw = r'''$pfsense_karantina_oku.body'''

aliaslar = json.loads(alias_raw)["data"]
veri = next(a for a in aliaslar if a.get("name") == "KARANTINA")
adresler = list(veri.get("address") or [])
aciklamalar = list(veri.get("detail") or [])
while len(aciklamalar) < len(adresler):
    aciklamalar.append("")

if ip in adresler:
    print(json.dumps({"degisiklik": False, "ip": ip}))
else:
    adresler.append(ip)
    aciklamalar.append(("SOAR izole: " + makine)[:60])
    print(json.dumps({"degisiklik": True, "ip": ip,
                      "body": {"id": veri["id"], "address": adresler, "detail": aciklamalar}}))
