# Asset Liability Management — plataforma

Simulação de uma mesa de ALM para a célula de Asset Management da PUC Finance.
Um banco fictício de R$ 100 milhões, uma reunião por semana, um trimestre do banco por reunião.

Esta é a **entrega 1 (nível 0)**: tudo o que a R1 precisa.

## Como rodar

```bash
pip install -r requirements.txt
streamlit run app.py
```

Abre em `http://localhost:8501`. A senha padrão do diretor é `diretor`. Para trocar, crie
`.streamlit/secrets.toml` (veja o `.example`) ou defina a variável `ALM_SENHA_DIRETOR`.

Testes do motor:

```bash
pytest
```

## Como está organizado

Três camadas, como no planejamento:

| Pasta | O que tem |
| --- | --- |
| `motor/` | Regras financeiras em Python puro, sem interface. Testadas em `tests/`. |
| `config/` | Roteiro da temporada, eventos e balanço inicial em YAML. Edite aqui, sem mexer em código. |
| `interface/` | Telas em Streamlit, tema e menu. |

Arquivos do motor:

- `modelos.py`: banco, empréstimos, títulos e resultado do trimestre.
- `simulacao.py`: aplicar operações e rodar um trimestre.
- `metricas.py`: números das telas (spread, margem prevista, liquidez, ROE, antes × depois).
- `rodada.py`: reunião em andamento, propostas, votação e fechamento.
- `armazenamento.py`: um JSON por trimestre fechado em `dados/temporada-1/`, o que permite voltar uma rodada.
- `configuracao.py`: lê e confere os YAML (erros impedem jogar; avisos aparecem no Painel do diretor).

## Telas desta entrega

Entrada, Visão geral, Balanço, Resultado, Eventos, Central de operações (crédito e taxa dos depósitos),
Comitê da semana (pauta das 5 perguntas, votação, revelação), Fechamento do trimestre,
Histórico de decisões, Painel do diretor (versão mínima) e Equipe (presença).

As outras telas do plano já aparecem no menu com cadeado e a reunião em que abrem.
Quando o nível libera uma tela que ainda não foi feita, ela avisa "em construção".

## Regras e simplificações da simulação

- Juros do trimestre = taxa anual ÷ 4. Com CDI a 14%, a margem inicial é 0,85 por trimestre (3,4 por ano, ROE de 17%).
- Empréstimos pagam juros e parcelas iguais de principal em caixa, todo trimestre.
- A LFT rende a Selic (na simulação, Selic = CDI) e só paga no vencimento; os juros se somam ao valor.
- Depósitos rendem 90% do CDI e os juros se somam ao saldo, como num CDB.
- Saques automáticos: para cada ponto de CDI que a concorrência paga a mais, saem 0,4% dos depósitos no trimestre.
- Calote só como evento. Sem compulsório e sem Basileia completa no 1º semestre.
- Taxa dos depósitos como decisão do nível 0: proposta no plano de telas, ainda a confirmar.

## Hospedagem

Esta versão grava o estado em disco. A hospedagem gratuita do Streamlit não guarda arquivos entre reinícios,
então, para pôr online, troque `motor/armazenamento.py` por uma versão que grave num banco de dados
gratuito (os métodos continuam os mesmos).

## Próximas entregas

| Entrega | Para | Conteúdo |
| --- | --- | --- |
| 2 | R3 | Mercado e cenário, LFT negociável, Novo no cardápio, Fichas, ponte da margem pronta para a R4 |
| 3 | R5 | Liquidez, Risco, semáforo de limites, CDB prefixado, cargos |
| 4 | R7 | Curva de juros, LTN, NTN-F, NTN-B, CDB IPCA+ |
| 5 | R9 | DI futuro |
| 6 | R11 | Retrospectiva |
| 7 | mai–jun | Temporadas e dados de mercado reais |
