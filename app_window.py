# -*- coding: utf-8 -*-
"""
Main application window: sidebar, view switching, animation.
"""

import math
import tkinter as tk
from typing import Optional

import customtkinter as ctk
from tkinter import messagebox

import config as cfg
from utils import center_window
from security import log_security_event, clear_everything, activate_kill_switch
from inactivity import reset_inactivity_timer, update_countdown_label
from views import show_notes_view, show_settings_view, toggle_theme
from media_manager import get_thumbnail_placeholder


def return_to_login_screen():
    """Logs out the user and returns to the login screen."""
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists():
        print("WARN: Logout called but main window not found.")
        return

    confirm = messagebox.askyesno(
        "Confirm Logout",
        "Are you sure you want to log out and return to the login screen?",
        icon='question',
        parent=cfg.main_app_window
    )

    if not confirm:
        return

    log_security_event("User manually logged out.")

    if cfg.inactivity_timer_id:
        try: cfg.main_app_window.after_cancel(cfg.inactivity_timer_id)
        except (tk.TclError, ValueError): pass
        cfg.inactivity_timer_id = None
    if cfg.countdown_timer_id:
        try: cfg.main_app_window.after_cancel(cfg.countdown_timer_id)
        except (tk.TclError, ValueError): pass
        cfg.countdown_timer_id = None

    try:
        cfg.main_app_window.destroy()
    except tk.TclError:
        pass

    cfg.main_app_window = None
    cfg.current_master_key = None
    cfg.logged_in_user_mode = None
    cfg.dynamic_config_encryption_key_global = None
    cfg.config_data = {}
    cfg.notes_view_frame = None
    cfg.settings_view_frame = None
    cfg.current_active_view = None
    cfg.is_animating = False
    cfg.sidebar_buttons = {}
    cfg.current_note_in_editor = {"id": None, "title": None, "media_files": []}

    ctk.set_appearance_mode("System")
    from auth import show_login_screen
    show_login_screen()


# --- View Switching Animation ---

def ease_in_out_sine(progress: float) -> float:
    return -(math.cos(math.pi * progress) - 1) / 2


def set_sidebar_buttons_state(state: str = "normal"):
    for name, button in cfg.sidebar_buttons.items():
        if name in ["notes", "settings"] and button and button.winfo_exists():
            try: button.configure(state=state)
            except tk.TclError: pass


def switch_view(target_view_name: str):
    """Initiates the animated switch between 'notes' and 'settings' views."""
    if not cfg.main_app_window or not cfg.main_app_window.winfo_exists() or \
            not cfg.notes_view_frame or not cfg.notes_view_frame.winfo_exists() or \
            not cfg.settings_view_frame or not cfg.settings_view_frame.winfo_exists():
        print("ERROR: Cannot switch view - main window or view frames are missing.")
        cfg.is_animating = False
        set_sidebar_buttons_state("normal")
        return

    if cfg.is_animating: return
    if not cfg.current_active_view:
        if target_view_name == "notes":
            cfg.notes_view_frame.tkraise()
            cfg.notes_view_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            cfg.settings_view_frame.place_forget()
        else:
            cfg.settings_view_frame.tkraise()
            cfg.settings_view_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            cfg.notes_view_frame.place_forget()
        cfg.current_active_view = target_view_name
        return

    target_frame = cfg.notes_view_frame if target_view_name == "notes" else cfg.settings_view_frame
    current_frame = cfg.settings_view_frame if cfg.current_active_view == "settings" else cfg.notes_view_frame

    if target_frame == current_frame: return

    cfg.is_animating = True
    set_sidebar_buttons_state("disabled")

    try:
        if target_view_name == "notes":
            show_notes_view(target_frame)
        elif target_view_name == "settings":
            show_settings_view(target_frame)
    except Exception as build_err:
        print(f"ERROR: Failed to build target view '{target_view_name}': {build_err}")
        from utils import trace
        trace()
        messagebox.showerror("UI Error", f"Failed to load the {target_view_name} view.", parent=cfg.main_app_window)
        cfg.is_animating = False
        set_sidebar_buttons_state("normal")
        return

    if cfg.current_active_view == "notes":
        start_relx_current, end_relx_current = 0, -1
        start_relx_target, end_relx_target = 1, 0
    elif cfg.current_active_view == "settings":
        start_relx_current, end_relx_current = 0, 1
        start_relx_target, end_relx_target = -1, 0
    else:
        start_relx_current, end_relx_current = 0, -1
        start_relx_target, end_relx_target = 1, 0

    target_frame.tkraise()
    target_frame.place(relx=start_relx_target, rely=0, relwidth=1, relheight=1)
    current_frame.lower(belowThis=target_frame)

    animate_slide(current_frame, target_frame, start_relx_current, end_relx_current, start_relx_target, end_relx_target)


def animate_slide(outgoing_frame, incoming_frame, start_relx_out, end_relx_out, start_relx_in, end_relx_in,
                  duration_ms=350, steps=25):

    def _finalize(interrupted=True):
        if interrupted:
            if incoming_frame and incoming_frame.winfo_exists():
                incoming_frame.place(relx=end_relx_in, rely=0, relheight=1, relwidth=1)
            if outgoing_frame and outgoing_frame.winfo_exists() and outgoing_frame != incoming_frame:
                outgoing_frame.place_forget()
        cfg.is_animating = False
        if cfg.main_app_window and cfg.main_app_window.winfo_exists():
            set_sidebar_buttons_state("normal")

    if duration_ms <= 0 or steps <= 0:
        _finalize(interrupted=False)
        return

    step_delay = max(1, duration_ms // steps)
    current_step = [0]

    def _step(step):
        current_step[0] = step

        if not cfg.is_animating or not cfg.main_app_window or not cfg.main_app_window.winfo_exists():
            _finalize(interrupted=True)
            return

        progress = min(1.0, current_step[0] / max(1, steps - 1))
        eased_progress = ease_in_out_sine(progress)

        current_relx_out = start_relx_out + (end_relx_out - start_relx_out) * eased_progress
        current_relx_in = start_relx_in + (end_relx_in - start_relx_in) * eased_progress

        try:
            if outgoing_frame and outgoing_frame.winfo_exists():
                outgoing_frame.place(relx=current_relx_out, rely=0, relwidth=1, relheight=1)
            if incoming_frame and incoming_frame.winfo_exists():
                incoming_frame.place(relx=current_relx_in, rely=0, relwidth=1, relheight=1)
        except tk.TclError:
            _finalize(interrupted=True)
            return

        if current_step[0] < steps - 1:
            if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                cfg.main_app_window.after(step_delay, _step, current_step[0] + 1)
            else:
                _finalize(interrupted=True)
        else:
            # Finished
            try:
                if incoming_frame and incoming_frame.winfo_exists():
                    incoming_frame.place(relx=end_relx_in, rely=0, relwidth=1, relheight=1)
                    incoming_frame.tkraise()
                if outgoing_frame and outgoing_frame.winfo_exists() and outgoing_frame != incoming_frame:
                    outgoing_frame.place_forget()
            except tk.TclError:
                pass

            new_active_view = "notes" if incoming_frame == cfg.notes_view_frame else "settings"
            cfg.current_active_view = new_active_view
            cfg.is_animating = False
            if cfg.main_app_window and cfg.main_app_window.winfo_exists():
                set_sidebar_buttons_state("normal")

    if cfg.main_app_window and cfg.main_app_window.winfo_exists():
        cfg.main_app_window.after(20, _step, 0)
    else:
        _finalize(interrupted=True)


# --- Main Application Window ---

def open_main_application():
    """Sets up and runs the main application window after successful REAL login."""
    if cfg.logged_in_user_mode != 'real':
        print("CRITICAL SECURITY: Attempt to open main application in invalid mode.")
        log_security_event(f"Blocked main app access attempt in invalid mode: '{cfg.logged_in_user_mode}'")
        messagebox.showerror("Access Denied", "Invalid session mode. Cannot open main application.")
        return

    if not get_thumbnail_placeholder():
        messagebox.showerror("Startup Error", "Failed to create necessary image resources.\nMedia display might not work correctly.")

    current_app_theme = cfg.config_data.get("appearance_mode", "System")
    ctk.set_appearance_mode(current_app_theme)

    main_app = ctk.CTk()
    cfg.main_app_window = main_app
    main_app.title("DARX Secure Notebook - Main")
    center_window(main_app, 1050, 750)
    main_app.minsize(850, 600)

    main_app.grid_columnconfigure(0, weight=0, minsize=220)
    main_app.grid_columnconfigure(1, weight=1)
    main_app.grid_rowconfigure(0, weight=1)

    sidebar_frame = ctk.CTkFrame(main_app, width=220, corner_radius=0)
    sidebar_frame.grid(row=0, column=0, sticky="nsew")
    sidebar_frame.grid_rowconfigure(5, weight=1)
    sidebar_frame.grid_columnconfigure(0, weight=1)

    logo_label = ctk.CTkLabel(sidebar_frame, text="DARX Notebook", font=cfg.SIDEBAR_TITLE_FONT)
    logo_label.grid(row=0, column=0, padx=20, pady=(20, 15))

    main_content_frame = ctk.CTkFrame(main_app, corner_radius=0, fg_color="transparent")
    main_content_frame.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)

    cfg.notes_view_frame = ctk.CTkFrame(main_content_frame, corner_radius=0, fg_color="transparent")
    cfg.settings_view_frame = ctk.CTkFrame(main_content_frame, corner_radius=0, fg_color="transparent")

    cfg.sidebar_buttons = {}

    notes_button = ctk.CTkButton(sidebar_frame, text="My Notes", font=cfg.BUTTON_FONT, anchor="w",
                                 command=lambda: switch_view("notes"))
    notes_button.grid(row=1, column=0, padx=20, pady=8, sticky="ew")
    cfg.sidebar_buttons["notes"] = notes_button

    settings_button = ctk.CTkButton(sidebar_frame, text="Settings", font=cfg.BUTTON_FONT, anchor="w",
                                    command=lambda: switch_view("settings"))
    settings_button.grid(row=2, column=0, padx=20, pady=8, sticky="ew")
    cfg.sidebar_buttons["settings"] = settings_button

    back_to_login_button = ctk.CTkButton(sidebar_frame, text="Logout", font=cfg.BUTTON_FONT, anchor="w",
                                         command=return_to_login_screen)
    back_to_login_button.grid(row=3, column=0, padx=20, pady=8, sticky="ew")
    cfg.sidebar_buttons["back_to_login"] = back_to_login_button

    theme_button = ctk.CTkButton(sidebar_frame, text="Toggle Theme", font=cfg.BUTTON_FONT, anchor="w",
                                 command=toggle_theme)
    theme_button.grid(row=4, column=0, padx=20, pady=8, sticky="ew")
    cfg.sidebar_buttons["theme"] = theme_button

    kill_button = ctk.CTkButton(sidebar_frame, text="Kill Switch", font=cfg.BUTTON_FONT, anchor="w",
                                fg_color="#D32F2F", hover_color="#B71C1C",
                                command=activate_kill_switch)
    kill_button.grid(row=6, column=0, padx=20, pady=(15, 20), sticky="sew")
    cfg.sidebar_buttons["kill"] = kill_button

    cfg.is_animating = False
    show_notes_view(cfg.notes_view_frame)
    cfg.notes_view_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
    cfg.settings_view_frame.place(relx=1, rely=0, relwidth=1, relheight=1)
    cfg.current_active_view = "notes"

    status_bar_frame = ctk.CTkFrame(main_app, height=20, corner_radius=0, fg_color="transparent")
    status_bar_frame.place(relx=1.0, rely=1.0, anchor="se", x=0, y=0)

    cfg.countdown_label = ctk.CTkLabel(status_bar_frame, text="", font=cfg.COUNTDOWN_FONT, text_color="gray")
    cfg.countdown_label.pack(side="right", padx=(10, 5), pady=2)

    main_app.bind_all("<Motion>", reset_inactivity_timer, add='+')
    main_app.bind_all("<KeyPress>", reset_inactivity_timer, add='+')
    reset_inactivity_timer()
    update_countdown_label()

    def _handle_wipe_shortcut(event=None):
        log_security_event("SELF-WIPE TRIGGERED via keyboard shortcut (Ctrl-Alt-Shift-D).")
        clear_everything()

    main_app.bind_all("<Control-Alt-Shift-D>", _handle_wipe_shortcut)

    def on_main_window_close():
        log_security_event("Application window closed by user.")
        if cfg.main_app_window:
            cfg.main_app_window.destroy()

    main_app.protocol("WM_DELETE_WINDOW", on_main_window_close)

    main_app.mainloop()

    # Final cleanup
    cfg.main_app_window = None
    cfg.current_master_key = None
    cfg.logged_in_user_mode = None
    cfg.dynamic_config_encryption_key_global = None
    cfg.config_data = {}
    cfg.notes_view_frame = None
    cfg.settings_view_frame = None
    try:
        if tk._default_root:
            if cfg.inactivity_timer_id:
                tk._default_root.after_cancel(cfg.inactivity_timer_id)
            if cfg.countdown_timer_id:
                tk._default_root.after_cancel(cfg.countdown_timer_id)
    except Exception:
        pass
