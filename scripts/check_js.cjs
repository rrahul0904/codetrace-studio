const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=path.resolve(__dirname,'..');
for(const file of fs.readdirSync(path.join(root,'public')).filter(n=>n.endsWith('.js')).sort()){
 const r=cp.spawnSync(process.execPath,['--check',path.join(root,'public',file)],{stdio:'inherit'});
 if(r.status!==0)process.exit(r.status||1);
}
console.log('All first-party public JavaScript files passed syntax checks');
