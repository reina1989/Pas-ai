"""
PASÇAÍ — Painel de Gestão do Cardápio (Site Admin)

O que dá para fazer aqui:
  * Ver, por CATEGORIA, todos os produtos e mudar preço, foto e disponibilidade
  * Marcar ingredientes como EM FALTA ou DISPONÍVEL (reflete no site do cliente)
  * Escolher quais adicionais cada produto (ou a categoria inteira) oferece
    e alterar o preço de cada adicional
  * Cadastrar, editar e excluir produtos e ingredientes
  * ABRIR / FECHAR a loja (aparece no site do cliente e bloqueia pedidos)
  * Definir a TAXA DE ENTREGA: por bairro, grátis ou fixa (valor único)

Como a segurança funciona (explicação simples):
  * O dono entra com e-mail e senha (Supabase Auth).
  * O site guarda o "crachá" (token) do dono na sessão e o usa em cada
    pedido ao banco. O banco (RLS) só aceita ESCRITA se o crachá for de
    um e-mail que está na tabela "administradores".
  * Nenhuma chave "secreta" é usada aqui.

Como rodar:  python app.py   (abre em http://127.0.0.1:5001)
"""
import base64
import json
import os
import secrets
import time
import uuid
from decimal import Decimal, InvalidOperation
from functools import wraps

import httpx
from dotenv import load_dotenv
from flask import (
    Flask, abort, flash, redirect, render_template, request, send_from_directory, session, url_for,
)
from markupsafe import escape
from postgrest.exceptions import APIError
from supabase import create_client
from werkzeug.utils import safe_join
import jinja2

BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # pasta onde está este app.py
PASTA_TEMPLATES = os.path.join(BASE_DIR, "templates")
PASTA_STATIC = os.path.join(BASE_DIR, "static")
load_dotenv(os.path.join(BASE_DIR, ".env"))  # lê o arquivo .env que está ao lado do app.py

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
if not SUPABASE_URL or not SUPABASE_ANON_KEY:
    caminho_env = os.path.join(BASE_DIR, ".env")
    if os.path.isfile(caminho_env):
        detalhe = ("O arquivo .env existe, mas SUPABASE_URL ou SUPABASE_ANON_KEY estão vazios "
                   "(confira se não há aspas ou espaços em volta do sinal de =).")
    elif os.path.isfile(caminho_env + ".txt"):
        detalhe = "Encontrei um arquivo chamado .env.txt: renomeie para .env (sem o .txt)."
    else:
        detalhe = "Não encontrei o arquivo .env nesta pasta."
    raise RuntimeError(
        f"Faltam dados no arquivo .env. {detalhe} Ele precisa ficar em: {caminho_env} "
        "(copie o .env.example para .env e preencha SUPABASE_URL e SUPABASE_ANON_KEY)."
    )

app = Flask(__name__, template_folder=PASTA_TEMPLATES, static_folder=None)
# Os arquivos .html são procurados na pasta "templates" e, se não estiverem lá,
# também ao lado do app.py (assim o site funciona mesmo com arquivos soltos).
app.jinja_loader = jinja2.FileSystemLoader([PASTA_TEMPLATES, BASE_DIR])

# Arquivos permitidos quando estiverem soltos ao lado do app.py (nunca expõe o resto da pasta)
ESTATICOS_SOLTOS = {"logo.png"}
TEMPLATES_NECESSARIOS = ["base.html", "_loja.html", "login.html", "painel.html", "categoria.html", "produto_form.html", "ingredientes.html", "entregas.html"]


@app.get("/static/<path:filename>", endpoint="static")
def arquivos_estaticos(filename):
    """Entrega imagens e scripts: primeiro da pasta "static"; se faltar, do lado do app.py."""
    caminho = safe_join(PASTA_STATIC, filename)
    if caminho and os.path.isfile(caminho):
        return send_from_directory(PASTA_STATIC, filename)
    if filename in ESTATICOS_SOLTOS and os.path.isfile(os.path.join(BASE_DIR, filename)):
        return send_from_directory(BASE_DIR, filename)
    abort(404)


def verificar_arquivos():
    """Ao ligar o site, avisa claramente se algum arquivo de tela estiver faltando."""
    faltando = [
        n for n in TEMPLATES_NECESSARIOS
        if not any(os.path.isfile(os.path.join(p, n)) for p in (PASTA_TEMPLATES, BASE_DIR))
    ]
    if faltando:
        print("\n" + "=" * 70)
        print("ATENÇÃO: faltam arquivos das telas do site:")
        for n in faltando:
            print("   -", n)
        print("Coloque-os dentro da pasta (crie a pasta se ela não existir):")
        print("   " + PASTA_TEMPLATES)
        print("=" * 70 + "\n")


verificar_arquivos()


@app.errorhandler(jinja2.TemplateNotFound)
def tela_nao_encontrada(e):
    return (
        f"Não encontrei o arquivo da tela “{escape(e.name)}”. "
        f"Coloque-o dentro da pasta: {escape(PASTA_TEMPLATES)}",
        500,
    )
# Sem FLASK_SECRET_KEY no .env, é gerada uma chave aleatória (o login cai a cada reinício)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Em produção (FLASK_DEBUG=0, site com https) o cookie de login só viaja por conexão segura
    SESSION_COOKIE_SECURE=os.getenv("FLASK_DEBUG", "1") != "1",
    MAX_CONTENT_LENGTH=3 * 1024 * 1024,  # fotos de até ~3 MB
)

TIPOS_VINCULO = {
    "principal": "Principal (se faltar, o produto fica indisponível)",
    "opcional": "Opcional (faz parte, mas não impede a venda)",
    "adicional": "Adicional (extra pago que o cliente pode escolher)",
}
EXTENSOES_FOTO = {"jpg", "jpeg", "png", "webp", "gif"}
TAMANHO_MAX_FOTO = 2 * 1024 * 1024  # 2 MB


# =====================================================================
# Formatação de valores nas telas
# =====================================================================
@app.template_filter("brl")
def filtro_brl(valor) -> str:
    """7.5 -> 'R$ 7,50'"""
    texto = f"{Decimal(str(valor)):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


@app.template_filter("virgula")
def filtro_virgula(valor) -> str:
    """7.5 -> '7,50' (para campos de preço)"""
    return f"{float(valor):.2f}".replace(".", ",")


# =====================================================================
# Sessão, login e proteção
# =====================================================================
class SessaoExpirada(Exception):
    """O login do administrador venceu e precisa ser refeito."""


def _token_vai_vencer(token: str) -> bool:
    """Lê a data de validade do token (sem precisar de biblioteca extra)."""
    try:
        parte = token.split(".")[1]
        parte += "=" * (-len(parte) % 4)
        validade = json.loads(base64.urlsafe_b64decode(parte))["exp"]
        return validade - time.time() < 60
    except Exception:
        return True


def banco():
    """Cliente do Supabase 'logado' como o administrador (renova o token se preciso)."""
    token = session.get("access_token")
    if not token:
        raise SessaoExpirada()
    if _token_vai_vencer(token):
        try:
            resp = create_client(SUPABASE_URL, SUPABASE_ANON_KEY).auth.refresh_session(
                session["refresh_token"]
            )
            session["access_token"] = token = resp.session.access_token
            session["refresh_token"] = resp.session.refresh_token
        except Exception:
            raise SessaoExpirada()
    cliente = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    cliente.postgrest.auth(token)  # a partir daqui, o banco enxerga quem somos
    return cliente


def login_obrigatorio(funcao):
    """Decorador: só deixa entrar quem está logado."""
    @wraps(funcao)
    def protegida(*args, **kwargs):
        if "access_token" not in session:
            return redirect(url_for("login"))
        return funcao(*args, **kwargs)
    return protegida


def voltar(padrao: str):
    """Depois de uma ação, volta para a página onde o usuário estava
    (só aceita endereços internos do próprio site, por segurança)."""
    destino = request.form.get("voltar", "")
    if destino.startswith("/") and not destino.startswith("//") and "\\" not in destino:
        return redirect(destino)
    return redirect(padrao)


@app.errorhandler(SessaoExpirada)
def sessao_expirada(_):
    session.clear()
    flash("Sua sessão expirou. Entre novamente.", "erro")
    return redirect(url_for("login"))


@app.errorhandler(APIError)
def erro_do_banco(e):
    """Erros do banco (ex.: sem permissão) viram uma mensagem amigável."""
    if "JWT" in str(e):
        return sessao_expirada(e)
    if request.method == "GET":
        # evita ficar em "loop" de redirecionamentos quando a própria tela falha
        return f"Erro ao consultar o banco de dados: {e.message}", 500
    flash(f"O banco de dados recusou a operação: {e.message}", "erro")
    return redirect(request.referrer or url_for("painel"))


@app.errorhandler(413)
def arquivo_grande(_):
    flash("A foto é muito grande. Use uma foto de até 2 MB.", "erro")
    return redirect(request.referrer or url_for("painel"))


# ---------- Proteção CSRF (impede que outro site faça ações em seu nome) ----------
@app.before_request
def conferir_csrf():
    if request.method == "POST":
        esperado = session.get("csrf_token")
        recebido = request.form.get("csrf_token", "")
        if not esperado or not secrets.compare_digest(esperado, recebido):
            # Formulário vencido (página antiga em cache, sessão trocada no
            # logout etc.): gera um token novo e volta para a tela com um
            # formulário válido, em vez de mostrar erro 400 sem saída.
            session["csrf_token"] = secrets.token_hex(16)
            flash("O formulário expirou. Tente de novo.", "erro")
            if request.path == url_for("login"):
                return redirect(url_for("login"))
            destino = request.referrer or ""
            if destino.startswith(request.host_url):
                return redirect(destino)
            return redirect(url_for("painel"))


@app.context_processor
def injetar_comuns():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return {
        "csrf_token": session["csrf_token"],
        "email_admin": session.get("email"),
        "pagina_atual": request.full_path.rstrip("?"),  # usado para "voltar" depois das ações
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        senha = request.form.get("senha", "")
        cliente = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
        try:
            resp = cliente.auth.sign_in_with_password({"email": email, "password": senha})
        except Exception:
            flash("E-mail ou senha incorretos.", "erro")
            return render_template("login.html")

        # Confere no banco se este e-mail é de administrador
        cliente.postgrest.auth(resp.session.access_token)
        if not cliente.rpc("sou_admin").execute().data:
            flash("Este usuário não tem permissão de administrador.", "erro")
            return render_template("login.html")

        session.clear()
        session["access_token"] = resp.session.access_token
        session["refresh_token"] = resp.session.refresh_token
        session["email"] = email
        return redirect(url_for("painel"))
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# =====================================================================
# Funções auxiliares
# =====================================================================
def ler_preco(texto: str) -> float:
    """Converte '12,50' ou '12.50' em número. Lança ValueError se inválido."""
    try:
        valor = Decimal(texto.strip().replace(",", "."))
    except InvalidOperation:
        raise ValueError("Preço inválido.")
    if valor < 0 or valor > 100000:
        raise ValueError("Preço inválido.")
    return float(round(valor, 2))


def enviar_foto(arquivo) -> str:
    """Envia a foto para o Storage do Supabase e devolve o endereço público."""
    extensao = arquivo.filename.rsplit(".", 1)[-1].lower() if "." in arquivo.filename else ""
    if extensao not in EXTENSOES_FOTO:
        raise ValueError("Use uma foto JPG, PNG, WEBP ou GIF.")
    conteudo = arquivo.read()
    if len(conteudo) > TAMANHO_MAX_FOTO:
        raise ValueError("A foto é muito grande. Use uma foto de até 2 MB.")
    nome = f"{uuid.uuid4().hex}.{extensao}"
    resp = httpx.post(
        f"{SUPABASE_URL}/storage/v1/object/produtos/{nome}",
        headers={
            "apikey": SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {session['access_token']}",
            "Content-Type": arquivo.mimetype or "application/octet-stream",
        },
        content=conteudo,
        timeout=30,
    )
    if resp.status_code >= 300:
        raise ValueError("Não foi possível enviar a foto. Confira se o script do banco foi executado.")
    return f"{SUPABASE_URL}/storage/v1/object/public/produtos/{nome}"


# =====================================================================
# LOJA ABERTA / FECHADA
# =====================================================================
def buscar_loja(bd) -> dict:
    """Lê se a loja está aberta. Se a tabela ainda não existe, avisa na tela."""
    try:
        linhas = bd.table("configuracoes").select("*").eq("id", 1).execute().data
    except APIError:
        return {"loja_aberta": None, "mensagem_fechado": None}  # None = falta rodar o script
    return linhas[0] if linhas else {"loja_aberta": True, "mensagem_fechado": None}


@app.post("/loja/alternar")
@login_obrigatorio
def loja_alternar():
    """Botão ABRIR / FECHAR a loja. Reflete no site do cliente em até 30 segundos."""
    aberta = request.form.get("aberta") == "1"
    mensagem = request.form.get("mensagem", "").strip()[:200] or None
    banco().table("configuracoes").upsert(
        {
            "id": 1,
            "loja_aberta": aberta,
            "mensagem_fechado": None if aberta else mensagem,
            "atualizado_em": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
        on_conflict="id",
    ).execute()
    flash("Loja ABERTA. Os clientes já podem pedir." if aberta else "Loja FECHADA. Os pedidos estão bloqueados.", "ok")
    return voltar(url_for("painel"))


# =====================================================================
# TAXA DE ENTREGA: por bairro, grátis ou fixa
# =====================================================================
# O modo fica em configuracoes.entrega_modo ('bairro', 'gratis' ou 'fixa')
# e o valor da fixa em configuracoes.taxa_fixa. As duas colunas JÁ EXISTEM
# no banco real (conferido em Database > Tables em 11/12/2026; linha id=1
# com entrega_modo='bairro' e taxa_fixa=0). O arquivo
# atualizacao_modo_entrega.sql é só uma garantia idempotente para outro
# ambiente onde elas faltem; nesse caso o código usa o modo 'bairro' e a
# taxa_entrega existente como valor inicial da fixa, para a tela não quebrar.
MODOS_ENTREGA = {"bairro", "gratis", "fixa"}


def buscar_entrega_modo(bd) -> dict:
    """Lê o modo de entrega atual, com reserva se as colunas ainda não existem."""
    try:
        linhas = bd.table("configuracoes").select("*").eq("id", 1).execute().data
    except APIError:
        linhas = []
    cfg = linhas[0] if linhas else {}
    modo = cfg.get("entrega_modo")
    fixa = cfg.get("taxa_fixa")
    if fixa is None:
        fixa = cfg.get("taxa_entrega") or 0
    return {
        "modo": modo if modo in MODOS_ENTREGA else "bairro",
        "taxa_fixa": float(fixa),
        # True quando o SQL de atualização ainda não foi rodado no Supabase
        "migracao_pendente": "entrega_modo" not in cfg or "taxa_fixa" not in cfg,
    }


@app.get("/entregas")
@login_obrigatorio
def entregas():
    """Tela da taxa de entrega: modo (bairro/grátis/fixa) e tabela de bairros."""
    bd = banco()
    try:
        bairros = bd.table("bairros_entrega").select("*").order("nome").execute().data
    except APIError:
        bairros = None  # tabela ainda não criada: a tela mostra o aviso
    resumo = {"total": 0, "ativos": 0, "menor": None, "maior": None}
    if bairros:
        taxas_ativas = [float(b["taxa"]) for b in bairros if b["ativo"]]
        resumo = {
            "total": len(bairros),
            "ativos": len(taxas_ativas),
            "menor": min(taxas_ativas) if taxas_ativas else None,
            "maior": max(taxas_ativas) if taxas_ativas else None,
        }
    return render_template(
        "entregas.html", bairros=bairros, resumo=resumo, entrega=buscar_entrega_modo(bd)
    )


@app.post("/entregas/salvar")
@login_obrigatorio
def entregas_salvar():
    """Salva o modo de entrega escolhido e o valor da taxa fixa."""
    bd = banco()
    modo = request.form.get("entrega_modo", "")
    if modo not in MODOS_ENTREGA:
        flash("Escolha um modo de entrega válido.", "erro")
        return voltar(url_for("entregas"))
    try:
        texto_fixa = request.form.get("taxa_fixa")
        if texto_fixa is None or texto_fixa.strip() == "":
            # Campo desabilitado na tela (modo diferente de 'fixa'):
            # mantém o valor que já estava guardado.
            taxa_fixa = buscar_entrega_modo(bd)["taxa_fixa"]
        else:
            taxa_fixa = ler_preco(texto_fixa)  # aceita vírgula: '10,00'
    except ValueError as e:
        flash(str(e), "erro")
        return voltar(url_for("entregas"))
    dados = {
        "entrega_modo": modo,
        "taxa_fixa": taxa_fixa,
        "atualizado_em": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    # Mantém configuracoes.taxa_entrega (coluna antiga, ainda lida por
    # código legado) em sincronia: fixa -> valor da fixa; grátis -> 0.
    # No modo 'bairro' ela não é forçada, pois a taxa varia por bairro.
    if modo == "fixa":
        dados["taxa_entrega"] = taxa_fixa
    elif modo == "gratis":
        dados["taxa_entrega"] = 0
    try:
        bd.table("configuracoes").update(dados).eq("id", 1).execute()
    except APIError:
        flash(
            "Não foi possível salvar. Confira se as colunas entrega_modo e "
            "taxa_fixa existem em configuracoes (o arquivo "
            "atualizacao_modo_entrega.sql as cria se faltarem).",
            "erro",
        )
        return voltar(url_for("entregas"))
    nomes = {"bairro": "por bairro", "gratis": "GRÁTIS", "fixa": "FIXA"}
    flash(f"Entrega {nomes[modo]} ativada. Já vale no site do cliente.", "ok")
    return voltar(url_for("entregas"))


def _dados_bairro() -> dict:
    """Valida nome e taxa de bairro vindos do formulário."""
    nome = request.form.get("nome", "").strip()
    if not nome:
        raise ValueError("Informe o nome do bairro.")
    return {"nome": nome[:80], "taxa": ler_preco(request.form.get("taxa", ""))}


@app.post("/entregas/novo")
@login_obrigatorio
def entrega_nova():
    try:
        dados = _dados_bairro()
    except ValueError as e:
        flash(str(e), "erro")
        return voltar(url_for("entregas"))
    dados["ativo"] = True
    banco().table("bairros_entrega").insert(dados).execute()
    flash("Bairro adicionado à tabela de entrega.", "ok")
    return voltar(url_for("entregas"))


@app.post("/entregas/<int:bairro_id>/editar")
@login_obrigatorio
def entrega_editar(bairro_id):
    try:
        dados = _dados_bairro()
    except ValueError as e:
        flash(str(e), "erro")
        return voltar(url_for("entregas"))
    banco().table("bairros_entrega").update(dados).eq("id", bairro_id).execute()
    flash("Bairro atualizado.", "ok")
    return voltar(url_for("entregas"))


@app.post("/entregas/<int:bairro_id>/ativo")
@login_obrigatorio
def entrega_ativo(bairro_id):
    """Pausa ou reativa a entrega em um bairro (some da lista do cliente)."""
    ativo = request.form.get("ativo") == "1"
    banco().table("bairros_entrega").update({"ativo": ativo}).eq("id", bairro_id).execute()
    flash("Entrega reativada neste bairro." if ativo else "Entrega pausada neste bairro.", "ok")
    return voltar(url_for("entregas"))


@app.post("/entregas/<int:bairro_id>/excluir")
@login_obrigatorio
def entrega_excluir(bairro_id):
    banco().table("bairros_entrega").delete().eq("id", bairro_id).execute()
    flash("Bairro excluído da tabela de entrega.", "ok")
    return voltar(url_for("entregas"))


# =====================================================================
# INÍCIO: visão geral
# =====================================================================
@app.get("/")
@login_obrigatorio
def painel():
    """Tela inicial: categorias e ingredientes que estão em falta agora."""
    bd = banco()
    categorias = bd.table("categorias").select("*").order("ordem_exibicao").execute().data
    produtos = bd.table("vw_cardapio").select("id, categoria_id, disponivel").execute().data
    em_falta = (
        bd.table("ingredientes").select("id, nome").eq("disponivel", False).order("nome").execute().data
    )
    for c in categorias:
        meus = [p for p in produtos if p["categoria_id"] == c["id"]]
        c["total"] = len(meus)
        c["indisponiveis"] = sum(1 for p in meus if not p["disponivel"])
    return render_template("painel.html", categorias=categorias, em_falta=em_falta, loja=buscar_loja(bd))


# =====================================================================
# CATEGORIA: produtos, estoque e adicionais de uma categoria
# =====================================================================
@app.get("/categoria/<int:categoria_id>")
@login_obrigatorio
def categoria(categoria_id):
    bd = banco()
    categorias = bd.table("categorias").select("*").order("ordem_exibicao").execute().data
    cat = next((c for c in categorias if c["id"] == categoria_id), None)
    if cat is None:
        abort(404)

    produtos = (
        bd.table("vw_cardapio").select("*").eq("categoria_id", categoria_id)
        .order("preco").order("nome").execute().data
    )
    ids = [p["id"] for p in produtos]
    vinculos = []
    if ids:
        vinculos = (
            bd.table("produto_ingredientes")
            .select("produto_id, ingrediente_id, tipo, ingredientes(id, nome, disponivel, preco_adicional)")
            .in_("produto_id", ids)
            .execute()
            .data
        )
    todos_ingredientes = bd.table("ingredientes").select("id, nome").order("nome").execute().data

    # Organiza os dados para a tela
    adicionais_por_produto = {pid: [] for pid in ids}
    ingredientes = {}   # ingredientes usados nesta categoria
    for v in vinculos:
        i = v["ingredientes"]
        d = ingredientes.setdefault(i["id"], {
            "id": i["id"], "nome": i["nome"], "disponivel": i["disponivel"],
            "preco": float(i["preco_adicional"]),
            "principal": 0, "opcional": 0, "adicional": 0,
        })
        d[v["tipo"]] += 1
        if v["tipo"] == "adicional":
            adicionais_por_produto[v["produto_id"]].append({
                "ingrediente_id": i["id"], "nome": i["nome"],
                "disponivel": i["disponivel"], "preco": float(i["preco_adicional"]),
            })
    for lista in adicionais_por_produto.values():
        lista.sort(key=lambda a: a["nome"].lower())

    # Em falta primeiro, depois ordem alfabética
    ingredientes_cat = sorted(ingredientes.values(), key=lambda d: (d["disponivel"], d["nome"].lower()))
    adicionais_cat = sorted(
        (d for d in ingredientes.values() if d["adicional"] > 0), key=lambda d: d["nome"].lower()
    )
    return render_template(
        "categoria.html", categorias=categorias, cat=cat, produtos=produtos,
        adicionais_por_produto=adicionais_por_produto, ingredientes_cat=ingredientes_cat,
        adicionais_cat=adicionais_cat, todos_ingredientes=todos_ingredientes,
        loja=buscar_loja(bd),
    )


@app.post("/categoria/<int:categoria_id>/adicionais")
@login_obrigatorio
def categoria_adicional_adicionar(categoria_id):
    """Oferece um adicional em TODOS os produtos da categoria."""
    bd = banco()
    try:
        ingrediente_id = int(request.form.get("ingrediente_id", ""))
    except ValueError:
        flash("Escolha um ingrediente.", "erro")
        return voltar(url_for("categoria", categoria_id=categoria_id))
    produtos = bd.table("produtos").select("id").eq("categoria_id", categoria_id).execute().data
    if produtos:
        linhas = [
            {"produto_id": p["id"], "ingrediente_id": ingrediente_id, "tipo": "adicional"}
            for p in produtos
        ]
        # ignore_duplicates: quem já tem esse ingrediente (como receita) fica como está
        bd.table("produto_ingredientes").upsert(
            linhas, on_conflict="produto_id,ingrediente_id", ignore_duplicates=True
        ).execute()
    flash("Adicional oferecido nos produtos da categoria (exceto onde já faz parte da receita).", "ok")
    return voltar(url_for("categoria", categoria_id=categoria_id))


@app.post("/categoria/<int:categoria_id>/adicionais/<int:ingrediente_id>/remover")
@login_obrigatorio
def categoria_adicional_remover(categoria_id, ingrediente_id):
    """Tira um adicional de TODOS os produtos da categoria."""
    bd = banco()
    ids = [p["id"] for p in bd.table("produtos").select("id").eq("categoria_id", categoria_id).execute().data]
    if ids:
        bd.table("produto_ingredientes").delete().eq("ingrediente_id", ingrediente_id).eq(
            "tipo", "adicional"
        ).in_("produto_id", ids).execute()
    flash("Adicional removido dos produtos da categoria.", "ok")
    return voltar(url_for("categoria", categoria_id=categoria_id))


# =====================================================================
# PRODUTOS
# =====================================================================
@app.route("/produtos/novo", methods=["GET", "POST"])
@app.route("/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
@login_obrigatorio
def produto_form(produto_id=None):
    """Cadastrar ou editar produto (e, ao editar, vincular ingredientes)."""
    bd = banco()
    categorias = bd.table("categorias").select("*").order("ordem_exibicao").execute().data
    categoria_pre = request.args.get("categoria", type=int)  # categoria já escolhida ao clicar em "+ Novo"
    produto = None
    if produto_id:
        achados = bd.table("produtos").select("*").eq("id", produto_id).execute().data
        if not achados:
            abort(404)
        produto = achados[0]

    if request.method == "POST":
        try:
            nome = request.form.get("nome", "").strip()
            if not nome:
                raise ValueError("Informe o nome do produto.")
            dados = {
                "nome": nome[:120],
                "descricao": request.form.get("descricao", "").strip()[:300] or None,
                "preco": ler_preco(request.form.get("preco", "")),
                "categoria_id": int(request.form.get("categoria_id", "0")),
                "emoji": request.form.get("emoji", "").strip()[:8] or "🍽️",
                "ativo": request.form.get("ativo") == "1",
            }
            foto = request.files.get("foto")
            if foto and foto.filename:
                dados["imagem_url"] = enviar_foto(foto)
            elif request.form.get("remover_foto") == "1":
                dados["imagem_url"] = None
        except ValueError as e:
            flash(str(e), "erro")
            return render_template(
                "produto_form.html", produto=produto, categorias=categorias, categoria_pre=categoria_pre,
                vinculos=[], ingredientes=[], tipos=TIPOS_VINCULO,
            )

        if produto_id:
            bd.table("produtos").update(dados).eq("id", produto_id).execute()
            flash("Produto atualizado.", "ok")
        else:
            novo = bd.table("produtos").insert(dados).execute().data[0]
            produto_id = novo["id"]
            flash("Produto cadastrado! Agora vincule os ingredientes e adicionais.", "ok")
        return redirect(url_for("produto_form", produto_id=produto_id))

    vinculos, ingredientes = [], []
    if produto_id:
        vinculos = (
            bd.table("produto_ingredientes")
            .select("ingrediente_id, tipo, ingredientes(nome, disponivel, preco_adicional)")
            .eq("produto_id", produto_id)
            .execute()
            .data
        )
        vinculos.sort(key=lambda v: (v["tipo"], v["ingredientes"]["nome"]))
        ingredientes = bd.table("ingredientes").select("id, nome").order("nome").execute().data
    return render_template(
        "produto_form.html", produto=produto, categorias=categorias, categoria_pre=categoria_pre,
        vinculos=vinculos, ingredientes=ingredientes, tipos=TIPOS_VINCULO,
    )


@app.post("/produtos/<int:produto_id>/ativo")
@login_obrigatorio
def produto_ativo(produto_id):
    """Botão rápido: ativar ou desativar o produto."""
    ativo = request.form.get("ativo") == "1"
    banco().table("produtos").update({"ativo": ativo}).eq("id", produto_id).execute()
    flash("Produto ativado." if ativo else "Produto desativado.", "ok")
    return voltar(url_for("painel"))


@app.post("/produtos/<int:produto_id>/preco")
@login_obrigatorio
def produto_preco(produto_id):
    """Altera só o preço do produto (campo rápido da tela da categoria)."""
    try:
        preco = ler_preco(request.form.get("preco", ""))
    except ValueError as e:
        flash(str(e), "erro")
        return voltar(url_for("painel"))
    banco().table("produtos").update({"preco": preco}).eq("id", produto_id).execute()
    flash("Preço atualizado.", "ok")
    return voltar(url_for("painel"))


@app.post("/produtos/<int:produto_id>/foto")
@login_obrigatorio
def produto_foto(produto_id):
    """Troca ou remove a foto do produto (botão rápido da tela da categoria)."""
    bd = banco()  # renova o login antes de enviar a foto
    try:
        if request.form.get("remover") == "1":
            dados, msg = {"imagem_url": None}, "Foto removida."
        else:
            arquivo = request.files.get("foto")
            if not arquivo or not arquivo.filename:
                raise ValueError("Escolha uma foto.")
            dados, msg = {"imagem_url": enviar_foto(arquivo)}, "Foto atualizada."
        bd.table("produtos").update(dados).eq("id", produto_id).execute()
        flash(msg, "ok")
    except ValueError as e:
        flash(str(e), "erro")
    return voltar(url_for("painel"))


@app.post("/produtos/<int:produto_id>/excluir")
@login_obrigatorio
def produto_excluir(produto_id):
    banco().table("produtos").delete().eq("id", produto_id).execute()
    flash("Produto excluído.", "ok")
    return voltar(url_for("painel"))


# ---------- Vínculos produto <-> ingrediente ----------
@app.post("/produtos/<int:produto_id>/vinculos")
@login_obrigatorio
def vinculo_adicionar(produto_id):
    """Vincula um ingrediente ao produto (ou troca o tipo se já estiver vinculado)."""
    tipo = request.form.get("tipo")
    try:
        ingrediente_id = int(request.form.get("ingrediente_id", ""))
    except ValueError:
        flash("Escolha um ingrediente.", "erro")
        return redirect(url_for("produto_form", produto_id=produto_id))
    if tipo not in TIPOS_VINCULO:
        abort(400)
    banco().table("produto_ingredientes").upsert(
        {"produto_id": produto_id, "ingrediente_id": ingrediente_id, "tipo": tipo},
        on_conflict="produto_id,ingrediente_id",
    ).execute()
    flash("Ingrediente vinculado.", "ok")
    return redirect(url_for("produto_form", produto_id=produto_id))


@app.post("/produtos/<int:produto_id>/adicionais")
@login_obrigatorio
def produto_adicional_novo(produto_id):
    """Atalho da tela da categoria: acrescenta UM adicional a UM produto."""
    bd = banco()
    try:
        ingrediente_id = int(request.form.get("ingrediente_id", ""))
    except ValueError:
        flash("Escolha um adicional.", "erro")
        return voltar(url_for("painel"))
    atual = (
        bd.table("produto_ingredientes").select("tipo")
        .eq("produto_id", produto_id).eq("ingrediente_id", ingrediente_id).execute().data
    )
    if atual and atual[0]["tipo"] != "adicional":
        flash("Esse ingrediente já faz parte da receita do produto. Para mudar, use Editar.", "erro")
    elif atual:
        flash("Esse adicional já está neste produto.", "erro")
    else:
        bd.table("produto_ingredientes").insert(
            {"produto_id": produto_id, "ingrediente_id": ingrediente_id, "tipo": "adicional"}
        ).execute()
        flash("Adicional incluído no produto.", "ok")
    return voltar(url_for("painel"))


@app.post("/produtos/<int:produto_id>/vinculos/<int:ingrediente_id>/remover")
@login_obrigatorio
def vinculo_remover(produto_id, ingrediente_id):
    banco().table("produto_ingredientes").delete().eq("produto_id", produto_id).eq(
        "ingrediente_id", ingrediente_id
    ).execute()
    flash("Ingrediente desvinculado.", "ok")
    return voltar(url_for("produto_form", produto_id=produto_id))


# =====================================================================
# INGREDIENTES
# =====================================================================
@app.get("/ingredientes")
@login_obrigatorio
def ingredientes():
    bd = banco()
    lista = bd.table("ingredientes").select("*").order("nome").execute().data
    vinculos = bd.table("produto_ingredientes").select("ingrediente_id, tipo").execute().data
    # quantos produtos dependem de cada ingrediente
    for ing in lista:
        meus = [v for v in vinculos if v["ingrediente_id"] == ing["id"]]
        ing["usado_em"] = len(meus)
        ing["principal_em"] = sum(1 for v in meus if v["tipo"] == "principal")
    return render_template("ingredientes.html", ingredientes=lista)


@app.post("/ingredientes/novo")
@login_obrigatorio
def ingrediente_novo():
    try:
        nome = request.form.get("nome", "").strip()
        if not nome:
            raise ValueError("Informe o nome do ingrediente.")
        preco = ler_preco(request.form.get("preco_adicional", "0") or "0")
        banco().table("ingredientes").insert(
            {"nome": nome[:80], "preco_adicional": preco}
        ).execute()
        flash("Ingrediente cadastrado.", "ok")
    except ValueError as e:
        flash(str(e), "erro")
    return voltar(url_for("ingredientes"))


@app.post("/ingredientes/<int:ingrediente_id>/estoque")
@login_obrigatorio
def ingrediente_estoque(ingrediente_id):
    """Marca o ingrediente como EM FALTA ou DISPONÍVEL. Reflete no site do cliente."""
    disponivel = request.form.get("disponivel") == "1"
    banco().table("ingredientes").update({"disponivel": disponivel}).eq("id", ingrediente_id).execute()
    flash("Ingrediente disponível novamente." if disponivel else "Ingrediente marcado como EM FALTA.", "ok")
    return voltar(url_for("ingredientes"))


@app.post("/ingredientes/<int:ingrediente_id>/preco")
@login_obrigatorio
def ingrediente_preco(ingrediente_id):
    """Altera só o preço do adicional (campo rápido da tela da categoria)."""
    try:
        preco = ler_preco(request.form.get("preco", ""))
    except ValueError as e:
        flash(str(e), "erro")
        return voltar(url_for("ingredientes"))
    banco().table("ingredientes").update({"preco_adicional": preco}).eq("id", ingrediente_id).execute()
    flash("Preço do adicional atualizado.", "ok")
    return voltar(url_for("ingredientes"))


@app.post("/ingredientes/<int:ingrediente_id>/editar")
@login_obrigatorio
def ingrediente_editar(ingrediente_id):
    try:
        nome = request.form.get("nome", "").strip()
        if not nome:
            raise ValueError("Informe o nome do ingrediente.")
        preco = ler_preco(request.form.get("preco_adicional", "0") or "0")
        banco().table("ingredientes").update(
            {"nome": nome[:80], "preco_adicional": preco}
        ).eq("id", ingrediente_id).execute()
        flash("Ingrediente atualizado.", "ok")
    except ValueError as e:
        flash(str(e), "erro")
    return voltar(url_for("ingredientes"))


@app.post("/ingredientes/<int:ingrediente_id>/excluir")
@login_obrigatorio
def ingrediente_excluir(ingrediente_id):
    """Exclui o ingrediente (e desvincula de todos os produtos)."""
    banco().table("ingredientes").delete().eq("id", ingrediente_id).execute()
    flash("Ingrediente excluído e desvinculado dos produtos.", "ok")
    return voltar(url_for("ingredientes"))


if __name__ == "__main__":
    # debug=True só para testar no seu computador. Em produção, desligue.
    app.run(host="127.0.0.1", port=5001, debug=os.getenv("FLASK_DEBUG", "1") == "1")
