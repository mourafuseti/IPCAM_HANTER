# ⚡ IPCAM HUNTER — Wave Punk Hacker Edition

> Scanner de câmeras IP chinesas com visualização ao vivo. Interface gráfica profissional com tema dark neon.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue?style=flat-square&logo=python)
![CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-green?style=flat-square)
![OpenCV](https://img.shields.io/badge/Video-OpenCV-red?style=flat-square&logo=opencv)
![License](https://img.shields.io/badge/Licença-MIT-yellow?style=flat-square)

---

## 📸 Funcionalidades

- **Scan de rede** completo (ex: `192.168.0.0/24`) com threads paralelas configuráveis
- **Detecção automática** do protocolo: RTSP ou MJPEG/HTTP
- **17 padrões de URL RTSP** para câmeras chinesas (Hikvision, Dahua, genéricas)
- **12 combinações de credenciais** testadas automaticamente (`admin/admin`, `admin/`, etc.)
- **Visualização ao vivo** diretamente na interface (1080p, FPS em tempo real)
- **Interface dark neon** estilo Wave Punk Hacker com CustomTkinter
- Totalmente em **Português BR**

---

## 🖥️ Interface

```
┌─────────────────────────────────────────────────────────────────┐
│  ⚡ IPCAM HUNTER    Scanner de Câmeras IP & Visualizador       │
├──────────────────────┬──────────────────────────────────────────┤
│  ◈ ALVO DA REDE      │  ◈ TRANSMISSÃO AO VIVO                  │
│  [192.168.0.0/24  ]  │                                          │
│  THREADS: ───●── 60  │   ┌──────────────────────────────────┐  │
│  [◈ ESCANEAR REDE ]  │   │                                  │  │
│  ════════════════    │   │       VIDEO AO VIVO 1080p        │  │
│                      │   │                                  │  │
│  ◈ CÂMERAS           │   └──────────────────────────────────┘  │
│  ◉ 192.168.0.107     │                                          │
│    [RTSP]            │  FPS: 25.0 · 1920×1080 · quadro #432   │
│                      │                                          │
│  ◈ INFO DA CÂMERA    │                                          │
│  IP:    192.168.0.107│                                          │
│  PROTO: RTSP         │                                          │
│  CREDS: admin/admin  │                                          │
│                      │                                          │
│  [▶ ABRIR AO VIVO  ] │                                          │
│  [■ PARAR TRANSMISSÃO│                                          │
└──────────────────────┴──────────────────────────────────────────┘
```

---

## 🚀 Instalação

### Pré-requisitos

- Python 3.8+
- pip

### Instalar dependências

```bash
pip install -r requirements.txt
```

Ou no **Kali Linux** (sistema gerenciado):

```bash
pip install -r requirements.txt --break-system-packages
```

### Dependências

| Pacote | Versão mínima | Uso |
|---|---|---|
| `customtkinter` | 5.2.0 | Interface gráfica |
| `opencv-python` | 4.8.0 | Captura de vídeo RTSP/MJPEG |
| `Pillow` | 10.0.0 | Exibição de frames na UI |
| `numpy` | 1.24.0 | Processamento de imagem |

---

## ▶️ Como usar

```bash
python3 ipcam_hunter.py
```

### Passo a passo

1. **Informe a rede** no campo `ALVO DA REDE` (ex: `192.168.0.0/24`)
2. Ajuste o número de **threads** conforme sua rede (padrão: 60)
3. Clique em **◈ ESCANEAR REDE**
4. Aguarde — câmeras aparecem na lista com o protocolo detectado automaticamente
5. Clique em uma câmera da lista
6. Clique em **▶ ABRIR AO VIVO**
7. O vídeo aparece em tempo real no painel direito

---

## 📡 Protocolos suportados

### RTSP (porta 554 / 8554)
Padrões testados automaticamente:
```
rtsp://user:pass@ip:554/stream1
rtsp://user:pass@ip:554/h264/ch1/main/av_stream     ← Hikvision
rtsp://user:pass@ip:554/cam/realmonitor?channel=1   ← Dahua
rtsp://user:pass@ip:554/Streaming/Channels/1
rtsp://user:pass@ip:554/live/ch0
... e mais 12 padrões
```

### MJPEG / HTTP (porta 80 / 8080)
```
http://user:pass@ip:80/video.cgi
http://user:pass@ip:80/videostream.cgi
http://user:pass@ip:80/?action=stream
... e mais 7 padrões
```

---

## 🔑 Credenciais testadas automaticamente

| Usuário | Senha |
|---|---|
| admin | admin |
| admin | *(vazio)* |
| admin | 12345 |
| admin | 123456 |
| root | root |
| root | *(vazio)* |
| 888888 | 888888 |
| 666666 | 666666 |
| ... | ... |

---

## ⚠️ Aviso Legal

Esta ferramenta foi desenvolvida para uso em **redes próprias** e ambientes onde você tem **autorização explícita** para testar. O uso não autorizado em redes de terceiros pode ser ilegal. Use com responsabilidade.

---

## 🛠️ Tecnologias

- **[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)** — UI moderna dark mode
- **[OpenCV](https://opencv.org/)** — Captura RTSP/MJPEG via FFmpeg
- **[Pillow](https://python-pillow.org/)** — Renderização de frames
- **Python `socket` + `concurrent.futures`** — Scanner de rede paralelo

---

## 📁 Estrutura

```
IPCAM_HANTER/
├── ipcam_hunter.py     # Aplicação principal
├── requirements.txt    # Dependências Python
├── install.sh          # Script de instalação
└── README.md           # Este arquivo
```

---

Desenvolvido com 🖤 por **mourafuseti**
