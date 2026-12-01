-- Open WebUI uses its own database (DATABASE_URL=.../openwebui); runs on first init of the pgdata volume only
SELECT 'CREATE DATABASE openwebui' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'openwebui')\gexec
