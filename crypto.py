# -*- coding: utf-8 -*-
"""
Encryption, decryption, key derivation, and config load/save.
"""

import os
import json
import hashlib
import base64
from pathlib import Path
from typing import Optional, Dict, Any

from cryptography.fernet import Fernet, InvalidToken
from tkinter import messagebox

import config as cfg
from utils import trace


def xor_cipher(data_bytes: bytes, key_bytes: bytes) -> bytes:
    """Simple XOR cipher for basic obfuscation (used for config)."""
    if not key_bytes:
        raise ValueError("XOR key cannot be empty.")
    if not data_bytes:
        return b''
    key_len = len(key_bytes)
    return bytes(data_bytes[i] ^ key_bytes[i % key_len] for i in range(len(data_bytes)))


def derive_config_encryption_key(password: str) -> bytes:
    """Derives a 32-byte config encryption key from a password using SHA-256 and a unique salt."""
    config_specific_salt = b"D@RXN0t3_C0nF1g_EncRyPt10n_S@lt_v1.0!"
    salted_password_bytes = config_specific_salt + password.encode('utf-8')
    hashed_value = hashlib.sha256(salted_password_bytes).digest()
    return hashed_value


def derive_key_from_password(password: str) -> bytes:
    """Derives a Fernet-compatible key from a user password using SHA256."""
    hashed_pw = hashlib.sha256(password.encode('utf-8')).digest()
    key = base64.urlsafe_b64encode(hashed_pw)
    return key


def encrypt_data(data_bytes: bytes, key: bytes) -> bytes:
    """Encrypts data using Fernet with the derived key."""
    if not key:
        raise ValueError("Encryption key is missing or invalid.")
    try:
        f = Fernet(key)
        return f.encrypt(data_bytes)
    except Exception as e:
        print(f"ERROR: Encryption failed. {type(e).__name__}: {e}")
        trace()
        raise ValueError(f"Encryption failed: {e}")


def decrypt_data(encrypted_data: bytes, key: bytes) -> bytes:
    """Decrypts data using Fernet with the derived key."""
    if not key:
        raise ValueError("Decryption key is missing or invalid.")
    if not encrypted_data:
        raise ValueError("Cannot decrypt empty data.")
    try:
        f = Fernet(key)
        return f.decrypt(encrypted_data)
    except InvalidToken:
        print("ERROR: Decryption failed - Invalid Token (Wrong Key or Corrupted Data).")
        raise ValueError("Decryption failed: Invalid token or key.")
    except Exception as e:
        print(f"ERROR: Unexpected decryption error. {type(e).__name__}: {e}")
        trace()
        raise ValueError(f"Unexpected decryption issue: {e}")


def save_config(data: Dict[str, Any], protection_key: bytes, config_path: Path = None):
    """Saves the configuration dictionary to the encrypted file using the provided protection_key."""
    if config_path is None:
        config_path = cfg.CONFIG_FILE

    if not protection_key:
        print("CRITICAL: Attempted to save config without a protection key.")
        from security import log_security_event
        log_security_event("CRITICAL: Config save aborted - no protection key provided.")
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Config Save Error", "Internal error: Missing key for saving settings.",
                                 parent=cfg.main_app_window)
        return

    temp_file = config_path.with_suffix(".tmp")
    try:
        json_data = json.dumps(data, indent=2).encode('utf-8')
        encrypted_data = xor_cipher(json_data, protection_key)

        cfg.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_file, 'wb') as f:
            f.write(encrypted_data)
        os.replace(temp_file, config_path)
        print("DEBUG: Configuration saved successfully.")
    except (TypeError, ValueError) as json_err:
        print(f"CRITICAL Error serializing config data: {type(json_err).__name__}: {json_err}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Config Save Error", f"Internal error preparing settings for saving:\n{json_err}",
                                 parent=cfg.main_app_window)
    except Exception as e:
        print(f"CRITICAL Error saving config: {type(e).__name__}: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Config Save Error", f"Failed to save settings:\n{e}", parent=cfg.main_app_window)
        else:
            print("ERROR: Cannot show config save error messagebox, main window not available.")
    finally:
        if temp_file.exists():
            try:
                temp_file.unlink()
                print("DEBUG: Cleaned temporary config file.")
            except OSError as rm_err:
                print(f"Warning: Could not remove temporary config file {temp_file}: {rm_err}")


def load_config(protection_key: Optional[bytes], config_path: Path = None) -> Optional[Dict[str, Any]]:
    """Loads the configuration dictionary from the encrypted file using the provided protection_key."""
    if config_path is None:
        config_path = cfg.CONFIG_FILE

    if not config_path.exists():
        print(f"INFO: Config file '{config_path}' not found. Assuming first run or reset.")
        return None

    if protection_key is None:
        print("DEBUG: load_config called without a protection key. Cannot decrypt. Returning None.")
        return None

    try:
        print(f"DEBUG: Reading config from '{config_path}' with provided key.")
        with open(config_path, 'rb') as f:
            encrypted_data = f.read()

        if not encrypted_data:
            print("WARNING: Config file is empty. Consider it non-existent or corrupt.")
            from security import log_security_event
            log_security_event(f"Empty config file {config_path} encountered during load.")
            return None

        try:
            decrypted_data = xor_cipher(encrypted_data, protection_key)
        except Exception as xor_error:
            print(f"ERROR: Decryption failed with XOR cipher: {xor_error}")
            from security import log_security_event
            log_security_event(f"Decryption failure for file {config_path}: {xor_error}")
            return None

        def is_valid_utf8(data: bytes) -> bool:
            try:
                data.decode('utf-8')
                return True
            except UnicodeDecodeError:
                return False

        if not is_valid_utf8(decrypted_data):
            print("ERROR: Decrypted data is not valid UTF-8.")
            from security import log_security_event
            log_security_event(f"Decryption produced invalid UTF-8 for file {config_path}. Possible key mismatch or corruption.")
            return None

        try:
            config = json.loads(decrypted_data.decode('utf-8'))
            print("DEBUG: Config loaded and decoded successfully.")
            if not isinstance(config, dict):
                print(f"ERROR: Config data loaded is not a dictionary (Type: {type(config)}).")
                from security import log_security_event
                log_security_event(f"Corrupt config file {config_path} (not a dict). Wrong key or actual corruption.")
                return None
            return config
        except json.JSONDecodeError as decode_err:
            print(f"ERROR: Config JSON decode failed: {decode_err}.")
            from security import log_security_event
            log_security_event(f"Config decode error ({decode_err}). File: {config_path}")
            trace()
            return None

    except FileNotFoundError:
        print(f"ERROR: Config file vanished during read attempt: '{config_path}'.")
        return None
    except ValueError as val_err:
        print(f"ERROR: Value error during config load (problem with key?): {val_err}")
        trace()
        return None
    except Exception as e:
        print(f"ERROR: Unexpected error loading config: {type(e).__name__}: {e}.")
        from security import log_security_event
        log_security_event(f"Unexpected error loading {config_path} ({e}).")
        trace()
        return None
