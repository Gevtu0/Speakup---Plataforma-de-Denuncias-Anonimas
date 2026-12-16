# Arquitetura

## Fluxo

```mermaid
flowchart LR
  A["Portal público"] --> B["FastAPI + validação"]
  U["Conta opcional"] --> B
  D["Painel administrativo"] --> C["Autorização e CSRF"]
  C --> B
  B --> E["SQLite"]
  E --> F["Histórico de status"]
```

O frontend é servido localmente pela API. Não há CORS habilitado, CDN ou serviço externo. As páginas públicas e a página administrativa são apenas shells HTML: toda autorização é validada na API por requisição.

## Dados

```mermaid
erDiagram
  USERS ||--o{ SESSIONS : autentica
  USERS o|--o{ REPORTS : vinculo_opcional
  REPORTS ||--o{ REPORT_EVENTS : historico
  USERS o|--o{ REPORT_EVENTS : administrador
```

- users: apelido, hash da senha e papel. Não há e-mail, telefone ou nome real obrigatório.
- sessions: hash do token da sessão, usuário, CSRF e prazo de expiração.
- reports: protocolo público, hash do código secreto, categoria, relato, status, versão e conta opcional.
- report_events: status, mensagem pública, nota interna, autor administrativo e data.
- Denúncias anônimas são criadas sem `account_id`, mesmo com sessão ativa. O código secreto não é armazenado em texto puro. O protocolo público não autoriza o acesso ao histórico.
- Relatos vinculados revelam o apelido da conta apenas aos administradores e são acessíveis na conta proprietária.
- A atualização do status e a criação do evento ocorrem na mesma transação. Uma versão otimista impede sobrescrita silenciosa.

### Transições

Recebida → Em análise ou Encerrada. Em análise → Concluída ou Encerrada. Concluída ou Encerrada → Em análise (reabertura). Cada mudança exige mensagem pública; nota interna é opcional.

## API

| Método | Recurso | Permissão |
|---|---|---|
| GET | /health, /api/meta, /api/session | Pública; sessão atual apenas |
| POST | /api/auth/register, /api/auth/login | Pública |
| POST | /api/auth/logout | Sessão + CSRF |
| POST | /api/reports | Pública; se vinculado, conta + CSRF |
| POST | /api/reports/track | Código secreto |
| GET | /api/account/reports, /api/account/reports/{ref} | Conta proprietária |
| POST | /api/admin/login | Admin credenciado |
| GET | /api/admin/reports, /api/admin/reports/{ref} | Admin |
| PATCH | /api/admin/reports/{ref} | Admin + CSRF + versão |

Todos os endpoints de escrita recebem JSON. A sessão usa cookie HttpOnly e SameSite=Strict, Secure no modo production. O token CSRF é retornado ao cliente na sessão e mantido apenas em memória de página. Os endpoints administrativos nunca dependem de ocultação de elementos no navegador.
