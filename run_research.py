#!/usr/bin/env python3
"""
Deep Research Engine — Standalone Desktop Application

A self-contained tkinter GUI that runs the deep research pipeline
without Docker, AgentField server, or a web browser.

Just double-click run_research.sh (Linux/Mac) or run_research.bat (Windows).
"""

import asyncio
import datetime
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog

# ---------------------------------------------------------------------------
# 1.  Load .env BEFORE any other project imports so API keys are available
# ---------------------------------------------------------------------------
def load_dotenv(path=".env"):
    """Minimal .env loader — no extra dependency needed."""
    if not os.path.isfile(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and value:
                os.environ.setdefault(key, value)


# Find the project root (where this file lives)
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(PROJECT_ROOT)
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


# ---------------------------------------------------------------------------
# 2.  Monkey-patch agentfield BEFORE importing main.py
# ---------------------------------------------------------------------------
import standalone_shim

# We need to intercept `from agentfield import Agent, AIConfig`
import importlib
import types

# Create a fake agentfield module
fake_agentfield = types.ModuleType("agentfield")
fake_agentfield.Agent = standalone_shim.StandaloneAgent
fake_agentfield.AIConfig = standalone_shim.AIConfig
sys.modules["agentfield"] = fake_agentfield


# ---------------------------------------------------------------------------
# 3.  NOW import main (it will use our shim instead of real agentfield)
# ---------------------------------------------------------------------------
import main as research_engine


# ---------------------------------------------------------------------------
# 4.  Tkinter GUI
# ---------------------------------------------------------------------------
class DeepResearchApp:
    """Main desktop application window."""

    ANALYSIS_DEPTHS = [
        ("Quick Brief", "ANALYTICAL_BRIEF"),
        ("Standard Report", "STANDARD_REPORT"),
        ("Deep Analysis", "DEEP_ANALYSIS"),
    ]

    TENSION_LENSES = [
        ("Balanced", "balanced"),
        ("Optimistic (Bull)", "bull"),
        ("Cautious (Bear)", "bear"),
    ]

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Deep Research Engine")
        self.root.geometry("960x760")
        self.root.minsize(750, 550)

        # Dark theme colours
        self.BG = "#0f172a"
        self.FG = "#e2e8f0"
        self.ACCENT = "#6366f1"
        self.SURFACE = "#1e293b"
        self.MUTED = "#94a3b8"
        self.SUCCESS = "#22c55e"
        self.ERROR = "#ef4444"

        self.root.configure(bg=self.BG)

        # Style
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=self.BG, foreground=self.FG, fieldbackground=self.SURFACE)
        style.configure("TFrame", background=self.BG)
        style.configure("TLabel", background=self.BG, foreground=self.FG)
        style.configure("TLabelframe", background=self.BG, foreground=self.ACCENT)
        style.configure("TLabelframe.Label", background=self.BG, foreground=self.ACCENT)
        style.configure("Accent.TButton", background=self.ACCENT, foreground="white")
        style.map("Accent.TButton", background=[("active", "#4f46e5")])
        style.configure("TScale", background=self.BG, troughcolor=self.SURFACE)

        self._running = False
        self._build_ui()

        # Wire up note callback to the standalone agent
        research_engine.app.set_note_callback(self._on_note)

    # ---- UI Construction ----

    def _build_ui(self):
        # Main container
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        # ----- Header -----
        hdr = ttk.Frame(main)
        hdr.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(hdr, text="🔬 Deep Research Engine", font=("Helvetica", 18, "bold"),
                  foreground=self.ACCENT).pack(side=tk.LEFT)
        ttk.Label(hdr, text="Standalone Mode", font=("Helvetica", 10),
                  foreground=self.MUTED).pack(side=tk.LEFT, padx=(10, 0))

        # ----- Query Input -----
        qf = ttk.LabelFrame(main, text="Research Query", padding=8)
        qf.pack(fill=tk.X, pady=(0, 8))

        self.query_text = tk.Text(qf, height=3, wrap=tk.WORD,
                                  bg=self.SURFACE, fg=self.FG,
                                  insertbackground=self.FG,
                                  font=("Helvetica", 12),
                                  relief=tk.FLAT, padx=8, pady=6)
        self.query_text.pack(fill=tk.X)
        self.query_text.insert("1.0", "What companies are investing in AI chips?")

        # ----- Settings -----
        sf = ttk.LabelFrame(main, text="Settings", padding=8)
        sf.pack(fill=tk.X, pady=(0, 8))

        row1 = ttk.Frame(sf)
        row1.pack(fill=tk.X, pady=2)

        # Research Focus (depth 1-5)
        ttk.Label(row1, text="Focus (depth):").pack(side=tk.LEFT, padx=(0, 4))
        self.focus_var = tk.IntVar(value=3)
        focus_scale = ttk.Scale(row1, from_=1, to=5, variable=self.focus_var,
                                orient=tk.HORIZONTAL, length=120)
        focus_scale.pack(side=tk.LEFT, padx=(0, 12))
        self.focus_lbl = ttk.Label(row1, text="3", width=2, foreground=self.ACCENT)
        self.focus_lbl.pack(side=tk.LEFT, padx=(0, 16))
        focus_scale.configure(command=lambda v: self.focus_lbl.configure(text=str(int(float(v)))))

        # Research Scope (breadth 1-5)
        ttk.Label(row1, text="Scope (breadth):").pack(side=tk.LEFT, padx=(0, 4))
        self.scope_var = tk.IntVar(value=3)
        scope_scale = ttk.Scale(row1, from_=1, to=5, variable=self.scope_var,
                                orient=tk.HORIZONTAL, length=120)
        scope_scale.pack(side=tk.LEFT, padx=(0, 12))
        self.scope_lbl = ttk.Label(row1, text="3", width=2, foreground=self.ACCENT)
        self.scope_lbl.pack(side=tk.LEFT, padx=(0, 16))
        scope_scale.configure(command=lambda v: self.scope_lbl.configure(text=str(int(float(v)))))

        row2 = ttk.Frame(sf)
        row2.pack(fill=tk.X, pady=2)

        # Max loops
        ttk.Label(row2, text="Max loops:").pack(side=tk.LEFT, padx=(0, 4))
        self.loops_var = tk.IntVar(value=3)
        loops_spin = ttk.Spinbox(row2, from_=1, to=10, textvariable=self.loops_var,
                                 width=4)
        loops_spin.pack(side=tk.LEFT, padx=(0, 16))

        # Parallel streams
        ttk.Label(row2, text="Parallel streams:").pack(side=tk.LEFT, padx=(0, 4))
        self.streams_var = tk.IntVar(value=2)
        streams_spin = ttk.Spinbox(row2, from_=1, to=6, textvariable=self.streams_var,
                                   width=4)
        streams_spin.pack(side=tk.LEFT, padx=(0, 16))

        # Tension lens
        ttk.Label(row2, text="Perspective:").pack(side=tk.LEFT, padx=(0, 4))
        self.lens_var = tk.StringVar(value="balanced")
        lens_combo = ttk.Combobox(row2, textvariable=self.lens_var, width=16,
                                  values=[name for name, _ in self.TENSION_LENSES],
                                  state="readonly")
        lens_combo.current(0)
        lens_combo.pack(side=tk.LEFT, padx=(0, 16))

        # Analysis depth
        ttk.Label(row2, text="Depth:").pack(side=tk.LEFT, padx=(0, 4))
        self.depth_var = tk.StringVar(value="ANALYTICAL_BRIEF")
        depth_combo = ttk.Combobox(row2, textvariable=self.depth_var, width=16,
                                   values=[name for name, _ in self.ANALYSIS_DEPTHS],
                                   state="readonly")
        depth_combo.current(0)
        depth_combo.pack(side=tk.LEFT)

        # ----- Buttons -----
        bf = ttk.Frame(main)
        bf.pack(fill=tk.X, pady=(0, 8))

        self.run_btn = tk.Button(
            bf, text="▶  Start Research", font=("Helvetica", 12, "bold"),
            bg=self.ACCENT, fg="white", activebackground="#4f46e5",
            activeforeground="white", relief=tk.FLAT, padx=20, pady=6,
            command=self._on_start,
        )
        self.run_btn.pack(side=tk.LEFT)

        self.stop_btn = tk.Button(
            bf, text="■  Stop", font=("Helvetica", 11),
            bg=self.ERROR, fg="white", activebackground="#dc2626",
            activeforeground="white", relief=tk.FLAT, padx=14, pady=6,
            command=self._on_stop, state=tk.DISABLED,
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.save_btn = tk.Button(
            bf, text="💾  Save Report", font=("Helvetica", 11),
            bg=self.SURFACE, fg=self.FG, activebackground="#334155",
            activeforeground=self.FG, relief=tk.FLAT, padx=14, pady=6,
            command=self._on_save, state=tk.DISABLED,
        )
        self.save_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.status_lbl = ttk.Label(bf, text="Ready", foreground=self.MUTED,
                                    font=("Helvetica", 10))
        self.status_lbl.pack(side=tk.RIGHT)

        # ----- Notebook (tabs) for log + output -----
        nb = ttk.Notebook(main)
        nb.pack(fill=tk.BOTH, expand=True)

        # Log tab
        log_frame = ttk.Frame(nb)
        nb.add(log_frame, text="  Activity Log  ")
        self.log_text = scrolledtext.ScrolledText(
            log_frame, wrap=tk.WORD, bg="#020617", fg=self.MUTED,
            font=("Consolas", 10), relief=tk.FLAT, padx=8, pady=6,
            state=tk.DISABLED, insertbackground=self.FG,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # Report tab
        report_frame = ttk.Frame(nb)
        nb.add(report_frame, text="  Research Report  ")
        self.report_text = scrolledtext.ScrolledText(
            report_frame, wrap=tk.WORD, bg="#020617", fg=self.FG,
            font=("Helvetica", 11), relief=tk.FLAT, padx=12, pady=8,
            state=tk.DISABLED, insertbackground=self.FG,
        )
        self.report_text.pack(fill=tk.BOTH, expand=True)

        # Entities tab
        entities_frame = ttk.Frame(nb)
        nb.add(entities_frame, text="  Entities & Evidence  ")
        self.entities_text = scrolledtext.ScrolledText(
            entities_frame, wrap=tk.WORD, bg="#020617", fg=self.FG,
            font=("Consolas", 10), relief=tk.FLAT, padx=8, pady=6,
            state=tk.DISABLED, insertbackground=self.FG,
        )
        self.entities_text.pack(fill=tk.BOTH, expand=True)

        self._nb = nb

    # ---- Actions ----

    def _get_lens_value(self) -> str:
        name = self.lens_var.get()
        for display_name, value in self.TENSION_LENSES:
            if display_name == name:
                return value
        return "balanced"

    def _get_depth_value(self) -> str:
        name = self.depth_var.get()
        for display_name, value in self.ANALYSIS_DEPTHS:
            if display_name == name:
                return value
        return "ANALYTICAL_BRIEF"

    def _on_start(self):
        query = self.query_text.get("1.0", tk.END).strip()
        if not query:
            messagebox.showwarning("No Query", "Please enter a research query.")
            return

        # Validate API keys
        if not os.environ.get("OPENROUTER_API_KEY") and not os.environ.get("OLLAMA_BASE_URL"):
            messagebox.showerror(
                "Missing API Key",
                "No OPENROUTER_API_KEY found in .env file.\n\n"
                "Edit the .env file in the project folder and add your key.\n"
                "Get one free at: https://openrouter.ai/keys"
            )
            return

        self._running = True
        self.run_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)
        self.save_btn.configure(state=tk.DISABLED)
        self._clear_outputs()
        self._set_status("Researching…", self.ACCENT)

        params = dict(
            query=query,
            research_focus=int(self.focus_var.get()),
            research_scope=int(self.scope_var.get()),
            max_research_loops=int(self.loops_var.get()),
            num_parallel_streams=int(self.streams_var.get()),
            tension_lens=self._get_lens_value(),
            analysis_depth=self._get_depth_value(),
        )

        # Run the research in a background thread with its own event loop
        thread = threading.Thread(target=self._run_research, args=(params,), daemon=True)
        thread.start()

    def _on_stop(self):
        self._running = False
        self._set_status("Stopping…", self.ERROR)
        self._log("⏹ Research stopped by user.")
        self._finish()

    def _on_save(self):
        content = self.report_text.get("1.0", tk.END).strip()
        if not content:
            return
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"research_report_{ts}.md"
        path = filedialog.asksaveasfilename(
            defaultextension=".md",
            filetypes=[("Markdown", "*.md"), ("Text", "*.txt"), ("All", "*.*")],
            initialfile=default_name,
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self._log(f"💾 Report saved to: {path}")

    # ---- Research Execution ----

    def _run_research(self, params: dict):
        """Runs in a background thread with its own asyncio event loop."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(self._async_research(params))
            if result and self._running:
                self.root.after(0, self._display_results, result)
        except Exception as e:
            self.root.after(0, self._on_error, str(e))
        finally:
            loop.close()
            self.root.after(0, self._finish)

    async def _async_research(self, params: dict):
        """Actually call the research pipeline."""
        self.root.after(0, self._log, f"🔬 Starting research: {params['query'][:80]}…")
        self.root.after(0, self._log, f"   Focus={params['research_focus']}  Scope={params['research_scope']}  "
                                       f"Loops={params['max_research_loops']}  Streams={params['num_parallel_streams']}")

        result = await research_engine.execute_deep_research(**params)
        return result

    # ---- Display ----

    def _display_results(self, result):
        """Populate the Report and Entities tabs from the DocumentResponse."""
        try:
            pkg = result.research_package if hasattr(result, "research_package") else {}

            # Report tab — show the generated document
            doc = pkg.get("document", "")
            if isinstance(doc, dict):
                doc = doc.get("content", "") or doc.get("text", "") or str(doc)

            if doc:
                self._set_text(self.report_text, doc)
            else:
                # Fallback: show the core thesis + key discoveries
                parts = []
                if pkg.get("core_thesis"):
                    parts.append(f"# Core Thesis\n{pkg['core_thesis']}\n")
                if pkg.get("key_discoveries"):
                    parts.append("# Key Discoveries")
                    for d in pkg["key_discoveries"]:
                        parts.append(f"- {d}")
                if parts:
                    self._set_text(self.report_text, "\n".join(parts))
                else:
                    self._set_text(self.report_text, str(pkg))

            # Entities tab
            entities_parts = []
            entities = pkg.get("entities", [])
            if entities:
                entities_parts.append(f"=== ENTITIES ({len(entities)}) ===\n")
                for e in entities:
                    if isinstance(e, dict):
                        entities_parts.append(f"  [{e.get('type', '?')}] {e.get('name', '?')}")
                        entities_parts.append(f"    {e.get('summary', '')}\n")

            relationships = pkg.get("relationships", [])
            if relationships:
                entities_parts.append(f"\n=== RELATIONSHIPS ({len(relationships)}) ===\n")
                for r in relationships:
                    if isinstance(r, dict):
                        entities_parts.append(
                            f"  {r.get('source_entity', '?')} --[{r.get('relationship_type', '?')}]--> "
                            f"{r.get('target_entity', '?')}"
                        )
                        entities_parts.append(f"    {r.get('description', '')}\n")

            evidence = pkg.get("article_evidence", [])
            if evidence:
                entities_parts.append(f"\n=== EVIDENCE ({len(evidence)}) ===\n")
                for ev in evidence[:20]:  # Cap display
                    if isinstance(ev, dict):
                        entities_parts.append(f"  Article #{ev.get('article_id', '?')}: {ev.get('relevance_summary', '')}")
                        for fact in ev.get("facts", [])[:3]:
                            entities_parts.append(f"    • {fact}")
                        entities_parts.append("")

            sources = pkg.get("source_articles", [])
            if sources:
                entities_parts.append(f"\n=== SOURCES ({len(sources)}) ===\n")
                for s in sources:
                    if isinstance(s, dict):
                        entities_parts.append(f"  [{s.get('id', '?')}] {s.get('title', '?')}")
                        entities_parts.append(f"      {s.get('url', '')}\n")

            if entities_parts:
                self._set_text(self.entities_text, "\n".join(entities_parts))

            # Show metadata
            meta = result.metadata if hasattr(result, "metadata") else {}
            if isinstance(meta, dict):
                total = meta.get("total_orchestration_time_seconds", "?")
                self._log(f"✅ Research complete in {total}s")

            self.save_btn.configure(state=tk.NORMAL)
            self._nb.select(1)  # Switch to report tab
            self._set_status("Complete", self.SUCCESS)
        except Exception as e:
            self._log(f"⚠️ Error displaying results: {e}")
            # Still show raw data
            self._set_text(self.report_text, str(result))
            self.save_btn.configure(state=tk.NORMAL)

    def _on_error(self, error_msg: str):
        self._log(f"❌ Error: {error_msg}")
        self._set_status("Error", self.ERROR)
        messagebox.showerror("Research Error", f"An error occurred:\n\n{error_msg}")

    def _finish(self):
        self._running = False
        self.run_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)

    # ---- Helpers ----

    def _on_note(self, message: str):
        """Called from the research engine's app.note() — may be from any thread."""
        self.root.after(0, self._log, f"📋 {message}")

    def _log(self, message: str):
        """Append a line to the activity log (must be called from main thread)."""
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{ts}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_text(self, widget, text: str):
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", text)
        widget.configure(state=tk.DISABLED)

    def _clear_outputs(self):
        for w in (self.log_text, self.report_text, self.entities_text):
            w.configure(state=tk.NORMAL)
            w.delete("1.0", tk.END)
            w.configure(state=tk.DISABLED)

    def _set_status(self, text: str, color: str):
        self.status_lbl.configure(text=text, foreground=color)


# ---------------------------------------------------------------------------
# 5.  Entry point
# ---------------------------------------------------------------------------
def main():
    root = tk.Tk()

    # Set icon if available
    try:
        root.iconphoto(False, tk.PhotoImage(data=""))
    except Exception:
        pass

    app = DeepResearchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
