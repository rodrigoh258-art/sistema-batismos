# Sistema de Batismos

Aplicativo para a secretaria paroquial cadastrar batismos, pesquisar registros
com livro e folha/página, gerar certidão para impressão e fazer backup fácil,
inclusive em pasta de rede. Funciona no computador da secretaria e no celular
do secretário, na rede local da igreja.

Projeto de Rodrigo de Assis Horta, refeito do zero em dezembro de 2026, depois
que a primeira versão foi perdida numa formatação. Desta vez, guardado no
GitHub desde o começo.

## O que o sistema faz

- Cadastro de batismo com batizado, pai, mãe, padrinho, madrinha e testemunha.
- Dados da celebração: data, hora, igreja/comunidade, cidade, ministro.
- Registro do livro oficial: **livro, folha/página e número do registro**.
- Inscrição: data, preparação feita, documentos entregues, observações e
  averbações.
- Pesquisa por nome do batizado, mostrando todos os homônimos com data de
  nascimento, pai, mãe, data do batismo, igreja, livro e folha para diferenciar.
- Certidão de batismo pronta para imprimir, com espaço para assinatura do
  pároco e carimbo da paróquia.
- Backup com um clique para pasta escolhida (rede da igreja, pendrive etc.),
  com data e hora no nome do arquivo, e backup automático ao fechar a versão
  de janela.
- Preparado para crescer: crisma e casamento usam a mesma tabela de pessoas,
  sem recadastrar ninguém.

## Base do cadastro

Os campos seguem o que a Igreja pede no registro do batismo (Código de Direito
Canônico, cân. 877): nome do batizado, ministro, pais, padrinhos, testemunhas
se houver, lugar e dia do batismo, dia e lugar do nascimento. As fichas das
secretarias paroquiais acrescentam endereço, telefone, documentos apresentados
e preparação dos pais e padrinhos, e esses campos também estão no formulário.

Importante: o livro oficial continua sendo o livro de papel da paróquia. O
sistema ajuda a secretaria a organizar, achar rápido e imprimir certidão, sem
substituir o livro.

## Tabelas do banco de dados

Banco SQLite embutido, sem precisar instalar servidor. O arquivo do banco é
`batismos.db`, na mesma pasta do programa.

### pessoas
Uma só tabela para batizado, pais, padrinhos, testemunhas e, no futuro,
crismados, noivos e testemunhas de casamento.

`id_pessoa`, `nome_completo`, `sexo`, `data_nascimento`,
`cidade_nascimento`, `uf_nascimento`, `cpf`, `endereco`, `bairro`, `cidade`,
`uf`, `cep`, `telefone`, `email`, `estado_civil`, `observacoes`

### batismos
`id_batismo`, `id_batizado`, `data_batismo`, `hora_batismo`, `igreja`,
`cidade_batismo`, `uf_batismo`, `ministro`, `livro`, `folha`,
`numero_registro`, `data_inscricao`, `preparacao_feita`, `data_preparacao`,
`documentos_entregues`, `observacoes`, `averbacoes`, `criado_em`

### batismo_pessoas
Liga cada batismo às pessoas envolvidas, com o papel de cada uma.

`id_batismo`, `id_pessoa`, `papel` (pai, mae, padrinho, madrinha, testemunha)

### crismas e casamentos (futuro)
Tabelas já criadas no banco, ligadas à mesma tabela `pessoas`, com data,
igreja, ministro/assistente, livro, folha e número do registro.

## Como usar

### Versão celular na rede da igreja (recomendada)
1. No computador da secretaria, rode `sistema_batismos_web.py`.
2. Ele mostra dois endereços: um para o computador e outro para o celular,
   por exemplo `http://192.168.0.68:8765`.
3. No celular do secretário, conectado no mesmo Wi-Fi, abra o endereço do
   celular no navegador.
4. Salve nos favoritos para abrir rápido. Como o endereço é da rede local,
   sem HTTPS, o Chrome não oferece instalar como aplicativo; isso será
   resolvido na versão final.
5. O computador precisa estar ligado para o celular acessar. Pelos dados
   móveis não acessa, porque o celular fica fora da rede local. Para acesso
   de qualquer lugar, o caminho futuro é sistema na internet com login e
   senha, ou rede privada segura. Não abrir porta do roteador direto para a
   internet, pois são dados de crianças e famílias.

### Versão janela no computador
Rode `sistema_batismos.py`: abre o aplicativo com abas de cadastro, pesquisa
e certidão, backup e paróquia.

### Requisito do protótipo
Python 3 instalado no computador (python.org, marcando
"Add python.exe to PATH"). A versão final será um executável instalável, sem
precisar de Python, com passo a passo ilustrado para o secretário instalar no
computador da igreja.

## Backup e restauração

Na aba/página **Backup**, informe nome e cidade da paróquia e escolha a pasta
de backup, por exemplo uma pasta compartilhada na rede da igreja ou um
pendrive. O backup gera um arquivo como
`batismos-backup-2026-12-27_10-23.db`, cópia inteira do banco.

Para restaurar, use o botão **Restaurar backup** na aba/página **Backup**:
escolha o arquivo `.db`, confirme e pronto, sem mexer em arquivo na mão.
Antes de trocar, o sistema confere se o arquivo é um backup válido e guarda
uma cópia do banco atual (`batismos-antes-de-restaurar-...db`), para poder
voltar atrás se escolher o backup errado.

## Arquivos do projeto

- `sistema_batismos.py` — aplicativo de janela e núcleo do sistema
  (banco, cadastro, pesquisa, certidão e backup).
- `sistema_batismos_web.py` — versão web para celular e computador na rede
  local, com letras e botões grandes.
- `LEIA-ME-instalacao.txt` — passo a passo de instalação do protótipo.
- `batismos.db` — banco de dados (não vai para o GitHub).
- `config.json` — configurações da paróquia e da pasta de backup
  (não vai para o GitHub).

## Próximos passos

- [x] Guardar o projeto no GitHub e manter atualizado a cada melhoria.
- [x] Pesquisa mostrando também data de nascimento e nome dos pais, para
      diferenciar homônimos.
- [x] Botão de restaurar backup dentro do sistema.
- [ ] Executável instalável para Windows, sem precisar de Python.
- [ ] Passo a passo ilustrado de instalação para o secretário.
- [ ] Atalho na tela inicial do celular ou endereço seguro (HTTPS).
- [ ] Módulos de crisma e casamento.
- [ ] Login e senha, se um dia for para a internet.

Um dia de cada vez, aprendendo e construindo.
