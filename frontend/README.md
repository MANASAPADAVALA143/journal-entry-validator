# FinReport AI Frontend

React TypeScript frontend for the Journal Entry Validator.

## 🚀 Quick Start

### 1. Install Dependencies

```bash
npm install
```

### 2. Start Development Server

```bash
npm run dev
```

The app will open at `http://localhost:5173`

### 3. Make Sure Backend is Running

The frontend expects the backend to be running on `http://localhost:8000`

Start the backend:
```bash
cd ../backend
python -m uvicorn app.main:app --reload --port 8000
```

## 📁 Project Structure

```
frontend/
├── src/
│   ├── components/
│   │   └── JournalEntryValidator.tsx  # Main component
│   ├── App.tsx                         # Root component
│   ├── main.tsx                        # Entry point
│   └── index.css                       # Global styles (Tailwind)
├── package.json
└── vite.config.ts                      # Vite configuration with API proxy
```

## 🎨 Features

- **File Upload**: Drag & drop or click to upload CSV/Excel files
- **Configurable Parameters**: Adjust Z-score threshold, materiality amount, and percentage
- **6 Analysis Tabs**:
  1. **Summary**: Overview of analysis results
  2. **Anomalies**: Detailed table of detected anomalies
  3. **Z-Score Analysis**: Statistical analysis and outlier detection
  4. **ML Models**: Performance comparison of ML models
  5. **Risk Dashboard**: Visual risk summary with charts
- **Export**: Download anomalies as CSV
- **Real-time Analysis**: Live progress and results

## 🔧 Configuration

The API base URL is configured in `src/components/JournalEntryValidator.tsx`:

```typescript
const API_BASE_URL = 'http://localhost:8000';
```

For production, update this to your backend URL.

## 📦 Dependencies

- **React 19** - UI framework
- **TypeScript** - Type safety
- **Vite** - Build tool and dev server
- **Tailwind CSS** - Styling
- **Lucide React** - Icons
- **Recharts** - Charts and visualizations
- **Radix UI** - Accessible UI components

## 🏗️ Build for Production

```bash
npm run build
```

The built files will be in the `dist/` directory.

## 🐛 Troubleshooting

### CORS Errors

If you see CORS errors, make sure:
1. Backend CORS is configured to allow your frontend origin
2. Backend is running on the expected port (8000)

### API Connection Issues

Check that:
1. Backend server is running: `curl http://localhost:8000/health`
2. API_BASE_URL in the component matches your backend URL

### Build Errors

Clear node_modules and reinstall:
```bash
rm -rf node_modules package-lock.json
npm install
```
