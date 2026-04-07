# -*- coding: utf-8 -*-
"""
Decoy/fake interface that opens when the user logs in with the fake password.
"""

import os
from typing import Optional

import customtkinter as ctk
from tkinter import messagebox

import config as cfg
from utils import trace, center_window
from crypto import encrypt_data, decrypt_data
from security import log_security_event
from cryptography.fernet import InvalidToken


def open_fake_interface():
    """Opens the simple decoy/fake note interface."""
    print("DEBUG: Entering Decoy Interface...")
    if cfg.logged_in_user_mode != 'fake':
        print("CRITICAL ERROR: Attempted to open decoy UI in non-fake mode!")
        log_security_event(f"Blocked decoy UI access attempt in invalid mode: '{cfg.logged_in_user_mode}'")
        messagebox.showerror("Access Denied", "Invalid session state for decoy interface.")
        return
    if not cfg.current_master_key:
        print("CRITICAL ERROR: Decoy key is missing! Cannot operate decoy interface.")
        log_security_event("Decoy key missing. Cannot open decoy interface.")
        messagebox.showerror("Internal Error", "Decoy security key is missing. Cannot proceed.")
        return

    print(f"DEBUG: Opening decoy interface. Notes file: {cfg.FAKE_NOTES_FILE}")

    try:
        cfg.FAKE_MEDIA_FOLDER.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"ERROR: Could not create/ensure decoy media folder '{cfg.FAKE_MEDIA_FOLDER}': {e}")
        log_security_event(f"Failed to create decoy folder {cfg.FAKE_MEDIA_FOLDER}: {e}")

    fake_app: Optional[ctk.CTk] = None
    status_label: Optional[ctk.CTkLabel] = None

    try:
        fake_app = ctk.CTk()
        fake_app.title("Work Planner")
        center_window(fake_app, 700, 500)
        fake_app.minsize(500, 300)

        fake_frame = ctk.CTkFrame(fake_app, corner_radius=6)
        fake_frame.pack(fill="both", expand=True, padx=10, pady=10)
        fake_frame.grid_rowconfigure(1, weight=1)
        fake_frame.grid_columnconfigure(0, weight=1)

        fake_label = ctk.CTkLabel(fake_frame, text="My Plans & Reminders", font=cfg.SECTION_TITLE_FONT)
        fake_label.grid(row=0, column=0, pady=(10, 10), sticky="ew")

        fake_text = ctk.CTkTextbox(fake_frame, font=cfg.APP_FONT, wrap="word",
                                   border_width=1, corner_radius=4)
        fake_text.grid(row=1, column=0, pady=(0, 10), padx=10, sticky="nsew")

        status_label = ctk.CTkLabel(fake_frame, text="", font=("Arial", 11), text_color="gray")
        status_label.grid(row=2, column=0, pady=(0, 5), padx=10, sticky="w")

        def load_fake_notes_content() -> str:
            print(f"DEBUG: Loading decoy notes from: '{cfg.FAKE_NOTES_FILE}'")
            if not cfg.FAKE_NOTES_FILE.exists():
                return "My Work Tasks:\n\n- Schedule client meeting\n- Prepare presentation slides\n- Respond to emails\n- Buy groceries\n\nPersonal:\n- Call Mom\n- Gym workout"
            try:
                with open(cfg.FAKE_NOTES_FILE, 'rb') as f:
                    encrypted_blob = f.read()
                if not encrypted_blob:
                    return "(Decoy notes file is empty)"
                if not cfg.current_master_key: raise ValueError("Decoy key missing!")
                decrypted_bytes = decrypt_data(encrypted_blob, cfg.current_master_key)
                return decrypted_bytes.decode('utf-8', errors='replace')
            except (ValueError, InvalidToken) as e:
                print(f"ERROR decrypting decoy notes: {e}")
                trace()
                log_security_event(f"Decryption error for decoy notes: {e}")
                return f"!! ERROR LOADING DECOY NOTES (Decryption Failed) !!\n\n{e}"
            except Exception as e:
                print(f"ERROR loading decoy notes: {e}")
                trace()
                log_security_event(f"Unexpected error loading decoy notes: {e}")
                return f"!! UNEXPECTED ERROR LOADING DECOY NOTES !!\n\n{e}"

        def save_fake_notes_content(content_str: str):
            nonlocal status_label
            print(f"DEBUG: Saving decoy notes to '{cfg.FAKE_NOTES_FILE}'")
            temp_file = cfg.FAKE_NOTES_FILE.with_suffix(".tmp")
            save_success = False
            try:
                if not cfg.current_master_key: raise ValueError("Decoy key missing for save!")
                content_bytes = content_str.encode('utf-8')
                encrypted_blob = encrypt_data(content_bytes, cfg.current_master_key)
                cfg.FAKE_NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
                with open(temp_file, 'wb') as f:
                    f.write(encrypted_blob)
                os.replace(temp_file, cfg.FAKE_NOTES_FILE)
                print("DEBUG: Decoy notes saved successfully.")
                save_success = True
            except Exception as e:
                print(f"ERROR saving decoy notes: {e}")
                trace()
                log_security_event(f"Failed to save decoy notes: {e}")
                if fake_app and fake_app.winfo_exists():
                    messagebox.showerror("Save Error", f"Could not save decoy notes:\n{e}", parent=fake_app)
            finally:
                if temp_file.exists():
                    try: temp_file.unlink()
                    except OSError: pass

                if fake_app and fake_app.winfo_exists() and status_label and status_label.winfo_exists():
                    if save_success:
                        status_label.configure(text="Notes saved.", text_color="gray")
                    else:
                        status_label.configure(text="Save failed!", text_color="red")

                    def clear_status():
                        if status_label and status_label.winfo_exists():
                            try: status_label.configure(text="")
                            except: pass

                    if fake_app.winfo_exists():
                        fake_app.after(4000, clear_status)

        initial_fake_content = load_fake_notes_content()
        fake_text.insert("1.0", initial_fake_content)

        button_frame = ctk.CTkFrame(fake_frame, fg_color="transparent")
        button_frame.grid(row=3, column=0, pady=(5, 10), padx=10, sticky="ew")
        button_frame.grid_columnconfigure((0, 2), weight=1)
        button_frame.grid_columnconfigure(1, weight=0)

        save_fake_button = ctk.CTkButton(button_frame, text="Save Notes", font=cfg.BUTTON_FONT, height=30,
                                         command=lambda: save_fake_notes_content(fake_text.get("1.0", "end-1c")))
        save_fake_button.grid(row=0, column=1, padx=5, sticky="ew")

        def on_fake_app_close():
            if fake_app:
                fake_app.destroy()

        fake_app.protocol("WM_DELETE_WINDOW", on_fake_app_close)
        fake_app.mainloop()

    except Exception as e_fake_ui:
        print(f"!! FATAL ERROR IN DECOY UI CREATION !!\n{type(e_fake_ui).__name__}: {e_fake_ui}")
        log_security_event(f"Fatal decoy UI error: {e_fake_ui}")
        trace()
        try:
            messagebox.showerror("Decoy Interface Error", f"A critical error occurred creating the decoy UI:\n{e_fake_ui}")
        except:
            pass
        if fake_app and isinstance(fake_app, ctk.CTk) and fake_app.winfo_exists():
            try: fake_app.destroy()
            except: pass

    finally:
        print("DEBUG: Cleaning up decoy interface state.")
        cfg.current_master_key = None
        cfg.logged_in_user_mode = None
