# Passo a passo completo — Pasçaí

Este guia leva você **do zero até o sistema funcionando e publicado na internet**, sem precisar saber programar. Basta seguir na ordem e marcar cada item quando terminar.

> Quer só uma visão técnica do projeto? Veja o [README.md](README.md).

## O que você vai ter no final

- ✅ Um **cardápio digital** para os clientes (Site 1), com carrinho e envio do pedido por WhatsApp.
- ✅ Um **painel da loja** (Site 2), onde você muda preços, fotos, ingredientes em falta e abre ou fecha a loja.
- ✅ Tudo ligado ao mesmo **banco de dados gratuito** (Supabase).

## Índice

- [Antes de começar](#antes-de-começar)
- [Parte 1 — Organizar os arquivos](#parte-1--organizar-os-arquivos)
- [Parte 2 — Criar o banco de dados no Supabase](#parte-2--criar-o-banco-de-dados-no-supabase)
- [Parte 3 — Pegar a URL e a chave do Supabase](#parte-3--pegar-a-url-e-a-chave-do-supabase)
- [Parte 4 — Instalar o Python](#parte-4--instalar-o-python)
- [Parte 5 — Ligar o painel da loja (Site 2)](#parte-5--ligar-o-painel-da-loja-site-2)
- [Parte 6 — Conhecer o painel](#parte-6--conhecer-o-painel)
- [Parte 7 — Ligar o cardápio dos clientes (Site 1)](#parte-7--ligar-o-cardápio-dos-clientes-site-1)
- [Parte 8 — Testar tudo junto](#parte-8--testar-tudo-junto)
- [Parte 9 — Publicar na internet](#parte-9--publicar-na-internet)
- [Parte 10 — Rotina do dia a dia](#parte-10--rotina-do-dia-a-dia)
- [Parte 11 — Problemas comuns](#parte-11--problemas-comuns)
- [Checklist final](#checklist-final)

---

## Antes de começar

Você vai precisar de:

- Um computador com internet (as instruções usam **Windows**; no Mac, há observações em cada passo).
- Um **e-mail** (o seu: `reinaldobarbosa@rocketmail.com`).
- O número de **WhatsApp da loja**.
- Cerca de **1 hora** para a primeira configuração.

Duas palavras que vão aparecer:

- **Terminal**: uma janela preta onde você digita comandos. Parece difícil, mas você só vai copiar e colar.
- **`.env`**: um arquivo de texto com as "senhas" do sistema. **Nunca** envie esse arquivo para ninguém.

---

## Parte 1 — Organizar os arquivos

Os arquivos baixam soltos, mas precisam ficar nas pastas certas. Crie uma pasta chamada **`cardapio-python`** (por exemplo, em Documentos) e deixe assim:

```
cardapio-python/
├── README.md
├── PASSO-A-PASSO.md
├── supabase_pascai.sql
├── atualizacao_loja_aberta_fechada.sql
├── .gitignore
│
├── site_cliente/
│   ├── app.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── templates/
│   │   └── index.html
│   └── static/
│       └── script.js
│
└── site_admin/
    ├── app.py
    ├── requirements.txt
    ├── .env.example
    ├── static/
    │   └── logo.png
    └── templates/
        ├── base.html
        ├── _loja.html
        ├── login.html
        ├── painel.html
        ├── categoria.html
        ├── produto_form.html
        └── ingredientes.html
```

**Confira com atenção:**

- [ ] `index.html` está dentro de `site_cliente/templates/`
- [ ] `script.js` está dentro de `site_cliente/static/`
- [ ] `logo.png` está dentro de `site_admin/static/`
- [ ] Os 7 arquivos `.html` do admin estão dentro de `site_admin/templates/`

> Os sites foram preparados para achar as telas e o logo **mesmo que os arquivos estejam soltos** ao lado do `app.py`. Mesmo assim, deixe cada arquivo na pasta indicada acima: é o jeito certo e evita confusão.
>
> Se faltar algum arquivo, ao ligar o site a janela preta mostra um aviso **"ATENÇÃO: faltam arquivos das telas do site"**, com a lista do que falta e o caminho da pasta onde colocar.

---

## Parte 2 — Criar o banco de dados no Supabase

O Supabase é onde ficam os produtos, preços, ingredientes e o botão aberto/fechado. É gratuito.

### 2.1 Criar a conta e o projeto

1. Acesse **supabase.com** e clique em **Start your project**. Entre com o Google/GitHub ou crie uma conta com e-mail.
2. Clique em **New project**.
3. Preencha:
   - **Name:** `pascai`
   - **Database Password:** crie uma senha forte e **anote em um lugar seguro**.
   - **Region:** `South America (São Paulo)`
   - **Plan:** Free
4. Clique em **Create new project** e aguarde uns 2 minutos, até a tela terminar de carregar.

> ⚠️ Use um projeto **novo e vazio**. Se você já usou um projeto com tabelas de outro sistema, veja o [Problema 3](#parte-11--problemas-comuns).

### 2.2 Criar o seu usuário de administrador

1. No menu da esquerda, clique em **Authentication**.
2. Clique em **Users**.
3. Clique em **Add user** e depois em **Create new user**.
4. Preencha:
   - **Email:** `reinaldobarbosa@rocketmail.com` (exatamente assim, sem espaços)
   - **Password:** crie uma senha e **anote**. É com ela que você vai entrar no painel.
   - Marque a caixa **Auto Confirm User**.
5. Clique em **Create user**.

**(Recomendado)** Impeça que estranhos criem contas: em **Authentication**, abra **Sign In / Providers** e **desligue** a opção **Allow new users to sign up**.

### 2.3 Criar as tabelas e o cardápio

1. No menu da esquerda, clique em **SQL Editor**.
2. Clique em **New query**.
3. Abra o arquivo **`supabase_pascai.sql`** no Bloco de Notas, aperte **Ctrl + A** (seleciona tudo) e **Ctrl + C** (copia).
4. Volte ao Supabase, clique na área em branco do editor e aperte **Ctrl + V** (cola).
5. Clique no botão verde **Run**.
6. Deve aparecer **"Success"** e, embaixo, uma tabelinha com as categorias e a quantidade de produtos de cada uma.

> Esse script já cria o botão de **aberto/fechado**. O arquivo `atualizacao_loja_aberta_fechada.sql` só é necessário se você criou o banco **antes** dessa função existir.

### 2.4 Conferir se deu certo

1. Clique em **Table Editor** (menu da esquerda).
2. Abra a tabela **`produtos`**: devem aparecer **37 produtos**.
3. Abra a tabela **`categorias`**: devem aparecer **6 categorias**.

- [ ] Projeto criado
- [ ] Usuário administrador criado com **Auto Confirm User**
- [ ] SQL executado com "Success"
- [ ] 37 produtos conferidos

---

## Parte 3 — Pegar a URL e a chave do Supabase

Os dois sites precisam desses dois dados para "conversar" com o banco.

1. No Supabase, clique na engrenagem **Project Settings** (canto inferior esquerdo).
2. Clique em **API** (em versões novas pode aparecer como **API Keys** ou **Data API**).
3. Copie e cole em um bloco de notas:
   - **Project URL** — algo como `https://abcdefghij.supabase.co`
   - **Chave `anon` / `public`** (também chamada *publishable*) — um texto bem grande, que costuma começar com `eyJ...`

> 🔒 **Nunca use a chave `service_role`** (também chamada *secret*). Ela dá poder total sobre o banco. O sistema só precisa da `anon`, que é feita para ser pública.

- [ ] URL copiada
- [ ] Chave `anon` copiada

---

## Parte 4 — Instalar o Python

O Python é o "motor" que faz os sites funcionarem no seu computador.

### Windows

1. Acesse **python.org/downloads** e baixe a versão mais recente (precisa ser **3.10 ou superior**).
2. Abra o instalador e, **antes de clicar em Install**, marque a caixa **"Add python.exe to PATH"**. Esse é o passo mais importante.
3. Clique em **Install Now** e aguarde.
4. Para conferir: aperte a tecla **Windows**, digite `cmd` e abra o **Prompt de Comando**. Digite:

```
python --version
```

Deve aparecer algo como `Python 3.12.x`.

> Se aparecer "python não é reconhecido", tente `py --version`. Se também não funcionar, reinstale o Python marcando a caixa do PATH.

### Mac

1. Baixe o Python em **python.org/downloads** e instale.
2. Abra o **Terminal** e use `python3` onde este guia diz `python`.

- [ ] `python --version` mostra 3.10 ou superior

---

## Parte 5 — Ligar o painel da loja (Site 2)

### 5.1 Abrir o terminal dentro da pasta

1. Abra a pasta **`cardapio-python\site_admin`** no Explorador de Arquivos.
2. Clique na **barra de endereço** (onde aparece o caminho da pasta), apague o texto, digite **`cmd`** e aperte **Enter**.
3. Abre uma janela preta já dentro da pasta `site_admin`.

### 5.2 Instalar o que o site precisa (só na primeira vez)

Digite os comandos abaixo, **um de cada vez**, apertando Enter e esperando terminar:

```
python -m venv venv
```

```
venv\Scripts\activate
```

Aparece **(venv)** no começo da linha. Isso é bom. Agora:

```
pip install -r requirements.txt
```

Aguarde terminar (pode levar 1 ou 2 minutos).

> **Mac:** use `python3 -m venv venv`, depois `source venv/bin/activate`.
> **PowerShell** reclamando de "execução de scripts desabilitada"? Feche e use o **Prompt de Comando (cmd)**, como no passo 5.1.

### 5.3 Criar o arquivo `.env`

Ainda na janela preta:

```
copy .env.example .env
notepad .env
```

(No Mac: `cp .env.example .env` e depois abra o arquivo com o TextEdit.)

Abre o Bloco de Notas. Preencha **sem aspas e sem espaços** em volta do `=`:

```
SUPABASE_URL=https://abcdefghij.supabase.co
SUPABASE_ANON_KEY=cole-aqui-a-chave-anon
FLASK_SECRET_KEY=invente-uma-frase-bem-longa-e-aleatoria-aqui-12345
FLASK_DEBUG=1
```

- **SUPABASE_URL** e **SUPABASE_ANON_KEY**: os dados que você copiou na Parte 3.
- **FLASK_SECRET_KEY**: invente uma frase longa qualquer (ela protege o seu login).

Salve com **Ctrl + S** e feche.

> ⚠️ **Não achou o `.env.example`?** Arquivos que começam com ponto às vezes ficam escondidos. Crie você mesmo: no Bloco de Notas, cole o conteúdo acima, clique em **Arquivo → Salvar como**, em "Tipo" escolha **Todos os arquivos**, nome **`.env`**, na pasta `site_admin`. O arquivo **não pode** se chamar `.env.txt`. Se precisar, ative **Exibir → Extensões de nomes de arquivos** no Explorador.

### 5.4 Ligar o site

```
python app.py
```

Aparece algo como `Running on http://127.0.0.1:5001`. **Deixe essa janela aberta.**

### 5.5 Entrar no painel

1. Abra o navegador e acesse **http://127.0.0.1:5001**
2. Entre com `reinaldobarbosa@rocketmail.com` e a senha que você criou na Parte 2.2.
3. Você verá a tela inicial, com o logo da Pasçaí, o cartão de **loja aberta/fechada**, os ingredientes em falta e as **6 categorias**.

> Para desligar o site, volte à janela preta e aperte **Ctrl + C**.

- [ ] Painel abriu e o login funcionou

---

## Parte 6 — Conhecer o painel

### Tela inicial
- **Cartão verde/vermelho:** mostra se a loja está aberta ou fechada, com o botão para trocar.
- **Ingredientes em falta agora:** cada um tem o botão **Voltou ao estoque**.
- **Categorias:** clique em uma para gerenciar.

### Dentro de uma categoria (ex.: Açaí)

| O que você quer fazer | Onde fazer |
|---|---|
| **Mudar o preço** de um produto | No cartão do produto, digite o novo valor no campo **R$** e clique em **Salvar** |
| **Trocar a foto** | Clique em **📷 Adicionar/Trocar foto** e escolha a imagem (até 2 MB) |
| **Tirar um produto do ar** | Botão **Desativar** (o cliente vê "Indisponível no momento") |
| **Marcar ingrediente em falta** | Seção **Ingredientes desta categoria**, botão **Marcar em falta** |
| **Mudar o preço de um adicional** | Seção **Adicionais da categoria e preços** |
| **Incluir um adicional em um produto** | No produto, abra **Adicionais** e use **+ Incluir** |
| **Oferecer um adicional em todos os produtos** | Seção **Adicionais**, caixa **Oferecer em todos os produtos** |
| **Cadastrar um produto novo** | Botão amarelo **+ Novo produto** |
| **Editar nome/descrição/categoria** | Botão **Editar** do produto |

### Como o "em falta" funciona

Cada ingrediente de um produto tem um **tipo**:

- **Principal** → se faltar, o produto fica **indisponível** ("Sem Carne").
- **Opcional** → faz parte da receita, mas não impede a venda.
- **Adicional** → se faltar, o adicional **some** da lista do cliente.

### Ingredientes novos
No topo da tela, clique em **🧂 Todos os ingredientes** para cadastrar, renomear, mudar preço ou excluir.

> 💡 **Dica:** para parar de vender algo **temporariamente**, use **Desativar** (produto) ou **Marcar em falta** (ingrediente). Reserve o botão 🗑 para o que **nunca mais** será vendido.

---

## Parte 7 — Ligar o cardápio dos clientes (Site 1)

Repita o processo, agora na pasta do cliente. **Abra uma nova janela preta** (deixe a do painel aberta).

1. Abra a pasta **`cardapio-python\site_cliente`**, clique na barra de endereço, digite `cmd` e aperte Enter.
2. Rode, um de cada vez:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
notepad .env
```

3. Preencha o `.env`:

```
SUPABASE_URL=https://abcdefghij.supabase.co
SUPABASE_ANON_KEY=cole-aqui-a-chave-anon
WHATSAPP_LOJA=5535999999999
NOME_LOJA=Pasçaí - Pasteis & Açaí
FLASK_DEBUG=1
```

- **SUPABASE_URL** e **SUPABASE_ANON_KEY**: **os mesmos** do painel.
- **WHATSAPP_LOJA**: `55` + DDD + número, **só números** (exemplo: `5535999998888`).

4. Salve (Ctrl + S), feche e ligue o site:

```
python app.py
```

5. Abra **http://127.0.0.1:5000** no navegador. O cardápio da Pasçaí deve aparecer.

- [ ] O cardápio abriu com as categorias e os produtos

---

## Parte 8 — Testar tudo junto

Com os **dois sites ligados**, faça este roteiro. Se tudo passar, o sistema está 100%.

| # | Teste | Resultado esperado |
|---|---|---|
| 1 | No painel, abra a loja (cartão verde) | No cardápio do cliente aparece a faixa verde **"Estamos abertos!"** |
| 2 | No cardápio, adicione um **Açaí** com um adicional | O total soma o preço do adicional |
| 3 | Abra o carrinho, preencha nome, endereço e pagamento e clique em **Enviar pedido** | Aparece o botão verde **"Abrir WhatsApp e enviar"** com a mensagem pronta |
| 4 | No painel, em **Pastéis Salgados**, marque **Carne** como **em falta** | Em até 30 s, no cliente, o *Pastel de Carne* mostra **"Sem Carne"** |
| 5 | Clique em **Voltou ao estoque** na Carne | O pastel volta a ficar disponível |
| 6 | No painel, mude o preço de um produto | O novo preço aparece no cliente |
| 7 | No painel, clique em **Fechar loja** (com uma mensagem) | A faixa fica **vermelha** e o botão de enviar fica bloqueado |
| 8 | Clique em **Abrir loja** | Tudo volta ao normal |

> A atualização no cliente leva **até 30 segundos**. Para ver na hora, recarregue a página (F5).

---

## Parte 9 — Publicar na internet

Até aqui, os sites funcionam **só no seu computador**. Para os clientes acessarem, é preciso publicar. Vamos usar o **GitHub** (guarda o código) e o **Render** (coloca no ar). Os dois têm plano gratuito.

> ⚠️ **Segurança antes de tudo:** o arquivo **`.env`** e a pasta **`venv`** **nunca** podem ir para o GitHub. O arquivo `.gitignore` já impede isso quando você usa o GitHub Desktop (veja abaixo).

### 9.1 Enviar o código para o GitHub

**Opção mais fácil: GitHub Desktop**

1. Crie uma conta em **github.com**.
2. Baixe e instale o **GitHub Desktop** (desktop.github.com) e entre com a sua conta.
3. Clique em **File → Add local repository**, escolha a pasta **`cardapio-python`**. Se ele disser que não é um repositório, clique em **create a repository** e confirme.
4. Confira na lista de arquivos alterados que **não aparece nenhum `.env`** nem `venv`.
5. Escreva `Primeira versão` no campo *Summary*, clique em **Commit to main** e depois em **Publish repository**.
6. **Marque "Keep this code private"** e clique em **Publish repository**.

**Alternativa pelo site do GitHub**

Crie um repositório **privado** e use **Add file → Upload files**. Arraste só as pastas `site_cliente` e `site_admin` e os arquivos soltos. ⚠️ O upload pelo site **ignora o `.gitignore`**: **não arraste** o `.env` nem a pasta `venv`.

### 9.2 Publicar o cardápio dos clientes (Site 1) no Render

1. Crie uma conta em **render.com** (pode entrar com o GitHub) e autorize o acesso ao repositório.
2. Clique em **New +** e depois em **Web Service**.
3. Escolha o repositório do projeto.
4. Preencha:

| Campo | Valor |
|---|---|
| **Name** | `pascai-cardapio` |
| **Language** | Python 3 |
| **Branch** | `main` |
| **Root Directory** | `site_cliente` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app` |
| **Instance Type** | Free |

5. Em **Environment Variables**, clique em **Add Environment Variable** e cadastre uma por uma:

| Nome | Valor |
|---|---|
| `SUPABASE_URL` | a mesma URL |
| `SUPABASE_ANON_KEY` | a mesma chave anon |
| `WHATSAPP_LOJA` | `5535999999999` (o da loja) |
| `NOME_LOJA` | `Pasçaí - Pasteis & Açaí` |
| `FLASK_DEBUG` | `0` |

6. Clique em **Create Web Service**. Aguarde o deploy (alguns minutos) e abra o endereço que termina em `.onrender.com`. Esse é o **link do cardápio** para os clientes.

### 9.3 Publicar o painel da loja (Site 2) no Render

Repita o 9.2 com estas diferenças:

| Campo | Valor |
|---|---|
| **Name** | `pascai-painel` |
| **Root Directory** | `site_admin` |

E estas variáveis de ambiente:

| Nome | Valor |
|---|---|
| `SUPABASE_URL` | a mesma URL |
| `SUPABASE_ANON_KEY` | a mesma chave anon |
| `FLASK_SECRET_KEY` | uma frase longa e aleatória |
| `FLASK_DEBUG` | `0` |

O endereço gerado é o **link do painel**. **Guarde só para você** e não divulgue.

### 9.4 O que esperar do plano gratuito

- O Render **"dorme" após 15 minutos sem acessos**. O primeiro acesso depois disso demora cerca de **1 minuto** para carregar; depois fica normal. Os limites do plano mudam com o tempo, então confira em render.com.
- O Supabase gratuito **pausa o projeto após cerca de 7 dias com pouquíssima atividade**. Se isso acontecer, entre em **supabase.com**, abra o projeto e clique em **Resume project**. Nada é perdido. Você recebe um e-mail de aviso antes da pausa.
- Para evitar os dois comportamentos, existem planos pagos.

- [ ] Código no GitHub (privado), sem o `.env`
- [ ] Site do cliente no ar
- [ ] Painel no ar
- [ ] Teste da Parte 8 repetido com os links publicados

---

## Parte 10 — Rotina do dia a dia

**Ao abrir a loja:**
1. Abra o link do painel e entre.
2. Clique em **Abrir loja** (cartão fica verde).
3. Confira se há algum ingrediente em falta na tela inicial.

**Durante o dia:**
- Acabou um ingrediente? Abra a categoria e clique em **Marcar em falta**.
- Chegou de novo? Clique em **Voltou ao estoque**.
- Os pedidos chegam **no WhatsApp da loja**.

**Ao fechar:**
- Clique em **Fechar loja** e, se quiser, escreva uma mensagem (ex.: *"Voltamos amanhã às 18h"*).

**Quando mudar o cardápio:**
- Preço novo: altere na categoria.
- Produto novo: **+ Novo produto**, depois vincule os ingredientes em **Editar**.
- Foto nova: clique em **📷** no produto.

**Uma vez por semana (importante):** abra o painel ou o cardápio pelo menos uma vez, para o Supabase gratuito **não pausar** por falta de atividade.

---

## Parte 11 — Problemas comuns

| # | O que aconteceu | O que fazer |
|---|---|---|
| 1 | `python não é reconhecido` | Reinstale o Python marcando **Add python.exe to PATH**, ou tente `py` no lugar de `python` |
| 2 | `RuntimeError: Faltam dados no arquivo .env` | O `.env` não existe ou está vazio. Refaça o passo 5.3 (ou 7) e confirme que o arquivo **não** se chama `.env.txt` |
| 3 | O SQL deu erro dizendo que `categorias` ou `produtos` já existem | O projeto tinha tabelas antigas. Crie um **projeto novo** no Supabase ou, no início do `supabase_pascai.sql`, tire os `--` do bloco **LIMPEZA**, rode só ele e depois rode o arquivo inteiro |
| 4 | "E-mail ou senha incorretos" | Confira o e-mail e a senha criados na Parte 2.2. Se esqueceu, em **Authentication → Users** use o menu do usuário para redefinir a senha |
| 5 | "Este usuário não tem permissão de administrador" | O e-mail do login precisa ser **idêntico** ao do script SQL (`reinaldobarbosa@rocketmail.com`) |
| 6 | Cartão amarelo "Botão aberto/fechado ainda não ativado" | Rode o arquivo `atualizacao_loja_aberta_fechada.sql` no SQL Editor |
| 7 | "Não foi possível carregar o cardápio" | Confira URL e chave no `.env`, se o SQL rodou até o fim e se o projeto não está **pausado** |
| 8 | Erro `TemplateNotFound` ou "Não encontrei o arquivo da tela" / o logo não aparece | Falta algum arquivo `.html` (ou o `logo.png`). Olhe a janela preta: ela lista o que falta e a pasta onde colocar. Confira se o nome não terminou em `.html.txt` (ative **Exibir → Extensões de nomes de arquivos** no Windows) e revise a [Parte 1](#parte-1--organizar-os-arquivos) |
| 9 | A foto não sobe | Use JPG, PNG, WEBP ou GIF de até 2 MB. Confirme que o SQL foi executado até o fim |
| 10 | O login do painel cai toda hora | Falta a `FLASK_SECRET_KEY` no `.env` do painel |
| 11 | Mudei algo no painel e não apareceu para o cliente | Aguarde até 30 s ou aperte F5. Confirme que os dois sites usam a **mesma** URL do Supabase |
| 12 | O site publicado demora muito no primeiro acesso | Normal no plano gratuito do Render (o serviço "acorda" em cerca de 1 minuto) |
| 13 | O painel publicado não mantém o login | Confirme `FLASK_SECRET_KEY` e `FLASK_DEBUG=0` nas variáveis do Render e acesse pelo endereço `https://` |
| 14 | O projeto do Supabase foi pausado | Entre em supabase.com, abra o projeto e clique em **Resume project** |

---

## Checklist final

- [ ] Arquivos organizados nas pastas corretas
- [ ] Projeto Supabase criado e usuário administrador cadastrado
- [ ] `supabase_pascai.sql` executado ("Success", 37 produtos)
- [ ] Python instalado
- [ ] Painel funcionando em `http://127.0.0.1:5001`
- [ ] Cardápio funcionando em `http://127.0.0.1:5000`
- [ ] Roteiro de testes da Parte 8 concluído
- [ ] Código no GitHub **privado**, sem o `.env`
- [ ] Os dois sites publicados e testados
- [ ] WhatsApp da loja conferido (mande um pedido de teste)

**Pronto!** A Pasçaí tem cardápio digital e painel de gestão no ar. 🎉
