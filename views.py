# -*- coding: utf-8 -*-
"""
UI view builders: notes view, settings view, theme functions.
"""

import customtkinter as ctk
from tkinter import messagebox, simpledialog
from argon2.exceptions import VerifyMismatchError, HashingError

import config as cfg
from utils import trace
from crypto import save_config, load_config, derive_config_encryption_key
from security import log_security_event, show_failed_login_attempts_log, clear_failed_login_log
from notes_data import load_notes_data, save_notes_data, export_note_text
from media_manager import (refresh_media_display, add_media_to_note, delete_media_item)
from typing import Optional, Dict, Any, List


# --- Notes List & Editor Population ---

def load_notes_into_list(list_area_frame: ctk.CTkScrollableFrame,
                         editor_textbox: ctk.CTkTextbox,
                         list_container_frame: ctk.CTkFrame,
                         editor_container_frame: ctk.CTkFrame,
                         media_display_area: ctk.CTkScrollableFrame):
    """Loads notes from data and populates the list UI elements."""
    print("DEBUG: Populating notes list UI...")
    if not list_area_frame or not list_area_frame.winfo_exists() or \
            not list_container_frame or not list_container_frame.winfo_exists() or \
            not editor_container_frame or not editor_container_frame.winfo_exists() or \
            not media_display_area or not media_display_area.winfo_exists():
        print("ERROR: Required UI frames/areas are missing for notes list population.")
        return

    delete_button = getattr(list_container_frame, 'delete_button_ref', None)
    editor_title_label = getattr(editor_container_frame, 'editor_title_ref', None)
    save_button = getattr(editor_container_frame, 'save_button_ref', None)
    export_button = getattr(editor_container_frame, 'export_button_ref', None)
    add_media_button = getattr(editor_container_frame, 'add_media_button_ref', None)

    for widget in list_area_frame.winfo_children():
        widget.destroy()

    notes_data = load_notes_data()

    if notes_data is None:
        ctk.CTkLabel(list_area_frame, text="! Error Loading Notes !", text_color="orange", font=cfg.APP_FONT).pack(pady=20)
        if editor_title_label and editor_title_label.winfo_exists(): editor_title_label.configure(text="Error Loading Notes")
        if editor_textbox and editor_textbox.winfo_exists(): editor_textbox.delete("1.0", "end"); editor_textbox.configure(state="disabled")
        if media_display_area and media_display_area.winfo_exists():
            for w in media_display_area.winfo_children(): w.destroy()
            ctk.CTkLabel(media_display_area, text="(Error)", text_color="orange").pack(pady=10)
        if delete_button and delete_button.winfo_exists(): delete_button.configure(state="disabled")
        if save_button and save_button.winfo_exists(): save_button.configure(state="disabled")
        if export_button and export_button.winfo_exists(): export_button.configure(state="disabled")
        if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="disabled")
        cfg.current_note_in_editor = {"id": None, "title": None, "media_files": []}
        return

    elif not notes_data:
        ctk.CTkLabel(list_area_frame, text="(No notes yet)", text_color="gray", font=cfg.APP_FONT).pack(pady=20)
        if editor_title_label and editor_title_label.winfo_exists(): editor_title_label.configure(text="No Notes Found")
        if editor_textbox and editor_textbox.winfo_exists(): editor_textbox.delete("1.0", "end"); editor_textbox.configure(state="disabled")
        if media_display_area and media_display_area.winfo_exists():
            for w in media_display_area.winfo_children(): w.destroy()
            ctk.CTkLabel(media_display_area, text="(No notes exist)", text_color="gray").pack(pady=10)
        if delete_button and delete_button.winfo_exists(): delete_button.configure(state="disabled")
        if save_button and save_button.winfo_exists(): save_button.configure(state="disabled")
        if export_button and export_button.winfo_exists(): export_button.configure(state="disabled")
        if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="disabled")
        return

    try:
        notes_data.sort(key=lambda x: str(x.get('title', '')).strip().lower())
    except Exception as sort_e:
        print(f"WARN: Failed to sort notes list by title: {sort_e}")

    title_char_limit = 30
    for note in notes_data:
        note_id = note.get("id")
        note_title = note.get("title", "Untitled")

        if not note_id:
            print(f"WARN: Skipping note with missing ID during list population: {note}")
            continue

        display_title = note_title.strip()
        if not display_title: display_title = "(Untitled Note)"
        if len(display_title) > title_char_limit:
            display_title = display_title[:title_char_limit] + "..."

        note_button = ctk.CTkButton(list_area_frame, text=display_title, font=cfg.APP_FONT, anchor="w",
                                    height=26,
                                    command=lambda nid=note_id, ntitle=note_title,
                                                   lc=list_container_frame, edc=editor_container_frame,
                                                   md=media_display_area:
                                    load_note_into_editor(nid, ntitle, editor_textbox, lc, edc, md))
        note_button.pack(fill="x", padx=5, pady=(1, 1))

    print(f"DEBUG: Notes list UI populated with {len(notes_data)} notes.")


def load_note_into_editor(note_id: str, note_title: str,
                          editor_textbox: ctk.CTkTextbox,
                          list_container_frame: ctk.CTkFrame,
                          editor_container_frame: ctk.CTkFrame,
                          media_display_area: ctk.CTkScrollableFrame):
    """Loads the content and media of a specific note into the editor and media areas."""
    import tkinter as tk
    print(f"DEBUG: Request to load note into editor: ID='{note_id}'")

    if not editor_textbox or not editor_textbox.winfo_exists(): print("ERROR: Editor textbox missing."); return
    if not editor_container_frame or not editor_container_frame.winfo_exists(): print("ERROR: Editor container missing."); return
    if not list_container_frame or not list_container_frame.winfo_exists(): print("ERROR: List container missing."); return
    if not media_display_area or not media_display_area.winfo_exists(): print("ERROR: Media area missing."); return

    delete_button = getattr(list_container_frame, 'delete_button_ref', None)
    editor_title_label = getattr(editor_container_frame, 'editor_title_ref', None)
    save_button = getattr(editor_container_frame, 'save_button_ref', None)
    export_button = getattr(editor_container_frame, 'export_button_ref', None)
    add_media_button = getattr(editor_container_frame, 'add_media_button_ref', None)

    notes_data = load_notes_data()

    if notes_data is None:
        if editor_textbox.winfo_exists(): editor_textbox.delete("1.0", "end"); editor_textbox.configure(state="disabled")
        if media_display_area.winfo_exists():
            for w in media_display_area.winfo_children(): w.destroy()
            ctk.CTkLabel(media_display_area, text="(Error loading notes)", text_color="orange").pack(pady=10)
        if editor_title_label and editor_title_label.winfo_exists(): editor_title_label.configure(text="Error Loading Data")
        if delete_button and delete_button.winfo_exists(): delete_button.configure(state="disabled")
        if save_button and save_button.winfo_exists(): save_button.configure(state="disabled")
        if export_button and export_button.winfo_exists(): export_button.configure(state="disabled")
        if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="disabled")
        cfg.current_note_in_editor = {"id": None, "title": None, "media_files": []}
        return

    selected_note_data: Optional[Dict[str, Any]] = None
    for note in notes_data:
        if note.get("id") == note_id:
            selected_note_data = note
            break

    if selected_note_data:
        actual_title = selected_note_data.get("title", "(Untitled)")
        note_content = selected_note_data.get("content", "")
        note_media = selected_note_data.get("media_files", [])

        cfg.current_note_in_editor = {"id": note_id, "title": actual_title, "media_files": list(note_media)}
        print(f"DEBUG: Found note ID {note_id}. Title: '{actual_title}', Content Len: {len(note_content)}, Media Items: {len(note_media)}")

        if editor_title_label and editor_title_label.winfo_exists():
            max_title_len = 45
            display_title = actual_title.strip() or "(Untitled Note)"
            if len(display_title) > max_title_len: display_title = display_title[:max_title_len] + "..."
            editor_title_label.configure(text=f"Editing: {display_title}")

        if editor_textbox.winfo_exists():
            editor_textbox.configure(state="normal")
            editor_textbox.delete("1.0", "end")
            editor_textbox.insert("1.0", note_content)

        if delete_button and delete_button.winfo_exists(): delete_button.configure(state="normal")
        if save_button and save_button.winfo_exists(): save_button.configure(state="normal")
        if export_button and export_button.winfo_exists(): export_button.configure(state="normal" if note_content else "disabled")
        if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="normal")

        if media_display_area and media_display_area.winfo_exists():
            refresh_media_display(media_display_area)
        print(f"DEBUG: Note '{actual_title}' (ID: {note_id}) loaded into editor.")
    else:
        print(f"ERROR: Note with ID '{note_id}' not found in loaded data.")
        log_security_event(f"Attempted to load non-existent note ID: {note_id}")
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showwarning("Note Not Found", f"Could not find the data for the selected note (ID: {note_id}).",
                                   parent=cfg.main_app_window)

        if editor_textbox.winfo_exists(): editor_textbox.delete("1.0", "end"); editor_textbox.configure(state="disabled")
        if media_display_area.winfo_exists():
            for w in media_display_area.winfo_children(): w.destroy()
            ctk.CTkLabel(media_display_area, text="(Note not found)", text_color="orange").pack(pady=10)
        if editor_title_label and editor_title_label.winfo_exists(): editor_title_label.configure(text="Editor (Note Not Found)")
        if delete_button and delete_button.winfo_exists(): delete_button.configure(state="disabled")
        if save_button and save_button.winfo_exists(): save_button.configure(state="disabled")
        if export_button and export_button.winfo_exists(): export_button.configure(state="disabled")
        if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="disabled")
        cfg.current_note_in_editor = {"id": None, "title": None, "media_files": []}


def create_new_note(editor_textbox, list_area_frame, list_container_frame, editor_container_frame, media_display_area):
    """Handles the creation of a new note."""
    import uuid
    print("DEBUG: Initiating 'create new note' process.")
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists(): return
    if not editor_textbox or not editor_textbox.winfo_exists(): return

    new_note_title = simpledialog.askstring("New Note Title", "Enter a title for the new note:", parent=cfg.main_app_window)
    if new_note_title is None: return
    new_note_title = new_note_title.strip()
    if not new_note_title: new_note_title = "Untitled Note"

    new_note_id = str(uuid.uuid4())
    cfg.current_note_in_editor = {"id": new_note_id, "title": new_note_title, "media_files": []}

    delete_button = getattr(list_container_frame, 'delete_button_ref', None)
    editor_title_label = getattr(editor_container_frame, 'editor_title_ref', None)
    save_button = getattr(editor_container_frame, 'save_button_ref', None)
    export_button = getattr(editor_container_frame, 'export_button_ref', None)
    add_media_button = getattr(editor_container_frame, 'add_media_button_ref', None)

    if editor_title_label and editor_title_label.winfo_exists():
        max_title_len = 45
        display_title = new_note_title[:max_title_len] + ('...' if len(new_note_title) > max_title_len else '')
        editor_title_label.configure(text=f"New Note: {display_title}")

    if editor_textbox.winfo_exists():
        editor_textbox.configure(state="normal")
        editor_textbox.delete("1.0", "end")
        editor_textbox.focus()

    if media_display_area and media_display_area.winfo_exists():
        for w in media_display_area.winfo_children(): w.destroy()
        ctk.CTkLabel(media_display_area, text="(Save note before adding media)", text_color="gray").pack(pady=10)

    if delete_button and delete_button.winfo_exists(): delete_button.configure(state="disabled")
    if save_button and save_button.winfo_exists(): save_button.configure(state="normal")
    if export_button and export_button.winfo_exists(): export_button.configure(state="disabled")
    if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="disabled")


def save_current_note(editor_textbox, list_area_frame, list_container_frame, editor_container_frame, media_display_area):
    """Saves the currently active note."""
    print("--- Save Current Note request ---")
    if not editor_textbox or not editor_textbox.winfo_exists(): return

    note_id = cfg.current_note_in_editor.get("id")
    if not note_id:
        messagebox.showwarning("Nothing to Save", "No note is currently active in the editor.", parent=cfg.main_app_window)
        return

    note_title = cfg.current_note_in_editor.get("title", "Untitled")
    note_media = cfg.current_note_in_editor.get("media_files", [])
    note_content = editor_textbox.get("1.0", "end-1c")

    try:
        notes_data = load_notes_data()
        if notes_data is None:
            messagebox.showerror("Save Error", "Could not load existing notes data. Save aborted.", parent=cfg.main_app_window)
            return

        note_index = -1
        for i, note in enumerate(notes_data):
            if note.get("id") == note_id:
                note_index = i
                break

        current_note_data = {
            "id": note_id, "title": note_title, "content": note_content,
            "media_files": list(note_media) if isinstance(note_media, list) else []
        }

        if note_index != -1:
            notes_data[note_index] = current_note_data
        else:
            notes_data.append(current_note_data)

        save_notes_data(notes_data)
        log_security_event(f"Note '{note_title}' (ID: {note_id}) saved.")

        load_notes_into_list(list_area_frame, editor_textbox, list_container_frame, editor_container_frame, media_display_area)

        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            cfg.main_app_window.after(50, lambda: load_note_into_editor(
                note_id=current_note_data["id"], note_title=current_note_data["title"],
                editor_textbox=editor_textbox, list_container_frame=list_container_frame,
                editor_container_frame=editor_container_frame, media_display_area=media_display_area
            ))

        add_media_button = getattr(editor_container_frame, 'add_media_button_ref', None)
        export_button = getattr(editor_container_frame, 'export_button_ref', None)
        delete_button = getattr(list_container_frame, 'delete_button_ref', None)

        if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="normal")
        if export_button and export_button.winfo_exists(): export_button.configure(state="normal" if note_content else "disabled")
        if delete_button and delete_button.winfo_exists(): delete_button.configure(state="normal")

        print(f"INFO: Note '{note_title}' saved successfully.")

    except Exception as e:
        print(f"ERROR during save_current_note process: {e}")
        log_security_event(f"Failed to save note {note_id}: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Save Failed", f"An unexpected error occurred while saving the note:\n{e}", parent=cfg.main_app_window)


def delete_selected_note(editor_textbox, list_area_frame, list_container_frame, editor_container_frame, media_display_area):
    """Deletes the currently selected note and its associated media files."""
    print("--- Delete Selected Note request ---")
    note_id = cfg.current_note_in_editor.get("id")
    note_title = cfg.current_note_in_editor.get("title", "Selected Note")
    note_media_to_delete = list(cfg.current_note_in_editor.get("media_files", []))

    if not note_id:
        messagebox.showwarning("Cannot Delete", "No note is currently selected for deletion.", parent=cfg.main_app_window)
        return
    if not editor_textbox or not editor_textbox.winfo_exists(): return

    confirm = messagebox.askyesno("Confirm Deletion",
                                  f"PERMANENTLY DELETE the note titled:\n'{note_title}'\n\n"
                                  f"This will also delete its {len(note_media_to_delete)} attached media file(s).\n"
                                  f"This action CANNOT BE UNDONE.",
                                  icon='warning', default='no', parent=cfg.main_app_window)
    if not confirm: return

    log_security_event(f"Deletion initiated for note '{note_title}' (ID: {note_id}).")

    try:
        notes_data = load_notes_data()
        if notes_data is None:
            messagebox.showerror("Delete Error", "Could not load notes data. Deletion aborted.", parent=cfg.main_app_window)
            return

        original_count = len(notes_data)
        notes_data_updated = [note for note in notes_data if note.get("id") != note_id]
        notes_deleted_count = original_count - len(notes_data_updated)

        if notes_deleted_count > 0:
            save_notes_data(notes_data_updated)
            log_security_event(f"Note '{note_title}' (ID: {note_id}) deleted from data file.")

            media_delete_errors: List[str] = []
            if note_media_to_delete:
                try: cfg.MEDIA_FOLDER.mkdir(parents=True, exist_ok=True)
                except OSError as dir_e:
                    media_delete_errors.append(f"Could not access media folder: {dir_e}")
                for media_item in note_media_to_delete:
                    stored_name = media_item.get("stored_name")
                    if stored_name:
                        file_path = cfg.MEDIA_FOLDER / stored_name
                        try:
                            if file_path.is_file():
                                file_path.unlink()
                                log_security_event(f"Deleted associated media file: {stored_name}")
                        except OSError as e:
                            media_delete_errors.append(f"Error deleting media file '{stored_name}': {e}")
                            log_security_event(f"Error deleting media file {stored_name}: {e}")

            cfg.current_note_in_editor = {"id": None, "title": None, "media_files": []}

            delete_button = getattr(list_container_frame, 'delete_button_ref', None)
            editor_title_label = getattr(editor_container_frame, 'editor_title_ref', None)
            save_button = getattr(editor_container_frame, 'save_button_ref', None)
            export_button = getattr(editor_container_frame, 'export_button_ref', None)
            add_media_button = getattr(editor_container_frame, 'add_media_button_ref', None)

            if editor_textbox.winfo_exists():
                editor_textbox.configure(state="normal"); editor_textbox.delete("1.0", "end"); editor_textbox.configure(state="disabled")
            if media_display_area.winfo_exists():
                for w in media_display_area.winfo_children(): w.destroy()
                ctk.CTkLabel(media_display_area, text="(Note Deleted)", text_color="gray").pack(pady=10)
            if editor_title_label and editor_title_label.winfo_exists(): editor_title_label.configure(text="Select or Create a Note")
            if delete_button and delete_button.winfo_exists(): delete_button.configure(state="disabled")
            if save_button and save_button.winfo_exists(): save_button.configure(state="disabled")
            if export_button and export_button.winfo_exists(): export_button.configure(state="disabled")
            if add_media_button and add_media_button.winfo_exists(): add_media_button.configure(state="disabled")

            load_notes_into_list(list_area_frame, editor_textbox, list_container_frame, editor_container_frame, media_display_area)

            if media_delete_errors:
                error_summary = "\n- ".join(media_delete_errors)
                messagebox.showwarning("Media Deletion Warning",
                                       f"The note was deleted, but errors occurred deleting some media files:\n\n- {error_summary}",
                                       parent=cfg.main_app_window)
        else:
            log_security_event(f"Note ID {note_id} not found in data during deletion.")
            messagebox.showerror("Delete Error", "Could not find the selected note in the data file.", parent=cfg.main_app_window)
            load_notes_into_list(list_area_frame, editor_textbox, list_container_frame, editor_container_frame, media_display_area)
            cfg.current_note_in_editor = {"id": None, "title": None, "media_files": []}

    except Exception as e:
        print(f"ERROR during note deletion process for {note_id}: {e}")
        log_security_event(f"Failed to delete note {note_id}: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Deletion Failed", f"An unexpected error occurred during the deletion process:\n{e}", parent=cfg.main_app_window)


# --- NOTES VIEW UI BUILDER ---

def show_notes_view(parent_notes_frame: ctk.CTkFrame):
    """Builds or rebuilds the notes view UI within the provided parent frame."""
    for widget in parent_notes_frame.winfo_children():
        widget.destroy()
    print("DEBUG: Building Notes View UI content...")

    parent_notes_frame.grid_columnconfigure(0, weight=1, minsize=200)
    parent_notes_frame.grid_columnconfigure(1, weight=4)
    parent_notes_frame.grid_rowconfigure(0, weight=1)
    parent_notes_frame.grid_rowconfigure(1, weight=0)
    parent_notes_frame.grid_rowconfigure(2, weight=1, minsize=150)

    notes_list_container = ctk.CTkFrame(parent_notes_frame, corner_radius=6)
    notes_list_container.grid(row=0, column=0, rowspan=3, padx=(10, 5), pady=10, sticky="nsew")
    notes_list_container.grid_rowconfigure(0, weight=0)
    notes_list_container.grid_rowconfigure(1, weight=1)
    notes_list_container.grid_rowconfigure(2, weight=0)
    notes_list_container.grid_columnconfigure(0, weight=1)
    notes_list_container.grid_columnconfigure(1, weight=1)

    list_label = ctk.CTkLabel(notes_list_container, text="My Notes", font=cfg.SECTION_TITLE_FONT)
    list_label.grid(row=0, column=0, columnspan=2, pady=(10, 5), padx=10)

    notes_listbox_area = ctk.CTkScrollableFrame(notes_list_container, label_text="", corner_radius=4)
    notes_listbox_area.grid(row=1, column=0, columnspan=2, padx=5, pady=0, sticky="nsew")
    try: notes_listbox_area._scrollbar.configure(width=12)
    except AttributeError: pass
    notes_list_container.notes_list_area = notes_listbox_area

    list_button_frame = ctk.CTkFrame(notes_list_container, fg_color="transparent")
    list_button_frame.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky="ew")
    list_button_frame.grid_columnconfigure(0, weight=1)
    list_button_frame.grid_columnconfigure(1, weight=1)

    add_note_button = ctk.CTkButton(list_button_frame, text="+ New", font=cfg.BUTTON_FONT, height=28)
    add_note_button.grid(row=0, column=0, padx=(0, 2), sticky="ew")
    notes_list_container.add_button_ref = add_note_button

    delete_note_button = ctk.CTkButton(list_button_frame, text="- Delete", font=cfg.BUTTON_FONT, height=28,
                                       fg_color="#C62828", hover_color="#B71C1C")
    delete_note_button.grid(row=0, column=1, padx=(2, 0), sticky="ew")
    notes_list_container.delete_button_ref = delete_note_button

    notes_editor_container = ctk.CTkFrame(parent_notes_frame, corner_radius=6)
    notes_editor_container.grid(row=0, column=1, padx=(5, 10), pady=(10, 5), sticky="nsew")
    notes_editor_container.grid_rowconfigure(0, weight=0)
    notes_editor_container.grid_rowconfigure(1, weight=1)
    notes_editor_container.grid_rowconfigure(2, weight=0)
    notes_editor_container.grid_columnconfigure(0, weight=1)
    notes_editor_container.grid_columnconfigure(1, weight=1)
    notes_editor_container.grid_columnconfigure(2, weight=1)

    editor_title_label = ctk.CTkLabel(notes_editor_container, text="Select or Create a Note", font=cfg.SECTION_TITLE_FONT, anchor='w')
    editor_title_label.grid(row=0, column=0, columnspan=3, pady=(10, 5), padx=10, sticky='ew')
    notes_editor_container.editor_title_ref = editor_title_label

    notes_editor_textbox = ctk.CTkTextbox(notes_editor_container, font=cfg.TEXT_FONT, wrap="word",
                                          border_width=1, corner_radius=4, activate_scrollbars=True)
    notes_editor_textbox.grid(row=1, column=0, columnspan=3, padx=5, pady=(0, 5), sticky="nsew")
    notes_editor_container.textbox_ref = notes_editor_textbox

    editor_button_frame = ctk.CTkFrame(notes_editor_container, fg_color="transparent")
    editor_button_frame.grid(row=2, column=0, columnspan=3, padx=5, pady=(0, 5), sticky="ew")
    editor_button_frame.grid_columnconfigure((0, 1, 2), weight=1)

    save_note_button = ctk.CTkButton(editor_button_frame, text="Save", font=cfg.BUTTON_FONT, height=28)
    save_note_button.grid(row=0, column=0, padx=(0, 2), sticky="ew")
    notes_editor_container.save_button_ref = save_note_button

    add_media_button = ctk.CTkButton(editor_button_frame, text="Attach Media", font=cfg.BUTTON_FONT, height=28)
    add_media_button.grid(row=0, column=1, padx=2, sticky="ew")
    notes_editor_container.add_media_button_ref = add_media_button

    export_note_button = ctk.CTkButton(editor_button_frame, text="Export Text", font=cfg.BUTTON_FONT, height=28)
    export_note_button.grid(row=0, column=2, padx=(2, 0), sticky="ew")
    notes_editor_container.export_button_ref = export_note_button

    media_title_label = ctk.CTkLabel(parent_notes_frame, text="Attached Media:", font=cfg.APP_FONT, anchor='w')
    media_title_label.grid(row=1, column=1, padx=(10, 10), pady=(5, 0), sticky="sw")

    media_display_area = ctk.CTkScrollableFrame(parent_notes_frame, label_text="", corner_radius=6, border_width=1)
    media_display_area.grid(row=2, column=1, padx=(5, 10), pady=(0, 10), sticky="nsew")
    media_display_area.grid_columnconfigure(0, weight=1)
    try: media_display_area._scrollbar.configure(width=12)
    except AttributeError: pass

    # Wire up commands
    notes_list_container.add_button_ref.configure(
        command=lambda tb=notes_editor_container.textbox_ref, la=notes_list_container.notes_list_area,
                       lc=notes_list_container, eda=notes_editor_container, md=media_display_area:
        create_new_note(tb, la, lc, eda, md))
    notes_list_container.delete_button_ref.configure(
        command=lambda tb=notes_editor_container.textbox_ref, la=notes_list_container.notes_list_area,
                       lc=notes_list_container, eda=notes_editor_container, md=media_display_area:
        delete_selected_note(tb, la, lc, eda, md))
    notes_editor_container.save_button_ref.configure(
        command=lambda tb=notes_editor_container.textbox_ref, la=notes_list_container.notes_list_area,
                       lc=notes_list_container, eda=notes_editor_container, md=media_display_area:
        save_current_note(tb, la, lc, eda, md))
    notes_editor_container.add_media_button_ref.configure(
        command=lambda md=media_display_area: add_media_to_note(md))
    notes_editor_container.export_button_ref.configure(
        command=lambda tb=notes_editor_container.textbox_ref: export_note_text(tb))

    # Initial state
    notes_editor_container.textbox_ref.delete("1.0", "end")
    notes_editor_container.textbox_ref.configure(state="disabled")
    for widget in media_display_area.winfo_children(): widget.destroy()
    ctk.CTkLabel(media_display_area, text="(Select a note)", text_color="gray").pack(pady=10)

    notes_list_container.delete_button_ref.configure(state="disabled")
    notes_editor_container.save_button_ref.configure(state="disabled")
    notes_editor_container.export_button_ref.configure(state="disabled")
    notes_editor_container.add_media_button_ref.configure(state="disabled")

    load_notes_into_list(
        list_area_frame=notes_list_container.notes_list_area,
        editor_textbox=notes_editor_container.textbox_ref,
        list_container_frame=notes_list_container,
        editor_container_frame=notes_editor_container,
        media_display_area=media_display_area
    )

    if cfg.current_note_in_editor and cfg.current_note_in_editor["id"]:
        parent_notes_frame.update_idletasks()
        load_note_into_editor(
            note_id=cfg.current_note_in_editor["id"],
            note_title=cfg.current_note_in_editor["title"],
            editor_textbox=notes_editor_container.textbox_ref,
            list_container_frame=notes_list_container,
            editor_container_frame=notes_editor_container,
            media_display_area=media_display_area
        )


# --- SETTINGS VIEW UI BUILDER ---

def show_settings_view(parent_settings_frame: ctk.CTkFrame):
    """Builds or rebuilds the settings view UI within the provided parent frame."""
    for widget in parent_settings_frame.winfo_children():
        widget.destroy()
    print("DEBUG: Building Settings View UI content...")

    settings_container = ctk.CTkScrollableFrame(parent_settings_frame, corner_radius=0, fg_color="transparent")
    settings_container.pack(pady=15, padx=15, fill="both", expand=True)

    title_label = ctk.CTkLabel(settings_container, text="Application Settings", font=cfg.TITLE_FONT)
    title_label.pack(pady=(5, 25))

    current_config = cfg.config_data
    if not current_config and cfg.dynamic_config_encryption_key_global:
        current_config = load_config(cfg.dynamic_config_encryption_key_global) or {}
    elif not current_config:
        current_config = {}

    has_fake_password = bool(current_config.get("fake_password_hash"))
    has_pin = bool(current_config.get("pin_hash"))

    sec_frame = ctk.CTkFrame(settings_container, corner_radius=6)
    sec_frame.pack(pady=10, padx=10, fill="x")
    sec_label = ctk.CTkLabel(sec_frame, text="Security Options", font=cfg.SECTION_TITLE_FONT)
    sec_label.pack(pady=(10, 15), anchor="center")

    fake_pw_text = "Change Decoy Password" if has_fake_password else "Set Decoy Password"
    fake_pw_button = ctk.CTkButton(sec_frame, text=fake_pw_text, font=cfg.BUTTON_FONT, height=30,
                                   command=lambda sf=sec_frame: prompt_set_fake_password(sf))
    fake_pw_button.pack(pady=8, padx=20, fill="x")
    sec_frame.fake_pw_button_ref = fake_pw_button

    pin_text = "Change Kill Switch PIN" if has_pin else "Set Kill Switch PIN"
    pin_button = ctk.CTkButton(sec_frame, text=pin_text, font=cfg.BUTTON_FONT, height=30,
                               command=lambda sf=sec_frame: prompt_set_kill_pin(sf))
    pin_button.pack(pady=8, padx=20, fill="x")
    sec_frame.pin_button_ref = pin_button

    change_master_pw_button = ctk.CTkButton(sec_frame, text="Change Master Password", font=cfg.BUTTON_FONT, height=30, state="disabled")
    change_master_pw_button.pack(pady=8, padx=20, fill="x")
    info_label = ctk.CTkLabel(sec_frame, text="(Changing the master password requires careful re-encryption of ALL data - Not yet implemented)",
                              font=("Arial", 11), text_color="gray", wraplength=380)
    info_label.pack(pady=(0, 10), padx=20)

    log_frame = ctk.CTkFrame(settings_container, corner_radius=6)
    log_frame.pack(pady=10, padx=10, fill="x")
    log_label = ctk.CTkLabel(log_frame, text="Login Security Log", font=cfg.SECTION_TITLE_FONT)
    log_label.pack(pady=(10, 15), anchor="center")

    failed_log_button = ctk.CTkButton(log_frame, text="View Failed Login Log", font=cfg.BUTTON_FONT, height=30,
                                      command=show_failed_login_attempts_log)
    failed_log_button.pack(pady=8, padx=20, fill="x")

    clear_log_button = ctk.CTkButton(log_frame, text="Clear Failed Login Log", font=cfg.BUTTON_FONT, height=30,
                                     fg_color="#B71C1C", hover_color="#D32F2F",
                                     command=lambda: clear_failed_login_log(parent_window=cfg.main_app_window))
    clear_log_button.pack(pady=(8, 15), padx=20, fill="x")

    appearance_frame = ctk.CTkFrame(settings_container, corner_radius=6)
    appearance_frame.pack(pady=10, padx=10, fill="x")
    appearance_label = ctk.CTkLabel(appearance_frame, text="Appearance", font=cfg.SECTION_TITLE_FONT)
    appearance_label.pack(pady=(10, 15), anchor="center")

    theme_option_frame = ctk.CTkFrame(appearance_frame, fg_color="transparent")
    theme_option_frame.pack(pady=(0, 15), padx=20, fill="x")
    theme_label = ctk.CTkLabel(theme_option_frame, text="Interface Theme:", font=cfg.APP_FONT)
    theme_label.pack(side="left", padx=(0, 10))

    theme_options = ["Light", "Dark", "System"]
    saved_theme_pref = current_config.get("appearance_mode", "System")
    if saved_theme_pref not in theme_options: saved_theme_pref = "System"

    theme_dropdown = ctk.CTkOptionMenu(theme_option_frame, values=theme_options, font=cfg.APP_FONT,
                                       command=change_theme_setting, width=130)
    try: theme_dropdown.set(saved_theme_pref)
    except: theme_dropdown.set("System")
    theme_dropdown.pack(side="left", padx=0)


# --- Theme Functions ---

def toggle_theme():
    """Toggles between Light and Dark mode and saves the preference."""
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists(): return
    if cfg.dynamic_config_encryption_key_global is None:
        log_security_event("Theme toggle failed: dynamic config key missing.")
        messagebox.showerror("Theme Error", "Internal key error. Cannot save theme.", parent=cfg.main_app_window)
        return

    current_mode = ctk.get_appearance_mode()
    new_mode = "Light" if current_mode == "Dark" else "Dark"
    ctk.set_appearance_mode(new_mode)

    try:
        if not cfg.config_data:
            loaded_cfg = load_config(cfg.dynamic_config_encryption_key_global)
            if loaded_cfg is None: cfg.config_data = {}
            else: cfg.config_data = loaded_cfg

        cfg.config_data["appearance_mode"] = new_mode
        save_config(cfg.config_data, cfg.dynamic_config_encryption_key_global)
        log_security_event(f"Appearance mode changed to {new_mode} and saved.")
    except Exception as e:
        print(f"ERROR: Failed to save appearance mode '{new_mode}' to config: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showwarning("Theme Save Failed", "Could not save the updated theme preference.", parent=cfg.main_app_window)


def change_theme_setting(new_theme: str):
    """Handles theme change from settings dropdown and saves the preference."""
    if new_theme not in ["Light", "Dark", "System"]: return
    if cfg.dynamic_config_encryption_key_global is None:
        log_security_event("Theme setting change failed: dynamic config key missing.")
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Theme Error", "Internal key error. Cannot save theme preference.", parent=cfg.main_app_window)
        return

    ctk.set_appearance_mode(new_theme)
    log_security_event(f"Appearance mode set to {new_theme} via settings.")

    try:
        if not cfg.config_data:
            cfg.config_data = load_config(cfg.dynamic_config_encryption_key_global) or {}
        cfg.config_data["appearance_mode"] = new_theme
        save_config(cfg.config_data, cfg.dynamic_config_encryption_key_global)
    except Exception as e:
        print(f"ERROR: Failed to save appearance mode setting: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showwarning("Theme Save Failed", "Could not save the updated theme preference.", parent=cfg.main_app_window)


# --- Settings Helpers ---

def prompt_set_fake_password(settings_section_frame: ctk.CTkFrame):
    """Guides the user through setting or changing the fake/decoy password."""
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists(): return
    if cfg.dynamic_config_encryption_key_global is None: return
    if not cfg.config_data:
        messagebox.showerror("Error", "Configuration data is not available.", parent=cfg.main_app_window); return

    hashed_password = cfg.config_data.get("main_password_hash")
    if not hashed_password:
        messagebox.showerror("Error", "Master password hash missing.", parent=cfg.main_app_window); return

    current_password = simpledialog.askstring("Master Password Verification", "Enter your CURRENT MASTER password to proceed:",
                                              show='*', parent=cfg.main_app_window)
    if not current_password: return

    try:
        cfg.ph.verify(hashed_password, current_password)
        log_security_event("Master password verified for fake password change.")
    except VerifyMismatchError:
        messagebox.showerror("Verification Failed", "Incorrect MASTER password.", parent=cfg.main_app_window)
        log_security_event("Incorrect master password during fake password change attempt.")
        return
    except (HashingError, Exception) as e:
        trace()
        messagebox.showerror("Verification Error", f"Password verification failed:\n{e}", parent=cfg.main_app_window)
        return

    new_fake_pw1 = simpledialog.askstring("Set Decoy Password (Step 1/2)",
                                          "Enter the NEW DECOY password\n(Must be DIFFERENT from your master password):",
                                          show='*', parent=cfg.main_app_window)
    if new_fake_pw1 is None: return
    if not new_fake_pw1:
        messagebox.showwarning("Invalid Input", "Decoy password cannot be empty.", parent=cfg.main_app_window); return

    try:
        cfg.ph.verify(hashed_password, new_fake_pw1)
        messagebox.showerror("Security Risk", "The decoy password cannot be the same as your master password.", parent=cfg.main_app_window)
        log_security_event("Attempt to set fake password same as master password blocked.")
        return
    except VerifyMismatchError:
        pass
    except (HashingError, Exception) as e:
        trace()
        messagebox.showerror("Verification Error", f"Error comparing passwords:\n{e}", parent=cfg.main_app_window)
        return

    new_fake_pw2 = simpledialog.askstring("Set Decoy Password (Step 2/2)", "CONFIRM the new decoy password:",
                                          show='*', parent=cfg.main_app_window)
    if new_fake_pw2 is None: return
    if new_fake_pw1 != new_fake_pw2:
        messagebox.showerror("Mismatch", "The entered decoy passwords do not match.", parent=cfg.main_app_window); return

    try:
        from auth import save_decoy_password
        save_decoy_password(new_fake_pw1)
        messagebox.showinfo("Success", "Decoy password has been updated successfully.", parent=cfg.main_app_window)
        log_security_event("Decoy password updated successfully.")

        if settings_section_frame and settings_section_frame.winfo_exists() and hasattr(settings_section_frame, 'fake_pw_button_ref'):
            button_ref = settings_section_frame.fake_pw_button_ref
            if button_ref and button_ref.winfo_exists():
                try: button_ref.configure(text="Change Decoy Password")
                except: pass
    except Exception as e:
        trace()
        messagebox.showerror("Save Error", f"Failed to save the updated decoy password:\n{e}", parent=cfg.main_app_window)


def prompt_set_kill_pin(settings_section_frame: ctk.CTkFrame):
    """Guides the user through setting or changing the Kill Switch PIN."""
    import tkinter as tk
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists(): return
    if cfg.dynamic_config_encryption_key_global is None: return
    if not cfg.config_data:
        messagebox.showerror("Error", "Configuration data is not available.", parent=cfg.main_app_window); return

    hashed_password = cfg.config_data.get("main_password_hash")
    if not hashed_password:
        messagebox.showerror("Error", "Master password hash missing.", parent=cfg.main_app_window); return

    current_password = simpledialog.askstring("Master Password Verification", "Enter your CURRENT MASTER password to proceed:",
                                              show='*', parent=cfg.main_app_window)
    if not current_password: return

    try:
        cfg.ph.verify(hashed_password, current_password)
        log_security_event("Master password verified for PIN change.")
    except VerifyMismatchError:
        messagebox.showerror("Verification Failed", "Incorrect MASTER password.", parent=cfg.main_app_window)
        log_security_event("Incorrect master password during PIN change attempt.")
        return
    except (HashingError, Exception) as e:
        trace()
        messagebox.showerror("Verification Error", f"Password verification failed:\n{e}", parent=cfg.main_app_window)
        return

    new_pin = simpledialog.askstring("Set Kill Switch PIN", "Enter the new 4-DIGIT Kill Switch PIN (numbers only):",
                                     show='*', parent=cfg.main_app_window)
    if new_pin is None: return
    if not new_pin.isdigit() or len(new_pin) != 4:
        messagebox.showerror("Invalid PIN", "The Kill Switch PIN must be exactly 4 digits (0-9).", parent=cfg.main_app_window); return

    try:
        new_pin_hash = cfg.ph.hash(new_pin)
        cfg.config_data["pin_hash"] = new_pin_hash
        save_config(cfg.config_data, cfg.dynamic_config_encryption_key_global)

        messagebox.showinfo("Success", "Kill Switch PIN has been updated successfully.", parent=cfg.main_app_window)
        log_security_event("Kill Switch PIN updated successfully.")

        if settings_section_frame and settings_section_frame.winfo_exists() and hasattr(settings_section_frame, 'pin_button_ref'):
            button_ref = settings_section_frame.pin_button_ref
            if button_ref and button_ref.winfo_exists():
                try: button_ref.configure(text="Change Kill Switch PIN")
                except tk.TclError: pass
    except Exception as e:
        trace()
        messagebox.showerror("Save Error", f"Failed to save the updated PIN:\n{e}", parent=cfg.main_app_window)
