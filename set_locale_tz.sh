#!/usr/bin/env bash
# Sets system timezone to Europe/Moscow and locale to ru_RU.UTF-8.
# Supports Debian/Ubuntu (apt) and Fedora/RHEL (dnf). Run as root.
set -euo pipefail

TZ_NAME="Europe/Moscow"
LOCALE="ru_RU.UTF-8"

if [[ $EUID -ne 0 ]]; then
    echo "Run as root: sudo $0" >&2
    exit 1
fi

# --- Timezone ---
if command -v timedatectl >/dev/null 2>&1 && timedatectl >/dev/null 2>&1; then
    timedatectl set-timezone "$TZ_NAME"
else
    # No systemd (e.g. inside a container)
    ln -sf "/usr/share/zoneinfo/$TZ_NAME" /etc/localtime
    echo "$TZ_NAME" > /etc/timezone
fi

# --- Locale ---
if command -v apt-get >/dev/null 2>&1; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq locales tzdata
    sed -i "s/^# *\(${LOCALE} UTF-8\)/\1/" /etc/locale.gen
    grep -q "^${LOCALE} UTF-8" /etc/locale.gen || echo "${LOCALE} UTF-8" >> /etc/locale.gen
    locale-gen
    update-locale LANG="$LOCALE" LC_ALL="$LOCALE"
elif command -v dnf >/dev/null 2>&1; then
    dnf install -y -q glibc-langpack-ru tzdata
    if command -v localectl >/dev/null 2>&1 && localectl >/dev/null 2>&1; then
        localectl set-locale LANG="$LOCALE"
    else
        echo "LANG=$LOCALE" > /etc/locale.conf
    fi
else
    echo "Unsupported package manager (need apt-get or dnf)" >&2
    exit 1
fi

echo "Timezone: $(date +'%Z %z') ($TZ_NAME)"
echo "Locale set to $LOCALE (re-login to apply in current shells)"
