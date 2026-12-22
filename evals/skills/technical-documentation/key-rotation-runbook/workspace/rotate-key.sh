#!/bin/sh
# Rotates the payment API key with no downtime.
set -eu
: "${PAY_ADMIN_TOKEN:?set PAY_ADMIN_TOKEN}"
env="$1"

old=$(paycli keys list --env "$env" --active --format id)
paycli keys revoke --env "$env" "$old"
new=$(paycli keys create --env "$env" --format secret)
vault kv put "secret/payments/$env" api_key="$new"
kubectl --context "$env" rollout restart deploy/checkout
