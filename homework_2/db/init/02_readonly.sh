#!/bin/bash
# Role for the agent: read-only. The password comes from READONLY_PASSWORD.
set -e

psql -v ON_ERROR_STOP=1 -v pw="$READONLY_PASSWORD" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE agent_readonly LOGIN PASSWORD :'pw';
ALTER ROLE agent_readonly SET default_transaction_read_only = on;
GRANT CONNECT ON DATABASE ecommerce TO agent_readonly;
GRANT USAGE ON SCHEMA public TO agent_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_readonly;
SQL
