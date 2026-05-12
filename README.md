# TaxClicker

Windows için Python ve PySide6 ile geliştirilmiş makro kaydedici ve otomatik tıklayıcı.

Bu uygulama iki ana işlevi bir araya getirir:
- Auto Clicker: Sınırsız veya belirli CPS (clicks per second) ile otomatik tıklama, istediğiniz klavye/fare tuşuna global kısayol atama (fare ileri/geri dahil), "Toggle" veya "Hold" modu.
- Macro Recorder: Klavye ve isteğe bağlı fare hareketlerini global olarak kaydeder, overlay (sol üstte) ile durum ve log gösterir, kaydı (zamanlamalarıyla) çoklu tekrar sayısı kadar oynatır, başlat/duraklat/bitir/oynat için global kısayollar.

> Uyarı: Anti-cheat korumalı oyunlar, hile önleme ve kullanım şartları gereği bu tür otomasyonlara izin vermeyebilir. Bu yazılımı yalnızca izin verilen senaryolarda, yasal çerçevede ve hedef uygulamaların kullanım koşullarına uygun olarak kullanın. Gerekirse uygulamayı yönetici olarak çalıştırın.

## Kurulum
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## GitHub Hazirligi
- Repo ve uygulama metadata bilgileri [`core/app_meta.py`](./core/app_meta.py) dosyasinda tutulur.
- Uygulama ici updater, GitHub `Releases` uzerinden son surumu kontrol eder.
- GitHub Actions release workflow'u [` .github/workflows/release.yml`](./.github/workflows/release.yml) dosyasindadir.
- `v1.0.0` gibi bir tag push ettiginizde workflow Windows portable paketi olusturup release'e `TaxClicker-windows-portable.zip` olarak ekler.

## GitHub Uzerinden Guncelleme Sistemi
- Uygulama acilista istege bagli olarak GitHub Releases kontrolu yapar.
- Manuel kontrol icin ayarlar ekranindaki `Guncellemeleri Kontrol Et` butonunu veya `Ctrl+U` kisayolunu kullanabilirsiniz.
- Portable release paketi indirildiginde uygulama kendi klasorunu yeni surumle degistirir ve yeniden baslatir.
- Guncelleme sisteminin dogru calismasi icin release asset adinin `TaxClicker-windows-portable.zip` olmasi tavsiye edilir.

## Başlıca Özellikler
- Auto Clicker:
  - Sınırsız CPS veya belirli CPS limiti
  - Tuş atama: klavye veya fare (x1/x2 dahil)
  - Mod: Toggle (bas-aç/bas-kapat) veya Hold (basılı tutarken aktif)
  - Buton seçimi: sol/sağ/orta
- Macro Recorder:
  - Global klavye/fare kaydı (move, click, scroll, key press/release)
  - "Fareyi kaydetme" seçeneği ile sadece klavye olaylarını kaydetme ve oynatma
  - Overlay: sol üstte, her uygulamanın üzerinde bir mini kontrol paneli ve log penceresi
  - Kısayollar: başlat/duraklat/bitir/oynat ve “Panic/Stop All”
  - Tekrar sayısı: N kez ardışık oynatma
- Ayarlar:
  - AC/Recorder ayar sekmeleri
  - 4 tema (QSS): Light, Dark, Nord, Purple
  - 8 dil: English, Türkçe, Español, Deutsch, Français, Русский, 中文, العربية
- Kalıcılık: %APPDATA%/MacroAutoClicker/settings.json

## İpuçları
- Unlimited CPS performans açısından agresiftir. "Panic/Stop All" kısayolunu mutlaka atayın.
- Overlay üzerindeki tıklamalar, kayda girmesin diye kayıt başlatıldığında overlay dikdörtgeni “ignore region” olarak işaretlenir.
- Tam ekran oyunlarda overlay her zaman üstte olmayabilir.

## Bilinen Sınırlamalar
- Bazı anti-cheat korumalı oyunlarda çalışmayabilir veya yasa dışı kabul edilebilir.
- Python ve `pynput` ile simüle edilen olaylar, bazı uygulamalarca filtrelenebilir.
