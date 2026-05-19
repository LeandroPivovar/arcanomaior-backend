import unittest
import json
from astro_engine import calculate_birth_chart
from app import app

class TestAstroAPI(unittest.TestCase):
    
    def setUp(self):
        # Configura o Flask test client para os testes de integração
        self.app = app.test_client()
        self.app.testing = True
        
        # Perfil de teste: Barack Obama (Conforme registros oficiais)
        # Nascido em 4 de Agosto de 1961, às 19:24 em Honolulu, Havaí
        # Placements esperados: Sol em Leão, Lua em Gêmeos, Ascendente em Aquário
        self.obama_payload = {
            "name": "Barack Obama",
            "birth_date": "1961-08-04",
            "birth_time": "19:24:00",
            "timezone": "Pacific/Honolulu",
            "latitude": 21.3069,
            "longitude": -157.8583,
            "house_system": "P"
        }

    def test_direct_engine_calculation(self):
        """
        Testa a lógica de cálculo direto do motor astrológico (astro_engine.py).
        """
        print("\n[TEST] Iniciando teste do motor astrológico (astro_engine.py)...")
        chart = calculate_birth_chart(
            name=self.obama_payload["name"],
            birth_date=self.obama_payload["birth_date"],
            birth_time=self.obama_payload["birth_time"],
            timezone_str=self.obama_payload["timezone"],
            latitude=self.obama_payload["latitude"],
            longitude=self.obama_payload["longitude"],
            house_system=self.obama_payload["house_system"]
        )
        
        # Validar as estruturas principais
        self.assertIn("meta", chart)
        self.assertIn("subject", chart)
        self.assertIn("planets", chart)
        self.assertIn("houses", chart)
        self.assertIn("angles", chart)
        self.assertIn("aspects", chart)
        
        # Validar dados do indivíduo
        self.assertEqual(chart["subject"]["name"], "Barack Obama")
        
        # Mapear planetas em um dicionário para facilidade de verificação
        planets_dict = {p["id"]: p for p in chart["planets"]}
        
        # Verificar o Sol em Leão
        self.assertIn("sun", planets_dict)
        self.assertEqual(planets_dict["sun"]["sign"], "Leão")
        self.assertEqual(planets_dict["sun"]["sign_id"], "leo")
        print(f" -> Sol de Obama calculado: {planets_dict['sun']['formatted_position']} na casa {planets_dict['sun']['house']} (Esperado: Leão) - OK!")
        
        # Verificar a Lua em Gêmeos
        self.assertIn("moon", planets_dict)
        self.assertEqual(planets_dict["moon"]["sign"], "Gêmeos")
        self.assertEqual(planets_dict["moon"]["sign_id"], "gemini")
        print(f" -> Lua de Obama calculada: {planets_dict['moon']['formatted_position']} na casa {planets_dict['moon']['house']} (Esperado: Gêmeos) - OK!")
        
        # Verificar o Ascendente em Aquário
        asc = chart["angles"]["ascendant"]
        self.assertEqual(asc["sign"], "Aquário")
        self.assertEqual(asc["sign_id"], "aquarius")
        print(f" -> Ascendente de Obama calculado: {asc['formatted_position']} (Esperado: Aquário) - OK!")
        
        # Verificar o Meio do Céu (MC) em Escorpião
        mc = chart["angles"]["midheaven"]
        self.assertEqual(mc["sign"], "Escorpião")
        self.assertEqual(mc["sign_id"], "scorpio")
        print(f" -> Meio do Céu de Obama calculado: {mc['formatted_position']} (Esperado: Escorpião) - OK!")

        # Verificar se as casas de 1 a 12 foram preenchidas
        self.assertEqual(len(chart["houses"]), 12)
        print(" -> Estrutura das 12 casas calculada com sucesso - OK!")
        
        # Verificar se aspectos foram encontrados
        self.assertTrue(len(chart["aspects"]) > 0)
        print(f" -> {len(chart['aspects'])} aspectos astrológicos detectados com sucesso - OK!")

    def test_api_health_check(self):
        """
        Testa a rota de checagem de saúde (/api/health).
        """
        print("\n[TEST] Testando a rota de saúde (/api/health)...")
        response = self.app.get('/api/health')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.data)
        self.assertEqual(data["status"], "healthy")
        self.assertIn("supported_house_systems", data)
        print(" -> Rota de saúde retornou 200 e status healthy - OK!")

    def test_api_chart_calculation(self):
        """
        Testa a rota principal do cálculo (/api/chart).
        """
        print("\n[TEST] Testando a rota de cálculo do mapa (/api/chart) com dados do Obama...")
        response = self.app.post(
            '/api/chart',
            data=json.dumps(self.obama_payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.data)
        self.assertEqual(data["subject"]["name"], "Barack Obama")
        self.assertIn("planets", data)
        self.assertIn("houses", data)
        self.assertIn("aspects", data)
        print(" -> Rota de cálculo retornou 200 com payload astrológico estruturado - OK!")

    def test_api_invalid_payload(self):
        """
        Testa validações de payloads incompletos.
        """
        print("\n[TEST] Testando validações de payload incompleto...")
        incomplete_payload = {
            "name": "Sem data",
            "birth_time": "12:00",
            "timezone": "America/Sao_Paulo",
            "latitude": -23.55,
            "longitude": -46.63
        }
        response = self.app.post(
            '/api/chart',
            data=json.dumps(incomplete_payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.data)
        self.assertEqual(data["error"], "Bad Request")
        self.assertIn("Campos obrigatórios ausentes", data["message"])
        print(" -> Validação de dados ausentes funcionando perfeitamente - OK!")

    def test_api_invalid_timezone(self):
        """
        Testa validação de fuso horário inválido.
        """
        print("\n[TEST] Testando fuso horário inválido...")
        invalid_tz_payload = self.obama_payload.copy()
        invalid_tz_payload["timezone"] = "America/Qualquer_Lugar_Errado"
        
        response = self.app.post(
            '/api/chart',
            data=json.dumps(invalid_tz_payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.data)
        self.assertEqual(data["error"], "Bad Request")
        self.assertIn("desconhecido", data["message"])
        print(" -> Validação de fuso horário inexistente funcionando perfeitamente - OK!")

    def test_api_invalid_coordinates(self):
        """
        Testa validações de coordenadas geográficas fora do limite.
        """
        print("\n[TEST] Testando coordenadas fora dos limites (-90 a 90 / -180 a 180)...")
        invalid_coord_payload = self.obama_payload.copy()
        invalid_coord_payload["latitude"] = 95.0 # Limite é 90
        
        response = self.app.post(
            '/api/chart',
            data=json.dumps(invalid_coord_payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.data)
        self.assertEqual(data["error"], "Bad Request")
        self.assertIn("A latitude deve estar entre -90.0 e 90.0", data["message"])
        print(" -> Validação de limites de coordenadas funcionando perfeitamente - OK!")

if __name__ == '__main__':
    unittest.main()
