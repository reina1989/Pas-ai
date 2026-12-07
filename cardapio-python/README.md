# Pasçaí — Cardápio Digital e Painel de Gestão

Sistema web de cardápio digital para a **Pasçaí (Pasteis & açaí)**, composto por dois sites em **Python/Flask** que compartilham o mesmo banco de dados **Supabase** (plano gratuito):

| Site | Público | Finalidade | Porta local |
|---|---|---|---|
| **Site 1 — Cliente** (`site_cliente/`) | Clientes | Vitrine do cardápio, carrinho e envio do pedido por WhatsApp | `5000` |
| **Site 2 — Admin** (`site_admin/`) | Equipe da loja | Gestão de produtos, preços, fotos, ingredientes, adicionais e status da loja (aberta/fechada) | `5001` |

> **Primeira vez aqui e sem experiência em programação?** Siga o guia **[PASSO-A-PASSO.md](PASSO-A-PASSO.md)**, que explica cada clique.

---

## Sumário

1. [Funcionalidades](#funcionalidades)
2. [Arquitetura](#arquitetura)
3. [Tecnologias](#tecnologias)
4. [Estrutura do projeto](#estrutura-do-projeto)
5. [Modelo de dados](#modelo-de-dados)
6. [Regras de disponibilidade](#regras-de-disponibilidade)
7. [Segurança](#segurança)
8. [Pré-requisitos](#pré-requisitos)
9. [Instalação e execução](#instalação-e-execução)
10. [Variáveis de ambiente](#variáveis-de-ambiente)
11. [API do Site 1](#api-do-site-1)
12. [Deploy](#deploy)
13. [Limitações conhecidas e próximos passos](#limitações-conhecidas-e-próximos-passos)
14. [Solução de problemas](#solução-de-problemas)
15. [Licença](#licença)

---

## Funcionalidades

### Site 1 — Cliente
- Cardápio organizado por categorias: Pastéis Salgados, Pastéis Doces, Açaí, Milk Shakes, Sorvetes e Bebidas.
- Cada item exibe foto (ou ícone), nome, descrição, preço e **disponibilidade**, com o motivo quando indisponível (por exemplo, "Sem Carne").
- Escolha de **adicionais/opcionais** com recálculo do total em tempo real.
- Carrinho persistente no aparelho (não se perde ao recarregar a página), com ajuste de quantidade e remoção.
- **Faixa Aberto/Fechado** no topo; com a loja fechada, o pedido é bloqueado na tela **e** no servidor.
- Envio do resumo do pedido por **WhatsApp**, com preços conferidos no servidor.
- **Atualização automática** do cardápio a cada 30 segundos (e ao voltar para a aba do navegador).
- Layout responsivo (mobile-first).

### Site 2 — Admin
- Login com e-mail e senha (Supabase Auth), restrito aos e-mails cadastrados como administradores.
- **Botão Abrir/Fechar loja**, com mensagem opcional para os clientes.
- Tela inicial com as categorias e os **ingredientes em falta** no momento.
- Por categoria, em uma única tela:
  - alterar **preço** e **foto** de cada produto;
  - **ativar/desativar** produtos;
  - marcar ingredientes como **em falta** ou **disponíveis**;
  - incluir/remover **adicionais** (por produto ou em toda a categoria) e editar o **preço dos adicionais**.
- Cadastro, edição e exclusão de produtos e ingredientes, com vínculo de ingredientes aos produtos.

---

## Arquitetura

```mermaid
flowchart LR
  C["Cliente<br/>(navegador)"] -->|HTTP| S1["Site 1 — Cliente<br/>Flask :5000"]
  A["Administrador<br/>(navegador)"] -->|HTTP| S2["Site 2 — Admin<br/>Flask :5001"]
  S1 -->|"chave anon<br/>somente leitura"| DB[("Supabase<br/>PostgreSQL + RLS")]
  S2 -->|"JWT do admin<br/>leitura e escrita"| DB
  S2 -->|login| AU["Supabase Auth"]
  S2 -->|"upload de fotos"| ST[("Supabase Storage")]
  S1 -->|"link wa.me"| W["WhatsApp da loja"]
```

- Os dois sites **não conversam entre si**: a fonte da verdade é o banco. O que o admin grava aparece no Site 1 na próxima atualização.
- A lógica de disponibilidade fica em **views do PostgreSQL** (`vw_cardapio`, `vw_adicionais`), de modo que ambos os sites sempre interpretam o estoque da mesma forma.
- O Site 2 **não usa a chave secreta** (`service_role`). Ele opera com o token do administrador logado e é o banco, por meio das políticas RLS, quem autoriza a escrita.

---

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Back-end | Python 3.10+, Flask 3, `supabase-py`, `httpx`, `python-dotenv` |
| Servidor de produção | Gunicorn |
| Banco de dados | Supabase (PostgreSQL), Row Level Security, views |
| Autenticação | Supabase Auth (e-mail e senha) |
| Arquivos | Supabase Storage (bucket público `produtos`) |
| Front-end | HTML, Tailwind CSS (via CDN), JavaScript puro |

---

## Estrutura do projeto

```
cardapio-python/
├── README.md
├── PASSO-A-PASSO.md                       # guia completo para iniciantes
├── supabase_pascai.sql                    # banco completo (tabelas, RLS, views, storage e cardápio)
├── atualizacao_loja_aberta_fechada.sql    # só o recurso Aberto/Fechado (para bancos já criados)
├── .gitignore
│
├── site_cliente/                          # Site 1
│   ├── app.py                             # rotas, leitura do cardápio e montagem do pedido
│   ├── requirements.txt
│   ├── .env.example
│   ├── templates/index.html
│   └── static/script.js                   # cardápio, carrinho, atualização automática
│
└── site_admin/                            # Site 2
    ├── app.py                             # login, painel, produtos, ingredientes, loja
    ├── requirements.txt
    ├── .env.example
    ├── static/logo.png
    └── templates/
        ├── base.html                      # layout e cores da marca
        ├── _loja.html                     # cartão Aberto/Fechado
        ├── login.html
        ├── painel.html                    # início
        ├── categoria.html                 # gestão por categoria
        ├── produto_form.html              # cadastro/edição de produto
        └── ingredientes.html              # todos os ingredientes
```

---

## Modelo de dados

```mermaid
erDiagram
  CATEGORIAS ||--o{ PRODUTOS : contem
  PRODUTOS ||--o{ PRODUTO_INGREDIENTES : usa
  INGREDIENTES ||--o{ PRODUTO_INGREDIENTES : compoe

  CATEGORIAS {
    bigint id PK
    text nome
    text emoji
    int ordem_exibicao
  }
  PRODUTOS {
    bigint id PK
    bigint categoria_id FK
    text nome
    text descricao
    numeric preco
    text imagem_url
    text emoji
    boolean ativo
  }
  INGREDIENTES {
    bigint id PK
    text nome
    boolean disponivel
    numeric preco_adicional
  }
  PRODUTO_INGREDIENTES {
    bigint produto_id PK
    bigint ingrediente_id PK
    text tipo
  }
  ADMINISTRADORES {
    text email PK
  }
  CONFIGURACOES {
    int id PK
    boolean loja_aberta
    text mensagem_fechado
  }
```

| Objeto | Descrição |
|---|---|
| `categorias` | Grupos do cardápio, com emoji e ordem de exibição |
| `produtos` | Itens à venda; `ativo` liga/desliga o item manualmente |
| `ingredientes` | "Despensa" da loja; `disponivel = false` significa **em falta**; `preco_adicional` é o valor cobrado quando vendido como adicional |
| `produto_ingredientes` | Liga produto e ingrediente, com o `tipo`: `principal`, `opcional` ou `adicional` |
| `administradores` | E-mails autorizados a alterar o cardápio (sem leitura pública) |
| `configuracoes` | Linha única (`id = 1`) com o estado Aberto/Fechado |
| `vw_cardapio` | View: produtos com `disponivel` calculado e `ingredientes_em_falta` |
| `vw_adicionais` | View: adicionais de cada produto, com preço e estoque |
| `sou_admin()` | Função que informa se o usuário logado é administrador |

---

## Regras de disponibilidade

Um produto aparece como **disponível** no Site 1 somente se estiver **ativo** e **nenhum ingrediente `principal` dele estiver em falta**.

| Tipo do vínculo | Significado | Quando o ingrediente está em falta |
|---|---|---|
| `principal` | Essencial para o produto | O produto fica **indisponível** ("Sem [ingrediente]") |
| `opcional` | Faz parte da receita, mas não impede a venda | Nenhum efeito na venda |
| `adicional` | Extra pago, escolhido pelo cliente | O adicional **some** da lista |

Outras regras:
- **Produto desativado** → "Indisponível no momento".
- **Loja fechada** → nenhum pedido é aceito, independentemente do estoque.
- O **preço do adicional pertence ao ingrediente**: alterá-lo vale para todos os produtos onde ele é adicional.
- Excluir um ingrediente o **desvincula** de todos os produtos. Para indicar que "acabou por hoje", use **Marcar em falta**.

---

## Segurança

| Medida | Como funciona |
|---|---|
| **Row Level Security (RLS)** | Leitura pública apenas do cardápio; escrita somente para quem está em `administradores` |
| **Sem chave secreta nos sites** | Apenas a chave pública `anon` é usada; o admin atua com o JWT do usuário logado |
| **Tabela de administradores protegida** | Sem política de leitura: invisível pela API pública |
| **Preços conferidos no servidor** | O Site 1 recalcula o pedido a partir do banco; valores enviados pelo navegador não são confiáveis |
| **Pedidos bloqueados com a loja fechada** | Validação no servidor, não apenas na interface |
| **Proteção CSRF** | Todos os formulários do admin usam token de sessão |
| **Redirecionamento seguro** | O admin só volta para endereços internos (sem *open redirect*) |
| **Validação de uploads** | Apenas JPG, PNG, WEBP e GIF de até 2 MB, com nome aleatório |
| **Cookies de sessão** | `HttpOnly`, `SameSite=Lax` e `Secure` em produção |
| **Segredos fora do código** | Configuração em `.env`, protegido pelo `.gitignore` |
| **Arquivos estáticos restritos** | A rota `/static` só entrega a pasta `static` e, como alternativa, os arquivos `logo.png`/`script.js`; nunca expõe `app.py` ou `.env` |

---

## Pré-requisitos

- **Python 3.10 ou superior** ([python.org](https://www.python.org/downloads/))
- Conta gratuita no **[Supabase](https://supabase.com)**
- Para publicar: conta no **GitHub** e em um serviço de hospedagem (por exemplo, **[Render](https://render.com)**)

---

## Instalação e execução

> Resumo para quem já tem experiência. O passo a passo ilustrado está em [PASSO-A-PASSO.md](PASSO-A-PASSO.md).

### 1. Banco de dados (Supabase)

1. Crie um projeto **novo e vazio** no Supabase.
2. Em **Authentication → Users**, crie o usuário administrador (`reinaldobarbosa@rocketmail.com`) com **Auto Confirm User** marcado.
3. Em **SQL Editor**, execute o conteúdo de [`supabase_pascai.sql`](supabase_pascai.sql).
   - Banco criado antes do recurso Aberto/Fechado? Execute apenas [`atualizacao_loja_aberta_fechada.sql`](atualizacao_loja_aberta_fechada.sql).
4. Em **Project Settings → API**, copie a **Project URL** e a chave **anon/public**.

### 2. Site 2 — Admin

```bash
cd site_admin
python -m venv venv
venv\Scripts\activate            # Windows  |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # Windows  |  macOS/Linux: cp .env.example .env
# edite o .env com a URL, a chave anon e uma FLASK_SECRET_KEY
python app.py                    # http://127.0.0.1:5001
```

### 3. Site 1 — Cliente

```bash
cd site_cliente
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# edite o .env com a URL, a chave anon, o WhatsApp e o nome da loja
python app.py                    # http://127.0.0.1:5000
```

---

## Variáveis de ambiente

### `site_cliente/.env`

| Variável | Obrigatória | Descrição |
|---|---|---|
| `SUPABASE_URL` | Sim | Project URL do Supabase |
| `SUPABASE_ANON_KEY` | Sim | Chave pública `anon` (nunca a `service_role`) |
| `WHATSAPP_LOJA` | Sim | Número da loja: `55` + DDD + número, só dígitos |
| `NOME_LOJA` | Não | Nome exibido no topo (padrão: "Nosso Cardápio") |
| `FLASK_DEBUG` | Não | `1` em testes locais; `0` em produção |

### `site_admin/.env`

| Variável | Obrigatória | Descrição |
|---|---|---|
| `SUPABASE_URL` | Sim | Mesmo valor do Site 1 |
| `SUPABASE_ANON_KEY` | Sim | Mesmo valor do Site 1 |
| `FLASK_SECRET_KEY` | Recomendada | Frase longa e aleatória que assina a sessão. Sem ela, o login cai a cada reinício |
| `FLASK_DEBUG` | Não | `1` em testes locais; `0` em produção (ativa cookie `Secure`) |

---

## API do Site 1

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/` | Página do cardápio |
| `GET` | `/api/cardapio` | Cardápio atual em JSON (consultado a cada 30 s pelo navegador) |
| `POST` | `/api/pedido` | Valida o carrinho e devolve o link do WhatsApp |

**`GET /api/cardapio`**

```json
{
  "categorias": [{ "id": 3, "nome": "Açaí", "emoji": "🍇", "ordem_exibicao": 3 }],
  "produtos": [{
    "id": 16, "categoria_id": 3, "nome": "Açaí 300 ml", "preco": 8.0,
    "disponivel": true, "motivo": null,
    "adicionais": [{ "id": 12, "nome": "Nutella", "preco": 3.5 }]
  }],
  "loja": { "aberta": true, "mensagem": null }
}
```

**`POST /api/pedido`**

```json
{
  "cliente": { "nome": "Ana", "endereco": "Rua A, 10 - Centro", "pagamento": "pix", "obs": "" },
  "itens": [{ "produto_id": 16, "quantidade": 1, "adicionais_ids": [12], "obs": "" }]
}
```

Sucesso (`200`): `{ "ok": true, "total": 11.5, "url": "https://wa.me/55...?text=..." }`
Erro (`400`): `{ "ok": false, "erro": "Estamos fechados no momento. ..." }`

`pagamento` aceita `pix`, `cartao` ou `dinheiro`.

---

## Deploy

Os dois sites são aplicações WSGI padrão e podem ser publicados em serviços como o **Render**, cada um como um serviço separado a partir do mesmo repositório:

| Campo | Site 1 (Cliente) | Site 2 (Admin) |
|---|---|---|
| Root Directory | `site_cliente` | `site_admin` |
| Build Command | `pip install -r requirements.txt` | `pip install -r requirements.txt` |
| Start Command | `gunicorn app:app` | `gunicorn app:app` |
| Variáveis | as do `.env` com `FLASK_DEBUG=0` | as do `.env` com `FLASK_DEBUG=0` |

Pontos de atenção no plano gratuito:
- No Render gratuito, o serviço **hiberna após 15 minutos sem acessos** e leva cerca de 1 minuto para acordar no próximo acesso. Os limites mudam com o tempo, então confira a documentação do provedor.
- O **projeto Supabase gratuito é pausado após cerca de 7 dias de baixa atividade**. O dado não se perde e basta clicar em **Resume project** no painel do Supabase.
- As fotos ficam no **Supabase Storage**, portanto não se perdem quando o serviço reinicia.

O passo a passo de publicação está em [PASSO-A-PASSO.md](PASSO-A-PASSO.md#parte-9--publicar-na-internet).

---

## Limitações conhecidas e próximos passos

**Limitações atuais**
- Os pedidos **não são gravados no banco**: o resumo segue por WhatsApp e o cliente confirma o envio no próprio aplicativo.
- Não há escolha de **sabor** (apenas adicionais); os milk shakes são vendidos por tamanho.
- Não há tela de gestão de **categorias** (renomear ou criar novas é feito pelo *Table Editor* do Supabase).
- Há um único perfil de administrador (sem níveis de permissão).

**Evoluções sugeridas**
- Histórico de pedidos com acompanhamento de status e painel em tempo real.
- Escolha de sabores por produto.
- Taxa de entrega por bairro e horário automático de abertura/fechamento.
- Testes automatizados (`pytest`) para as regras de disponibilidade e de cálculo do pedido.

---

## Solução de problemas

| Sintoma | Causa provável e solução |
|---|---|
| `RuntimeError: Faltam dados no arquivo .env` | Falta criar o `.env` a partir do `.env.example` ou preencher os valores |
| "Não foi possível carregar o cardápio" | `SUPABASE_URL`/`SUPABASE_ANON_KEY` incorretos, projeto Supabase pausado ou script SQL não executado |
| Erro ao rodar o SQL sobre `categorias`/`produtos` | O projeto já tinha tabelas antigas. Use um projeto novo ou rode o bloco **LIMPEZA** do início do `supabase_pascai.sql` |
| "Este usuário não tem permissão de administrador" | O e-mail do login precisa ser idêntico ao registrado na tabela `administradores` |
| Cartão amarelo "Botão aberto/fechado ainda não ativado" | Execute `atualizacao_loja_aberta_fechada.sql` no SQL Editor |
| A foto não sobe | Use JPG, PNG, WEBP ou GIF de até 2 MB e confirme que o `supabase_pascai.sql` foi executado até o fim |
| O login do painel cai a cada reinício | Defina `FLASK_SECRET_KEY` no `.env` do admin |
| `TemplateNotFound` / "Não encontrei o arquivo da tela" | Falta algum `.html` em `templates/`. Ao iniciar, o site lista no terminal os arquivos ausentes e a pasta esperada. Os sites também aceitam os `.html` (e o `logo.png`/`script.js`) soltos ao lado do `app.py` |
| `python` não é reconhecido (Windows) | Reinstale o Python marcando **Add python.exe to PATH**, ou use `py` no lugar de `python` |
| Mudanças feitas no admin não aparecem no cliente | Aguarde até 30 s ou recarregue a página; confirme que os dois sites usam o **mesmo** projeto Supabase |

---

## Licença

Projeto de uso privado da Pasçaí. Defina a licença adequada antes de tornar o repositório público.
