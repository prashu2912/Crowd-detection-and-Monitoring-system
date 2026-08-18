import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Bell,
  BellOff,
  Brain,
  Camera,
  Eye,
  Monitor,
  RefreshCw,
  Shield,
  Square,
  Upload,
  Users,
  Video,
  Zap,
} from 'lucide-react'
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { analyzeBlob, analyzeImage, fetchDemo } from './api'
import { createAlertSound } from './hooks/useAlertSound'

const RISK_COLORS = {
  LOW: 'bg-risk-low/20 text-risk-low border-risk-low/40',
  MEDIUM: 'bg-risk-medium/20 text-risk-medium border-risk-medium/40',
  HIGH: 'bg-risk-high/20 text-risk-high border-risk-high/40',
  CRITICAL: 'bg-risk-critical/20 text-risk-critical border-risk-critical/40 animate-pulse',
}

const ACTION_COLORS = {
  MONITOR: 'text-risk-low',
  ALERT_STAFF: 'text-risk-medium',
  REDIRECT: 'text-risk-high',
  EVACUATE: 'text-risk-critical',
}

const MONITOR_INTERVAL_MS = 3000

function RiskBadge({ level }) {
  return <span className={`badge border ${RISK_COLORS[level] || RISK_COLORS.LOW}`}>{level}</span>
}

function StatCard({ icon: Icon, label, value, sub, color = 'text-accent-glow', alert = false }) {
  return (
    <div className={`card flex items-start gap-4 ${alert ? 'ring-2 ring-risk-critical animate-pulse' : ''}`}>
      <div className={`p-3 rounded-lg bg-surface-light ${color}`}>
        <Icon size={22} />
      </div>
      <div>
        <p className="text-slate-400 text-sm">{label}</p>
        <p className="text-2xl font-bold mt-0.5">{value}</p>
        {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
      </div>
    </div>
  )
}

function DensityBar({ pct }) {
  const color =
    pct >= 90 ? 'bg-risk-critical' : pct >= 70 ? 'bg-risk-high' : pct >= 40 ? 'bg-risk-medium' : 'bg-risk-low'
  return (
    <div className="mt-3">
      <div className="flex justify-between text-xs text-slate-400 mb-1">
        <span>Density</span>
        <span>{pct}%</span>
      </div>
      <div className="h-2.5 bg-slate-700 rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all duration-700 ${color}`} style={{ width: `${Math.min(pct, 100)}%` }} />
      </div>
    </div>
  )
}

function captureVideoFrame(video, canvas) {
  const ctx = canvas.getContext('2d')
  canvas.width = video.videoWidth
  canvas.height = video.videoHeight
  ctx.drawImage(video, 0, 0)
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.85))
}

export default function App() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [history, setHistory] = useState([])
  const [zone, setZone] = useState('Gate 2')
  const [monitorMode, setMonitorMode] = useState('demo') // demo | image | video | webcam
  const [isMonitoring, setIsMonitoring] = useState(false)
  const [hornEnabled, setHornEnabled] = useState(true)
  const [scanCount, setScanCount] = useState(0)
  const [lastScanTime, setLastScanTime] = useState(null)
  const [uploadPreview, setUploadPreview] = useState(null)
  const [alertActive, setAlertActive] = useState(false)

  const fileRef = useRef(null)
  const videoRef = useRef(null)
  const webcamRef = useRef(null)
  const canvasRef = useRef(null)
  const uploadedFileRef = useRef(null)
  const monitorIntervalRef = useRef(null)
  const webcamStreamRef = useRef(null)
  const alertSoundRef = useRef(null)
  const prevRiskRef = useRef(null)

  useEffect(() => {
    alertSoundRef.current = createAlertSound()
    return () => alertSoundRef.current?.stopRepeating()
  }, [])

  const pushHistory = useCallback((result) => {
    setHistory((prev) => {
      const point = {
        time: new Date().toLocaleTimeString(),
        density: result.density_risk?.density_pct ?? 0,
        people: result.density_risk?.people ?? 0,
      }
      return [...prev.slice(-29), point]
    })
  }, [])

  const handleRiskAlert = useCallback(
    (riskLevel) => {
      const isHighRisk = riskLevel === 'HIGH' || riskLevel === 'CRITICAL'
      setAlertActive(isHighRisk)

      if (!isHighRisk) {
        alertSoundRef.current?.stopRepeating()
        prevRiskRef.current = riskLevel
        return
      }

      if (!hornEnabled) {
        alertSoundRef.current?.stopRepeating()
        return
      }

      alertSoundRef.current?.startRepeating(riskLevel)
      prevRiskRef.current = riskLevel
    },
    [hornEnabled],
  )

  const applyResult = useCallback(
    (result) => {
      if (result?.error) return
      setData(result)
      setScanCount((c) => c + 1)
      setLastScanTime(new Date().toLocaleTimeString())
      pushHistory(result)
      handleRiskAlert(result.density_risk?.risk_level)
    },
    [pushHistory, handleRiskAlert],
  )

  const runScan = useCallback(async () => {
    setLoading(true)
    try {
      let result

      if (monitorMode === 'demo') {
        result = await fetchDemo(zone)
      } else if (monitorMode === 'image' && uploadedFileRef.current) {
        result = await analyzeImage(uploadedFileRef.current, zone)
      } else if (monitorMode === 'video' && videoRef.current && canvasRef.current) {
        const video = videoRef.current
        if (video.readyState >= 2) {
          const blob = await captureVideoFrame(video, canvasRef.current)
          result = await analyzeBlob(blob, zone, 'frame.jpg')
          if (video.paused === false && video.currentTime >= video.duration - 0.5) {
            video.currentTime = 0
          }
        }
      } else if (monitorMode === 'webcam' && webcamRef.current && canvasRef.current) {
        const video = webcamRef.current
        if (video.readyState >= 2) {
          const blob = await captureVideoFrame(video, canvasRef.current)
          result = await analyzeBlob(blob, zone, 'webcam.jpg')
        }
      }

      if (result) applyResult(result)
    } catch (e) {
      console.error('Scan failed:', e)
    } finally {
      setLoading(false)
    }
  }, [monitorMode, zone, applyResult])

  const stopMonitoring = useCallback(() => {
    setIsMonitoring(false)
    if (monitorIntervalRef.current) {
      clearInterval(monitorIntervalRef.current)
      monitorIntervalRef.current = null
    }
    alertSoundRef.current?.stopRepeating()
    setAlertActive(false)
    prevRiskRef.current = null

    if (webcamStreamRef.current) {
      webcamStreamRef.current.getTracks().forEach((t) => t.stop())
      webcamStreamRef.current = null
    }
  }, [])

  const startMonitoring = useCallback(() => {
    stopMonitoring()
    setIsMonitoring(true)
    runScan()
    monitorIntervalRef.current = setInterval(runScan, MONITOR_INTERVAL_MS)
  }, [runScan, stopMonitoring])

  useEffect(() => {
    if (monitorMode === 'demo' && !uploadPreview) {
      runScan()
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!hornEnabled) {
      alertSoundRef.current?.stopRepeating()
      if (!data?.density_risk?.risk_level || !['HIGH', 'CRITICAL'].includes(data.density_risk.risk_level)) {
        setAlertActive(false)
      }
    }
  }, [hornEnabled, data])

  const handleUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return

    stopMonitoring()
    uploadedFileRef.current = file
    setHistory([])
    setScanCount(0)

    const isVideo = file.type.startsWith('video/')
    setMonitorMode(isVideo ? 'video' : 'image')
    setUploadPreview(URL.createObjectURL(file))

    if (isVideo) {
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.play().catch(() => {})
          startMonitoring()
        }
      }, 500)
    } else {
      setLoading(true)
      try {
        const result = await analyzeImage(file, zone)
        applyResult(result)
        startMonitoring()
      } catch (err) {
        console.error(err)
      } finally {
        setLoading(false)
      }
    }
    e.target.value = ''
  }

  const startWebcam = async () => {
    stopMonitoring()
    setHistory([])
    setScanCount(0)
    setUploadPreview(null)
    uploadedFileRef.current = null
    setMonitorMode('webcam')

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false })
      webcamStreamRef.current = stream

      // Wait for next tick so video element is mounted
      setTimeout(() => {
        if (webcamRef.current) {
          webcamRef.current.srcObject = stream
          webcamRef.current.onloadedmetadata = () => {
            webcamRef.current.play().then(() => startMonitoring()).catch(console.error)
          }
        }
      }, 100)
    } catch (err) {
      console.error('Webcam access denied:', err)
      alert('Camera access denied. Please allow camera permission.')
    }
  }

  const switchToDemo = () => {
    stopMonitoring()
    setMonitorMode('demo')
    setUploadPreview(null)
    uploadedFileRef.current = null
    runScan()
  }

  const dr = data?.density_risk
  const rl = data?.rl_recommendation
  const safety = data?.safety_analysis
  const detection = data?.detection
  const isHighRisk = dr && (dr.risk_level === 'HIGH' || dr.risk_level === 'CRITICAL')

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#0a0e14] via-[#0f1419] to-[#111827]">
      {/* High Risk Alert Banner */}
      {alertActive && isHighRisk && (
        <div className="bg-risk-critical/90 border-b border-red-500 px-6 py-3 flex items-center justify-between animate-pulse sticky top-0 z-50">
          <div className="flex items-center gap-3">
            <AlertTriangle className="text-white" size={22} />
            <div>
              <p className="font-bold text-white">⚠ HIGH RISK ALERT — {dr.zone}</p>
              <p className="text-sm text-red-100">
                {dr.people} people · {dr.density_pct}% density · {dr.risk_level} · Action: {rl?.action}
              </p>
            </div>
          </div>
          <button
            onClick={() => {
              alertSoundRef.current?.stopRepeating()
              setAlertActive(false)
            }}
            className="px-3 py-1 bg-white/20 hover:bg-white/30 rounded text-sm text-white"
          >
            Dismiss
          </button>
        </div>
      )}

      <header className={`border-b border-slate-800 bg-surface/80 backdrop-blur sticky ${alertActive ? 'top-[52px]' : 'top-0'} z-10`}>
        <div className="max-w-7xl mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-accent/20 rounded-lg">
              <Shield className="text-accent-glow" size={24} />
            </div>
            <div>
              <h1 className="text-lg font-bold">Crowd Safety Assistant</h1>
              <p className="text-xs text-slate-500">Real-Time Monitoring & Safety Analysis</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Monitoring status */}
            <div className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm border ${isMonitoring ? 'border-green-500/50 bg-green-500/10 text-green-400' : 'border-slate-700 text-slate-400'}`}>
              <span className={`w-2 h-2 rounded-full ${isMonitoring ? 'bg-green-400 animate-pulse' : 'bg-slate-600'}`} />
              {isMonitoring ? 'LIVE' : 'STOPPED'}
              {scanCount > 0 && <span className="text-xs opacity-70">· {scanCount} scans</span>}
            </div>

            <select
              value={zone}
              onChange={(e) => setZone(e.target.value)}
              className="bg-surface-light border border-slate-700 rounded-lg px-3 py-2 text-sm"
            >
              <option>Gate 1</option>
              <option>Gate 2</option>
            </select>

            {/* Horn toggle */}
            <button
              onClick={() => setHornEnabled(!hornEnabled)}
              title={hornEnabled ? 'Horn alert ON' : 'Horn alert OFF'}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm border transition ${
                hornEnabled
                  ? 'border-risk-high/60 bg-risk-high/10 text-risk-high'
                  : 'border-slate-700 text-slate-500'
              }`}
            >
              {hornEnabled ? <Bell size={16} /> : <BellOff size={16} />}
              Horn {hornEnabled ? 'ON' : 'OFF'}
            </button>

            {isMonitoring ? (
              <button
                onClick={stopMonitoring}
                className="flex items-center gap-2 px-4 py-2 bg-risk-critical/20 border border-risk-critical/50 text-risk-critical rounded-lg text-sm"
              >
                <Square size={14} fill="currentColor" />
                Stop
              </button>
            ) : (
              <button
                onClick={startMonitoring}
                disabled={loading || monitorMode === 'demo'}
                className="flex items-center gap-2 px-4 py-2 bg-green-600/20 border border-green-500/50 text-green-400 rounded-lg text-sm disabled:opacity-40"
              >
                <Monitor size={16} />
                Start Monitor
              </button>
            )}

            <button
              onClick={runScan}
              disabled={loading}
              className="flex items-center gap-2 px-3 py-2 bg-accent hover:bg-blue-600 rounded-lg text-sm font-medium transition disabled:opacity-50"
            >
              <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
              Scan Now
            </button>

            <button
              onClick={() => fileRef.current?.click()}
              className="flex items-center gap-2 px-3 py-2 bg-surface-light border border-slate-700 rounded-lg text-sm hover:border-accent transition"
            >
              <Upload size={16} />
              Upload
            </button>
            <input ref={fileRef} type="file" accept="image/*,video/*" className="hidden" onChange={handleUpload} />

            <button
              onClick={startWebcam}
              className="flex items-center gap-2 px-3 py-2 bg-surface-light border border-slate-700 rounded-lg text-sm hover:border-accent transition"
            >
              <Video size={16} />
              Webcam
            </button>

            <button onClick={switchToDemo} className="px-3 py-2 text-sm text-slate-400 hover:text-white transition">
              Demo
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-6 space-y-6">
        {/* Mode indicator */}
        <div className="flex items-center gap-4 text-sm">
          <span className="text-slate-500">Source:</span>
          <span className="px-3 py-1 rounded-full bg-surface-light border border-slate-700 capitalize">
            {monitorMode === 'webcam' ? '📷 Live Webcam' : monitorMode === 'video' ? '🎬 Video Feed' : monitorMode === 'image' ? '🖼 Uploaded Image' : '📊 Demo Mode'}
          </span>
          {lastScanTime && <span className="text-slate-500">Last scan: {lastScanTime}</span>}
          {loading && <span className="text-accent-glow animate-pulse">Analyzing...</span>}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard icon={Users} label="People Count" value={detection?.people_count ?? '—'} sub={detection?.zone} alert={isHighRisk} />
          <StatCard icon={Activity} label="Density" value={dr ? `${dr.density_pct}%` : '—'} sub={`Capacity: ${dr?.max_capacity ?? '—'}`} color="text-risk-high" alert={isHighRisk} />
          <StatCard icon={AlertTriangle} label="Risk Level" value={dr?.risk_level ?? '—'} sub={`Score: ${dr?.risk_score ?? '—'}/100`} color="text-risk-critical" alert={isHighRisk} />
          <StatCard icon={Zap} label="Movement" value={dr?.movement ?? '—'} sub="Crowd flow speed" color="text-risk-medium" />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 card">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Camera size={18} className="text-accent-glow" />
                <h2 className="font-semibold">Real-Time Detection</h2>
                {isMonitoring && (
                  <span className="flex items-center gap-1 text-xs text-green-400">
                    <span className="w-1.5 h-1.5 bg-green-400 rounded-full animate-pulse" />
                    Monitoring every {MONITOR_INTERVAL_MS / 1000}s
                  </span>
                )}
              </div>
              {dr && <RiskBadge level={dr.risk_level} />}
            </div>

            <div className={`aspect-video bg-surface rounded-lg border flex items-center justify-center overflow-hidden relative ${isHighRisk ? 'border-risk-critical ring-2 ring-risk-critical/30' : 'border-slate-700'}`}>
              {/* Hidden video for uploaded video frame capture */}
              <video ref={videoRef} src={monitorMode === 'video' ? uploadPreview : undefined} className="hidden" muted loop playsInline crossOrigin="anonymous" />

              {data?.annotated_frame ? (
                <img src={`data:image/jpeg;base64,${data.annotated_frame}`} alt="Detection" className="w-full h-full object-contain" />
              ) : monitorMode === 'webcam' ? (
                <video ref={webcamRef} autoPlay muted playsInline className="w-full h-full object-contain" />
              ) : uploadPreview && monitorMode === 'image' ? (
                <img src={uploadPreview} alt="Upload preview" className="w-full h-full object-contain opacity-60" />
              ) : (
                <div className="text-center text-slate-500">
                  <Eye size={48} className="mx-auto mb-3 opacity-40" />
                  <p className="text-sm">Upload image/video or start webcam</p>
                  <p className="text-xs mt-1 text-slate-600">Auto-starts real-time monitoring after upload</p>
                </div>
              )}

              {loading && (
                <div className="absolute inset-0 bg-black/40 flex items-center justify-center">
                  <RefreshCw size={32} className="animate-spin text-accent-glow" />
                </div>
              )}

              {isHighRisk && hornEnabled && (
                <div className="absolute bottom-3 left-3 flex items-center gap-2 bg-risk-critical/90 text-white px-3 py-1.5 rounded-lg text-xs font-semibold">
                  <Bell size={14} className="animate-bounce" />
                  HORN ACTIVE
                </div>
              )}
            </div>
            {dr && <DensityBar pct={dr.density_pct} />}
            <canvas ref={canvasRef} className="hidden" />
          </div>

          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Brain size={18} className="text-purple-400" />
              <h2 className="font-semibold">RL Recommendation</h2>
            </div>
            {rl ? (
              <div className="space-y-4">
                <div className="text-center py-6">
                  <p className={`text-3xl font-bold ${ACTION_COLORS[rl.action] || 'text-white'}`}>{rl.action.replace('_', ' ')}</p>
                  <p className="text-sm text-slate-400 mt-2">Confidence: {(rl.confidence * 100).toFixed(0)}%</p>
                </div>
                <div className="bg-surface rounded-lg p-3 text-sm text-slate-400 border border-slate-700">{rl.reason}</div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  {['MONITOR', 'ALERT_STAFF', 'REDIRECT', 'EVACUATE'].map((a) => (
                    <div key={a} className={`p-2 rounded text-center border ${rl.action === a ? 'border-accent bg-accent/10 text-accent-glow font-semibold' : 'border-slate-700 text-slate-500'}`}>
                      {a.replace('_', ' ')}
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-slate-500 text-sm">Waiting for scan...</p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Shield size={18} className="text-risk-low" />
              <h2 className="font-semibold">AI Safety Analysis</h2>
            </div>
            {safety ? (
              <div className="space-y-4">
                <p className="text-sm leading-relaxed text-slate-300">{safety.summary}</p>
                <div>
                  <p className="text-xs font-semibold text-slate-400 uppercase tracking-wide mb-2">Immediate Actions</p>
                  <ul className="space-y-2">
                    {safety.immediate_actions?.map((action, i) => (
                      <li key={i} className="flex items-start gap-2 text-sm">
                        <span className="text-accent-glow mt-0.5">→</span>
                        <span>{action}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="bg-surface rounded-lg p-3 border border-slate-700">
                  <p className="text-xs font-semibold text-slate-400 mb-1">Evacuation Notes</p>
                  <p className="text-sm text-slate-400">{safety.evacuation_notes}</p>
                </div>
              </div>
            ) : (
              <p className="text-slate-500 text-sm">Upload or start monitoring to see analysis</p>
            )}
          </div>

          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Activity size={18} className="text-accent-glow" />
              <h2 className="font-semibold">Density Timeline</h2>
            </div>
            {history.length > 1 ? (
              <ResponsiveContainer width="100%" height={220}>
                <AreaChart data={history}>
                  <defs>
                    <linearGradient id="densityGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="time" tick={{ fill: '#64748b', fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} />
                  <Tooltip contentStyle={{ background: '#1e2a3a', border: '1px solid #334155', borderRadius: 8 }} labelStyle={{ color: '#94a3b8' }} />
                  <Area type="monotone" dataKey="density" stroke="#3b82f6" fill="url(#densityGrad)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[220px] flex items-center justify-center text-slate-500 text-sm">
                Monitoring builds timeline automatically
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
