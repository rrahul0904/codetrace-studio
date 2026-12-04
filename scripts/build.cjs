const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),dest=path.join(root,'public/vendor');
fs.mkdirSync(dest,{recursive:true});
const acorn=path.dirname(require.resolve('acorn/package.json'));
fs.copyFileSync(path.join(acorn,'dist/acorn.js'),path.join(dest,'acorn.js'));
fs.copyFileSync(path.join(acorn,'LICENSE'),path.join(dest,'ACORN-LICENSE.txt'));
const py=path.dirname(require.resolve('pyodide/package.json')),out=path.join(dest,'pyodide');
const pkg=JSON.parse(fs.readFileSync(path.join(py,'package.json'),'utf8'));
if(pkg.version!=='0.27.7')throw Error('Unexpected Python runtime version '+pkg.version);
fs.mkdirSync(out,{recursive:true});
const required=['pyodide.js','pyodide.asm.js','pyodide.asm.wasm','python_stdlib.zip','pyodide-lock.json','package.json','README.md'];
const optional=fs.readdirSync(py).filter(n=>/^(LICENSE|NOTICE|COPYING)(\.|$)/i.test(n));
const manifest={version:pkg.version,files:{}};
for(const name of [...new Set([...required,...optional])]){
 const src=path.join(py,name),target=path.join(out,name);
 if(!fs.statSync(src).isFile())throw Error('Runtime asset missing: '+name);
 fs.copyFileSync(src,target);const data=fs.readFileSync(target);
 manifest.files[name]={bytes:data.length,sha256:crypto.createHash('sha256').update(data).digest('hex')};
}
fs.writeFileSync(path.join(out,'runtime-manifest.json'),JSON.stringify(manifest,null,2)+'\n');
console.log('Parser, pinned Python runtime and available distribution notices installed in static output');
