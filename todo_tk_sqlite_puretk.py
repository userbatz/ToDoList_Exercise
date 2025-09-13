#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
To-Do List (PURE Tk + SQLite) — compat macOS
- Evita ttk y temas (causantes de ventanas en blanco en algunos Tk antiguos).
- Usa Listbox para mostrar tareas.
- CRUD básico: agregar, editar, marcar completada.
"""

import sqlite3
from datetime import datetime
import tkinter as tk
from tkinter import messagebox

DB_NAME = "tasks.db"

def tk_version():
    root = tk.Tk()
    v = root.tk.call("info", "patchlevel")
    root.destroy()
    return v

class TaskDB:
    def __init__(self, db_path=DB_NAME):
        self.db_path = db_path
        self._ensure_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _ensure_db(self):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    status INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def create_task(self, title: str, status: int = 0):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("INSERT INTO tasks (title, status, created_at) VALUES (?, ?, ?)", (title.strip(), int(status), now))
            conn.commit()
            return c.lastrowid

    def update_task(self, task_id: int, title: str, status: int):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("UPDATE tasks SET title = ?, status = ? WHERE id = ?", (title.strip(), int(status), int(task_id)))
            conn.commit()
            return c.rowcount

    def set_completed(self, task_id: int):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("UPDATE tasks SET status = 1 WHERE id = ?", (int(task_id),))
            conn.commit()

    def fetch_all(self):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("SELECT id, title, status, created_at FROM tasks ORDER BY id DESC")
            return c.fetchall()

    def fetch_one(self, task_id: int):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("SELECT id, title, status, created_at FROM tasks WHERE id = ?", (int(task_id),))
            return c.fetchone()


class App:
    STATUS_LABEL = {0: "Pendiente", 1: "Completada"}
    STATUS_VALUE = {"Pendiente": 0, "Completada": 1}

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Gestor de Tareas — Python + SQLite + Tk (compat)")
        self.root.minsize(720, 480)

        # DB
        self.db = TaskDB()
        self.current_task_id = None

        # ----- Formulario -----
        form = tk.Frame(root, padx=10, pady=8)
        form.pack(fill="x")

        tk.Label(form, text="Título:", font=("Helvetica", 12, "bold")).grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar()
        self.title_entry = tk.Entry(form, textvariable=self.title_var, width=60)
        self.title_entry.grid(row=0, column=1, padx=8, pady=4, sticky="w")
        self.title_entry.bind("<Return>", lambda e: self.save_task())

        tk.Label(form, text="Estado:", font=("Helvetica", 12, "bold")).grid(row=1, column=0, sticky="w")
        self.status_var = tk.StringVar(value="Pendiente")
        self.status_menu = tk.OptionMenu(form, self.status_var, "Pendiente", "Completada")
        self.status_menu.grid(row=1, column=1, padx=8, pady=4, sticky="w")

        tk.Button(form, text="Guardar", command=self.save_task).grid(row=0, column=2, padx=6, pady=4, sticky="ew")
        tk.Button(form, text="Limpiar", command=self.clear_form).grid(row=1, column=2, padx=6, pady=4, sticky="ew")

        # ----- Lista -----
        list_frame = tk.Frame(root, padx=10, pady=8)
        list_frame.pack(fill="both", expand=True)

        self.listbox = tk.Listbox(list_frame, height=16, activestyle="dotbox")
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<Double-Button-1>", lambda e: self.edit_selected())

        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=scrollbar.set)

        # ----- Botones -----
        btns = tk.Frame(root, padx=10, pady=4)
        btns.pack(fill="x")
        tk.Button(btns, text="Nueva tarea", command=self.new_task_mode).pack(side="left", padx=4)
        tk.Button(btns, text="Editar seleccionada", command=self.edit_selected).pack(side="left", padx=4)
        tk.Button(btns, text="Marcar completada", command=self.complete_selected).pack(side="left", padx=4)
        tk.Button(btns, text="Mostrar todas", command=self.load_tasks).pack(side="left", padx=4)

        self.counter_lbl = tk.Label(btns, text="")
        self.counter_lbl.pack(side="right")

        # Cargar datos
        self.load_tasks()

    # ----- Helpers -----
    def _selected_id(self):
        sel = self.listbox.curselection()
        if not sel:
            return None
        # Guardamos el id en un atributo 'iid' en el texto: "[ID] título (estado)"
        text = self.listbox.get(sel[0])
        try:
            left = text.split("]")[0]
            tid = int(left.replace("[", "").strip())
            return tid
        except Exception:
            return None

    def _format_row(self, row):
        tid, title, status, created = row
        return f"[{tid}] {title} — {self.STATUS_LABEL.get(status, 'Pendiente')} — {created}"

    # ----- Acciones -----
    def load_tasks(self):
        self.listbox.delete(0, tk.END)
        rows = self.db.fetch_all()
        for r in rows:
            self.listbox.insert(tk.END, self._format_row(r))
        total = len(rows)
        pending = sum(1 for r in rows if r[2] == 0)
        self.counter_lbl.config(text=f"Total: {total}  |  Pendientes: {pending}  |  Completadas: {total - pending}")

    def new_task_mode(self):
        self.current_task_id = None
        self.title_var.set("")
        self.status_var.set("Pendiente")
        self.title_entry.focus_set()

    def edit_selected(self):
        tid = self._selected_id()
        if tid is None:
            messagebox.showinfo("Editar", "Selecciona una tarea primero.")
            return
        data = self.db.fetch_one(tid)
        if not data:
            messagebox.showerror("Error", "No se encontró la tarea.")
            return
        _, title, status, _ = data
        self.current_task_id = tid
        self.title_var.set(title)
        self.status_var.set(self.STATUS_LABEL.get(status, "Pendiente"))
        self.title_entry.focus_set()

    def complete_selected(self):
        tid = self._selected_id()
        if tid is None:
            messagebox.showinfo("Completar", "Selecciona una tarea primero.")
            return
        self.db.set_completed(tid)
        self.load_tasks()

    def clear_form(self):
        self.new_task_mode()

    def save_task(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Validación", "El título no puede estar vacío.")
            self.title_entry.focus_set()
            return
        status = self.STATUS_VALUE.get(self.status_var.get(), 0)
        if self.current_task_id is None:
            self.db.create_task(title, status)
        else:
            self.db.update_task(self.current_task_id, title, status)
        self.load_tasks()
        self.new_task_mode()


def main():
    # Mostrar versión de Tk en consola para diagnóstico
    print("Tk version:", tk_version())
    root = tk.Tk()
    app = App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
