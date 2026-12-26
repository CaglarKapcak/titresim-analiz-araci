"""Titreşim Lab arayüzü."""
import csv
import math
import os

import numpy as np
import os as _os
_os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")      # sistemde PyQt de kuruluysa pyqtgraph yanlış bağlamayı seçmesin
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea, QSpinBox,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget, QAbstractItemView,
                               QHeaderView, QInputDialog)

from . import __version__, analiz, dosya

STIL = """
QWidget { font-size: 13px; }
QPushButton { padding: 6px 12px; }
QPushButton#birincil { background: #6d28d9; color: white; border-radius: 4px; }
QPushButton#birincil:hover { background: #8043e0; }
QHeaderView::section { background: #4c1d95; color: white; padding: 5px; border: 0; font-weight: 600; }
QGroupBox { font-weight: 600; margin-top: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
"""
KUSUR_RENK = {"BPFO": "#e11d48", "BPFI": "#2563eb", "BSF": "#059669", "FTF": "#d97706"}


def uygulama_olustur():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
        app.setStyle("Fusion"); app.setStyleSheet(STIL)
        pg.setConfigOptions(antialias=True, background="w", foreground="#334155")
    return app


def spin(deger, alt, ust, adim=1.0, ondalik=2, ek=""):
    s = QDoubleSpinBox(); s.setDecimals(ondalik); s.setRange(alt, ust); s.setValue(deger); s.setSingleStep(adim)
    if ek:
        s.setSuffix(ek)
    return s


class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Titreşim Lab — Titreşim Analiz Aracı  v{__version__}")
        self.resize(1350, 800)
        self.x = None; self.fs = 0.0; self.ad = ""
        self.cizgiler = []                       # rulman işaret çizgileri (grafik, çizgi)
        self.son_spektrum = None

        self.sekmeler = QTabWidget()
        self.p_zaman = self._grafik("Zaman (s)", "Genlik")
        self.p_spek = self._grafik("Frekans (Hz)", "Genlik")
        self.p_zarf = self._grafik("Frekans (Hz)", "Zarf genliği")
        self.p_sg = pg.PlotWidget(); self.p_sg.setLabel("bottom", "Zaman (s)"); self.p_sg.setLabel("left", "Frekans (Hz)")
        self.img = pg.ImageItem(); self.p_sg.addItem(self.img)
        self.tablo_ist = QTableWidget(0, 2); self.tablo_ist.setHorizontalHeaderLabels(["Ölçüt", "Değer"])
        self.tablo_ist.verticalHeader().setVisible(False); self.tablo_ist.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo_ist.horizontalHeader().setStretchLastSection(True)
        self.tablo_tepe = QTableWidget(0, 2); self.tablo_tepe.setHorizontalHeaderLabels(["Tepe frekansı (Hz)", "Genlik"])
        self.tablo_tepe.verticalHeader().setVisible(False); self.tablo_tepe.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo_tepe.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        istw = QWidget(); il = QHBoxLayout(istw)
        for baslik, tb in (("Sinyal istatistikleri", self.tablo_ist), ("Spektrum tepeleri", self.tablo_tepe)):
            g = QGroupBox(baslik); gl = QVBoxLayout(g); gl.addWidget(tb); il.addWidget(g)
        for w, ad in ((self.p_zaman, "Zaman"), (self.p_spek, "Spektrum"), (self.p_sg, "Spektrogram"),
                      (self.p_zarf, "Zarf spektrumu"), (istw, "İstatistik")):
            self.sekmeler.addTab(w, ad)

        panel = self._panel()
        sc = QScrollArea(); sc.setWidget(panel); sc.setWidgetResizable(True); sc.setFixedWidth(330)
        merkez = QWidget(); ml = QHBoxLayout(merkez); ml.addWidget(sc); ml.addWidget(self.sekmeler, 1)
        self.setCentralWidget(merkez)
        self.l_durum = QLabel("Dosya açın ya da sentetik örnek yükleyin."); self.statusBar().addWidget(self.l_durum)

        m = self.menuBar().addMenu("&Dosya")
        for metin, f in (("Sinyal aç (CSV/TXT/WAV)…", self.dosya_ac), ("Sentetik rulman örneği yükle", self.sentetik_yukle),
                         ("Spektrumu CSV olarak kaydet…", self.spektrum_kaydet), ("Aktif grafiği PNG kaydet…", self.png_kaydet)):
            a = QAction(metin, self); a.triggered.connect(f); m.addAction(a)
        m.addSeparator(); a = QAction("Çıkış", self); a.triggered.connect(self.close); m.addAction(a)

    # ---------------------------------------------------------------- kurulum
    def _grafik(self, x, y):
        p = pg.PlotWidget(); p.showGrid(x=True, y=True, alpha=0.25)
        p.setLabel("bottom", x); p.setLabel("left", y)
        return p

    def _panel(self):
        w = QWidget(); l = QVBoxLayout(w)
        b_ac = QPushButton("Sinyal aç…"); b_ac.setObjectName("birincil"); b_ac.clicked.connect(self.dosya_ac)
        b_ornek = QPushButton("Sentetik rulman örneği"); b_ornek.clicked.connect(self.sentetik_yukle)
        self.l_bilgi = QLabel("Sinyal yok"); self.l_bilgi.setWordWrap(True); self.l_bilgi.setStyleSheet("color:#555")
        g1 = QGroupBox("Sinyal"); f1 = QVBoxLayout(g1); f1.addWidget(b_ac); f1.addWidget(b_ornek); f1.addWidget(self.l_bilgi)
        self.k_dc = QCheckBox("Ortalamayı (DC) çıkar"); self.k_dc.setChecked(True)
        self.k_hiz = QCheckBox("İvmeyi hıza çevir (integral)")
        f1.addWidget(self.k_dc); f1.addWidget(self.k_hiz)

        g2 = QGroupBox("Spektrum"); f2 = QFormLayout(g2)
        self.c_pencere = QComboBox(); self.c_pencere.addItems(analiz.PENCERELER)
        self.s_fmax = spin(0, 0, 1e6, 100, 0, " Hz"); self.s_fmax.setSpecialValueText("Tümü")
        self.k_log = QCheckBox("Logaritmik genlik")
        self.s_nperseg = QSpinBox(); self.s_nperseg.setRange(32, 65536); self.s_nperseg.setValue(256); self.s_nperseg.setSingleStep(64)
        f2.addRow("Pencere:", self.c_pencere); f2.addRow("En çok frekans:", self.s_fmax); f2.addRow(self.k_log)
        f2.addRow("Spektrogram pencere:", self.s_nperseg)

        g3 = QGroupBox("Zarf analizi (bant geçiren)"); f3 = QFormLayout(g3)
        self.s_f1 = spin(2500, 1, 1e6, 100, 0, " Hz"); self.s_f2 = spin(4500, 2, 1e6, 100, 0, " Hz")
        b_oto = QPushButton("Otomatik bant seç"); b_oto.clicked.connect(self.otomatik_bant)
        f3.addRow("Alt sınır:", self.s_f1); f3.addRow("Üst sınır:", self.s_f2); f3.addRow(b_oto)

        g4 = QGroupBox("Rulman kusur frekansları"); f4 = QFormLayout(g4)
        self.s_n = QSpinBox(); self.s_n.setRange(3, 40); self.s_n.setValue(9)
        self.s_d = spin(7.94, 0.1, 500, 0.1, 3, " mm"); self.s_D = spin(39.04, 1, 2000, 0.1, 3, " mm")
        self.s_aci = spin(0, 0, 60, 1, 1, "°"); self.s_rpm = spin(1500, 1, 100000, 10, 1, " dev/dk")
        self.k_isaret = QCheckBox("Grafiklerde göster (1×, 2×, 3×)"); self.k_isaret.setChecked(True)
        self.tablo_kusur = QTableWidget(4, 2); self.tablo_kusur.setHorizontalHeaderLabels(["Kusur", "Hz"])
        self.tablo_kusur.verticalHeader().setVisible(False); self.tablo_kusur.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo_kusur.setFixedHeight(150); self.tablo_kusur.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for lbl, wd in (("Bilye sayısı:", self.s_n), ("Bilye çapı d:", self.s_d), ("Taksim çapı D:", self.s_D),
                        ("Temas açısı:", self.s_aci), ("Devir:", self.s_rpm)):
            f4.addRow(lbl, wd)
        f4.addRow(self.k_isaret); f4.addRow(self.tablo_kusur)

        b_uygula = QPushButton("Analizi güncelle"); b_uygula.setObjectName("birincil"); b_uygula.clicked.connect(self.analiz_et)
        for g in (g1, g2, g3, g4):
            l.addWidget(g)
        l.addWidget(b_uygula); l.addStretch()
        for wd in (self.c_pencere, self.k_dc, self.k_hiz, self.k_log, self.k_isaret):
            (wd.currentIndexChanged if isinstance(wd, QComboBox) else wd.toggled).connect(lambda *_: self.analiz_et())
        for wd in (self.s_n, self.s_d, self.s_D, self.s_aci, self.s_rpm):
            wd.valueChanged.connect(lambda *_: self.kusur_tablosu())
        self.kusur_tablosu()
        return w

    # ------------------------------------------------------------------ veri
    def sinyal_yukle(self, x, fs, ad):
        self.x, self.fs, self.ad = np.asarray(x, float), float(fs), ad
        self.l_bilgi.setText(f"{ad}\n{len(x)} örnek · fs = {fs:g} Hz · süre = {len(x) / fs:.3f} s · çözünürlük = {fs / len(x):.3f} Hz")
        self.s_f2.setValue(min(self.s_f2.value(), fs / 2 * 0.95))
        self.analiz_et()

    def dosya_ac(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Sinyal aç", "", "Sinyal (*.csv *.txt *.wav);;Tümü (*.*)")
        if not yol:
            return
        fs = None
        try:
            try:
                x, fs_, ad = dosya.oku(yol)
            except ValueError as e:
                if "örnekleme frekansı" not in str(e):
                    raise
                v, ok = QInputDialog.getDouble(self, "Örnekleme frekansı", "Dosyada zaman sütunu yok. Örnekleme frekansı (Hz):", 10000, 1, 1e7, 1)
                if not ok:
                    return
                x, fs_, ad = dosya.oku(yol, v)
        except Exception as e:
            return QMessageBox.warning(self, "Açılamadı", str(e))
        self.sinyal_yukle(x, fs_, f"{os.path.basename(yol)} — {ad}")

    def sentetik_yukle(self):
        rpm = self.s_rpm.value(); fr = rpm / 60
        r = analiz.Rulman(self.s_n.value(), self.s_d.value(), self.s_D.value(), self.s_aci.value())
        kusur = analiz.rulman_frekanslari(r, fr)["BPFO"]
        t, x = analiz.sentetik_rulman(20000.0, 2.0, fr, kusur)
        self.sinyal_yukle(x, 20000.0, f"Sentetik: dış bilezik arızası ({kusur:.1f} Hz)")

    def otomatik_bant(self):
        if self.x is None:
            return
        f1, f2, k = analiz.en_iyi_bant(self.x, self.fs, 8)
        self.s_f1.setValue(f1); self.s_f2.setValue(f2)
        self.statusBar().showMessage(f"Önerilen bant: {f1:.0f}–{f2:.0f} Hz (basıklık {k:.1f})", 8000)
        self.analiz_et()

    def kusur_tablosu(self):
        r = analiz.Rulman(self.s_n.value(), self.s_d.value(), self.s_D.value(), self.s_aci.value())
        self.kusurlar = analiz.rulman_frekanslari(r, self.s_rpm.value() / 60)
        for i, (ad, v) in enumerate(self.kusurlar.items()):
            self.tablo_kusur.setItem(i, 0, QTableWidgetItem(ad)); self.tablo_kusur.setItem(i, 1, QTableWidgetItem(f"{v:.2f}"))
            self.tablo_kusur.item(i, 0).setForeground(pg.mkColor(KUSUR_RENK[ad]))
        if self.x is not None:
            self.isaretleri_ciz()

    # ----------------------------------------------------------------- analiz
    def analiz_et(self):
        if self.x is None:
            return
        x, fs = self.x, self.fs
        if self.k_hiz.isChecked():
            x = analiz.integral(x, fs)
        self.p_zaman.clear()
        t = np.arange(len(x)) / fs
        self.p_zaman.plot(t, x, pen=pg.mkPen("#6d28d9", width=1))
        self.p_zaman.setLabel("left", "Hız" if self.k_hiz.isChecked() else "Genlik")

        f, g = analiz.spektrum(x, fs, self.c_pencere.currentText(), self.k_dc.isChecked())
        self.son_spektrum = (f, g)
        self.p_spek.clear(); self.p_spek.plot(f, g, pen=pg.mkPen("#6d28d9", width=1.2))
        self.p_spek.setLogMode(False, self.k_log.isChecked())
        self.p_spek.setXRange(0, self.s_fmax.value() or fs / 2, padding=0)
        self.tablo_tepe.setRowCount(0)
        for fr, ge in analiz.tepeler(f, g, 8):
            i = int(np.argmin(abs(f - fr))); fr2, ge2 = analiz.tepe_enterpole(f, g, i)
            r = self.tablo_tepe.rowCount(); self.tablo_tepe.insertRow(r)
            self.tablo_tepe.setItem(r, 0, QTableWidgetItem(f"{fr2:.2f}")); self.tablo_tepe.setItem(r, 1, QTableWidgetItem(f"{ge2:.4g}"))

        fs_, ts, S = analiz.spektrogram(x, fs, self.s_nperseg.value())
        self.img.setImage(S.T, autoLevels=True)
        self.img.setRect(ts[0], fs_[0], ts[-1] - ts[0] + (ts[1] - ts[0] if len(ts) > 1 else 1), fs_[-1])
        self.img.setColorMap(pg.colormap.get("viridis"))
        self.p_sg.setLimits(xMin=0, yMin=0)

        self.p_zarf.clear()
        try:
            fz, gz, _ = analiz.zarf_spektrumu(x, fs, self.s_f1.value(), self.s_f2.value(), self.c_pencere.currentText())
            kes = fz < (self.s_fmax.value() or min(fs / 2, 1000))
            self.p_zarf.plot(fz[kes], gz[kes], pen=pg.mkPen("#be123c", width=1.2))
            self.p_zarf.setXRange(0, fz[kes][-1] if kes.any() else 1000, padding=0)
        except ValueError as e:
            self.statusBar().showMessage(str(e), 6000)

        ist = analiz.istatistikler(x)
        adlar = {"ortalama": "Ortalama", "rms": "RMS", "tepe": "Tepe", "tepe_tepe": "Tepe-tepe",
                 "tepe_faktoru": "Tepe faktörü (crest)", "basiklik": "Basıklık (kurtosis; normal=3)", "carpiklik": "Çarpıklık"}
        self.tablo_ist.setRowCount(len(adlar))
        for i, (k, ad) in enumerate(adlar.items()):
            self.tablo_ist.setItem(i, 0, QTableWidgetItem(ad)); self.tablo_ist.setItem(i, 1, QTableWidgetItem(f"{ist[k]:.5g}"))
        self.tablo_ist.resizeColumnToContents(0)
        self.isaretleri_ciz()
        self.l_durum.setText(f"{self.ad} · RMS = {ist['rms']:.4g} · basıklık = {ist['basiklik']:.2f}")

    def isaretleri_ciz(self):
        for p, c in self.cizgiler:
            p.removeItem(c)
        self.cizgiler = []
        if not self.k_isaret.isChecked() or self.x is None:
            return
        ust = self.fs / 2
        for p in (self.p_spek, self.p_zarf):
            for ad, fk in self.kusurlar.items():
                for h in (1, 2, 3):
                    if fk * h < ust:
                        c = pg.InfiniteLine(pos=fk * h, angle=90, pen=pg.mkPen(KUSUR_RENK[ad], width=1, style=Qt.DashLine),
                                            label=f"{ad}" if h == 1 else f"{h}×", labelOpts=dict(position=0.92, color=KUSUR_RENK[ad]))
                        p.addItem(c, ignoreBounds=True); self.cizgiler.append((p, c))

    # ------------------------------------------------------------ dışa aktarma
    def spektrum_kaydet(self):
        if self.son_spektrum is None:
            return QMessageBox.information(self, "Veri yok", "Önce bir sinyal yükleyin.")
        yol, _ = QFileDialog.getSaveFileName(self, "Spektrum", "spektrum.csv", "CSV (*.csv)")
        if yol:
            with open(yol, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";"); w.writerow(["frekans_hz", "genlik"])
                w.writerows((f"{a:.4f}", f"{b:.6g}") for a, b in zip(*self.son_spektrum))

    def png_kaydet(self):
        w = self.sekmeler.currentWidget()
        yol, _ = QFileDialog.getSaveFileName(self, "PNG kaydet", "grafik.png", "PNG (*.png)")
        if yol:
            w.grab().save(yol)
