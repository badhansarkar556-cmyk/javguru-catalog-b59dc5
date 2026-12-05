'use strict';
// GitHub collector publishes only records that pass the existing title/URL screen.
const fs=require('node:fs'),path=require('node:path');
const {load}=require('../src/server');
const items=load();if(!items.length)throw Error('Refusing to publish an empty catalog');
const dest=path.join(__dirname,'..','catalog.json'),tmp=dest+'.tmp';
fs.writeFileSync(tmp,JSON.stringify(items)+'\n');fs.renameSync(tmp,dest);
console.log('Published screened catalog entries:',items.length);
