-- Roda uma única vez, quando o volume do banco é novo (docker-entrypoint-initdb.d).
-- Cria o usuário do portal, sem superpoderes, e o banco do qual ele é dono.
-- Os valores vêm do ambiente do contêiner: nenhuma senha fica aqui.

-- Se um comando falhar, o servidor não pode gravar no log o texto com a senha.
SET log_statement = 'none';
SET log_min_error_statement = 'panic';

\getenv usuario PORTAL_BANCO_USUARIO
\getenv senha PORTAL_BANCO_SENHA
\getenv banco PORTAL_BANCO_NOME

CREATE ROLE :"usuario" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION
    PASSWORD :'senha';
CREATE DATABASE :"banco" OWNER :"usuario";
