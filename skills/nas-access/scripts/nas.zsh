#!/bin/zsh
set +x
set -eu
umask 077
mode=ro
if [[ ${1:-} == --write ]]; then
  mode=rw
  shift
fi
if (( $# != 1 )) || [[ -z $1 ]]; then
  print -u2 '使い方: zsh nas.zsh [--write] "共有のルートで実行するコマンド"'
  exit 2
fi
share='//admin@192.168.1.4/G'
mount_options=ro,nobrowse
if [[ $mode == rw ]]; then
  mount_options=nobrowse
fi
if [[ -z ${NAS_PASSWORD:-} && -r ~/.zshrc ]]; then
  NAS_PASSWORD=$(/bin/zsh -c 'source ~/.zshrc >/dev/null 2>&1 || exit 1
    set +x
    printf "%s" "${NAS_PASSWORD:-}"' </dev/null) || exit 1
fi
if [[ -z ${NAS_PASSWORD:-} ]]; then
  print -u2 'NAS_PASSWORD が未設定です'
  exit 1
fi
point=$(/usr/bin/mktemp -d /private/tmp/nas.XXXXXXXX)
mount_entry() {
  /sbin/mount | /usr/bin/awk -v point="$point" '$2 == "on" && $3 == point'
}
cleanup() {
  local rc=$? entry
  trap - EXIT
  unset NAS_PASSWORD
  entry=$(mount_entry) || exit 1
  if [[ -n $entry ]]; then
    /sbin/umount "$point" || {
      print -u2 "解除できませんでした: $point"
      exit 1
    }
  fi
  rmdir "$point" || exit 1
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
export NAS_PASSWORD
/usr/bin/expect -f - "$mount_options" "$share" "$point" <<'EXPECT'
log_user 0
set timeout 20
set sent 0
spawn -noecho /sbin/mount_smbfs -o {*}$argv
expect {
  -nocase -re {password[^\r\n]*:} {
    if {$sent} {exit 1}
    set sent 1
    send -- "$env(NAS_PASSWORD)\r"
    exp_continue -continue_timer
  }
  timeout {exit 1}
  eof {}
}
lassign [wait] pid channel error code
if {$error || $code != 0} {exit 1}
EXPECT
unset NAS_PASSWORD
entry=$(mount_entry)
if [[ $entry != "$share on $point (smbfs,"* ]] ||
   [[ $mode == ro && $entry != *read-only* ]] ||
   [[ $mode == rw && $entry == *read-only* ]]; then
  print -u2 '共有先または接続権限が一致しません'
  exit 1
fi
(cd -P -- "$point" && /bin/zsh -f -c "$1")
