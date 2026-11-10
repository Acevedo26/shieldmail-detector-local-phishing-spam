import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from threading import Thread
from queue import Queue, Empty
from app.core.email_parser import parse_eml
from app.services.detection_service import DetectionService
from app.structures.max_heap import MaxHeap
from app.core.heuristic_engine import analyze_heuristics
from app.structures.trie import Trie

BG = '#191919'
PANEL = '#252525'
PANEL_LIGHT = '#2c2c2c'
FG = '#e8e8e8'
MUTED = '#929292'
ACCENT = '#c9c4ff'
BLUE = '#dff3fb'
GREEN = '#36c878'
RED = '#ff555d'


class MainWindow:
    PAGES = {
        'dashboard': 'Vista general',
        'analyze': 'Analizar correo',
        'history': 'Historial',
        'patterns': 'Patrones de amenaza',
    }

    def __init__(self, root, db, model):
        self.root = root
        self.db = db
        self.model = model
        self.service = DetectionService(db, model)
        self.result_queue = Queue()
        self.current_page = 'dashboard'

        root.title('ShieldMail | Detector local de phishing y spam')
        root.geometry('1160x780')
        root.minsize(980, 680)
        root.configure(bg=BG)

        style = ttk.Style()
        style.theme_use('clam')
        style.configure(
            'Treeview', background=PANEL, foreground=FG,
            fieldbackground=PANEL, rowheight=32, borderwidth=0,
            font=('Segoe UI', 9),
        )
        style.configure(
            'Treeview.Heading', background=PANEL_LIGHT, foreground=MUTED,
            relief='flat', font=('Segoe UI', 8, 'bold'),
        )
        style.map(
            'Treeview', background=[('selected', '#414050')],
            foreground=[('selected', FG)],
        )

        self.sidebar = tk.Frame(root, bg='#1c1c1c', width=166)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)

        self.main_area = tk.Frame(root, bg=BG)
        self.main_area.pack(side='left', fill='both', expand=True)

        self.activity_panel = tk.Frame(root, bg='#1c1c1c', width=214)
        self.activity_panel.pack(side='right', fill='y')
        self.activity_panel.pack_propagate(False)

        self.build_sidebar()
        self.build_header()
        self.page_host = tk.Frame(self.main_area, bg=BG)
        self.page_host.pack(fill='both', expand=True, padx=20, pady=(8, 18))

        self.dashboard_tab = tk.Frame(self.page_host, bg=BG)
        self.analyze_tab = tk.Frame(self.page_host, bg=BG)
        self.history_tab = tk.Frame(self.page_host, bg=BG)
        self.pattern_tab = tk.Frame(self.page_host, bg=BG)

        self.build_dashboard()
        self.build_analyze()
        self.build_history()
        self.build_patterns()
        self.build_activity_panel()
        self.show_page('dashboard')
        self.refresh_all()
        root.after(150, self.poll_queue)

    def build_sidebar(self):
        brand = tk.Frame(self.sidebar, bg='#1c1c1c')
        brand.pack(fill='x', padx=15, pady=(18, 30))
        tk.Label(
            brand, text='◉', font=('Segoe UI', 19, 'bold'),
            fg=ACCENT, bg='#1c1c1c',
        ).pack(side='left')
        tk.Label(
            brand, text='Ace', font=('Segoe UI', 11, 'bold'),
            fg=FG, bg='#1c1c1c',
        ).pack(side='left', padx=7)

        tk.Label(
            self.sidebar, text='PRINCIPAL', font=('Segoe UI', 8, 'bold'),
            fg='#777777', bg='#1c1c1c', anchor='w',
        ).pack(fill='x', padx=19, pady=(0, 7))
        self.nav_buttons = {}
        for key, label in (
            ('dashboard', '◉   Resumen'),
            ('analyze', '✉   Analizar correo'),
            ('history', '⚑   Historial'),
            ('patterns', '⌘   Patrones'),
        ):
            button = tk.Button(
                self.sidebar, text=label, command=lambda page=key: self.show_page(page),
                anchor='w', bg='#1c1c1c', fg='#bcbcbc',
                activebackground='#303030', activeforeground=FG,
                relief='flat', bd=0, padx=12, pady=9,
                font=('Segoe UI', 9), cursor='hand2',
            )
            button.pack(fill='x', padx=8, pady=1)
            self.nav_buttons[key] = button

        tk.Label(
            self.sidebar, text='SISTEMA', font=('Segoe UI', 8, 'bold'),
            fg='#777777', bg='#1c1c1c', anchor='w',
        ).pack(fill='x', padx=19, pady=(24, 7))
        tk.Label(
            self.sidebar, text='◈  Privacidad local',
            font=('Segoe UI', 9), fg='#bcbcbc', bg='#1c1c1c', anchor='w',
        ).pack(fill='x', padx=17, pady=7)
        tk.Label(
            self.sidebar, text='●  Sin conexión externa',
            font=('Segoe UI', 8), fg=GREEN, bg='#1c1c1c', anchor='w',
        ).pack(side='bottom', fill='x', padx=17, pady=18)

    def build_header(self):
        header = tk.Frame(self.main_area, bg=BG, height=54)
        header.pack(fill='x')
        header.pack_propagate(False)
        tk.Label(
            header, text='☰', font=('Segoe UI', 12),
            fg=MUTED, bg=BG,
        ).pack(side='left', padx=(18, 14))
        tk.Label(
            header, text='★', font=('Segoe UI', 12),
            fg=MUTED, bg=BG,
        ).pack(side='left', padx=(0, 14))
        tk.Label(
            header, text='ShieldMail   /', font=('Segoe UI', 9),
            fg=MUTED, bg=BG,
        ).pack(side='left')
        self.page_title = tk.Label(
            header, text='Vista general', font=('Segoe UI', 9, 'bold'),
            fg=FG, bg=BG,
        )
        self.page_title.pack(side='left', padx=8)
        self.button(header, 'Actualizar', self.refresh_all).pack(side='right', padx=15)
        tk.Frame(self.main_area, bg='#303030', height=1).pack(fill='x')

    def show_page(self, page):
        self.current_page = page
        self.page_title.config(text=self.PAGES[page])
        for key, button in self.nav_buttons.items():
            active = key == page
            button.config(
                bg='#303030' if active else '#1c1c1c',
                fg=FG if active else '#bcbcbc',
                highlightthickness=2 if active else 0,
                highlightbackground=ACCENT,
                highlightcolor=ACCENT,
            )
        for frame in (
            self.dashboard_tab, self.analyze_tab,
            self.history_tab, self.pattern_tab,
        ):
            frame.pack_forget()
        {
            'dashboard': self.dashboard_tab,
            'analyze': self.analyze_tab,
            'history': self.history_tab,
            'patterns': self.pattern_tab,
        }[page].pack(fill='both', expand=True)
        if page == 'dashboard':
            self.refresh_dashboard()

    def label(self, parent, text, **kwargs):
        return tk.Label(
            parent, text=text, bg=kwargs.pop('bg', BG),
            fg=kwargs.pop('fg', FG), font=kwargs.pop('font', ('Segoe UI', 10)),
            **kwargs,
        )

    def button(self, parent, text, cmd):
        return tk.Button(
            parent, text=text, command=cmd, bg='#353535', fg=FG,
            activebackground='#484848', activeforeground=FG, relief='flat',
            padx=12, pady=6, cursor='hand2', font=('Segoe UI', 9),
        )

    def build_dashboard(self):
        self.label(
            self.dashboard_tab, 'Resumen de seguridad',
            font=('Segoe UI', 15, 'bold'),
        ).pack(anchor='w', pady=(10, 2))
        self.label(
            self.dashboard_tab, 'Actividad de análisis en este dispositivo',
            fg=MUTED, font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(0, 13))

        self.stats_frame = tk.Frame(self.dashboard_tab, bg=BG)
        self.stats_frame.pack(fill='x', pady=(0, 14))
        self.stat_values = {}
        card_specs = (
            ('total', 'Correos analizados', BLUE, '#222a2e'),
            ('threats', 'Amenazas detectadas', '#e3eaf5', '#252832'),
            ('safe', 'Correos seguros', BLUE, '#222a2e'),
            ('patterns', 'Patrones activos', '#e3eaf5', '#252832'),
        )
        for column, (key, title, value_color, card_bg) in enumerate(card_specs):
            self.stats_frame.grid_columnconfigure(column, weight=1, uniform='stats')
            card = tk.Frame(self.stats_frame, bg=card_bg, height=84)
            card.grid(row=0, column=column, sticky='nsew', padx=(0 if column == 0 else 6, 0))
            card.pack_propagate(False)
            tk.Label(
                card, text=title, bg=card_bg, fg='#30343a',
                font=('Segoe UI', 8, 'bold'), anchor='w',
            ).pack(fill='x', padx=13, pady=(11, 3))
            value = tk.Label(
                card, text='0', bg=card_bg, fg=value_color,
                font=('Segoe UI', 19, 'bold'), anchor='w',
            )
            value.pack(fill='x', padx=13)
            self.stat_values[key] = value

        chart_card = tk.Frame(self.dashboard_tab, bg=PANEL)
        chart_card.pack(fill='both', expand=True, pady=(0, 13))
        chart_header = tk.Frame(chart_card, bg=PANEL)
        chart_header.pack(fill='x', padx=15, pady=(11, 0))
        self.label(
            chart_header, 'Riesgo en análisis recientes',
            bg=PANEL, font=('Segoe UI', 9, 'bold'),
        ).pack(side='left')
        self.label(
            chart_header, '● Amenaza', bg=PANEL, fg=RED,
            font=('Segoe UI', 8),
        ).pack(side='right', padx=(12, 0))
        self.label(
            chart_header, '● Seguro', bg=PANEL, fg=GREEN,
            font=('Segoe UI', 8),
        ).pack(side='right')
        self.chart = tk.Canvas(
            chart_card, bg=PANEL, highlightthickness=0, height=190,
        )
        self.chart.pack(fill='both', expand=True, padx=10, pady=(4, 8))
        self.chart.bind('<Configure>', lambda _event: self.draw_chart())

        bottom = tk.Frame(self.dashboard_tab, bg=BG)
        bottom.pack(fill='both', expand=True)
        bottom.grid_columnconfigure(0, weight=3)
        bottom.grid_columnconfigure(1, weight=1)
        bottom.grid_rowconfigure(0, weight=1)
        recent_card = tk.Frame(bottom, bg=PANEL)
        recent_card.grid(row=0, column=0, sticky='nsew', padx=(0, 8))
        self.label(
            recent_card, 'Correos recientes analizados', bg=PANEL,
            font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w', padx=14, pady=(12, 8))
        cols = ('sender', 'subject', 'classification', 'time')
        self.recent_tree = ttk.Treeview(
            recent_card, columns=cols, show='headings', height=5,
        )
        for column, title, width in (
            ('sender', 'REMITENTE', 105),
            ('subject', 'ASUNTO', 180),
            ('classification', 'RESULTADO', 100),
            ('time', 'HORA', 75),
        ):
            self.recent_tree.heading(column, text=title)
            self.recent_tree.column(column, width=width, minwidth=55, anchor='w')
        self.recent_tree.pack(fill='both', expand=True, padx=8, pady=(0, 8))

        inspection = tk.Frame(bottom, bg=PANEL)
        inspection.grid(row=0, column=1, sticky='nsew')
        self.label(
            inspection, 'Sistema de inspección', bg=PANEL,
            font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w', padx=12, pady=(12, 10))
        self.inspection_label = tk.Label(
            inspection, text='', justify='left', anchor='nw',
            bg=PANEL, fg='#c9c9c9', font=('Segoe UI', 8), wraplength=150,
        )
        self.inspection_label.pack(fill='both', expand=True, padx=12, pady=(0, 10))

    def refresh_dashboard(self):
        total, classes = self.db.stats()
        history = self.db.history()
        threats = sum(classes.get(label, 0) for label in ('phishing', 'spam', 'suspicious'))
        self.stat_values['total'].config(text=str(total))
        self.stat_values['threats'].config(text=str(threats))
        self.stat_values['safe'].config(text=str(classes.get('safe', 0)))
        self.stat_values['patterns'].config(text=str(len(self.db.patterns())))

        for item in self.recent_tree.get_children():
            self.recent_tree.delete(item)
        for row in history[:5]:
            sender = row['sender'] or '(sin remitente)'
            self.recent_tree.insert(
                '', 'end',
                values=(
                    self._shorten(sender, 20),
                    self._shorten(row['subject'] or '(sin asunto)', 34),
                    row['classification'].capitalize(),
                    (row['analyzed_at'] or '').split()[-1][:5],
                ),
            )

        self.inspection_label.config(
            text=(
                f'• Filtro léxico     {len(self.db.patterns())} patrones\n\n'
                f'• Modelo local     activo\n\n'
                f'• Análisis guardados     {total}\n\n'
                'Los correos se procesan en este dispositivo.'
            ),
        )
        self._recent_history = history[:12]
        self.draw_chart()
        self.refresh_activity_panel()

    def draw_chart(self):
        if not hasattr(self, 'chart') or not hasattr(self, '_recent_history'):
            return
        canvas = self.chart
        canvas.delete('all')
        width = max(canvas.winfo_width(), 240)
        height = max(canvas.winfo_height(), 140)
        left, right, top, bottom = 38, width - 14, 14, height - 27
        for tick in range(0, 101, 25):
            y = bottom - (bottom - top) * tick / 100
            canvas.create_line(left, y, right, y, fill='#3a3a3a')
            canvas.create_text(
                left - 8, y, text=str(tick), fill='#777777',
                anchor='e', font=('Segoe UI', 7),
            )
        canvas.create_text(
            10, (top + bottom) / 2, text='RIESGO',
            fill='#777777', anchor='center', angle=90,
            font=('Segoe UI', 7, 'bold'),
        )
        rows = list(reversed(self._recent_history))
        if not rows:
            canvas.create_text(
                (left + right) / 2, (top + bottom) / 2,
                text='Aún no hay análisis para mostrar',
                fill=MUTED, font=('Segoe UI', 9),
            )
            return
        span = max(right - left, 1)
        points = []
        for index, row in enumerate(rows):
            x = left + span * index / max(len(rows) - 1, 1)
            y = bottom - (bottom - top) * row['risk_score'] / 100
            points.extend((x, y))
        if len(points) >= 4:
            canvas.create_line(*points, fill=RED, width=2, smooth=True)
        for index, row in enumerate(rows):
            x = left + span * index / max(len(rows) - 1, 1)
            y = bottom - (bottom - top) * row['risk_score'] / 100
            color = GREEN if row['classification'] == 'safe' else RED
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, outline=PANEL)
        canvas.create_text(
            left, height - 8, text='Más antiguo',
            fill='#777777', anchor='w', font=('Segoe UI', 7),
        )
        canvas.create_text(
            right, height - 8, text='Más reciente',
            fill='#777777', anchor='e', font=('Segoe UI', 7),
        )

    def build_activity_panel(self):
        self.label(
            self.activity_panel, 'Actividad reciente',
            bg='#1c1c1c', font=('Segoe UI', 10, 'bold'),
        ).pack(anchor='w', padx=16, pady=(22, 14))
        self.activity_list = tk.Frame(self.activity_panel, bg='#1c1c1c')
        self.activity_list.pack(fill='x', padx=14)
        tk.Frame(self.activity_panel, bg='#353535', height=1).pack(
            fill='x', padx=14, pady=16,
        )
        self.label(
            self.activity_panel, 'Estado local',
            bg='#1c1c1c', font=('Segoe UI', 10, 'bold'),
        ).pack(anchor='w', padx=16, pady=(0, 10))
        self.local_status = tk.Label(
            self.activity_panel, text='', bg='#1c1c1c', fg='#bcbcbc',
            justify='left', anchor='nw', wraplength=180,
            font=('Segoe UI', 8),
        )
        self.local_status.pack(fill='x', padx=16)

    def refresh_activity_panel(self):
        if not hasattr(self, 'activity_list'):
            return
        for child in self.activity_list.winfo_children():
            child.destroy()
        history = self.db.history()
        if not history:
            self.label(
                self.activity_list, 'Todavía no hay actividad.',
                bg='#1c1c1c', fg=MUTED, font=('Segoe UI', 8),
            ).pack(anchor='w', pady=4)
        for row in history[:5]:
            color = GREEN if row['classification'] == 'safe' else RED
            item = tk.Frame(self.activity_list, bg='#1c1c1c')
            item.pack(fill='x', pady=5)
            tk.Label(
                item, text='●', fg=color, bg='#1c1c1c',
                font=('Segoe UI', 9),
            ).pack(side='left', anchor='n', padx=(0, 7))
            details = tk.Frame(item, bg='#1c1c1c')
            details.pack(side='left', fill='x', expand=True)
            tk.Label(
                details, text=self._shorten(row['subject'] or 'Correo analizado', 24),
                fg=FG, bg='#1c1c1c', anchor='w',
                font=('Segoe UI', 8),
            ).pack(fill='x')
            tk.Label(
                details, text=f"{row['classification'].capitalize()} · riesgo {row['risk_score']}%",
                fg=MUTED, bg='#1c1c1c', anchor='w',
                font=('Segoe UI', 7),
            ).pack(fill='x')
        total, classes = self.db.stats()
        self.local_status.config(
            text=(
                '●  Modelo local activo\n\n'
                '●  Procesamiento sin conexión\n\n'
                f'●  {total} análisis registrados\n'
                f'●  {len(self.db.patterns())} patrones activos'
            ),
            fg='#c4c4c4',
        )

    @staticmethod
    def _shorten(value, limit):
        return value if len(value) <= limit else value[:limit - 1] + '…'

    def build_analyze(self):
        f = self.analyze_tab
        self.label(
            f, 'Analizar correo', font=('Segoe UI', 15, 'bold'),
        ).pack(anchor='w', pady=(10, 3))
        self.label(
            f, 'El contenido se procesa localmente y no se envía a servicios externos.',
            fg=MUTED, font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(0, 14))
        self.label(f, 'Remitente (opcional)', fg=MUTED).pack(anchor='w', pady=(4, 4))
        self.sender = tk.Entry(
            f, bg=PANEL, fg=FG, insertbackground=FG,
            relief='flat', font=('Segoe UI', 10),
        )
        self.sender.pack(fill='x', ipady=8)
        self.label(f, 'Asunto', fg=MUTED).pack(anchor='w', pady=(13, 4))
        self.subject = tk.Entry(
            f, bg=PANEL, fg=FG, insertbackground=FG,
            relief='flat', font=('Segoe UI', 10),
        )
        self.subject.pack(fill='x', ipady=8)
        self.label(f, 'Contenido del correo', fg=MUTED).pack(anchor='w', pady=(13, 4))
        self.body = tk.Text(
            f, height=9, bg=PANEL, fg=FG, insertbackground=FG,
            relief='flat', wrap='word', font=('Segoe UI', 10),
        )
        self.body.pack(fill='x')
        row = tk.Frame(f, bg=BG)
        row.pack(fill='x', pady=12)
        self.button(row, 'Analizar correo', self.analyze_manual).pack(side='left')
        self.button(row, 'Importar .eml', self.import_eml).pack(side='left', padx=8)
        self.button(row, 'Analizar lote .eml', self.batch).pack(side='left')
        result_card = tk.Frame(f, bg=PANEL)
        result_card.pack(fill='both', expand=True)
        self.label(
            result_card, 'Resultado del análisis', bg=PANEL,
            font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w', padx=13, pady=(10, 5))
        self.output = tk.Text(
            result_card, height=9, bg=PANEL, fg=FG,
            relief='flat', wrap='word', state='disabled',
            font=('Segoe UI', 9),
        )
        self.output.pack(fill='both', expand=True, padx=13, pady=(0, 12))

    def show_output(self, text):
        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('end', text)
        self.output.configure(state='disabled')

    def analyze_manual(self):
        email = {
            'sender': self.sender.get(),
            'subject': self.subject.get(),
            'body': self.body.get('1.0', 'end').strip(),
            'received_at': '',
        }
        if not email['body'] and not email['subject']:
            messagebox.showwarning('Falta contenido', 'Escriba el asunto o el cuerpo del correo.')
            return
        self.run_async(lambda: self.service.analyze(email), 'Análisis terminado')

    def import_eml(self):
        path = filedialog.askopenfilename(filetypes=[('Correo electrónico', '*.eml')])
        if not path:
            return
        try:
            email = parse_eml(path)
            self.sender.delete(0, 'end')
            self.sender.insert(0, email['sender'])
            self.subject.delete(0, 'end')
            self.subject.insert(0, email['subject'])
            self.body.delete('1.0', 'end')
            self.body.insert('1.0', email['body'])
        except Exception as ex:
            messagebox.showerror('Error al importar', str(ex))

    def run_async(self, fn, description):
        self.show_output('Procesando localmente...')

        def work():
            try:
                self.result_queue.put(('ok', fn(), description))
            except Exception as error:
                self.result_queue.put(('error', str(error), description))

        Thread(target=work, daemon=True).start()

    def poll_queue(self):
        try:
            while True:
                status, result, description = self.result_queue.get_nowait()
                if status == 'error':
                    self.show_output('Error: ' + result)
                    continue
                text = (
                    f"Análisis #{result['id']}\n"
                    f"Clasificación: {result['classification'].upper()}\n"
                    f"Confianza del modelo: {result['confidence']:.1%}\n"
                    f"Riesgo heurístico: {result['risk']}/100\n\nSeñales:\n"
                )
                text += '\n'.join(
                    '• ' + signal['description'] + f" (+{signal['score']})"
                    for signal in result['signals']
                )
                if result.get('matches'):
                    text += '\n\nCoincidencias Trie: ' + ', '.join(result['matches'])
                self.show_output(text)
                self.refresh_all()
        except Empty:
            pass
        self.root.after(150, self.poll_queue)

    def batch(self):
        paths = filedialog.askopenfilenames(filetypes=[('Correo electrónico', '*.eml')])
        if not paths:
            return

        def work():
            heap = MaxHeap()
            trie = Trie()
            for pattern in self.db.patterns():
                trie.insert(pattern['pattern'])
            for path in paths:
                email = parse_eml(path)
                points, _, _, _ = analyze_heuristics(email['subject'], email['body'], trie)
                heap.insert(points, (path, email))
            results = []
            while not heap.is_empty():
                _, (_, email) = heap.extract_max()
                results.append(self.service.analyze(email))
            return {
                'id': len(results),
                'classification': 'lote procesado',
                'confidence': 1.0,
                'risk': 0,
                'signals': [{
                    'description': (
                        f"Se procesaron {len(results)} correos mediante Max-Heap, "
                        'en orden de prioridad descendente.'
                    ),
                    'score': 0,
                }],
            }

        self.run_async(work, 'Lote procesado')

    def build_history(self):
        f = self.history_tab
        self.label(
            f, 'Historial de análisis', font=('Segoe UI', 15, 'bold'),
        ).pack(anchor='w', pady=(10, 6))
        top = tk.Frame(f, bg=BG)
        top.pack(fill='x', pady=(0, 8))
        self.button(top, 'Actualizar', self.refresh_history).pack(side='left')
        self.button(top, 'Registrar corrección', self.correct).pack(side='left', padx=8)
        columns = ('id', 'classification', 'risk_score', 'confidence', 'subject', 'analyzed_at')
        self.tree = ttk.Treeview(f, columns=columns, show='headings')
        for column, width in zip(columns, (55, 120, 90, 100, 300, 150)):
            self.tree.heading(column, text=column.replace('_', ' ').upper())
            self.tree.column(column, width=width, minwidth=55)
        self.tree.pack(fill='both', expand=True)

    def refresh_history(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in self.db.history():
            self.tree.insert(
                '', 'end',
                values=(
                    row['id'], row['classification'], row['risk_score'],
                    f"{row['confidence']:.2%}", row['subject'] or '(sin asunto)',
                    row['analyzed_at'],
                ),
            )

    def correct(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo('Seleccione', 'Seleccione un análisis del historial.')
            return
        detection_id = int(self.tree.item(selection[0])['values'][0])
        window = tk.Toplevel(self.root)
        window.title('Retroalimentación')
        window.configure(bg=BG)
        self.label(window, 'Clasificación corregida').pack(padx=20, pady=10)
        choice = tk.StringVar(value='phishing')
        ttk.Combobox(
            window, textvariable=choice,
            values=['safe', 'spam', 'phishing', 'suspicious'],
            state='readonly',
        ).pack(padx=20, pady=8)

        def save():
            self.db.feedback(detection_id, choice.get())
            window.destroy()
            messagebox.showinfo(
                'Guardado',
                'La retroalimentación quedó registrada. No modifica el resultado original.',
            )

        self.button(window, 'Guardar', save).pack(pady=12)

    def build_patterns(self):
        f = self.pattern_tab
        self.label(
            f, 'Patrones de amenaza', font=('Segoe UI', 15, 'bold'),
        ).pack(anchor='w', pady=(10, 6))
        form = tk.Frame(f, bg=BG)
        form.pack(fill='x', pady=(0, 10))
        self.pattern_entry = tk.Entry(
            form, bg=PANEL, fg=FG, insertbackground=FG,
            relief='flat', font=('Segoe UI', 10),
        )
        self.pattern_entry.pack(side='left', fill='x', expand=True, ipady=8)
        self.button(form, 'Agregar patrón', self.add_pattern).pack(side='left', padx=8)
        self.button(form, 'Eliminar seleccionado', self.remove_pattern).pack(side='left')
        self.pattern_tree = ttk.Treeview(
            f, columns=('id', 'pattern', 'type', 'severity'), show='headings',
        )
        for column, width in (
            ('id', 60), ('pattern', 400), ('type', 150), ('severity', 120),
        ):
            self.pattern_tree.heading(column, text=column.upper())
            self.pattern_tree.column(column, width=width, minwidth=55)
        self.pattern_tree.pack(fill='both', expand=True)

    def add_pattern(self):
        pattern = self.pattern_entry.get().strip()
        if not pattern:
            return
        try:
            self.db.add_pattern(pattern)
            self.pattern_entry.delete(0, 'end')
            self.refresh_patterns()
            self.refresh_dashboard()
        except Exception as error:
            messagebox.showerror('No se pudo agregar', str(error))

    def remove_pattern(self):
        selection = self.pattern_tree.selection()
        if not selection:
            return
        self.db.delete_pattern(int(self.pattern_tree.item(selection[0])['values'][0]))
        self.refresh_patterns()
        self.refresh_dashboard()

    def refresh_patterns(self):
        for item in self.pattern_tree.get_children():
            self.pattern_tree.delete(item)
        with self.db.connect() as connection:
            rows = connection.execute(
                'SELECT id,pattern,pattern_type,severity FROM threat_patterns ORDER BY pattern',
            ).fetchall()
        for row in rows:
            self.pattern_tree.insert('', 'end', values=tuple(row))

    def refresh_all(self):
        self.refresh_dashboard()
        if hasattr(self, 'tree'):
            self.refresh_history()
        if hasattr(self, 'pattern_tree'):
            self.refresh_patterns()
