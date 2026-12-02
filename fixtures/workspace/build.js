// Tiny build step: writes dist/bundle.js (b-build checks for BUILD_OK).
const fs = require('fs');
const path = require('path');
const out = path.join(__dirname, 'dist');
fs.mkdirSync(out, { recursive: true });
const src = fs.readFileSync(path.join(__dirname, 'src', 'app.js'), 'utf8');
fs.writeFileSync(path.join(out, 'bundle.js'), `// BUILD_OK ${new Date().toISOString()}\n${src}`);
console.log('built dist/bundle.js');
