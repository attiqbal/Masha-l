#!/usr/bin/env bash
# Install (or re-install) a Masha'l hub from an install kit. No internet needed.
#
#   sudo ./ops/install.sh --kit /Volumes/MASHAL-KIT
#
# The kit is a folder (usually on a USB stick) made by ops/make-kit.sh on a computer that is
# online:
#   VERSION          the release number, for example 0.1.0
#   wheels/          the mashal wheel and every package it needs, for this hub's platform
#   PYTHON           the Python version the wheels are for, for example 3.12
#   keys/*.pub       the district hub's public key(s); updates must be signed by one of them
#   python/*.pkg     (macOS, optional) a Python 3.11+ installer, used if the hub has none
#
# What it does, safely re-runnable:
#   1. checks Python 3.11+ (installs the kit's Python on a Mac if needed)
#   2. lays out MASHAL_HOME: releases/<version>/venv, current -> releases/<version>, keys/,
#      data/, mashal.env (with a new random secret, AI off)
#   3. sets up the app to start at boot and the nightly job (clean-up, local backup, restore
#      test) with launchd on macOS or systemd on Linux
#   4. prints the health checks
#
# Options:
#   --kit DIR        the install kit (default: the folder this script is in, ../kit)
#   --home DIR       install root (default /usr/local/mashal on a Mac, /opt/mashal on Linux)
#   --user NAME      the account the app runs as (default: mashal on Linux, the admin who
#                    ran sudo on a Mac)
#   --port N         web port for the school Wi-Fi (default 8000)
#   --https          also make the hub's own HTTPS certificate (docs/operations/HTTPS.md)
#   --no-service     do not set up start-at-boot or the nightly job (for tests)
#   --disk-encryption on|off
#                    the school's choice on full-disk encryption (asked if not given; default
#                    on). On: a stolen hub gives nothing away, but after a power cut that
#                    empties the battery someone types the hub's password before the website
#                    comes back. Off: the hub restarts by itself, and a thief can read the
#                    pupils' records. See docs/security/THREAT_MODEL.md.
set -euo pipefail

die() { echo "Error: $*" >&2; exit 2; }
say() { printf '\n== %s\n' "$*"; }

here="$(cd "$(dirname "$0")" && pwd)"
kit="$here/../kit"
os="$(uname -s)"
if [ "$os" = Darwin ]; then home=/usr/local/mashal; else home=/opt/mashal; fi
user=""
port=8000
service=1
https=0
diskenc=""
while [ $# -gt 0 ]; do
  case "$1" in
    --kit) kit="$2"; shift 2 ;;
    --home) home="$2"; shift 2 ;;
    --user) user="$2"; shift 2 ;;
    --port) port="$2"; shift 2 ;;
    --no-service) service=0; shift ;;
    --https) https=1; shift ;;
    --disk-encryption) diskenc="$2"; shift 2 ;;
    -h|--help) sed -n '2,38p' "$0"; exit 0 ;;
    *) die "unknown option $1 (see --help)" ;;
  esac
done

[ -d "$kit/wheels" ] || die "No install kit at $kit (it needs a wheels/ folder). Use --kit."
version="$(tr -d '[:space:]' < "$kit/VERSION" 2>/dev/null || true)"
[[ "$version" =~ ^[0-9]+(\.[0-9]+){0,3}$ ]] || die "The kit's VERSION file is missing or wrong."
if [ "$service" = 1 ] && [ "$(id -u)" != 0 ]; then die "Run with sudo."; fi

say "Python"
want="$(tr -d '[:space:]' < "$kit/PYTHON" 2>/dev/null || true)"  # the kit's wheels are for it
find_python() {
  for py in ${want:+python$want} python3.13 python3.12 python3.11 python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
    if command -v "$py" >/dev/null 2>&1 \
       && "$py" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
      command -v "$py"; return 0
    fi
  done
  return 1
}
python="$(find_python || true)"
if [ -z "$python" ] && [ "$os" = Darwin ] && ls "$kit"/python/*.pkg >/dev/null 2>&1; then
  pkg="$(ls "$kit"/python/*.pkg | head -n1)"
  echo "Installing Python from the kit: $pkg"
  installer -pkg "$pkg" -target /
  python="$(find_python || true)"
fi
[ -n "$python" ] || die "Python 3.11 or newer is needed. On Linux: apt install python3 python3-venv."
echo "Using $python ($("$python" --version))"

if [ -z "$user" ]; then
  if [ "$os" = Darwin ]; then user="${SUDO_USER:-$(id -un)}"; else user=mashal; fi
fi
if [ "$service" = 1 ] && [ "$os" != Darwin ] && ! id "$user" >/dev/null 2>&1; then
  useradd --system --home-dir "$home" --shell /usr/sbin/nologin "$user"
fi

say "Release $version"
release="$home/releases/$version"
mkdir -p "$home/releases" "$home/keys" "$home/data"
if [ ! -x "$release/venv/bin/mashal" ]; then
  rm -rf "$release"
  mkdir -p "$release"
  cp -R "$kit/wheels" "$release/wheels"
  cp "$kit/VERSION" "$release/VERSION"
  if ! { "$python" -m venv "$release/venv" \
         && "$release/venv/bin/python" -m pip install --quiet --no-index \
              --find-links "$release/wheels" mashal; }; then
    rm -rf "$release"
    die "Could not install the packages from the kit. Is it made for this computer?"
  fi
fi
ln -sfn "releases/$version" "$home/current.new" && mv -f "$home/current.new" "$home/current" \
  || { rm -f "$home/current"; ln -s "releases/$version" "$home/current"; }

if ls "$kit"/keys/*.pub >/dev/null 2>&1; then
  cp "$kit"/keys/*.pub "$home/keys/"
else
  echo "Note: the kit has no district key, so this hub cannot install updates yet."
fi

env_file="$home/mashal.env"
if [ ! -f "$env_file" ]; then
  secret="$("$python" -c 'import secrets; print(secrets.token_hex(32))')"
  umask 077
  cat > "$env_file" <<ENV
# Masha'l hub settings. Read by the app and by mashal-ops.
MASHAL_HOME=$home
MASHAL_DATA_DIR=$home/data
MASHAL_SECRET_KEY=$secret
# AI stays off until its release test passes on this hub (docs/operations/AI.md).
MASHAL_AI_ENABLED=0
# The nightly clean-up only reports until the school agrees the retention periods.
MASHAL_RETENTION_APPLY=0
MASHAL_APP_URL=http://127.0.0.1:$port/healthz
# Times on teacher pages are shown in this zone (stored in UTC).
MASHAL_TIMEZONE=Asia/Karachi
ENV
  umask 022
fi

if [ "$https" = 1 ]; then
  say "HTTPS"
  if [ -f "$home/tls/ca.crt" ]; then
    echo "The hub already has its certificate; keeping it (tablets stay set up)."
  else
    MASHAL_HOME="$home" MASHAL_DATA_DIR="$home/data" "$release/venv/bin/mashal-ops" tls init
  fi
fi

ops_env() { MASHAL_HOME="$home" MASHAL_DATA_DIR="$home/data" "$release/venv/bin/mashal-ops" "$@"; }

say "Disk encryption"
if [ -z "$diskenc" ]; then
  if [ -t 0 ]; then
    cat <<'ASK'
Turn on full-disk encryption? (the school decides)
  on:  a stolen hub gives nothing away. After a power cut long enough to empty the battery,
       the head teacher types the hub's password before the school website comes back.
  off: the hub always restarts by itself, but whoever takes it can read pupils' records.
ASK
    read -r -p "Type on or off [on]: " diskenc
  fi
  diskenc="${diskenc:-on}"
fi
case "$diskenc" in on|off) ;; *) die "--disk-encryption must be on or off" ;; esac
ops_env disk-encryption "$diskenc" --note "chosen at install"
if [ "$diskenc" = on ] && [ "$os" = Darwin ] && ! fdesetup status | grep -q "FileVault is On"; then
  if [ -t 0 ]; then
    echo "Turning on FileVault. Write the recovery key it shows on the hub's key card."
    fdesetup enable || echo "Note: FileVault was not turned on; the health page will show it."
  else
    echo "Note: turn on FileVault with: sudo fdesetup enable"
  fi
elif [ "$diskenc" = on ] && [ "$os" != Darwin ]; then
  echo "On Linux, disk encryption (LUKS) is chosen when the operating system is installed."
fi

say "Backup key"
if ops_env backup-key show >/dev/null 2>&1; then
  echo "The hub already has its backup key; keeping it."
else
  ops_env backup-key init
fi

if [ "$service" = 1 ]; then
  chown -R "$user" "$home/data"
  if [ -f "$home/keys/backup-key.json" ]; then
    chown "$user" "$home/keys/backup-key.json"
    chmod 600 "$home/keys/backup-key.json"
  fi
  if [ -d "$home/tls" ]; then chown -R "$user" "$home/tls"; fi
  chmod 700 "$home/data"
  chown "$user" "$env_file"
  say "Start at boot and the nightly job"
  if [ "$os" = Darwin ]; then
    # A hub must come back by itself: never sleep, and power on again after a power cut.
    pmset -a sleep 0 disksleep 0 autorestart 1 womp 1 || echo "Note: could not set power options."
    mkdir -p "$home/data/logs" && chown "$user" "$home/data/logs"
    for name in org.mashal.hub org.mashal.nightly org.mashal.mdns; do
      sed -e "s#@HOME@#$home#g" -e "s#@USER@#$user#g" -e "s#@PORT@#$port#g" \
        "$here/service/$name.plist" > "/Library/LaunchDaemons/$name.plist"
      chmod 644 "/Library/LaunchDaemons/$name.plist"
      launchctl bootout "system/$name" 2>/dev/null || true
      launchctl bootstrap system "/Library/LaunchDaemons/$name.plist"
    done
  else
    for unit in mashal.service mashal-nightly.service mashal-nightly.timer mashal-mdns.service; do
      sed -e "s#@HOME@#$home#g" -e "s#@USER@#$user#g" -e "s#@PORT@#$port#g" \
        "$here/service/$unit" > "/etc/systemd/system/$unit"
    done
    systemctl daemon-reload
    systemctl enable --now mashal.service mashal-nightly.timer
    # Tablets find the hub by mDNS; needs Avahi (avahi-utils). Without it, type the address.
    if command -v avahi-publish-service >/dev/null 2>&1; then
      systemctl enable --now mashal-mdns.service
    else
      echo "Note: avahi-publish-service is missing; tablets will not find the hub by themselves."
    fi
  fi
  sleep 3
fi

# One command for operators: loads the settings, then runs the current release's tools.
mkdir -p "$home/bin"
cat > "$home/bin/mashal-ops" <<WRAP
#!/usr/bin/env bash
set -a; . "$env_file"; set +a
status=0
"$home/current/venv/bin/mashal-ops" "\$@" || status=\$?
# Run as root (to stop and start the app), but leave the data and certificates owned by the
# app's account.
if [ "\$(id -u)" = 0 ] && id "$user" >/dev/null 2>&1; then
  chown -R "$user" "$home/data"
  if [ -d "$home/tls" ]; then chown -R "$user" "$home/tls"; fi
fi
exit \$status
WRAP
chmod 755 "$home/bin/mashal-ops"
if [ "$service" = 1 ]; then ln -sfn "$home/bin/mashal-ops" /usr/local/bin/mashal-ops; fi

say "Health"
"$home/bin/mashal-ops" health || true
cat <<DONE

Installed Masha'l $version in $home.
  School website:  http://$(hostname):$port/
  Health page:     http://$(hostname):$port/ops/health
  Tablet set-up:   http://$(hostname):$port/ops/enrol (when HTTPS is on)
  Hub care:        sudo mashal-ops --help
Next: take the first USB backup (docs/operations/OPERATOR_GUIDE.md).
DONE
