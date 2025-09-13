# Macro + AutoClicker (Windows, Python)

Bu uygulama iki ana işlevi bir araya getirir:
- Auto Clicker: Sınırsız veya belirli CPS (clicks per second) ile otomatik tıklama, istediğiniz klavye/fare tuşuna global kısayol atama (fare ileri/geri dahil), "Toggle" veya "Hold" modu.
- Macro Recorder: Klavye ve fare hareketlerini global olarak kaydeder, overlay (sol üstte) ile durum ve log gösterir, kaydı (zamanlamalarıyla) çoklu tekrar sayısı kadar oynatır, başlat/duraklat/bitir/oynat için global kısayollar.

> Uyarı: Anti-cheat korumalı oyunlar, hile önleme ve kullanım şartları gereği bu tür otomasyonlara izin vermeyebilir. Bu yazılımı yalnızca izin verilen senaryolarda, yasal çerçevede ve hedef uygulamaların kullanım koşullarına uygun olarak kullanın. Gerekirse uygulamayı yönetici olarak çalıştırın.

## Kurulum
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Başlıca Özellikler
- Auto Clicker:
  - Sınırsız CPS veya belirli CPS limiti
  - Tuş atama: klavye veya fare (x1/x2 dahil)
  - Mod: Toggle (bas-aç/bas-kapat) veya Hold (basılı tutarken aktif)
  - Buton seçimi: sol/sağ/orta
- Macro Recorder:
  - Global klavye/fare kaydı (move, click, scroll, key press/release)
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