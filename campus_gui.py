"""GUI desktop untuk navigasi, simulasi, dan pengujian graf kampus."""

from copy import deepcopy
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from campus_network import create_default_campus_graph
from main_uas_demo import DEMO_SCENARIOS
from search_engine import (
    PAIR_COST_MATCH,
    PAIR_COST_MISMATCH,
    PAIR_REACHABILITY_MISMATCH,
    PAIR_UNREACHABLE,
    compare_algorithms,
    verification_summary,
    verify_all_pairs,
)

PROJECT_DIR = Path(__file__).resolve().parent
ALGORITHMS = {"A*": "astar", "UCS": "ucs", "BFS": "bfs"}
ALL_STATUSES = "Semua status"


def building_label(building):
    return f"[{building.id:02d}] {building.nama}"


def distance_label(result):
    return f"{result['total_distance_meters']:.1f} m" if result["success"] else "Tidak terjangkau"


def data_table(parent, columns, height):
    """Buat tabel dengan pengguliran vertikal dan horizontal."""
    panel = ttk.Frame(parent)
    panel.columnconfigure(0, weight=1)
    panel.rowconfigure(0, weight=1)
    tree = ttk.Treeview(panel, columns=tuple(name for name, _ in columns), show="headings", height=height)
    for name, width in columns:
        tree.heading(name, text=name)
        tree.column(name, width=width, minwidth=min(65, width), stretch=True)
    scroll_y = ttk.Scrollbar(panel, orient="vertical", command=tree.yview)
    scroll_x = ttk.Scrollbar(panel, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
    tree.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")
    scroll_x.grid(row=1, column=0, sticky="ew")
    return panel, tree


def replace_text(widget, text):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")


class CampusApp:
    def __init__(self, root, graph):
        self.root = root
        self.graph = graph
        self.buildings = sorted(graph.gedung_dict.values(), key=lambda building: building.id)
        self.road_ids = sorted(graph.active_edges | graph.closed_edges.keys())
        self.route_ids = None
        self.comparison = None
        self.map_figure = None
        self.map_canvas = None
        self.map_toolbar = None
        self.map_popup = None
        self.showing_base_map = False
        self.pair_rows = []
        self.events = Queue()

        root.title("Navigasi Kampus 1 UIN Malang")
        root.minsize(900, 650)
        width = min(1180, root.winfo_screenwidth() - 60)
        height = min(820, root.winfo_screenheight() - 100)
        root.geometry(f"{max(width, 900)}x{max(height, 650)}")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TNotebook.Tab", padding=(16, 8))
        style.configure("Treeview", rowheight=23)
        style.configure("Heading.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Action.TButton", background="#176552", foreground="white", padding=(12, 6))
        style.map("Action.TButton", background=[("disabled", "#697a76"), ("active", "#0d5140")])

        header = tk.Frame(root, background="#143b35", padx=18, pady=10)
        header.pack(fill="x")
        tk.Label(header, text="Navigasi Kampus 1 UIN Malang", background="#143b35", foreground="white",
                 font=("Segoe UI", 16, "bold")).pack(side="left")
        self.graph_status = tk.StringVar(root)
        tk.Label(header, textvariable=self.graph_status, background="#143b35", foreground="#dcebe7",
                 font=("Segoe UI", 10)).pack(side="right")

        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self.route_tab = ttk.Frame(self.tabs, padding=12)
        self.road_tab = ttk.Frame(self.tabs, padding=12)
        testing_tab = ttk.Frame(self.tabs, padding=12)
        building_tab = ttk.Frame(self.tabs, padding=12)
        for tab, name in ((self.route_tab, "Cari Rute"), (self.road_tab, "Simulasi Jalan"),
                          (testing_tab, "Pengujian"), (building_tab, "Daftar Gedung")):
            self.tabs.add(tab, text=name)

        self._build_route_tab()
        self._build_road_tab()
        self._build_testing_tab(testing_tab)
        self._build_building_tab(building_tab)
        self._refresh_roads()
        self._choose_route(1, 29)

    def _build_route_tab(self):
        sidebar = ttk.Frame(self.route_tab, padding=(0, 0, 12, 0))
        sidebar.pack(side="left", fill="y")
        main = ttk.Frame(self.route_tab)
        main.pack(side="left", fill="both", expand=True)

        ttk.Label(sidebar, text="Gedung asal dan tujuan", style="Heading.TLabel").pack(anchor="w")
        self.start_box = self._building_box(sidebar, "Asal")
        self.goal_box = self._building_box(sidebar, "Tujuan")
        ttk.Button(sidebar, text="Cari Rute", style="Action.TButton", command=self._find_route).pack(fill="x", pady=8)

        ttk.Label(sidebar, text="Skenario demo").pack(anchor="w", pady=(6, 2))
        self.scenario_box = ttk.Combobox(sidebar, state="readonly", values=[label for label, _, _ in DEMO_SCENARIOS])
        self.scenario_box.pack(fill="x")
        self.scenario_box.bind("<<ComboboxSelected>>", self._run_scenario)
        ttk.Button(sidebar, text="Jejak evaluasi A*", command=self._show_trace).pack(fill="x", pady=(10, 12))
        ttk.Separator(sidebar).pack(fill="x")
        self.route_status = ttk.Label(sidebar, text="", wraplength=235, style="Heading.TLabel")
        self.route_status.pack(fill="x", pady=(10, 5))
        path_panel = ttk.Frame(sidebar)
        path_panel.pack(fill="both", expand=True)
        self.route_path = tk.Text(path_panel, width=26, height=9, wrap="word", font=("Segoe UI", 10),
                                  state="disabled", relief="flat", padx=6, pady=6)
        path_scroll = ttk.Scrollbar(path_panel, orient="vertical", command=self.route_path.yview)
        self.route_path.configure(yscrollcommand=path_scroll.set)
        path_scroll.pack(side="right", fill="y")
        self.route_path.pack(side="left", fill="both", expand=True)

        map_controls = ttk.Frame(main)
        map_controls.pack(fill="x", pady=(0, 4))
        ttk.Label(map_controls, text="Gambar rute", style="Heading.TLabel").pack(side="left", padx=(0, 8))
        self.algorithm = ttk.Combobox(map_controls, values=tuple(ALGORITHMS), state="readonly", width=6)
        self.algorithm.set("A*")
        self.algorithm.pack(side="left")
        self.algorithm.bind("<<ComboboxSelected>>", lambda _event: self._show_selected_route())
        ttk.Button(map_controls, text="Simpan PNG", command=self._save_map).pack(side="right")
        ttk.Button(map_controls, text="Perbesar", command=self._show_large_map).pack(side="right", padx=5)
        self.base_map_button = ttk.Button(map_controls, text="Peta dasar", command=self._toggle_base_map)
        self.base_map_button.pack(side="right")
        self.map_frame = ttk.Frame(main)
        self.map_frame.pack(fill="both", expand=True)

        metrics_panel, self.route_metrics = data_table(main, (
            ("Algoritma", 80), ("Jarak", 110), ("Ruas", 55), ("Ekspansi", 75), ("Ditarik", 65), ("Waktu (ms)", 85),
        ), height=3)
        metrics_panel.pack(fill="x", pady=(5, 0))

    def _building_box(self, parent, label):
        ttk.Label(parent, text=label).pack(anchor="w", pady=(6, 2))
        box = ttk.Combobox(parent, values=[building_label(building) for building in self.buildings], width=31)
        box.pack(fill="x")
        box.bind("<KeyRelease>", lambda event: self._filter_building_box(box, event))
        box.bind("<Return>", lambda _event: self._find_route())
        return box

    def _filter_building_box(self, box, event):
        if event.keysym not in {"Up", "Down", "Left", "Right", "Return", "Escape", "Tab"}:
            box.configure(values=[building_label(building) for building in self._matching_buildings(box.get())])

    def _matching_buildings(self, query):
        key = query.strip().casefold()
        if key.isdecimal():
            return [building for building in self.buildings if building.id == int(key)]
        return [building for building in self.buildings if key in building_label(building).casefold()]

    def _resolve_box(self, box, label):
        query = box.get().strip().casefold()
        if not query:
            raise ValueError(f"Pilih gedung {label}.")
        matches = self._matching_buildings(query)
        for building in matches:
            if query in (building_label(building).casefold(), building.nama.casefold()):
                return building.id
        if len(matches) == 1:
            return matches[0].id
        if matches:
            raise ValueError(f"Nama gedung {label} cocok dengan {len(matches)} hasil. Pilih satu dari daftar.")
        raise ValueError(f"Gedung {label} tidak ditemukan.")

    def _find_route(self):
        try:
            start = self._resolve_box(self.start_box, "asal")
            goal = self._resolve_box(self.goal_box, "tujuan")
        except ValueError as error:
            messagebox.showwarning("Pilih gedung", str(error), parent=self.root)
            return
        self._choose_route(start, goal)

    def _run_scenario(self, _event=None):
        _, start, goal = DEMO_SCENARIOS[self.scenario_box.current()]
        self._choose_route(start, goal)

    def _choose_route(self, start, goal):
        self.route_ids = (start, goal)
        for box, building_id in ((self.start_box, start), (self.goal_box, goal)):
            box.configure(values=[building_label(building) for building in self.buildings])
            box.set(building_label(self.graph.gedung_dict[building_id]))
        self.scenario_box.set(next((label for label, a, b in DEMO_SCENARIOS if (a, b) == self.route_ids), ""))
        self._calculate_route()

    def _calculate_route(self):
        self.comparison = compare_algorithms(self.graph, *self.route_ids)
        self.route_metrics.delete(*self.route_metrics.get_children())
        for name, key in ALGORITHMS.items():
            result = self.comparison[key]
            self.route_metrics.insert("", "end", values=(name, distance_label(result),
                result["hop_count"] if result["success"] else "—", result["nodes_expanded"],
                result["nodes_popped"], f"{result['execution_time_ms']:.3f}"))
        self._show_selected_route()

    def _show_selected_route(self):
        name = self.algorithm.get()
        result = self.comparison[ALGORITHMS[name]]
        astar = self.comparison["astar"]
        ucs = self.comparison["ucs"]
        details = "Rute tidak tersedia"
        if result["success"]:
            details = f"{distance_label(result)} · {result['hop_count']} ruas"
        self.route_status.configure(text=f"{name} — {details}")
        if astar["success"] and ucs["success"]:
            check = "Biaya A* cocok dengan UCS" if self.comparison["cost_match_astar_ucs"] else "Biaya A* berbeda dari UCS"
        elif astar["success"] != ucs["success"]:
            check = "Status rute A* dan UCS berbeda"
        else:
            check = "A* dan UCS tidak menemukan rute"
        route = "\n↓\n".join(result["path_names"])
        replace_text(self.route_path, f"{check}\n\n{route}" if route else check)
        self._draw_map(result)

    def _toggle_base_map(self):
        if self.showing_base_map:
            self._show_selected_route()
        else:
            self._draw_map(None)

    def _draw_map(self, result):
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        from visualize_campus import create_campus_figure

        if self.map_popup and self.map_popup.winfo_exists():
            self.map_popup.destroy()

        self.showing_base_map = result is None
        self.base_map_button.configure(text="Lihat rute" if self.showing_base_map else "Peta dasar")
        path = result["path"] if result and result["success"] else None
        algorithm = self.algorithm.get()
        title = "Peta dasar kampus"
        preview_title = title
        if result:
            title = f"{algorithm} · {result['start'].nama} → {result['goal'].nama}\n{distance_label(result)}"
            preview_title = f"{algorithm} · [{result['start'].id:02d}] → [{result['goal'].id:02d}] · {distance_label(result)}"
        self.map_content = (path, title, algorithm)
        self.map_figure = create_campus_figure(self.graph, path, preview_title, algorithm,
                                               compact=True, figure=self.map_figure)
        if self.map_canvas is None:
            self.map_canvas = FigureCanvasTkAgg(self.map_figure, master=self.map_frame)
            self.map_canvas.get_tk_widget().configure(width=480, height=270)
            self.map_toolbar = NavigationToolbar2Tk(self.map_canvas, self.map_frame, pack_toolbar=False)
            self.map_toolbar.pack(side="bottom", fill="x")
            self.map_canvas.get_tk_widget().pack(fill="both", expand=True)
        else:
            self.map_toolbar.update()
        self.map_canvas.draw_idle()

    def _show_large_map(self):
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        from visualize_campus import create_campus_figure

        if self.map_popup and self.map_popup.winfo_exists():
            self.map_popup.lift()
            return
        self.map_popup = tk.Toplevel(self.root)
        self.map_popup.title("Gambar rute kampus")
        width = min(1080, self.root.winfo_screenwidth() - 64)
        height = min(800, self.root.winfo_screenheight() - 96)
        self.map_popup.geometry(f"{width}x{height}")
        canvas = FigureCanvasTkAgg(create_campus_figure(self.graph, *self.map_content), master=self.map_popup)
        toolbar = NavigationToolbar2Tk(canvas, self.map_popup, pack_toolbar=False)
        toolbar.pack(side="bottom", fill="x")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw_idle()

    def _save_map(self):
        output = filedialog.asksaveasfilename(parent=self.root, defaultextension=".png",
                                                filetypes=[("Gambar PNG", "*.png")], initialfile="rute_kampus.png")
        if not output:
            return
        from visualize_campus import create_campus_figure

        try:
            figure = create_campus_figure(self.graph, *self.map_content)
            source, = self.map_figure.axes
            destination, = figure.axes
            destination.set_xlim(source.get_xlim())
            destination.set_ylim(source.get_ylim())
            figure.savefig(output, dpi=250, format="png", bbox_inches="tight")
        except OSError as error:
            messagebox.showerror("Gagal menyimpan gambar", str(error), parent=self.root)

    def _show_trace(self):
        result = self.comparison["astar"]
        window = tk.Toplevel(self.root)
        window.title(f"Jejak A* — {result['start'].nama} → {result['goal'].nama}")
        panel, trace = data_table(window, (("Langkah", 65), ("Gedung", 240), ("g(n)", 65), ("h(n)", 65), ("f(n)", 65)), 12)
        panel.pack(fill="both", expand=True, padx=10, pady=10)
        for row in result["trace"]:
            trace.insert("", "end", values=(row["step"], f"[{row['gedung_id']:02d}] {row['nama']}",
                                            row["g"], row["h"], row["f"]))

    def _build_road_tab(self):
        controls = ttk.Frame(self.road_tab)
        controls.pack(fill="x", pady=(0, 8))
        self.close_road_button = ttk.Button(controls, text="Tutup ruas", command=lambda: self._change_road(True))
        self.close_road_button.pack(side="left")
        self.open_road_button = ttk.Button(controls, text="Buka kembali", command=lambda: self._change_road(False))
        self.open_road_button.pack(side="left", padx=6)
        ttk.Button(controls, text="Siapkan demo Masjid–Saintek", command=self._setup_closure_demo).pack(side="left")
        ttk.Button(controls, text="Lihat gambar rute", command=lambda: self.tabs.select(self.route_tab)).pack(side="right")
        ttk.Label(self.road_tab, text="Pilih satu ruas untuk menyimulasikan penutupan atau pembukaan jalan.").pack(anchor="w")
        self.road_summary = ttk.Label(self.road_tab)
        self.road_summary.pack(anchor="w", pady=(3, 0))

        panel, self.road_table = data_table(self.road_tab, (("Gedung pertama", 265), ("Gedung kedua", 265),
                                                            ("Bobot (m)", 85), ("Status", 95)), 12)
        panel.pack(fill="both", expand=True, pady=6)
        self.road_table.configure(selectmode="browse")
        self.road_table.bind("<<TreeviewSelect>>", lambda _event: self._update_road_buttons())
        ttk.Label(self.road_tab, text="Riwayat perubahan rute A*", style="Heading.TLabel").pack(anchor="w", pady=(8, 4))
        log_panel, self.road_history = data_table(self.road_tab, (("Perubahan", 330), ("Sebelum", 115),
                                                               ("Sesudah", 115), ("Selisih", 90)), 4)
        log_panel.pack(fill="x")

    def _refresh_roads(self, selected=None):
        self.road_table.delete(*self.road_table.get_children())
        for a, b in self.road_ids:
            start, goal = self.graph.gedung_dict[a], self.graph.gedung_dict[b]
            closed = (a, b) in self.graph.closed_edges
            weight = self.graph.closed_edges[a, b] if closed else self.graph.adj[start][goal]
            self.road_table.insert("", "end", iid=f"{a}-{b}", values=(building_label(start), building_label(goal),
                                    f"{weight:.1f}", "Ditutup" if closed else "Aktif"))
        if selected:
            self.road_table.selection_set(selected)
            self.road_table.see(selected)
        summary = self.graph.summary()
        connection = "Terhubung" if summary["terhubung"] else "Graf terputus"
        self.graph_status.set(f"{summary['total_gedung']} gedung  ·  {summary['total_ruas_aktif']} ruas aktif  ·  "
                              f"{summary['total_ruas_ditutup']} ditutup  ·  {connection}")
        self.road_summary.configure(text=f"Total estimasi panjang ruas aktif: {summary['total_panjang_jalan_meter']:.1f} m")
        self._update_road_buttons()

    def _update_road_buttons(self):
        selected = self.road_table.selection()
        closed = bool(selected and self.road_table.set(selected[0], "Status") == "Ditutup")
        self.close_road_button.configure(state="normal" if selected and not closed else "disabled")
        self.open_road_button.configure(state="normal" if closed else "disabled")

    def _setup_closure_demo(self):
        self._choose_route(13, 18)
        self.road_table.selection_set("13-18")
        self.road_table.see("13-18")
        self._update_road_buttons()

    def _change_road(self, closing):
        selection = self.road_table.selection()
        if not selection:
            return
        edge_id = selection[0]
        start, goal = map(int, edge_id.split("-"))
        before = self.comparison["astar"]
        change = self.graph.tutup_jalan if closing else self.graph.buka_jalan
        if not change(start, goal):
            return
        self._refresh_roads(edge_id)
        self._calculate_route()
        after = self.comparison["astar"]
        delta = "—"
        if before["success"] and after["success"]:
            delta = f"{after['total_cost'] - before['total_cost']:+.1f} m"
        action = "Tutup" if closing else "Buka"
        label = f"{action} [{start:02d}] ↔ [{goal:02d}] · Rute {after['start'].id} → {after['goal'].id}"
        self.road_history.insert("", 0, values=(label, distance_label(before), distance_label(after), delta))

    def _build_testing_tab(self, tab):
        controls = ttk.Frame(tab)
        controls.pack(fill="x", pady=(0, 8))
        self.verify_button = ttk.Button(controls, text="Verifikasi semua pasangan", style="Action.TButton",
                                        command=self._start_verification)
        self.verify_button.pack(side="left")
        self.tests_button = ttk.Button(controls, text="Jalankan unit test", command=self._start_unit_tests)
        self.tests_button.pack(side="left", padx=8)
        self.test_status = tk.StringVar(self.root, "Pilih pengujian yang ingin dijalankan.")
        ttk.Label(controls, textvariable=self.test_status).pack(side="left", padx=4)
        self.progress = ttk.Progressbar(tab, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", pady=(0, 8))

        self.test_views = ttk.Notebook(tab)
        self.test_views.pack(fill="both", expand=True)
        summary_tab = ttk.Frame(self.test_views, padding=8)
        self.pairs_tab = ttk.Frame(self.test_views, padding=8)
        self.unit_tab = ttk.Frame(self.test_views, padding=8)
        self.test_views.add(summary_tab, text="Ringkasan")
        self.test_views.add(self.pairs_tab, text="Log per pasangan")
        self.test_views.add(self.unit_tab, text="Log unit test")

        panel, self.verification_metrics = data_table(summary_tab, (("Pengukuran", 320), ("Hasil", 250)), 12)
        panel.pack(fill="both", expand=True)

        filter_row = ttk.Frame(self.pairs_tab)
        filter_row.pack(fill="x", pady=(0, 6))
        ttk.Label(filter_row, text="Filter status").pack(side="left", padx=(0, 6))
        self.status_filter = ttk.Combobox(filter_row, state="readonly", width=25, values=(
            ALL_STATUSES, PAIR_COST_MATCH, PAIR_COST_MISMATCH, PAIR_UNREACHABLE, PAIR_REACHABILITY_MISMATCH,
        ))
        self.status_filter.set(ALL_STATUSES)
        self.status_filter.pack(side="left")
        self.status_filter.bind("<<ComboboxSelected>>", self._show_filtered_pairs)
        panel, self.pair_table = data_table(self.pairs_tab, (("Asal", 180), ("Tujuan", 180), ("Status A*/UCS", 130),
            ("A* (m / eksp.)", 95), ("UCS (m / eksp.)", 95), ("BFS (m / eksp.)", 95)), 14)
        panel.pack(fill="both", expand=True)

        self.unit_log = tk.Text(self.unit_tab, font=("Consolas", 10), wrap="word", state="disabled")
        scroll = ttk.Scrollbar(self.unit_tab, orient="vertical", command=self.unit_log.yview)
        self.unit_log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.unit_log.pack(side="left", fill="both", expand=True)

    def _start_verification(self):
        graph = deepcopy(self.graph)
        self.pair_rows.clear()
        for table in (self.pair_table, self.verification_metrics):
            table.delete(*table.get_children())
        self.status_filter.set(ALL_STATUSES)
        self.test_views.select(self.pairs_tab)
        total = len(graph.gedung_dict) * (len(graph.gedung_dict) - 1)
        self.progress.configure(mode="determinate", value=0, maximum=max(total, 1))
        self.test_status.set(f"Memeriksa pasangan: 0/{total}")

        def record_pair(start, goal, status, comparison):
            metrics = []
            for key in ALGORITHMS.values():
                result = comparison[key]
                distance = f"{result['total_cost']:.2f}" if result["success"] else "—"
                metrics.append(f"{distance} / {result['nodes_expanded']}")
            self.events.put(("pair", (building_label(start), building_label(goal), status, *metrics)))

        self._start_task("summary", lambda: verify_all_pairs(graph, on_pair=record_pair))

    def _start_unit_tests(self):
        self.test_views.select(self.unit_tab)
        replace_text(self.unit_log, "Menjalankan unittest…\n")
        self.test_status.set("Menjalankan unit test…")
        self.progress.configure(mode="indeterminate", value=0)
        self.progress.start(45)

        def run_tests():
            return subprocess.run([sys.executable, "-u", "-X", "utf8", "-B", "-m", "unittest", "test_campus_network.py", "-v"],
                                  cwd=PROJECT_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        self._start_task("unittest", run_tests)

    def _start_task(self, result_type, task):
        for button in (self.verify_button, self.tests_button):
            button.configure(state="disabled")

        def worker():
            try:
                self.events.put((result_type, task()))
            except Exception as error:
                self.events.put(("error", str(error)))

        Thread(target=worker, daemon=True).start()
        self.root.after(35, self._poll_results)

    def _poll_results(self):
        for _ in range(160):
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                break
            if kind == "pair":
                self.pair_rows.append(value)
                self._insert_pair(value)
                continue
            self.progress.stop()
            if kind == "summary":
                for label, metric in verification_summary(value):
                    self.verification_metrics.insert("", "end", values=(label, metric))
                self.progress.configure(value=value["total_pairs"])
                self.test_status.set(f"Selesai · {value['total_pairs']} pasangan")
            elif kind == "unittest":
                replace_text(self.unit_log, value.stdout)
                status = "Unit test lulus" if value.returncode == 0 else "Unit test gagal · lihat log"
                self.test_status.set(status)
            else:
                self.test_status.set("Pengujian gagal dijalankan")
                messagebox.showerror("Pengujian gagal", value, parent=self.root)
            for button in (self.verify_button, self.tests_button):
                button.configure(state="normal")
            return
        if self.progress.cget("mode") == "determinate":
            done = len(self.pair_rows)
            self.progress.configure(value=done)
            self.test_status.set(f"Memeriksa pasangan: {done}/{int(self.progress.cget('maximum'))}")
        self.root.after(35, self._poll_results)

    def _insert_pair(self, row):
        status = self.status_filter.get()
        if status == ALL_STATUSES or row[2] == status:
            self.pair_table.insert("", "end", values=row)

    def _show_filtered_pairs(self, _event=None):
        self.pair_table.delete(*self.pair_table.get_children())
        for row in self.pair_rows:
            self._insert_pair(row)

    def _build_building_tab(self, tab):
        controls = ttk.Frame(tab)
        controls.pack(fill="x", pady=(0, 8))
        ttk.Label(controls, text="Cari gedung berdasarkan nama atau ID").pack(side="left")
        self.building_query = tk.StringVar(self.root)
        ttk.Entry(controls, textvariable=self.building_query, width=32).pack(side="left", padx=8)
        self.building_count = ttk.Label(controls)
        self.building_count.pack(side="left")
        ttk.Button(controls, text="Jadikan tujuan", command=lambda: self._use_building(self.goal_box)).pack(side="right")
        ttk.Button(controls, text="Jadikan asal", command=lambda: self._use_building(self.start_box)).pack(side="right", padx=6)
        panel, self.building_table = data_table(tab, (("ID", 55), ("Nama", 260), ("Kategori", 165),
                                                     ("Latitude", 100), ("Longitude", 100)), 16)
        panel.pack(fill="both", expand=True)
        self.building_table.configure(selectmode="browse")
        self.building_query.trace_add("write", self._refresh_buildings)
        self._refresh_buildings()

    def _refresh_buildings(self, *_args):
        self.building_table.delete(*self.building_table.get_children())
        matches = self._matching_buildings(self.building_query.get())
        for building in matches:
            self.building_table.insert("", "end", iid=str(building.id), values=(building.id, building.nama,
                building.kategori, f"{building.latitude:.6f}", f"{building.longitude:.6f}"))
        self.building_count.configure(text=f"{len(matches)} dari {len(self.buildings)} gedung")

    def _use_building(self, box):
        selected = self.building_table.selection()
        if selected:
            box.set(building_label(self.graph.gedung_dict[int(selected[0])]))
            self.tabs.select(self.route_tab)
            box.focus_set()


def main():
    root = tk.Tk()
    try:
        CampusApp(root, create_default_campus_graph())
    except (ImportError, OSError, ValueError) as error:
        messagebox.showerror("GUI gagal dibuka", str(error), parent=root)
        root.destroy()
        return 1
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
