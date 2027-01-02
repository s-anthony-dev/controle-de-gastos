import sqlite3
from datetime import date

from flask import Flask, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "troque-esta-chave"  # o flash() guarda a mensagem num cookie assinado com esta chave

BANCO = "gastos.db"
CATEGORIAS = ["Alimentação", "Transporte", "Lazer", "Estudos", "Saúde", "Outros"]


def conectar():
    con = sqlite3.connect(BANCO)
    con.row_factory = sqlite3.Row  # deixa usar gasto["valor"] em vez de gasto[3]
    return con


def criar_tabela():
    with conectar() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS gastos (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                descricao TEXT    NOT NULL,
                categoria TEXT    NOT NULL,
                valor     REAL    NOT NULL,
                data      TEXT    NOT NULL
            )
        """)
        con.execute("""
    CREATE TABLE IF NOT EXISTS configuracoes (
        id INTEGER PRIMARY KEY,
        limite_mensal REAL NOT NULL DEFAULT 0
            )
        """)

        con.execute("""
    INSERT OR IGNORE INTO configuracoes (id, limite_mensal)
    VALUES (1, 0)
    """)

# GET /  -> mostra o formulário para cadastrar um gasto
@app.route("/")
def inicio():
    return render_template("index.html", categorias=CATEGORIAS, hoje=date.today().isoformat())


# POST /gastos  -> recebe o formulário, valida e salva no banco
@app.route("/gastos", methods=["POST"])
def cadastrar_gasto():
    descricao = request.form.get("descricao", "").strip()
    categoria = request.form.get("categoria", "")
    data = request.form.get("data", "")

    try:
        valor = float(request.form.get("valor", "").replace(",", "."))
    except ValueError:
        valor = 0

    # Nunca confie no que vem do navegador: valide no servidor
    if not descricao or categoria not in CATEGORIAS or valor <= 0 or not data:
        flash("Preencha todos os campos. O valor precisa ser maior que zero.", "erro")
        return redirect(url_for("inicio"))

    with conectar() as con:
        con.execute(
            "INSERT INTO gastos (descricao, categoria, valor, data) VALUES (?, ?, ?, ?)",
            (descricao, categoria, valor, data),
        )

    flash(f"Gasto '{descricao}' cadastrado!", "sucesso")
    return redirect(url_for("listar_gastos"))

#--------------------------
# GET /gastos  -> busca tudo no banco e mostra numa tabela
@app.route("/gastos")

def listar_gastos():
    busca = request.args.get("busca", "")
    categoria = request.args.get("categoria", "")

    sql = """
        SELECT * FROM gastos
        WHERE descricao LIKE ?
    """

    parametros = [f"%{busca}%"]

    if categoria:
        sql += " AND categoria = ?"
        parametros.append(categoria)

    sql += " ORDER BY data DESC, id DESC"

    with conectar() as con:

        gastos = con.execute(sql, parametros).fetchall()

        configuracao = con.execute("""
            SELECT limite_mensal
            FROM configuracoes
            WHERE id = 1
        """).fetchone()

        total_mes = con.execute("""
            SELECT COALESCE(SUM(valor), 0)
            FROM gastos
            WHERE strftime('%Y-%m', data) =
                  strftime('%Y-%m', 'now', 'localtime')
        """).fetchone()[0]

        total_por_categoria = con.execute("""
            SELECT categoria, SUM(valor) AS total
            FROM gastos
            GROUP BY categoria
        """).fetchall()

    total = sum(g["valor"] for g in gastos)

    maior_gasto = max(
        gastos, key=lambda g: g["valor"]
    ) if gastos else None

    return render_template(
        "gastos.html",
        gastos=gastos,
        total=total,
        busca=busca,
        maior_gasto=maior_gasto,
        categorias=CATEGORIAS,
        categoria=categoria,
        total_por_categoria=total_por_categoria,
        limite_mensal=configuracao["limite_mensal"] if configuracao else 0,
        total_mes=total_mes
    )

#---------------------------
@app.route("/gastos/<int:id>/excluir", methods=["POST"])
def excluir_gasto(id):
    conexao = sqlite3.connect(BANCO)
    cursor = conexao.cursor()

    cursor.execute("DELETE FROM gastos WHERE id = ?", (id,))

    conexao.commit()
    conexao.close()

    flash("Gasto excluído com sucesso!")

    return redirect(url_for("listar_gastos"))


#rota para edição do limite de gastos
@app.route("/limite", methods=["POST"])
def atualizar_limite():
    limite = request.form.get("limite_mensal")

    try:
        limite = float(limite.replace(",", "."))
    except (ValueError, AttributeError):
        flash("Informe um limite válido.", "erro")
        return redirect(url_for("listar_gastos"))

    if limite < 0:
        flash("O limite não pode ser negativo.", "erro")
        return redirect(url_for("listar_gastos"))

    with conectar() as con:
        con.execute("""
            UPDATE configuracoes
            SET limite_mensal = ?
            WHERE id = 1
        """, (limite,))

    flash("Limite atualizado com sucesso!", "sucesso")

    return redirect(url_for("listar_gastos"))

#Rotas destinadas para update
        
#get que acessa os dados do gasto e mostra na tela de edição
@app.route("/gastos/<int:id>/editar", methods=["GET"])
def editar_gasto(id):
    
    with conectar() as con:
        gasto = con.execute("""
                SELECT * FROM gastos
                WHERE id = ?
            """, (id,)).fetchone()
    
        if gasto is None:
            flash("Gasto não encontrado.", "erro")
            return redirect(url_for("listar_gastos"))
    
        return render_template("editar_gasto.html", gasto=gasto)
#post que recebe os dados editados e atualiza no banco
@app.route("/gastos/<int:id>/editar", methods=["POST"])
def salvar_edicao(id):

    descricao = request.form["descricao"]
    categoria = request.form["categoria"]
    valor = float(request.form["valor"])
    data = request.form["data"]

    with conectar() as con:
        con.execute("""
            UPDATE gastos
            SET descricao = ?,
                categoria = ?,
                valor = ?,
                data = ?
            WHERE id = ?
        """, (descricao, categoria, valor, data, id))

    flash("Gasto atualizado com sucesso!", "sucesso")

    return redirect(url_for("listar_gastos"))

criar_tabela()

if __name__ == "__main__":
    app.run(debug=True)
