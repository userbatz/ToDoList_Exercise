#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
To-Do List sencillo con Python + Tkinter + SQLite
-------------------------------------------------
Características:
1) Agregar tareas (título + estado pendiente/completada).
2) Corregir/actualizar tareas seleccionadas.
3) Mostrar todas las tareas en una tabla (Treeview).
4) Marcar tareas como completadas.
5) Persistencia en SQLite (archivo tasks.db en el mismo directorio).

Ejecutar:
    python3 todo_tk_sqlite.py
"""

import os
import sqlite3
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

DB_NAME = "tasks.db"

# -----------------------------
# Capa de datos (SQLite)
# -----------------------------
class TaskDB:
    def __init__(self, db_path=DB_NAME):
        self.db_path = db_path
        self._ensure_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _ensure_db(self):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    status INTEGER NOT NULL DEFAULT 0,  -- 0 = pendiente, 1 = completada
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)")
            conn.commit()

    def create_task(self, title: str, status: int = 0):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO tasks (title, status, created_at) VALUES (?, ?, ?)",
                (title.strip(), int(status), now),
            )
            conn.commit()
            return cur.lastrowid

    def update_task(self, task_id: int, title: str, status: int):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE tasks SET title = ?, status = ? WHERE id = ?",
                (title.strip(), int(status), int(task_id)),
            )
            conn.commit()
            return cur.rowcount

    def set_completed(self, task_id: int):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE tasks SET status = 1 WHERE id = ?",
                (int(task_id),),
            )
            conn.commit()
            return cur.rowcount

    def fetch_all(self):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, title, status, created_at FROM tasks ORDER BY id DESC"
            )
            return cur.fetchall()

    def fetch_one(self, task_id: int):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, title, status, created_at FROM tasks WHERE id = ?",
                (int(task_id),),
            )
            return cur.fetchone()


# -----------------------------
# Capa de UI (Tkinter)
# -----------------------------
class ToDoApp(tk.Frame):
    STATUS_MAP = {"Pendiente": 0, "Completada": 1}
    STATUS_LABEL = {0: "Pendiente", 1: "Completada"}

    def __init__(self, master=None):
        super().__init__(master)
        self.master.title("Gestor de Tareas — Python + SQLite + Tkinter")
        self.master.geometry("820x520")
        self.master.minsize(780, 480)

        # DB
        self.db = TaskDB()

        # Estado de edición
        self.current_task_id = None  # None => modo crear; int => modo editar

        # Estilos
        self._setup_style()

        # Layout principal
        self._build_form()
        self._build_table()
        self._build_buttons()

        # Cargar datos iniciales
        self.load_tasks()

    # ---------- Estilos ----------
    def _setup_style(self):
        style = ttk.Style()
        # Usar un tema moderno si está disponible
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TButton", padding=6)
        style.configure("Header.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Muted.TLabel", foreground="#555")
        style.configure("Success.TLabel", foreground="#0a7d00")

    # ---------- Construcción UI ----------
    def _build_form(self):
        form = ttk.LabelFrame(self, text="Formulario de Tarea")
        form.grid(row=0, column=0, sticky="ew", padx=4, pady=4)
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Título:", style="Header.TLabel").grid(
            row=0, column=0, padx=6, pady=6, sticky="w"
        )
        self.title_var = tk.StringVar()
        self.title_entry = ttk.Entry(form, textvariable=self.title_var)
        self.title_entry.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        self.title_entry.bind("<Return>", lambda e: self.save_task())

        ttk.Label(form, text="Estado:", style="Header.TLabel").grid(
            row=1, column=0, padx=6, pady=6, sticky="w"
        )
        self.status_var = tk.StringVar(value="Pendiente")
        self.status_combo = ttk.Combobox(
            form, textvariable=self.status_var, values=list(self.STATUS_MAP.keys()), state="readonly"
        )
        self.status_combo.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        # Botones del form
        form_btns = ttk.Frame(form)
        form_btns.grid(row=0, column=2, rowspan=2, padx=6, pady=6, sticky="ns")
        self.save_btn = ttk.Button(form_btns, text="Guardar", command=self.save_task)
        self.save_btn.grid(row=0, column=0, padx=4, pady=4, sticky="ew")

        self.clear_btn = ttk.Button(form_btns, text="Limpiar", command=self.clear_form)
        self.clear_btn.grid(row=1, column=0, padx=4, pady=4, sticky="ew")

    # self.grid(row=0, column=0, sticky="nsew")  # Usaremos pack en main()
    # self.master.rowconfigure(0, weight=1)
    # self.master.columnconfigure(0, weight=1)

    def _build_table(self):
        table_frame = ttk.LabelFrame(self, text="Tareas")
        table_frame.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        columns = ("id", "title", "status", "created_at")
        self.tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode="browse", height=10
        )

        self.tree.heading("id", text="ID")
        self.tree.heading("title", text="Título")
        self.tree.heading("status", text="Estado")
        self.tree.heading("created_at", text="Creado")

        self.tree.column("id", width=60, anchor="center")
        self.tree.column("title", width=360, stretch=True)
        self.tree.column("status", width=120, anchor="center")
        self.tree.column("created_at", width=180, anchor="center")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Eventos
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.tree.bind("<Double-1>", self.on_tree_double_click)

        # Menú contextual
        self._build_context_menu()

    def _build_context_menu(self):
        self.ctx_menu = tk.Menu(self, tearoff=0)
        self.ctx_menu.add_command(label="Editar", command=self.edit_selected)
        self.ctx_menu.add_command(label="Marcar como completada", command=self.complete_selected)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="Refrescar", command=self.load_tasks)

        def show_menu(event):
            try:
                self.tree.selection_set(self.tree.identify_row(event.y))
                self.ctx_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.ctx_menu.grab_release()

        self.tree.bind("<Button-3>", show_menu)

    def _build_buttons(self):
        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, sticky="ew", padx=4, pady=4)
        btns.columnconfigure(4, weight=1)

        self.new_btn = ttk.Button(btns, text="Nueva tarea", command=self.new_task_mode)
        self.new_btn.grid(row=0, column=0, padx=4, pady=4)

        self.edit_btn = ttk.Button(btns, text="Editar seleccionada", command=self.edit_selected)
        self.edit_btn.grid(row=0, column=1, padx=4, pady=4)

        self.complete_btn = ttk.Button(btns, text="Marcar completada", command=self.complete_selected)
        self.complete_btn.grid(row=0, column=2, padx=4, pady=4)

        self.refresh_btn = ttk.Button(btns, text="Mostrar todas", command=self.load_tasks)
        self.refresh_btn.grid(row=0, column=3, padx=4, pady=4)

        self.counter_lbl = ttk.Label(btns, text="", style="Muted.TLabel")
        self.counter_lbl.grid(row=0, column=4, padx=4, pady=4, sticky="e")

    # ---------- Lógica ----------
    def load_tasks(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        rows = self.db.fetch_all()
        for row in rows:
            id_, title, status, created = row
            status_text = self.STATUS_LABEL.get(status, "Pendiente")
            self.tree.insert("", "end", iid=str(id_), values=(id_, title, status_text, created))

        total = len(rows)
        pending = sum(1 for r in rows if r[2] == 0)
        completed = total - pending
        self.counter_lbl.config(text=f"Total: {total}  |  Pendientes: {pending}  |  Completadas: {completed}")

    def on_tree_select(self, _event=None):
        # Podríamos mostrar info adicional si se desea
        pass

    def on_tree_double_click(self, _event=None):
        self.edit_selected()

    def _get_selected_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return int(sel[0])

    def new_task_mode(self):
        self.current_task_id = None
        self.title_var.set("")
        self.status_var.set("Pendiente")
        self.save_btn.config(text="Guardar")
        self.title_entry.focus_set()

    def edit_selected(self):
        task_id = self._get_selected_id()
        if task_id is None:
            messagebox.showinfo("Editar", "Selecciona una tarea para editar.")
            return

        data = self.db.fetch_one(task_id)
        if not data:
            messagebox.showerror("Error", "No se encontró la tarea seleccionada.")
            return

        _, title, status, _created = data
        self.current_task_id = task_id
        self.title_var.set(title)
        self.status_var.set(self.STATUS_LABEL.get(status, "Pendiente"))
        self.save_btn.config(text="Actualizar")
        self.title_entry.focus_set()

    def complete_selected(self):
        task_id = self._get_selected_id()
        if task_id is None:
            messagebox.showinfo("Completar", "Selecciona una tarea.")
            return

        updated = self.db.set_completed(task_id)
        if updated:
            self.load_tasks()
            messagebox.showinfo("Completada", f"Tarea #{task_id} marcada como completada.")
        else:
            messagebox.showwarning("Aviso", "No se pudo actualizar el estado.")

    def clear_form(self):
        self.new_task_mode()

    def save_task(self):
        title = self.title_var.get().strip()
        status_text = self.status_var.get()
        status = self.STATUS_MAP.get(status_text, 0)

        if not title:
            messagebox.showwarning("Validación", "El título no puede estar vacío.")
            self.title_entry.focus_set()
            return

        if self.current_task_id is None:
            # Crear nueva
            task_id = self.db.create_task(title, status)
            self.load_tasks()
            self.new_task_mode()
            messagebox.showinfo("Guardado", f"Tarea creada (ID: {task_id}).")
        else:
            # Actualizar existente
            updated = self.db.update_task(self.current_task_id, title, status)
            self.load_tasks()
            self.new_task_mode()
            if updated:
                messagebox.showinfo("Actualizado", "La tarea fue actualizada correctamente.")
            else:
                messagebox.showwarning("Aviso", "No se realizaron cambios.")

# -----------------------------
# Entrypoint
# -----------------------------
def main():
    root = tk.Tk()
    # Asegurar que el frame principal se expanda correctamente
    # Usar pack para el frame principal
    app = ToDoApp(master=root)
    app.pack(fill="both", expand=True)
    app.mainloop()

if __name__ == "__main__":
    main()
