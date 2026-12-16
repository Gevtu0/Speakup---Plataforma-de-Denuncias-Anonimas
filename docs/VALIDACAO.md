# Registro de validação — versão 2.0.0

Validação offline utilizando Python 3.12.16 e FastAPI 0.141.1 / Starlette 1.6.0 / Pydantic 2.13.4 / HTTPX 0.28.1 no ambiente de desenvolvimento disponível.

## Testes realizados

- 19 testes de API e controles de segurança com TestClient e bancos SQLite temporários.
- Cadastro e login de usuários, autorização administrativa, isolamento entre contas.
- Envio anônimo conectado e sem login; vínculo explícito; hash de código de rastreio; não divulgação de informações internas.
- Hash de senha, expiração, rotação e logout de sessão.
- CSRF, origem, Content-Type, tamanho de corpo; bloqueio por excesso de solicitações.
- Transições válidas/inválidas e conflitos de atualização.
- Cabeçalhos, cookies de produção, Host e restrição de origens.
- Verificação sintática de arquivos JavaScript e compilação Python.
- Testes de carregamento HTTP das páginas e dos assets.

Resultado: 19 aprovados, sem falhas. A biblioteca TestClient retornou aviso de depreciação relacionado ao HTTPX nessa versão do Starlette; a suíte permanece funcional.

## Não validados

- Renderização e interação visual em Chrome/Firefox/Safari ou celular real (não havia executável de navegador local disponível).
- Build Docker, instalação inteiramente limpa a partir da internet, execução do workflow de CI e deploy externo.
- Penetration test, teste de carga, auditoria independente ou operação de produção com informações reais.

Todos os dados foram fictícios. Não incluímos a base antiga nem credenciais.
