"""Coleta e validação de preços a partir de um boletim público (exemplo).

Versão de portfólio, com dados fictícios: reproduz o padrão de uma
automação real de coleta de preços — ler a fonte, padronizar os valores,
validar antes de publicar e entregar um arquivo limpo para consumo —
sem nenhum dado, endereço ou rotina de empresa.

Uso:
    python coleta_precos.py
    python coleta_precos.py --entrada dados_exemplo/pagina_precos.html --saida saida/precos.csv

Somente biblioteca padrão: nenhum pacote precisa ser instalado.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("coleta_precos")

# Variação diária acima disso é tratada como suspeita e vai para revisão,
# em vez de ser publicada direto.
VARIACAO_MAXIMA = 0.30


@dataclass(frozen=True)
class Preco:
    data: date
    produto: str
    praca: str
    unidade: str
    preco: float

    @property
    def chave(self) -> tuple[date, str, str]:
        return (self.data, self.produto.lower(), self.praca.lower())


class TabelaPrecosParser(HTMLParser):
    """Extrai as linhas da primeira tabela de preços da página."""

    def __init__(self) -> None:
        super().__init__()
        self.linhas: list[list[str]] = []
        self._linha: list[str] | None = None
        self._celula: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "tr":
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None:
            self._celula = []

    def handle_data(self, data: str) -> None:
        if self._celula is not None:
            self._celula.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._linha is not None and self._celula is not None:
            self._linha.append(" ".join("".join(self._celula).split()))
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            if any(self._linha):
                self.linhas.append(self._linha)
            self._linha = None


def parse_preco_br(texto: str) -> float:
    """'R$ 1.234,56' -> 1234.56 ; '182,50' -> 182.5"""
    limpo = texto.replace("R$", "").strip()
    if not re.fullmatch(r"-?\d{1,3}(\.\d{3})*(,\d+)?|-?\d+(,\d+)?", limpo):
        raise ValueError(f"preço fora do formato esperado: {texto!r}")
    return float(limpo.replace(".", "").replace(",", "."))


def parse_data_br(texto: str) -> date:
    return datetime.strptime(texto.strip(), "%d/%m/%Y").date()


def extrair_precos(html: str) -> list[Preco]:
    parser = TabelaPrecosParser()
    parser.feed(html)

    precos: list[Preco] = []
    for linha in parser.linhas:
        if len(linha) != 5 or linha[0].lower() == "data":
            continue  # cabeçalho ou linha que não é de preço
        data_txt, produto, praca, unidade, preco_txt = linha
        precos.append(
            Preco(
                data=parse_data_br(data_txt),
                produto=produto,
                praca=praca,
                unidade=unidade,
                preco=parse_preco_br(preco_txt),
            )
        )
    return precos


def validar(
    precos: list[Preco], hoje: date | None = None
) -> tuple[list[Preco], list[str]]:
    """Separa o que pode ser publicado do que precisa de revisão humana."""
    hoje = hoje or date.today()
    aprovados: list[Preco] = []
    problemas: list[str] = []
    vistos: dict[tuple[date, str, str], Preco] = {}
    ultimo_preco: dict[tuple[str, str], Preco] = {}

    for preco in sorted(precos, key=lambda p: (p.data, p.produto, p.praca)):
        if preco.preco <= 0:
            problemas.append(f"preço não positivo ignorado: {preco}")
            continue
        if preco.data > hoje:
            problemas.append(f"data futura ignorada: {preco}")
            continue

        anterior = vistos.get(preco.chave)
        if anterior is not None:
            if anterior.preco != preco.preco:
                problemas.append(
                    f"duplicado com preço divergente em {preco.data} "
                    f"{preco.produto}/{preco.praca}: {anterior.preco} x {preco.preco}"
                )
            continue  # duplicado idêntico: mantém só o primeiro

        referencia = ultimo_preco.get((preco.produto.lower(), preco.praca.lower()))
        if referencia is not None and referencia.preco > 0:
            variacao = abs(preco.preco - referencia.preco) / referencia.preco
            if variacao > VARIACAO_MAXIMA:
                problemas.append(
                    f"variação suspeita de {variacao:.0%} em {preco.data} "
                    f"{preco.produto}/{preco.praca}: "
                    f"{referencia.preco} -> {preco.preco} (revisar antes de publicar)"
                )
                continue

        vistos[preco.chave] = preco
        ultimo_preco[(preco.produto.lower(), preco.praca.lower())] = preco
        aprovados.append(preco)

    return aprovados, problemas


def gravar_csv(precos: list[Preco], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["data", "produto", "praca", "unidade", "preco"])
        for p in precos:
            escritor.writerow(
                [p.data.isoformat(), p.produto, p.praca, p.unidade, f"{p.preco:.2f}"]
            )


def gravar_json(precos: list[Preco], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    registros = [
        {**asdict(p), "data": p.data.isoformat()} for p in precos
    ]
    destino.write_text(
        json.dumps(registros, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    base = Path(__file__).parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--entrada",
        type=Path,
        default=base / "dados_exemplo" / "pagina_precos.html",
        help="arquivo HTML do boletim de preços",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=base / "saida" / "precos_validados.csv",
        help="CSV de saída (um JSON com o mesmo nome é gerado ao lado)",
    )
    args = parser.parse_args(argv)

    html = args.entrada.read_text(encoding="utf-8")
    coletados = extrair_precos(html)
    aprovados, problemas = validar(coletados)

    for problema in problemas:
        log.warning(problema)

    gravar_csv(aprovados, args.saida)
    gravar_json(aprovados, args.saida.with_suffix(".json"))
    log.info(
        "coletados=%d aprovados=%d para_revisao=%d saida=%s",
        len(coletados),
        len(aprovados),
        len(problemas),
        args.saida,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
