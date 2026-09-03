# DARX Secure Notebook

A desktop encrypted note-taking application with advanced security features, built with Python and CustomTkinter.

## Screenshots

| Dark Theme | Light Theme |
|:---:|:---:|
| ![Main Page - Dark](screenshots/main-page-dark.png) | ![Main Page - Light](screenshots/main-page-light.png) |

| Login Security History |
|:---:|
| ![Login History](screenshots/login-history.png) |

## Features

- **End-to-End Encryption** — All notes and media files are encrypted locally using Fernet (AES-128-CBC) with keys derived from your master password
- **Dual Authentication Mode** — Real login opens your actual vault; a decoy password opens a fake "Work Planner" interface that looks completely different
- **Encrypted Media Vault** — Attach images and PDFs to notes, stored encrypted on disk with thumbnail previews
- **Kill Switch** — PIN-protected emergency destruction of all real data while preserving the decoy layer
- **Self-Wipe** — Keyboard shortcut (Ctrl+Alt+Shift+D) to instantly wipe all application data
- **Auto-Logout** — 15-minute inactivity timer with visible countdown, automatically locks the vault
- **Security Logging** — Tracks all login attempts, failed authentications, and security events
- **Account Lockout** — 24-hour lockout after 3 failed login attempts
- **Dark/Light Theme** — Toggle between appearance modes, preference saved per-user
- **Animated View Switching** — Smooth slide animations between Notes and Settings views

## Security Architecture

```
Master Password
    |
    ├── SHA-256 + Salt → Config Encryption Key (XOR cipher for config files)
    ├── SHA-256 → Fernet Key (for notes & media encryption)
    └── Argon2 → Password Hash (stored in encrypted config)
```

- Password hashing: **Argon2** (winner of the Password Hashing Competition)
- Data encryption: **Fernet** (symmetric encryption built on AES, HMAC, and PKCS7)
- Config protection: **XOR cipher** with password-derived key
- All data stored locally — no network calls, no cloud, no telemetry

## Project Structure

```
main.py             — Entry point
config.py           — Constants, paths, fonts, global state
utils.py            — Small utility helpers
crypto.py           — Encryption/decryption, key derivation, config I/O
security.py         — Login attempts, lockout, kill switch, self-wipe
auth.py             — Login/setup screens, authentication logic
inactivity.py       — Auto-logout timer and countdown
notes_data.py       — Note CRUD operations (load/save/export)
media_manager.py    — Media attach/delete, thumbnails, image viewer
views.py            — Notes view UI, settings view UI, theme controls
app_window.py       — Main window, sidebar, animated view switching
fake_interface.py   — Decoy interface (opens on fake password login)
```

## Requirements

- Python 3.10+
- Dependencies:
  - `customtkinter` — Modern UI framework
  - `cryptography` — Fernet encryption
  - `argon2-cffi` — Password hashing
  - `Pillow` — Image processing and thumbnails

## Installation

```bash
# Clone the repository
git clone https://github.com/0b0d3/Encrypted-Notebook.git
cd Encrypted-Notebook

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows

# Install dependencies
pip install customtkinter cryptography argon2-cffi Pillow

# Run
python main.py
```

## First Run

1. On first launch, you'll be prompted to set a **master password** (min 8 characters recommended)
2. After setup, restart the app and log in with your password
3. Optionally, go to **Settings** to:
   - Set a **decoy password** (opens fake interface when entered)
   - Set a **Kill Switch PIN** (4-digit code for emergency data destruction)

## How the Decoy System Works

| Password Entered | What Opens | What's Visible |
|-----------------|------------|----------------|
| Real master password | Full encrypted notebook | Your actual notes, media, settings |
| Decoy password | "Work Planner" app | Innocent-looking to-do list |

An observer cannot tell which interface is "real" — the decoy looks like a completely separate, simple application.

## Data Storage

All data is stored locally in:
- **Windows:** `%LOCALAPPDATA%\DARXNoteApp\`

No data is ever transmitted over the network.

## License

This project is provided as-is for educational and personal use.

## Author

**Abdullahusien Shallal (0b0d3)**
