# -*- coding: utf-8 -*-
"""
Inactivity monitoring and auto-logout timer.
"""

import tkinter as tk
from typing import Optional, Any

import config as cfg
from security import log_security_event


def perform_auto_logout():
    """Logs out the user due to inactivity."""
    from tkinter import messagebox
    if cfg.main_app_window and cfg.main_app_window.winfo_exists():
        print("AUTO-LOGOUT triggered due to inactivity.")
        log_security_event("User auto-logged out due to inactivity.")
        messagebox.showwarning("Auto Logout", "You have been automatically logged out due to inactivity.",
                               parent=cfg.main_app_window)
        try:
            cfg.main_app_window.destroy()
        except tk.TclError:
            print("Warning: TclError during auto-logout destroy (window might already be closing).")
        cfg.main_app_window = None
        cfg.current_master_key = None
        cfg.logged_in_user_mode = None
        cfg.dynamic_config_encryption_key_global = None
    else:
        print("DEBUG: Auto-logout triggered, but main window not found.")


def reset_inactivity_timer(event: Optional[Any] = None):
    """Resets the inactivity timer on user activity (mouse move, key press)."""
    if cfg.main_app_window and cfg.main_app_window.winfo_exists():
        if cfg.inactivity_timer_id:
            try:
                cfg.main_app_window.after_cancel(cfg.inactivity_timer_id)
            except ValueError:
                print("Warning: Error cancelling inactivity timer ID (already cancelled?).")
                cfg.inactivity_timer_id = None
            cfg.inactivity_timer_id = None

        cfg.inactivity_timer_id = cfg.main_app_window.after(15 * 60 * 1000, perform_auto_logout)
        cfg.countdown_seconds_remaining = 15 * 60
        if cfg.countdown_timer_id:
            try:
                cfg.main_app_window.after_cancel(cfg.countdown_timer_id)
            except ValueError:
                print("Warning: Error cancelling countdown timer ID.")
                cfg.countdown_timer_id = None
            cfg.countdown_timer_id = None
        update_countdown_label()


def update_countdown_label():
    """Updates the countdown label every second."""
    if cfg.main_app_window and cfg.main_app_window.winfo_exists() and cfg.countdown_label and cfg.countdown_label.winfo_exists():
        mins, secs = divmod(cfg.countdown_seconds_remaining, 60)
        try:
            cfg.countdown_label.configure(text=f"Logout in {mins:02}:{secs:02}")
        except tk.TclError:
            print("Warning: TclError configuring countdown label (already destroyed?).")
            return

        if cfg.countdown_seconds_remaining > 0:
            cfg.countdown_seconds_remaining -= 1
            if cfg.main_app_window.winfo_exists():
                cfg.countdown_timer_id = cfg.main_app_window.after(1000, update_countdown_label)
            else:
                print("DEBUG: Main window closed during countdown update.")
                cfg.countdown_timer_id = None
    else:
        if cfg.countdown_timer_id:
            try:
                if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                    cfg.main_app_window.after_cancel(cfg.countdown_timer_id)
                else:
                    if tk._default_root:
                        tk._default_root.after_cancel(cfg.countdown_timer_id)
                        print("Warning: Attempted countdown cancel without main window context.")
                    else:
                        print("Warning: Cannot cancel countdown, no main window or default root.")
            except (ValueError, tk.TclError):
                pass
            cfg.countdown_timer_id = None
