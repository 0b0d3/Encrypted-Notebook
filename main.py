# -*- coding: utf-8 -*-
"""
DARX Secure Notebook - Entry Point

Encrypted note-taking application with dual authentication (real/decoy),
media vault, kill switch, and auto-logout security features.
"""

import sys
import tkinter as tk
from tkinter import messagebox

import config as cfg
from security import log_security_event
from auth import show_login_screen, show_setup_screen


def main():
    """Main application entry point."""
    print("--- DARX Secure Notebook Initializing ---")
    log_security_event("Application starting.")

    try:
        cfg.APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        cfg.MEDIA_FOLDER.mkdir(parents=True, exist_ok=True)
        cfg.FAKE_MEDIA_FOLDER.mkdir(parents=True, exist_ok=True)
        print(f"INFO: Data directories ensured/created in: {cfg.APP_DATA_DIR}")
    except OSError as e:
        print(f"CRITICAL STARTUP ERROR: Could not create application data directories: {e}")
        log_security_event(f"CRITICAL: Failed to create data directories: {e}")
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Startup Error",
                                 f"Cannot create required application data folders in:\n{cfg.APP_DATA_DIR}\n\n"
                                 f"Please check permissions.\nError: {e}")
        except Exception:
            pass
        sys.exit(1)

    cfg.config_data = {}
    import customtkinter as ctk
    ctk.set_appearance_mode("System")
    print("INFO: Initial appearance mode set to 'System'. Will update after login if specified in config.")

    if not cfg.CONFIG_FILE.exists():
        print("INFO: Config file not found. Starting initial setup...")
        log_security_event("No config file found, initiating setup.")
        show_setup_screen()
        print("INFO: Setup screen finished. Application will exit. Please restart to log in.")
        log_security_event("Setup finished. Exiting.")
    else:
        print("INFO: Config file found. Proceeding to login...")
        log_security_event("Config file found, proceeding to login.")
        show_login_screen()

    print("--- DARX Secure Notebook Exiting ---")
    log_security_event("Application exiting normally.")


if __name__ == "__main__":
    main()
