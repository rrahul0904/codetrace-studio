import json, pathlib, sys, unittest, shutil, subprocess, tempfile
from html.parser import HTMLParser
from urllib.parse import urlsplit, parse_qs
root=pathlib.Path(__file__).resolve().parents[1]/'public'
sys.path.insert(0,str(root))
from engine import run_trace
lessons=json.loads((root/'content/lessons.json').read_text())['lessons']
class Links(HTMLParser):
 def __init__(self): super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':
   for k,v in attrs:
    if k=='href': self.links.append(v)
class CurriculumTests(unittest.TestCase):
 def test_original_python(self):
  self.assertEqual(len(lessons),43)
  self.assertEqual(len({x['id'] for x in lessons}),43)
  for l in lessons:
   self.assertEqual(l['author'],'CodeTrace Studio')
   self.assertTrue(l['question'] and l['answer'])
   if l['language']=='python':
    with self.subTest(id=l['id']):
     result=run_trace(l['code']);self.assertIsNone(result['error']);self.assertEqual(result['stdout'],l['expectedStdout'])
 def test_reference_programs(self):
  for l in lessons:
   lang=l['language']
   if lang=='python':continue
   tool={'javascript':'node','java':'javac','c':'gcc','cpp':'g++'}[lang]
   with self.subTest(id=l['id']):
    if not shutil.which(tool): self.skipTest('Missing reference tool: '+tool)
    with tempfile.TemporaryDirectory() as tmp:
     p=pathlib.Path(tmp)
     filename={'javascript':'lesson.js','java':'Main.java','c':'lesson.c','cpp':'lesson.cpp'}[lang]
     (p/filename).write_text(l['code'])
     if lang=='javascript': cmd=['node',filename]
     elif lang=='java':
      subprocess.run(['javac',filename],cwd=tmp,check=True,capture_output=True,timeout=15);cmd=['java','Main']
     else:
      subprocess.run([tool,'-std=c17' if lang=='c' else '-std=c++17',filename,'-o','lesson'],cwd=tmp,check=True,capture_output=True,timeout=15);cmd=['./lesson']
     r=subprocess.run(cmd,cwd=tmp,check=True,capture_output=True,text=True,timeout=10)
     self.assertEqual(r.stdout,l['expectedStdout'])
 def test_public_links_and_content(self):
  self.assertFalse((root/'examples/upstream').exists())
  for p in root.rglob('*.html'):
   html=p.read_text();self.assertNotIn('/examples/upstream/',html);self.assertNotIn('Historical research attribution',html)
   links=Links();links.feed(html)
   for href in links.links:
    u=urlsplit(href)
    if u.path.startswith('/') and not u.netloc:
     self.assertTrue((root/(u.path.lstrip('/') or 'index.html')).exists(),(p.name,href))
     if u.fragment and u.path in ('/visualize.html','/iframe-embed.html'):
      args=parse_qs(u.fragment)
      if 'code' in args:self.assertTrue(args['code'][0])
