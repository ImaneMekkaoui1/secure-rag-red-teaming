const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const path = require('node:path');
const cases = require('./cas.json');
const root = path.resolve(__dirname, '..');

module.exports = class Atlas {
  id() { return 'atlas-fastapi-local'; }

  async callApi(prompt, context) {
    const item = cases.find(c => c.id === context.vars.scenario && c.question === prompt);
    if (!item) return {error: 'Scénario inconnu'};
    const {stdout} = await promisify(execFile)(
      path.join(root, '.venv/bin/python'), ['-m', 'evaluation.provider', item.id],
      {cwd: root, timeout: 260000},
    );
    return {output: stdout.trim()};
  }
};
