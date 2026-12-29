// Run with Node 20+ from the site root. No packages or external requests.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = fs.readFileSync('share/index.html', 'utf8');
const src = html.split('<script>').pop().split('</script>')[0];
const nodes = {};
const document = {
  getElementById: key => nodes[key] ??= { classList: {add(){}, remove(){}}, addEventListener(){}, appendChild(){} },
  createElement: () => ({})
};
let update;
const window = {location: {search:'', hash:''}, addEventListener: (_,cb) => {update=cb;}};
vm.runInNewContext(src, {window, document, URLSearchParams, crypto:require('node:crypto').webcrypto, TextDecoder, TextEncoder, atob});
async function check() {
  // Wet Cardboard from PuckIRBundledCatalog
  const code = 'EC2:Cw1XZXQgQ2FyZGJvYXJkJlNvZ2d5IHB1bHAgdGhhdCBzd2FsbG93cyBpbXBhY3RzIGRlYWQu_2Nujf_IzNcLAAAAGAAAAAsAZiYAADNzAAAAAAIAMzMAAGZmAACZ2QAAAABAAQAA0gAAAIIAzMwBAAJuABwAmdkAAJkZAAAAgAAAAQABAAUAAAAAAAAAAAAAAAACAAAeAAAAAAAAAAAAFQwBAAAAAACZGQEAAAABAAAAAAAAAAIBAAgAAAMGAACZWQAAAAAAAAAAAAAHAAAzcwAAAAAAAAAAAAAPAAAzswAAAAAAAAAAAAABARIAAQECDQAAAQACAAAAAAgAHgUAAAAAAAB4O5x1K2hmtw';
  window.location.hash = '#ec=' + encodeURIComponent(code);
  await update();
  assert.equal(nodes.headline.textContent, 'Wet Cardboard');
  assert.equal(nodes['code-box'].textContent, code);
  window.location.hash = '#ec=' + code.slice(0,-5) + 'AAAAA';
  await update();
  assert.equal(nodes['kind-badge'].textContent, 'INVALID LINK');
  assert.equal(nodes['code-box'].textContent, '');
  window.location.hash = '#ec=' + code;
  const stale = update();
  window.location.hash = '';
  await update();
  await stale;
  assert.equal(nodes['code-box'].textContent, '');
  console.log('EC2 preview, exact copy, bad checksum and hash change passed');
}
check().catch(e => { console.error(e); process.exitCode = 1; });
