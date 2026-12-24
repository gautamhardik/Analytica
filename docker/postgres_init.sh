#!/bin/sh
# Runs once, on the first start of an empty volume: the app gets its own login and database, so
# it never uses the superuser.
set -eu
psql -v ON_ERROR_STOP=1 -v password="$DB_PASSWORD" -U postgres <<'SQL'
CREATE ROLE analytica LOGIN PASSWORD :'password';
CREATE DATABASE analytica OWNER analytica;
SQL
