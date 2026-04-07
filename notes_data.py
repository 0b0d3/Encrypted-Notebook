# -*- coding: utf-8 -*-
"""
Note CRUD operations: load, save, create, delete, export notes data.
"""

import os
import json
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, List

import customtkinter as ctk
from tkinter import messagebox, simpledialog, filedialog
from cryptography.fernet import InvalidToken

import config as cfg
from utils import trace
from crypto import encrypt_data, decrypt_data
from security import log_security_event


def load_notes_data() -> Optional[List[Dict[str, Any]]]:
    """Loads, decrypts, and validates the main notes data."""
    print(f"DEBUG: Attempting to load real notes from '{cfg.NOTES_FILE}'")
    if not cfg.NOTES_FILE.exists():
        print("INFO: Notes file not found. Returning empty list.")
        return []

    if not cfg.current_master_key:
        print("CRITICAL ERROR: Master key is missing. Cannot decrypt notes.")
        log_security_event("Attempt to load notes without master key.")
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Key Error", "Master key is missing. Cannot load notes.", parent=cfg.main_app_window)
        return None

    try:
        with open(cfg.NOTES_FILE, 'rb') as f:
            encrypted_data = f.read()
        if not encrypted_data:
            print("DEBUG: Notes file is empty. Returning empty list.")
            return []

        decrypted_bytes = decrypt_data(encrypted_data, cfg.current_master_key)
        notes_raw = json.loads(decrypted_bytes.decode('utf-8'))

        if not isinstance(notes_raw, list):
            print(f"ERROR: Notes data loaded is not a list (Type: {type(notes_raw)}). File might be corrupt.")
            log_security_event(f"Notes file {cfg.NOTES_FILE} corrupt (not a list).")
            if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                messagebox.showerror("Load Error",
                                     "Notes file structure is invalid (expected a list).\nData might be corrupt.",
                                     parent=cfg.main_app_window)
            return None

        cleaned_notes: List[Dict[str, Any]] = []
        needs_resave = False
        for i, note_item in enumerate(notes_raw):
            if isinstance(note_item, dict):
                if 'id' not in note_item or not note_item['id']:
                    note_item['id'] = str(uuid.uuid4())
                    print(f"WARN: Note at index {i} missing ID. Generated new one: {note_item['id']}")
                    needs_resave = True
                if 'title' not in note_item: note_item['title'] = ""
                if 'content' not in note_item: note_item['content'] = ""

                if 'media_files' not in note_item or not isinstance(note_item['media_files'], list):
                    note_item['media_files'] = []
                    needs_resave = True

                valid_media: List[Dict[str, str]] = []
                media_changed = False
                for media_item in note_item['media_files']:
                    if isinstance(media_item, dict) and \
                            'stored_name' in media_item and \
                            'original_name' in media_item:
                        if 'type' not in media_item or media_item['type'] not in ['image', 'pdf']:
                            media_item['type'] = 'image'
                            media_changed = True
                        valid_media.append(media_item)
                    else:
                        print(f"WARN: Skipping invalid media item in note '{note_item.get('title', 'Untitled')}': {media_item}")
                        media_changed = True

                if media_changed:
                    note_item['media_files'] = valid_media
                    needs_resave = True
                cleaned_notes.append(note_item)
            else:
                print(f"WARN: Skipping non-dictionary item found in notes list at index {i}: {note_item}")
                needs_resave = True
        print(f"DEBUG: Notes loaded successfully ({len(cleaned_notes)} notes validated).")
        return cleaned_notes

    except (ValueError, InvalidToken) as e:
        print(f"ERROR loading/decrypting notes: {e}")
        log_security_event(f"Failed to load/decrypt notes {cfg.NOTES_FILE}: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Notes Load Error",
                                 f"Failed to load or decrypt notes:\n{e}\n(Wrong password or file corruption)",
                                 parent=cfg.main_app_window)
        return None
    except json.JSONDecodeError as e:
        print(f"ERROR parsing notes JSON data: {e}. File is likely corrupt.")
        log_security_event(f"Notes file {cfg.NOTES_FILE} corrupt (JSON decode error).")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Notes Load Error (JSON)", f"Notes file structure is corrupt and cannot be read:\n{e}",
                                 parent=cfg.main_app_window)
        return None
    except Exception as e:
        print(f"ERROR unexpected error loading notes: {e}")
        log_security_event(f"Unexpected error loading notes {cfg.NOTES_FILE}: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Notes Load Error", f"An unexpected error occurred while loading notes:\n{e}",
                                 parent=cfg.main_app_window)
        return None


def save_notes_data(notes_list: List[Dict[str, Any]]):
    """Validates, encrypts, and saves the main notes data atomically."""
    if not isinstance(notes_list, list):
        raise TypeError("Invalid data type provided to save_notes_data. Expected list.")
    if not cfg.current_master_key:
        log_security_event("Attempt to save notes without master key.")
        raise ValueError("Cannot save notes: Master key is missing.")

    print(f"DEBUG: Preparing to save {len(notes_list)} real notes to '{cfg.NOTES_FILE}'")
    temp_file = cfg.NOTES_FILE.with_suffix(".tmp")

    try:
        validated_notes_list = []
        for note in notes_list:
            if isinstance(note, dict):
                note.setdefault('id', str(uuid.uuid4()))
                note.setdefault('title', "")
                note.setdefault('content', "")
                note.setdefault('media_files', [])
                valid_media = []
                if isinstance(note['media_files'], list):
                    for item in note['media_files']:
                        if isinstance(item, dict) and 'stored_name' in item and 'original_name' in item:
                            item.setdefault('type', 'image')
                            valid_media.append(item)
                        else:
                            print(f"WARN: Skipping invalid media item during save in note '{note.get('id')}': {item}")
                note['media_files'] = valid_media
                validated_notes_list.append(note)
            else:
                print(f"WARN: Non-dictionary item found during save, skipping: {note}")

        json_data_bytes = json.dumps(validated_notes_list, indent=2).encode('utf-8')
        encrypted_data = encrypt_data(json_data_bytes, cfg.current_master_key)

        cfg.NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_file, 'wb') as f:
            f.write(encrypted_data)
        os.replace(temp_file, cfg.NOTES_FILE)
        print(f"DEBUG: Notes data successfully saved ({len(validated_notes_list)} notes) to '{cfg.NOTES_FILE}'.")

    except (TypeError, ValueError) as json_err:
        print(f"CRITICAL ERROR: Failed to serialize notes data before saving: {json_err}")
        log_security_event(f"Notes save failed - JSON serialization error: {json_err}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Notes Save Failed", f"Internal error preparing notes data for saving:\n{json_err}",
                                 parent=cfg.main_app_window)
        raise
    except Exception as e:
        print(f"CRITICAL ERROR saving notes data: {type(e).__name__}: {e}")
        log_security_event(f"Notes save failed: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Notes Save Failed", f"Could not save notes data:\n{e}", parent=cfg.main_app_window)
        raise
    finally:
        if temp_file.exists():
            try:
                temp_file.unlink()
                print("DEBUG: Cleaned up temporary notes save file.")
            except OSError as rm_err:
                print(f"WARN: Could not remove temporary notes file {temp_file} after save attempt: {rm_err}")


def export_note_text(editor_textbox: ctk.CTkTextbox):
    """Exports the currently displayed text content to a file."""
    note_id = cfg.current_note_in_editor.get("id")
    note_title = cfg.current_note_in_editor.get("title", "Untitled Note")

    if not note_id:
        messagebox.showwarning("Export Error", "No note is currently selected to export.", parent=cfg.main_app_window)
        return

    if not editor_textbox or not editor_textbox.winfo_exists():
        print("ERROR: Cannot export text, editor textbox missing.")
        messagebox.showerror("Export Error", "Cannot access editor content.", parent=cfg.main_app_window)
        return

    content = editor_textbox.get("1.0", "end-1c")

    if not content:
        messagebox.showinfo("Export Info", "The current note has no text content to export.", parent=cfg.main_app_window)
        return

    safe_title = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in note_title).rstrip()
    default_filename = f"{safe_title[:50]}.txt"

    try:
        file_path = filedialog.asksaveasfilename(
            title="Export Note Text As...",
            defaultextension=".txt",
            initialfile=default_filename,
            filetypes=[("Text Documents", "*.txt"), ("All Files", "*.*")],
            parent=cfg.main_app_window
        )

        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"DEBUG: Note content exported to: {file_path}")
            messagebox.showinfo("Export Successful", f"Note text exported successfully to:\n{file_path}",
                                parent=cfg.main_app_window)
            log_security_event(f"Note '{note_title}' text content exported to {file_path}")
        else:
            print("DEBUG: Note text export cancelled by user.")

    except Exception as e:
        print(f"ERROR exporting note text: {e}")
        trace()
        messagebox.showerror("Export Failed", f"An error occurred while exporting the note:\n{e}",
                             parent=cfg.main_app_window)
