#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════╗
║         IPCAM HUNTER  —  Wave Punk Hacker Edition       ║
║   Network Camera Scanner & Live Viewer  |  Python 3.x   ║
╚══════════════════════════════════════════════════════════╝
"""

import customtkinter as ctk
import threading
import socket
import cv2
import numpy as np
from PIL import Image
import time
import ipaddress
import concurrent.futures
from typing import Optional, List, Tuple, Dict
import os

# ─────────────────────────────────────────────────────────────────────────────
#  THEME  —  Wave Punk / Hacker Palette
# ─────────────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

BG_ROOT    = "#070b0f"
BG_PANEL   = "#0d1117"
BG_CARD    = "#10181f"
BG_INPUT   = "#0a1520"
NEON_GREEN = "#00ff41"
NEON_CYAN  = "#00e5ff"
NEON_PINK  = "#ff2079"
NEON_AMBER = "#ffb300"
DIM        = "#4a5568"
BRIGHT     = "#cdd6f4"
BORDER     = "#1e2a38"
RED_ERR    = "#ff4444"

# ─────────────────────────────────────────────────────────────────────────────
#  CREDENTIALS  (Chinese IP cameras typical combos)
# ─────────────────────────────────────────────────────────────────────────────
CREDENTIALS: List[Tuple[str, str]] = [
    ("admin",   "admin"),
    ("admin",   ""),
    ("admin",   "12345"),
    ("admin",   "123456"),
    ("admin",   "password"),
    ("admin",   "admin123"),
    ("root",    "root"),
    ("root",    ""),
    ("888888",  "888888"),
    ("666666",  "666666"),
    ("ubnt",    "ubnt"),
    ("guest",   "guest"),
]

# ─────────────────────────────────────────────────────────────────────────────
#  PORTS & URL TEMPLATES
# ─────────────────────────────────────────────────────────────────────────────
SCAN_PORTS = [554, 80, 8080, 8554, 8000, 37777, 34567, 5000]

# RTSP — mais comuns primeiro (cameras chinesas)
RTSP_TEMPLATES = [
    "rtsp://{u}:{p}@{ip}:{port}/stream1",                              # genérica comum
    "rtsp://{u}:{p}@{ip}:{port}/h264/ch1/main/av_stream",             # Hikvision
    "rtsp://{u}:{p}@{ip}:{port}/cam/realmonitor?channel=1&subtype=0", # Dahua
    "rtsp://{u}:{p}@{ip}:{port}/Streaming/Channels/1",                # Hikvision alt
    "rtsp://{u}:{p}@{ip}:{port}/live/ch0",
    "rtsp://{u}:{p}@{ip}:{port}/live",
    "rtsp://{u}:{p}@{ip}:{port}/",
    "rtsp://{u}:{p}@{ip}:{port}/live/main",
    "rtsp://{u}:{p}@{ip}:{port}/video1",
    "rtsp://{u}:{p}@{ip}:{port}/0/video1",
    "rtsp://{u}:{p}@{ip}:{port}/h264/ch01/main/av_stream",
    "rtsp://{u}:{p}@{ip}:{port}/Streaming/Channels/101",
    "rtsp://{u}:{p}@{ip}:{port}/1",
    "rtsp://{u}:{p}@{ip}:{port}/media/video1",
    "rtsp://{u}:{p}@{ip}:{port}/onvif1",
    "rtsp://{u}:{p}@{ip}:{port}/av0_0",
    "rtsp://{u}:{p}@{ip}:{port}/mpeg4/media.amp",
]

MJPEG_TEMPLATES = [
    "http://{u}:{p}@{ip}:{port}/video.cgi",
    "http://{u}:{p}@{ip}:{port}/videostream.cgi",
    "http://{ip}:{port}/video.cgi?user={u}&pwd={p}&resolution=32&rate=0",
    "http://{ip}:{port}/videostream.cgi?user={u}&pwd={p}",
    "http://{u}:{p}@{ip}:{port}/mjpeg.cgi",
    "http://{u}:{p}@{ip}:{port}/mjpeg",
    "http://{u}:{p}@{ip}:{port}/?action=stream",
    "http://{u}:{p}@{ip}:{port}/cgi-bin/mjpeg",
    "http://{u}:{p}@{ip}:{port}/axis-cgi/mjpg/video.cgi",
    "http://{ip}:{port}/cgi-bin/viewer/video.jpg?user={u}&pwd={p}&channel=1",
]


# ─────────────────────────────────────────────────────────────────────────────
#  DATA MODEL
# ─────────────────────────────────────────────────────────────────────────────
class CameraInfo:
    def __init__(self, ip: str):
        self.ip            = ip
        self.open_ports:   List[int] = []
        self.stream_url:   Optional[str] = None
        self.stream_type:  Optional[str] = None   # 'RTSP' | 'MJPEG'
        self.credentials:  Optional[Tuple[str, str]] = None
        self.status:       str = "found"           # found | probing | ready | error
        self.resolution:   Tuple[int, int] = (0, 0)
        self.fps:          float = 0.0


# ─────────────────────────────────────────────────────────────────────────────
#  NETWORK SCANNER
# ─────────────────────────────────────────────────────────────────────────────
class NetworkScanner:
    def __init__(self):
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()

    def _port_open(self, ip: str, port: int, timeout: float = 0.4) -> bool:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(timeout)
            r = s.connect_ex((ip, port))
            s.close()
            return r == 0
        except Exception:
            return False

    def _probe_host(self, ip: str) -> Optional[CameraInfo]:
        if self._stop.is_set():
            return None
        ports = [p for p in SCAN_PORTS if self._port_open(ip, p)]
        if ports:
            cam = CameraInfo(ip)
            cam.open_ports = ports
            return cam
        return None

    def scan(self, network: str, threads: int = 60,
             found_cb=None, progress_cb=None) -> List[CameraInfo]:
        self._stop.clear()
        results: List[CameraInfo] = []
        hosts = list(ipaddress.ip_network(network, strict=False).hosts())
        total = len(hosts)

        with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as ex:
            fmap = {ex.submit(self._probe_host, str(h)): i
                    for i, h in enumerate(hosts)}
            done = 0
            for fut in concurrent.futures.as_completed(fmap):
                if self._stop.is_set():
                    break
                done += 1
                if progress_cb:
                    progress_cb(done / total)
                cam = fut.result()
                if cam:
                    results.append(cam)
                    if found_cb:
                        found_cb(cam)

        return results


# ─────────────────────────────────────────────────────────────────────────────
#  STREAM DETECTOR
# ─────────────────────────────────────────────────────────────────────────────
class StreamDetector:

    def detect(self, cam: CameraInfo, status_cb=None) -> bool:
        cam.status = "probing"

        # Ordem de prioridade — admin/admin primeiro
        priority_creds = [("admin", "admin"), ("admin", ""), ("", "")]
        other_creds    = [c for c in CREDENTIALS if c not in priority_creds]
        ordered_creds  = priority_creds + other_creds

        # --- RTSP --- só tenta se porta 554/8554 realmente aberta
        rtsp_ports = [p for p in cam.open_ports if p in (554, 8554)]
        for port in rtsp_ports:
            for u, p in ordered_creds:
                for tmpl in RTSP_TEMPLATES:
                    url = tmpl.format(u=u, p=p, ip=cam.ip, port=port)
                    if status_cb:
                        status_cb(f"RTSP  {cam.ip}:{port}  [{u}/{p or '<vazio>'}]  …")
                    if self._try_stream(url, timeout=3.0):
                        cam.stream_url  = url
                        cam.stream_type = "RTSP"
                        cam.credentials = (u, p)
                        cam.status      = "ready"
                        return True

        # --- MJPEG / HTTP --- só tenta se porta HTTP realmente aberta
        http_ports = [p for p in cam.open_ports if p in (80, 8080, 8000)]
        for port in http_ports:
            for u, p in ordered_creds:
                for tmpl in MJPEG_TEMPLATES:
                    url = tmpl.format(u=u, p=p, ip=cam.ip, port=port)
                    if status_cb:
                        status_cb(f"MJPEG {cam.ip}:{port}  [{u}/{p or '<vazio>'}]  …")
                    if self._try_stream(url, timeout=3.0):
                        cam.stream_url  = url
                        cam.stream_type = "MJPEG"
                        cam.credentials = (u, p)
                        cam.status      = "ready"
                        return True

        cam.status = "error"
        return False

    @staticmethod
    def _port_open_quick(ip: str, port: int, timeout: float = 0.5) -> bool:
        """Verifica via socket se porta está realmente aberta antes de tentar OpenCV."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(timeout)
            r = s.connect_ex((ip, port))
            s.close()
            return r == 0
        except Exception:
            return False

    @staticmethod
    def _try_stream(url: str, timeout: float = 3.0) -> bool:
        """
        Testa a URL numa thread daemon com join(timeout).
        Garante que nunca bloqueia mais que `timeout` segundos,
        independente do comportamento do backend FFMPEG.
        """
        result = [False]

        def _attempt():
            try:
                cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if cap.isOpened():
                    ret, frame = cap.read()
                    if ret and frame is not None and frame.size > 0:
                        result[0] = True
                cap.release()
            except Exception:
                pass

        t = threading.Thread(target=_attempt, daemon=True)
        t.start()
        t.join(timeout=timeout)
        return result[0]


# ─────────────────────────────────────────────────────────────────────────────
#  VIDEO PLAYER  (background thread  →  frame queue  →  UI)
# ─────────────────────────────────────────────────────────────────────────────
class VideoPlayer:
    def __init__(self):
        self._cap:    Optional[cv2.VideoCapture] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._lock  = threading.Lock()
        self._latest_frame: Optional[np.ndarray] = None
        self.fps        = 0.0
        self.resolution = (0, 0)
        self.frame_count = 0

    def start(self, url: str):
        self.stop()
        self._running = True
        self._thread = threading.Thread(
            target=self._loop, args=(url,), daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=4)
            self._thread = None
        with self._lock:
            self._latest_frame = None
        self.fps = 0.0
        self.resolution = (0, 0)
        self.frame_count = 0

    def get_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return self._latest_frame.copy() \
                if self._latest_frame is not None else None

    def _loop(self, url: str):
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000)

        t0 = time.time()
        fcnt = 0

        while self._running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            fcnt += 1
            self.frame_count += 1
            elapsed = time.time() - t0
            if elapsed >= 1.0:
                self.fps = fcnt / elapsed
                fcnt = 0
                t0 = time.time()

            h, w = frame.shape[:2]
            self.resolution = (w, h)

            with self._lock:
                self._latest_frame = frame

        cap.release()


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN APPLICATION
# ─────────────────────────────────────────────────────────────────────────────
class IPCamHunter(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("⚡ IPCAM HUNTER — Wave Punk Edition")
        self.geometry("1440x840")
        self.minsize(1100, 680)
        self.configure(fg_color=BG_ROOT)

        self._scanner   = NetworkScanner()
        self._detector  = StreamDetector()
        self._player    = VideoPlayer()

        self._cameras:  List[CameraInfo]              = []
        self._cam_btns: Dict[str, ctk.CTkButton]      = {}
        self._selected: Optional[CameraInfo]          = None
        self._scanning  = False
        self._streaming = False

        self._build_ui()
        self._tick()          # starts the 30 ms UI refresh loop

    # ── UI CONSTRUCTION ──────────────────────────────────────────────────────

    def _build_ui(self):
        self._build_header()
        self._build_body()
        self._build_statusbar()

    # Header ──────────────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=BG_PANEL, height=58, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        # left: logo
        ctk.CTkLabel(
            hdr, text=" ⚡ IPCAM HUNTER",
            font=ctk.CTkFont("Courier New", 20, "bold"),
            text_color=NEON_GREEN
        ).pack(side="left", padx=18, pady=8)

        ctk.CTkLabel(
            hdr, text="Scanner de Câmeras IP & Visualizador ao Vivo",
            font=ctk.CTkFont("Courier New", 10),
            text_color=DIM
        ).pack(side="left", padx=4)

        # right: status pill
        self._pill = ctk.CTkLabel(
            hdr, text="● OCIOSO",
            font=ctk.CTkFont("Courier New", 11, "bold"),
            text_color=DIM
        )
        self._pill.pack(side="right", padx=20)

    # Body ────────────────────────────────────────────────────────────────────
    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color=BG_ROOT)
        body.pack(fill="both", expand=True, padx=8, pady=(4, 0))

        # ── LEFT PANEL (300 px fixed) ──────────────────────────────────────
        left = ctk.CTkFrame(body, width=306, fg_color=BG_PANEL, corner_radius=10)
        left.pack(side="left", fill="y", padx=(0, 6), pady=4)
        left.pack_propagate(False)
        self._build_left(left)

        # ── RIGHT PANEL (video) ────────────────────────────────────────────
        right = ctk.CTkFrame(body, fg_color=BG_PANEL, corner_radius=10)
        right.pack(side="right", fill="both", expand=True, pady=4)
        self._build_right(right)

    # LEFT: controls ──────────────────────────────────────────────────────────
    def _build_left(self, parent):
        pad = {"padx": 14}

        # ── Section: Network ────────────────────────────────────────────────
        self._section_label(parent, "◈  ALVO DA REDE", NEON_CYAN)

        self._net_entry = ctk.CTkEntry(
            parent, placeholder_text="192.168.0.0/24",
            font=ctk.CTkFont("Courier New", 12),
            fg_color=BG_INPUT, border_color=NEON_CYAN, border_width=1,
            text_color=BRIGHT, height=36
        )
        self._net_entry.insert(0, "192.168.0.0/24")
        self._net_entry.pack(fill="x", pady=(2, 6), **pad)

        # threads slider row
        trow = ctk.CTkFrame(parent, fg_color="transparent")
        trow.pack(fill="x", **pad)
        ctk.CTkLabel(trow, text="THREADS (paralelos):", font=ctk.CTkFont("Courier New", 9),
                     text_color=DIM).pack(side="left")
        self._tval_lbl = ctk.CTkLabel(
            trow, text="60", font=ctk.CTkFont("Courier New", 9, "bold"),
            text_color=NEON_GREEN)
        self._tval_lbl.pack(side="right")

        self._threads_sl = ctk.CTkSlider(
            parent, from_=10, to=120, number_of_steps=11,
            fg_color=BG_CARD, progress_color=NEON_GREEN,
            button_color=NEON_GREEN, button_hover_color=NEON_CYAN,
            command=lambda v: self._tval_lbl.configure(text=str(int(v)))
        )
        self._threads_sl.set(60)
        self._threads_sl.pack(fill="x", pady=(2, 10), **pad)

        # Scan button
        self._scan_btn = ctk.CTkButton(
            parent, text="◈  ESCANEAR REDE",
            font=ctk.CTkFont("Courier New", 13, "bold"),
            fg_color="#041a04", hover_color="#062a06",
            border_color=NEON_GREEN, border_width=1,
            text_color=NEON_GREEN, height=42,
            command=self._on_scan_toggle
        )
        self._scan_btn.pack(fill="x", pady=(0, 4), **pad)

        # Progress bar
        self._progress = ctk.CTkProgressBar(
            parent, fg_color=BG_CARD, progress_color=NEON_GREEN, height=3
        )
        self._progress.set(0)
        self._progress.pack(fill="x", pady=(0, 10), **pad)

        self._sep(parent)

        # ── Section: Camera List ─────────────────────────────────────────────
        top_row = ctk.CTkFrame(parent, fg_color="transparent")
        top_row.pack(fill="x", **pad, pady=(8, 2))
        ctk.CTkLabel(top_row, text="◈  CÂMERAS ENCONTRADAS",
                     font=ctk.CTkFont("Courier New", 11, "bold"),
                     text_color=NEON_CYAN).pack(side="left")
        self._count_lbl = ctk.CTkLabel(top_row, text="0",
                                        font=ctk.CTkFont("Courier New", 10, "bold"),
                                        text_color=NEON_AMBER)
        self._count_lbl.pack(side="right")

        # ── Parte inferior fixa (pack side=bottom ANTES da lista expandir) ─────
        bottom = ctk.CTkFrame(parent, fg_color="transparent")
        bottom.pack(side="bottom", fill="x")

        # Botões Open / Stop
        self._stop_btn = ctk.CTkButton(
            bottom, text="■  PARAR TRANSMISSÃO",
            font=ctk.CTkFont("Courier New", 11),
            fg_color="#1a0000", hover_color="#330000",
            border_color=RED_ERR, border_width=1,
            text_color=RED_ERR, height=34,
            state="disabled", command=self._on_stop
        )
        self._stop_btn.pack(fill="x", pady=(0, 10), **pad)

        self._open_btn = ctk.CTkButton(
            bottom, text="▶  ABRIR AO VIVO",
            font=ctk.CTkFont("Courier New", 14, "bold"),
            fg_color="#001a33", hover_color="#002a55",
            border_color=NEON_CYAN, border_width=2,
            text_color=NEON_CYAN, height=46,
            state="disabled", command=self._on_open
        )
        self._open_btn.pack(fill="x", pady=(6, 4), **pad)

        ctk.CTkFrame(bottom, height=1, fg_color=BORDER).pack(fill="x", padx=8, pady=(4, 0))

        # Info da câmera selecionada
        self._section_label(bottom, "◈  INFO DA CÂMERA", NEON_CYAN)

        info_card = ctk.CTkFrame(bottom, fg_color=BG_CARD, corner_radius=8)
        info_card.pack(fill="x", pady=(2, 6), **pad)

        self._i_ip    = self._info_row(info_card, "IP")
        self._i_ports = self._info_row(info_card, "PORTS")
        self._i_proto = self._info_row(info_card, "PROTO")
        self._i_creds = self._info_row(info_card, "CREDS")
        self._i_url   = self._info_row(info_card, "URL", wrap=180)

        ctk.CTkFrame(bottom, height=1, fg_color=BORDER).pack(fill="x", padx=8, pady=(0, 4))

        # ── Lista de câmeras — expande o espaço restante ─────────────────────
        self._cam_scroll = ctk.CTkScrollableFrame(
            parent, fg_color=BG_CARD, corner_radius=6,
            scrollbar_button_color=NEON_GREEN,
            scrollbar_button_hover_color=NEON_CYAN
        )
        self._cam_scroll.pack(fill="both", expand=True, pady=(0, 4), **pad)

    # RIGHT: video ────────────────────────────────────────────────────────────
    def _build_right(self, parent):
        # top bar
        bar = ctk.CTkFrame(parent, fg_color=BG_CARD, height=38, corner_radius=0)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        ctk.CTkLabel(bar, text="◈  TRANSMISSÃO AO VIVO",
                     font=ctk.CTkFont("Courier New", 12, "bold"),
                     text_color=NEON_PINK).pack(side="left", padx=14, pady=8)

        self._stream_lbl = ctk.CTkLabel(
            bar, text="",
            font=ctk.CTkFont("Courier New", 10, "bold"),
            text_color=NEON_GREEN)
        self._stream_lbl.pack(side="right", padx=14)

        # video area
        self._video_area = ctk.CTkFrame(parent, fg_color="#000000", corner_radius=0)
        self._video_area.pack(fill="both", expand=True, padx=2, pady=(1, 2))

        # no-signal overlay
        self._nosig = ctk.CTkLabel(
            self._video_area,
            text="SEM SINAL\n\nSelecione uma câmera da lista\ne pressione  ▶ ABRIR AO VIVO",
            font=ctk.CTkFont("Courier New", 15, "bold"),
            text_color="#1e2a38"
        )
        self._nosig.place(relx=0.5, rely=0.5, anchor="center")

        # scanning overlay (shown while probing)
        self._probing_lbl = ctk.CTkLabel(
            self._video_area, text="",
            font=ctk.CTkFont("Courier New", 11),
            text_color=NEON_AMBER
        )
        self._probing_lbl.place(relx=0.5, rely=0.6, anchor="center")

        # video label
        self._vid_lbl = ctk.CTkLabel(self._video_area, text="")
        # not placed until stream starts

    # Statusbar ───────────────────────────────────────────────────────────────
    def _build_statusbar(self):
        sb = ctk.CTkFrame(self, fg_color=BG_CARD, height=26, corner_radius=0)
        sb.pack(fill="x", side="bottom")
        sb.pack_propagate(False)

        self._status_lbl = ctk.CTkLabel(
            sb, text="Pronto  —  informe o range de rede e pressione ESCANEAR",
            font=ctk.CTkFont("Courier New", 9), text_color=DIM)
        self._status_lbl.pack(side="left", padx=10)

        self._fps_lbl = ctk.CTkLabel(
            sb, text="",
            font=ctk.CTkFont("Courier New", 9), text_color=NEON_GREEN)
        self._fps_lbl.pack(side="right", padx=10)

    # ── WIDGET HELPERS ────────────────────────────────────────────────────────

    def _section_label(self, parent, text, color):
        ctk.CTkLabel(parent, text=text,
                     font=ctk.CTkFont("Courier New", 11, "bold"),
                     text_color=color).pack(anchor="w", padx=14, pady=(10, 2))

    def _sep(self, parent):
        ctk.CTkFrame(parent, height=1, fg_color=BORDER).pack(fill="x", padx=8)

    def _info_row(self, parent, key: str, wrap: int = 0):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=1)
        ctk.CTkLabel(row, text=f"{key}:", width=48,
                     font=ctk.CTkFont("Courier New", 9, "bold"),
                     text_color=NEON_GREEN, anchor="w").pack(side="left")
        val = ctk.CTkLabel(row, text="—",
                           font=ctk.CTkFont("Courier New", 9),
                           text_color=BRIGHT, anchor="w",
                           wraplength=wrap if wrap else 0)
        val.pack(side="left", fill="x", expand=True)
        return val

    # ── SCAN LOGIC ────────────────────────────────────────────────────────────

    def _on_scan_toggle(self):
        if self._scanning:
            self._scanner.stop()
            self._scanning = False
            self._scan_btn.configure(
                text="◈  SCAN NETWORK",
                fg_color="#041a04", border_color=NEON_GREEN, text_color=NEON_GREEN)
            self._set_pill("● OCIOSO", DIM)
            self._set_status("Scan interrompido pelo usuário.")
        else:
            self._start_scan()

    def _start_scan(self):
        net = self._net_entry.get().strip()
        try:
            ipaddress.ip_network(net, strict=False)
        except ValueError:
            self._set_status("✗  Rede inválida — use formato CIDR ex: 192.168.0.0/24", RED_ERR)
            return

        # clear previous
        for btn in self._cam_btns.values():
            btn.destroy()
        self._cam_btns.clear()
        self._cameras.clear()
        self._selected = None
        self._count_lbl.configure(text="0")
        self._reset_info()
        self._open_btn.configure(state="disabled")
        self._progress.set(0)

        self._scanning = True
        self._scan_btn.configure(
            text="■  PARAR SCAN",
            fg_color="#1a0000", border_color=RED_ERR, text_color=RED_ERR)
        self._set_pill("● ESCANEANDO", NEON_GREEN)
        self._set_status("Escaneando rede …")

        threads = int(self._threads_sl.get())
        threading.Thread(
            target=self._scan_worker, args=(net, threads), daemon=True
        ).start()

    def _scan_worker(self, net: str, threads: int):
        self._scanner.scan(
            net, threads=threads,
            found_cb  = lambda cam: self.after(0, self._on_camera_found, cam),
            progress_cb = lambda pct: self.after(0, self._on_scan_progress, pct)
        )
        self.after(0, self._on_scan_done)

    def _on_scan_progress(self, pct: float):
        self._progress.set(pct)
        self._set_status(
            f"Escaneando …  {int(pct*100)}%   ·   Encontrados: {len(self._cameras)} dispositivo(s)")

    def _on_camera_found(self, cam: CameraInfo):
        self._cameras.append(cam)
        self._count_lbl.configure(text=str(len(self._cameras)))

        btn = ctk.CTkButton(
            self._cam_scroll,
            text=f"  ◉  {cam.ip}",
            font=ctk.CTkFont("Courier New", 11),
            fg_color="transparent",
            hover_color="#0d2218",
            border_color=BORDER, border_width=1,
            text_color=BRIGHT, anchor="w", height=36,
            command=lambda c=cam: self._select_camera(c)
        )
        btn.pack(fill="x", pady=2)
        self._cam_btns[cam.ip] = btn

        # kick off background protocol detection
        threading.Thread(
            target=self._detect_worker, args=(cam,), daemon=True
        ).start()

    def _on_scan_done(self):
        self._scanning = False
        self._scan_btn.configure(
            text="◈  ESCANEAR REDE",
            fg_color="#041a04", border_color=NEON_GREEN, text_color=NEON_GREEN)
        self._progress.set(1.0)
        n = len(self._cameras)
        self._set_status(f"✓  Scan concluído  —  {n} dispositivo(s) encontrado(s)", NEON_GREEN)
        self._set_pill("● CONCLUÍDO", NEON_CYAN)

    # ── DETECTION ─────────────────────────────────────────────────────────────

    def _detect_worker(self, cam: CameraInfo):
        def scb(msg):
            if self._selected and self._selected.ip == cam.ip:
                self.after(0, self._probing_lbl.configure, {"text": msg})
            self.after(0, self._set_status, msg)

        ok = self._detector.detect(cam, status_cb=scb)
        self.after(0, self._on_detected, cam, ok)

    def _on_detected(self, cam: CameraInfo, ok: bool):
        if cam.ip not in self._cam_btns:
            return
        btn = self._cam_btns[cam.ip]
        if ok:
            col = NEON_GREEN if cam.stream_type == "RTSP" else NEON_CYAN
            btn.configure(
                text=f"  ◉  {cam.ip}   [{cam.stream_type}]",
                border_color=col, text_color=col)
        else:
            btn.configure(
                text=f"  ✗  {cam.ip}   [SEM STREAM]",
                text_color=DIM, border_color=BORDER)

        # refresh info panel if this camera is selected
        if self._selected and self._selected.ip == cam.ip:
            self._refresh_info(cam)
            if ok:
                self._open_btn.configure(state="normal")
            self._probing_lbl.configure(text="")

    # ── CAMERA SELECTION ──────────────────────────────────────────────────────

    def _select_camera(self, cam: CameraInfo):
        # deselect old
        if self._selected and self._selected.ip in self._cam_btns:
            self._cam_btns[self._selected.ip].configure(fg_color="transparent")

        self._selected = cam
        self._cam_btns[cam.ip].configure(fg_color="#0a2010")
        self._refresh_info(cam)

        if cam.stream_url:
            self._open_btn.configure(state="normal")
            self._probing_lbl.configure(text="")
        else:
            self._open_btn.configure(state="disabled")
            if cam.status == "probing":
                self._probing_lbl.configure(
                    text=f"◈  Detectando {cam.ip}  …", text_color=NEON_AMBER)

    def _refresh_info(self, cam: CameraInfo):
        self._i_ip.configure(text=cam.ip)
        self._i_ports.configure(
            text=", ".join(str(p) for p in cam.open_ports) or "—")

        if cam.stream_type:
            col = NEON_GREEN if cam.stream_type == "RTSP" else NEON_CYAN
            self._i_proto.configure(text=cam.stream_type, text_color=col)
        else:
            status_map = {
                "found":   ("Detectando…",  NEON_AMBER),
                "probing": ("Testando…",    NEON_AMBER),
                "error":   ("Sem stream",   RED_ERR),
            }
            txt, col = status_map.get(cam.status, ("—", DIM))
            self._i_proto.configure(text=txt, text_color=col)

        cred = f"{cam.credentials[0]} / {cam.credentials[1]}" \
               if cam.credentials else "—"
        self._i_creds.configure(text=cred, text_color=BRIGHT)

        url = cam.stream_url or "—"
        self._i_url.configure(text=url)

    def _reset_info(self):
        for lbl in (self._i_ip, self._i_ports, self._i_proto,
                    self._i_creds, self._i_url):
            lbl.configure(text="—", text_color=BRIGHT)

    # ── STREAM OPEN / STOP ────────────────────────────────────────────────────

    def _on_open(self):
        cam = self._selected
        if not cam or not cam.stream_url:
            return

        # stop any current stream
        self._player.stop()
        self._streaming = True

        col = NEON_GREEN if cam.stream_type == "RTSP" else NEON_CYAN
        self._stream_lbl.configure(
            text=f"● {cam.stream_type}  ·  {cam.ip}", text_color=col)
        self._nosig.place_forget()
        self._probing_lbl.configure(text="")
        self._vid_lbl.place(relx=0.5, rely=0.5, anchor="center")

        self._open_btn.configure(state="disabled")
        self._stop_btn.configure(state="normal")
        self._set_pill("● AO VIVO", NEON_PINK)
        self._set_status(f"Transmitindo  {cam.stream_url}")

        self._player.start(cam.stream_url)

    def _on_stop(self):
        self._player.stop()
        self._streaming = False

        self._vid_lbl.place_forget()
        self._nosig.place(relx=0.5, rely=0.5, anchor="center")
        self._stream_lbl.configure(text="")
        self._fps_lbl.configure(text="")

        self._stop_btn.configure(state="disabled")
        if self._selected and self._selected.stream_url:
            self._open_btn.configure(state="normal")

        self._set_pill("● OCIOSO", DIM)
        self._set_status("Transmissão encerrada.")

    # ── VIDEO REFRESH LOOP (30 ms) ────────────────────────────────────────────

    def _tick(self):
        if self._streaming:
            frame = self._player.get_frame()
            if frame is not None:
                self._push_frame(frame)
            # update FPS bar
            if self._player.fps > 0:
                w, h = self._player.resolution
                self._fps_lbl.configure(
                    text=f"FPS: {self._player.fps:.1f}  ·  {w}×{h}"
                         f"  ·  quadro #{self._player.frame_count}")
        self.after(30, self._tick)

    def _push_frame(self, frame: np.ndarray):
        try:
            aw = self._video_area.winfo_width()
            ah = self._video_area.winfo_height()
            if aw < 10 or ah < 10:
                return
            fh, fw = frame.shape[:2]
            scale = min(aw / fw, ah / fh)
            nw, nh = max(1, int(fw * scale)), max(1, int(fh * scale))
            resized  = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
            rgb      = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            pil_img  = Image.fromarray(rgb)
            ctk_img  = ctk.CTkImage(pil_img, size=(nw, nh))
            self._vid_lbl.configure(image=ctk_img)
            self._vid_lbl._ctk_image = ctk_img   # keep hard reference
        except Exception:
            pass

    # ── STATUS HELPERS ────────────────────────────────────────────────────────

    def _set_status(self, msg: str, color: str = DIM):
        self._status_lbl.configure(text=msg, text_color=color)

    def _set_pill(self, text: str, color: str):
        self._pill.configure(text=text, text_color=color)

    # ── CLEANUP ───────────────────────────────────────────────────────────────

    def on_close(self):
        self._player.stop()
        self._scanner.stop()
        self.destroy()


# ─────────────────────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # Suprimir warnings verbosos do OpenCV/FFMPEG no terminal
    os.environ["OPENCV_LOG_LEVEL"] = "ERROR"
    # redirecionar stderr do processo para /dev/null suprime logs do FFMPEG
    import sys
    devnull = open(os.devnull, 'w')
    # só suprime se não estiver em modo debug
    if "--debug" not in sys.argv:
        os.dup2(devnull.fileno(), 2)

    app = IPCamHunter()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
