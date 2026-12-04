#!/usr/bin/env python3
"""Export locally collected listing titles and allowed thumbnail URLs for title-only import."""
import json, os, sqlite3
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db=os.path.join(root,'research','quarantine.sqlite3')
out=os.path.join(root,'research','quarantine-export.json')
con=sqlite3.connect('file:'+db+'?mode=ro',uri=True)
cols={row[1] for row in con.execute('PRAGMA table_info(candidates)')}
query='SELECT url,name,poster FROM candidates' if 'poster' in cols else 'SELECT url,name,NULL FROM candidates'
rows=[{'page':url,'name':name,'poster':poster} for url,name,poster in con.execute(query)]
con.close();temp=out+'.tmp'
with open(temp,'w',encoding='utf-8') as f:json.dump(rows,f,ensure_ascii=False)
os.replace(temp,out)
print('Exported',len(rows),'listing entries;',sum(bool(x['poster']) for x in rows),'with thumbnail')
