# -*- coding: utf-8 -*-
"""
Security functions: logging, login attempts, lockout, kill switch, and self-wipe.
"""

import os
import sys
import json
import shutil
import time
import tkinter as tk
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple, Union
from pathlib import Path

import customtkinter as ctk
from tkinter import messagebox
from argon2.exceptions import VerifyMismatchError, HashingError

import config as cfg
from utils import trace
from crypto import save_config, load_config


# --- Security Logging ---

def log_security_event(message: str):
    """Logs a security-related event to the security log file."""
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        if cfg.APP_DATA_DIR.exists() and cfg.APP_DATA_DIR.is_dir():
            with open(cfg.SECURITY_LOG_FILE, "a", encoding='utf-8') as log_file:
                log_file.write(log_entry)
        else:
            print(f"Security Log (Dir Missing): {log_entry.strip()}")
        print(f"SECURITY LOG: {message}")
    except Exception as e:
        print(f"ERROR: Failed to write to security log '{cfg.SECURITY_LOG_FILE}': {e}")


# --- Login Attempt Tracking ---

def load_detailed_login_attempts() -> List[Dict[str, str]]:
    """Loads the detailed login attempt log."""
    if not cfg.LOGIN_ATTEMPTS_FILE.exists():
        return []
    try:
        with open(cfg.LOGIN_ATTEMPTS_FILE, "r", encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("log"), list):
                return data.get("log", [])
            else:
                print(f"WARNING: Invalid format found in {cfg.LOGIN_ATTEMPTS_FILE}. Returning empty log.")
                log_security_event(f"Detected invalid format in {cfg.LOGIN_ATTEMPTS_FILE}. Resetting it.")
                return []
    except json.JSONDecodeError:
        print(f"ERROR: Failed to decode JSON from {cfg.LOGIN_ATTEMPTS_FILE}. Assuming corrupt.")
        log_security_event(f"JSON decode error in {cfg.LOGIN_ATTEMPTS_FILE}. Might be corrupt.")
        return []
    except Exception as e:
        print(f"ERROR: Could not load detailed login attempts from {cfg.LOGIN_ATTEMPTS_FILE}: {e}")
        trace()
        return []


def save_detailed_login_attempt(status_note: str):
    """Adds an entry to the detailed login attempt log."""
    log = load_detailed_login_attempts()
    log.append({
        "time": datetime.now().isoformat(),
        "status": status_note
    })
    max_log_entries = 100
    if len(log) > max_log_entries:
        log = log[-max_log_entries:]

    temp_file = cfg.LOGIN_ATTEMPTS_FILE.with_suffix(".tmp")
    try:
        cfg.LOGIN_ATTEMPTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_file, "w", encoding='utf-8') as f:
            json.dump({"log": log}, f, indent=2)
        os.replace(temp_file, cfg.LOGIN_ATTEMPTS_FILE)
    except Exception as e:
        print(f"ERROR: Failed to save detailed login attempt log to {cfg.LOGIN_ATTEMPTS_FILE}: {e}")
        log_security_event(f"Failed to save login attempt log: {e}")
        trace()
    finally:
        if temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass


# --- Lockout State ---

def load_failed_attempts_state() -> Dict[str, Any]:
    """Loads the lockout state (count and timestamp)."""
    if cfg.ATTEMPTS_FILE.exists():
        try:
            with open(cfg.ATTEMPTS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict) and \
                        isinstance(data.get("count"), int) and \
                        isinstance(data.get("last_time"), (int, float)):
                    return data
                else:
                    print(f"WARNING: Invalid format in {cfg.ATTEMPTS_FILE}. Resetting state.")
                    log_security_event(f"Invalid format in lockout state file {cfg.ATTEMPTS_FILE}. Resetting.")
                    return {"count": 0, "last_time": 0}
        except json.JSONDecodeError:
            print(f"ERROR: Failed to decode JSON from {cfg.ATTEMPTS_FILE}. Resetting state.")
            log_security_event(f"JSON decode error in {cfg.ATTEMPTS_FILE}. Resetting state.")
            return {"count": 0, "last_time": 0}
        except Exception as e:
            print(f"ERROR loading lockout state {cfg.ATTEMPTS_FILE}: {e}")
            trace()
            return {"count": 0, "last_time": 0}
    else:
        return {"count": 0, "last_time": 0}


def save_failed_attempts_state(count: int, last_time: float):
    """Saves the lockout state (count and timestamp)."""
    temp_file = cfg.ATTEMPTS_FILE.with_suffix(".tmp")
    try:
        cfg.ATTEMPTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump({"count": count, "last_time": last_time}, f)
        os.replace(temp_file, cfg.ATTEMPTS_FILE)
    except Exception as e:
        print(f"ERROR: Could not save lockout state to {cfg.ATTEMPTS_FILE}: {e}")
        log_security_event(f"Failed to save lockout state: {e}")
        trace()
    finally:
        if temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass


def reset_failed_attempts_state():
    """Resets the lockout counter and timestamp."""
    print("DEBUG: Resetting failed login attempt state.")
    save_failed_attempts_state(0, 0)


def is_locked_out() -> Tuple[bool, int]:
    """Checks if the user is currently locked out and returns lockout status and remaining minutes."""
    data = load_failed_attempts_state()
    if data["count"] >= cfg.MAX_FAILED_ATTEMPTS:
        elapsed = time.time() - data["last_time"]
        if elapsed < cfg.LOCKOUT_DURATION_SECONDS:
            remaining_seconds = cfg.LOCKOUT_DURATION_SECONDS - elapsed
            remaining_minutes = max(0, int(remaining_seconds // 60))
            print(f"DEBUG: Account locked out. {remaining_minutes} minutes remaining.")
            return True, remaining_minutes
        else:
            print(f"DEBUG: Lockout period expired ({elapsed}s elapsed).")
            reset_failed_attempts_state()
            return False, 0
    return False, 0


# --- Self-Wipe ---

def clear_everything():
    """Emergency function to delete all application data. Irreversible and fast."""
    print("!!! SELF-WIPE SEQUENCE INITIATED !!!")
    log_security_event("!!! SELF-WIPE TRIGGERED: Attempting to clear all application data. !!!")

    if cfg.main_app_window and cfg.main_app_window.winfo_exists():
        try:
            print("SELF-WIPE: Attempting to destroy main application window...")
            cfg.main_app_window.destroy()
        except Exception as e:
            print(f"SELF-WIPE: Warning - Could not destroy main window during wipe: {e}")
        finally:
            cfg.main_app_window = None

    print(f"SELF-WIPE: Preparing to delete application data directory: {cfg.APP_DATA_DIR}")
    if cfg.APP_DATA_DIR.exists():
        try:
            shutil.rmtree(cfg.APP_DATA_DIR)
            print(f"SELF-WIPE: Successfully removed application data directory: {cfg.APP_DATA_DIR}")
            log_security_event(
                f"SELF-WIPE: Application data directory {cfg.APP_DATA_DIR} and its contents have been deleted.")
        except Exception as e:
            print(f"SELF-WIPE: CRITICAL ERROR during deletion of {cfg.APP_DATA_DIR}: {e}")
            log_security_event(f"SELF-WIPE: CRITICAL ERROR during data deletion of {cfg.APP_DATA_DIR}: {e}")
            trace()
    else:
        print(f"SELF-WIPE: Application data directory {cfg.APP_DATA_DIR} not found. Nothing to clear.")
        log_security_event("SELF-WIPE: Data directory not found, no data cleared.")

    try:
        final_msg_root = tk.Tk()
        final_msg_root.withdraw()
        messagebox.showinfo(
            "Self-Wipe Complete",
            "All application data has been cleared.\nThe application will now exit.",
            parent=None
        )
        final_msg_root.destroy()
    except Exception as msg_e:
        print(f"SELF-WIPE: Error displaying final message: {msg_e}")

    print("SELF-WIPE: Forcing application exit.")
    os._exit(0)


# --- Kill Switch ---

def activate_kill_switch():
    """Initiates the kill switch sequence after PIN verification."""
    print("DEBUG: Kill Switch activation initiated by user.")
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists():
        print("ERROR: Cannot prompt for PIN, main application window is not available.")
        return

    if not cfg.config_data:
        messagebox.showerror("Error", "Configuration data missing.", parent=cfg.main_app_window)
        return
    pin_hash = cfg.config_data.get("pin_hash")

    if not pin_hash:
        messagebox.showwarning("PIN Not Set", "The Kill Switch PIN has not been set up in Settings.\nCannot activate.",
                               parent=cfg.main_app_window)
        log_security_event("Kill Switch activation aborted - PIN not set.")
        return

    from tkinter import simpledialog
    entered_pin = simpledialog.askstring("Confirm Destruction Sequence",
                                         "DANGER ZONE!\nEnter the 4-digit KILL SWITCH PIN to proceed:",
                                         show='*', parent=cfg.main_app_window)
    if entered_pin is None:
        print("DEBUG: Kill Switch PIN entry cancelled.")
        return

    if not entered_pin.isdigit() or len(entered_pin) != 4:
        messagebox.showerror("Invalid PIN Format", "PIN must be exactly 4 digits (0-9). Destruction aborted.",
                             parent=cfg.main_app_window)
        log_security_event("Kill Switch aborted - Invalid PIN format entered.")
        return

    try:
        cfg.ph.verify(pin_hash, entered_pin)
        print("DEBUG: Kill Switch PIN verified successfully.")
        log_security_event("Kill Switch PIN verified.")

        confirm = messagebox.askyesno(
            "FINAL WARNING - IRREVERSIBLE ACTION!",
            "This will permanently and irrevocably delete:\n\n"
            "  - ALL REAL Notes & Content\n"
            "  - ALL REAL Media Files (Images/PDFs)\n"
            "  - The Main Application Configuration\n\n"
            "Decoy/Fake data will NOT be affected.\n"
            "THIS CANNOT BE UNDONE. ARE YOU ABSOLUTELY SURE?",
            icon='error', default='no',
            parent=cfg.main_app_window)

        if confirm:
            print("INFO: User confirmed final destruction.")
            log_security_event("Kill Switch final confirmation received. Proceeding with destruction.")
            perform_kill_everything()
        else:
            messagebox.showinfo("Cancelled", "Data destruction sequence aborted by user.", parent=cfg.main_app_window)
            print("DEBUG: Kill Switch action cancelled by user at final confirmation.")
            log_security_event("Kill Switch sequence aborted by user at final prompt.")

    except VerifyMismatchError:
        messagebox.showerror("Incorrect PIN", "The Kill Switch PIN is incorrect. Destruction sequence aborted.",
                             parent=cfg.main_app_window)
        print("DEBUG: Incorrect Kill Switch PIN entered.")
        log_security_event("Kill Switch aborted - Incorrect PIN entered.")
    except HashingError as e_pin_verify:
        print(f"ERROR verifying PIN hash: {e_pin_verify}")
        trace()
        log_security_event(f"PIN hash verification error: {e_pin_verify}")
        messagebox.showerror("PIN Verification Error",
                             f"Error during PIN verification process:\n{e_pin_verify}\nConfiguration might be corrupt.",
                             parent=cfg.main_app_window)
    except Exception as e:
        print(f"Unexpected error during PIN verification: {e}")
        trace()
        log_security_event(f"Unexpected error during PIN verification: {e}")
        messagebox.showerror("PIN Error", f"An unexpected error occurred while checking the PIN:\n{e}",
                             parent=cfg.main_app_window)


def perform_kill_everything():
    """Performs the actual deletion of real notes, media, and config."""
    print("!!! KILL SWITCH EXECUTION: OBLITERATING REAL DATA AND CONFIG !!!")
    log_security_event("!!! KILL SWITCH EXECUTION STARTED (Selective real data) !!!")
    deleted_items: List[str] = []
    errors: List[str] = []

    cfg.dynamic_config_encryption_key_global = None
    cfg.current_master_key = None

    if cfg.main_app_window and cfg.main_app_window.winfo_exists():
        try:
            print("DEBUG: Kill Switch - Forcibly destroying main application window...")
            cfg.main_app_window.destroy()
            cfg.main_app_window = None
        except Exception as e:
            print(f"Warning: Could not destroy main window during kill switch: {e}")

    files_to_delete: List[Path] = [cfg.CONFIG_FILE, cfg.NOTES_FILE]
    folders_to_delete: List[Path] = [cfg.MEDIA_FOLDER]

    print("DEBUG: Deleting target files...")
    for f_path in files_to_delete:
        target_name = f_path.name
        try:
            if f_path.is_file():
                f_path.unlink()
                deleted_items.append(f"File: {target_name}")
                print(f"  Deleted File: {f_path}")
                log_security_event(f"Kill Switch deleted file: {target_name}")
            elif f_path.exists():
                errors.append(f"Path exists but is not a file: {target_name}")
                print(f"  Skipped (not a file): {f_path}")
                log_security_event(f"Kill Switch skipped non-file target: {target_name}")
            else:
                print(f"  - File not found (already gone?): {f_path}")
        except OSError as e:
            err_msg = f"OS error deleting file {target_name}: {e}"
            errors.append(err_msg)
            print(f"  ERROR deleting file {f_path}: {e}")
            log_security_event(f"Kill Switch OS Error deleting file {target_name}: {e}")
        except Exception as e_gen:
            err_msg = f"Unexpected error deleting file {target_name}: {e_gen}"
            errors.append(err_msg)
            print(f"  UNEXPECTED error deleting file {f_path}: {e_gen}")
            log_security_event(f"Kill Switch unexpected error deleting file {target_name}: {e_gen}")
            trace()

    print("DEBUG: Deleting target folders...")
    for dir_path in folders_to_delete:
        target_name = dir_path.name
        try:
            if dir_path.is_dir():
                shutil.rmtree(dir_path)
                deleted_items.append(f"Folder: {target_name}")
                print(f"  Deleted Folder (and contents): {dir_path}")
                log_security_event(f"Kill Switch deleted folder: {target_name}")
            elif dir_path.exists():
                errors.append(f"Path exists but is not a folder: {target_name}")
                print(f"  Skipped (not a folder): {dir_path}")
                log_security_event(f"Kill Switch skipped non-folder target: {target_name}")
            else:
                print(f"  - Folder not found (already gone?): {dir_path}")
        except OSError as e:
            err_msg = f"OS error deleting folder {target_name}: {e}"
            errors.append(err_msg)
            print(f"  ERROR deleting folder {dir_path}: {e}")
            log_security_event(f"Kill Switch OS Error deleting folder {target_name}: {e}")
        except Exception as e_gen:
            err_msg = f"Unexpected error deleting folder {target_name}: {e_gen}"
            errors.append(err_msg)
            print(f"  UNEXPECTED error deleting folder {dir_path}: {e_gen}")
            log_security_event(f"Kill Switch unexpected error deleting folder {target_name}: {e_gen}")
            trace()

    summary = "DATA OBLITERATION SEQUENCE COMPLETE\n\nDeleted Items:\n"
    summary += ("\n".join(f"  - {i}" for i in deleted_items) if deleted_items else "  - None")
    if errors:
        summary += "\n\nErrors Encountered During Deletion:\n" + "\n".join(f"  - {err}" for err in errors)
    summary += "\n\nThe application must now exit forcefully."

    print(f"\n--- Kill Switch Execution Summary ---")
    print(summary)
    print("------------------------------------\n")
    log_security_event(f"!!! KILL SWITCH EXECUTION FINISHED - Deleted: {len(deleted_items)}, Errors: {len(errors)} !!!")

    try:
        final_msg_win = tk.Tk()
        final_msg_win.title("!! OBLITERATION COMPLETE !!")
        lines_count = 4 + len(deleted_items) + (len(errors) + 2 if errors else 0)
        msg_height = max(180, lines_count * 18)
        msg_width = 480

        screen_width = final_msg_win.winfo_screenwidth()
        screen_height = final_msg_win.winfo_screenheight()
        x = (screen_width / 2) - (msg_width / 2)
        y = (screen_height / 2) - (msg_height / 2)
        final_msg_win.geometry(f'{msg_width}x{msg_height}+{int(x)}+{int(y)}')

        final_msg_win.attributes('-topmost', True)
        final_msg_win.resizable(False, False)

        msg_font = ("Segoe UI", 10) if sys.platform == "win32" else ("Arial", 11)

        tk.Label(final_msg_win, text=summary, justify="left", padx=15, pady=15, font=msg_font).pack(expand=True,
                                                                                                    fill="both")
        force_exit = lambda: os._exit(1)
        ok_button = tk.Button(final_msg_win, text="EXIT NOW", command=force_exit, font=(msg_font[0], 11, "bold"),
                              width=15)
        ok_button.pack(pady=(0, 15))
        ok_button.focus_force()
        final_msg_win.grab_set()
        final_msg_win.protocol("WM_DELETE_WINDOW", force_exit)
        final_msg_win.after(20000, force_exit)
        final_msg_win.mainloop()

    except Exception as fm_err:
        print(f"ERROR: Could not display final kill switch message window: {fm_err}")
        trace()
        print("INFO: Exiting forcefully after kill switch (final message failed).")
        os._exit(1)

    print("INFO: Exiting forcefully after kill switch execution.")
    os._exit(1)


# --- Failed Login Log UI ---

def show_failed_login_attempts_log():
    """Displays the detailed failed login attempts log in a Toplevel window."""
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists():
        print("ERROR: Cannot show login log - main window missing.")
        return

    top_log_viewer: Optional[ctk.CTkToplevel] = None
    try:
        log_entries = load_detailed_login_attempts()

        history_text = ""
        if log_entries:
            for entry in reversed(log_entries):
                time_str = entry.get('time', 'Unknown Time')
                try:
                    dt_obj = datetime.fromisoformat(time_str)
                    time_formatted = dt_obj.strftime("%Y-%m-%d %I:%M:%S %p")
                except ValueError:
                    time_formatted = time_str
                status = entry.get('status', 'Unknown Status')
                history_text += f"{time_formatted} - {status}\n"
        else:
            history_text = "(No failed login attempts recorded yet.)"

        top_log_viewer = ctk.CTkToplevel(cfg.main_app_window)
        top_log_viewer.title("Failed Login Attempts Log")
        from utils import center_window
        center_window(top_log_viewer, 650, 450)
        top_log_viewer.attributes("-topmost", True)
        top_log_viewer.transient(cfg.main_app_window)
        top_log_viewer.grab_set()

        frame = ctk.CTkFrame(top_log_viewer, corner_radius=6)
        frame.pack(expand=True, fill="both", padx=15, pady=15)

        label = ctk.CTkLabel(frame, text="Login Security History", font=cfg.SECTION_TITLE_FONT)
        label.pack(pady=(10, 10))

        textbox = ctk.CTkTextbox(frame, wrap="word", font=("Consolas", 12),
                                 height=280, border_width=1, corner_radius=4)
        textbox.pack(expand=True, fill="both", padx=10, pady=(0, 10))
        textbox.insert("1.0", history_text)
        textbox.configure(state="disabled")

        button_frame = ctk.CTkFrame(frame, fg_color="transparent")
        button_frame.pack(fill="x", padx=10, pady=(5, 10))
        button_frame.grid_columnconfigure(0, weight=1)
        button_frame.grid_columnconfigure(1, weight=1)

        clear_button = ctk.CTkButton(
            button_frame,
            text="Clear Log", height=30,
            font=cfg.BUTTON_FONT,
            fg_color="#B71C1C",
            hover_color="#D32F2F",
            command=lambda tb=textbox: clear_failed_login_log(parent_window=top_log_viewer, textbox_to_update=tb)
        )
        clear_button.grid(row=0, column=0, padx=(0, 5), sticky="ew")

        close_button = ctk.CTkButton(button_frame, text="Close", height=30, font=cfg.BUTTON_FONT,
                                     command=top_log_viewer.destroy)
        close_button.grid(row=0, column=1, padx=(5, 0), sticky="ew")

    except Exception as e:
        print(f"ERROR: Failed to display login attempts log: {e}")
        trace()
        messagebox.showerror(
            "Error",
            f"Failed to load or display the login attempts log:\n{e}",
            parent=cfg.main_app_window
        )
        if top_log_viewer and top_log_viewer.winfo_exists():
            try:
                top_log_viewer.destroy()
            except:
                pass


def clear_failed_login_log(parent_window: Optional[Union[ctk.CTk, tk.Toplevel]] = None,
                           textbox_to_update: Optional[ctk.CTkTextbox] = None):
    """Clears the detailed login log file and resets the lockout state."""
    print("DEBUG: Request to clear failed login log and lockout state.")

    if not cfg.LOGIN_ATTEMPTS_FILE.exists() and not cfg.ATTEMPTS_FILE.exists():
        messagebox.showinfo("Log Empty", "Login attempt log and lockout state are already clear.", parent=parent_window)
        return

    confirm = messagebox.askyesno(
        "Confirm Clear",
        "Are you sure you want to permanently clear the failed login attempt history AND reset the current lockout status?",
        icon='warning', default='no', parent=parent_window)

    if not confirm:
        print("DEBUG: Log clearing cancelled.")
        return

    log_cleared = False
    lockout_reset = False
    errors = []

    try:
        if cfg.LOGIN_ATTEMPTS_FILE.exists():
            cfg.LOGIN_ATTEMPTS_FILE.unlink()
            log_cleared = True
            print(f"DEBUG: Deleted detailed login log: {cfg.LOGIN_ATTEMPTS_FILE}")
        else:
            log_cleared = True
    except OSError as e:
        errors.append(f"Failed to delete log file ({cfg.LOGIN_ATTEMPTS_FILE.name}): {e}")
        print(f"ERROR: {errors[-1]}")
    except Exception as e:
        errors.append(f"Unexpected error deleting log file: {e}")
        print(f"ERROR: {errors[-1]}")
        trace()

    try:
        reset_failed_attempts_state()
        lockout_reset = True
        print(f"DEBUG: Reset lockout state file: {cfg.ATTEMPTS_FILE}")
    except Exception as e:
        errors.append(f"Failed to reset lockout state ({cfg.ATTEMPTS_FILE.name}): {e}")
        print(f"ERROR: {errors[-1]}")
        trace()

    if log_cleared and lockout_reset:
        log_security_event("Cleared failed login log and reset lockout state via Settings.")
        messagebox.showinfo("Log Cleared", "Login attempt log and lockout status have been cleared.",
                            parent=parent_window)
        if textbox_to_update and textbox_to_update.winfo_exists():
            try:
                textbox_to_update.configure(state="normal")
                textbox_to_update.delete("1.0", "end")
                textbox_to_update.insert("1.0", "(Log has been cleared.)")
                textbox_to_update.configure(state="disabled")
            except tk.TclError:
                print("Warning: TclError updating log textbox after clearing.")
    else:
        error_msg = "Errors occurred while clearing:\n" + "\n".join([f"- {e}" for e in errors])
        log_security_event(f"Error clearing login log/state: {errors}")
        messagebox.showerror("Clear Failed", error_msg, parent=parent_window)
