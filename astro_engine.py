import datetime
import math
import pytz
import libephemeris as swe

# Signos do Zodíaco em Português e identificadores universais
SIGNS = [
    "Áries", "Touro", "Gêmeos", "Câncer", "Leão", "Virgem",
    "Libra", "Escorpião", "Sagitário", "Capricórnio", "Aquário", "Peixes"
]

SIGN_IDS = [
    "aries", "taurus", "gemini", "cancer", "leo", "virgo",
    "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"
]

# Configuração de corpos celestes suportados
PLANET_CONFIGS = [
    {"id": "sun", "swe_id": swe.SUN, "name": "Sol"},
    {"id": "moon", "swe_id": swe.MOON, "name": "Lua"},
    {"id": "mercury", "swe_id": swe.MERCURY, "name": "Mercúrio"},
    {"id": "venus", "swe_id": swe.VENUS, "name": "Vênus"},
    {"id": "mars", "swe_id": swe.MARS, "name": "Marte"},
    {"id": "jupiter", "swe_id": swe.JUPITER, "name": "Júpiter"},
    {"id": "saturn", "swe_id": swe.SATURN, "name": "Saturno"},
    {"id": "uranus", "swe_id": swe.URANUS, "name": "Urano"},
    {"id": "neptune", "swe_id": swe.NEPTUNE, "name": "Netuno"},
    {"id": "pluto", "swe_id": swe.PLUTO, "name": "Plutão"},
    {"id": "chiron", "swe_id": swe.CHIRON, "name": "Quíron"},
    {"id": "lilith", "swe_id": swe.MEAN_APOG, "name": "Lilith"},
    {"id": "north_node", "swe_id": swe.MEAN_NODE, "name": "Nodo Norte"}
]

# Mapeamento para nomes amigáveis de sistemas de casas do Swiss Ephemeris
HOUSE_SYSTEMS = {
    "P": "Placidus",
    "K": "Koch",
    "E": "Equal",
    "W": "Whole Sign",
    "C": "Campanus",
    "R": "Regiomontanus",
    "M": "Morinus",
    "A": "Equal (Ascendant)",
    "B": "Alcabitius"
}

def get_sign_details(longitude):
    """
    Retorna os detalhes do signo do zodíaco a partir da longitude absoluta (0 a 360).
    """
    longitude_norm = longitude % 360.0
    sign_idx = int(longitude_norm / 30.0)
    sign_deg_raw = longitude_norm % 30.0
    
    deg = int(sign_deg_raw)
    min_raw = (sign_deg_raw - deg) * 60.0
    minute = int(min_raw)
    sec_raw = (min_raw - minute) * 60.0
    second = int(round(sec_raw))
    
    # Ajuste fino para arredondamento que possa bater em 60
    if second >= 60:
        second = 0
        minute += 1
    if minute >= 60:
        minute = 0
        deg += 1
    if deg >= 30:
        deg = 0
        sign_idx = (sign_idx + 1) % 12
        
    sign_name = SIGNS[sign_idx]
    sign_id = SIGN_IDS[sign_idx]
    formatted = f"{deg:02d}° {minute:02d}' {second:02d}\" {sign_name}"
    
    return {
        "sign": sign_name,
        "sign_id": sign_id,
        "degrees": deg,
        "minutes": minute,
        "seconds": second,
        "formatted": formatted
    }

def get_planet_house(longitude, cusps):
    """
    Determina em qual casa (1 a 12) a longitude está localizada,
    considerando as cúspides das casas (vetor de tamanho 12, indexado de 0 a 11).
    """
    for i in range(12):
        c_curr = cusps[i]
        c_next = cusps[(i + 1) % 12]
        
        if c_curr < c_next:
            if c_curr <= longitude < c_next:
                return i + 1
        else: # O intervalo cruza a linha de 360° / 0°
            if longitude >= c_curr or longitude < c_next:
                return i + 1
                
    return 1 # Fallback padrão de segurança

def calculate_aspects(bodies):
    """
    Calcula aspectos astrológicos maiores entre uma lista de corpos celestes e pontos angulares.
    """
    aspects = []
    aspect_definitions = [
        {"name": "Conjunção", "symbol": "☌", "angle": 0.0, "orb": 10.0},
        {"name": "Oposição", "symbol": "☍", "angle": 180.0, "orb": 10.0},
        {"name": "Trígono", "symbol": "△", "angle": 120.0, "orb": 8.0},
        {"name": "Quadratura", "symbol": "□", "angle": 90.0, "orb": 8.0},
        {"name": "Sextil", "symbol": "⚹", "angle": 60.0, "orb": 6.0}
    ]
    
    n = len(bodies)
    for i in range(n):
        for j in range(i + 1, n):
            b1 = bodies[i]
            b2 = bodies[j]
            
            lon1 = b1["longitude"]
            lon2 = b2["longitude"]
            
            diff = abs(lon1 - lon2)
            actual_angle = min(diff, 360.0 - diff)
            
            for asp in aspect_definitions:
                diff_from_aspect = abs(actual_angle - asp["angle"])
                if diff_from_aspect <= asp["orb"]:
                    orb_deg = int(diff_from_aspect)
                    orb_min = int((diff_from_aspect - orb_deg) * 60)
                    
                    aspects.append({
                        "body1_id": b1["id"],
                        "body1_name": b1["name"],
                        "body2_id": b2["id"],
                        "body2_name": b2["name"],
                        "aspect_name": asp["name"],
                        "aspect_symbol": asp["symbol"],
                        "aspect_angle": asp["angle"],
                        "actual_angle": round(actual_angle, 4),
                        "orb": round(diff_from_aspect, 4),
                        "formatted_orb": f"{orb_deg:02d}° {orb_min:02d}'"
                    })
                    
    # Ordena os aspectos pela menor orbe (maior intensidade)
    aspects.sort(key=lambda x: x["orb"])
    return aspects

def calculate_birth_chart(name, birth_date, birth_time, timezone_str, latitude, longitude, house_system="P"):
    """
    Função principal que converte inputs locais, executa os cálculos utilizando o libephemeris
    e estrutura a resposta astrológica completa.
    """
    # 1. Tratar inputs e fuso horário
    try:
        if len(birth_time.split(":")) == 3:
            fmt = "%Y-%m-%d %H:%M:%S"
        else:
            fmt = "%Y-%m-%d %H:%M"
            
        local_dt = datetime.datetime.strptime(f"{birth_date} {birth_time}", fmt)
        tz = pytz.timezone(timezone_str)
        local_dt = tz.localize(local_dt)
        utc_dt = local_dt.astimezone(pytz.utc)
    except Exception as e:
        raise ValueError(f"Erro na conversão de data/hora ou fuso horário: {str(e)}")

    # Validar coordenadas geográficas
    if not (-90.0 <= latitude <= 90.0):
        raise ValueError("A latitude deve estar entre -90.0 e 90.0.")
    if not (-180.0 <= longitude <= 180.0):
        raise ValueError("A longitude deve estar entre -180.0 e 180.0.")
        
    house_sys_char = house_system.upper()
    if house_sys_char not in HOUSE_SYSTEMS:
        raise ValueError(f"Sistema de casas inválido. Escolha um dos seguintes: {list(HOUSE_SYSTEMS.keys())}")

    # 2. Obter Julian Day em UT
    # É retornado (jd_et, jd_ut). Usamos jd_ut (segundo termo do par)
    _, jd_ut = swe.utc_to_jd(
        utc_dt.year, utc_dt.month, utc_dt.day,
        utc_dt.hour, utc_dt.minute, float(utc_dt.second),
        swe.GREG_CAL
    )
    
    # 3. Calcular casas e ângulos (Ascendente, MC, etc.)
    # Retorna (cusps, ascmc)
    # ascmc[0] = ASC, ascmc[1] = MC
    cusps, ascmc = swe.houses_ex(jd_ut, latitude, longitude, house_sys_char)
    
    asc_deg = ascmc[0]
    mc_deg = ascmc[1]
    
    # Descendente e Fundo do Céu são exatamente opostos
    dsc_deg = (asc_deg + 180.0) % 360.0
    ic_deg = (mc_deg + 180.0) % 360.0
    
    asc_sign = get_sign_details(asc_deg)
    mc_sign = get_sign_details(mc_deg)
    dsc_sign = get_sign_details(dsc_deg)
    ic_sign = get_sign_details(ic_deg)
    
    angles_data = {
        "ascendant": {
            "name": "Ascendente",
            "longitude": round(asc_deg, 4),
            "sign": asc_sign["sign"],
            "sign_id": asc_sign["sign_id"],
            "sign_degrees": asc_sign["degrees"],
            "sign_minutes": asc_sign["minutes"],
            "formatted_position": asc_sign["formatted"]
        },
        "midheaven": {
            "name": "Meio do Céu",
            "longitude": round(mc_deg, 4),
            "sign": mc_sign["sign"],
            "sign_id": mc_sign["sign_id"],
            "sign_degrees": mc_sign["degrees"],
            "sign_minutes": mc_sign["minutes"],
            "formatted_position": mc_sign["formatted"]
        },
        "descendant": {
            "name": "Descendente",
            "longitude": round(dsc_deg, 4),
            "sign": dsc_sign["sign"],
            "sign_id": dsc_sign["sign_id"],
            "sign_degrees": dsc_sign["degrees"],
            "sign_minutes": dsc_sign["minutes"],
            "formatted_position": dsc_sign["formatted"]
        },
        "imum_coeli": {
            "name": "Fundo do Céu",
            "longitude": round(ic_deg, 4),
            "sign": ic_sign["sign"],
            "sign_id": ic_sign["sign_id"],
            "sign_degrees": ic_sign["degrees"],
            "sign_minutes": ic_sign["minutes"],
            "formatted_position": ic_sign["formatted"]
        }
    }
    
    # Estruturar casas de 1 a 12
    houses_list = []
    for idx, c_deg in enumerate(cusps):
        c_details = get_sign_details(c_deg)
        houses_list.append({
            "number": idx + 1,
            "cusp_longitude": round(c_deg, 4),
            "sign": c_details["sign"],
            "sign_id": c_details["sign_id"],
            "sign_degrees": c_details["degrees"],
            "sign_minutes": c_details["minutes"],
            "formatted_position": c_details["formatted"]
        })
        
    # 4. Calcular planetas e seus detalhes
    planets_list = []
    bodies_for_aspects = []
    
    # Para o cálculo, usaremos os flags padrões do Swiss Ephemeris.
    # swisseph precisa de swe.FLG_SWIEPH e swe.FLG_SPEED para retornar longitude + velocidades.
    calc_flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    
    for cfg in PLANET_CONFIGS:
        # calc_ut retorna (positions, ret_flags)
        # positions[0]=longitude, positions[1]=latitude, positions[2]=distancia, positions[3]=velocidade
        res, _ = swe.calc_ut(jd_ut, cfg["swe_id"], calc_flags)
        
        lon = res[0]
        lat_cel = res[1]
        dist = res[2]
        speed_lon = res[3]
        
        is_retro = speed_lon < 0.0
        sign_details = get_sign_details(lon)
        house_num = get_planet_house(lon, cusps)
        
        planet_data = {
            "id": cfg["id"],
            "name": cfg["name"],
            "longitude": round(lon, 4),
            "latitude": round(lat_cel, 4),
            "distance": round(dist, 4),
            "speed": round(speed_lon, 4),
            "is_retrograde": is_retro,
            "sign": sign_details["sign"],
            "sign_id": sign_details["sign_id"],
            "sign_degrees": sign_details["degrees"],
            "sign_minutes": sign_details["minutes"],
            "sign_seconds": sign_details["seconds"],
            "formatted_position": sign_details["formatted"],
            "house": house_num
        }
        
        planets_list.append(planet_data)
        
        # Guardar para aspectos
        bodies_for_aspects.append({
            "id": cfg["id"],
            "name": cfg["name"],
            "longitude": lon
        })
        
    # 5. Adicionar Ascendente e MC nos corpos celestes para busca de aspectos aos ângulos
    bodies_for_aspects.append({"id": "asc", "name": "Ascendente", "longitude": asc_deg})
    bodies_for_aspects.append({"id": "mc", "name": "Meio do Céu", "longitude": mc_deg})
    
    # 6. Calcular aspectos
    aspects_list = calculate_aspects(bodies_for_aspects)
    
    # 7. Formatar resposta completa
    return {
        "meta": {
            "julian_day_utc": round(jd_ut, 6),
            "utc_birth_time": utc_dt.isoformat() + "Z" if not utc_dt.isoformat().endswith("Z") else utc_dt.isoformat(),
            "house_system": HOUSE_SYSTEMS[house_sys_char]
        },
        "subject": {
            "name": name,
            "birth_date": birth_date,
            "birth_time": birth_time,
            "timezone": timezone_str,
            "latitude": latitude,
            "longitude": longitude
        },
        "planets": planets_list,
        "houses": houses_list,
        "angles": angles_data,
        "aspects": aspects_list
    }
