# Assistente de Estudos com IA

Aplicação web para estudar com os PDFs das disciplinas, como slides, apostilas e listas. Você envia o material e faz perguntas em português. As respostas se baseiam só no material enviado e **citam o arquivo, a página e o trecho usados**. Quando o material não responde à pergunta, a aplicação avisa, em vez de inventar.

Por trás, há um pipeline de RAG (*Retrieval-Augmented Generation*): o texto dos PDFs vira embeddings no PostgreSQL com pgvector, a pergunta busca os trechos mais próximos, e um modelo local no Ollama escreve a resposta citando esses trechos. A Fase 1 (MVP) está concluída. Veja os [próximos passos](#próximos-passos).

- **Citações conferidas pelo back-end:** o modelo cita trechos numerados, e o back-end liga cada número ao chunk salvo. O modelo nunca escreve a página.
- **Modelo local ou Claude:** as respostas usam o Ollama por padrão, sem custo por pergunta. A API do Claude pode ser ativada pelo `.env`.
- **Qualidade:** 261 testes no back-end (pytest, com bancos temporários) e 20 no front-end (Vitest), além de Ruff, mypy, ESLint e Prettier.

## Prints

![Tela depois do envio de um PDF de notas de aula, com o número de páginas e de trechos salvos](docs/images/upload.png)

![Resposta sobre autômatos finitos com a citação [1] e a fonte: arquivo, página 23 e trecho usado](docs/images/resposta.png)

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Back-end | Python 3.13, FastAPI e SQLAlchemy |
| Banco | PostgreSQL 17 com pgvector e migrações com Alembic |
| Leitura de PDF | pypdfium2 |
| Embeddings | Voyage AI (`voyage-4`, 1024 dimensões) |
| Respostas | Modelo local no Ollama (`qwen3.5:9b`) ou API do Claude |
| Front-end | React 19, Vite 8 e TypeScript 6 |
| Ambiente e qualidade | Docker Compose; back-end: uv, pytest, Ruff e mypy; front-end: npm, Vitest, Testing Library, ESLint e Prettier |

## Como rodar

**Pré-requisitos:** Git e Docker com Docker Compose. Não é preciso instalar Python, Node.js nem PostgreSQL. Para fazer perguntas, também é preciso o [Ollama](#preparar-o-ollama).

1. Clone o repositório e entre na pasta do projeto:

   ```bash
   git clone https://github.com/DevMacielJr/assistente-estudos.git
   cd assistente-estudos
   ```

2. Crie o arquivo `.env`:

   ```bash
   cp .env.example .env
   ```

3. No `.env`, troque o valor de `POSTGRES_PASSWORD` e preencha `VOYAGE_API_KEY`. Sem essa chave, a API funciona, mas o envio de PDFs e a busca não. Se a chave foi criada na plataforma do Voyage, e não no MongoDB Atlas, use `VOYAGE_BASE_URL=https://api.voyageai.com/v1`. Para fazer perguntas, prepare o Ollama, como explicado em [Preparar o Ollama](#preparar-o-ollama).
4. Inicie o projeto:

   ```bash
   docker compose up -d --build
   ```

5. Crie ou atualize as tabelas:

   ```bash
   docker compose exec backend alembic upgrade head
   ```

6. Acesse:
   - **Aplicação:** <http://localhost:5173>
   - Verificação da API e do banco: <http://localhost:8001/api/health>
   - Documentação interativa da API: <http://localhost:8001/docs>

O primeiro acesso pode falhar por alguns segundos, enquanto a API inicia. Se uma porta já estiver em uso, altere `FRONTEND_PORT`, `BACKEND_PORT` ou `DB_PORT` no `.env` e execute o passo 4 de novo. Sempre que baixar uma versão com novas migrações, repita os passos 4 e 5.

Depois de alterar o `.env`, execute `docker compose up -d`. O comando `docker compose restart` **não** carrega os novos valores.

### Usar a aplicação

1. Em <http://localhost:5173>, escolha um PDF e clique em **Enviar**. O processamento leva alguns segundos, e o texto é enviado à Voyage AI.
2. Escreva uma pergunta e clique em **Perguntar**.
3. Na resposta, cada número entre colchetes leva à fonte, com o arquivo, a página e o trecho usado. O texto sem fonte no material aparece com um sublinhado ondulado. Quando o material não responde à pergunta, aparece um aviso.

As seções a seguir mostram como usar a API diretamente.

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

### Preparar o Ollama

As respostas são geradas por um modelo que roda no seu computador, no [Ollama](https://ollama.com). O backend continua no Docker e acessa o Ollama pela rede.

1. Instale o Ollama e abra-o. No Windows, ele fica na bandeja do sistema.
2. Baixe o modelo, que ocupa cerca de 6,6 GB:

   ```powershell
   ollama pull qwen3.5:9b
   ```

3. Confira se o Ollama está respondendo. O comando deve mostrar a versão:

   ```powershell
   curl.exe http://localhost:11434/api/version
   ```

4. Faça uma pergunta, como explicado em [Fazer uma pergunta](#fazer-uma-pergunta). Em outro terminal, execute `ollama ps`. A coluna `PROCESSOR` deve mostrar `100% GPU`. Se aparecer uma divisão entre CPU e GPU, o modelo não coube na placa de vídeo e as respostas ficam mais lentas. Feche programas que usam a GPU, como jogos, ou escolha um modelo menor.

**Conexão entre o Docker e o Ollama:** dentro do contêiner, `localhost` é o próprio contêiner, não o Windows. Por isso, o backend usa `OLLAMA_BASE_URL=http://host.docker.internal:11434`. O Docker Desktop cria esse nome, que aponta para o Windows. Em um teste, o contêiner acessou um servidor do Windows que só aceitava conexões de `127.0.0.1`, como o Ollama faz por padrão. Então não é preciso mudar `OLLAMA_HOST`. No Linux, o `docker-compose.yml` cria o mesmo nome com `host-gateway`, mas pode ser necessário iniciar o Ollama com `OLLAMA_HOST=0.0.0.0`. Esse caso não foi testado.

**Outro modelo:** altere `OLLAMA_MODEL` no `.env`, baixe o modelo com `ollama pull` e execute `docker compose up -d`. Algumas opções:

| Modelo | Download | Quando usar |
|---|---|---|
| `qwen3.5:9b` | 6,6 GB | Padrão: melhor qualidade que cabe em 8 GB de memória de vídeo |
| `qwen3:8b` | 5,2 GB | Deixa mais memória livre na placa de vídeo. É da geração anterior |
| `qwen3.5:4b` | 3,3 GB | Placas com menos memória. Modelos menores costumam seguir pior o formato das citações |

**Usar o Claude:** use `LLM_PROVIDER=anthropic` e preencha `ANTHROPIC_API_KEY` no `.env`, com uma chave de uma conta com créditos. Os services não mudam: só o cliente criado em `clients/factory.py`.

### Fazer uma pergunta

> **Atenção:** a pergunta é enviada à Voyage AI para gerar o embedding. Com o Ollama, a pergunta e os trechos não saem do seu computador. Com `LLM_PROVIDER=anthropic`, eles são enviados à Anthropic.

Abra <http://localhost:8001/docs>, clique em `POST /api/questions` e em **Try it out**, escreva a pergunta e clique em **Execute**. No PowerShell, use um comando que envie o texto em UTF-8, para que os acentos cheguem corretamente:

```powershell
$body = [Text.Encoding]::UTF8.GetBytes('{"question": "O que é um autômato finito determinístico?"}')
Invoke-RestMethod -Method Post -Uri http://localhost:8001/api/questions -ContentType "application/json; charset=utf-8" -Body $body | ConvertTo-Json -Depth 5
```

A resposta vem dividida em partes. Cada parte indica as fontes que a sustentam:

```json
{
  "found_in_material": true,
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

Uma parte com `source_ids` vazio não tem fonte no material. A interface a destaca com um sublinhado ondulado. `found_in_material` é `false` quando o modelo diz que o material não responde ou quando a resposta não cita nenhum trecho válido. No primeiro caso, a resposta é sempre: "O material enviado não traz informações para responder a esta pergunta."

A primeira pergunta pode demorar mais, porque o Ollama precisa carregar o modelo. Ele fica na memória por 5 minutos após o último uso.

| Status | Motivo |
|---|---|
| `200` | A resposta foi gerada |
| `409` | Nenhum PDF foi enviado |
| `422` | A pergunta está vazia, passa de 1.000 caracteres ou não foi respondida pelo modelo |
| `502` | A resposta ficou longa demais ou veio em formato inesperado |
| `503` | O Ollama está fechado, o modelo não foi baixado ou demorou demais. Também ocorre se o Voyage ou o Claude estiver indisponível ou mal configurado. A mensagem indica o que verificar |

### Testar a busca

Este comando mostra os chunks mais parecidos com uma pergunta, sem gerar uma resposta. **A pergunta é enviada à Voyage AI.** O banco só é usado para leitura.

```bash
docker compose exec backend python -m app.cli.search "O que é um autômato finito determinístico?"
```

Use `--limit 3` para mudar o número de resultados, que é 8 por padrão. A similaridade serve para comparar resultados da mesma busca. Ela **não** indica a chance de a resposta estar certa. A busca sempre retorna os chunks mais próximos, mesmo que nenhum responda à pergunta.

### Comandos úteis

```bash
docker compose logs -f backend   # acompanha os logs da API
docker compose logs -f frontend  # acompanha os logs do Vite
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

No front-end:

```bash
docker compose exec frontend npm run check          # tipos, ESLint, formatação e testes
docker compose exec frontend npm test               # só os testes
docker compose exec frontend npx prettier --write src   # formata o código
```

Os testes do front-end simulam o `fetch` e não chamam o backend.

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

No front-end, depois de editar o `frontend/package.json`, atualize o `package-lock.json` e reconstrua a imagem. Troque a data em `--before` por uma de duas semanas atrás:

```powershell
docker run --rm -u node -v "${PWD}/frontend:/app" -w /app node:26.13.1-trixie-slim npm install --package-lock-only --ignore-scripts --before=2026-11-18
docker compose up -d --build frontend
```

O mesmo vale para mudanças em `vite.config.ts`, `tsconfig.json` e `eslint.config.js`. Só `src/` e `index.html` são atualizados sem reconstruir a imagem.

## Arquitetura

### Situação atual

```text
Navegador ──HTTP──> Vite (frontend) ──/api──> FastAPI (backend) ──SQL──> PostgreSQL + pgvector (db)
                                                  ├──HTTPS──> Voyage AI (embeddings)
                                                  └──HTTP───> Ollama no Windows (respostas)
                                                              ou Anthropic, com LLM_PROVIDER=anthropic
```

```text
backend/
├── alembic/       # migrações do banco
├── app/
│   ├── api/       # rotas HTTP e dependências
│   ├── cli/       # comandos para o terminal
│   ├── clients/   # serviços externos (Voyage, Ollama e Anthropic)
│   ├── core/      # configurações e erros
│   ├── db/        # conexão, sessões e modelos
│   ├── repositories/  # consultas ao banco, inclusive a busca vetorial
│   ├── schemas/   # formatos das respostas da API
│   ├── services/  # processamento dos PDFs, busca e respostas
│   └── main.py    # criação da aplicação
└── tests/
    ├── unit/         # não usam o banco
    └── integration/  # usam o PostgreSQL

frontend/
├── src/
│   ├── api.ts          # chamadas à API e tipos das respostas
│   ├── App.tsx         # página e estado da pergunta
│   ├── components/     # envio de PDF, pergunta e resposta, com os testes
│   ├── test/           # configuração dos testes e fetch simulado
│   └── styles.css      # estilos, com tema claro e escuro
├── index.html
└── vite.config.ts      # proxy para a API e configuração dos testes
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

A aplicação usa RAG: primeiro busca os trechos relevantes e depois gera a resposta com base neles.

```text
Envio:    PDF → texto por página → chunks → embeddings → PostgreSQL
Pergunta: pergunta → embedding → busca vetorial → modelo (Ollama ou Claude) → resposta com fontes
```

O número da página não é escrito pelo modelo. O back-end liga cada citação ao chunk enviado e busca o arquivo, a página e o trecho no banco.

## Decisões técnicas

### Troca de estratégia: modelo local na etapa 6

A etapa 6 foi implementada primeiro com a API do Claude. Depois, para evitar custos durante o desenvolvimento, o padrão passou a ser um modelo local no Ollama, que não cobra por pergunta e mantém a pergunta e os trechos no computador. O cliente do Claude continua no código e pode ser usado com `LLM_PROVIDER=anthropic`. Os dois implementam a mesma interface (`AnswerClient`), e o service de respostas não sabe qual está em uso. A comparação entre eles fica para a Fase 5.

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
- **O modelo nunca escreve a página:** os dois provedores retornam posições, e o back-end usa essas posições para buscar o arquivo, a página e o trecho no banco. Uma posição inexistente é ignorada, porque ligaria o texto à fonte errada. O prompt também pede que o modelo não escreva páginas nem nomes de arquivos.
- **Citações com o Ollama:** os trechos são enviados numerados (`[1]`, `[2]`...), sem nome de arquivo nem página. O modelo cita os números depois de cada frase, como `[1]` ou `[2, 3]`. O back-end separa o texto em partes, remove os números, descarta os que não existem e registra um aviso nos logs. Cada número cita o trecho inteiro.
- **Citações com o Claude:** os chunks são enviados como blocos `search_result`, com citações ativadas, e cada citação indica o resultado e os blocos citados. A API garante o formato, então não é preciso ler números no texto.
- **Material que não responde:** o prompt pede que o modelo responda apenas `SEM_RESPOSTA` quando os trechos não bastam. O service reconhece esse marcador para qualquer provedor e troca a resposta por uma mensagem padrão. Uma resposta sem nenhuma citação válida também recebe `found_in_material: false`.
- **Blocos de até 300 caracteres:** o Claude só cita blocos inteiros. Por isso, cada chunk é dividido em parágrafos, e linhas curtas são juntadas até o limite. Uma linha longa é dividida em frases. Assim, o trecho citado fica mais preciso sem separar frases curtas que dependem umas das outras.
- **Resposta só com base no material:** o prompt pede que o modelo não complete com conhecimento próprio. O material é tratado como dados: o prompt manda ignorar instruções que apareçam nos PDFs, e o modelo não tem ferramentas. Em texto simples, sem Markdown, a resposta pode ser mostrada como texto, sem HTML.
- **Sem chamada desnecessária:** se não há chunks, o modelo não é chamado. Perguntas inválidas são recusadas antes de chamar qualquer serviço.
- **`qwen3.5:9b` como modelo local padrão:** em dezembro de 2026, a página do Ollama indicava suporte a 201 idiomas e dialetos, sem citar o português nominalmente. Guias de 2026 o recomendavam para placas de 8 GB e para perguntas sobre documentos. Com quantização Q4_K_M, ocupa 6,6 GB, o que deixa pouca memória livre em uma placa de 8 GB. O `qwen3:8b`, com 5,2 GB, é a alternativa se o modelo não couber. A qualidade em português e nas citações ainda será medida na Fase 5.
- **Ollama sem raciocínio e com contexto de 8.192 tokens:** `think: false` evita que o modelo gaste tempo e tokens raciocinando antes de responder. O contexto padrão do Ollama, de 4.096 tokens, não comporta 8 trechos de até 1.500 caracteres, o prompt e a resposta. Se o contexto for excedido, o Ollama corta o início do texto, e o back-end registra um aviso.
- **Chamada direta à API do Ollama:** o pacote `ollama` usa o `httpx`, e o projeto usa o `httpx2`. Com o `httpx2`, o projeto continua com uma só biblioteca HTTP.
- **Claude, quando usado:** `claude-sonnet-5-5` com raciocínio adaptativo e `ANTHROPIC_EFFORT=low`, que começa gastando menos tokens e será comparado a `medium` na Fase 5.
- **Respostas interrompidas são recusadas:** se o modelo recusar a pergunta ou atingir o limite de tokens, a API retorna um erro com uma mensagem clara, em vez de um texto incompleto. Não há troca automática de modelo.
- **Mensagens de erro por provedor:** o erro indica o que verificar. Com o Ollama, pode ser abrir o programa, baixar o modelo com `ollama pull` ou escolher um modelo menor. Com a Anthropic, pode ser a chave, o modelo ou os créditos. Essas falhas resultam em `503`. Limites de uso e falhas temporárias também resultam em `503`, depois das novas tentativas do SDK. As mensagens de erro da API ficam fora dos logs, porque podem repetir o texto enviado.
- **Sem streaming no MVP:** a resposta só é enviada no final, o que é mais simples. O tempo limite é de 300 s com o Ollama, porque a primeira pergunta precisa carregar o modelo. Com o Claude, é de 120 s.
- **Lotes, novas tentativas e conferência:** são enviados até 128 textos por vez. Limites de uso, erros temporários do servidor e falhas de conexão geram até três novas tentativas. Já uma chave ou requisição recusada não é reenviada. A ordem, a quantidade e as dimensões dos vetores são conferidas, porque um vetor ligado ao chunk errado prejudicaria a busca e as citações.
- **Documento salvo por inteiro:** os embeddings são gerados antes da gravação. O documento, as páginas e os chunks são salvos em uma única transação curta, que não fica aberta durante a chamada ao Voyage.
- **Arquivos repetidos:** a API verifica o `sha256` antes de gerar os embeddings, para não gastar tokens. Se dois envios iguais ocorrerem ao mesmo tempo, o `UNIQUE` do banco impede a duplicação, mas os dois podem gastar tokens.
- **`charset=utf-8` nas respostas JSON:** o padrão do JSON já é UTF-8, mas o `Invoke-RestMethod` do PowerShell 5.1 usa outra codificação quando o charset não é informado e mostra "autÃ´mato". Um middleware adiciona o charset a todas as respostas JSON, inclusive às de erro geradas pelo FastAPI.
- **Erros separados do HTTP:** os services usam erros próprios, e `api/error_handlers.py` define o status de cada um. As mensagens de erro não mostram a chave nem o texto dos PDFs. O cliente do Voyage também não os registra nos logs.
- **Processamento durante a requisição:** dispensa uma fila no MVP, mas a resposta só chega no final.
- **Front-end no Docker:** segue o padrão do back-end e dispensa instalar o Node.js. O servidor do Vite roda no contêiner, e `src/` é montado para que as mudanças apareçam na hora.
- **Proxy do Vite para `/api`:** o navegador chama a API na mesma origem da página, e o Vite repassa as chamadas ao backend. Assim, não é preciso configurar CORS no FastAPI.
- **Sem bibliotecas extras no front-end:** a página tem um só fluxo, então o estado fica em `useState` e as chamadas usam `fetch`. Rotas, gerenciamento de estado e cache de requisições podem entrar nas próximas fases, quando houver mais telas.
- **Resposta mostrada como texto:** o React escapa o texto, e um teste confere que `<b>` no texto da resposta não vira HTML. O `white-space: pre-wrap` mantém as quebras de linha das listas.
- **Marcação do texto sem fonte:** só partes com texto são sublinhadas. Espaços e quebras de linha entre frases não precisam de fonte. Quando o material não responde, aparece um aviso no lugar dos sublinhados.
- **Validação também no navegador:** o tipo e o tamanho do arquivo e o tamanho da pergunta são conferidos antes do envio, para avisar mais cedo. O backend continua conferindo tudo.
- **Mensagens de erro do backend:** a interface mostra o campo `detail` das respostas de erro. Os erros de validação do FastAPI, que vêm em inglês e em lista, viram uma mensagem genérica.
- **Versões com pelo menos duas semanas:** o `package-lock.json` foi gerado com `npm install --before`, que só aceita versões publicadas até a data indicada. Pacotes recém-publicados são o alvo mais comum de ataques à cadeia de dependências. O comando `npm view --before` ignora a data, então as versões foram conferidas pelo lock. Em 28/12/2026, o `cross-spawn` passou para a 7.1.2 e o `minimatch` para a 11.0.13, com `npm update --before=2026-12-14`, o que resolveu os alertas do `npm audit` (uma falha crítica que só afeta o Windows e outra baixa). Os dois pacotes são usados só pelo ESLint.
- **TypeScript 6, e não 7:** o `typescript-eslint` só aceita versões abaixo de 6.1.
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
- **Front-end só em modo de desenvolvimento:** o build de produção funciona (`npm run build`), mas ainda não é servido. Isso faz parte do deploy, na Fase 5.
- **Sem acompanhamento do progresso:** o envio de um PDF e uma resposta do modelo local podem levar vários segundos, e a página só mostra uma mensagem de espera. Não é possível cancelar.
- **Respostas limitadas ao texto extraído:** quando o conteúdo de um slide está em imagens ou diagramas, o modelo não o recebe e pode dizer que o material não cobre a pergunta.
- **Qualidade ainda não medida:** a forma das citações é testada automaticamente, mas a correção das respostas será avaliada na Fase 5, com perguntas e respostas esperadas.
- **Configuração conferida antes da pergunta:** com `LLM_PROVIDER=anthropic` e sem `ANTHROPIC_API_KEY`, a rota retorna `503` antes de validar a pergunta. Assim, uma pergunta vazia também recebe `503`, e não `422`.
- **Modelo local:**
  - **Qualidade menor:** um modelo de 9B tende a responder pior que o Claude, sobretudo em perguntas que exigem juntar vários trechos.
  - **Citações menos confiáveis:** o modelo pode citar o número errado, esquecer de citar ou não seguir o formato. O back-end só garante que o número existe, e não que o trecho sustenta a frase. Uma citação aponta para o trecho inteiro, então o trecho mostrado tem até 1.500 caracteres. Com o Claude, mostra só os blocos citados.
  - **Velocidade:** depende da placa de vídeo, e a primeira pergunta também espera o modelo carregar. Se outros programas ocuparem a memória de vídeo, parte do modelo roda na CPU, que é bem mais lenta.
  - **Respostas que variam:** a temperatura padrão do modelo é usada, então a mesma pergunta pode receber respostas diferentes. Em um teste, a primeira de seis tentativas disse que o material não respondia, e as outras cinco citaram a página certa.
  - **Colchetes no texto:** números entre colchetes que façam parte da resposta, como o intervalo `[0, 1]`, podem ser lidos como citações e removidos.
  - **Erros do Ollama conferidos só em parte:** os testes automatizados usam um servidor simulado. Em 28/12/2026, as mensagens de modelo não baixado e de Ollama fechado foram conferidas com o Ollama real. Os outros erros seguem a documentação.

## Privacidade e segurança

- O `.env` contém segredos e é ignorado pelo Git. As chaves de API ficam só no back-end.
- **No envio de um PDF**, o texto extraído é enviado à Voyage AI. O arquivo original não é enviado.
- **Em uma busca**, a pergunta é enviada à Voyage AI.
- **Em uma pergunta**, ela é enviada à Voyage AI. Com o Ollama, a pergunta e os trechos ficam no computador. Com `LLM_PROVIDER=anthropic`, são enviados à Anthropic.
- Não use materiais confidenciais ou que você não possa compartilhar com esses serviços.

## Roteiro

### Fase 1: MVP

- [x] 1. Estrutura, Docker, API e conexão com o banco
- [x] 2. Tabelas e migrações
- [x] 3. Extração de texto e divisão em chunks
- [x] 4. Embeddings e envio de PDFs
- [x] 5. Busca vetorial
- [x] 6. Respostas com citações (modelo local no Ollama; Claude opcional)
- [x] 7. Interface web
- [x] 8. Revisão, prints e documentação

### Próximos passos

- [ ] **Fase 2:** disciplinas e lista de documentos
- [ ] **Fase 3:** cadastro, login e materiais separados por usuário
- [ ] **Fase 4:** flashcards e simulados
- [ ] **Fase 5:** avaliação das respostas, dos chunks curtos e do modelo local contra o Claude, tratamento de erros e deploy

### Casos registrados para a avaliação da Fase 5

| Data | Configuração | Pergunta | O que aconteceu |
|---|---|---|---|
| 01/12/2026 | Busca com `voyage-4` | "Dê um exemplo de autômato finito determinístico" | Os slides 24 a 28, que só têm "Exemplo:", ocuparam as 5 primeiras posições da busca |
| 02/12/2026 | Ollama com `qwen3.5:9b` | "O que é um autômato finito determinístico?" | A primeira frase citou corretamente a página 23. A segunda citou a página 42, que só tem o título "Definição de computação de autômato finito" |
| 28/12/2026 | Ollama com `qwen3.5:9b` | "O que é um autômato finito determinístico?" | Em 5 de 6 tentativas, `found_in_material` foi `true`, com uma frase citando a página 23. A primeira, com o modelo ainda carregando, levou 2 min 9 s e respondeu que o material não trazia a informação, mesmo com a página 23 em primeiro lugar na busca. Com o modelo carregado, as respostas levaram de 1 a 2 s |
| 28/12/2026 | Ollama com `qwen3.5:9b` | "Qual é a capital da Austrália?" | `found_in_material` foi `false`, com a mensagem padrão, em 2 s. Duas tentativas anteriores receberam `503` porque o Voyage atingiu o limite de uso |
| 28/12/2026 | Ollama com `qwen3.5:9b` em uma RTX 4060 de 8 GB | Durante as perguntas acima | O `ollama ps` mostrou `12%/88% CPU/GPU`, com 6,4 GB e contexto de 8.192 tokens. A placa estava com 7,7 GB em uso, dividida com outros programas abertos. Falta medir com a placa livre |
