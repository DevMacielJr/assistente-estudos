# Assistente de Estudos com IA

Aplicação para fazer perguntas sobre PDFs das disciplinas, como slides, apostilas e listas. As respostas se baseiam no material enviado e **citam o arquivo, a página e o trecho usados**.

> 🚧 **Em desenvolvimento.** A estrutura inicial, as tabelas do banco, a extração de texto e a divisão em chunks estão prontas. O envio de PDFs e as perguntas ainda não foram implementados. Veja o [roteiro](#roteiro).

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
| Banco | PostgreSQL 17 e pgvector | Tabelas e migrações (Alembic) prontas |
| Leitura de PDF | pypdfium2 | Extração e divisão em chunks prontas |
| Embeddings | Voyage AI (`voyage-4`, 1024 dimensões) | Etapa 4 |
| Respostas | API do Claude (`claude-sonnet-5-5`) | Etapa 6 |
| Front-end | React, Vite e TypeScript | Etapa 7 |
| Ambiente e qualidade | Docker Compose, uv, pytest, Ruff e mypy | Configurados para o back-end |

## Como rodar

**Pré-requisitos:** Git e Docker com Docker Compose. Não é preciso instalar Python nem PostgreSQL.

1. Clone o repositório e entre na pasta do projeto.
2. Crie o arquivo `.env`:

   ```bash
   cp .env.example .env
   ```

3. No `.env`, troque o valor de `POSTGRES_PASSWORD`. As chaves de API ainda não são necessárias.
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

Os testes de integração criam bancos temporários, com nomes terminados em `_test_main` e `_test_migrations`, e os apagam no final. O teste de `/api/health` é a exceção: ele usa o banco principal, mas só para leitura. Execute apenas um `pytest` por vez, porque os nomes dos bancos temporários são fixos.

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
```

```text
backend/
├── alembic/       # migrações do banco
├── app/
│   ├── api/       # rotas HTTP e dependências
│   ├── cli/       # comandos para o terminal
│   ├── core/      # configurações e erros
│   ├── db/        # conexão, sessões e modelos
│   ├── schemas/   # formatos das respostas da API
│   ├── services/  # extração de texto e divisão em chunks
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

### Fluxo planejado para a Fase 1

A aplicação usará RAG (*Retrieval-Augmented Generation*): primeiro busca os trechos relevantes e depois gera a resposta com base neles.

```text
Envio:    PDF → texto por página → chunks → embeddings → PostgreSQL
Pergunta: pergunta → embedding → busca vetorial → Claude → resposta com fontes
```

O número da página não será escrito pelo modelo. O back-end ligará cada citação ao chunk enviado e buscará a página no banco.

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
- **Dependências reproduzíveis:** o `uv.lock` registra as versões exatas, e a instalação falha se ele estiver desatualizado.
- **Acesso local:** a API e o banco só aceitam conexões deste computador, pois ainda não há login. A API não é executada como root.

### Planejadas para a Fase 1

- **Embeddings com `voyage-4`:** o modelo é multilíngue e dispensa rodar outro modelo no servidor, o que simplifica o deploy. Em troca, o texto é enviado a um serviço externo.
- **Busca exata por cosseno:** deve atender a alguns milhares de chunks sem as perdas de um índice aproximado. O HNSW só será adotado se as medições justificarem.
- **`claude-sonnet-5-5` como modelo padrão:** o modelo é definido no `.env` e será comparado ao `claude-opus-5-5` na Fase 5. Recusas e respostas cortadas pelo limite de tokens terão mensagens claras, sem troca automática de modelo.

## Limitações atuais

- **PDFs escaneados:** não há OCR, então o texto em imagens não é lido.
- **Fórmulas, tabelas, diagramas e colunas:** podem perder conteúdo ou sair fora de ordem.
- **Palavras com hífen:** se um termo como "guarda-chuva" for dividido no hífen, no fim da linha, pode virar "guardachuva". O PDF nem sempre indica se o hífen fazia parte da palavra.
- **Chunks curtos ou repetidos:** são comuns em slides. Em um teste com 53 slides, cada página virou um chunk, e a mediana foi de 112 caracteres. Nove chunks tinham menos de 50 caracteres e pouco ou nenhum conteúdo, como "Bibliografia" e "Exemplo:". Cinco slides seguidos tinham quase o mesmo texto e podem ocupar várias posições na busca. O tamanho sozinho não basta para filtrar, porque um chunk curto também pode trazer uma definição ou fórmula. Por enquanto, todos os chunks são mantidos. Na Fase 5, serão avaliados três ajustes: filtrar os curtos na busca, reduzir resultados repetidos e incluir chunks vizinhos. Nenhum deles exige gerar os embeddings de novo nem juntar páginas em um mesmo chunk.
- **Número da página:** é a posição no PDF, que pode ser diferente do número impresso.

## Privacidade e segurança

- O `.env` contém segredos e é ignorado pelo Git. As chaves de API ficarão só no back-end.
- **Quando as funções de IA estiverem prontas**, o texto dos PDFs e as perguntas serão enviados à Voyage AI. As perguntas e os trechos encontrados serão enviados à Anthropic. Não use materiais confidenciais ou que você não possa compartilhar com esses serviços.

## Roteiro

### Fase 1: MVP

- [x] 1. Estrutura, Docker, API e conexão com o banco
- [x] 2. Tabelas e migrações
- [x] 3. Extração de texto e divisão em chunks
- [ ] 4. Embeddings e envio de PDFs
- [ ] 5. Busca vetorial
- [ ] 6. Respostas com citações
- [ ] 7. Interface web
- [ ] 8. Revisão, prints e documentação

### Próximas fases

- [ ] **Fase 2:** disciplinas e lista de documentos
- [ ] **Fase 3:** cadastro, login e materiais separados por usuário
- [ ] **Fase 4:** flashcards e simulados
- [ ] **Fase 5:** avaliação das respostas e dos chunks curtos, tratamento de erros e deploy
