# Sistema de Batismos - Paroquia
# Aplicativo de secretaria: cadastro de batismos, pesquisa, certidao para
# impressao e backup facil (inclusive em pasta de rede).
# Banco SQLite embutido: nao precisa instalar servidor.
import json
import os
import shutil
import sqlite3
import sys
import webbrowser
from datetime import datetime
from html import escape

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

PASTA_APP = os.path.dirname(os.path.abspath(sys.argv[0]))
ARQ_BANCO = os.path.join(PASTA_APP, "batismos.db")
ARQ_CONFIG = os.path.join(PASTA_APP, "config.json")

PAPEIS = ["pai", "mae", "padrinho", "madrinha", "testemunha"]


# Abre a conexao com o banco SQLite e devolve linhas como dicionario,
# para ler cada coluna pelo nome (ex.: linha['nome_completo']).
def conectar():
    con = sqlite3.connect(ARQ_BANCO)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


# Cria as tabelas se ainda nao existirem. Uma tabela de pessoas serve
# para batizado, pais, padrinhos e, no futuro, crisma e casamento.
def criar_tabelas(con):
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS pessoas (
            id_pessoa INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_completo TEXT NOT NULL,
            sexo TEXT,
            data_nascimento TEXT,
            cidade_nascimento TEXT,
            uf_nascimento TEXT,
            cpf TEXT,
            endereco TEXT,
            bairro TEXT,
            cidade TEXT,
            uf TEXT,
            cep TEXT,
            telefone TEXT,
            email TEXT,
            estado_civil TEXT,
            observacoes TEXT
        );
        CREATE TABLE IF NOT EXISTS batismos (
            id_batismo INTEGER PRIMARY KEY AUTOINCREMENT,
            id_batizado INTEGER NOT NULL REFERENCES pessoas(id_pessoa),
            data_batismo TEXT,
            hora_batismo TEXT,
            igreja TEXT,
            cidade_batismo TEXT,
            uf_batismo TEXT,
            ministro TEXT,
            livro TEXT,
            folha TEXT,
            numero_registro TEXT,
            data_inscricao TEXT,
            preparacao_feita TEXT,
            data_preparacao TEXT,
            documentos_entregues TEXT,
            observacoes TEXT,
            averbacoes TEXT,
            criado_em TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS batismo_pessoas (
            id_batismo INTEGER NOT NULL REFERENCES batismos(id_batismo),
            id_pessoa INTEGER NOT NULL REFERENCES pessoas(id_pessoa),
            papel TEXT NOT NULL,
            PRIMARY KEY (id_batismo, id_pessoa, papel)
        );
        -- Tabelas futuras (crisma e casamento) usam a mesma tabela pessoas.
        CREATE TABLE IF NOT EXISTS crismas (
            id_crisma INTEGER PRIMARY KEY AUTOINCREMENT,
            id_crismado INTEGER NOT NULL REFERENCES pessoas(id_pessoa),
            data_crisma TEXT, igreja TEXT, cidade TEXT, uf TEXT,
            ministro TEXT, livro TEXT, folha TEXT, numero_registro TEXT,
            observacoes TEXT
        );
        CREATE TABLE IF NOT EXISTS casamentos (
            id_casamento INTEGER PRIMARY KEY AUTOINCREMENT,
            id_noivo INTEGER REFERENCES pessoas(id_pessoa),
            id_noiva INTEGER REFERENCES pessoas(id_pessoa),
            data_casamento TEXT, igreja TEXT, cidade TEXT, uf TEXT,
            assistente TEXT, livro TEXT, folha TEXT, numero_registro TEXT,
            observacoes TEXT
        );
        """
    )
    con.commit()


# Le as configuracoes salvas (paroquia e pasta de backup).
def carregar_config():
    if os.path.exists(ARQ_CONFIG):
        try:
            with open(ARQ_CONFIG, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"pasta_backup": "", "paroquia": "", "cidade_paroquia": ""}


# Salva as configuracoes em config.json, ao lado do programa.
def salvar_config(cfg):
    with open(ARQ_CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# Copia o banco inteiro para a pasta escolhida (rede ou pendrive),
# com data e hora no nome, usando o backup seguro do proprio SQLite.
def fazer_backup(pasta_destino):
    """Copia o banco para a pasta escolhida (rede, pendrive etc.)."""
    if not pasta_destino:
        raise ValueError("Escolha primeiro a pasta de backup.")
    os.makedirs(pasta_destino, exist_ok=True)
    carimbo = datetime.now().strftime("%Y-%m-%d_%H-%M")
    destino = os.path.join(pasta_destino, f"batismos-backup-{carimbo}.db")
    con = conectar()
    try:
        copia = sqlite3.connect(destino)
        with copia:
            con.backup(copia)
        copia.close()
    finally:
        con.close()
    return destino


# Restaura um backup escolhido pelo secretario, sem mexer em arquivos
# na mao. Antes confere se o arquivo e um banco valido deste sistema
# e guarda uma copia do banco atual, para poder voltar atras.
def restaurar_backup(caminho_origem):
    if not caminho_origem or not os.path.isfile(caminho_origem):
        raise ValueError("Escolha o arquivo de backup (.db).")
    origem = sqlite3.connect(f"file:{caminho_origem}?mode=ro", uri=True)
    try:
        try:
            integro = origem.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.DatabaseError:
            raise ValueError("Esse arquivo não é um backup do Sistema de Batismos.")
        if integro != "ok":
            raise ValueError("Esse arquivo de backup está danificado.")
        tabelas = {r[0] for r in origem.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"pessoas", "batismos", "batismo_pessoas"} <= tabelas:
            raise ValueError("Esse arquivo não é um backup do Sistema de Batismos.")
        temporario = ARQ_BANCO + ".restaurando"
        if os.path.exists(temporario):
            os.remove(temporario)
        destino = sqlite3.connect(temporario)
        try:
            with destino:
                origem.backup(destino)
        finally:
            destino.close()
    finally:
        origem.close()
    copia_seguranca = ""
    if os.path.exists(ARQ_BANCO):
        carimbo = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        copia_seguranca = os.path.join(
            PASTA_APP, f"batismos-antes-de-restaurar-{carimbo}.db")
        shutil.copy2(ARQ_BANCO, copia_seguranca)
    os.replace(temporario, ARQ_BANCO)
    return copia_seguranca


# Procura a pessoa pelo nome; se nao existir, cadastra. Assim, pai,
# mae e padrinhos nao sao duplicados a cada batismo.
def buscar_ou_criar_pessoa(con, nome, **dados):
    nome = (nome or "").strip()
    if not nome:
        return None
    row = con.execute(
        "SELECT id_pessoa FROM pessoas WHERE lower(nome_completo)=lower(?)", (nome,)
    ).fetchone()
    if row:
        return row["id_pessoa"]
    colunas = ["nome_completo"] + [k for k, v in dados.items() if v]
    valores = [nome] + [v for v in dados.values() if v]
    cur = con.execute(
        f"INSERT INTO pessoas ({','.join(colunas)}) VALUES ({','.join('?'*len(valores))})",
        valores,
    )
    return cur.lastrowid


# Cria uma pessoa nova, sem reaproveitar homonimo. Usado para o
# batizado: duas criancas com o mesmo nome sao pessoas diferentes,
# cada uma com seu nascimento e seus pais.
def criar_pessoa(con, nome, **dados):
    colunas = ["nome_completo"] + [k for k, v in dados.items() if v]
    valores = [nome.strip()] + [v for v in dados.values() if v]
    cur = con.execute(
        f"INSERT INTO pessoas ({','.join(colunas)}) VALUES ({','.join('?'*len(valores))})",
        valores,
    )
    return cur.lastrowid


# Salva o batismo: primeiro o batizado, depois a celebracao com livro
# e folha/pagina, e por fim pai, mae, padrinhos e testemunha ligados
# ao batismo pelo papel de cada um.
def salvar_batismo(d):
    con = conectar()
    try:
        id_batizado = criar_pessoa(
            con, d["nome_batizado"], sexo=d.get("sexo"),
            data_nascimento=d.get("data_nascimento"),
            cidade_nascimento=d.get("cidade_nascimento"),
            uf_nascimento=d.get("uf_nascimento"),
            endereco=d.get("endereco"), bairro=d.get("bairro"),
            cidade=d.get("cidade"), uf=d.get("uf"), cep=d.get("cep"),
            telefone=d.get("telefone"), email=d.get("email"),
        )
        cur = con.execute(
            """INSERT INTO batismos
               (id_batizado, data_batismo, hora_batismo, igreja, cidade_batismo,
                uf_batismo, ministro, livro, folha, numero_registro,
                data_inscricao, preparacao_feita, data_preparacao,
                documentos_entregues, observacoes, averbacoes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (id_batizado, d.get("data_batismo"), d.get("hora_batismo"),
             d.get("igreja"), d.get("cidade_batismo"), d.get("uf_batismo"),
             d.get("ministro"), d.get("livro"), d.get("folha"),
             d.get("numero_registro"), d.get("data_inscricao"),
             d.get("preparacao_feita"), d.get("data_preparacao"),
             d.get("documentos_entregues"), d.get("observacoes"),
             d.get("averbacoes")),
        )
        id_batismo = cur.lastrowid
        for papel in PAPEIS:
            nome = d.get("nome_" + papel)
            if nome and nome.strip():
                id_p = buscar_ou_criar_pessoa(con, nome)
                con.execute(
                    "INSERT OR IGNORE INTO batismo_pessoas VALUES (?,?,?)",
                    (id_batismo, id_p, papel),
                )
        con.commit()
        return id_batismo
    finally:
        con.close()


# Pesquisa batismos pelo nome do batizado. Homonimos aparecem todos,
# diferenciados por nascimento, pai, mae, data, igreja, livro e folha.
def pesquisar(termo):
    con = conectar()
    try:
        return con.execute(
            """SELECT b.id_batismo, p.nome_completo, p.data_nascimento,
                      b.data_batismo, b.igreja, b.livro, b.folha,
                      b.numero_registro,
                      (SELECT group_concat(pp.nome_completo, ', ')
                       FROM batismo_pessoas bp
                       JOIN pessoas pp ON pp.id_pessoa=bp.id_pessoa
                       WHERE bp.id_batismo=b.id_batismo AND bp.papel='pai')
                          AS nome_pai,
                      (SELECT group_concat(pp.nome_completo, ', ')
                       FROM batismo_pessoas bp
                       JOIN pessoas pp ON pp.id_pessoa=bp.id_pessoa
                       WHERE bp.id_batismo=b.id_batismo AND bp.papel='mae')
                          AS nome_mae
               FROM batismos b JOIN pessoas p ON p.id_pessoa=b.id_batizado
               WHERE lower(p.nome_completo) LIKE lower(?)
               ORDER BY b.data_batismo DESC, p.nome_completo""",
            (f"%{termo}%",),
        ).fetchall()
    finally:
        con.close()


# Relatorio por data: lista todos os batismos de um dia, com batizado,
# pai, mae, padrinho, madrinha, livro e folha/pagina.
def relatorio_por_data(data):
    con = conectar()
    try:
        return con.execute(
            """SELECT b.id_batismo, p.nome_completo, b.data_batismo,
                      b.igreja, b.livro, b.folha, b.numero_registro,
                      (SELECT group_concat(pp.nome_completo, ', ')
                       FROM batismo_pessoas bp
                       JOIN pessoas pp ON pp.id_pessoa=bp.id_pessoa
                       WHERE bp.id_batismo=b.id_batismo AND bp.papel='pai')
                          AS nome_pai,
                      (SELECT group_concat(pp.nome_completo, ', ')
                       FROM batismo_pessoas bp
                       JOIN pessoas pp ON pp.id_pessoa=bp.id_pessoa
                       WHERE bp.id_batismo=b.id_batismo AND bp.papel='mae')
                          AS nome_mae,
                      (SELECT group_concat(pp.nome_completo, ', ')
                       FROM batismo_pessoas bp
                       JOIN pessoas pp ON pp.id_pessoa=bp.id_pessoa
                       WHERE bp.id_batismo=b.id_batismo AND bp.papel='padrinho')
                          AS nome_padrinho,
                      (SELECT group_concat(pp.nome_completo, ', ')
                       FROM batismo_pessoas bp
                       JOIN pessoas pp ON pp.id_pessoa=bp.id_pessoa
                       WHERE bp.id_batismo=b.id_batismo AND bp.papel='madrinha')
                          AS nome_madrinha
               FROM batismos b JOIN pessoas p ON p.id_pessoa=b.id_batizado
               WHERE b.data_batismo=?
               ORDER BY p.nome_completo""",
            (data,),
        ).fetchall()
    finally:
        con.close()


# Busca tudo que a certidao precisa: batizado, celebracao, livro,
# folha, pais e padrinhos.
def dados_certidao(id_batismo):
    con = conectar()
    try:
        b = con.execute(
            """SELECT b.*, p.nome_completo, p.data_nascimento,
                      p.cidade_nascimento, p.uf_nascimento
               FROM batismos b JOIN pessoas p ON p.id_pessoa=b.id_batizado
               WHERE b.id_batismo=?""", (id_batismo,),
        ).fetchone()
        pessoas = {}
        for r in con.execute(
            """SELECT bp.papel, p.nome_completo FROM batismo_pessoas bp
               JOIN pessoas p ON p.id_pessoa=bp.id_pessoa
               WHERE bp.id_batismo=?""", (id_batismo,)
        ):
            pessoas.setdefault(r["papel"], []).append(r["nome_completo"])
        return b, pessoas
    finally:
        con.close()


def data_br(iso):
    if not iso:
        return ""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso


# Monta a certidao em pagina pronta para imprimir, com assinatura do
# paroco e carimbo. O navegador imprime ou salva em PDF.
def gerar_certidao_html(id_batismo, cfg):
    b, pessoas = dados_certidao(id_batismo)
    def nomes(papel):
        return escape(", ".join(pessoas.get(papel, []))) or "—"
    paroquia = escape(cfg.get("paroquia") or "Paróquia")
    cidade_par = escape(cfg.get("cidade_paroquia") or "")
    html = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Certidão de Batismo</title>
<style>
 body{{font-family:Georgia,serif;margin:40px;color:#222}}
 h1{{text-align:center;font-size:26px}} h2{{text-align:center;font-size:18px;font-weight:normal}}
 .caixa{{border:2px solid #8a6d2f;padding:32px}}
 p{{font-size:17px;line-height:1.7;text-align:justify}}
 .assinatura{{margin-top:70px;display:flex;justify-content:space-between}}
 .linha{{border-top:1px solid #222;width:280px;text-align:center;padding-top:6px}}
 @media print{{button{{display:none}}}}
</style></head><body>
<button onclick="window.print()" style="font-size:18px;padding:10px 22px">Imprimir</button>
<div class="caixa">
<h1>{paroquia}</h1><h2>Certidão de Batismo</h2>
<p>Certificamos que, no Livro de Batismos <b>{escape(b['livro'] or '')}</b>,
folha/página <b>{escape(b['folha'] or '')}</b>, registro nº
<b>{escape(b['numero_registro'] or '')}</b>, consta o batismo de
<b>{escape(b['nome_completo'])}</b>, nascido(a) em
{data_br(b['data_nascimento'])} em
{escape(b['cidade_nascimento'] or '')}/{escape(b['uf_nascimento'] or '')},
filho(a) de {nomes('pai')} e de {nomes('mae')}, batizado(a) em
{data_br(b['data_batismo'])} na igreja {escape(b['igreja'] or '')},
{escape(b['cidade_batismo'] or '')}/{escape(b['uf_batismo'] or '')},
pelo ministro {escape(b['ministro'] or '')}.
Foram padrinhos: {nomes('padrinho')} e {nomes('madrinha')}.</p>
<p>{cidade_par}, {datetime.now().strftime('%d/%m/%Y')}.</p>
<div class="assinatura"><div class="linha">Pároco</div>
<div class="linha">Carimbo da paróquia</div></div>
</div></body></html>"""
    caminho = os.path.join(PASTA_APP, f"certidao-{id_batismo}.html")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(html)
    return caminho


# Janela do aplicativo no computador, com tres abas: cadastro,
# pesquisa/certidao e backup/paróquia.
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema de Batismos")
        self.geometry("980x720")
        self.cfg = carregar_config()
        con = conectar(); criar_tabelas(con); con.close()
        self.campos = {}
        abas = ttk.Notebook(self); abas.pack(fill="both", expand=True)
        self.aba_cadastro(abas)
        self.aba_pesquisa(abas)
        self.aba_backup(abas)
        self.protocol("WM_DELETE_WINDOW", self.fechar)

    def campo(self, pai, rotulo, chave, linha, largura=42):
        ttk.Label(pai, text=rotulo, font=("Arial", 12)).grid(
            row=linha, column=0, sticky="e", padx=8, pady=4)
        e = ttk.Entry(pai, width=largura, font=("Arial", 12))
        e.grid(row=linha, column=1, sticky="w", pady=4)
        self.campos[chave] = e
        return e

    def aba_cadastro(self, abas):
        aba = ttk.Frame(abas); abas.add(aba, text="Novo batismo")
        tela = tk.Canvas(aba); barra = ttk.Scrollbar(aba, orient="vertical", command=tela.yview)
        quadro = ttk.Frame(tela)
        quadro.bind("<Configure>", lambda e: tela.configure(scrollregion=tela.bbox("all")))
        tela.create_window((0, 0), window=quadro, anchor="nw")
        tela.configure(yscrollcommand=barra.set)
        tela.pack(side="left", fill="both", expand=True); barra.pack(side="right", fill="y")
        itens = [
            ("Nome do batizado*", "nome_batizado"), ("Sexo (M/F)", "sexo"),
            ("Data de nascimento (AAAA-MM-DD)", "data_nascimento"),
            ("Cidade de nascimento", "cidade_nascimento"), ("UF nascimento", "uf_nascimento"),
            ("Nome do pai", "nome_pai"), ("Nome da mãe", "nome_mae"),
            ("Nome do padrinho", "nome_padrinho"), ("Nome da madrinha", "nome_madrinha"),
            ("Testemunha (se houver)", "nome_testemunha"),
            ("Endereço da família", "endereco"), ("Bairro", "bairro"),
            ("Cidade", "cidade"), ("UF", "uf"), ("CEP", "cep"),
            ("Telefone", "telefone"), ("E-mail", "email"),
            ("Data do batismo (AAAA-MM-DD)", "data_batismo"), ("Hora", "hora_batismo"),
            ("Igreja/comunidade", "igreja"), ("Cidade do batismo", "cidade_batismo"),
            ("UF do batismo", "uf_batismo"), ("Ministro (padre/diácono)", "ministro"),
            ("Livro", "livro"), ("Folha/página", "folha"),
            ("Número do registro", "numero_registro"),
            ("Data da inscrição (AAAA-MM-DD)", "data_inscricao"),
            ("Preparação feita? (Sim/Não)", "preparacao_feita"),
            ("Data da preparação (AAAA-MM-DD)", "data_preparacao"),
            ("Documentos entregues", "documentos_entregues"),
            ("Observações", "observacoes"), ("Averbações", "averbacoes"),
        ]
        for i, (rotulo, chave) in enumerate(itens):
            self.campo(quadro, rotulo, chave, i)
        ttk.Button(quadro, text="Salvar batismo", command=self.salvar).grid(
            row=len(itens), column=1, sticky="w", pady=14)

    def salvar(self):
        d = {k: e.get().strip() for k, e in self.campos.items()}
        if not d["nome_batizado"]:
            messagebox.showwarning("Falta o nome", "Informe o nome do batizado.")
            return
        id_b = salvar_batismo(d)
        messagebox.showinfo("Salvo", f"Batismo salvo com sucesso (registro interno {id_b}).")
        for e in self.campos.values():
            e.delete(0, "end")

    def aba_pesquisa(self, abas):
        aba = ttk.Frame(abas); abas.add(aba, text="Pesquisar e certidão")
        ttk.Label(aba, text="Nome do batizado:", font=("Arial", 12)).pack(anchor="w", padx=10, pady=8)
        self.termo = ttk.Entry(aba, width=50, font=("Arial", 12)); self.termo.pack(anchor="w", padx=10)
        ttk.Button(aba, text="Pesquisar", command=self.pesquisar).pack(anchor="w", padx=10, pady=8)
        colunas = ("id", "nome", "nascimento", "pai", "mae", "batismo", "igreja", "livro", "folha", "registro")
        self.tabela = ttk.Treeview(aba, columns=colunas, show="headings", height=14)
        for c, t in zip(colunas, ["ID", "Nome", "Nascimento", "Pai", "Mãe", "Batismo", "Igreja", "Livro", "Folha/página", "Registro"]):
            self.tabela.heading(c, text=t); self.tabela.column(c, width=105)
        self.tabela.pack(fill="both", expand=True, padx=10)
        ttk.Button(aba, text="Gerar certidão para imprimir",
                   command=self.certidao).pack(anchor="w", padx=10, pady=10)

    def pesquisar(self):
        for item in self.tabela.get_children():
            self.tabela.delete(item)
        for r in pesquisar(self.termo.get().strip()):
            self.tabela.insert("", "end", values=(
                r["id_batismo"], r["nome_completo"], data_br(r["data_nascimento"]),
                r["nome_pai"], r["nome_mae"],
                data_br(r["data_batismo"]), r["igreja"], r["livro"], r["folha"],
                r["numero_registro"]))

    def certidao(self):
        sel = self.tabela.selection()
        if not sel:
            messagebox.showwarning("Escolha um registro", "Pesquise e clique em um batismo primeiro.")
            return
        id_b = self.tabela.item(sel[0])["values"][0]
        caminho = gerar_certidao_html(int(id_b), self.cfg)
        webbrowser.open("file://" + caminho)

    def aba_backup(self, abas):
        aba = ttk.Frame(abas); abas.add(aba, text="Backup e paróquia")
        ttk.Label(aba, text="Nome da paróquia:", font=("Arial", 12)).grid(row=0, column=0, sticky="e", padx=8, pady=6)
        self.paroquia = ttk.Entry(aba, width=50, font=("Arial", 12))
        self.paroquia.insert(0, self.cfg.get("paroquia", "")); self.paroquia.grid(row=0, column=1)
        ttk.Label(aba, text="Cidade da paróquia:", font=("Arial", 12)).grid(row=1, column=0, sticky="e", padx=8, pady=6)
        self.cidade_par = ttk.Entry(aba, width=50, font=("Arial", 12))
        self.cidade_par.insert(0, self.cfg.get("cidade_paroquia", "")); self.cidade_par.grid(row=1, column=1)
        ttk.Label(aba, text="Pasta de backup (rede/pendrive):", font=("Arial", 12)).grid(row=2, column=0, sticky="e", padx=8, pady=6)
        self.pasta_backup = ttk.Entry(aba, width=50, font=("Arial", 12))
        self.pasta_backup.insert(0, self.cfg.get("pasta_backup", "")); self.pasta_backup.grid(row=2, column=1)
        ttk.Button(aba, text="Escolher pasta...", command=self.escolher_pasta).grid(row=2, column=2, padx=8)
        ttk.Button(aba, text="Salvar configurações", command=self.salvar_cfg).grid(row=3, column=1, sticky="w", pady=10)
        ttk.Button(aba, text="Fazer backup agora", command=self.backup_agora).grid(row=4, column=1, sticky="w", pady=6)
        ttk.Button(aba, text="Restaurar backup...", command=self.restaurar).grid(row=5, column=1, sticky="w", pady=6)
        ttk.Label(aba, text="Ao fechar o programa, o backup é feito sozinho para essa pasta.",
                  font=("Arial", 11)).grid(row=6, column=1, sticky="w", pady=6)

    def escolher_pasta(self):
        pasta = filedialog.askdirectory(title="Escolha a pasta de backup (rede ou pendrive)")
        if pasta:
            self.pasta_backup.delete(0, "end"); self.pasta_backup.insert(0, pasta)

    def salvar_cfg(self):
        self.cfg = {"paroquia": self.paroquia.get().strip(),
                    "cidade_paroquia": self.cidade_par.get().strip(),
                    "pasta_backup": self.pasta_backup.get().strip()}
        salvar_config(self.cfg)
        messagebox.showinfo("Salvo", "Configurações salvas.")

    def backup_agora(self):
        self.salvar_cfg_silencioso()
        try:
            destino = fazer_backup(self.cfg.get("pasta_backup", ""))
            messagebox.showinfo("Backup pronto", f"Cópia salva em:\n{destino}")
        except Exception as e:
            messagebox.showerror("Não deu para fazer backup", str(e))

    # Restaurar troca o banco atual pelo backup escolhido. O sistema
    # guarda antes uma copia do banco atual, para poder voltar atras.
    def restaurar(self):
        caminho = filedialog.askopenfilename(
            title="Escolha o arquivo de backup",
            filetypes=[("Backup do Sistema de Batismos", "*.db")])
        if not caminho:
            return
        if not messagebox.askyesno(
                "Restaurar backup",
                "Os dados atuais serão substituídos pelos dados desse backup.\n"
                "Uma cópia do banco atual será guardada antes.\n\nContinuar?"):
            return
        try:
            copia = restaurar_backup(caminho)
            messagebox.showinfo(
                "Backup restaurado",
                f"Pronto! Os dados do backup já estão valendo.\n"
                f"Cópia do banco anterior guardada em:\n{copia}")
        except Exception as e:
            messagebox.showerror("Não deu para restaurar", str(e))

    def salvar_cfg_silencioso(self):
        self.cfg = {"paroquia": self.paroquia.get().strip(),
                    "cidade_paroquia": self.cidade_par.get().strip(),
                    "pasta_backup": self.pasta_backup.get().strip()}
        salvar_config(self.cfg)

    def fechar(self):
        try:
            if self.cfg.get("pasta_backup"):
                fazer_backup(self.cfg["pasta_backup"])
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
