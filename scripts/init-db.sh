#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -U postgres --set=pw="$APP_PASSWORD" <<'SQL'
CREATE ROLE tracker LOGIN PASSWORD :'pw';
CREATE DATABASE tracker OWNER tracker;
SQL
