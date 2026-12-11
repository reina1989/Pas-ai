"""
SITE 1 — Vitrine e Vendas (Cliente)

O que este arquivo faz:
  1. Lê o cardápio do Supabase (só LEITURA, usando a chave pública "anon").
  2. Entrega o cardápio ao navegador em /api/cardapio (JSON).
  3. Recebe o carrinho em /api/pedido, CONFERE tudo no banco (preços e
     disponibilidade) e devolve o link do WhatsApp com o resumo pronto.

Como rodar:  python app.py   (abre em http://127.0.0.1:5000)
"""
import os
import urllib.parse
from decimal import Decimal

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request, send_from_directory
from markupsafe import escape
from supabase import create_client
from werkzeug.utils import safe_join
import jinja2

BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # pasta onde está este app.py
PASTA_TEMPLATES = os.path.join(BASE_DIR, "templates")
PASTA_STATIC = os.path.join(BASE_DIR, "static")
load_dotenv(os.path.join(BASE_DIR, ".env"))  # lê o arquivo .env que está ao lado do app.py

# ---------------------------------------------------------------------
# Configuração (vem do arquivo .env)
# ---------------------------------------------------------------------
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
WHATSAPP_LOJA = "".join(c for c in os.getenv("WHATSAPP_LOJA", "") if c.isdigit())
NOME_LOJA = os.getenv("NOME_LOJA", "Nosso Cardápio")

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
ESTATICOS_SOLTOS = {"script.js"}
TEMPLATES_NECESSARIOS = ["index.html"]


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

supabase = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

PAGAMENTOS = {"pix": "Pix", "cartao": "Cartão na entrega", "dinheiro": "Dinheiro"}


# ---------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------
def brl(valor) -> str:
    """Formata número como moeda brasileira: 1234.5 -> 'R$ 1.234,50'."""
    texto = f"{Decimal(str(valor)):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def motivo_indisponivel(produto: dict) -> str | None:
    """Explica por que o produto não pode ser pedido (ou None se pode)."""
    if not produto["ativo"]:
        return "Indisponível no momento"
    if not produto["disponivel"]:
        return f"Sem {produto['ingredientes_em_falta']}"
    return None


def buscar_loja() -> dict:
    """Lê se a loja está aberta. Se der erro (ou a tabela não existir), considera ABERTA."""
    try:
        linhas = supabase.table("configuracoes").select("*").eq("id", 1).execute().data
        if linhas:
            return {"aberta": bool(linhas[0]["loja_aberta"]), "mensagem": linhas[0].get("mensagem_fechado")}
    except Exception:
        pass
    return {"aberta": True, "mensagem": None}


MODOS_ENTREGA = {"bairro", "gratis", "fixa"}


def buscar_entrega() -> dict:
    """Modo de entrega definido no admin e bairros ativos.

    modo 'bairro': taxa do bairro escolhido; 'gratis': R$ 0;
    'fixa': valor único de taxa_fixa. As colunas entrega_modo/taxa_fixa já
    existem no banco real; se faltarem em outro ambiente, vale 'bairro' e a
    taxa_entrega existente como valor inicial da fixa.
    """
    cfg = {}
    try:
        linhas = supabase.table("configuracoes").select("*").eq("id", 1).execute().data
        cfg = linhas[0] if linhas else {}
    except Exception:
        pass
    modo = cfg.get("entrega_modo")
    fixa = cfg.get("taxa_fixa")
    if fixa is None:
        fixa = cfg.get("taxa_entrega") or 0
    bairros = []
    try:
        bairros = (
            supabase.table("bairros_entrega")
            .select("id, nome, taxa")
            .eq("ativo", True)
            .order("nome")
            .execute()
            .data
        )
    except Exception:
        pass
    return {
        "modo": modo if modo in MODOS_ENTREGA else "bairro",
        "taxa_fixa": float(fixa),
        "bairros": [
            {"id": b["id"], "nome": b["nome"], "taxa": float(b["taxa"])} for b in bairros
        ],
    }


def calcular_taxa(entrega: dict, tipo: str, bairro_id, bairro_nome):
    """Taxa de entrega conforme o modo. Devolve (taxa, nome_do_bairro).

    Lança ValueError com mensagem para o cliente quando, no modo
    'bairro', nenhum bairro válido foi informado.
    """
    if tipo == "retirada" or entrega["modo"] == "gratis":
        return Decimal("0"), None
    if entrega["modo"] == "fixa":
        return Decimal(str(entrega["taxa_fixa"])), None
    escolhido = None
    for b in entrega["bairros"]:
        if bairro_id is not None and str(b["id"]) == str(bairro_id):
            escolhido = b
            break
        if bairro_nome and b["nome"].strip().lower() == str(bairro_nome).strip().lower():
            escolhido = b
            break
    if escolhido is None:
        raise ValueError("Selecione o bairro de entrega.")
    return Decimal(str(escolhido["taxa"])), escolhido["nome"]


def buscar_cardapio():
    """Busca categorias, produtos (já com disponibilidade) e adicionais."""
    categorias = (
        supabase.table("categorias")
        .select("id, nome, emoji, ordem_exibicao")
        .order("ordem_exibicao")
        .execute()
        .data
    )
    produtos = supabase.table("vw_cardapio").select("*").order("nome").execute().data
    adicionais = supabase.table("vw_adicionais").select("*").execute().data

    # Agrupa os adicionais por produto (esconde os que estão em falta)
    por_produto: dict[int, list] = {}
    for a in adicionais:
        if a["disponivel"]:
            por_produto.setdefault(a["produto_id"], []).append(
                {"id": a["ingrediente_id"], "nome": a["nome"], "preco": float(a["preco_adicional"])}
            )

    for p in produtos:
        p["preco"] = float(p["preco"])
        p["adicionais"] = por_produto.get(p["id"], [])
        p["motivo"] = motivo_indisponivel(p)
    return categorias, produtos


# ---------------------------------------------------------------------
# Rotas (endereços do site)
# ---------------------------------------------------------------------
@app.get("/")
def pagina_inicial():
    return render_template("index.html", nome_loja=NOME_LOJA,
    url=os.getenv("SUPABASE_URL_PUBLICA"),
    key=os.getenv("SUPABASE_CHAVE_PUBLICA"))


@app.get("/api/cardapio")
def api_cardapio():
    """Cardápio atual. O navegador consulta isto de tempos em tempos."""
    try:
        categorias, produtos = buscar_cardapio()
    except Exception:
        return jsonify({"erro": "Não foi possível carregar o cardápio agora."}), 503
    resposta = jsonify(
        {
            "categorias": categorias,
            "produtos": produtos,
            "loja": buscar_loja(),
            "entrega": buscar_entrega(),
        }
    )
    resposta.headers["Cache-Control"] = "no-store"  # sempre dados frescos
    return resposta


@app.post("/api/pedido")
def api_pedido():
    """
    Recebe o carrinho, recalcula tudo com os dados do banco e monta o
    link do WhatsApp. Assim ninguém consegue "inventar" um preço.

    Formato esperado:
      {"cliente": {"nome":..., "endereco":..., "pagamento":..., "obs":...,
                   "tipo": "entrega"|"retirada", "bairro_id": 1},
       "itens": [{"produto_id": 1, "quantidade": 2,
                  "adicionais_ids": [5, 7], "obs": "sem cebola"}]}

    A taxa de entrega é calculada aqui, conforme o modo definido no
    admin (por bairro, grátis ou fixa). Nos modos grátis/fixa e na
    retirada, não é preciso informar bairro.
    """
    dados = request.get_json(silent=True) or {}
    itens = dados.get("itens") or []
    cliente = dados.get("cliente") or {}

    def erro(msg):
        return jsonify({"ok": False, "erro": msg}), 400

    nome = str(cliente.get("nome", "")).strip()[:100]
    endereco = str(cliente.get("endereco", "")).strip()[:250]
    pagamento = cliente.get("pagamento")
    obs_geral = str(cliente.get("obs", "")).strip()[:300]
    tipo = cliente.get("tipo") if cliente.get("tipo") in ("entrega", "retirada") else "entrega"

    loja = buscar_loja()
    if not loja["aberta"]:
        return erro("Estamos fechados no momento. " + (loja["mensagem"] or "Volte em breve!"))
    if not itens or not isinstance(itens, list) or len(itens) > 50:
        return erro("Seu carrinho está vazio.")
    if not nome or (tipo == "entrega" and not endereco):
        return erro("Informe seu nome e endereço de entrega.")
    if pagamento not in PAGAMENTOS:
        return erro("Escolha a forma de pagamento.")

    entrega = buscar_entrega()
    try:
        taxa, bairro_nome = calcular_taxa(
            entrega, tipo, cliente.get("bairro_id"), cliente.get("bairro")
        )
    except ValueError as e:
        return erro(str(e))

    try:
        ids = list({int(i["produto_id"]) for i in itens})
        produtos = {
            p["id"]: p
            for p in supabase.table("vw_cardapio").select("*").in_("id", ids).execute().data
        }
        adicionais = supabase.table("vw_adicionais").select("*").in_("produto_id", ids).execute().data
    except Exception:
        return erro("Não foi possível conferir o cardápio. Tente novamente.")

    # (produto_id, ingrediente_id) -> dados do adicional
    mapa_adicionais = {(a["produto_id"], a["ingrediente_id"]): a for a in adicionais}

    linhas, subtotal_itens = [], Decimal("0")
    for item in itens:
        try:
            pid = int(item["produto_id"])
            qtd = int(item.get("quantidade", 1))
            ids_ad = [int(x) for x in item.get("adicionais_ids", [])]
        except (KeyError, TypeError, ValueError):
            return erro("Item inválido no carrinho.")

        produto = produtos.get(pid)
        if produto is None or not (1 <= qtd <= 50):
            return erro("Item inválido no carrinho.")
        if not produto["disponivel"]:
            return erro(f"“{produto['nome']}” não está disponível agora. Remova do carrinho.")

        unitario = Decimal(str(produto["preco"]))
        nomes_ad = []
        for ing_id in ids_ad:
            ad = mapa_adicionais.get((pid, ing_id))
            if ad is None or not ad["disponivel"]:
                return erro(f"Um adicional de “{produto['nome']}” não está mais disponível.")
            unitario += Decimal(str(ad["preco_adicional"]))
            nomes_ad.append(ad["nome"])

        subtotal = unitario * qtd
        subtotal_itens += subtotal
        linha = f"• {qtd}x {produto['nome']}"
        if nomes_ad:
            linha += f" (+ {', '.join(nomes_ad)})"
        obs_item = str(item.get("obs", "")).strip()[:200]
        if obs_item:
            linha += f" — Obs: {obs_item}"
        linhas.append(f"{linha} = {brl(subtotal)}")

    total = subtotal_itens + taxa
    if tipo == "retirada":
        destino = "*Retirada no balcão*"
    elif bairro_nome:
        destino = f"*Entrega:* {endereco} ({bairro_nome})"
    else:
        destino = f"*Entrega:* {endereco}"
    texto = "\n".join(
        [f"*Novo pedido — {NOME_LOJA}*", ""]
        + linhas
        + ["", f"Subtotal: {brl(subtotal_itens)}"]
        + ([f"Taxa de entrega: {brl(taxa) if taxa else 'Grátis'}"] if tipo == "entrega" else [])
        + [f"*Total: {brl(total)}*", f"Pagamento: {PAGAMENTOS[pagamento]}"]
        + ([f"Observações: {obs_geral}"] if obs_geral else [])
        + ["", f"*Cliente:* {nome}", destino]
    )
    url = f"https://wa.me/{WHATSAPP_LOJA}?text={urllib.parse.quote(texto)}"
    return jsonify(
        {
            "ok": True,
            "subtotal": float(subtotal_itens),
            "taxa": float(taxa),
            "entrega_modo": entrega["modo"],
            "bairro": bairro_nome,
            "total": float(total),
            "url": url,
        }
    )


if __name__ == "__main__":
    # debug=True só para testar no seu computador. Em produção, desligue.
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "1") == "1")
