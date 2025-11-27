import { useState } from 'react';
import { Upload, FileText, AlertCircle, CheckCircle, Loader2, Download, BarChart3, TrendingUp, Shield } from 'lucide-react';
import * as Tabs from '@radix-ui/react-tabs';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';

interface AnalysisResponse {
  summary: {
    rows: number;
    initial_rows?: number;
    anomalies: number;
    anomaly_rate_pct: number;
    notes: string;
    filtering?: {
      initial_rows: number;
      final_rows: number;
      dropped_missing_data: number;
      dropped_zero_amounts: number;
      retention_rate_pct: number;
    };
  };
  anomalies_preview: Array<{
    document: string;
    amount: number;
    account: string;
    date: string;
    anomaly_score: number;
    anomaly_reason: string;
  }>;
  zscore: {
    mean: number;
    std: number;
    skewness: number;
    kurtosis: number;
    extreme_outliers_z_3: number;
    moderate_outliers_z_2: number;
  };
  correlation: {
    available: boolean;
    matrix: number[][];
  };
  models: {
    isolation_forest: {
      anomalies: number;
      rate_pct: number;
      precision?: number;
      recall?: number;
      f1?: number;
      accuracy?: number;
    };
    local_outlier_factor: {
      anomalies: number;
      rate_pct: number;
    };
    one_class_svm: {
      anomalies: number;
      rate_pct: number;
    };
  };
  risks: {
    items: Array<{
      name: string;
      count: number;
      rate_pct: number;
      severity: string;
      examples: string[];
    }>;
  };
  columns_used: Record<string, string>;
  execution_time_seconds: number;
}

const API_BASE_URL = 'http://localhost:8000';

export default function JournalEntryValidator() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [zThreshold, setZThreshold] = useState(2.0);
  const [materialityAmount, setMaterialityAmount] = useState(100000);
  const [materialityPercent, setMaterialityPercent] = useState(0.05);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setError(null);
    }
  };

  const handleAnalyze = async () => {
    if (!file) {
      setError('Please select a file first');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const params = new URLSearchParams({
        z_threshold: zThreshold.toString(),
        materiality_amount: materialityAmount.toString(),
        materiality_percent: materialityPercent.toString(),
      });

      const response = await fetch(`${API_BASE_URL}/analyze?${params}`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: `Server error: ${response.status} ${response.statusText}` }));
        throw new Error(errorData.detail || 'Analysis failed');
      }

      const data = await response.json();
      setAnalysis(data);
    } catch (err) {
      if (err instanceof TypeError && err.message.includes('fetch')) {
        setError('Cannot connect to backend server. Make sure the backend is running on http://localhost:8000');
      } else {
        setError(err instanceof Error ? err.message : 'An error occurred');
      }
      console.error('Analysis error:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleExport = () => {
    if (!analysis) return;

    const csv = [
      ['Document', 'Amount', 'Account', 'Date', 'Anomaly Score', 'Anomaly Reason'],
      ...analysis.anomalies_preview.map(a => [
        a.document,
        a.amount.toString(),
        a.account,
        a.date,
        a.anomaly_score.toString(),
        a.anomaly_reason,
      ]),
    ].map(row => row.join(',')).join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `anomalies_${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'CRITICAL':
      case 'High':
        return 'bg-red-100 text-red-800 border-red-300';
      case 'Medium':
        return 'bg-yellow-100 text-yellow-800 border-yellow-300';
      case 'Low':
        return 'bg-green-100 text-green-800 border-green-300';
      default:
        return 'bg-gray-100 text-gray-800 border-gray-300';
    }
  };

  const modelData = analysis ? [
    {
      name: 'Isolation Forest',
      anomalies: analysis.models.isolation_forest.anomalies,
      rate: analysis.models.isolation_forest.rate_pct,
    },
    {
      name: 'Local Outlier Factor',
      anomalies: analysis.models.local_outlier_factor.anomalies,
      rate: analysis.models.local_outlier_factor.rate_pct,
    },
    {
      name: 'One-Class SVM',
      anomalies: analysis.models.one_class_svm.anomalies,
      rate: analysis.models.one_class_svm.rate_pct,
    },
  ] : [];

  const riskData = analysis?.risks.items.map(risk => ({
    name: risk.name,
    value: risk.count,
    severity: risk.severity,
  })) || [];

  const COLORS = ['#8884d8', '#82ca9d', '#ffc658', '#ff7300', '#00ff00'];

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">FinReport AI v2.5</h1>
              <p className="text-sm text-gray-600 mt-1">Commercial Journal Entry Validator</p>
            </div>
            {analysis && (
              <div className="flex items-center gap-4">
                <div className="text-right">
                  <div className="text-sm text-gray-600">Execution Time</div>
                  <div className="text-lg font-semibold">{analysis.execution_time_seconds}s</div>
                </div>
                <button
                  onClick={handleExport}
                  className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition"
                >
                  <Download className="w-4 h-4" />
                  Export CSV
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Upload Section */}
        {!analysis && (
          <div className="bg-white rounded-lg shadow-md p-8 mb-8">
            <h2 className="text-2xl font-semibold mb-6">Upload Journal Entries</h2>
            
            <div className="space-y-6">
              {/* File Upload */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Select CSV or Excel File
                </label>
                <div className="flex items-center gap-4">
                  <label className="flex-1 cursor-pointer">
                    <input
                      type="file"
                      accept=".csv,.xlsx,.xls"
                      onChange={handleFileChange}
                      className="hidden"
                    />
                    <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-blue-500 transition">
                      {file ? (
                        <div className="flex items-center justify-center gap-2">
                          <FileText className="w-5 h-5 text-blue-600" />
                          <span className="text-sm font-medium">{file.name}</span>
                        </div>
                      ) : (
                        <div className="flex flex-col items-center gap-2">
                          <Upload className="w-8 h-8 text-gray-400" />
                          <span className="text-sm text-gray-600">Click to upload or drag and drop</span>
                        </div>
                      )}
                    </div>
                  </label>
                </div>
              </div>

              {/* Configuration */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Z-Score Threshold
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    value={zThreshold}
                    onChange={(e) => setZThreshold(parseFloat(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Materiality Amount ($)
                  </label>
                  <input
                    type="number"
                    value={materialityAmount}
                    onChange={(e) => setMaterialityAmount(parseFloat(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Materiality Percent
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={materialityPercent}
                    onChange={(e) => setMaterialityPercent(parseFloat(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
              </div>

              {/* Error Message */}
              {error && (
                <div className="flex items-center gap-2 p-4 bg-red-50 border border-red-200 rounded-lg text-red-800">
                  <AlertCircle className="w-5 h-5" />
                  <span>{error}</span>
                </div>
              )}

              {/* Analyze Button */}
              <button
                onClick={handleAnalyze}
                disabled={!file || loading}
                className="w-full py-3 px-6 bg-blue-600 text-white rounded-lg font-semibold hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition flex items-center justify-center gap-2"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <BarChart3 className="w-5 h-5" />
                    Analyze Journal Entries
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Results Section */}
        {analysis && (
          <Tabs.Root defaultValue="summary" className="space-y-6">
            <Tabs.List className="flex gap-2 border-b border-gray-200">
              <Tabs.Trigger
                value="summary"
                className="px-4 py-2 font-medium text-gray-600 data-[state=active]:text-blue-600 data-[state=active]:border-b-2 data-[state=active]:border-blue-600"
              >
                Summary
              </Tabs.Trigger>
              <Tabs.Trigger
                value="anomalies"
                className="px-4 py-2 font-medium text-gray-600 data-[state=active]:text-blue-600 data-[state=active]:border-b-2 data-[state=active]:border-blue-600"
              >
                Anomalies
              </Tabs.Trigger>
              <Tabs.Trigger
                value="zscore"
                className="px-4 py-2 font-medium text-gray-600 data-[state=active]:text-blue-600 data-[state=active]:border-b-2 data-[state=active]:border-blue-600"
              >
                Z-Score Analysis
              </Tabs.Trigger>
              <Tabs.Trigger
                value="models"
                className="px-4 py-2 font-medium text-gray-600 data-[state=active]:text-blue-600 data-[state=active]:border-b-2 data-[state=active]:border-blue-600"
              >
                ML Models
              </Tabs.Trigger>
              <Tabs.Trigger
                value="risks"
                className="px-4 py-2 font-medium text-gray-600 data-[state=active]:text-blue-600 data-[state=active]:border-b-2 data-[state=active]:border-blue-600"
              >
                Risk Dashboard
              </Tabs.Trigger>
            </Tabs.List>

            {/* Summary Tab */}
            <Tabs.Content value="summary" className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="bg-white rounded-lg shadow p-6">
                  <div className="text-sm text-gray-600 mb-1">Total Rows Analyzed</div>
                  <div className="text-3xl font-bold text-gray-900">{analysis.summary.rows.toLocaleString()}</div>
                  {analysis.summary.initial_rows && analysis.summary.initial_rows !== analysis.summary.rows && (
                    <div className="text-xs text-gray-500 mt-1">
                      of {analysis.summary.initial_rows.toLocaleString()} uploaded
                    </div>
                  )}
                </div>
                <div className="bg-white rounded-lg shadow p-6">
                  <div className="text-sm text-gray-600 mb-1">Anomalies Detected</div>
                  <div className="text-3xl font-bold text-red-600">{analysis.summary.anomalies.toLocaleString()}</div>
                </div>
                <div className="bg-white rounded-lg shadow p-6">
                  <div className="text-sm text-gray-600 mb-1">Anomaly Rate</div>
                  <div className="text-3xl font-bold text-orange-600">{analysis.summary.anomaly_rate_pct}%</div>
                </div>
                <div className="bg-white rounded-lg shadow p-6">
                  <div className="text-sm text-gray-600 mb-1">Execution Time</div>
                  <div className="text-3xl font-bold text-blue-600">{analysis.execution_time_seconds}s</div>
                </div>
              </div>

              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <CheckCircle className="w-5 h-5 text-green-600" />
                  Analysis Complete
                </h3>
                <p className="text-gray-700">{analysis.summary.notes}</p>
              </div>

              {analysis.summary.filtering && analysis.summary.filtering.initial_rows > analysis.summary.filtering.final_rows && (
                <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-6">
                  <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                    <AlertCircle className="w-5 h-5 text-yellow-600" />
                    Data Filtering Information
                  </h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-gray-700">Rows uploaded:</span>
                      <span className="font-semibold">{analysis.summary.filtering.initial_rows.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-700">Rows analyzed:</span>
                      <span className="font-semibold">{analysis.summary.filtering.final_rows.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-700">Dropped (missing date/amount):</span>
                      <span className="font-semibold text-red-600">{analysis.summary.filtering.dropped_missing_data.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-700">Dropped (zero amounts):</span>
                      <span className="font-semibold text-red-600">{analysis.summary.filtering.dropped_zero_amounts.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between pt-2 border-t border-yellow-300">
                      <span className="text-gray-700 font-medium">Retention rate:</span>
                      <span className="font-semibold">{analysis.summary.filtering.retention_rate_pct.toFixed(1)}%</span>
                    </div>
                    <div className="mt-3 text-xs text-gray-600">
                      <strong>Note:</strong> Rows with missing dates, missing amounts, or zero amounts are automatically excluded from analysis.
                    </div>
                  </div>
                </div>
              )}

              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold mb-4">Columns Detected</h3>
                <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                  {Object.entries(analysis.columns_used).map(([key, value]) => (
                    <div key={key} className="text-sm">
                      <div className="text-gray-600">{key}</div>
                      <div className="font-medium">{value}</div>
                    </div>
                  ))}
                </div>
              </div>
            </Tabs.Content>

            {/* Anomalies Tab */}
            <Tabs.Content value="anomalies" className="bg-white rounded-lg shadow overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Document</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Amount</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Account</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Date</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Score</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {analysis.anomalies_preview.map((anomaly, idx) => (
                      <tr key={idx} className="hover:bg-gray-50">
                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">{anomaly.document}</td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm">${anomaly.amount.toLocaleString()}</td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm">{anomaly.account}</td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm">{anomaly.date}</td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`px-2 py-1 rounded text-xs font-medium ${
                            anomaly.anomaly_score > 0.7 ? 'bg-red-100 text-red-800' :
                            anomaly.anomaly_score > 0.4 ? 'bg-yellow-100 text-yellow-800' :
                            'bg-green-100 text-green-800'
                          }`}>
                            {anomaly.anomaly_score.toFixed(2)}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-sm text-gray-600">{anomaly.anomaly_reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Tabs.Content>

            {/* Z-Score Tab */}
            <Tabs.Content value="zscore" className="space-y-6">
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold mb-4">Z-Score Statistics</h3>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div>
                    <div className="text-sm text-gray-600">Mean</div>
                    <div className="text-xl font-semibold">{analysis.zscore.mean.toFixed(2)}</div>
                  </div>
                  <div>
                    <div className="text-sm text-gray-600">Std Dev</div>
                    <div className="text-xl font-semibold">{analysis.zscore.std.toFixed(2)}</div>
                  </div>
                  <div>
                    <div className="text-sm text-gray-600">Skewness</div>
                    <div className="text-xl font-semibold">{analysis.zscore.skewness.toFixed(2)}</div>
                  </div>
                  <div>
                    <div className="text-sm text-gray-600">Kurtosis</div>
                    <div className="text-xl font-semibold">{analysis.zscore.kurtosis.toFixed(2)}</div>
                  </div>
                </div>
                <div className="mt-6 grid grid-cols-2 gap-4">
                  <div className="p-4 bg-red-50 rounded-lg">
                    <div className="text-sm text-gray-600">Extreme Outliers (z≥3)</div>
                    <div className="text-2xl font-bold text-red-600">{analysis.zscore.extreme_outliers_z_3}</div>
                  </div>
                  <div className="p-4 bg-yellow-50 rounded-lg">
                    <div className="text-sm text-gray-600">Moderate Outliers (z≥2)</div>
                    <div className="text-2xl font-bold text-yellow-600">{analysis.zscore.moderate_outliers_z_2}</div>
                  </div>
                </div>
              </div>
            </Tabs.Content>

            {/* Models Tab */}
            <Tabs.Content value="models" className="space-y-6">
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold mb-4">Model Performance Comparison</h3>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={modelData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="anomalies" fill="#8884d8" name="Anomalies Detected" />
                    <Bar dataKey="rate" fill="#82ca9d" name="Anomaly Rate %" />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {Object.entries(analysis.models).map(([name, data]) => (
                  <div key={name} className="bg-white rounded-lg shadow p-6">
                    <h4 className="font-semibold mb-4 capitalize">{name.replace(/_/g, ' ')}</h4>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm text-gray-600">Anomalies:</span>
                        <span className="font-medium">{data.anomalies}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm text-gray-600">Rate:</span>
                        <span className="font-medium">{data.rate_pct}%</span>
                      </div>
                      {data.precision && (
                        <>
                          <div className="flex justify-between">
                            <span className="text-sm text-gray-600">Precision:</span>
                            <span className="font-medium">{(data.precision * 100).toFixed(1)}%</span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-sm text-gray-600">Recall:</span>
                            <span className="font-medium">{(data.recall! * 100).toFixed(1)}%</span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-sm text-gray-600">F1 Score:</span>
                            <span className="font-medium">{(data.f1! * 100).toFixed(1)}%</span>
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Tabs.Content>

            {/* Risks Tab */}
            <Tabs.Content value="risks" className="space-y-6">
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <Shield className="w-5 h-5" />
                  Risk Summary
                </h3>
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={riskData}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ name, value }) => `${name}: ${value}`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                    >
                      {riskData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {analysis.risks.items.map((risk, idx) => (
                  <div key={idx} className={`bg-white rounded-lg shadow p-6 border-l-4 ${
                    risk.severity === 'High' || risk.severity === 'CRITICAL' ? 'border-red-500' :
                    risk.severity === 'Medium' ? 'border-yellow-500' :
                    'border-green-500'
                  }`}>
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="font-semibold">{risk.name}</h4>
                      <span className={`px-2 py-1 rounded text-xs font-medium ${getSeverityColor(risk.severity)}`}>
                        {risk.severity}
                      </span>
                    </div>
                    <div className="text-2xl font-bold text-gray-900 mb-1">{risk.count}</div>
                    <div className="text-sm text-gray-600 mb-3">{risk.rate_pct}% of total entries</div>
                    {risk.examples.length > 0 && (
                      <div className="text-xs text-gray-500">
                        Examples: {risk.examples.slice(0, 3).join(', ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Tabs.Content>
          </Tabs.Root>
        )}

        {/* Reset Button */}
        {analysis && (
          <div className="mt-6 text-center">
            <button
              onClick={() => {
                setAnalysis(null);
                setFile(null);
                setError(null);
              }}
              className="px-6 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition"
            >
              Analyze New File
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

