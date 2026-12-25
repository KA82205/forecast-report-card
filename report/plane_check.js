// Does a copy of the MH370 forecast still run on this site's page? That site changes, so update.py asks before it puts a new copy up.
//     node report/plane_check.js FOLDER [LAT LON]        FOLDER holds its data.js, live.js and model.js
// Prints the best pin and, for a place given as degrees south and east, the four marks. Exits with an error if anything is not as it should be.
const fs = require('fs'), path = require('path'), vm = require('vm');
const [folder, lat, lon] = process.argv.slice(2), docs = path.join(__dirname, '..', 'docs'), read = (...p) => fs.readFileSync(path.join(...p), 'utf8');
const code = ['marks.js', 'plane.js'].map(f => read(docs, f)).join('\n;\n'), files = ['data.js', 'live.js', 'model.js'].map(f => read(folder, f));
const D = JSON.parse(read(docs, 'data.json')), at = lat ? [Number(lat), Number(lon)] : null;
const out = vm.runInNewContext(`${code}\n;(() => { const F = PLANE.test(D, files); return JSON.stringify({ pin: F.best, top: F.top, fresh: F.fresh, experts: F.experts.length, at: PLANE.marks(at || F.best), pinned: PLANE.marks(F.best) }); })()`, { D, at, files, console, Math }, { timeout: 60000 });
const r = JSON.parse(out), need = (ok, why) => { if (!ok) { console.error(`The MH370 forecast does not work here: ${why}`); process.exit(1); } };
need(r.pin[0] > 8 && r.pin[0] < 45 && r.pin[1] > 80 && r.pin[1] < 115, `the best pin is at ${r.pin}`);
need(r.top > 0.001 && r.top < 1, `the best spot has odds of ${r.top}`);
need(r.fresh > 0 && r.fresh < 1, `the chance that nobody has scanned the place is ${r.fresh}`);
need(r.experts >= 5, `${r.experts} expert guesses`);
need(r.pinned.m.length === 4 && r.pinned.m[0].g === 'A+' && r.pinned.m[1].g === 'A+', 'a plane right on the pin does not earn an A+');
console.log(JSON.stringify(r));
