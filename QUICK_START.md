# 🚀 QUICK START - Get It Working NOW

## ✅ **SIMPLE 2-STEP SOLUTION**

### **Step 1: Start Backend (Open a NEW Terminal Window)**

1. Open **Command Prompt** or **PowerShell**
2. Navigate to your project:
   ```
   cd "C:\Users\HCSUSER\Journal entry validator"
   ```
3. Run:
   ```
   START_BACKEND.bat
   ```
4. **WAIT** until you see:
   ```
   ✅ Server ready!
   INFO:     Uvicorn running on http://0.0.0.0:8000
   ```
5. **KEEP THIS WINDOW OPEN** - Don't close it!

---

### **Step 2: Start Frontend (Open ANOTHER NEW Terminal Window)**

1. Open **ANOTHER** Command Prompt or PowerShell window
2. Navigate to your project:
   ```
   cd "C:\Users\HCSUSER\Journal entry validator"
   ```
3. Run:
   ```
   START_FRONTEND.bat
   ```
4. **WAIT** until you see:
   ```
   VITE v5.x.x  ready in xxx ms
   ➜  Local:   http://localhost:5173/
   ```
5. **KEEP THIS WINDOW OPEN** too!

---

## 🌐 **Access the Application**

Once both are running:
- **Frontend**: Open browser to `http://localhost:5173`
- **Backend**: API at `http://localhost:8000`

---

## ❌ **If It's Still Not Working**

### **Check 1: Is Python installed?**
```bash
python --version
```
Should show Python 3.x

### **Check 2: Are dependencies installed?**
```bash
cd backend
pip install -r requirements.txt
```

### **Check 3: Is Node.js installed?**
```bash
node --version
npm --version
```

### **Check 4: Are frontend dependencies installed?**
```bash
cd frontend
npm install
```

---

## 🔧 **Manual Start (If Batch Files Don't Work)**

### **Backend:**
```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

### **Frontend:**
```bash
cd frontend
npm run dev
```

---

## ⚠️ **Common Issues**

1. **Port 8000 already in use?**
   - Close other applications using port 8000
   - Or change port in START_BACKEND.bat: `--port 8001`

2. **Port 5173 already in use?**
   - Close other applications using port 5173
   - Vite will auto-use next available port

3. **"Module not found" errors?**
   - Run: `pip install -r backend/requirements.txt`
   - Run: `npm install` in frontend folder

4. **Backend starts but frontend can't connect?**
   - Make sure backend shows: `Uvicorn running on http://0.0.0.0:8000`
   - Check firewall isn't blocking ports

---

## ✅ **Success Indicators**

**Backend is working if you see:**
```
✅ SMOKE TEST PASSED: X anomalies detected
✅ Server ready!
INFO:     Uvicorn running on http://0.0.0.0:8000
```

**Frontend is working if you see:**
```
VITE v5.x.x  ready in xxx ms
➜  Local:   http://localhost:5173/
```

**Then open:** `http://localhost:5173` in your browser!

---

## 🛑 **To Stop Servers**

Press `Ctrl+C` in each terminal window, then close the windows.

---

**If you're still having issues after following these steps, let me know what error messages you see!**
