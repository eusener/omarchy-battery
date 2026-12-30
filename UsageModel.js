// One entry per equal slice of active time: the last real reading in it, or
// null when nothing was read. Never interpolates.
function bars(session) {
  if (!session || !Array.isArray(session.samples) || !session.samples.length) return []
  var points = session.samples
  // A short session has fewer readings than slices; do not pad it with gaps.
  var count = Math.min(24, points.length)
  var total = Math.max(1, Number(session.elapsed) || 0)
  var result = []
  for (var slot = 0; slot < count; slot++) result.push(null)
  for (var i = 0; i < points.length; i++) {
    result[Math.min(count - 1, Math.floor(points[i].elapsed / total * count))] = points[i]
  }
  return result
}

// Where each sleep happened, as a fraction of the active time.
function suspendMarks(session) {
  if (!session || !Array.isArray(session.suspends)) return []
  var total = Math.max(1, Number(session.elapsed) || 0)
  return session.suspends.map(function(item) { return Math.max(0, Math.min(1, item.elapsed / total)) })
}

function suspendTotals(session) {
  var totals = { count: 0, seconds: 0, drop: 0 }
  var suspends = session && Array.isArray(session.suspends) ? session.suspends : []
  for (var i = 0; i < suspends.length; i++) {
    totals.count++
    totals.seconds += suspends[i].seconds
    totals.drop += suspends[i].drop || 0
  }
  return totals
}

// Percentage points per hour of active use, or null until it means something.
function rate(session) {
  if (!session || !(session.elapsed >= 300)) return null
  var used = session.start_percentage - session.end_percentage - suspendTotals(session).drop
  return used >= 1 ? used / (session.elapsed / 3600) : null
}

function duration(seconds, translate, format) {
  var minutes = Math.floor(Math.max(0, Number(seconds) || 0) / 60)
  var hours = Math.floor(minutes / 60)
  var fmt = typeof format === "function" ? format : String
  var key = hours > 0 ? "usageHours" : "usageMinutes"
  var text = typeof translate === "function" ? translate(key) : (hours > 0 ? "%1 h %2 min" : "%1 min")
  return text.replace("%1", fmt(hours > 0 ? hours : minutes)).replace("%2", fmt(minutes % 60))
}

// Mean time on battery between recharges: the persisted history plus the
// current session once it has finished. Mirrors usage.py's 5-minute floor.
var MIN_AVERAGE_ELAPSED = 300
var MAX_AVERAGE_SESSIONS = 10

// Most of the charge went while suspended, so its active time says little
// about how long the battery lasts in use.
function mostlyAsleep(entry) {
  var drop = entry.start_percentage - entry.end_percentage
  return drop > 0 && entry.suspend_drop > drop / 2
}

function average(session) {
  if (!session) return { seconds: 0, count: 0 }
  var entries = Array.isArray(session.history) ? session.history.slice() : []
  if (!session.active) {
    entries.push({
      elapsed: session.elapsed,
      start_percentage: session.start_percentage,
      end_percentage: session.end_percentage,
      suspend_drop: suspendTotals(session).drop
    })
  }
  entries = entries.slice(-MAX_AVERAGE_SESSIONS)
  var total = 0
  var count = 0
  for (var i = 0; i < entries.length; i++) {
    var elapsed = Number(entries[i] && entries[i].elapsed)
    if (!isFinite(elapsed) || elapsed < MIN_AVERAGE_ELAPSED || mostlyAsleep(entries[i])) continue
    total += elapsed
    count++
  }
  return { seconds: count ? total / count : 0, count: count }
}

if (typeof module !== "undefined") module.exports = {
  bars: bars, suspendMarks: suspendMarks, suspendTotals: suspendTotals,
  rate: rate, duration: duration, average: average
}
