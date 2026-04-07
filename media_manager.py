# -*- coding: utf-8 -*-
"""
Media handling: add/delete media, thumbnails, full image viewer, refresh display.
"""

import io
import os
import sys
import subprocess
import uuid
import tempfile
import tkinter as tk
from pathlib import Path
from typing import Optional, Dict, Any, List

import customtkinter as ctk
from customtkinter import CTkImage
from tkinter import messagebox, filedialog
from cryptography.fernet import InvalidToken
from PIL import Image, ImageDraw

import config as cfg
from utils import trace, center_window
from crypto import encrypt_data, decrypt_data
from security import log_security_event
from notes_data import load_notes_data, save_notes_data


def get_thumbnail_placeholder() -> Optional[CTkImage]:
    """Creates or returns the shared thumbnail placeholder image."""
    if cfg.THUMBNAIL_PLACEHOLDER is None:
        try:
            light_img = Image.new('RGB', (cfg.THUMBNAIL_WIDTH, cfg.THUMBNAIL_HEIGHT), color=(220, 220, 220))
            draw_light = ImageDraw.Draw(light_img)
            dark_img = Image.new('RGB', (cfg.THUMBNAIL_WIDTH, cfg.THUMBNAIL_HEIGHT), color=(50, 50, 50))
            draw_dark = ImageDraw.Draw(dark_img)

            text = "No\nPreview"
            font_obj = None

            try:
                bbox = draw_light.textbbox((0, 0), text, font=font_obj)
            except TypeError:
                bbox = (0, 0, draw_light.textlength(text, font=font_obj) if hasattr(draw_light, 'textlength') else 50, 30)

            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            text_x = max(0, (cfg.THUMBNAIL_WIDTH - text_width) / 2)
            text_y = max(0, (cfg.THUMBNAIL_HEIGHT - text_height) / 2 - 3)

            draw_light.text((text_x, text_y), text, fill=(80, 80, 80), font=font_obj, align="center")
            draw_dark.text((text_x, text_y), text, fill=(180, 180, 180), font=font_obj, align="center")

            cfg.THUMBNAIL_PLACEHOLDER = CTkImage(light_image=light_img, dark_image=dark_img,
                                                  size=(cfg.THUMBNAIL_WIDTH, cfg.THUMBNAIL_HEIGHT))
            print("DEBUG: Created thumbnail placeholder images (light/dark).")
        except Exception as plc_e:
            print(f"CRITICAL ERROR: Could not create thumbnail placeholder: {plc_e}")
            trace()
            log_security_event(f"Failed to create image placeholder: {plc_e}. Media display might fail.")
            return None

    return cfg.THUMBNAIL_PLACEHOLDER


def open_full_image(stored_name: str):
    """Opens an image from the media vault in a separate Toplevel window."""
    print(f"DEBUG: Request to open full image view for: {stored_name}")
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists():
        print("ERROR: Main application window not available for image view.")
        return
    if not cfg.current_master_key:
        messagebox.showerror("Decryption Key Missing", "Cannot decrypt image: Master key not available.",
                             parent=cfg.main_app_window)
        log_security_event(f"Failed to view image {stored_name} - master key missing.")
        return
    if not stored_name:
        messagebox.showerror("Error", "Invalid media reference (no stored name).", parent=cfg.main_app_window)
        return

    top: Optional[ctk.CTkToplevel] = None
    pil_img_local: Optional[Image.Image] = None
    try:
        file_path: Path = cfg.MEDIA_FOLDER / stored_name

        if not file_path.is_file():
            messagebox.showerror("File Not Found", f"Image file not found in vault:\n{stored_name}",
                                 parent=cfg.main_app_window)
            log_security_event(f"Image file not found: {file_path}")
            return

        print(f"DEBUG: Reading encrypted file: {file_path}")
        with open(file_path, 'rb') as f:
            encrypted_data = f.read()

        print("DEBUG: Decrypting image data...")
        decrypted_data = decrypt_data(encrypted_data, cfg.current_master_key)

        print("DEBUG: Loading image data with PIL...")
        img_buffer = io.BytesIO(decrypted_data)
        pil_img_local = Image.open(img_buffer)
        pil_img_local.load()

        top = ctk.CTkToplevel(cfg.main_app_window)
        top.title(f"Image View - {stored_name[:30]}...")
        top.transient(cfg.main_app_window)
        top.grab_set()
        top.minsize(200, 150)

        screen_w, screen_h = top.winfo_screenwidth(), top.winfo_screenheight()
        max_display_w, max_display_h = screen_w * 0.85, screen_h * 0.85
        img_w, img_h = pil_img_local.size
        scale = 1.0

        if img_w > max_display_w or img_h > max_display_h:
            scale = min(max_display_w / img_w, max_display_h / img_h)

        if scale < 1.0:
            new_size = (int(img_w * scale), int(img_h * scale))
            print(f"DEBUG: Resizing image from {img_w}x{img_h} to {new_size} for display.")
            pil_img_resized = pil_img_local.resize(new_size, cfg.resample_filter)
        else:
            pil_img_resized = pil_img_local
            new_size = (img_w, img_h)

        print("DEBUG: Creating Tkinter PhotoImage...")
        tk_img = CTkImage(light_image=pil_img_resized, dark_image=pil_img_resized, size=new_size)

        img_label = ctk.CTkLabel(top, image=tk_img, text="")
        img_label.pack(padx=10, pady=10, expand=True, fill="both")

        top.update_idletasks()
        center_window(top, top.winfo_width(), top.winfo_height())

    except FileNotFoundError:
        messagebox.showerror("File Not Found", f"Image file disappeared:\n{stored_name}", parent=cfg.main_app_window)
        log_security_event(f"Image file disappeared during view attempt: {stored_name}")
    except (ValueError, InvalidToken) as decrypt_err:
        print(f"ERROR decrypting image {stored_name}: {decrypt_err}")
        log_security_event(f"Decryption failed for image {stored_name}: {decrypt_err}")
        trace()
        messagebox.showerror("Decryption Failed",
                             f"Could not decrypt image:\n{decrypt_err}\n(Wrong key or data corruption?)",
                             parent=cfg.main_app_window)
    except Exception as e:
        print(f"ERROR opening full image {stored_name}: {e}")
        log_security_event(f"Failed to open image {stored_name}: {e}")
        trace()
        messagebox.showerror("Image Load Error", f"Failed to display image:\n{type(e).__name__}: {e}",
                             parent=cfg.main_app_window)
    finally:
        if top and top.winfo_exists() and (not pil_img_local or not pil_img_local.fp):
            try:
                top.destroy()
            except tk.TclError:
                pass


def refresh_media_display(media_display_area: ctk.CTkScrollableFrame):
    """Clears and redraws the media items attached to the current note."""
    print("DEBUG: Refreshing media display...")
    if not media_display_area or not media_display_area.winfo_exists():
        print("WARN: Attempted to refresh media display, but area does not exist or is destroyed.")
        return

    for widget in media_display_area.winfo_children():
        widget.destroy()

    media_files = cfg.current_note_in_editor.get("media_files", [])
    note_id = cfg.current_note_in_editor.get("id")

    if not note_id:
        ctk.CTkLabel(media_display_area, text="(Select a note to view media)", text_color="gray", font=cfg.APP_FONT).pack(pady=10, padx=5)
        return
    if not media_files:
        ctk.CTkLabel(media_display_area, text="(No media attached to this note)", text_color="gray",
                     font=cfg.APP_FONT).pack(pady=10, padx=5)
        print("DEBUG: No media files for the current note.")
        return

    print(f"DEBUG: Displaying {len(media_files)} media items for note ID {note_id}.")
    placeholder = get_thumbnail_placeholder()
    if not placeholder:
        print("ERROR: Thumbnail placeholder is not available. Cannot display media previews.")
        ctk.CTkLabel(media_display_area, text="! Error loading previews !", text_color="orange", font=cfg.APP_FONT).pack(pady=10, padx=5)
        return

    for item_index, media_item in enumerate(media_files):
        if not isinstance(media_item, dict) or \
                'original_name' not in media_item or \
                'stored_name' not in media_item:
            print(f"WARN: Skipping invalid media item structure at index {item_index}: {media_item}")
            continue

        original_name = media_item.get("original_name", "Unknown File")
        stored_name = media_item.get("stored_name")
        media_type = media_item.get("type", "image")

        item_frame = ctk.CTkFrame(media_display_area, corner_radius=6, border_width=1)
        item_frame.pack(pady=(5, 0), padx=5, fill="x")
        item_frame.grid_columnconfigure(0, weight=0)
        item_frame.grid_columnconfigure(1, weight=1)
        item_frame.grid_rowconfigure(0, weight=0)
        item_frame.grid_rowconfigure(1, weight=0)

        thumbnail_label = ctk.CTkLabel(item_frame, text="", width=cfg.THUMBNAIL_WIDTH, height=cfg.THUMBNAIL_HEIGHT)
        thumbnail_label.grid(row=0, column=0, rowspan=2, padx=5, pady=5, sticky="nw")
        thumbnail_label.configure(image=placeholder)

        if media_type == "image":
            ctk_thumb = placeholder
            try:
                if not cfg.current_master_key: raise ValueError("Master key missing for thumbnail")
                file_path = cfg.MEDIA_FOLDER / stored_name
                if not file_path.is_file(): raise FileNotFoundError(f"Encrypted file not found: {file_path}")
                with open(file_path, 'rb') as f_enc:
                    encrypted_data = f_enc.read()
                decrypted_data = decrypt_data(encrypted_data, cfg.current_master_key)
                img_buffer = io.BytesIO(decrypted_data)
                pil_thumb = Image.open(img_buffer)
                pil_thumb.thumbnail((cfg.THUMBNAIL_WIDTH, cfg.THUMBNAIL_HEIGHT), cfg.resample_filter)
                ctk_thumb = CTkImage(light_image=pil_thumb, dark_image=pil_thumb,
                                     size=(pil_thumb.width, pil_thumb.height))
            except (ValueError, InvalidToken, FileNotFoundError, OSError):
                ctk_thumb = placeholder
            except Exception as thumb_err:
                print(f"Error processing thumbnail for '{original_name}': {thumb_err}")
                trace()
                ctk_thumb = placeholder

            final_thumb_width = cfg.THUMBNAIL_WIDTH
            final_thumb_height = cfg.THUMBNAIL_HEIGHT
            if hasattr(ctk_thumb, '_size'):
                final_thumb_width, final_thumb_height = ctk_thumb._size

            thumbnail_label.configure(image=ctk_thumb, width=final_thumb_width, height=final_thumb_height)

        display_name = original_name[:35] + ("..." if len(original_name) > 35 else "")
        name_label = ctk.CTkLabel(item_frame, text=display_name, font=cfg.APP_FONT, anchor="w")
        name_label.grid(row=0, column=1, padx=(5, 10), pady=(5, 0), sticky="new")

        buttons_frame = ctk.CTkFrame(item_frame, fg_color="transparent")
        buttons_frame.grid(row=1, column=1, padx=(5, 10), pady=(2, 5), sticky="ew")

        action_button_added = False
        if media_type == "image":
            view_button = ctk.CTkButton(buttons_frame, text="View", font=cfg.SMALL_BUTTON_FONT,
                                        width=50, height=24, corner_radius=4,
                                        fg_color="#00695C", hover_color="#004D40",
                                        command=lambda s_name=stored_name: open_full_image(s_name))
            view_button.pack(side="left", padx=(0, 5))
            action_button_added = True

        elif media_type == "pdf":
            def open_pdf_file_local(s_name: str, o_name: str):
                print(f"DEBUG: Request to open PDF: '{o_name}' (Stored: {s_name})")
                if not cfg.main_app_window or not cfg.main_app_window.winfo_exists(): return
                if not cfg.current_master_key:
                    messagebox.showerror("Error", "Master key missing, cannot decrypt PDF.", parent=cfg.main_app_window)
                    return

                file_path = cfg.MEDIA_FOLDER / s_name
                if not file_path.is_file():
                    messagebox.showerror("Error", f"PDF file not found: {o_name}", parent=cfg.main_app_window)
                    log_security_event(f"PDF file not found: {file_path}")
                    return

                temp_pdf_path: Optional[str] = None
                try:
                    print(f"DEBUG: Reading and decrypting PDF {s_name}...")
                    with open(file_path, 'rb') as f_enc:
                        encrypted_data = f_enc.read()
                    decrypted_data = decrypt_data(encrypted_data, cfg.current_master_key)
                    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
                        tmp_file.write(decrypted_data)
                        temp_pdf_path = tmp_file.name
                    print(f"DEBUG: Decrypted PDF saved temporarily to: {temp_pdf_path}")
                    try:
                        if sys.platform == "win32":
                            os.startfile(temp_pdf_path)
                        elif sys.platform == "darwin":
                            subprocess.call(['open', temp_pdf_path])
                        else:
                            subprocess.call(['xdg-open', temp_pdf_path])
                        log_security_event(f"Opened temporary PDF: {temp_pdf_path} (from {o_name})")
                    except Exception as open_err:
                        print(f"ERROR trying to open PDF with default app: {open_err}")
                        log_security_event(f"Failed OS call to open PDF {temp_pdf_path}: {open_err}")
                        messagebox.showwarning("Open PDF Failed",
                                               f"Could not automatically open the PDF.\nIt has been saved temporarily to:\n{temp_pdf_path}\n\nYou can try opening it manually.",
                                               parent=cfg.main_app_window)
                except (ValueError, InvalidToken) as pdf_decrypt_err:
                    print(f"ERROR decrypting PDF {s_name}: {pdf_decrypt_err}")
                    trace()
                    log_security_event(f"Failed to decrypt PDF {s_name}: {pdf_decrypt_err}")
                    messagebox.showerror("PDF Error", f"Failed to decrypt PDF '{o_name}':\n{pdf_decrypt_err}",
                                         parent=cfg.main_app_window)
                    if temp_pdf_path and Path(temp_pdf_path).exists():
                        try: Path(temp_pdf_path).unlink(missing_ok=True)
                        except OSError: pass
                except Exception as pdf_err:
                    print(f"ERROR opening PDF {s_name}: {pdf_err}")
                    trace()
                    log_security_event(f"Failed to open PDF {s_name}: {pdf_err}")
                    messagebox.showerror("PDF Error", f"Failed to open PDF '{o_name}':\n{pdf_err}",
                                         parent=cfg.main_app_window)
                    if temp_pdf_path and Path(temp_pdf_path).exists():
                        try: Path(temp_pdf_path).unlink(missing_ok=True)
                        except OSError: pass

            pdf_button = ctk.CTkButton(buttons_frame, text="Open", font=cfg.SMALL_BUTTON_FONT,
                                       width=50, height=24, corner_radius=4,
                                       fg_color="#4527A0", hover_color="#311B92",
                                       command=lambda s_name=stored_name, o_name=original_name: open_pdf_file_local(s_name, o_name))
            pdf_button.pack(side="left", padx=(0, 5))
            action_button_added = True

        delete_media_button = ctk.CTkButton(buttons_frame, text="Del", font=cfg.SMALL_BUTTON_FONT,
                                            width=40, height=24, corner_radius=4,
                                            fg_color="#C62828", hover_color="#B71C1C",
                                            command=lambda s_name=stored_name,
                                                           area=media_display_area: delete_media_item(s_name, area))
        delete_padx = (5, 0) if action_button_added else (0, 0)
        delete_media_button.pack(side="left", padx=delete_padx)


def add_media_to_note(media_display_area: ctk.CTkScrollableFrame):
    """Adds selected media files (image/pdf) to the currently active note."""
    print("--- Add Media to Note request ---")
    note_id = cfg.current_note_in_editor.get("id")
    if not note_id:
        messagebox.showwarning("Cannot Add Media", "Please save the note before attaching media files.",
                               parent=cfg.main_app_window)
        print("WARN: Add media requested but no note is currently active (or saved).")
        return
    if not cfg.current_master_key:
        messagebox.showerror("Key Error", "Cannot encrypt media: Master key is missing.", parent=cfg.main_app_window)
        log_security_event(f"Media attachment failed for note {note_id} - key missing.")
        return
    if not media_display_area or not media_display_area.winfo_exists():
        print("ERROR: Media display area is missing, cannot update UI after adding media.")
        messagebox.showerror("UI Error", "Cannot attach media: Media display area is not available.",
                             parent=cfg.main_app_window)
        return

    try:
        cfg.MEDIA_FOLDER.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"ERROR: Could not create/ensure media folder '{cfg.MEDIA_FOLDER}': {e}")
        log_security_event(f"Failed to ensure media folder {cfg.MEDIA_FOLDER}: {e}")
        messagebox.showerror("Folder Error", f"Cannot access the media storage folder:\n{e}", parent=cfg.main_app_window)
        return

    file_paths = filedialog.askopenfilenames(
        title="Select Media Files to Attach (Images or PDF)",
        filetypes=[("Media Files", "*.png *.jpg *.jpeg *.gif *.bmp *.pdf"),
                   ("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp"),
                   ("PDF Files", "*.pdf"),
                   ("All files", "*.*")],
        parent=cfg.main_app_window
    )

    if not file_paths:
        print("DEBUG: No files selected for media attachment.")
        return

    print(f"DEBUG: User selected {len(file_paths)} file(s) for attachment. Processing...")
    added_media_refs: List[Dict[str, str]] = []
    errors: List[str] = []

    for f_path_str in file_paths:
        f_path = Path(f_path_str)
        original_name = f_path.name
        print(f"  Processing: {original_name}")
        try:
            with open(f_path, 'rb') as f_orig:
                original_content = f_orig.read()
            if not original_content:
                print(f"    WARN: Skipping empty file: {original_name}")
                errors.append(f"Skipped empty file: {original_name}")
                continue

            original_ext = f_path.suffix.lower()
            file_type = "pdf" if original_ext == ".pdf" else "image"
            stored_name = str(uuid.uuid4()) + (original_ext if original_ext else ".dat") + ".enc"
            stored_file_path: Path = cfg.MEDIA_FOLDER / stored_name

            print(f"    Encrypting {len(original_content)} bytes as type '{file_type}'...")
            encrypted_content = encrypt_data(original_content, cfg.current_master_key)

            print(f"    Saving encrypted data to: {stored_file_path}")
            with open(stored_file_path, 'wb') as f_enc:
                f_enc.write(encrypted_content)

            new_ref = {"original_name": original_name, "stored_name": stored_name, "type": file_type}
            added_media_refs.append(new_ref)
            print(f"    Successfully processed and saved as: {stored_name}")
            log_security_event(f"Attached media '{original_name}' as {stored_name} to note {note_id}")

        except FileNotFoundError:
            err_msg = f"File not found during processing: {original_name}"
            print(f"    ERROR: {err_msg}")
            errors.append(err_msg)
        except OSError as e:
            err_msg = f"OS error processing '{original_name}': {e}"
            print(f"    ERROR: {err_msg}")
            trace()
            errors.append(err_msg)
            log_security_event(f"OS error attaching '{original_name}': {e}")
        except (ValueError, InvalidToken) as crypto_err:
            err_msg = f"Encryption/Decryption related error for '{original_name}': {crypto_err}"
            print(f"    ERROR: {err_msg}")
            trace()
            errors.append(err_msg)
            log_security_event(f"Crypto error attaching '{original_name}': {crypto_err}")
        except Exception as e:
            err_msg = f"Unexpected error processing '{original_name}': {e}"
            print(f"    ERROR: {err_msg}")
            trace()
            errors.append(err_msg)
            log_security_event(f"Unexpected error attaching '{original_name}': {e}")

    if added_media_refs:
        print(f"DEBUG: {len(added_media_refs)} media items processed successfully. Updating notes data...")
        try:
            notes_data = load_notes_data()
            if notes_data is None:
                raise Exception("Failed to reload notes data before updating with new media!")

            note_found_in_data = False
            for i, note in enumerate(notes_data):
                if note.get("id") == note_id:
                    if 'media_files' not in notes_data[i] or not isinstance(notes_data[i]['media_files'], list):
                        notes_data[i]['media_files'] = []
                    notes_data[i]['media_files'].extend(added_media_refs)
                    note_found_in_data = True
                    break

            if not note_found_in_data:
                raise Exception(f"Note ID '{note_id}' disappeared from data file before media could be linked.")

            save_notes_data(notes_data)

            if 'media_files' not in cfg.current_note_in_editor or not isinstance(cfg.current_note_in_editor['media_files'], list):
                cfg.current_note_in_editor['media_files'] = []
            cfg.current_note_in_editor["media_files"].extend(added_media_refs)

            print("DEBUG: Notes data updated successfully with new media references.")
            log_security_event(f"Updated note {note_id} data with {len(added_media_refs)} new media items.")
            refresh_media_display(media_display_area)

        except Exception as update_err:
            print(f"CRITICAL ERROR: Failed to update/save notes data after processing media: {update_err}")
            log_security_event(f"CRITICAL: Failed note update after media add for {note_id}: {update_err}")
            trace()
            added_files_str = ", ".join([ref.get('original_name', 'Unknown') for ref in added_media_refs])
            critical_error_msg = f"CRITICAL SAVE FAILED!\nCould not link {len(added_media_refs)} newly added file(s) ({added_files_str[:100]}...) to the note in the data file.\n\nError: {update_err}\n\nThe encrypted files might exist in the vault but are not associated with the note."
            errors.append(critical_error_msg)

    if errors:
        critical_link_errors = [e for e in errors if "CRITICAL SAVE FAILED" in e]
        other_errors = [e for e in errors if "CRITICAL SAVE FAILED" not in e]
        error_summary = ""
        if critical_link_errors:
            error_summary += "\n".join(critical_link_errors) + "\n\n"
        if other_errors:
            error_summary += "Errors occurred processing some files:\n- " + "\n- ".join(other_errors)
        messagebox.showerror("Errors Adding Media", error_summary.strip(), parent=cfg.main_app_window)
    elif added_media_refs:
        messagebox.showinfo("Media Added", f"{len(added_media_refs)} file(s) were successfully attached to the note.",
                            parent=cfg.main_app_window)

    print("--- Add Media process finished ---")


def delete_media_item(stored_name_to_delete: str, media_display_area: ctk.CTkScrollableFrame):
    """Removes a media item reference from the note and deletes the corresponding file."""
    print(f"--- Delete Media Item request: {stored_name_to_delete} ---")
    note_id = cfg.current_note_in_editor.get("id")
    if not note_id:
        print("ERROR: No note active, cannot delete media.")
        return
    if not stored_name_to_delete:
        print("ERROR: Invalid stored_name provided for media deletion.")
        messagebox.showerror("Error", "Cannot delete media: Invalid reference.", parent=cfg.main_app_window)
        return
    if not media_display_area or not media_display_area.winfo_exists():
        print("ERROR: Media display area invalid, cannot update UI after deletion.")
        messagebox.showerror("UI Error", "Cannot delete media: Media display area is not available.",
                             parent=cfg.main_app_window)
        return

    original_name = f"(Unknown: {stored_name_to_delete})"
    media_list_in_state = cfg.current_note_in_editor.get("media_files", [])
    if isinstance(media_list_in_state, list):
        for item in media_list_in_state:
            if isinstance(item, dict) and item.get("stored_name") == stored_name_to_delete:
                original_name = item.get("original_name", stored_name_to_delete)
                break

    confirm = messagebox.askyesno("Confirm Media Deletion",
                                  f"Remove the media item:\n'{original_name}'\n\n"
                                  f"This will also permanently delete the associated encrypted file from the vault.\n"
                                  "This action CANNOT BE UNDONE.",
                                  icon='warning', default='no', parent=cfg.main_app_window)
    if not confirm:
        print("DEBUG: Media item deletion cancelled.")
        return

    print(f"DEBUG: Deletion confirmed for media item '{original_name}' (Stored: '{stored_name_to_delete}').")
    log_security_event(f"Deletion initiated for media '{original_name}' ({stored_name_to_delete}) from note {note_id}.")

    try:
        print("DEBUG: Loading notes data to remove media reference...")
        notes_data = load_notes_data()
        if notes_data is None:
            raise Exception("Failed to load notes data before attempting media reference deletion.")

        note_found_in_data = False
        ref_removed_from_data = False
        media_actually_existed_in_note = False

        for i, note in enumerate(notes_data):
            if note.get("id") == note_id:
                note_found_in_data = True
                current_media_list = note.get('media_files', [])
                if not isinstance(current_media_list, list):
                    print(f"WARN: Invalid 'media_files' structure in note {note_id}. Skipping media removal.")
                    break
                original_len = len(current_media_list)
                updated_media_list = [item for item in current_media_list
                                      if not (isinstance(item, dict) and item.get("stored_name") == stored_name_to_delete)]
                if len(updated_media_list) < original_len:
                    notes_data[i]['media_files'] = updated_media_list
                    ref_removed_from_data = True
                    media_actually_existed_in_note = True
                    print(f"DEBUG: Media reference '{stored_name_to_delete}' removed from note data (ID: {note_id}).")
                else:
                    media_actually_existed_in_note = False
                    print(f"WARN: Media reference '{stored_name_to_delete}' not found in saved data for note {note_id}.")
                break
        if not note_found_in_data:
            raise Exception(f"Note ID '{note_id}' was not found in data file during media deletion process.")

        if ref_removed_from_data:
            print("DEBUG: Saving updated notes data after removing media reference...")
            save_notes_data(notes_data)
            log_security_event(f"Removed media reference {stored_name_to_delete} from note {note_id} data.")

        cfg.current_note_in_editor['media_files'] = [item for item in cfg.current_note_in_editor.get('media_files', [])
                                                      if not (isinstance(item, dict) and item.get("stored_name") == stored_name_to_delete)]
        print("DEBUG: Media reference removed from runtime editor state.")

        file_path: Path = cfg.MEDIA_FOLDER / stored_name_to_delete
        print(f"DEBUG: Attempting to delete media file from disk: {file_path}")
        try:
            if file_path.is_file():
                file_path.unlink()
                print("DEBUG: Physical media file deleted successfully.")
                log_security_event(f"Deleted physical media file: {stored_name_to_delete}")
            else:
                print("WARN: Physical media file not found on disk (already deleted or mismatch?).")
                if media_actually_existed_in_note:
                    log_security_event(f"Warning: Media ref {stored_name_to_delete} existed in note {note_id} but file missing on disk.")
                    if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                        messagebox.showwarning("File Missing",
                                               f"Removed link for '{original_name}', but the corresponding file was not found in the vault.",
                                               parent=cfg.main_app_window)
        except OSError as del_err:
            print(f"ERROR deleting media file {file_path}: {del_err}")
            log_security_event(f"OS Error deleting media file {stored_name_to_delete}: {del_err}")
            if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                messagebox.showwarning("File Deletion Error",
                                       f"Removed the link for '{original_name}', but failed to delete the physical file from the vault:\n{del_err}",
                                       parent=cfg.main_app_window)
        except Exception as e_del_gen:
            print(f"ERROR unexpected error deleting media file {file_path}: {e_del_gen}")
            log_security_event(f"Unexpected error deleting media file {stored_name_to_delete}: {e_del_gen}")
            trace()
            if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                messagebox.showwarning("File Deletion Error",
                                       f"Removed the link for '{original_name}', but encountered an unexpected error deleting the file:\n{e_del_gen}",
                                       parent=cfg.main_app_window)

        print("DEBUG: Refreshing media display area after deletion...")
        refresh_media_display(media_display_area)
        print("--- Media item deletion process complete ---")

    except Exception as e:
        print(f"ERROR during media item deletion process for {stored_name_to_delete}: {e}")
        log_security_event(f"Failed media deletion for {stored_name_to_delete} from note {note_id}: {e}")
        trace()
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            messagebox.showerror("Media Deletion Failed",
                                 f"An unexpected error occurred while trying to delete the media item:\n{e}",
                                 parent=cfg.main_app_window)
        try:
            if media_display_area and media_display_area.winfo_exists():
                refresh_media_display(media_display_area)
        except:
            pass
