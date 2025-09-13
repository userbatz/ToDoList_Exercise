#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
To-Do List — PySide6 (Qt) + SQLite
Funciona en macOS/Windows/Linux sin Tkinter.

Requisitos:
    pip install PySide6

Ejecución:
    python3 todo_qt_sqlite.py
"""

import sys
import sqlite3
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QDialog, QLabel,
    QLineEdit, QComboBox, QFormLayout, QDialogButtonBox
)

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
                    status INTEGER NOT NULL DEFAULT 0,  -- 0=pendiente,1=completada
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
            cur.execute("UPDATE tasks SET status = 1 WHERE id = ?", (int(task_id),))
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
# Diálogo para crear/editar
# -----------------------------
class TaskDialog(QDialog):
    def __init__(self, parent=None, title="Nueva tarea", data=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(420, 140)

        self.title_edit = QLineEdit()
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Pendiente", "Completada"])

        if data:
            self.title_edit.setText(data.get("title", ""))
            self.status_combo.setCurrentIndex(1 if data.get("status", 0) == 1 else 0)

        form = QFormLayout()
        form.addRow("Título:", self.title_edit)
        form.addRow("Estado:", self.status_combo)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)

    def get_values(self):
        title = self.title_edit.text().strip()
        status = 1 if self.status_combo.currentText() == "Completada" else 0
        return title, status


# -----------------------------
# Ventana principal
# -----------------------------
class MainWindow(QWidget):
    STATUS_LABEL = {0: "Pendiente", 1: "Completada"}

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gestor de Tareas — Python + SQLite + Qt")
        self.resize(860, 520)

        self.db = TaskDB()
        self._build_ui()
        self.load_tasks()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # Botonera
        btns = QHBoxLayout()
        self.add_btn = QPushButton("Nueva tarea")
        self.edit_btn = QPushButton("Editar seleccionada")
        self.complete_btn = QPushButton("Marcar completada")
        self.refresh_btn = QPushButton("Mostrar todas")

        self.add_btn.clicked.connect(self.add_task)
        self.edit_btn.clicked.connect(self.edit_task)
        self.complete_btn.clicked.connect(self.complete_task)
        self.refresh_btn.clicked.connect(self.load_tasks)

        for b in (self.add_btn, self.edit_btn, self.complete_btn, self.refresh_btn):
            btns.addWidget(b)
        btns.addStretch(1)

        layout.addLayout(btns)

        # Tabla
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ID", "Título", "Estado", "Creado"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setColumnWidth(0, 80)
        self.table.setColumnWidth(1, 420)
        self.table.setColumnWidth(2, 140)
        self.table.setColumnWidth(3, 180)
        self.table.doubleClicked.connect(self.edit_task)

        layout.addWidget(self.table)

        # Barra inferior
        bottom = QHBoxLayout()
        self.counter_lbl = QLabel("")
        bottom.addStretch(1)
        bottom.addWidget(self.counter_lbl)
        layout.addLayout(bottom)

    # Helpers
    def _selected_task_id(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if not item:
            return None
        try:
            return int(item.text())
        except ValueError:
            return None

    def _set_row(self, r, id_, title, status, created):
        self.table.setItem(r, 0, QTableWidgetItem(str(id_)))
        self.table.setItem(r, 1, QTableWidgetItem(title))
        self.table.setItem(r, 2, QTableWidgetItem(self.STATUS_LABEL.get(status, "Pendiente")))
        self.table.setItem(r, 3, QTableWidgetItem(created))

    # Acciones
    def load_tasks(self):
        rows = self.db.fetch_all()
        self.table.setRowCount(len(rows))
        for r, (id_, title, status, created) in enumerate(rows):
            self._set_row(r, id_, title, status, created)

        total = len(rows)
        pending = sum(1 for _id, _t, st, _c in rows if st == 0)
        self.counter_lbl.setText(f"Total: {total}  |  Pendientes: {pending}  |  Completadas: {total - pending}")

    def add_task(self):
        dlg = TaskDialog(self, "Nueva tarea")
        if dlg.exec() == QDialog.Accepted:
            title, status = dlg.get_values()
            if not title:
                QMessageBox.warning(self, "Validación", "El título no puede estar vacío.")
                return
            self.db.create_task(title, status)
            self.load_tasks()

    def edit_task(self):
        tid = self._selected_task_id()
        if tid is None:
            QMessageBox.information(self, "Editar", "Selecciona una fila primero.")
            return
        row = self.db.fetch_one(tid)
        if not row:
            QMessageBox.warning(self, "Error", "No se encontró la tarea.")
            return
        _id, title, status, _created = row
        dlg = TaskDialog(self, "Editar tarea", data={"title": title, "status": status})
        if dlg.exec() == QDialog.Accepted:
            new_title, new_status = dlg.get_values()
            if not new_title:
                QMessageBox.warning(self, "Validación", "El título no puede estar vacío.")
                return
            self.db.update_task(tid, new_title, new_status)
            self.load_tasks()

    def complete_task(self):
        tid = self._selected_task_id()
        if tid is None:
            QMessageBox.information(self, "Completar", "Selecciona una fila primero.")
            return
        self.db.set_completed(tid)
        self.load_tasks()


def main():
    app = QApplication(sys.argv)
    # En macOS, utilizar el estilo Fusion evita inconsistencias
    QApplication.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
