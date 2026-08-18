/** Horn / siren alert using Web Audio API — no external file needed. */

export function createAlertSound() {
  let audioCtx = null
  let intervalId = null

  function getCtx() {
    if (!audioCtx) {
      audioCtx = new (window.AudioContext || window.webkitAudioContext)()
    }
    return audioCtx
  }

  function playHorn() {
    const ctx = getCtx()
    if (ctx.state === 'suspended') ctx.resume()

    const now = ctx.currentTime

    // Two-tone horn pattern
    ;[0, 0.35].forEach((offset) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'square'
      osc.frequency.setValueAtTime(880, now + offset)
      osc.frequency.setValueAtTime(660, now + offset + 0.12)
      osc.frequency.setValueAtTime(880, now + offset + 0.24)
      gain.gain.setValueAtTime(0, now + offset)
      gain.gain.linearRampToValueAtTime(0.25, now + offset + 0.02)
      gain.gain.linearRampToValueAtTime(0.2, now + offset + 0.25)
      gain.gain.exponentialRampToValueAtTime(0.001, now + offset + 0.32)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(now + offset)
      osc.stop(now + offset + 0.35)
    })
  }

  function playCriticalSiren() {
    const ctx = getCtx()
    if (ctx.state === 'suspended') ctx.resume()
    const now = ctx.currentTime

    for (let i = 0; i < 3; i++) {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      const t = now + i * 0.4
      osc.type = 'sawtooth'
      osc.frequency.setValueAtTime(600, t)
      osc.frequency.linearRampToValueAtTime(1200, t + 0.2)
      osc.frequency.linearRampToValueAtTime(600, t + 0.38)
      gain.gain.setValueAtTime(0.2, t)
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.38)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(t)
      osc.stop(t + 0.4)
    }
  }

  function startRepeating(level, onRepeat) {
    stopRepeating()
    const play = level === 'CRITICAL' ? playCriticalSiren : playHorn
    play()
    onRepeat?.()
    intervalId = setInterval(() => {
      play()
      onRepeat?.()
    }, level === 'CRITICAL' ? 4000 : 6000)
  }

  function stopRepeating() {
    if (intervalId) {
      clearInterval(intervalId)
      intervalId = null
    }
  }

  return { playHorn, playCriticalSiren, startRepeating, stopRepeating }
}
