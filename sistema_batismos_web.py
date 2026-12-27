# Sistema de Batismos - versao web para celular na rede da igreja
# Rode no computador da secretaria; o secretario acessa pelo celular
# no mesmo Wi-Fi, pelo endereco mostrado ao abrir, e pode adicionar
# o icone a tela inicial (aplicativo instalavel / PWA).
import json
import os
import socket
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import sistema_batismos as base

PORTA = 8765

MANIFEST = {
    "name": "Sistema de Batismos",
    "short_name": "Batismos",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#10182e",
    "theme_color": "#10182e",
    "icons": [],
}

# Campos do formulario, na ordem em que aparecem na tela do celular.
CAMPOS = [
    ("Nome do batizado*", "nome_batizado"), ("Sexo (M/F)", "sexo"),
    ("Data de nascimento", "data_nascimento"),
    ("Cidade de nascimento", "cidade_nascimento"), ("UF nascimento", "uf_nascimento"),
    ("Nome do pai", "nome_pai"), ("Nome da mãe", "nome_mae"),
    ("Nome do padrinho", "nome_padrinho"), ("Nome da madrinha", "nome_madrinha"),
    ("Testemunha (se houver)", "nome_testemunha"),
    ("Endereço da família", "endereco"), ("Bairro", "bairro"),
    ("Cidade", "cidade"), ("UF", "uf"), ("CEP", "cep"),
    ("Telefone", "telefone"), ("E-mail", "email"),
    ("Data do batismo", "data_batismo"), ("Hora", "hora_batismo"),
    ("Igreja/comunidade", "igreja"), ("Cidade do batismo", "cidade_batismo"),
    ("UF do batismo", "uf_batismo"), ("Ministro (padre/diácono)", "ministro"),
    ("Livro", "livro"), ("Folha/página", "folha"),
    ("Número do registro", "numero_registro"),
    ("Data da inscrição", "data_inscricao"),
    ("Preparação feita? (Sim/Não)", "preparacao_feita"),
    ("Data da preparação", "data_preparacao"),
    ("Documentos entregues", "documentos_entregues"),
    ("Observações", "observacoes"), ("Averbações", "averbacoes"),
]

CSS = """
body{font-family:Arial,sans-serif;background:#10182e;color:#fff;margin:0;padding:18px}
h1{font-size:30px;text-align:center;color:#f5d77b}
nav{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin:14px 0}
nav a{background:#f5d77b;color:#10182e;padding:14px 18px;border-radius:12px;
text-decoration:none;font-weight:bold;font-size:18px}
label{display:block;font-size:18px;margin:14px 0 5px}
input{width:100%;box-sizing:border-box;font-size:19px;padding:13px;border-radius:10px;border:0}
button{width:100%;font-size:21px;padding:16px;margin-top:20px;border:0;border-radius:12px;
background:#27ae60;color:#fff;font-weight:bold}
.card{background:#1b2748;border-radius:14px;padding:16px;margin:12px 0;font-size:18px}
.card a{color:#f5d77b;font-weight:bold}
"""


# Monta a pagina com cabecalho, menu e letras grandes, pensada para
# o secretario usar no celular sem esforco.
def pagina(titulo, corpo):
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="manifest" href="/manifest.json"><title>{titulo}</title>
<style>{CSS}</style></head><body>
<h1>⛪ Sistema de Batismos</h1>
<nav><a href="/">Novo batismo</a><a href="/pesquisar">Pesquisar</a>
<a href="/relatorio">Relatório por data</a><a href="/backup">Backup</a></nav>{corpo}</body></html>"""


# Formulario de novo batismo: batizado, pais, padrinhos, celebracao,
# livro e folha/pagina.
def form_cadastro(msg=""):
    campos = ""
    for rotulo, chave in CAMPOS:
        tipo = "date" if chave.startswith("data_") else "text"
        campos += f'<label>{rotulo}</label><input name="{chave}" type="{tipo}">'
    return pagina("Novo batismo", f"<p>{msg}</p><form method='post' action='/salvar'>"
                                   f"{campos}<button>Salvar batismo</button></form>")


# Separa o arquivo .db enviado no formulario de restaurar e confere
# se a caixinha de confirmacao foi marcada.
def extrair_upload(corpo, tipo_conteudo):
    limite = None
    for parte in tipo_conteudo.split(";"):
        parte = parte.strip()
        if parte.startswith("boundary="):
            limite = parte[len("boundary="):].strip('"').encode()
    if not limite:
        raise ValueError("Envio inválido. Tente de novo.")
    arquivo = None
    confirmo = False
    for pedaco in corpo.split(b"--" + limite):
        if b'name="confirmo"' in pedaco and b"\r\n\r\nsim" in pedaco:
            confirmo = True
        if b'name="arquivo_backup"' in pedaco:
            cabecalho, _, conteudo = pedaco.partition(b"\r\n\r\n")
            if b"filename=" in cabecalho and conteudo:
                arquivo = conteudo[:-2] if conteudo.endswith(b"\r\n") else conteudo
    if not confirmo:
        raise ValueError("Marque a caixinha de confirmação para restaurar.")
    if not arquivo:
        raise ValueError("Escolha o arquivo de backup (.db).")
    return arquivo


# Recebe os pedidos do celular/computador e responde cada tela:
# cadastro, pesquisa, certidao e backup.
class Manipulador(BaseHTTPRequestHandler):
    def enviar(self, conteudo, tipo="text/html; charset=utf-8"):
        dados = conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        rota = urlparse(self.path)
        q = parse_qs(rota.query)
        if rota.path == "/manifest.json":
            self.enviar(json.dumps(MANIFEST), "application/json")
        elif rota.path == "/pesquisar":
            termo = q.get("termo", [""])[0]
            cards = ""
            if termo:
                for r in base.pesquisar(termo):
                    # Nascimento e pais diferenciam pessoas com o mesmo nome.
                    cards += (f"<div class='card'><b>{escape(r['nome_completo'])}</b><br>"
                              f"Nascimento: {base.data_br(r['data_nascimento'])}<br>"
                              f"Pai: {escape(r['nome_pai'] or '—')}<br>"
                              f"Mãe: {escape(r['nome_mae'] or '—')}<br>"
                              f"Batismo: {base.data_br(r['data_batismo'])} · {escape(r['igreja'] or '')}<br>"
                              f"Livro {escape(r['livro'] or '')}, folha/página {escape(r['folha'] or '')}, "
                              f"registro {escape(r['numero_registro'] or '')}<br>"
                              f"<a href='/certidao?id={r['id_batismo']}'>Gerar certidão</a></div>")
                if not cards:
                    cards = "<p>Nenhum batismo encontrado.</p>"
            self.enviar(pagina("Pesquisar",
                f"<form><label>Nome do batizado</label>"
                f"<input name='termo' value='{escape(termo, quote=True)}'><button>Pesquisar</button></form>{cards}"))
        elif rota.path == "/relatorio":
            data = q.get("data", [""])[0]
            cards = ""
            if data:
                registros = base.relatorio_por_data(data)
                cards += f"<p>{len(registros)} batismo(s) em {base.data_br(data)}</p>"
                for r in registros:
                    cards += (f"<div class='card'><b>{escape(r['nome_completo'])}</b><br>"
                              f"Pai: {escape(r['nome_pai'] or '—')}<br>"
                              f"Mãe: {escape(r['nome_mae'] or '—')}<br>"
                              f"Padrinho: {escape(r['nome_padrinho'] or '—')}<br>"
                              f"Madrinha: {escape(r['nome_madrinha'] or '—')}<br>"
                              f"Livro {escape(r['livro'] or '')}, folha/página {escape(r['folha'] or '')}, "
                              f"registro {escape(r['numero_registro'] or '')}</div>")
                if not registros:
                    cards += "<p>Nenhum batismo nessa data.</p>"
            self.enviar(pagina("Relatório por data",
                f"<form><label>Data do batismo</label>"
                f"<input name='data' type='date' value='{escape(data, quote=True)}'>"
                f"<button>Gerar relatório</button></form>{cards}"))
        elif rota.path == "/certidao":
            cfg = base.carregar_config()
            caminho = base.gerar_certidao_html(int(q["id"][0]), cfg)
            with open(caminho, encoding="utf-8") as f:
                self.enviar(f.read())
        elif rota.path == "/backup":
            cfg = base.carregar_config()
            self.enviar(pagina("Backup",
                f"<form method='post' action='/backup'>"
                f"<label>Nome da paróquia</label><input name='paroquia' value='{cfg.get('paroquia','')}'>"
                f"<label>Cidade da paróquia</label><input name='cidade_paroquia' value='{cfg.get('cidade_paroquia','')}'>"
                f"<label>Pasta de backup na rede (caminho no computador)</label>"
                f"<input name='pasta_backup' value='{cfg.get('pasta_backup','')}'>"
                f"<button>Salvar e fazer backup agora</button></form>"
                f"<form method='post' action='/restaurar' enctype='multipart/form-data'>"
                f"<label>Restaurar backup (arquivo .db)</label>"
                f"<input type='file' name='arquivo_backup' accept='.db' required>"
                f"<label><input type='checkbox' name='confirmo' value='sim' required "
                f"style='width:auto'> Entendo que os dados atuais serão substituídos "
                f"pelos dados desse backup</label>"
                f"<button>Restaurar backup</button></form>"))
        else:
            self.enviar(form_cadastro())

    def do_POST(self):
        tamanho = int(self.headers.get("Content-Length", 0))
        if tamanho > 100 * 1024 * 1024:
            self.enviar(pagina("Backup", "<p>Arquivo grande demais.</p>"))
            return
        corpo = self.rfile.read(tamanho)
        if self.path == "/restaurar":
            temporario = os.path.join(base.PASTA_APP, "backup-enviado.db")
            try:
                conteudo = extrair_upload(
                    corpo, self.headers.get("Content-Type", ""))
                with open(temporario, "wb") as f:
                    f.write(conteudo)
                copia = base.restaurar_backup(temporario)
                msg = ("✅ Backup restaurado! Os dados dele já estão valendo. "
                       f"Cópia do banco anterior guardada em: {copia}")
            except Exception as e:
                msg = f"Não deu para restaurar: {e}"
            finally:
                if os.path.exists(temporario):
                    os.remove(temporario)
            self.enviar(pagina("Backup", f"<p>{escape(msg)}</p>"))
            return
        dados = {k: v[0].strip() for k, v in
                 parse_qs(corpo.decode("utf-8")).items()}
        if self.path == "/salvar":
            if not dados.get("nome_batizado"):
                self.enviar(form_cadastro("Informe o nome do batizado."))
                return
            base.salvar_batismo(dados)
            self.enviar(form_cadastro("✅ Batismo salvo com sucesso!"))
        elif self.path == "/backup":
            cfg = {"paroquia": dados.get("paroquia", ""),
                   "cidade_paroquia": dados.get("cidade_paroquia", ""),
                   "pasta_backup": dados.get("pasta_backup", "")}
            base.salvar_config(cfg)
            try:
                destino = base.fazer_backup(cfg["pasta_backup"])
                msg = f"✅ Backup salvo em: {destino}"
            except Exception as e:
                msg = f"Não deu para fazer backup: {e}"
            self.enviar(pagina("Backup", f"<p>{msg}</p>"))

    def log_message(self, *args):
        pass


# Descobre o endereco do computador na rede local, para mostrar o
# endereco que o secretario digita no celular.
def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    con = base.conectar(); base.criar_tabelas(con); con.close()
    print("Sistema de Batismos no ar!")
    print(f"No computador: http://127.0.0.1:{PORTA}")
    print(f"No celular (mesmo Wi-Fi): http://{ip_local()}:{PORTA}")
    print("Para fechar, aperte Ctrl+C.")
    ThreadingHTTPServer(("0.0.0.0", PORTA), Manipulador).serve_forever()
