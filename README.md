# PhishTrainer

**Personalized Phishing Simulation and Security Awareness Training Platform**  
*MCA Final-Year Capstone Project*

## Technology Stack
- **Backend:** Python Flask
- **Database:** MySQL (InnoDB, 12 core tables)
- **Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript

## Windows Setup & Execution
1. Open Command Prompt / PowerShell in this directory.
2. Activate your virtual environment:
   ```bat
   ..\.venv\Scripts\activate
   ```
3. Ensure dependencies are installed:
   ```bat
   pip install -r requirements.txt
   ```
4. Verify environment configuration in `.env` (database credentials & SMTP settings).
5. Run the application:
   ```bat
   python run.py
   ```
6. Access endpoints:
   - Platform Home: `http://127.0.0.1:5000/`
   - Application Health: `http://127.0.0.1:5000/health`
   - Database Health: `http://127.0.0.1:5000/health/database`

## Administrator Management
To create or promote an administrator without exposing credentials:
```bat
python create_admin.py
```
Or with CLI arguments:
```bat
python create_admin.py --name "System Admin" --email "admin@phishtrainer.local" --password "YourStrongPassword"
```

