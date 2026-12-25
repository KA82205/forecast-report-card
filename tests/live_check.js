// Does the page read the sites the way update.py does? Reads a folder of the sites' repositories with docs/live.js and prints, as one line of JSON,
// what the page would show as each forecast's answers.
//     node tests/live_check.js SITES DATA.JSON [NOW]        DATA.JSON is the page's own file; NOW a time, as 2028-11-07T05:00Z
const fs = require('fs'), path = require('path'), LIVE = require('../docs/live.js'), [sites, file, now] = process.argv.slice(2);
const get = async url => { const [repo, ...rest] = url.replace('../', '').split('/'); return fs.readFileSync(path.join(sites, repo, 'docs', ...rest), 'utf8'); };          // a site's page is its repository's docs folder
LIVE.all(get).then(answers => {
  const D = LIVE.merge(JSON.parse(fs.readFileSync(file, 'utf8')), answers, now ? Date.parse(now) : Date.now());
  console.log(JSON.stringify({ read: Object.keys(answers), now: Object.fromEntries(Object.entries(D.students).map(([s, x]) => [s, Object.fromEntries(Object.entries(x.subjects).map(([o, q]) => [o, q.now]))])) }));
});
