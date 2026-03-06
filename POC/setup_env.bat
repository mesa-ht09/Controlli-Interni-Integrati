@echo off
echo Creating virtual environment...
python -m venv .venv

echo Activating virtual environment...
call .venv\Scripts\activate.bat

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing dependencies...
pip install streamlit bcrypt pandas plotly anthropic python-dotenv docling

echo.
echo Done! Virtual environment is ready.
echo To activate it next time, run: .venv\Scripts\activate.bat
echo To start the app, run: streamlit run streamlit_app.py
pause
