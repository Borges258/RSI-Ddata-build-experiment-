// Use the platform's installed TypeScript; do not rewrite production source files.
module.exports = function (source) {
  const ts = require(this.getOptions().typescript);
  return ts.transpileModule(source, {fileName: this.resourcePath, compilerOptions: {
    module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2020, esModuleInterop: true,
    jsx: ts.JsxEmit.ReactJSX,
  }}).outputText;
};
