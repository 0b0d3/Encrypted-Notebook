# -*- coding: utf-8 -*-
"""
Central configuration: constants, paths, fonts, and global state.
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any, List

import customtkinter as ctk
from customtkinter import CTkImage
from argon2 import PasswordHasher
from PIL import Image

# --- Application Data Paths ---
APP_DATA_DIR = Path(
    os.getenv("LOCALAPPDATA", ".")) / "DARXNoteApp"
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

FAKE_CONFIG_FILE = APP_DATA_DIR / "sync_user_profile.enc"
CONFIG_FILE = APP_DATA_DIR / "darx_secure_notebook_config.enc"
NOTES_FILE = APP_DATA_DIR / "darx_notes_storage.enc"
FAKE_NOTES_FILE = APP_DATA_DIR / "notes_archive_2023.enc"
MEDIA_FOLDER = APP_DATA_DIR / "darx_media_vault"
FAKE_MEDIA_FOLDER = APP_DATA_DIR / "assets_archive_old"
ATTEMPTS_FILE = APP_DATA_DIR / "darx_login_attempts.json"
LOGIN_ATTEMPTS_FILE = APP_DATA_DIR / "darx_login_attempts_log.json"
SECURITY_LOG_FILE = APP_DATA_DIR / "darx_security_log.txt"

# --- Dynamic Config Encryption Key ---
dynamic_config_encryption_key_global: Optional[bytes] = None

# --- PIL Resampling Filter ---
try:
    resample_filter = Image.Resampling.LANCZOS
except AttributeError:
    resample_filter = Image.LANCZOS

# --- UI Settings / Fonts ---
APP_FONT = ("Arial", 14)
TEXT_FONT = ("Arial", 14)
BUTTON_FONT = ("Arial", 13, "bold")
TITLE_FONT = ("Arial", 16, "bold")
SIDEBAR_TITLE_FONT = ("Arial", 20, "bold")
SECTION_TITLE_FONT = ("Arial", 16, "bold")
SMALL_BUTTON_FONT = ("Arial", 11, "bold")
COUNTDOWN_FONT = ("Arial", 12)

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

# --- Thumbnail Settings ---
THUMBNAIL_WIDTH: int = 100
THUMBNAIL_HEIGHT: int = 100
THUMBNAIL_PLACEHOLDER: Optional[CTkImage] = None

# --- Security & Lockout Settings ---
MAX_FAILED_ATTEMPTS: int = 3
LOCKOUT_DURATION_SECONDS: int = 24 * 60 * 60  # 24 hours
WIPE_PASSWORD_TRIGGER = "!wipe!DARX!"

# --- Global Runtime State ---
current_master_key: Optional[bytes] = None
logged_in_user_mode: Optional[str] = None  # 'real', 'fake', or None
main_app_window: Optional[ctk.CTk] = None
current_note_in_editor: Dict[str, Any] = {"id": None, "title": None, "media_files": []}
ph: PasswordHasher = PasswordHasher()
config_data: Dict[str, Any] = {}

# Inactivity Timer Globals
inactivity_timer_id: Optional[str] = None
countdown_label: Optional[ctk.CTkLabel] = None
countdown_timer_id: Optional[str] = None
countdown_seconds_remaining: int = 15 * 60

# Animation Globals
notes_view_frame: Optional[ctk.CTkFrame] = None
settings_view_frame: Optional[ctk.CTkFrame] = None
current_active_view: Optional[str] = None
is_animating: bool = False
sidebar_buttons: Dict[str, ctk.CTkButton] = {}
