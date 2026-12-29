#!/bin/zsh
set +x
set -eu
umask 077
if (( $# != 1 )) || [[ -z $1 ]]; then
  print -u2 '使い方: zsh raspi.zsh "リモートで実行するコマンド"'
  exit 2
fi
unset SSH_ASKPASS SSH_ASKPASS_REQUIRE
ssh_args=(-T -o StrictHostKeyChecking=yes -o ConnectTimeout=6
         -o NumberOfPasswordPrompts=1 -o ForwardAgent=no -o ClearAllForwardings=yes)
if [[ -z ${RASPI_PASSWORD:-} && -r ~/.zshrc ]]; then
  RASPI_PASSWORD=$(/bin/zsh -c 'source ~/.zshrc >/dev/null 2>&1 || exit 1
    set +x
    printf "%s" "${RASPI_PASSWORD:-}"' </dev/null) || exit 1
fi
if [[ -n ${RASPI_PASSWORD:-} ]]; then
  tmp=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/raspi.XXXXXXXX")
  trap 'rm -f -- "$tmp/askpass"; rmdir -- "$tmp"' EXIT
  trap 'exit 130' HUP INT TERM
  cat > "$tmp/askpass" <<'ASKPASS'
#!/bin/sh
printf '%s\n' "$RASPI_PASSWORD"
ASKPASS
  chmod 700 "$tmp/askpass"
  export RASPI_PASSWORD SSH_ASKPASS="$tmp/askpass" SSH_ASKPASS_REQUIRE=force
  ssh_args+=(-o PreferredAuthentications=publickey,password)
else
  ssh_args+=(-o BatchMode=yes)
fi
/usr/bin/ssh "${ssh_args[@]}" raspi "$1"
