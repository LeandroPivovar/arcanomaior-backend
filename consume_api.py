"""
consume_api.py
==============
Consome a API de Mapa Astral e gera interpretações astrológicas
via Google Gemini, retornando o resultado final em JSON.

Ordem das interpretações:
  1. Ascendente  2. Lua  3. Mercúrio  4. Plutão  5. Júpiter  6. Marte  7. Sol

Configuração:
  Preencha o arquivo .env com: GEMINI_API_KEY=sua_chave_aqui

Uso:
  python consume_api.py                      # Perfil padrão (Barack Obama) → imprime JSON
  python consume_api.py interactive          # Modo de entrada manual → imprime JSON
  python consume_api.py --save               # Salva resultado em mapa_astral.json
  python consume_api.py --no-gemini          # Apenas dados do mapa, sem interpretações
"""

import os
import sys
import json
import time
import requests
import google.generativeai as genai
from dotenv import load_dotenv

# ─── Carrega .env ───────────────────────────────────────────
load_dotenv()

# ─── Configurações ──────────────────────────────────────────
_DEFAULT_ASTRO_URL = "http://localhost:5000/api/chart"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL   = os.environ.get("GEMINI_MODEL",   "gemini-1.5-flash")
ASTRO_API_URL  = os.environ.get("ASTRO_API_URL",  _DEFAULT_ASTRO_URL)

INTERPRETATION_ORDER = [
    {"key": "ascendant", "label": "Ascendente"},
    {"key": "moon",      "label": "Lua"},
    {"key": "mercury",   "label": "Mercúrio"},
    {"key": "pluto",     "label": "Plutão"},
    {"key": "jupiter",   "label": "Júpiter"},
    {"key": "mars",      "label": "Marte"},
    {"key": "sun",       "label": "Sol"},
]

DEFAULT_PAYLOAD = {
    "name": "Barack Obama",
    "birth_date": "1961-08-04",
    "birth_time": "19:24",
    "timezone": "Pacific/Honolulu",
    "latitude": 21.3069,
    "longitude": -157.8583,
    "house_system": "P",
}


# ─── API de Mapa Astral ─────────────────────────────────────

def fetch_chart(payload: dict) -> dict:
    _log("Consultando API de Mapa Astral...")
    try:
        resp = requests.post(ASTRO_API_URL, json=payload, timeout=15)
    except requests.exceptions.ConnectionError:
        _abort("Não foi possível conectar à API Flask. Execute: python app.py")

    if resp.status_code != 200:
        err = resp.json() if "application/json" in resp.headers.get("Content-Type", "") else {}
        _abort(f"API retornou erro {resp.status_code}: {err.get('message', resp.text)}")

    return resp.json()


# ─── Extração de contexto por ponto ─────────────────────────

def extract_point_context(chart: dict, key: str) -> dict | None:
    planets_dict = {p["id"]: p for p in chart["planets"]}
    angles = chart["angles"]

    if key == "ascendant":
        a = angles["ascendant"]
        return {
            "nome": "Ascendente",
            "signo": a["sign"],
            "posicao": a["formatted_position"],
            "casa": 1,
            "é_angulo": True,
        }

    p = planets_dict.get(key)
    if not p:
        return None

    body_aspects = [
        f"{a['body1_name'] if a['body2_id'] == key else a['body2_name']} "
        f"({a['aspect_name']}, orbe {a['formatted_orb']})"
        for a in chart["aspects"]
        if a["body1_id"] == key or a["body2_id"] == key
    ]

    return {
        "nome": p["name"],
        "signo": p["sign"],
        "posicao": p["formatted_position"],
        "casa": p["house"],
        "retrógrado": p["is_retrograde"],
        "aspectos": body_aspects[:8],
        "é_angulo": False,
    }


# ─── Prompt do Gemini ────────────────────────────────────────

def build_chart_summary(chart: dict) -> str:
    angles = chart["angles"]
    lines = [
        f"Ascendente: {angles['ascendant']['formatted_position']}",
        f"Meio do Céu: {angles['midheaven']['formatted_position']}",
    ]
    for p in chart["planets"]:
        retro = " (Retr.)" if p["is_retrograde"] else ""
        lines.append(f"{p['name']}: {p['formatted_position']} — Casa {p['house']}{retro}")
    return "\n".join(lines)


def build_prompt(subject: dict, point_ctx: dict, full_chart_summary: str) -> str:
    nome_nativo = subject["name"]
    nome_ponto  = point_ctx["nome"]
    signo       = point_ctx["signo"]
    posicao     = point_ctx["posicao"]

    linhas = []
    if not point_ctx["é_angulo"]:
        retro = "Sim, em movimento retrógrado" if point_ctx.get("retrógrado") else "Não"
        linhas.append(f"- Casa Astrológica: {point_ctx['casa']}")
        linhas.append(f"- Retrógrado: {retro}")
        if point_ctx.get("aspectos"):
            linhas.append("- Aspectos com outros astros:")
            for asp in point_ctx["aspectos"]:
                linhas.append(f"    • {asp}")
    else:
        linhas.append("- Este é o Ascendente (1ª Casa): ponto que define a máscara social e a abordagem instintiva à vida.")

    return f"""Você é um astrólogo experiente e compassivo, especializado em astrologia ocidental tropical.
Sua missão é interpretar, em Português do Brasil, a influência de um ponto astrológico específico no mapa natal de uma pessoa.

=== DADOS DO NATIVO ===
Nome: {nome_nativo}
Data de nascimento: {subject['birth_date']} às {subject['birth_time']}
Fuso horário: {subject['timezone']}

=== RESUMO DO MAPA (contexto global) ===
{full_chart_summary}

=== PONTO ASTROLÓGICO A INTERPRETAR ===
Ponto: {nome_ponto}
Signo: {signo}
Posição Exata: {posicao}
{chr(10).join(linhas)}

=== INSTRUÇÕES ===
- Escreva uma interpretação astrológica aprofundada e personalizada para {nome_ponto} em {signo} no mapa de {nome_nativo}.
- Leve em conta casa, retrogradação e aspectos listados.
- Linguagem calorosa, direta e acessível — sem jargões técnicos desnecessários.
- 3 a 5 parágrafos coesos e fluidos, sem listas, sem marcadores, sem títulos ou Markdown.
"""


def interpret_with_gemini(model, subject: dict, point_ctx: dict, chart_summary: str) -> str:
    prompt = build_prompt(subject, point_ctx, chart_summary)
    try:
        resp = model.generate_content(prompt)
        return resp.text.strip()
    except Exception as e:
        return f"[Erro ao gerar interpretação: {str(e)}]"


# ─── Saída JSON ──────────────────────────────────────────────

def output_json(data: dict, save: bool):
    """Imprime o JSON no stdout e, opcionalmente, salva em arquivo."""
    output_str = json.dumps(data, ensure_ascii=False, indent=2)
    print(output_str)

    if save:
        filename = "mapa_astral.json"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(output_str)
        _log(f"Resultado salvo em: {filename}")


# ─── Helpers internos ────────────────────────────────────────

def _log(msg: str):
    """Escreve mensagens de progresso no stderr (não polui o JSON do stdout)."""
    print(f"[INFO] {msg}", file=sys.stderr)

def _abort(msg: str):
    print(f"[ERRO] {msg}", file=sys.stderr)
    sys.exit(1)


# ─── Fluxo principal ─────────────────────────────────────────

def main():
    use_gemini = "--no-gemini" not in sys.argv
    save       = "--save" in sys.argv
    interactive = len(sys.argv) > 1 and sys.argv[1].lower() == "interactive"

    # ── Coleta do payload ──────────────────────────────────
    if interactive:
        _log("Modo interativo — preencha os dados de nascimento:")
        try:
            name       = input("Nome completo: ").strip() or "Querido Buscador"
            birth_date = input("Data (AAAA-MM-DD): ").strip()
            birth_time = input("Hora (HH:MM): ").strip()
            timezone   = input("Fuso horário IANA (ex: America/Sao_Paulo): ").strip()
            latitude   = float(input("Latitude decimal (ex: -23.5505): "))
            longitude  = float(input("Longitude decimal (ex: -46.6333): "))
            payload = {
                "name": name, "birth_date": birth_date, "birth_time": birth_time,
                "timezone": timezone, "latitude": latitude, "longitude": longitude,
                "house_system": "P",
            }
        except Exception as e:
            _log(f"Entrada inválida ({e}). Usando perfil padrão.")
            payload = DEFAULT_PAYLOAD
    else:
        _log("Usando perfil de teste padrão (Barack Obama). Use 'interactive' para entrada manual.")
        payload = DEFAULT_PAYLOAD

    # ── Cálculo do mapa ────────────────────────────────────
    chart = fetch_chart(payload)
    _log("Mapa astral calculado com sucesso.")

    # ── Resultado base: mapa completo da API ───────────────
    result = {
        "meta": chart["meta"],
        "subject": chart["subject"],
        "planets": chart["planets"],
        "houses": chart["houses"],
        "angles": chart["angles"],
        "aspects": chart["aspects"],
        "interpretations": {}
    }

    # ── Interpretações via Gemini ──────────────────────────
    if not use_gemini:
        _log("Interpretações desativadas (--no-gemini). Retornando apenas dados do mapa.")
        output_json(result, save)
        return

    if not GEMINI_API_KEY:
        _log("AVISO: GEMINI_API_KEY não configurada no .env. Retornando apenas dados do mapa.")
        output_json(result, save)
        return

    genai.configure(api_key=GEMINI_API_KEY)
    gemini_model  = genai.GenerativeModel(GEMINI_MODEL)
    chart_summary = build_chart_summary(chart)
    subject       = chart["subject"]

    _log(f"Gerando {len(INTERPRETATION_ORDER)} interpretações com o modelo {GEMINI_MODEL}...")

    for idx, item in enumerate(INTERPRETATION_ORDER, start=1):
        key   = item["key"]
        label = item["label"]

        _log(f"[{idx}/{len(INTERPRETATION_ORDER)}] Interpretando: {label}...")

        point_ctx = extract_point_context(chart, key)
        if point_ctx is None:
            _log(f"Dados de '{label}' não encontrados no mapa. Pulando.")
            result["interpretations"][key] = None
            continue

        interpretacao = interpret_with_gemini(gemini_model, subject, point_ctx, chart_summary)
        result["interpretations"][key] = {
            "label":     label,
            "sign":      point_ctx["signo"],
            "position":  point_ctx["posicao"],
            "house":     point_ctx.get("casa"),
            "retrograde": point_ctx.get("retrógrado", False),
            "text":      interpretacao,
        }

        # Pausa entre requisições para respeitar rate limits
        if idx < len(INTERPRETATION_ORDER):
            time.sleep(1.2)

    _log("Interpretações concluídas. Gerando JSON final...")

    # ── Saída JSON ─────────────────────────────────────────
    output_json(result, save)


if __name__ == "__main__":
    main()
