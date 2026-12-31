#!/bin/sh
set -eu
umask 077
set -C
{
  printf 'DB_PASSWORD=%s\n' "$(openssl rand -hex 24)"
  printf 'SECRET_KEY=%s\n' "$(openssl rand -hex 48)"
  printf 'API_TOKEN_PEPPER_1=%s\n' "$(openssl rand -hex 48)"
} > .env
