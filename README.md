# SpeakUp 2.0.0

Canal de relatos **acadêmico e demonstrativo**, reconstruído do zero com foco em privacidade por padrão, acompanhamento por protocolo e gestão segura de acesso.

> **Atenção:** use apenas conteúdo fictício. Este repositório não é um serviço oficial de denúncias, não oferece anonimato absoluto e não está aprovado para tratar casos reais. A implantação e a revisão independente de segurança e privacidade ainda são necessárias.

## Funcionalidades

- Registro anônimo sem cadastro, inclusive quando alguém está conectado.
- Conta opcional com apelido e senha: o usuário decide explicitamente se deseja vincular determinado relato.
- Código secreto de acompanhamento, gerado pelo servidor, exibido uma única vez.
- Histórico dos relatos vinculados à conta.
- Painel administrativo restrito: listagem, filtros, paginação, detalhes e mudança de status.
- Mensagem de andamento pública separada de observações internas.
- Registro de eventos e proteção de atualizações concorrentes.
- Interface responsiva em português, sem fontes, scripts ou rastreadores de terceiros.

## Tecnologias

Python 3.12, FastAPI, Pydantic, SQLite e HTML/CSS/JavaScript. As dependências são instaladas pelo pip; não há build de frontend nem chave ou banco remoto obrigatório.

## Executar no Windows

Extraia o ZIP em uma pasta nova e abra o PowerShell dentro dela, na pasta que contém este README.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m speakup create-admin gestor
.\.venv\Scripts\python.exe -m speakup serve
```

O comando de criação do administrador solicitará uma senha sem mostrá-la no terminal. Escolha uma senha forte e exclusiva com pelo menos 12 caracteres. Não existe senha padrão.

- Portal público: http://127.0.0.1:8000/
- Painel administrativo: http://127.0.0.1:8000/admin
- Verificação do serviço: http://127.0.0.1:8000/health

No Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m speakup create-admin gestor
.venv/bin/python -m speakup serve
```

O banco é criado automaticamente na pasta `data/` (não versionada). Use uma nova pasta/arquivo de banco. **Não importe o SQL legado nem dados dos usuários da versão anterior.**

## Demonstração

1. Abra o portal e registre um relato fictício, sem conta.
2. Copie o código secreto e acompanhe o status inicial.
3. Crie uma conta com um apelido fictício; registre um relato anônimo e outro vinculado. Somente o vinculado aparece no histórico.
4. Entre em `/admin` com o usuário criado pelo CLI. A mesma sessão é compartilhada no navegador; use uma janela privada ou outro perfil para testar o usuário comum em paralelo.
5. Abra um protocolo e altere o status de Recebida para Em análise. Escreva uma mensagem pública fictícia e, opcionalmente, uma nota interna.
6. Consulte o relato novamente pelo código: somente o status e a mensagem pública são exibidos.

O código de acompanhamento é um segredo portador. Quem o tiver pode consultar o andamento. Não o publique, não o inclua em URLs ou capturas públicas. Não há recuperação de código anônimo nem recuperação de senha de usuário nesta versão.

## Organização

```text
SpeakUp-v2.0.0/
├── speakup/
│   ├── app.py          # API, rotas e controle de acesso
│   ├── config.py       # configuração e origens
│   ├── db.py           # schema e persistência
│   ├── models.py       # validação e transições
│   ├── security.py     # hashing, tokens e rate limiting
│   ├── __main__.py     # CLI: servidor e conta administrativa
│   └── static/         # portal e painel, CSS, JavaScript
├── tests/              # testes offline com bancos temporários
├── docs/               # arquitetura, segurança, validação
├── .github/workflows/  # CI proposta
├── Dockerfile
├── requirements.txt
└── requirements-dev.txt
```

## Testes

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Os testes criam exclusivamente bancos temporários e relatos sintéticos. Veja [validação](docs/VALIDACAO.md).

## Publicação

O site precisa de um servidor Python e de um banco com armazenamento persistente; publicar apenas os HTML no Netlify não executará a API. Dockerfile disponível, não validado nesta entrega. Consulte [segurança](docs/SEGURANCA.md) antes de qualquer publicação.

- Não coloque o banco SQLite, logs, senhas, tokens, arquivos do ambiente virtual ou o dump SQL antigo no Git.
- Não publique o repositório legado com registros de usuários. Se houve exposição de credenciais, revogue/rotacione e trate o histórico separadamente.
- Valide créditos e autoria do projeto original com quem participou dele antes de relicenciar ou publicar uma versão derivada.
- Repositório sugerido: novo `SpeakUp-v2`, privado durante validação. Nenhuma modificação automática no repositório original.

## Próximos passos

- Testar a interface em navegadores reais e mobile.
- Revisão de segurança independente; modelagem de ameaças, proteção contra abuso, MFA para administradores e segregação de permissões.
- Política formal de retenção/exclusão de dados e resposta a incidentes.
- PostgreSQL, migrações versionadas, criptografia/gestão de chaves, auditoria e backups restauráveis para eventual uso real.
- Recuperação de conta opcional, sem adicionar coleta pessoal desnecessária.

Versão: 2.0.0 — reconstrução acadêmica inicial.
