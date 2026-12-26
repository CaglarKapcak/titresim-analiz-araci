import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np, pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QFileDialog, QMessageBox
from titreslab.arayuz import AnaPencere, uygulama_olustur
from titreslab import dosya


@pytest.fixture
def pencere():
    app = uygulama_olustur(); p = AnaPencere(); p.show()
    yield p
    p.close(); app.processEvents()


def test_sentetik_ve_zarf_tepesi(pencere):
    pencere.sentetik_yukle()
    assert pencere.tablo_tepe.rowCount() > 0 and pencere.tablo_ist.rowCount() == 7
    # kusur frekansı (BPFO = 3.585 × 25 Hz ≈ 89.6) zarf grafiğinde var mı
    veri = pencere.p_zarf.listDataItems()[0].getData()
    f, g = veri
    i = np.argmax(g[(f > 20) & (f < 300)]); assert abs(f[(f > 20) & (f < 300)][i] - pencere.kusurlar["BPFO"]) < 2
    if os.environ.get("TITRES_EKRAN"):
        d = os.environ["TITRES_EKRAN"]; os.makedirs(d, exist_ok=True)
        for k, ad in enumerate(["zaman", "spektrum", "spektrogram", "zarf", "istatistik"]):
            pencere.sekmeler.setCurrentIndex(k); pencere.grab().save(f"{d}/{ad}.png")


def test_ayar_degisince_guncellenir_ve_hata_yok(pencere):
    pencere.sentetik_yukle()
    pencere.k_hiz.setChecked(True); pencere.k_log.setChecked(True); pencere.c_pencere.setCurrentText("Düz tepe")
    pencere.s_f1.setValue(5000); pencere.s_f2.setValue(3000)                # geçersiz bant → çökmeden uyarı
    pencere.analiz_et()
    pencere.s_f1.setValue(2000); pencere.s_f2.setValue(4000); pencere.otomatik_bant()


def test_dosya_acma(pencere, tmp_path, monkeypatch):
    y = str(tmp_path / "s.csv"); dosya.yaz_csv(y, np.sin(np.arange(4000) * 0.3), 4000.0)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (y, ""))
    pencere.dosya_ac()
    assert pencere.fs == pytest.approx(4000.0) and len(pencere.x) == 4000
    z = str(tmp_path / "o.csv"); monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (z, ""))
    pencere.spektrum_kaydet(); assert os.path.getsize(z) > 100
    uyar = []; monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: uyar.append(1))
    bos = tmp_path / "bos.csv"; bos.write_text("a;b\nx;y\n")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(bos), ""))
    pencere.dosya_ac(); assert uyar
