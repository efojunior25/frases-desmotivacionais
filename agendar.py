#!/usr/bin/env python3
"""Passa para o frases.json as frases da fila que já chegaram no dia.

Só lê os lotes de fila/ com "status": "aprovado". Cada frase tem "data" (AAAA-MM-DD).
Publica no máximo POR_DIA por dia; se um dia falhar, as atrasadas saem nos dias seguintes.

Uso: python3 agendar.py
"""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent
POR_DIA = 2


def publicar(raiz, hoje):
    """Acrescenta as frases do dia e devolve a lista do que entrou."""
    arquivo = raiz / "frases.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    no_site = {f["texto"] for f in dados["frases"]}
    vagas = POR_DIA - sum(f.get("data") == hoje for f in dados["frases"])

    pendentes = []
    for lote in sorted((raiz / "fila").glob("*.json")):
        conteudo = json.loads(lote.read_text(encoding="utf-8"))
        if conteudo.get("status") != "aprovado":
            continue
        pendentes += [f for f in conteudo["frases"]
                      if f.get("data") and f["data"] <= hoje and f["texto"] not in no_site]
    pendentes.sort(key=lambda f: f["data"])

    novas = [{"texto": f["texto"], "categoria": f["categoria"], "data": hoje}
             for f in pendentes[:max(vagas, 0)]]
    if novas:
        dados["frases"] += novas
        arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return novas


if __name__ == "__main__":
    hoje = datetime.now(ZoneInfo("America/Fortaleza")).date().isoformat()
    novas = publicar(RAIZ, hoje)
    for f in novas:
        print(f"+ [{f['categoria']}] {f['texto']}")
    print(f"{len(novas)} frase(s) nova(s) em {hoje}.")
