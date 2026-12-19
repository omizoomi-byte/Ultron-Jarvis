(
echo # Ultron-Jarvis
echo Lightweight Windows AI voice assistant with a floating orb, wake-word detection, screen reading, and voice typing.
echo.
echo ## Setup for Windows
echo 1. Install Python 3.11 or 3.12 ^(check **Add python.exe to PATH**^).
echo 2. Get a free API key at https://openrouter.ai
echo 3. Download this repo ^(**Code -^> Download ZIP**^) and extract it to `C:\MyUltron`.
echo 4. Open Command Prompt in that folder and run:
echo ```cmd
echo python -m venv venv
echo venv\Scripts\activate
echo pip install -r requirements.txt
echo python -c "import openwakeword.utils; openwakeword.utils.download_models(['hey_jarvis'])"
echo setx OPENROUTER_API_KEY "your_openrouter_key_here"
echo ```
echo 5. Restart Command Prompt, activate `venv`, and run `python ultron.py`.
echo.
echo ## Controls
echo - **Say "Hey Jarvis"** or **left-click the orb** to talk.
echo - **Double-tap Esc** to hide or bring back the orb.
echo - **Drag** to move the orb, or **right-click** to close it.
) > README.md
