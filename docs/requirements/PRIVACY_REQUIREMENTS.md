# Privacy Requirements

1. **Local-first by default:** No account, cloud service, analytics, or telemetry.
2. **Deny-by-default sensitive paths:**
   - `~/.ssh`, `~/.gnupg`, `~/.pki`, `~/.password-store`
   - `~/.local/share/keyrings`, `~/.local/share/kwalletd`
   - Browser profiles/cookies/sessions (Firefox, Chromium, Chrome, Brave, Vivaldi, Edge, LibreWolf)
   - Shell history files (`.bash_history`, `.zsh_history`, `.local/share/fish/fish_history`)
   - Cloud/CLI credentials (`.aws`, `.azure`, `.kube`, `.docker/config.json`, `.netrc`, `.git-credentials`, `.config/gh/hosts.yml`, `.config/rclone`)
   - Crypto wallets, `.env` files, private keys (`*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`)
3. **Privacy-minimized metadata:** Machine fingerprints record only distro ID/version, arch, DE, session type, and optional short non-reversible host hash when needed—never usernames, IP addresses, Wi-Fi SSIDs, or full home paths inside portable manifests.
4. **Best-effort secret scanning:** Warn users about likely secret patterns (API keys, private key headers, tokens) before export. Be explicit that pattern scanning is best-effort and cannot guarantee zero leaks.
5. **Log hygiene:** Never log file contents or raw secret values in diagnostic logs.
