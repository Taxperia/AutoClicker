REM imagelogo.ico hazırsa:
pyinstaller --clean --noconsole --name TaxClicker --icon imagelogo.ico ^
  --add-data "assets;assets" --add-data "ui;ui" --add-data "resources;resources" --add-data "imagelogo.ico;." main.py
pause
