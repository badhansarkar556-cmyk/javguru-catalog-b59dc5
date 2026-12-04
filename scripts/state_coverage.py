#!/usr/bin/env python3
"""Restore/export only listing page numbers; raw listing quarantine stays ephemeral."""
import json,os,sqlite3,sys
from auto_catalog import initialize_db,DB,ROOT,MAX_PAGE
state=os.path.join(ROOT,'catalog-coverage.json')
initialize_db()
c=sqlite3.connect(DB)
try:
 if sys.argv[1]=='restore':
  pages=json.load(open(state,encoding='utf-8')) if os.path.exists(state) else []
  if not isinstance(pages,list) or any(type(p)!=int or p<1 or p>MAX_PAGE for p in pages):raise ValueError('Invalid coverage file')
  c.executemany('INSERT OR IGNORE INTO cover_pages(page) VALUES(?)',[(p,) for p in set(pages)]);c.commit();print('Restored',len(set(pages)),'page checkpoints')
 elif sys.argv[1]=='save':
  pages=[r[0] for r in c.execute('SELECT page FROM cover_pages ORDER BY page')]
  with open(state,'w',encoding='utf-8') as f:json.dump(pages,f);f.write('\n')
  print('Saved',len(pages),'page checkpoints')
 else:raise ValueError('Use restore or save')
finally:c.close()
