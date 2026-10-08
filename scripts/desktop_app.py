from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docvault.agent.core.config import get_settings
from docvault.agent.core.database import get_connection, init_db, row_to_dict
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.watched_folders import add_watched_folder, effective_watch_folders, remove_watched_folder
from docvault.agent.pipeline.processor import process_document
from docvault.agent.runtime import AgentRuntime


class DocVaultDesktopApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("DocVault Desktop")
        self.geometry("1180x760")
        self.minsize(980, 640)
        self.runtime: AgentRuntime | None = None
        self.selected_document_id: int | None = None
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._configure_style()
        self._build_ui()
        init_db()
        self.refresh_all()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f5f7fa")
        style.configure("Panel.TFrame", background="#ffffff", relief="solid", borderwidth=1)
        style.configure("TLabel", background="#f5f7fa", foreground="#101828", font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background="#ffffff")
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"), background="#0f2636", foreground="#ffffff")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), background="#0f2636", foreground="#c9d7e2")
        style.configure("Metric.TLabel", background="#ffffff", foreground="#101828", font=("Segoe UI", 20, "bold"))
        style.configure("Muted.TLabel", background="#ffffff", foreground="#667085")
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = tk.Frame(self, bg="#0f2636", padx=22, pady=18)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="DocVault Desktop", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Choose approved folders, start monitoring, then review what DocVault understood.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w")
        self.agent_state = tk.Label(header, text="Agent stopped", bg="#fee4e2", fg="#b42318", padx=12, pady=6, font=("Segoe UI", 10, "bold"))
        self.agent_state.grid(row=0, column=1, rowspan=2, sticky="e")

        steps = ttk.Frame(self, padding=(18, 14, 18, 8))
        steps.grid(row=1, column=0, sticky="ew")
        steps.columnconfigure((0, 1, 2), weight=1)
        self._step_card(steps, 0, "1. Approve folders", "Pick folders DocVault may watch.")
        self._step_card(steps, 1, "2. Start monitoring", "Existing and new files are processed.")
        self._step_card(steps, 2, "3. Review results", "Check RED/YELLOW items before trusting them.")

        body = ttk.Frame(self, padding=(18, 0, 18, 18))
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)

        top = ttk.Frame(body)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        top.columnconfigure(0, weight=2)
        top.columnconfigure(1, weight=1)

        folders_panel = ttk.Frame(top, style="Panel.TFrame", padding=14)
        folders_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        folders_panel.columnconfigure(0, weight=1)
        ttk.Label(folders_panel, text="Approved Folders", style="Panel.TLabel", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")
        self.folder_list = tk.Listbox(folders_panel, height=5, activestyle="dotbox", font=("Segoe UI", 10))
        self.folder_list.grid(row=1, column=0, columnspan=5, sticky="ew", pady=10)
        ttk.Button(folders_panel, text="Add Folder", command=self.add_folder, style="Primary.TButton").grid(row=2, column=0, sticky="w", padx=(0, 8))
        ttk.Button(folders_panel, text="Remove", command=self.remove_selected).grid(row=2, column=1, sticky="w", padx=(0, 8))
        ttk.Button(folders_panel, text="Start Monitoring", command=self.start_agent).grid(row=2, column=2, sticky="w", padx=(0, 8))
        ttk.Button(folders_panel, text="Stop", command=self.stop_agent).grid(row=2, column=3, sticky="w", padx=(0, 8))
        ttk.Button(folders_panel, text="Refresh", command=self.refresh_all).grid(row=2, column=4, sticky="w")

        health_panel = ttk.Frame(top, style="Panel.TFrame", padding=14)
        health_panel.grid(row=0, column=1, sticky="nsew")
        ttk.Label(health_panel, text="OCR Setup", style="Panel.TLabel", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.ocr_status = ttk.Label(health_panel, text="", style="Panel.TLabel", justify="left")
        self.ocr_status.pack(anchor="w", fill="x", pady=(10, 0))
        ttk.Button(health_panel, text="Open Web View", command=self.open_dashboard).pack(anchor="w", pady=(12, 0))

        main = ttk.PanedWindow(body, orient="horizontal")
        main.grid(row=1, column=0, sticky="nsew")

        left = ttk.Frame(main)
        right = ttk.Frame(main)
        main.add(left, weight=3)
        main.add(right, weight=2)

        metrics = ttk.Frame(left)
        metrics.pack(fill="x", pady=(0, 12))
        metrics.columnconfigure((0, 1, 2, 3), weight=1)
        self.metric_documents = self._metric(metrics, 0, "Documents")
        self.metric_review = self._metric(metrics, 1, "Review")
        self.metric_done = self._metric(metrics, 2, "Jobs Done")
        self.metric_green = self._metric(metrics, 3, "Auto Processed")

        docs_panel = ttk.Frame(left, style="Panel.TFrame", padding=14)
        docs_panel.pack(fill="both", expand=True)
        docs_panel.rowconfigure(1, weight=1)
        docs_panel.columnconfigure(0, weight=1)
        ttk.Label(docs_panel, text="Documents", style="Panel.TLabel", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")
        self.docs_tree = self._tree(docs_panel, ("id", "file", "type", "decision", "status", "confidence"))
        self.docs_tree.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        self.docs_tree.bind("<<TreeviewSelect>>", self.on_document_selected)

        review_panel = ttk.Frame(right, style="Panel.TFrame", padding=14)
        review_panel.pack(fill="both", expand=True, pady=(0, 12))
        review_panel.rowconfigure(1, weight=1)
        review_panel.columnconfigure(0, weight=1)
        ttk.Label(review_panel, text="Needs Your Review", style="Panel.TLabel", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")
        self.review_tree = self._tree(review_panel, ("id", "file", "type", "decision", "confidence"))
        self.review_tree.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        self.review_tree.bind("<<TreeviewSelect>>", self.on_review_selected)
        actions = ttk.Frame(review_panel, style="Panel.TFrame")
        actions.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(actions, text="Open File", command=self.open_selected_file).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Approve", command=self.approve_selected).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Reprocess", command=self.reprocess_selected).pack(side="left")

        details_panel = ttk.Frame(right, style="Panel.TFrame", padding=14)
        details_panel.pack(fill="both", expand=True)
        ttk.Label(details_panel, text="Selected Document", style="Panel.TLabel", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.details_text = tk.Text(details_panel, height=10, wrap="word", state="disabled", font=("Segoe UI", 10))
        self.details_text.pack(fill="both", expand=True, pady=(10, 0))

        self.after(5000, self._auto_refresh)

    def _step_card(self, parent: ttk.Frame, column: int, title: str, body: str) -> None:
        frame = ttk.Frame(parent, style="Panel.TFrame", padding=12)
        frame.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
        ttk.Label(frame, text=title, style="Panel.TLabel", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(frame, text=body, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

    def _metric(self, parent: ttk.Frame, column: int, label: str) -> ttk.Label:
        frame = ttk.Frame(parent, style="Panel.TFrame", padding=12)
        frame.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
        ttk.Label(frame, text=label, style="Muted.TLabel").pack(anchor="w")
        value = ttk.Label(frame, text="0", style="Metric.TLabel")
        value.pack(anchor="w", pady=(6, 0))
        return value

    def _tree(self, parent: ttk.Frame, columns: tuple[str, ...]) -> ttk.Treeview:
        tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
        widths = {"id": 45, "file": 230, "type": 145, "decision": 90, "status": 130, "confidence": 90}
        for column in columns:
            tree.heading(column, text=column.replace("_", " ").title())
            tree.column(column, width=widths.get(column, 120), anchor="w")
        return tree

    def add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Choose a folder DocVault may watch")
        if not folder:
            return
        try:
            add_watched_folder(Path(folder))
            if self.runtime:
                self.runtime.reload_watchers()
            messagebox.showinfo("Folder approved", "DocVault can now watch this folder.")
            self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("DocVault", str(exc))

    def remove_selected(self) -> None:
        selection = self.folder_list.curselection()
        if not selection:
            messagebox.showinfo("Remove folder", "Select a folder first.")
            return
        folder = self.folder_list.get(selection[0])
        if not messagebox.askyesno("Remove folder", f"Stop watching this folder?\n\n{folder}"):
            return
        remove_watched_folder(Path(folder))
        if self.runtime:
            self.runtime.reload_watchers()
        self.refresh_all()

    def start_agent(self) -> None:
        if self.runtime:
            messagebox.showinfo("DocVault", "Monitoring is already running.")
            return
        self.runtime = AgentRuntime(start_api=True)
        threading.Thread(target=self.runtime.start, daemon=True).start()
        self.agent_state.configure(text="Monitoring folders", bg="#dcfae6", fg="#18864b")
        self.after(1500, self.refresh_all)

    def stop_agent(self) -> None:
        if self.runtime:
            self.runtime.stop()
            self.runtime = None
        self.agent_state.configure(text="Agent stopped", bg="#fee4e2", fg="#b42318")
        self.refresh_all()

    def open_dashboard(self) -> None:
        settings = get_settings()
        webbrowser.open(f"http://{settings.host}:{settings.port}/")

    def refresh_all(self) -> None:
        self.folder_list.delete(0, tk.END)
        for folder in effective_watch_folders():
            self.folder_list.insert(tk.END, str(folder))
        self._refresh_metrics()
        self._refresh_documents()
        self._refresh_review()
        self._refresh_ocr_status()

    def _refresh_metrics(self) -> None:
        init_db()
        with get_connection() as conn:
            documents = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
            review = conn.execute("SELECT COUNT(*) AS c FROM documents WHERE status IN ('needs_review','review_recommended')").fetchone()["c"]
            done = conn.execute("SELECT COUNT(*) AS c FROM jobs WHERE status='done'").fetchone()["c"]
            green = conn.execute("SELECT COUNT(*) AS c FROM documents WHERE decision='GREEN'").fetchone()["c"]
        self.metric_documents.configure(text=str(documents))
        self.metric_review.configure(text=str(review))
        self.metric_done.configure(text=str(done))
        self.metric_green.configure(text=str(green))

    def _refresh_documents(self) -> None:
        self.docs_tree.delete(*self.docs_tree.get_children())
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY modified_at DESC LIMIT 300").fetchall()
        for row in rows:
            self.docs_tree.insert(
                "",
                tk.END,
                iid=f"doc-{row['id']}",
                values=(
                    row["id"],
                    row["current_filename"],
                    row["document_type"],
                    row["decision"],
                    row["status"],
                    f"{float(row['classification_confidence'] or 0):.2f}",
                ),
            )

    def _refresh_review(self) -> None:
        self.review_tree.delete(*self.review_tree.get_children())
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM documents WHERE status IN ('needs_review','review_recommended') ORDER BY modified_at DESC"
            ).fetchall()
        for row in rows:
            self.review_tree.insert(
                "",
                tk.END,
                iid=f"review-{row['id']}",
                values=(
                    row["id"],
                    row["current_filename"],
                    row["document_type"],
                    row["decision"],
                    f"{float(row['classification_confidence'] or 0):.2f}",
                ),
            )

    def _refresh_ocr_status(self) -> None:
        paddle = "installed" if importlib.util.find_spec("paddle") else "missing"
        pytess = "installed" if importlib.util.find_spec("pytesseract") else "missing"
        tesseract = shutil.which("tesseract") or self._known_tesseract_path()
        tesseract_text = str(tesseract) if tesseract else "missing"
        message = [
            f"Paddle runtime: {paddle}",
            f"Tesseract Python wrapper: {pytess}",
            f"Tesseract app: {tesseract_text}",
        ]
        if paddle == "missing" and (pytess == "missing" or not tesseract):
            message += ["", "OCR is not ready. Documents will stay RED until an OCR engine is available."]
        elif paddle == "missing":
            message += ["", "Paddle is missing, but Tesseract fallback can read documents."]
        self.ocr_status.configure(text="\n".join(message))

    @staticmethod
    def _known_tesseract_path() -> Path | None:
        for candidate in (
            Path(r"D:\tesseract\tesseract.exe"),
            Path(r"D:\Tesseract\tesseract.exe"),
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ):
            if candidate.exists():
                return candidate
        return None

    def on_document_selected(self, _event=None) -> None:
        self._select_from_tree(self.docs_tree, "doc-")

    def on_review_selected(self, _event=None) -> None:
        self._select_from_tree(self.review_tree, "review-")

    def _select_from_tree(self, tree: ttk.Treeview, prefix: str) -> None:
        selection = tree.selection()
        if not selection:
            return
        document_id = int(selection[0].replace(prefix, ""))
        self.selected_document_id = document_id
        self._load_details(document_id)

    def _load_details(self, document_id: int) -> None:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
            fields = conn.execute("SELECT field_name, field_value, confidence FROM fields WHERE document_id=?", (document_id,)).fetchall()
            ocr = conn.execute("SELECT text FROM ocr_text WHERE document_id=? ORDER BY page_number LIMIT 1", (document_id,)).fetchone()
        if not row:
            return
        lines = [
            f"File: {row['current_filename']}",
            f"Type: {row['document_type']}",
            f"Decision: {row['decision']} ({float(row['classification_confidence'] or 0):.2f})",
            f"Status: {row['status']}",
            f"Path: {row['current_path']}",
            "",
            "Extracted fields:",
        ]
        if fields:
            lines.extend([f"  {field['field_name']}: {field['field_value']} ({float(field['confidence'] or 0):.2f})" for field in fields])
        else:
            lines.append("  No fields extracted.")
        lines.extend(["", "OCR preview:", (ocr["text"][:800] if ocr and ocr["text"] else "No OCR text stored.")])
        self._set_text(self.details_text, "\n".join(lines))

    def open_selected_file(self) -> None:
        row = self._selected_document_row()
        if not row:
            messagebox.showinfo("Open file", "Select a document first.")
            return
        path = Path(row["current_path"])
        if not path.exists():
            messagebox.showerror("Open file", "The file is missing on disk.")
            return
        subprocess.Popen(["explorer", "/select,", str(path)])

    def approve_selected(self) -> None:
        row = self._selected_document_row()
        if not row:
            messagebox.showinfo("Approve", "Select a review item first.")
            return
        with get_connection() as conn:
            conn.execute("UPDATE documents SET status='approved', modified_at=CURRENT_TIMESTAMP WHERE id=?", (row["id"],))
        self.refresh_all()
        self._load_details(row["id"])

    def reprocess_selected(self) -> None:
        row = self._selected_document_row()
        if not row:
            messagebox.showinfo("Reprocess", "Select a document first.")
            return
        path = Path(row["current_path"])
        if not path.exists():
            messagebox.showerror("Reprocess", "The file is missing on disk.")
            return
        try:
            process_document(path, sha256_file(path), reprocess_document_id=int(row["id"]))
            self.refresh_all()
            self._load_details(int(row["id"]))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Reprocess failed", str(exc))

    def _selected_document_row(self):
        if self.selected_document_id is None:
            return None
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id=?", (self.selected_document_id,)).fetchone()
            return row_to_dict(row)

    @staticmethod
    def _set_text(widget: tk.Text, value: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert(tk.END, value)
        widget.configure(state="disabled")

    def _auto_refresh(self) -> None:
        self.refresh_all()
        self.after(5000, self._auto_refresh)

    def on_close(self) -> None:
        self.stop_agent()
        self.destroy()


if __name__ == "__main__":
    app = DocVaultDesktopApp()
    app.mainloop()
