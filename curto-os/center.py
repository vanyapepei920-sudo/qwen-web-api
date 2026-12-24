#!/usr/bin/python3
import os, sys, shutil, subprocess
from pathlib import Path
from PyQt5.QtCore import Qt, QTimer, QProcess
from PyQt5.QtWidgets import (QApplication,QWidget,QLabel,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QPushButton,QProgressBar,QMessageBox)
STYLE = """
QWidget {background:#0b1120;color:#e9f2ff;font-family:'Noto Sans';font-size:14px;}
QFrame#card {background:#141f33;border:1px solid #293a55;border-radius:16px;}
QLabel {background:transparent;}
QLabel#muted {color:#90a3be;font-size:12px;}
QLabel#hero {font-size:32px;font-weight:700;color:#e8faff;}
QLabel#metric {font-size:24px;font-weight:700;color:#7ce6fa;}
QPushButton {background:#202f49;color:#e9f2ff;border:1px solid #38516e;border-radius:10px;padding:12px;text-align:left;}
QPushButton:hover {background:#2c4365;border-color:#76dffa;}
QPushButton:pressed {background:#125b76;}
QPushButton:checked {background:#123d56;border:2px solid #76dffa;}
QPushButton:disabled {color:#63728a;}
QProgressBar {background:#25344e;border:0;border-radius:4px;height:7px;text-align:center;}
QProgressBar::chunk {background:#60ddf3;border-radius:4px;}
"""
def text(s, name=''):
    w=QLabel(s);w.setObjectName(name);w.setWordWrap(True);return w
def card(title, desc):
    f=QFrame();f.setObjectName('card');v=QVBoxLayout(f);v.setContentsMargins(17,17,17,17);v.setSpacing(9)
    v.addWidget(text(title));v.addWidget(text(desc,'muted'));return f,v
def spawn(command):
    if not shutil.which(command[0]):
        QMessageBox.warning(None,'Curto','Программа пока не установлена.');return
    try: subprocess.Popen(command,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError as err: QMessageBox.warning(None,'Curto',str(err))
def totals():
    try:
        n=[int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
        return (sum(n),n[3]+n[4])
    except (OSError,ValueError,IndexError): return (0,0)
class Center(QWidget):
    def __init__(self):
        super().__init__();self.setWindowTitle('Curto Control Center');self.resize(920,690);self.setMinimumSize(680,550)
        root=QVBoxLayout(self);root.setContentsMargins(26,22,26,22);root.setSpacing(14)
        top=QHBoxLayout();head=QVBoxLayout();head.addWidget(text('CURTO  /  CONTROL CENTER','hero'));head.addWidget(text('Curto OS 0.3 • Игры, оформление и приложения','muted'));top.addLayout(head,1)
        self.badge=text('●  СИСТЕМА В СЕТИ','muted');self.badge.setText('●  ЛОКАЛЬНАЯ СИСТЕМА');top.addWidget(self.badge);root.addLayout(top)
        metrics=QHBoxLayout()
        self.metrics={}
        for name,desc in [('CPU','Загрузка процессора'),('RAM','Использование памяти'),('DISK','Свободное место')]:
            f,v=card(name,desc);val=text('—','metric');bar=QProgressBar();bar.setTextVisible(False);v.addWidget(val);v.addWidget(bar);self.metrics[name]=(val,bar);metrics.addWidget(f,1)
        root.addLayout(metrics)
        f,v=card('Производительность','Выберите нагрузку эффектов Plasma. Профиль меняет оформление и скорость анимаций, без разгона железа.')
        row=QHBoxLayout();self.buttons={}
        for key,label in [('ultra','Liquid Ultra\nБольше эффектов'),('balanced','Balanced\nЛёгкое размытие'),('performance','Performance\nМинимум эффектов')]:
            b=QPushButton(label);b.setCheckable(True);b.clicked.connect(lambda _,k=key:self.apply(k));row.addWidget(b,1);self.buttons[key]=b
        v.addLayout(row);self.profile_status=text('','muted');v.addWidget(self.profile_status);root.addWidget(f)
        lower=QHBoxLayout()
        f,v=card('Магазин приложений','Discover: установка, удаление и обновление приложений из репозиториев и Flatpak.')
        b=QPushButton('Открыть магазин  ↗');b.clicked.connect(lambda:spawn(['plasma-discover']));v.addWidget(b)
        self.flat=QPushButton('Подключить Flathub');self.flat.clicked.connect(self.flathub);v.addWidget(self.flat)
        self.flatstatus=text('Дополнительный каталог, требуется интернет.','muted');v.addWidget(self.flatstatus);lower.addWidget(f,1)
        f,v=card('Игровые инструменты','GameMode и MangoHud предустановлены. В параметрах запуска Steam используйте команду ниже.')
        b=QPushButton('Скопировать параметры Steam');b.clicked.connect(self.copy);v.addWidget(b)
        b=QPushButton('Открыть системный монитор');b.clicked.connect(lambda:spawn(['plasma-systemmonitor']));v.addWidget(b);self.msg=text('gamemoderun mangohud %command%','muted');v.addWidget(self.msg);lower.addWidget(f,1)
        root.addLayout(lower);root.addStretch()
        self.prev=totals();self.refresh();self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(2500);self.sync()
    def sync(self):
        try: current=(Path.home()/'.config/curto/profile').read_text().strip()
        except OSError: current=''
        kde='KDE' in os.environ.get('XDG_CURRENT_DESKTOP','')
        for k,b in self.buttons.items(): b.setChecked(k==current);b.setEnabled(kde)
        self.profile_status.setText(('Активный профиль: '+current if current else 'Настройки Plasma ещё не изменены.') if kde else 'Профили эффектов доступны в KDE Plasma.')
    def apply(self,key):
        p=subprocess.run(['/usr/local/bin/curto-profile',key],capture_output=True,timeout=10)
        self.sync()
        if p.returncode: QMessageBox.warning(self,'Curto','Не удалось применить профиль.')
    def copy(self):
        QApplication.clipboard().setText('gamemoderun mangohud %command%');self.msg.setText('Параметры скопированы.')
    def flathub(self):
        self.flat.setEnabled(False);self.flatstatus.setText('Подключаем официальный каталог…')
        self.process=QProcess(self);self.process.finished.connect(self.flat_done);self.process.errorOccurred.connect(lambda _:self.flat_done(1,0))
        self.process.start('flatpak',['remote-add','--user','--if-not-exists','flathub','https://flathub.org/repo/flathub.flatpakrepo'])
    def flat_done(self,code,status):
        self.flat.setEnabled(True);self.flatstatus.setText('Flathub подключён. Переоткройте Discover.' if code==0 else 'Не удалось подключить Flathub. Проверьте сеть.')
    def refresh(self):
        try:
            now=totals();delta=now[0]-self.prev[0];cpu=round(100*(1-(now[1]-self.prev[1])/delta)) if delta>0 else 0;self.prev=now
            mem={line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines() if len(line.split())>=2}
            ram=round(100*(1-mem['MemAvailable']/mem['MemTotal']));disk=shutil.disk_usage(str(Path.home()));free=round(disk.free/1024**3,1)
            for name,val,percent in [('CPU',f'{cpu}%',cpu),('RAM',f'{ram}%',ram),('DISK',f'{free} ГиБ',round(100*disk.free/disk.total))]:
                self.metrics[name][0].setText(val);self.metrics[name][1].setValue(max(0,min(percent,100)))
        except (OSError,ValueError,KeyError,ZeroDivisionError): pass
if __name__=='__main__':
    app=QApplication(sys.argv);app.setStyleSheet(STYLE);window=Center()
    if '--self-test' in sys.argv:
        assert len(window.buttons)==3 and len(window.metrics)==3
        assert shutil.which('plasma-discover') and shutil.which('flatpak') and shutil.which('gamemoderun') and shutil.which('mangohud')
        print('CURTO_CENTER_OK');sys.exit(0)
    window.show();sys.exit(app.exec_())
