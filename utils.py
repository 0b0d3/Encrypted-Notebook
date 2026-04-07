# -*- coding: utf-8 -*-
"""
Small utility helpers used across the application.
"""

import traceback
from typing import Union

import customtkinter as ctk
from tkinter import Toplevel


def center_window(win: Union[ctk.CTk, Toplevel], width: int, height: int):
    """Centers a window on the screen."""
    win.update_idletasks()
    screen_width = win.winfo_screenwidth()
    screen_height = win.winfo_screenheight()
    x = (screen_width / 2) - (width / 2)
    y = (screen_height / 2) - (height / 2)
    win.geometry(f'{width}x{height}+{int(x)}+{int(y)}')


def trace():
    """Prints the current traceback for debugging."""
    print("--- TRACEBACK ---")
    traceback.print_exc()
    print("-----------------")
