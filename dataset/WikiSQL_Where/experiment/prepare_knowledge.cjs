// Load the frozen production fixture; never create or edit inference rules here.
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const lab = path.resolve(__dirname, '../../..');
const platform = path.join(lab, 'RSI/rsi-data-platform');
const typescript = require(path.join(platform, 'node_modules/typescript'));
const fixturePath = path.join(platform, 'src/xpages/Login/test/wikisql_where_knowledge.tsx');
const fixtureModule = new Module(fixturePath, module);
fixtureModule.filename = fixturePath;
fixtureModule.paths = Module._nodeModulePaths(path.dirname(fixturePath));
fixtureModule._compile(typescript.transpileModule(fs.readFileSync(fixturePath, 'utf8'), {
  compilerOptions: { module: typescript.ModuleKind.CommonJS, target: typescript.ScriptTarget.ES2020 },
}).outputText, fixturePath);
const tables = JSON.parse(fs.readFileSync(0, 'utf8'));
const prepared = {};
for (const table of tables) {
  if (Object.hasOwn(prepared, table.id)) throw new Error('Repeated table ID: ' + table.id);
  if (!Array.isArray(table.header)) throw new Error('Missing WikiSQL header');
  const view = fixtureModule.exports.createWikiSqlWhereKnowledgeView({ ...table, headers: table.header });
  prepared[table.id] = {
    structure: JSON.stringify(view),
    knowledge: fixtureModule.exports.extractWikiSqlWhereKnowledge(view, table.id),
  };
}
process.stdout.write(JSON.stringify(prepared));
