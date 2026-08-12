cd frontend
npm install
npm run dev
http://localhost:3000


deactivate
Remove-Item venv -Recurse -Force

py -3.11 -m venv venv
venv\Scripts\activate

python --version

pip install --upgrade pip
pip install -r requirements.txt

uvicorn main:app --reload --port 8000


http://localhost:8000/docs