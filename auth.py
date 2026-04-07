# -*- coding: utf-8 -*-
"""
Authentication: login screen, setup screen, attempt_login, password setup.
"""

import customtkinter as ctk
from tkinter import messagebox
from argon2.exceptions import VerifyMismatchError, HashingError

import config as cfg
from utils import trace, center_window
from crypto import (derive_config_encryption_key, derive_key_from_password,
                    save_config, load_config)
from security import log_security_event, is_locked_out
from typing import Dict, Any


def attempt_login(password_entry: ctk.CTkEntry, login_window: ctk.CTk):
    """Validates password against real/fake configs."""
    entered_password = password_entry.get()
    if not entered_password:
        messagebox.showwarning("Login Required", "Please enter your master password.", parent=login_window)
        return

    temp_derived_key = derive_config_encryption_key(entered_password)

    # Try real config first
    config_real = load_config(temp_derived_key, cfg.CONFIG_FILE)

    if config_real:
        try:
            real_hash = config_real.get("main_password_hash")
            cfg.ph.verify(real_hash, entered_password)

            # Real login success
            cfg.dynamic_config_encryption_key_global = temp_derived_key
            cfg.config_data = config_real
            cfg.current_master_key = derive_key_from_password(entered_password)
            cfg.logged_in_user_mode = "real"
            log_security_event("Login successful (Real)")
            login_window.destroy()
            from app_window import open_main_application
            open_main_application()
            return
        except VerifyMismatchError:
            pass
        except Exception as e:
            print(f"Error verifying real hash: {e}")
            trace()

    # Try fake config
    config_fake = load_config(temp_derived_key, cfg.FAKE_CONFIG_FILE)

    if config_fake:
        try:
            fake_hash = config_fake.get("fake_password_hash")
            cfg.ph.verify(fake_hash, entered_password)

            # Fake login success
            cfg.current_master_key = derive_key_from_password("d@rX_f4k3_k3y_" + entered_password + "_s@1t_!&")
            cfg.logged_in_user_mode = "fake"
            log_security_event("Login successful")
            login_window.destroy()
            from fake_interface import open_fake_interface
            open_fake_interface()
            return
        except VerifyMismatchError:
            pass
        except Exception as e:
            print(f"Error verifying fake hash: {e}")
            trace()

    # All failed
    messagebox.showerror("Login Failed", "Incorrect password or corrupted configuration.", parent=login_window)
    password_entry.delete(0, 'end')
    password_entry.focus()
    log_security_event("Login failed: All verification paths failed.")


def setup_new_password(pass1_entry: ctk.CTkEntry, pass2_entry: ctk.CTkEntry, setup_window: ctk.CTk):
    """Handles setting the initial master password."""
    pass1 = pass1_entry.get()
    pass2 = pass2_entry.get()

    if not pass1 or not pass2:
        messagebox.showwarning("Setup Incomplete", "Please enter and confirm the password.", parent=setup_window)
        return
    if pass1 != pass2:
        messagebox.showerror("Setup Failed", "The entered passwords do not match.", parent=setup_window)
        pass1_entry.delete(0, 'end')
        pass2_entry.delete(0, 'end')
        pass1_entry.focus()
        return
    if len(pass1) < 8:
        messagebox.showwarning("Weak Password", "Password should be at least 8 characters long for better security.",
                               parent=setup_window)

    try:
        new_main_hash = cfg.ph.hash(pass1)
        derived_setup_config_key = derive_config_encryption_key(pass1)

        config_data_to_save: Dict[str, Any] = {
            "main_password_hash": new_main_hash,
            "fake_password_hash": None,
            "pin_hash": None,
            "appearance_mode": "System"
        }
        save_config(config_data_to_save, derived_setup_config_key, cfg.CONFIG_FILE)

        placeholder_key = derive_config_encryption_key("placeholder_fake_key")
        fake_config = {
            "fake_password_hash": None,
            "appearance_mode": "System"
        }
        save_config(fake_config, placeholder_key, cfg.FAKE_CONFIG_FILE)

        log_security_event("Master password set successfully during initial setup.")

        messagebox.showinfo("Setup Complete",
                            "Master password has been set successfully.\nPlease restart the application to log in.",
                            parent=setup_window)
        setup_window.destroy()

    except HashingError as e_argon:
        print(f"ERROR hashing setup password: {e_argon}")
        log_security_event(f"Password hashing failed during setup: {e_argon}")
        trace()
        messagebox.showerror("Setup Error", f"Password hashing failed:\n{e_argon}", parent=setup_window)
    except Exception as e:
        print(f"ERROR during password setup: {e}")
        log_security_event(f"Failed to set password during setup: {e}")
        trace()
        messagebox.showerror("Setup Error", f"Failed to set the password due to an unexpected error:\n{e}",
                             parent=setup_window)


def save_decoy_password(new_fake_password: str):
    """Hashes and saves the decoy password to the fake config file."""
    fake_hash = cfg.ph.hash(new_fake_password)
    derived_fake_key = derive_config_encryption_key(new_fake_password)

    config_data_to_save = {
        "fake_password_hash": fake_hash,
        "appearance_mode": "System"
    }

    save_config(config_data_to_save, derived_fake_key, cfg.FAKE_CONFIG_FILE)
    log_security_event("Decoy password updated successfully.")


# --- GUI Creation Functions ---

def show_login_screen():
    """Displays the main login window."""
    locked, minutes_remaining = is_locked_out()
    if locked:
        temp_root = ctk.CTk()
        temp_root.withdraw()
        messagebox.showerror(
            "Account Locked",
            f"Your account is locked due to too many failed attempts.\nPlease try again in {minutes_remaining} minutes.",
            parent=None
        )
        temp_root.destroy()
        print("INFO: Application exit - Account is locked.")
        return

    login_app = ctk.CTk()
    login_app.title("DARX Secure Notebook - Login")
    center_window(login_app, 400, 250)
    login_app.resizable(False, False)
    login_app.attributes("-topmost", True)

    frame = ctk.CTkFrame(master=login_app, corner_radius=8)
    frame.pack(pady=20, padx=20, fill="both", expand=True)

    label = ctk.CTkLabel(master=frame, text="Enter Master Password:", font=cfg.TITLE_FONT)
    label.pack(pady=(25, 15), padx=10)

    password_entry = ctk.CTkEntry(master=frame, show="*", width=250, font=cfg.APP_FONT, corner_radius=6)
    password_entry.pack(pady=5, padx=10)
    password_entry.focus()

    login_button = ctk.CTkButton(master=frame, text="Login", font=cfg.BUTTON_FONT, width=120, corner_radius=6,
                                 command=lambda: attempt_login(password_entry, login_app))
    login_button.pack(pady=(20, 15), padx=10)

    login_app.bind('<Return>', lambda event=None: login_button.invoke())
    login_app.protocol("WM_DELETE_WINDOW", login_app.destroy)

    login_app.mainloop()


def show_setup_screen():
    """Displays the initial password setup window."""
    setup_app = ctk.CTk()
    setup_app.title("DARX Secure Notebook - Initial Setup")
    center_window(setup_app, 450, 350)
    setup_app.resizable(False, False)
    setup_app.attributes("-topmost", True)

    frame = ctk.CTkFrame(master=setup_app, corner_radius=8)
    frame.pack(pady=20, padx=20, fill="both", expand=True)

    title_label = ctk.CTkLabel(master=frame, text="Welcome! Set Your Master Password", font=cfg.TITLE_FONT)
    title_label.pack(pady=(15, 5))
    info_label = ctk.CTkLabel(master=frame, text="This password protects your real notes and settings.",
                              font=cfg.APP_FONT, wraplength=380, text_color="gray")
    info_label.pack(pady=(0, 20))

    pass1_label = ctk.CTkLabel(master=frame, text="New Master Password:", font=cfg.APP_FONT)
    pass1_label.pack(pady=(5, 0), padx=20, anchor='w')
    pass1_entry = ctk.CTkEntry(master=frame, show="*", width=300, font=cfg.APP_FONT, corner_radius=6)
    pass1_entry.pack(pady=(0, 10), padx=20)
    pass1_entry.focus()

    pass2_label = ctk.CTkLabel(master=frame, text="Confirm Master Password:", font=cfg.APP_FONT)
    pass2_label.pack(pady=(5, 0), padx=20, anchor='w')
    pass2_entry = ctk.CTkEntry(master=frame, show="*", width=300, font=cfg.APP_FONT, corner_radius=6)
    pass2_entry.pack(pady=(0, 15), padx=20)

    setup_button = ctk.CTkButton(master=frame, text="Set Password & Initialize", font=cfg.BUTTON_FONT, width=200,
                                 corner_radius=6,
                                 command=lambda: setup_new_password(pass1_entry, pass2_entry, setup_app))
    setup_button.pack(pady=(10, 20))

    pass2_entry.bind('<Return>', lambda event=None: setup_button.invoke())
    setup_app.protocol("WM_DELETE_WINDOW", setup_app.quit)

    setup_app.mainloop()
