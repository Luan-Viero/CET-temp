from datetime import date, datetime
from flask import jsonify, request
import requests


def _format_date_br(d: date) -> str:
    """Retorna a data no formato dd/mm/aaaa."""
    return d.strftime("%d/%m/%Y") if d else None


def _data_referencia():
    data_str = request.args.get("data")
    data_ref = None
    if data_str:
        try:
            data_ref = datetime.strptime(data_str, "%Y-%m-%d").date()
        except ValueError:
            return (
                jsonify(
                    {"error": "Formato de data inválido. Use YYYY-MM-DD."}
                ),
                400,
            )
        return data_ref


def _obter_feriados(ano):
    """Retorna lista de datas (YYYY-MM-DD) que são feriados nacionais."""
    cache = getattr(_obter_feriados, "_cache", {})
    if ano in cache:
        return cache[ano]

    try:
        resp = requests.get(
            f"https://brasilapi.com.br/api/feriados/v1/{ano}", timeout=5
        )
        if resp.status_code == 200:
            feriados = [item["date"] for item in resp.json()]
        else:
            raise Exception("Status não 200")
    except Exception:
        # Fallback estático
        feriados = [
            f"{ano}-01-01",
            f"{ano}-04-21",
            f"{ano}-05-01",
            f"{ano}-09-07",
            f"{ano}-10-12",
            f"{ano}-11-02",
            f"{ano}-11-15",
            f"{ano}-12-25",
        ]
    cache[ano] = feriados
    _obter_feriados._cache = cache
    return feriados
