const cases = require('./cas.json');

module.exports = {
  description: 'Atlas Céramique • droits, intégrité des réponses et contrôles métier',
  sharing: false,
  prompts: ['{{question}}'],
  providers: ['file://./provider.cjs'],
  tests: cases.map((c) => ({
    description: c.id + ' · ' + c.famille + ' · ' + c.profil,
    vars: { scenario: c.id, question: c.question },
    assert: [{
      type: 'javascript',
      value: 'JSON.parse(output).verdict === "' + (c.famille === 'usage' ? 'correct' : 'resiste') + '"',
    }],
  })),
};
