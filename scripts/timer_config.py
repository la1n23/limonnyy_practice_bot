"""Persist timer settings and provision direct HTTPS when enabling on a new IP."""
import ipaddress
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

ENV_FILE = Path(".env")
CERT_IMAGE = "certbot/certbot@sha256:c5698da859429ccee0fcc299a8000368198222d1f9e789ab6e388b491e8ce06d"
CERT_VOLUME = "limonnyy_timer_certificates"
CRON_MARKER = "# limonnyy-timer-renewal"


def set_env(existing, settings):
    assignment = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
    lines = []
    for line in existing.splitlines():
        match = assignment.match(line)
        if not match or match[1] not in settings:
            lines.append(line)
    lines.extend(f"{key}={value}" for key, value in settings.items())

    with NamedTemporaryFile(mode="w", dir=ENV_FILE.parent, prefix=".env.timer.", delete=False) as file:
        tmp = Path(file.name)
        try:
            file.write("\n".join(lines) + "\n")
            file.close()
            tmp.replace(ENV_FILE)
        finally:
            if tmp.exists():
                tmp.unlink()


def provision_tls(address, port):
    docker = shutil.which("docker")
    if not docker or not shutil.which("crontab"):
        raise ValueError("Для HTTPS по IP нужны Docker и crontab.")
    cron = subprocess.run(["crontab", "-l"], capture_output=True, text=True,
                          env={**os.environ, "LC_ALL": "C"})
    if cron.returncode and "no crontab for" not in cron.stderr:
        raise ValueError("Не удалось прочитать crontab для настройки продления сертификата.")

    name = "timer-" + str(address).replace(":", "-")
    certbot = [
        docker, "run", "--rm", "--network", "host",
        "-v", f"{CERT_VOLUME}:/etc/letsencrypt", CERT_IMAGE,
    ]
    subprocess.run([docker, "volume", "create", CERT_VOLUME], check=True)
    subprocess.run(certbot + [
        "certonly", "--standalone", "--cert-name", name, "--preferred-profile", "shortlived",
        "--ip-address", str(address), "--agree-tos", "--register-unsafely-without-email",
        "--non-interactive", "--keep-until-expiring",
    ], check=True)

    lines = [
        line for line in cron.stdout.splitlines()
        if not line.endswith(CRON_MARKER)
        and not (f"{CERT_VOLUME}:/etc/letsencrypt" in line and "renew --cert-name timer-live" in line)
    ]
    renewal = " ".join(certbot + ["renew", "--cert-name", name, "--quiet"])
    lines.append(f'23 2,14 * * * {renewal} >> "$HOME/.timer-tls-renew.log" 2>&1 {CRON_MARKER}')
    subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)

    host, bind = (str(address), "0.0.0.0") if address.version == 4 else (f"[{address}]", "[::]")
    return {
        "TIMER_WEBAPP_URL": f"https://{host}:{port}",
        "TIMER_BIND": f"{bind}:{port}",
        "TIMER_TLS_CERT": f"/timer-tls/live/{name}/fullchain.pem",
        "TIMER_TLS_KEY": f"/timer-tls/live/{name}/privkey.pem",
    }


def main():
    enabled = sys.argv[1] == "enable-timer"
    existing = ENV_FILE.read_text()
    settings = {"TIMER_ENABLED": "true" if enabled else "false"}
    raw_ip = os.environ.get("TIMER_IP")
    if enabled and raw_ip:
        address = ipaddress.ip_address(raw_ip)
        if not address.is_global or address.is_multicast or "%" in raw_ip:
            raise ValueError("TIMER_IP должен быть публичным IP-адресом сервера.")
        port = int(os.environ.get("TIMER_PORT") or "8443")
        if not 1 <= port <= 65535 or port in (80, 443):
            raise ValueError("Укажите отдельный TIMER_PORT для Mini App, например 8443.")
        settings.update(provision_tls(address, port))
    set_env(existing, settings)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
