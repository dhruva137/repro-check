# repro-check Web UI - Complete Feature Guide

## 🌐 Access Your Web Interface

**URL:** http://localhost:8080

**Status:** ✅ Running in background

---

## ✨ Features

### 1. **Quick Audit** Tab
- Enter a GitHub repository URL
- Automatically scans and audits the repository
- Shows real-time progress
- Displays full analysis results
- Runs with currently selected model

**Example URLs:**
- `https://github.com/karpathy/nanoGPT`
- `https://github.com/pytorch/pytorch`
- `https://github.com/openai/whisper`

### 2. **Models & Settings** Tab
- 📦 **View all available models**
- 🔄 **Switch models with one click**
- ⚡ **See model details:**
  - Speed (fast/medium/slow)
  - Memory requirements
  - Quality levels
- 🎯 **Quick access model switcher**

**Available Models:**
- `orca-mini` - 2GB, Fast ⚡
- `neural-chat` - 4GB, Balanced ⚡⚡
- `mistral` - 7GB, High quality ⚡⚡⚡
- `llama2` - 7GB, Best quality ⚡⚡⚡

### 3. **Help** Tab
- Complete usage guide
- Tips for optimization
- Cost breakdown
- Troubleshooting

---

## 🎮 Interactive Features

### Model Switching (NEW!)
```
Before (CLI only):
$ repro-check audit <url>  # Uses default model only

Now (Web UI):
1. Go to "Models & Settings"
2. Click "Use" next to any model
3. Instantly switches
4. All future audits use new model
```

### Real-Time Progress
- Live progress bar
- Status messages
- Current model display
- System health indicator

### Beautiful Dashboard
- Modern UI with gradients
- Responsive design (mobile-friendly)
- Dark/light mode support
- Animated transitions

---

## 📊 Results Dashboard

After running an audit, you'll see:

```
Analysis Results
┌──────────────────────────┐
│ Metric        │ Value    │
├──────────────────────────┤
│ Repository    │ nanoGPT  │
│ Score         │ B ✓      │
│ README        │ Yes ✓    │
│ Requirements  │ No ✗     │
│ Install Instr │ Yes ✓    │
│ Pinned Deps   │ Yes ✓    │
└──────────────────────────┘
```

---

## 🔧 API Endpoints (For Developers)

The web server exposes REST APIs:

### Get Available Models
```bash
GET http://localhost:8080/api/models
```

Response:
```json
{
  "provider": "ollama",
  "current_model": "orca-mini",
  "available_models": ["orca-mini", "neural-chat", "mistral", "llama2"]
}
```

### Switch Model
```bash
POST http://localhost:8080/api/models/switch?model_name=mistral
```

### Start Audit
```bash
POST http://localhost:8080/api/audit/start?repo_url=https://github.com/...
```

Response:
```json
{
  "audit_id": "a1b2c3d4",
  "status": "queued"
}
```

### Get Audit Status
```bash
GET http://localhost:8080/api/audit/a1b2c3d4
```

Response:
```json
{
  "audit_id": "a1b2c3d4",
  "status": "completed",
  "progress": 100,
  "result": { ... }
}
```

### Health Check
```bash
GET http://localhost:8080/api/health
```

Response:
```json
{
  "status": "healthy",
  "ollama": "connected",
  "current_model": "orca-mini"
}
```

---

## 🚀 How to Use

### Step 1: Make sure Ollama is running
```bash
ollama serve
```

### Step 2: List available models
```bash
ollama list
```

### Step 3: Start the web UI
```bash
repro-check web
# or with custom port:
repro-check web --port 9000
```

### Step 4: Open browser
```
http://localhost:8080
```

### Step 5: Use the interface!
1. Select a model (Models & Settings tab)
2. Enter a repo URL (Quick Audit tab)
3. Click "Start Audit"
4. Watch progress in real-time
5. Review results

---

## 💡 Usage Tips

### For Speed (Use orca-mini)
```bash
# Just reload the page, orca-mini is default
# Average audit time: 10-30 seconds
```

### For Quality (Use llama2)
```bash
# Go to Models menu
# Click "Use" next to llama2
# Average audit time: 1-2 minutes
```

### For Balanced (Use mistral)
```bash
# Go to Models menu
# Click "Use" next to mistral
# Average audit time: 30-60 seconds
```

---

## 🔌 Integration Examples

### Monitor Audits via API (Python)
```python
import httpx
import time

client = httpx.Client(base_url="http://localhost:8080/api")

# Start audit
response = client.post("/audit/start", 
    params={"repo_url": "https://github.com/pytorch/pytorch"})
audit_id = response.json()["audit_id"]

# Poll status
while True:
    status = client.get(f"/audit/{audit_id}").json()
    print(f"Progress: {status['progress']}%")
    
    if status["status"] == "completed":
        print("Results:", status["result"])
        break
    
    time.sleep(2)
```

### Get Model List (JavaScript)
```javascript
fetch('http://localhost:8080/api/models')
  .then(r => r.json())
  .then(data => {
    console.log('Available models:', data.available_models);
    console.log('Current model:', data.current_model);
  });
```

---

## 📱 Supported Browsers

- ✅ Chrome/Chromium (recommended)
- ✅ Firefox
- ✅ Safari
- ✅ Edge
- ✅ Mobile browsers (responsive design)

---

## 🛠️ Command Reference

### Start Web Server
```bash
repro-check web                    # Port 8080 (default)
repro-check web --port 9000        # Custom port
repro-check web --host 0.0.0.0     # Accessible from network
```

### View Web Server Logs
```bash
# Terminal output shows:
# - Request logs
# - Status updates
# - Error messages
# - Model switching events
```

### Stop Web Server
```bash
# In the terminal: Ctrl+C
# Or close the terminal window
```

---

## 🎯 Model Switching Workflow

### Before (CLI Only)
```bash
# Model hardcoded in config
repro-check audit repo1  # Uses orca-mini
repro-check audit repo2  # Uses orca-mini
# Want to switch? Edit .env manually
```

### Now (Web UI)
```bash
# Switch on the fly
1. Click "Models & Settings"
2. Pick any installed model
3. Instant switch ✨
4. All audits use new model
5. Switch back anytime
```

---

## 💰 Cost Analysis

| Feature | Cost |
|---------|------|
| Web UI | FREE ✅ |
| All models | FREE ✅ |
| Per audit | $0.00 ✅ |
| Per month | $0.00 ✅ |

**Compare to Claude API:** $0.05-0.20 per audit = $50-200/month  
**Your cost with Ollama:** $0.00 = $0 savings! 🎉

---

## 📝 Configuration

### Update Model Default
Edit `.env`:
```env
OLLAMA_MODEL=mistral  # Change default
```

### Change Server Port
```bash
repro-check web --port 3000
```

### Expose to Network
```bash
repro-check web --host 0.0.0.0 --port 8080
# Now accessible from: http://<your-ip>:8080
```

---

## 🐛 Troubleshooting

### "Cannot reach Ollama"
```bash
# Start Ollama
ollama serve
```

### "No models available"  
```bash
# Download a model
ollama pull orca-mini
```

### Port already in use
```bash
# Use different port
repro-check web --port 8081
```

### Page won't load
```bash
# Check API health
curl http://localhost:8080/api/health

# Check browser console (F12)
# Look for error messages
```

---

## 🔄 Feature Roadmap

**Already Implemented:**
- ✅ Real-time audit execution
- ✅ Model switching
- ✅ Beautiful UI
- ✅ REST API
- ✅ Progress tracking

**Coming Soon:**
- 📋 Audit history
- 💾 Save/export results
- 📊 Comparison charts
- 🔔 Notifications
- 📧 Email reports

---

## 📞 Support

### Getting Help
1. Check "Help" tab in web UI
2. Review this guide
3. Check logs in terminal
4. Test with `curl`:
   ```bash
   curl http://localhost:8080/api/health
   ```

### Report Issues
Document:
- What you were doing
- What error you got
- Terminal output
- Browser console errors (F12)

---

**Status: ✅ Web UI Running on http://localhost:8080**

**Next Steps:**
1. Open http://localhost:8080 in your browser
2. Go to "Models & Settings" tab
3. Try switching models!
4. Run an audit on any GitHub repo

Enjoy! 🚀
