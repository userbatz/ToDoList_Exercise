#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
To-Do List (Tkinter + SQLite) — versión macOS friendly
- Corrige casos donde en algunos Tk de macOS la ventana aparecía en blanco.
- Usa 'pack' para el contenedor principal y 'grid' dentro de cada sección.
- Incluye manejo de errores de inicialización y tema de respaldo ('aqua'/'clam').
"""

import sqlite3
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

DB_NAME = "tasks.db"


# -----------------------------
# Capa de datos
# -----------------------------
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
                    status INTEGER NOT NULL DEFAULT 0, -- 0 pendiente, 1 completada
                    created_at TEXT NOT NULL
                )
                """
            )
            c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)")
            conn.commit()

    def create_task(self, title: str, status: int = 0):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            c = conn.cursor()
            c.execute(
                "INSERT INTO tasks (title, status, created_at) VALUES (?, ?, ?)",
                (title.strip(), int(status), now),
            )
            conn.commit()
            return c.lastrowid

    def update_task(self, task_id: int, title: str, status: int):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute(
                "UPDATE tasks SET title = ?, status = ? WHERE id = ?",
                (title.strip(), int(status), int(task_id)),
            )
            conn.commit()
            return c.rowcount

    def set_completed(self, task_id: int):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("UPDATE tasks SET status = 1 WHERE id = ?", (int(task_id),))
            conn.commit()
            return c.rowcount

    def fetch_all(self):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("SELECT id, title, status, created_at FROM tasks ORDER BY id DESC")
            return c.fetchall()

    def fetch_one(self, task_id: int):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute(
                "SELECT id, title, status, created_at FROM tasks WHERE id = ?",
                (int(task_id),),
            )
            return c.fetchone()


# -----------------------------
# UI
# -----------------------------
class ToDoApp(ttk.Frame):
    STATUS_MAP = {"Pendiente": 0, "Completada": 1}
    STATUS_LABEL = {0: "Pendiente", 1: "Completada"}

    def __init__(self, master: tk.Tk):
        super().__init__(master)
        master.title("Gestor de Tareas — Python + SQLite + Tkinter")
        master.minsize(780, 520)

        # Estilo/tema — manejar macOS
        style = ttk.Style()
        try:
            # En macOS, 'aqua' está disponible; si no, usar 'clam'
            theme = "aqua" if "aqua" in style.theme_names() else "clam"
            style.theme_use(theme)
        except tk.TclError:
            pass
        style.configure("TButton", padding=6)
        style.configure("Header.TLabel", font=("Helvetica", 12, "bold"))

        # Contenedor principal con PACK (evita problemas de render en algunos Tk)
        self.pack(fill="both", expand=True, padx=10, pady=10)

        # DB
        self.db = TaskDB()

        # Estado de edición
        self.current_task_id = None

        try:
            self._build_form()     # top
            self._build_table()    # middle
            self._build_buttons()  # bottom
            self.load_tasks()
        except Exception as e:
            messagebox.showerror("Error de inicialización", str(e))
            raise

    # --------- Secciones ---------
    def _build_form(self):
        form = ttk.LabelFrame(self, text="Formulario de Tarea")
        form.pack(fill="x", padx=4, pady=4)

        for i in range(3):
            form.columnconfigure(i, weight=1 if i == 1 else 0)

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
            form,
            textvariable=self.status_var,
            values=list(self.STATUS_MAP.keys()),
            state="readonly",
            width=18,
        )
        self.status_combo.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        form_btns = ttk.Frame(form)
        form_btns.grid(row=0, column=2, rowspan=2, padx=6, pady=6, sticky="nse")
        ttk.Button(form_btns, text="Guardar", command=self.save_task).grid(
            row=0, column=0, padx=4, pady=4, sticky="ew"
        )
        ttk.Button(form_btns, text="Limpiar", command=self.clear_form).grid(
            row=1, column=0, padx=4, pady=4, sticky="ew"
        )

    def _build_table(self):
        frame = ttk.LabelFrame(self, text="Tareas")
        frame.pack(fill="both", expand=True, padx=4, pady=4)

        columns = ("id", "title", "status", "created_at")
        self.tree = ttk.Treeview(
            frame, columns=columns, show="headings", selectmode="browse"
        )
        for col, text, width, anchor in [
            ("id", "ID", 60, "center"),
            ("title", "Título", 360, "w"),
            ("status", "Estado", 120, "center"),
            ("created_at", "Creado", 160, "center"),
        ]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor=anchor, stretch=True if col == "title" else False)

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        # Eventos y menú contextual
        self.tree.bind("<Double-1>", self.on_tree_double_click)
        self.ctx_menu = tk.Menu(self, tearoff=0)
        self.ctx_menu.add_command(label="Editar", command=self.edit_selected)
        self.ctx_menu.add_command(label="Marcar como completada", command=self.complete_selected)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="Refrescar", command=self.load_tasks)
        self.tree.bind("<Button-3>", self._popup_context)

    def _popup_context(self, event):
        try:
            self.tree.selection_set(self.tree.identify_row(event.y))
            self.ctx_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.ctx_menu.grab_release()

    def _build_buttons(self):
        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=4, pady=4)

        ttk.Button(btns, text="Nueva tarea", command=self.new_task_mode).pack(side="left", padx=4)
        ttk.Button(btns, text="Editar seleccionada", command=self.edit_selected).pack(side="left", padx=4)
        ttk.Button(btns, text="Marcar completada", command=self.complete_selected).pack(side="left", padx=4)
        ttk.Button(btns, text="Mostrar todas", command=self.load_tasks).pack(side="left", padx=4)

        self.counter_lbl = ttk.Label(btns, text="")
        self.counter_lbl.pack(side="right")

    # --------- Lógica ---------
    def load_tasks(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.db.fetch_all()
        for id_, title, status, created in rows:
            self.tree.insert("", "end", iid=str(id_), values=(id_, title, self.STATUS_LABEL.get(status, "Pendiente"), created))
        total = len(rows)
        pending = sum(1 for r in rows if r[2] == 0)
        self.counter_lbl.config(text=f"Total: {total}  |  Pendientes: {pending}  |  Completadas: {total - pending}")

    def _get_selected_id(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def new_task_mode(self):
        self.current_task_id = None
        self.title_var.set("")
        self.status_var.set("Pendiente")
        self.title_entry.focus_set()

    def edit_selected(self):
        tid = self._get_selected_id()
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
        tid = self._get_selected_id()
        if tid is None:
            messagebox.showinfo("Completar", "Selecciona una tarea primero.")
            return
        if self.db.set_completed(tid):
            self.load_tasks()

    def clear_form(self):
        self.new_task_mode()

    def on_tree_double_click(self, _):
        self.edit_selected()

    def save_task(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Validación", "El título no puede estar vacío.")
            self.title_entry.focus_set()
            return
        status = self.STATUS_MAP.get(self.status_var.get(), 0)
        if self.current_task_id is None:
            self.db.create_task(title, status)
        else:
            self.db.update_task(self.current_task_id, title, status)
        self.load_tasks()
        self.new_task_mode()


def main():
    # Opcional: silenciar advertencia de Tk en macOS si molesta
    # import os; os.environ["TK_SILENCE_DEPRECATION"] = "1"
    root = tk.Tk()
    app = ToDoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
