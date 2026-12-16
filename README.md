# Asset Liability Management — plataforma

Simulação de uma mesa de ALM para a célula de Asset Management da PUC Finance.
Um banco fictício de R$ 100 milhões, uma reunião por semana, um trimestre do banco por reunião.

Esta versão traz a **entrega 1 (nível 0)** e o **ciclo da temporada**: botão de avançar,
liberação de nível na aula, roteiro editável com versões, ajustes de imprevisto, diário do diretor,
simulação da temporada, modo ensaio e armazenamento online no Supabase.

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
- `temporada.py`: em que reunião estamos e em que fase (pronta, ao vivo, encerrada); avançar, desfazer, liberar novidade, reabrir.
- `roteiro.py`: versões do roteiro editadas no app, edição das reuniões futuras, ajustes e diário do diretor.
- `simulador.py`: roda o que falta da temporada com três perfis de turma e aponta problemas.
- `armazenamento.py`: documentos JSON (um por trimestre fechado, a reunião, o estado, as versões do roteiro, o diário),
  em arquivos locais ou no Supabase.
- `configuracao.py`: lê e confere os YAML (erros impedem jogar; avisos aparecem no Painel do diretor).

## Como a temporada anda

Cada reunião passa por três fases, e o Painel do diretor tem um botão principal que leva de uma à outra:

1. **Pronta**: a turma vê só o número e a data da reunião, a ficha da anterior e o banco como terminou.
2. **Ao vivo** (Começar): abertura, aula e comitê. Nas reuniões que abrem nível (R3, R5, R7, R9),
   as operações e telas novas só aparecem quando o diretor clica em **Liberar novidade**, depois da dor e da pergunta.
3. **Encerrada**: o trimestre rodou no último passo do comitê; o resultado fica visível.

**Avançar para a próxima** prepara a reunião seguinte (com prévia do que muda) e pode ser desfeito
enquanto a próxima reunião não começar. Erros de voto se corrigem com **Reabrir**, que desfaz o fechamento.

### Imprevistos

- **Ajustar** (Painel do diretor): trocar, adiar ou tirar um evento; evento extra escrito na hora
  (saque, calote, pedido de crédito, concorrência); ajustar CDI, Copom e Focus; marcar a data; fechar sem decisões.
- **Editor do roteiro**: reescrever qualquer reunião que ainda não aconteceu, mudar o caminho dos juros,
  inserir, juntar, remover ou trocar reuniões de lugar. Cada mudança vira uma versão (com motivo) e dá para voltar.
  Ao salvar, o app simula o que falta a partir do banco de hoje e avisa se o banco quebra ou se a dor some.
- **Diário do diretor**: tudo o que foi ajustado, quando e por quê.
- **Modo ensaio**: uma cópia do banco para testar a próxima reunião sem salvar nada; a turma não vê.

O `config/roteiro.yaml` é a versão 0 e nunca é alterado pelo app.

## Telas

Entrada, Visão geral, Balanço, Resultado, Eventos, Central de operações (crédito e taxa dos depósitos),
Comitê da semana, Fechamento do trimestre, Histórico de decisões, Fichas das reuniões,
Painel do diretor, Editor do roteiro, Diário do diretor e Equipe (presença).

As outras telas do plano aparecem no menu com cadeado e a reunião em que abrem.
Quando o nível libera uma tela que ainda não foi feita, ela avisa "em construção".

## Regras e simplificações da simulação

- Juros do trimestre = taxa anual ÷ 4. Com CDI a 14%, a margem inicial é 0,85 por trimestre (3,4 por ano, ROE de 17%).
- Empréstimos pagam juros e parcelas iguais de principal em caixa, todo trimestre.
- A LFT rende a Selic (na simulação, Selic = CDI) e só paga no vencimento; os juros se somam ao valor.
- Depósitos rendem 90% do CDI e os juros se somam ao saldo, como num CDB.
- Saques automáticos: para cada ponto de CDI que a concorrência paga a mais, saem 0,4% dos depósitos no trimestre.
- Calote só como evento. Sem compulsório e sem Basileia completa no 1º semestre.
- Taxa dos depósitos como decisão do nível 0: proposta no plano de telas, ainda a confirmar.
- Linha de emergência: se o caixa ficar negativo, o banco resgata a interbancária e, se faltar, toma um
  empréstimo a CDI + 4% a.a., devolvido sozinho quando sobra caixa acima de 5% dos depósitos (hipótese a validar).

## Hospedagem (Streamlit Community Cloud + Supabase)

O Streamlit Cloud apaga os arquivos quando o app reinicia. Para o estado sobreviver, use o Supabase (gratuito):

1. Crie um projeto em supabase.com.
2. No **SQL Editor**, rode o arquivo `supabase/esquema.sql` (cria a tabela `alm_docs`).
3. Em **Project Settings → API**, copie a **Project URL** e a chave **service_role** (secreta).
4. No Streamlit Cloud, em **Manage app → Settings → Secrets**, cole:

```toml
senha_diretor = "uma-senha-sua"
supabase_url = "https://SEU-PROJETO.supabase.co"
supabase_key = "a-chave-service_role"
partida = "temporada-1"
```

Sem `supabase_url` e `supabase_key`, o app grava em arquivos locais (bom para testar no computador).
O Painel do diretor mostra onde o estado está sendo salvo e tem um botão para exportar a temporada inteira em JSON.

## Próximas entregas

| Entrega | Para | Conteúdo |
| --- | --- | --- |
| 2 | R3 | Mercado e cenário, LFT negociável, Novo no cardápio, Fichas, ponte da margem pronta para a R4 |
| 3 | R5 | Liquidez, Risco, semáforo de limites, CDB prefixado, cargos |
| 4 | R7 | Curva de juros, LTN, NTN-F, NTN-B, CDB IPCA+ |
| 5 | R9 | DI futuro |
| 6 | R11 | Retrospectiva |
| 7 | mai–jun | Temporadas e dados de mercado reais |
