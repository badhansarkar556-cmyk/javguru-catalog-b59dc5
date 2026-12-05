"""Shared, bounded listing extraction. Title checks here are preliminary only."""
import re
from urllib.parse import urlparse
from bs4 import BeautifulSoup

def extract(data,page):
 soup=BeautifulSoup(bytes(data),'html.parser');els=soup.select('.inside-article .imgg a[href]');entries=[];reject=0
 for a in els:
  u=urlparse(a.get('href','')); im=a.find('img');title=im.get('alt','').strip() if im else ''
  if u.scheme!='https' or u.hostname!='jav.guru' or u.username or u.password or u.port or not re.fullmatch(r'/\d+/[a-z0-9-]+/',u.path) or not title:continue
  url='https://jav.guru'+u.path
  if blocked.search(title+' '+url):reject+=1;continue
  poster=None
  if im:
   try:
    v=urlparse(im.get('src',''))
    if v.scheme=='https' and v.hostname in ('cdn.javguru.cc','jav.guru') and not v.username and not v.password and not v.port:poster=v.geturl()
   except ValueError:pass
  entries.append((url,title[:2048],page,poster))
 return entries,reject,len(els)
