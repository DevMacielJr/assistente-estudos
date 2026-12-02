# Assistente de Estudos com IA

Aplicação para fazer perguntas sobre PDFs das disciplinas, como slides, apostilas e listas. As respostas se baseiam no material enviado e **citam o arquivo, a página e o trecho usados**.

> 🚧 **Em desenvolvimento.** A estrutura inicial, as tabelas do banco, a extração de texto, o envio de PDFs, a busca vetorial e as respostas com citações estão prontos na API. A interface web ainda não foi implementada. Veja o [roteiro](#roteiro).

## Prints

_Os prints serão incluídos quando a interface estiver pronta._

<!--
![Envio de PDF](docs/images/upload.png)
![Resposta com fontes](docs/images/resposta.png)
-->

## Tecnologias

| Camada | Tecnologia | Situação |
|---|---|---|
| Back-end | Python 3.13 e FastAPI | Estrutura pronta |
| Banco | PostgreSQL 17 e pgvector | Tabelas, migrações (Alembic) e busca vetorial prontas |
| Leitura de PDF | pypdfium2 | Extração e divisão em chunks prontas |
| Embeddings | Voyage AI (`voyage-4`, 1024 dimensões) | Geração no envio dos PDFs e na busca pronta |
| Respostas | API do Claude (`claude-sonnet-5-5`, SDK `anthropic`) | Respostas com citações prontas |
| Front-end | React, Vite e TypeScript | Etapa 7 |
| Ambiente e qualidade | Docker Compose, uv, pytest, Ruff e mypy | Configurados para o back-end |

## Como rodar

**Pré-requisitos:** Git e Docker com Docker Compose. Não é preciso instalar Python nem PostgreSQL.

1. Clone o repositório e entre na pasta do projeto.
2. Crie o arquivo `.env`:

   ```bash
   cp .env.example .env
   ```

3. No `.env`, troque o valor de `POSTGRES_PASSWORD` e preencha `VOYAGE_API_KEY`. Sem essa chave, a API funciona, mas o envio de PDFs e a busca não. Se a chave foi criada na plataforma do Voyage, e não no MongoDB Atlas, use `VOYAGE_BASE_URL=https://api.voyageai.com/v1`. Para fazer perguntas, preencha também `ANTHROPIC_API_KEY`, com uma chave do Console da Anthropic de uma conta com créditos.
4. Inicie o projeto:

   ```bash
   docker compose up -d --build
   ```

5. Crie ou atualize as tabelas:

   ```bash
   docker compose exec backend alembic upgrade head
   ```

6. Acesse:
   - Verificação da API e do banco: <http://localhost:8001/api/health>
   - Documentação interativa: <http://localhost:8001/docs>

O primeiro acesso pode falhar por alguns segundos, enquanto a API inicia. Se uma porta já estiver em uso, altere `BACKEND_PORT` ou `DB_PORT` no `.env` e execute o passo 4 de novo. Sempre que baixar uma versão com novas migrações, repita os passos 4 e 5.

Depois de alterar o `.env`, execute `docker compose up -d`. O comando `docker compose restart` **não** carrega os novos valores.

### Enviar um PDF

> **Atenção:** o texto do PDF é enviado à Voyage AI.

Abra <http://localhost:8001/docs>, clique em `POST /api/documents` e em **Try it out**, escolha o arquivo e clique em **Execute**. No PowerShell, também é possível usar:

```powershell
curl.exe -F "file=@caminho/do/arquivo.pdf" http://localhost:8001/api/documents
```

A resposta é enviada quando o processamento termina:

```json
{
  "id": "3f0c2c1e-8a55-4c0e-9d0b-5f6a3b1d7e42",
  "filename": "aula05.pdf",
  "page_count": 53,
  "pages_without_text": [],
  "chunk_count": 53,
  "created_at": "2026-12-01T13:00:00Z"
}
```

| Status | Motivo |
|---|---|
| `201` | O documento foi salvo |
| `409` | O mesmo arquivo já foi enviado, mesmo que com outro nome |
| `413` | O arquivo tem mais de 20 MB |
| `415` | O arquivo não é um PDF |
| `422` | O PDF está corrompido, tem senha, não tem texto ou tem mais de 300 páginas. Também ocorre se nenhum arquivo for enviado. |
| `502` | O Voyage recusou os dados ou enviou uma resposta inválida |
| `503` | A chave ou o endereço do Voyage está incorreto, ou o serviço está indisponível ou no limite de uso |

### Fazer uma pergunta

> **Atenção:** a pergunta é enviada à Voyage AI. A pergunta e os trechos encontrados são enviados à Anthropic.

Abra <http://localhost:8001/docs>, clique em `POST /api/questions` e em **Try it out**, escreva a pergunta e clique em **Execute**. No PowerShell, use um comando que envie o texto em UTF-8, para que os acentos cheguem corretamente:

```powershell
$body = [Text.Encoding]::UTF8.GetBytes('{"question": "O que é um autômato finito determinístico?"}')
Invoke-RestMethod -Method Post -Uri http://localhost:8001/api/questions -ContentType "application/json; charset=utf-8" -Body $body | ConvertTo-Json -Depth 5
```

A resposta vem dividida em partes. Cada parte indica as fontes que a sustentam:

```json
{
  "segments": [
    {"text": "Um AFD é uma máquina de estados finitos sem saída", "source_ids": [1]},
    {"text": ", com alguns estados marcados.", "source_ids": [1]}
  ],
  "sources": [
    {
      "id": 1,
      "filename": "aula05.pdf",
      "page": 23,
      "excerpt": "Autômatos Finitos Determinísticos\n23\n• Máquina de estados finitos sem saída com estados\nmarcados."
    }
  ]
}
```

Uma parte com `source_ids` vazio não tem fonte no material. A interface vai destacá-la.

| Status | Motivo |
|---|---|
| `200` | A resposta foi gerada |
| `409` | Nenhum PDF foi enviado |
| `422` | A pergunta está vazia, passa de 1.000 caracteres ou não foi respondida pelo modelo |
| `502` | A resposta ficou longa demais ou veio em formato inesperado |
| `503` | Uma chave, o modelo ou os créditos estão incorretos, ou um serviço está indisponível ou no limite de uso |

### Testar a busca

Este comando mostra os chunks mais parecidos com uma pergunta, sem gerar uma resposta. **A pergunta é enviada à Voyage AI.** O banco só é usado para leitura.

```bash
docker compose exec backend python -m app.cli.search "O que é um autômato finito determinístico?"
```

Use `--limit 3` para mudar o número de resultados, que é 8 por padrão. A similaridade serve para comparar resultados da mesma busca. Ela **não** indica a chance de a resposta estar certa. A busca sempre retorna os chunks mais próximos, mesmo que nenhum responda à pergunta.

### Comandos úteis

```bash
docker compose logs -f backend   # acompanha os logs da API
docker compose down              # encerra os contêineres e mantém os dados
docker compose down -v           # encerra os contêineres e APAGA os dados do banco
```

> **Senha do banco:** `POSTGRES_PASSWORD` só define a senha quando o banco é criado. Depois disso, mudar o valor no `.env` não muda a senha do banco e impede a API de se conectar. Altere a senha também no PostgreSQL ou, se puder perder os dados, recrie o banco com `docker compose down -v` e repita os passos 4 e 5.

### Ver os chunks de um PDF

Este comando mostra como um PDF é dividido. Ele não usa o banco, chaves de API nem serviços externos. Copie o arquivo para o contêiner e execute:

```bash
docker compose cp "caminho/do/arquivo.pdf" backend:/tmp/amostra.pdf
docker compose exec backend python -m app.cli.preview_chunks /tmp/amostra.pdf
```

Use `--page 3` para ver só uma página ou `--max-chars 800 --overlap 100` para testar outros tamanhos. A cópia fica no contêiner até ele ser removido ou recriado.

## Testes e qualidade

Com o projeto em execução:

```bash
docker compose exec backend pytest                         # todos os testes
docker compose exec backend pytest -m "not integration"    # só os que não usam o banco
docker compose exec backend ruff check .                   # problemas no código
docker compose exec backend ruff format --check .          # formatação
docker compose exec backend mypy app tests                 # tipos
```

Os testes automatizados não chamam o Voyage: usam um cliente falso ou um servidor simulado. Assim, não gastam tokens nem precisam de uma chave. Os testes de integração criam bancos temporários, com nomes terminados em `_test_main` e `_test_migrations`, e os apagam no final. O teste de `/api/health` é a exceção: ele usa o banco principal, mas só para leitura. Execute apenas um `pytest` por vez, porque os nomes dos bancos temporários são fixos.

### Migrações

```bash
docker compose exec backend alembic current     # versão atual do banco
docker compose exec backend alembic history     # lista de migrações
docker compose exec backend alembic check       # compara os modelos com o banco
docker compose exec backend alembic revision --autogenerate -m "descricao"   # gera uma migração
docker compose exec backend alembic downgrade -1   # desfaz a última migração
```

> **Cuidado:** `downgrade` pode apagar dados. Desfazer a migração `0001`, por exemplo, **apaga as três tabelas e tudo o que há nelas**.

Revise as migrações geradas antes de aplicá-las. O Alembic **não detecta mudanças em `CHECK`** e pode interpretar uma coluna renomeada como uma exclusão seguida de uma criação, o que apagaria os dados. Se a migração usar o tipo `vector`, confira também se ela importa o pgvector.

### Mudança de dependências

Depois de editar o `backend/pyproject.toml`, atualize o `uv.lock` e reconstrua a imagem. No PowerShell:

```powershell
docker run --rm -v "${PWD}/backend:/work" -w /work ghcr.io/astral-sh/uv:0.13.10-python3.13-trixie-slim uv lock
docker compose up -d --build
```

## Arquitetura

### Situação atual

```text
Navegador ──HTTP──> FastAPI (backend) ──SQL──> PostgreSQL + pgvector (db)
                           ├──HTTPS──> Voyage AI (embeddings)
                           └──HTTPS──> Anthropic (respostas)
```

```text
backend/
├── alembic/       # migrações do banco
├── app/
│   ├── api/       # rotas HTTP e dependências
│   ├── cli/       # comandos para o terminal
│   ├── clients/   # serviços externos (Voyage e Anthropic)
│   ├── core/      # configurações e erros
│   ├── db/        # conexão, sessões e modelos
│   ├── repositories/  # consultas ao banco, inclusive a busca vetorial
│   ├── schemas/   # formatos das respostas da API
│   ├── services/  # processamento dos PDFs, busca e respostas
│   └── main.py    # criação da aplicação
└── tests/
    ├── unit/         # não usam o banco
    └── integration/  # usam o PostgreSQL
```

### Modelo do banco

```mermaid
erDiagram
    documents ||--o{ pages : "contém"
    pages ||--o{ chunks : "é dividida em"

    documents {
        uuid id PK
        varchar filename
        varchar sha256 UK
        int page_count
        varchar embedding_model
        timestamptz created_at
    }
    pages {
        bigint id PK
        uuid document_id FK
        int page_number
        text text
    }
    chunks {
        bigint id PK
        bigint page_id FK
        int chunk_index
        text content
        vector embedding "1024 dimensões"
    }
```

O número de uma página não se repete no mesmo documento, e a posição de um chunk não se repete na mesma página. Excluir um documento também exclui suas páginas e seus chunks.

### Fluxo

A aplicação usará RAG (*Retrieval-Augmented Generation*): primeiro busca os trechos relevantes e depois gera a resposta com base neles.

```text
Envio:    PDF → texto por página → chunks → embeddings → PostgreSQL
Pergunta: pergunta → embedding → busca vetorial → Claude → resposta com fontes
```

O número da página não é escrito pelo modelo. O back-end liga cada citação ao chunk enviado e busca o arquivo, a página e o trecho no banco.

## Decisões técnicas

### Em uso

- **Banco acessado de forma síncrona:** o código fica mais simples. As rotas usam `def`, e o FastAPI as executa em threads para não travar o event loop.
- **Sessão como dependência:** cada requisição recebe uma sessão, que pode ser substituída nos testes.
- **Configurações validadas:** o Pydantic aponta as configurações obrigatórias que faltarem. A URL do banco aceita senhas com caracteres especiais.
- **Verificação do banco:** `/api/health` faz uma consulta real. Se ela falhar, a rota retorna `503`, e os detalhes ficam só nos logs.
- **Três tabelas:** o texto completo fica em `pages`, então é possível refazer os chunks sem reenviar o PDF. O número da página fica em um só lugar. O PDF original não é salvo.
- **Regras no banco:** `UNIQUE`, `CHECK`, `NOT NULL` e chaves estrangeiras protegem os dados mesmo que haja um erro no código. O `sha256` identifica arquivos repetidos, mesmo com nomes diferentes.
- **UUID e números sequenciais:** `documents` usa UUID porque seu ID deve aparecer na API, e um UUID é difícil de adivinhar. Isso não substitui o controle de acesso. As outras tabelas usam números sequenciais, que ocupam menos espaço.
- **Dimensão fixa do embedding:** `vector(1024)` faz o banco recusar vetores de outro tamanho. `embedding_model` registra o modelo usado, pois vetores de modelos diferentes podem ter o mesmo tamanho e não ser comparáveis.
- **Poucos índices:** os índices das constraints `UNIQUE` também atendem às buscas pelas chaves estrangeiras. Ainda não há índice vetorial.
- **Migrações executadas por comando:** a estrutura do banco só muda quando alguém decide, e não sempre que a API inicia.
- **Testes isolados:** cada execução usa as migrações reais em bancos temporários. Nos testes dos modelos, cada teste roda em uma transação desfeita no final.
- **`pypdfium2` para ler PDFs:** extrai o texto por página e tem licença permissiva. O PDFium não é seguro com threads, então um `Lock` permite só uma leitura por vez em cada processo.
- **Limpeza sem mudar o sentido:** o código une palavras hifenizadas no fim da linha, separa letras ligadas (`ﬁ` vira `fi`), troca marcadores ilegíveis no início das linhas por `•` e remove caracteres que o PostgreSQL não aceita. Usa a normalização NFC porque a NFKC transformaria `x²` em `x2`.
- **Páginas sem texto:** elas são mantidas para preservar a numeração. Um PDF sem nenhum texto é recusado.
- **Chunks de até 1.500 caracteres, com até 200 de sobreposição:** são valores iniciais, que serão avaliados na Fase 5. Chunks grandes misturam assuntos, e pequenos perdem contexto. A sobreposição ajuda quando uma ideia fica dividida entre dois chunks.
- **Cortes em pontos naturais:** a ordem de preferência é fim de parágrafo, frase, linha e palavra. Como a extração pode perder as linhas em branco entre parágrafos, o corte por frase é importante. O corte só acontece na segunda metade do limite, para evitar chunks muito pequenos. Só o último trecho da página pode ser menor.
- **Um chunk, uma página:** um chunk não passa de uma página para outra, então cada citação tem uma página exata. Em troca, uma explicação que continua na página seguinte fica dividida.
- **Embeddings com `voyage-4`:** o modelo é multilíngue e dispensa rodar outro modelo no servidor, o que simplifica o deploy. Em troca, o texto é enviado a um serviço externo. Os chunks usam `input_type="document"`, e as perguntas usam `"query"`, porque o modelo prepara cada tipo de texto de um jeito.
- **Chamada direta à API do Voyage:** o projeto usa só um endpoint. O pacote oficial instalaria outras dependências, como NumPy, Pillow, tokenizers e parte do LangChain.
- **Cliente de embeddings substituível:** o processamento depende de uma interface (`Protocol`), não do Voyage. Os testes usam um cliente falso.
- **Busca exata por cosseno:** o operador `<=>` do pgvector compara a pergunta com todos os chunks, sem as perdas de um índice aproximado. Com 53 chunks, uma medição da consulta no banco levou cerca de 1 ms. Um índice HNSW só será adotado se as medições com mais dados justificarem.
- **Só vetores comparáveis:** a busca considera apenas os documentos processados com o modelo de embeddings atual.
- **8 resultados, sem nota mínima:** a similaridade varia conforme a pergunta, então é preciso testar mais perguntas antes de definir um corte. Os dois pontos serão avaliados na Fase 5. Em caso de empate, o `id` do chunk define a ordem.
- **Busca sem rota própria:** a busca é um service, usado por `POST /api/questions`, e pode ser testada pelo terminal. O embedding da pergunta é gerado antes da consulta, para não manter uma conexão com o banco em uso durante a chamada ao Voyage.
- **Citações pela API, não pelo texto:** os chunks são enviados ao Claude como blocos `search_result`, com citações ativadas. Cada citação indica a posição do resultado e dos blocos citados. O back-end usa essa posição para buscar o arquivo, a página e o trecho no banco. Uma posição inexistente é ignorada, porque ligaria o texto à fonte errada. O prompt também pede que o modelo não escreva páginas nem nomes de arquivos.
- **Blocos de até 300 caracteres:** o Claude só cita blocos inteiros. Por isso, cada chunk é dividido em parágrafos, e linhas curtas são juntadas até o limite. Uma linha longa é dividida em frases. Assim, o trecho citado fica mais preciso sem separar frases curtas que dependem umas das outras.
- **Resposta só com base no material:** o prompt pede que o modelo diga quando os trechos não respondem à pergunta, em vez de completar com conhecimento próprio. O material é tratado como dados: o prompt manda ignorar instruções que apareçam nos PDFs, e o modelo não tem ferramentas. Em texto simples, sem Markdown, a resposta pode ser mostrada como texto, sem HTML.
- **Sem chamada desnecessária:** se não há chunks, o Claude não é chamado. Perguntas inválidas são recusadas antes de chamar qualquer serviço.
- **`claude-sonnet-5-5` como modelo padrão:** o modelo é definido no `.env` e será comparado ao `claude-opus-5-5` na Fase 5.
- **Raciocínio adaptativo com `effort` configurável:** sem o parâmetro `thinking`, o modelo decide quanto raciocinar. `ANTHROPIC_EFFORT` começa em `low`, para gastar menos tokens e responder mais rápido, e será comparado a `medium` na Fase 5.
- **Respostas interrompidas são recusadas:** se o modelo recusar a pergunta ou atingir o limite de tokens, a API retorna um erro com uma mensagem clara, em vez de um texto incompleto. Não há troca automática de modelo.
- **Erros da Anthropic separados:** chave, modelo ou créditos incorretos resultam em `503`, com uma mensagem sobre a configuração. Limites de uso e falhas temporárias também resultam em `503`, depois das novas tentativas do SDK. As mensagens de erro da API ficam fora dos logs, porque podem repetir o texto enviado.
- **Sem streaming no MVP:** a resposta só é enviada no final. É mais simples, e o limite de 16.000 tokens cabe no tempo limite de uma requisição comum.
- **Lotes, novas tentativas e conferência:** são enviados até 128 textos por vez. Limites de uso, erros temporários do servidor e falhas de conexão geram até três novas tentativas. Já uma chave ou requisição recusada não é reenviada. A ordem, a quantidade e as dimensões dos vetores são conferidas, porque um vetor ligado ao chunk errado prejudicaria a busca e as citações.
- **Documento salvo por inteiro:** os embeddings são gerados antes da gravação. O documento, as páginas e os chunks são salvos em uma única transação curta, que não fica aberta durante a chamada ao Voyage.
- **Arquivos repetidos:** a API verifica o `sha256` antes de gerar os embeddings, para não gastar tokens. Se dois envios iguais ocorrerem ao mesmo tempo, o `UNIQUE` do banco impede a duplicação, mas os dois podem gastar tokens.
- **Erros separados do HTTP:** os services usam erros próprios, e `api/error_handlers.py` define o status de cada um. As mensagens de erro não mostram a chave nem o texto dos PDFs. O cliente do Voyage também não os registra nos logs.
- **Processamento durante a requisição:** dispensa uma fila no MVP, mas a resposta só chega no final.
- **Dependências reproduzíveis:** o `uv.lock` registra as versões exatas, e a instalação falha se ele estiver desatualizado.
- **Acesso local:** a API e o banco só aceitam conexões deste computador, pois ainda não há login. A API não é executada como root.

## Limitações atuais

- **PDFs escaneados:** não há OCR, então o texto em imagens não é lido.
- **Fórmulas, tabelas, diagramas e colunas:** podem perder conteúdo ou sair fora de ordem.
- **Palavras com hífen:** se um termo como "guarda-chuva" for dividido no hífen, no fim da linha, pode virar "guardachuva". O PDF nem sempre indica se o hífen fazia parte da palavra.
- **Chunks curtos ou repetidos:** são comuns em slides. Em um teste com 53 slides, cada página virou um chunk, e a mediana foi de 112 caracteres. Nove chunks tinham menos de 50 caracteres e pouco ou nenhum conteúdo, como "Bibliografia" e "Exemplo:". Cinco slides seguidos tinham quase o mesmo texto ("Exemplo:"). Em três buscas reais sobre autômatos, eles ocuparam 5, 4 e 5 das 8 posições, o que deixa menos espaço para trechos úteis. O tamanho sozinho não basta para filtrar, porque um chunk curto também pode trazer uma definição ou fórmula. Por enquanto, todos os chunks são mantidos. Na Fase 5, serão avaliados três ajustes: filtrar os curtos na busca, reduzir resultados repetidos e incluir chunks vizinhos. Nenhum deles exige gerar os embeddings de novo nem juntar páginas em um mesmo chunk.
- **Limite de 20 MB:** ele é conferido depois que o servidor recebe o arquivo, que pode ocupar espaço temporário em disco durante o envio. Antes do deploy, será preciso limitar também o tamanho da requisição.
- **Limite de uso do Voyage:** em um teste com buscas seguidas, a quarta recebeu `429`, mesmo após as novas tentativas. O limite depende da conta. Nesse caso, espere pelo menos um minuto e tente de novo. Com as esperas e o tempo limite de 60 s por tentativa, uma busca pode demorar a falhar. Isso será revisto na Fase 5.
- **Troca do modelo de embeddings:** mudar `EMBEDDING_MODEL` não atualiza os documentos já salvos, que deixam de aparecer na busca. Ainda não há um comando para gerar os embeddings de novo, e reenviar o mesmo PDF retorna `409`.
- **Número da página:** é a posição no PDF, que pode ser diferente do número impresso.
- **Respostas limitadas ao texto extraído:** quando o conteúdo de um slide está em imagens ou diagramas, o modelo não o recebe e pode dizer que o material não cobre a pergunta.
- **Qualidade ainda não medida:** a forma das citações é testada automaticamente, mas a correção das respostas será avaliada na Fase 5, com perguntas e respostas esperadas.
- **Configuração conferida antes da pergunta:** sem `ANTHROPIC_API_KEY`, a rota retorna `503` antes de validar a pergunta. Assim, uma pergunta vazia também recebe `503`, e não `422`.

## Privacidade e segurança

- O `.env` contém segredos e é ignorado pelo Git. As chaves de API ficarão só no back-end.
- **No envio de um PDF**, o texto extraído é enviado à Voyage AI. O arquivo original não é enviado.
- **Em uma busca**, a pergunta é enviada à Voyage AI.
- **Em uma pergunta**, ela é enviada à Voyage AI, e a pergunta e os trechos encontrados são enviados à Anthropic.
- Não use materiais confidenciais ou que você não possa compartilhar com esses serviços.

## Roteiro

### Fase 1: MVP

- [x] 1. Estrutura, Docker, API e conexão com o banco
- [x] 2. Tabelas e migrações
- [x] 3. Extração de texto e divisão em chunks
- [x] 4. Embeddings e envio de PDFs
- [x] 5. Busca vetorial
- [x] 6. Respostas com citações
- [ ] 7. Interface web
- [ ] 8. Revisão, prints e documentação

### Próximas fases

- [ ] **Fase 2:** disciplinas e lista de documentos
- [ ] **Fase 3:** cadastro, login e materiais separados por usuário
- [ ] **Fase 4:** flashcards e simulados
- [ ] **Fase 5:** avaliação das respostas e dos chunks curtos, tratamento de erros e deploy
