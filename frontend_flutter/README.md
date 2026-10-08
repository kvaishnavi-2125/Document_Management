# DocVault Flutter Frontend

This is the desktop-first Flutter UI for DocVault. It is designed to replace the temporary browser/Tkinter UI and later evolve into Android/iOS apps.

## Run

From the main project folder, start the backend first:

```powershell
cd "D:\Vaishnavi\Patented Project\dms"
.\.venv\Scripts\activate
python main.py
```

Then in another PowerShell:

```powershell
cd "D:\Vaishnavi\Patented Project\dms\frontend_flutter"
flutter pub get
flutter run -d windows
```

If this folder does not yet have generated platform folders, run once:

```powershell
flutter create --platforms=windows,android,ios .
```

The app connects to:

```text
http://127.0.0.1:8000
```

Default token:

```text
change-me-local-token
```
