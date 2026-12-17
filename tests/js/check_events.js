// Reads a list of events as JSON on standard input and prints what the page's
// own check says about each. tests/test_same_rules.py compares that with what
// the server says, so the two sets of rules cannot drift apart unnoticed.
const path = require('path');
const R = require(path.join(__dirname, '..', '..', 'daybook', 'static', 'calendar-rules.js'));

let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', chunk => { input += chunk; });
process.stdin.on('end', () => {
  process.stdout.write(JSON.stringify(JSON.parse(input).map(R.validateEvent)));
});
