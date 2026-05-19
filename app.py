from flask import Flask, request, jsonify
from flask_cors import CORS
import pytz
import datetime
from astro_engine import calculate_birth_chart, HOUSE_SYSTEMS

app = Flask(__name__)
CORS(app)

@app.errorhandler(400)
def bad_request(e):
    return jsonify({
        "error": "Bad Request",
        "message": getattr(e, "description", "Parâmetros inválidos.")
    }), 400

@app.errorhandler(404)
def not_found(e):
    return jsonify({
        "error": "Not Found",
        "message": "O recurso solicitado não foi encontrado."
    }), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({
        "error": "Method Not Allowed",
        "message": "O método HTTP não é permitido para esta rota."
    }), 405

@app.errorhandler(500)
def internal_server_error(e):
    return jsonify({
        "error": "Internal Server Error",
        "message": "Ocorreu um erro interno no servidor."
    }), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """
    Rota simples de checagem de saúde da API.
    """
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.datetime.now(pytz.utc).isoformat() + "Z",
        "message": "Servidor de Mapa Astral ativo e operando.",
        "supported_house_systems": HOUSE_SYSTEMS
    }), 200

@app.route('/api/chart', methods=['POST'])
def get_chart():
    """
    Calcula e retorna as informações completas do Mapa Astral.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({
            "error": "Bad Request",
            "message": "O corpo da requisição deve ser um JSON válido."
        }), 400
        
    # Validar campos obrigatórios
    required_fields = ["birth_date", "birth_time", "timezone", "latitude", "longitude"]
    missing = [field for field in required_fields if field not in data]
    if missing:
        return jsonify({
            "error": "Bad Request",
            "message": f"Campos obrigatórios ausentes: {', '.join(missing)}."
        }), 400
        
    name = data.get("name", "Querido(a) Amigo(a)")
    birth_date = data["birth_date"]
    birth_time = data["birth_time"]
    timezone_str = data["timezone"]
    latitude_val = data["latitude"]
    longitude_val = data["longitude"]
    house_system = data.get("house_system", "P")
    
    # 1. Validar formato da data
    try:
        datetime.datetime.strptime(birth_date, "%Y-%m-%d")
    except ValueError:
        return jsonify({
            "error": "Bad Request",
            "message": "birth_date deve estar no formato YYYY-MM-DD (ex: 1995-10-25)."
        }), 400
        
    # 2. Validar formato da hora (suporta HH:MM ou HH:MM:SS)
    time_parts = str(birth_time).split(":")
    if len(time_parts) not in [2, 3]:
        return jsonify({
            "error": "Bad Request",
            "message": "birth_time deve estar no formato HH:MM ou HH:MM:SS (ex: 15:30 ou 15:30:00)."
        }), 400
    try:
        h = int(time_parts[0])
        m = int(time_parts[1])
        s = int(time_parts[2]) if len(time_parts) == 3 else 0
        if not (0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59):
            raise ValueError()
    except ValueError:
        return jsonify({
            "error": "Bad Request",
            "message": "birth_time inválido. Horas devem estar entre 00 e 23, minutos e segundos entre 00 e 59."
        }), 400
        
    # 3. Validar fuso horário com pytz
    if timezone_str not in pytz.all_timezones_set:
        return jsonify({
            "error": "Bad Request",
            "message": f"Fuso horário '{timezone_str}' desconhecido. Por favor, forneça um timezone válido da base IANA (ex: America/Sao_Paulo)."
        }), 400
        
    # 4. Validar coordenadas
    try:
        latitude = float(latitude_val)
        longitude = float(longitude_val)
    except (TypeError, ValueError):
        return jsonify({
            "error": "Bad Request",
            "message": "latitude e longitude devem ser números reais válidos."
        }), 400
        
    if not (-90.0 <= latitude <= 90.0):
        return jsonify({
            "error": "Bad Request",
            "message": "A latitude deve estar entre -90.0 e 90.0 (Latitude Sul negativa, Norte positiva)."
        }), 400
        
    if not (-180.0 <= longitude <= 180.0):
        return jsonify({
            "error": "Bad Request",
            "message": "A longitude deve estar entre -180.0 e 180.0 (Longitude Oeste negativa, Leste positiva)."
        }), 400
        
    # 5. Validar sistema de casas
    house_sys_char = str(house_system).upper()
    if house_sys_char not in HOUSE_SYSTEMS:
        return jsonify({
            "error": "Bad Request",
            "message": f"Sistema de casas '{house_system}' inválido. Escolha um dos seguintes: {', '.join(HOUSE_SYSTEMS.keys())} ({', '.join(HOUSE_SYSTEMS.values())})."
        }), 400
        
    # Realizar o cálculo
    try:
        chart_result = calculate_birth_chart(
            name=name,
            birth_date=birth_date,
            birth_time=birth_time,
            timezone_str=timezone_str,
            latitude=latitude,
            longitude=longitude,
            house_system=house_sys_char
        )
        return jsonify(chart_result), 200
    except ValueError as val_err:
        return jsonify({
            "error": "Bad Request",
            "message": str(val_err)
        }), 400
    except Exception as err:
        return jsonify({
            "error": "Calculation Error",
            "message": f"Ocorreu um erro ao calcular o mapa astral: {str(err)}"
        }), 500

if __name__ == '__main__':
    # Roda o servidor na porta 5000 por padrão, habilitado para conexões locais e externas
    app.run(host='0.0.0.0', port=5000, debug=True)
