# Coleta de preços com validação (exemplo sanitizado)

Automação em Python que lê um boletim de preços, padroniza os valores,
valida cada linha **antes** de publicar e entrega um arquivo limpo para
consumo. É a versão de portfólio de um padrão que uso no trabalho —
coleta de preços agropecuários que antes era conferida e anotada
manualmente, uma vez por dia — reescrita com **dados fictícios**, sem
nenhum dado, endereço ou rotina de empresa.

## O problema

Preço de mercado coletado na mão tem três riscos: erro de digitação
(um zero a mais muda a ordem de grandeza), linha duplicada e valor
publicado sem conferência. A automação resolve os três antes da entrega,
e o que parece errado vai para revisão humana em vez de ir para a tela
de quem consome o dado.

## Como funciona

1. **Coleta** — lê a tabela de preços da página do boletim
   (`dados_exemplo/pagina_precos.html`, fictícia neste exemplo).
2. **Padronização** — converte `R$ 1.234,56` para `1234.56` e
   `10/12/2026` para data ISO, rejeitando o que foge do formato.
3. **Validação** — barra preço não positivo, data futura, duplicado
   (idêntico é descartado; divergente vai para revisão) e variação
   diária acima de 30%, que costuma ser erro de digitação.
4. **Entrega** — grava `saida/precos_validados.csv` e o mesmo conteúdo
   em JSON, prontos para planilha, banco ou dashboard, e registra em
   log o que ficou para revisão.

## Como rodar

Somente biblioteca padrão do Python — nada para instalar:

```bash
python coleta_precos.py
python -m unittest discover -s tests -v
```

Saída esperada com os dados de exemplo: 7 linhas coletadas, 5 aprovadas,
1 duplicada removida e 1 barrada por variação suspeita (o erro de
digitação simulado de `R$ 185,00` para `R$ 1.850,00`).

## O que este exemplo demonstra

Web scraping e parsing de HTML, tratamento de formato brasileiro de
número e data, regras de qualidade de dados (duplicidade, variação,
sanidade), logs de revisão, testes automatizados e entrega em formatos
consumíveis (CSV/JSON). Em produção, esse tipo de rotina roda agendada
(crontab / Windows Task Scheduler) e alimenta sistemas de publicação de
dados de mercado.
