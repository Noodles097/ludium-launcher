"""Console helper for packaged and source editions."""
import sys, json

def main():
    if len(sys.argv)==2 and sys.argv[1]=='--epic-login':
        import epic_login
        raise SystemExit(epic_login.run())
    elif len(sys.argv)>1 and sys.argv[1]=='--legendary':
        sys.argv=[sys.argv[0],*sys.argv[2:]]
        from legendary.cli import main as cli
        cli()
    elif len(sys.argv)==2 and sys.argv[1]=='--gog-login':
        import gog_direct
        raise SystemExit(gog_direct.graphical_login())
    elif len(sys.argv)==3 and sys.argv[1]=='--picker':
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk(); root.withdraw(); root.attributes('-topmost',True); root.update()
        try:
            if sys.argv[2]=='image':
                path=filedialog.askopenfilename(parent=root,title='Selecciona una portada',filetypes=[('Imágenes','*.jpg *.jpeg *.png *.webp')])
            else: path=(filedialog.askdirectory(parent=root,title='Selecciona una carpeta de juegos') if sys.argv[2]=='folder' else filedialog.askopenfilename(parent=root,title='Selecciona el ejecutable del juego',filetypes=[('Ejecutables','*.exe')]))
            print(json.dumps(path or ''))
        finally: root.destroy()
    else: raise SystemExit(2)
if __name__=='__main__': main()
