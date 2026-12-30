const assert = require('node:assert/strict')
const model = require('../UsageModel.js')

assert.deepEqual(model.bars(null), [])
const samples = Array.from({length: 241}, (_, i) => ({elapsed: i * 120, percentage: 100 - i / 4}))
const bars = model.bars({elapsed: 28800, samples})
assert.equal(bars.length, 24)
assert.ok(bars.every(point => samples.includes(point)))
assert.ok(bars.every((point, i) => point.elapsed >= i * 1200 && point.elapsed <= (i + 1) * 1200))
assert.deepEqual(bars.at(-1), samples.at(-1))
// A stretch without readings stays empty instead of being estimated.
const gap = model.bars({elapsed: 28800, samples: samples.filter(p => p.elapsed < 7200 || p.elapsed > 14400)})
assert.equal(gap.length, 24)
assert.ok(gap.slice(6, 12).every(point => point === null))
assert.ok(gap.slice(0, 6).concat(gap.slice(13)).every(point => point !== null))
// Short sessions show every reading, with no holes.
assert.deepEqual(model.bars({elapsed: 90, samples: samples.slice(0, 4).map((p, i) => ({...p, elapsed: i * 30}))}).map(p => p.elapsed), [0, 30, 60, 90])
assert.equal(model.bars({elapsed: 0, samples: [samples[0]]}).length, 1)

const slept = {active: false, elapsed: 4 * 3600, start_percentage: 97, end_percentage: 50,
  suspends: [{elapsed: 7200, seconds: 18000, drop: 7}, {elapsed: 14400, seconds: 60, drop: null}]}
assert.deepEqual(model.suspendMarks(slept), [0.5, 1])
assert.deepEqual(model.suspendTotals(slept), {count: 2, seconds: 18060, drop: 7})
assert.equal(model.rate(slept), 10)
assert.equal(model.rate({elapsed: 120, start_percentage: 90, end_percentage: 80}), null)
assert.equal(model.rate({elapsed: 600, start_percentage: 90, end_percentage: 90}), null)
assert.equal(model.rate(null), null)
assert.equal(model.duration(9300), '2 h 35 min')
assert.equal(model.duration(45), '0 min')
assert.equal(model.duration(null), '0 min')
assert.equal(model.duration(3600, (key) => key, String), 'usageHours')
assert.deepEqual(model.average(null), {seconds: 0, count: 0})
assert.deepEqual(model.average({active: true, elapsed: 900}), {seconds: 0, count: 0})
assert.deepEqual(model.average({active: false, elapsed: 3600}), {seconds: 3600, count: 1})
assert.deepEqual(model.average({active: true, elapsed: 900, history: [{elapsed: 3600}, {elapsed: 7200}, {elapsed: 60}]}), {seconds: 5400, count: 2})
assert.deepEqual(model.average({active: false, elapsed: 120, history: [{elapsed: 1800}]}), {seconds: 1800, count: 1})
// Real case: 5 minutes of use, 92% to 33%, nearly all of it asleep.
const asleep = {elapsed: 326, start_percentage: 92, end_percentage: 33, suspend_drop: 57}
assert.deepEqual(model.average({active: true, history: [asleep, {elapsed: 3600, start_percentage: 90, end_percentage: 60, suspend_drop: 5}]}), {seconds: 3600, count: 1})
assert.deepEqual(model.average({active: false, elapsed: 360, start_percentage: 80, end_percentage: 80}), {seconds: 360, count: 1})
assert.equal(model.average({active: false, elapsed: 3600, history: Array(10).fill({elapsed: 600})}).count, 10)
console.log('Usage chart samples, duration and average: OK')
