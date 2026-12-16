# Segurança e privacidade — limites do protótipo

**Não é uma ferramenta pronta para receber denúncias reais.** O risco depende do conteúdo, do ambiente e da equipe que administra o sistema. Não há promessa de anonimato absoluto.

## Controles implementados

- Consultas parametrizadas do SQLite (valores externos são parâmetros; filtros SQL são construídos somente a partir de fragmentos constantes).
- Senhas PBKDF2-HMAC-SHA256 com 600.000 iterações e salt aleatório. Comparação em tempo constante.
- Tokens de sessão e de acompanhamento aleatórios, armazenados como SHA-256. O código de acompanhamento tem 192 bits de aleatoriedade; é segredo portador.
- Cookie de sessão HttpOnly, SameSite Strict, prazo de 8 horas e atributo Secure no modo de produção. Rotação de sessão ao entrar; revogação ao sair; reset administrativo revoga sessões.
- Autorização de papel e pertencimento em cada endpoint protegido. CSRF em ações autenticadas por cookie.
- Validação de origens/Host e Content-Type JSON; limitação de tamanho do corpo; limitação temporal de solicitações por cliente; mensagens genéricas em erros de validação.
- Cabeçalhos CSP, no-store, no-referrer, nosniff, anti-framing; HSTS no modo HTTPS de produção.
- Renderização de dados via textContent (sem executar entrada do usuário como HTML).
- Sem cadastro obrigatório, sem anexos, sem campos de nome/e-mail/CPF, sem analytics, sem logs de acesso pelo comando CLI. A descrição e as notas continuam sendo texto livre e podem conter dados pessoais.
- Observações internas e autor administrativo são excluídos das respostas públicas e do histórico do usuário.

## Limitações importantes

- O banco SQLite e seus backups são texto acessível a quem possui acesso ao arquivo; não há criptografia de conteúdo em repouso nesta versão.
- Um administrador autorizado pode ler o conteúdo e o apelido de relatos vinculados. Não há separação entre equipes/instituições, MFA, proteção contra administradores mal-intencionados, trilha resistente a adulteração ou gestão de chaves.
- Conteúdo narrativo, navegador, infraestrutura, proxy, provedor, DNS, logs e outros metadados podem identificar uma pessoa. Limitador em memória usa HMAC efêmero do endereço do cliente e não grava IP diretamente no banco. As chaves efêmeras podem permanecer até pressão de capacidade ou reinício do processo. O proxy/host pode armazenar IP.
- Rate limiting por endereço em um único processo: não substitui proteção distribuída, limitação por conta, monitoração ou controles de rede; usuários atrás do mesmo proxy podem compartilhar a quota. A operação de servidor deste MVP ignora cabeçalhos de proxy para não aceitar IPs fornecidos arbitrariamente pelo cliente.
- Não há exclusão automatizada, retenção, recuperação de código perdido, cancelamento de relato, recuperação ou troca de senha do usuário comum, MFA, anexos, notificações, verificação de identidade, proteção anti-bot avançada ou migração de banco legado.
- Não foram feitos pentest externo, auditoria independente, teste de carga ou revisão de todas as ameaças.

## Execução local

Por padrão, escuta em 127.0.0.1, HTTP local, e aceita localhost/127.0.0.1 na porta 8000. Use modo development apenas localmente. O banco fica em data/speakup.sqlite3, com permissão de arquivo restritiva em sistemas POSIX na inicialização; configure diretório, backups e ACLs adequadamente, inclusive no Windows.

## Eventual publicação de demonstração

Use segredos/variáveis do provedor, volume persistente, backups protegidos e TLS real no proxy. Configure, antes de iniciar:

```text
SPEAKUP_ENV=production
SPEAKUP_DB=/caminho/persistente/speakup.sqlite3
SPEAKUP_ORIGINS=https://SEU-DOMINIO
```

As origens devem ser exatas, HTTPS, sem barra final. Defina as variáveis no terminal/hospedagem: o .env.example é apenas modelo, não é carregado automaticamente. O modo production recusa origens HTTP e habilita Secure/HSTS, mas **não termina TLS por si só**. Configure proxy reverso confiável, TLS, limitação de tráfego, controle de logs e política de backups. Não exponha uma instância local sem HTTPS.

A CLI inicia um único worker e ignora proxy headers; para um ambiente com mais de um processo, substitua o limitador por mecanismo compartilhado, revise a identificação de cliente apenas via proxy confiável, e migre para um banco adequado. Dockerfile é ponto de partida de demonstração e ainda requer validação.

## Referências

- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP CSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- Python sqlite3: https://docs.python.org/3/library/sqlite3.html
- GitHub — remoção de dados confidenciais: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository
