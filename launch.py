"""Small Windows/Linux desktop photo picker. Results open as a local HTML file."""
import datetime, threading, webbrowser
from pathlib import Path
from tkinter import Tk, StringVar, filedialog, messagebox, ttk

from seamline import run, ocr, check_ocr
from PIL import Image

r=Tk()
r.title('Seamline — reassemble a torn note')
r.geometry('680x350')
pad=ttk.Frame(r,padding=24);pad.pack(fill='both',expand=True)
ttk.Label(pad,text='Seamline',font=('Segoe UI',26)).pack(anchor='w')
ttk.Label(pad,text='Use an overhead photo of separated, light-colored pieces on a dark surface.').pack(anchor='w',pady=(4,14))
lang=StringVar(value='eng')
lf=ttk.Frame(pad);lf.pack(anchor='w')
ttk.Label(lf,text='OCR language: ').pack(side='left')
ttk.Entry(lf,textvariable=lang,width=9).pack(side='left')
ocr_msg=StringVar(value='Checking Tesseract…')
def refresh():
    language=lang.get().strip() or 'eng'
    def task():
        _, note=check_ocr(language)
        r.after(0,lambda:ocr_msg.set(note))
    threading.Thread(target=task,daemon=True).start()
ttk.Button(lf,text='Check OCR',command=refresh).pack(side='left',padx=8)
ttk.Label(pad,textvariable=ocr_msg,wraplength=620).pack(anchor='w',pady=(5,2))
r.after(0,refresh)
msg=StringVar(value='Photos are processed locally. Nothing is uploaded.')
def choose():
    f=filedialog.askopenfilename(filetypes=[('Images','*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff'),('All files','*.*')])
    if not f:return
    out=Path.home()/'Seamline Results'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    language=lang.get().strip() or 'eng'
    button.state(['disabled'])
    msg.set('Detecting fragments and comparing edges…')
    def task():
        try:
            stats=run(Path(f),out,language=language)
            r.after(0,lambda:finished(out,stats))
        except Exception as e:
            m=str(e);r.after(0,lambda:failed(m))
    threading.Thread(target=task,daemon=True).start()
def finished(out,stats):
    button.state(['!disabled'])
    uri=(out/'report.html').as_uri()
    msg.set(f"Done: {stats['largest']} of {stats['detected']} in the largest group. Opening the report in your browser.")
    webbrowser.open(uri)
def failed(m):
    button.state(['!disabled']);msg.set('Could not create the report.');messagebox.showerror('Seamline',m)
button=ttk.Button(pad,text='Choose a photo',command=choose)
button.pack(anchor='w',pady=5)
def read_export():
    f=filedialog.askopenfilename(filetypes=[('PNG','*.png'),('All files','*.*')])
    if not f:return
    language=lang.get().strip() or 'eng';read_btn.state(['disabled'])
    def task():
        try:
            a=Image.open(f).convert('RGBA')
            a=a.crop(a.getchannel('A').getbbox() or (0,0,*a.size))
            text,_,note=ocr(a,language)
        except Exception as e:
            text,note='',str(e)
        def ready():
            read_btn.state(['!disabled'])
            if text:
                r.clipboard_clear();r.clipboard_append(text)
            messagebox.showinfo('OCR transcript',(text or 'No text recognized.')+'\n\n'+note+('\nCopied to the clipboard.' if text else ''))
        r.after(0,ready)
    threading.Thread(target=task,daemon=True).start()
read_btn=ttk.Button(pad,text='Run OCR on an exported PNG',command=read_export)
read_btn.pack(anchor='w',pady=(0,8))
ttk.Label(pad,textvariable=msg,wraplength=570).pack(anchor='w')
r.mainloop()
