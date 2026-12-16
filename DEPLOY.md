# Putting CodePair online

This guide gets CodePair running at a public address with HTTPS, automatic restarts and daily backups. It takes about 30 minutes the first time.

## Why it needs a real server

CodePair runs other people's code. To do that safely it creates Linux namespaces, which needs root on a real Linux machine. Website hosts like Vercel, Netlify, Render's free tier or Railway don't allow that. You need a small **virtual private server (VPS)**.

Enough for a college-scale site:

- **Ubuntu 24.04**
- **1–2 vCPU, 1–2 GB RAM**
- **25 GB disk**

| Option | Notes |
|---|---|
| DigitalOcean "Droplet" | The GitHub Student Developer Pack has included free DigitalOcean credit. Check the current offer at education.github.com/pack. |
| Microsoft Azure for Students | Free credit with a college email, no card. Create an Ubuntu 24.04 VM. |
| Any other VPS (Hetzner, Linode, AWS Lightsail, Oracle Cloud) | Anything that gives you an Ubuntu 24.04 machine with root works. |

Prices and free tiers change, so check each provider's site before you sign up.

## 1. Create the server

1. Create an **Ubuntu 24.04** server with 1–2 GB RAM. Pick the region closest to your users (for India, Bangalore or Mumbai).
2. When asked how to log in, choose **password**, or **SSH key** if you know how to use one. Note the server's **IP address**.

## 2. (Optional) Point a domain at it

You can skip this and use the IP address at first. For a name like `codepair.xyz`:

1. Buy a domain. The Student Pack has included a free one in the past.
2. In the domain's DNS settings, add an **A record**:
   - Name: `@`
   - Value: your server's IP address
3. If you want `www` to work too, add a second A record with name `www`.
4. Wait 5–30 minutes for it to take effect.

## 3. Install CodePair

From your laptop, open a terminal (Ubuntu in WSL works) and connect:

```bash
ssh root@YOUR_SERVER_IP
```

On the server:

```bash
apt update && apt install -y git
git clone https://github.com/ps-devworks/codepair.git
cd codepair
sudo bash deploy/setup.sh codepair.xyz     # your domain; leave it out to use the IP address
```

The script:

- installs Python, the C/C++ compilers and **Caddy** (the web server that gets the HTTPS certificate automatically)
- copies the app to `/opt/codepair` and creates a random secret key in `/etc/codepair.env`
- starts CodePair as a service that restarts on crash and on reboot
- turns on a firewall: only SSH, HTTP and HTTPS are open
- schedules a database backup every night at 03:15 into `/var/backups/codepair`, kept for 14 days

When it finishes, it prints the address to open. On the very first start the server generates every problem's hidden tests, which takes about 20–30 seconds. After that, restarts are instant.

## 4. Check it

- Open the address, sign up, open any problem and press **Submit** on the starter code. You should see a verdict within a few seconds.
- Open the site in a second browser (or a private window) as another user and start a **Duel → Quick match** from both. You should end up in the same room.

## Everyday commands (on the server)

| What | Command |
|---|---|
| See live logs | `journalctl -u codepair -f` |
| Restart | `systemctl restart codepair` |
| Is it healthy? | `curl localhost:8000/healthz` |
| Deploy new code from GitHub | `cd ~/codepair && git pull && sudo bash deploy/update.sh` |
| Back up now | `codepair-backup` |
| Restore a backup | `systemctl stop codepair && gunzip -c /var/backups/codepair/codepair-DATE.db.gz > /var/lib/codepair/codepair.db && systemctl start codepair` |

## Security checklist

- [x] The secret key is random and stored only on the server (`/etc/codepair.env`, readable by root only). Never commit it.
- [x] Passwords: 8+ characters, common ones rejected, stored with scrypt.
- [x] Rate limits:
  - logins: 10 a minute per IP
  - sign-ups: 5 an hour per IP
  - code runs: 30 a minute per user, one at a time
  - new rooms: 30 an hour
- [x] Security headers (CSP, no framing, nosniff), plus HSTS from Caddy.
- [x] User code runs in a sandbox: no network, `nobody` user, CPU, memory, output and process limits, and the database folder hidden.
- [ ] **Don't run `bench/demo_setup.py` on the live server.** It refuses to in production unless forced, because it creates accounts with a known password.
- [ ] Log in to the server with an SSH key instead of a password, and keep Ubuntu updated with `apt upgrade` now and then.

## Limits of this setup

CodePair keeps live-room state in memory, so it runs as **one process on one server**. That handles a class or a college club comfortably, with dozens of people in rooms at once. Code is judged a few programs at a time: one per CPU core, set in `CODEPAIR_JUDGES` in `/etc/codepair.env`. Growing beyond one server would need a shared message bus (such as Redis) and a shared database (such as Postgres).
