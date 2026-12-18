"""Local desktop lifecycle and periodic tasks. No remote service."""
import ctypes
import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

DEFAULT = dict(close_to_tray=False, startup=False, minimized=False, sync=False, sync_hours=24)
LOG = logging.getLogger(__name__)

def config(data):
    try:
        raw = json.loads((Path(data)/'background.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raw = {}
    return {**DEFAULT, **{k:v for k,v in raw.items() if k in DEFAULT}}

def save(data, values):
    p = config(data)
    for k in ('close_to_tray','startup','minimized','sync'):
        if k in values: p[k] = bool(values[k])
    if 'sync_hours' in values:
        n = int(values['sync_hours'])
        if n not in (6,12,24): raise ValueError('Intervalo no válido.')
        p['sync_hours'] = n
    if p['startup'] and not getattr(sys,'frozen',False):
        raise ValueError('El inicio con Windows requiere la versión instalada.')
    if os.name == 'nt':
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
            if p['startup']:
                command = subprocess.list2cmdline([sys.executable] + (['--minimized'] if p['minimized'] else []))
                winreg.SetValueEx(key,'Ludium Launcher',0,winreg.REG_SZ,command)
            else:
                try: winreg.DeleteValue(key,'Ludium Launcher')
                except FileNotFoundError: pass
    path = Path(data)/'background.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(p),encoding='utf-8')
    os.replace(tmp,path)
    return p

class SingleInstance:
    def __init__(self):
        self.handle = None
    def acquire(self):
        if os.name != 'nt': return True
        kernel = ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
        kernel.CreateMutexW.restype = ctypes.c_void_p
        self.handle = kernel.CreateMutexW(None,False,'Local\\LudiumLauncher.Desktop')
        if not self.handle: raise OSError('No se pudo crear el mutex.')
        if ctypes.get_last_error() == 183:
            self.close()
            ctypes.windll.user32.MessageBoxW(None,'Ludium ya está abierto. Usa el icono junto al reloj de Windows.','Ludium',0x40)
            return False
        return True
    def close(self):
        if self.handle:
            kernel = ctypes.WinDLL('kernel32')
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel.CloseHandle(self.handle)
            self.handle = None

def due(last, hours, now):
    return now - (last or 0) >= hours * 3600

class Service:
    def __init__(self, gv):
        self.gv = gv
        self.window = None
        self.tray = None
        self.exiting = False
        self.stopped = threading.Event()
        self.wake = threading.Event()
        self.manual = threading.Event()
        self.thread = None
        self.sync_lock = threading.Lock()
    def attach(self, window, instance):
        self.window = window
        window.events.closing += self.closing
    def closing(self):
        if not self.exiting and self.tray and config(self.gv.DATA)['close_to_tray']:
            # The closing callback is synchronous in pywebview.
            threading.Thread(target=self.window.hide,daemon=True).start()
            return False
        self.exiting = True
        self.stopped.set()
    def show(self, *_):
        self.window.show()
        self.window.restore()
    def quit(self, *_):
        self.exiting = True
        self.stopped.set()
        self.wake.set()
        # Auxiliary shop windows must not keep the app alive after exit.
        import webview
        for window in list(webview.windows):
            if window is not self.window:
                try: window.destroy()
                except Exception: LOG.exception("Error al cerrar ventana auxiliar")
        self.window.destroy()
    def request_alerts(self, *_):
        self.manual.set()
        self.wake.set()
    def start(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            image = Image.new('RGBA',(64,64),(0,0,0,0))
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((2,2,61,61),radius=15,fill='#7764de')
            draw.line([(19,16),(19,44),(45,44)],fill='white',width=8)
            draw.polygon([(34,16),(47,24),(34,31)],fill='#d9d1ff')
            self.tray = pystray.Icon('Ludium',image,'Ludium Launcher',pystray.Menu(
                pystray.MenuItem('Abrir Ludium',self.show,default=True),
                pystray.MenuItem('Comprobar avisos',self.request_alerts),
                pystray.MenuItem('Salir de Ludium',self.quit)))
            threading.Thread(target=self.tray.run,daemon=True).start()
            if '--minimized' in sys.argv and config(self.gv.DATA)['minimized']:
                self.window.hide()
        except Exception:
            self.tray = None
            LOG.exception('No se pudo iniciar la bandeja')
        self.thread = threading.Thread(target=self.loop,daemon=True)
        self.thread.start()
    def stop(self):
        self.stopped.set()
        self.wake.set()
        if self.tray:
            try: self.tray.stop()
            except Exception: LOG.exception('Error al cerrar bandeja')
    def loop(self):
        import alerts, backups, image_cache
        # Let the UI load before disk and network work.
        if self.stopped.wait(3): return
        try:
            backups.daily(self.gv.DATA)
            image_cache.prune(self.gv.DATA)
        except Exception: LOG.exception('Copia o caché inicial')
        try:
            with self.gv.db() as c:
                self.gv.scan(c)
        except Exception: LOG.exception('Detección inicial')
        first = True
        last_sync = time.time()
        last_maintenance = time.monotonic()
        while not self.stopped.is_set():
            try:
                now = time.time()
                if time.monotonic()-last_maintenance>=3600:
                    last_maintenance=time.monotonic()
                    backups.daily(self.gv.DATA)
                    image_cache.prune(self.gv.DATA)
                with self.gv.db() as c:
                    p = {**alerts.PREF, **alerts.get(c,'prefs',{})}
                    last = alerts.get(c,'last',0)
                manual = self.manual.is_set()
                self.manual.clear()
                if manual or (first and p['startup']) or (p['automatic'] and due(last,p['hours'],now)):
                    with self.gv.db() as c: alerts.check(c,self.gv.DATA)
                first = False
                bg = config(self.gv.DATA)
                if bg['sync'] and due(last_sync,bg['sync_hours'],now):
                    last_sync = now
                    with self.gv.db() as c: self.gv.sync_all(c)
            except Exception: LOG.exception('Comprobación de segundo plano')
            self.wake.wait(120)
            self.wake.clear()

