import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from coleta_precos import Preco, extrair_precos, parse_preco_br, validar

HTML = (Path(__file__).parent.parent / "dados_exemplo" / "pagina_precos.html").read_text(
    encoding="utf-8"
)


class TestParsePrecoBr(unittest.TestCase):
    def test_milhar_e_centavos(self):
        self.assertEqual(parse_preco_br("R$ 1.234,56"), 1234.56)

    def test_sem_milhar(self):
        self.assertEqual(parse_preco_br("182,50"), 182.50)

    def test_formato_invalido(self):
        with self.assertRaises(ValueError):
            parse_preco_br("consultar")


class TestColetaEValidacao(unittest.TestCase):
    def test_extrai_todas_as_linhas(self):
        self.assertEqual(len(extrair_precos(HTML)), 7)

    def test_remove_duplicado_e_barra_variacao_suspeita(self):
        aprovados, problemas = validar(extrair_precos(HTML), hoje=date(2026, 12, 16))
        # 7 coletados - 1 duplicado idêntico - 1 erro de digitação = 5
        self.assertEqual(len(aprovados), 5)
        self.assertEqual(len(problemas), 1)
        self.assertIn("variação suspeita", problemas[0])

    def test_duplicado_divergente_vai_para_revisao(self):
        precos = [
            Preco(date(2026, 12, 10), "Ovo branco", "Praça A", "caixa", 182.50),
            Preco(date(2026, 12, 10), "Ovo branco", "Praça A", "caixa", 190.00),
        ]
        aprovados, problemas = validar(precos, hoje=date(2026, 12, 16))
        self.assertEqual(len(aprovados), 1)
        self.assertEqual(len(problemas), 1)


if __name__ == "__main__":
    unittest.main()
