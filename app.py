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


# GET /gastos  -> busca tudo no banco e mostra numa tabela
@app.route("/gastos")
def listar_gastos():
    busca = request.args.get("busca", "")

    with conectar() as con:
        gastos = con.execute("SELECT * FROM gastos where descricao Like ? ORDER BY data DESC, id DESC",(f"%{busca}%",)).fetchall()

    total = sum(g["valor"] for g in gastos)

    maior_gasto = max(gastos, key=lambda g: g["valor"]) if gastos else None

    total_por_categoria = con.execute ('''SELECT categoria, SUM(valor) As total FROM gastos GROUP BY categoria''').fetchall()

    return render_template("gastos.html", gastos=gastos, total=total, busca=busca, maior_gasto=maior_gasto, total_por_categoria=total_por_categoria)

@app.route("/gastos/<int:id>/excluir", methods=["POST"])
def excluir_gasto(id):
    conexao = sqlite3.connect(BANCO)
    cursor = conexao.cursor()

    cursor.execute("DELETE FROM gastos WHERE id = ?", (id,))

    conexao.commit()
    conexao.close()

    flash("Gasto excluído com sucesso!")

    return redirect(url_for("listar_gastos"))

criar_tabela()

if __name__ == "__main__":
    app.run(debug=True)
